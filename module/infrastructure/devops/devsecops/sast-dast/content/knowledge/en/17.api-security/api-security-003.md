# Testing Excessive Data Exposure and Sensitive Properties

## Lesson Objectives

An API can authenticate accounts properly, restrict endpoint access accurately, and still expose more information than needed. For example, an employee directory screen may only need **display ID, name, and avatar**, yet the API returns the entire database object—including private email, phone number, internal notes, moderation flags, or account secrets. The frontend UI may hide those fields, but any caller can still read them directly from the HTTP response.

This is **excessive data exposure**. In systems with multiple roles and resources, it is also tied to failing to enforce **property-level authorization**. Protecting the endpoint or merely hiding UI fields is **not enough**: the server must decide which fields each caller may receive before building the response.

This lesson belongs to the **API Security** chapter of the **DEVSECOPS_SAST_DAST** module, combining **SAST** thinking (Semgrep, CodeQL) to trace data paths in code with **DAST** (OWASP ZAP, HTTP/API testing) to observe real responses. After this lesson, you can:

- Distinguish functionally necessary data from sensitive or role-restricted data.
- Explain the relationship among **Excessive Data Exposure**, **Broken Object Property Level Authorization (BOPLA)**, **BOLA**, and **Broken Function Level Authorization (BFLA)**.
- Build response contracts per **operation, principal, role, tenant, and purpose**.
- Detect full-entity serialization bugs, nested object leaks, batch endpoint gaps, GraphQL field leaks, and non-body disclosure channels.
- Write server-side DTO, projection, field-allowlist, and proper authorization examples.
- Build a DAST test matrix with multiple test accounts; inspect JSON/headers and verify each permitted field.
- Triage false positives/false negatives, design regression tests, and integrate into CI/CD with sanitized evidence.

## 1. What Is “Excessive Data Exposure”?

A response exhibits **excessive data exposure** when it contains data that the caller or current feature **does not need and/or is not permitted to know** per the API contract and security policy. Two complementary questions apply:

1. **Data minimization:** Which fields does this feature actually need to function?
2. **Property authorization:** Is this principal permitted to receive those exact fields on this object?

Sample data example:

~~~json
{
  "id": "user-test-101",
  "displayName": "Lan Demo",
  "avatarUrl": "/assets/avatar-demo.png",
  "email": "lan-demo@example.test",
  "phone": "000-000-000",
  "passwordHash": "[REDACTED_TEST_HASH]",
  "mfaSecret": "[REDACTED_TEST_SECRET]",
  "internalRiskScore": 72,
  "supportNotes": "Synthetic note content",
  "tenantId": "tenant-test-a"
}
~~~

A public profile screen may only need **`id`, `displayName`, `avatarUrl`**. An API for the account owner may additionally need **`email`** per business requirements. An authorized support representative may need certain **`supportNotes`**, yet still must never receive `passwordHash`, `mfaSecret`, or recovery tokens.

**Note:** `passwordHash` and `mfaSecret` in this example are redacted dummy values. In real systems, even a password hash is sensitive data and **should not be sent in responses merely because the account owner is logged in**.

### Why Doesn't Hiding Fields in the Frontend Protect Data?

~~~mermaid
flowchart LR
    DB["Database: object has internal fields"] --> API["Backend API"]
    API --> R["JSON response: many fields"]
    R --> UI["UI renders only name + avatar"]
    R --> CLIENT["Caller inspects Network/API response"]
    CLIENT --> LEAK["Excess fields remain observable"]
~~~

Anyone permitted to read the response can use DevTools, an HTTP client, or an SDK to view the full JSON, even if the web app renders only three fields. Therefore, **hiding UI elements or stripping fields in JavaScript after loading is not server-side authorization**.

## 2. Distinguishing Excessive Data Exposure from Other Access Defects

Under **OWASP API Security Top 10 (2019 edition)**, **API3:2019 Excessive Data Exposure** highlighted the risk of APIs returning excessive properties and relying on clients to filter them. In **OWASP API Security Top 10 (2023)**, this category was expanded under **API3:2023 Broken Object Property Level Authorization**, encompassing both **unauthorized property reading** and **unauthorized property writing** (previously listed separately as mass assignment). Do not treat these labels as completely unrelated bugs across all contexts.

| Concept | Protection boundary | Illustrative example |
| --- | --- | --- |
| **Excessive Data Exposure** | Response data vs. actual functional need | `GET /users` returns internal notes even though UI only needs names |
| **BOPLA (property-level)** | Read/write rights per object property | USER reads `internalRiskScore`; or modifies `isAdmin` via body |
| **BOLA (object-level)** | Rights to a **specific object** | User A views User B's private profile |
| **BFLA (function-level)** | Rights to perform a **function/operation** | USER calls an ADMIN-only data export endpoint |
| **Operational sensitive data exposure** | Secrets passing through headers, logs, caches, reports | Tokens or personal data appear in CI logs or error responses |

A single incident can involve multiple layers. If User A reads B's profile **and** B's response contains `mfaSecret`, there are both **object-level** and **property-level** issues. During triage, document both root causes and both impacts so closing one finding does not leave the other unaddressed.

### Returning Extra Fields Does Not Automatically Mean Public Disclosure

If an admin-only endpoint returns extra fields, check whether **admins are actually permitted to see those fields**. If an object contains only intentionally public info, returning a couple of unused fields may be a data minimization, payload size, or API contract issue rather than a sensitive vulnerability. **Evidence, policy, and data sensitivity** determine severity.

## 3. Classifying Properties Before Testing

Establish **data classification** for each property or property group. Do not rely on field names alone: an `email` field can be public in a professional directory yet private in a healthcare system.

| Category | Examples | Principle |
| --- | --- | --- |
| Public | Public `id`, `displayName`, `avatarUrl` | Return only when functionally needed; ensure values do not leak unintended internal identifiers |
| Owner-only | Personal `email`, notification settings, certain contact details | Only verified and authorized principal can read |
| Internal by role | `supportNotes`, processing state, moderation flags | Require specific permissions such as `support:notes:read` |
| Tenant-scoped | Organizational reports, financial metrics | Verify both object and tenant rights before returning |
| Authentication secrets | `passwordHash`, `mfaSecret`, `resetToken`, `apiKey`, `privateKey` | **Never expose in regular profile APIs**, even to owner/admin |
| Sensitive personal identifiers | Government ID numbers, health info, private addresses | Process only per approved purpose, regulation, and authorization |
| Internal technical metadata | `internalFlags`, `fraudScore`, `policyDecision`, debug metadata | Can reveal internal logic or processing state; check policy |

### A Purpose–Property Table

| Operation | Caller | Expected fields | Prohibited fields |
| --- | --- | --- | --- |
| `GET /api/users/{id}/public` | Anonymous or logged-in user | `id`, `displayName`, `avatarUrl` | Private email, support notes, tokens |
| `GET /api/me` | Account owner | `id`, `displayName`, `avatarUrl`, `email` | `passwordHash`, `mfaSecret`, `supportNotes` |
| `GET /api/support/users/{id}` | Authorized SUPPORT on object | `id`, `displayName`, allowed `email`, policy-approved `supportNotes` | `passwordHash`, `resetToken`, `mfaSecret` |
| `GET /api/admin/users` | ADMIN managing list | `id`, status, role per policy | Tokens, keys, sensitive fields unneeded for the job |
| `GET /api/reports/tenant` | Principal with `report:read` in tenant | Approved metrics | Unnecessary personal data, other tenants' data |

**Having the “ADMIN” role does not automatically grant viewing every secret.** Grant access by function, data, and need-to-know; if sensitive security actions are needed, use dedicated audited flows with separate controls.

## 4. Code Paths Prone to Leaking Data When Building Responses

### 4.1. Serializing Raw Database Entities

A pattern worth reviewing:

~~~javascript
app.get("/api/me", requireAuthenticatedUser, async (req, res) => {
  const account = await accounts.findOne({ id: req.auth.userId });
  if (!account) {
    return res.sendStatus(404);
  }

  // RISK: returns entire document including internal properties.
  return res.json(account);
});
~~~

Key takeaway: **authentication is already present**, and `/me` may query only the right user, yet **field-level exposure can still occur**. The collection document may hold `passwordHash`, recovery tokens, fraud controls, support notes, or fields added later.

### 4.2. Object Spread or Generic DTOs

~~~javascript
const response = {
  ...account,
  displayLabel: account.displayName
};
res.json(response);
~~~

Adding `displayLabel` **does not strip existing fields**. Similarly, copying an entire object into a “response DTO” via an automated mapper without specifying fields can pass unintended data to the client.

### 4.3. Nested Relations and Lists

~~~json
{
  "orderId": "order-test-001",
  "status": "created",
  "customer": {
    "id": "customer-test-a",
    "displayName": "Demo A",
    "email": "a@example.test",
    "internalNotes": "Test content"
  },
  "items": [
    {
      "sku": "sample-01",
      "title": "Sample item",
      "supplierInternalCost": 120
    }
  ]
}
~~~

Even if the top-level object has valid fields, **`customer.internalNotes`** or **`items[].supplierInternalCost`** may be excessive disclosure. Response review must be **recursive across objects, arrays, and nested DTOs**, not just top-level keys.

### 4.4. Batch, Export, and Error Endpoints

A list endpoint may use a safe mapper while a CSV export or report download endpoint uses a different serializer; a batch endpoint may return all attributes by default. Also inspect **error responses**: stack traces, object contexts, request headers, or verbose messages can disclose data not meant for clients.

### 4.5. Headers, Redirects, and Caches

The response body is not the only leak channel. Headers like **`Location`**, **`Set-Cookie`**, **`Link`**, custom debug headers, or error metadata can contain identifiers or tokens. Misconfigured CDN/browser/proxy caches can also serve one user's personalized response to someone else.

**`Cache-Control: no-store`** may be appropriate for highly sensitive responses, though cache headers **do not substitute for removing excess fields**. For authorized data, evaluate cache keys, `Vary`, auth, and CDN policies per architecture.

## 5. Remediation Principle: Select Only Fields the Server Intends to Return

The foundational control is a **positive allowlist**: the server explicitly specifies allowed response properties per operation and principal type. Do not use a blocklist of known secrets and permit everything else.

### 5.1. Node.js/Express Fix Using a Response DTO

~~~javascript
function toSelfProfileResponse(account) {
  return {
    id: account.id,
    displayName: account.displayName,
    avatarUrl: account.avatarUrl ?? null,
    email: account.email
  };
}

app.get("/api/me", requireAuthenticatedUser, async (req, res) => {
  const account = await accounts.findOne(
    { id: req.auth.userId },
    {
      projection: {
        _id: 0,
        id: 1,
        displayName: 1,
        avatarUrl: 1,
        email: 1
      }
    }
  );

  if (!account) {
    return res.sendStatus(404);
  }

  res.set("Cache-Control", "no-store");
  return res.json(toSelfProfileResponse(account));
});
~~~

In this example:

- **`req.auth.userId`** must come from a trusted authentication middleware; never read it from client-supplied body/headers.
- **`projection`** limits fields read from MongoDB, reducing unnecessary data flowing into the application.
- **`toSelfProfileResponse`** constructs a new object with an explicit field list, preventing new database fields from leaking into JSON automatically.
- The response is built strictly for the **owner**; retrieving someone else's account requires separate object authorization checks.

This is illustrative code, omitting full connection error handling, ID validation, database indexes, rate limiting, and tenant checks. Projection shrinks in-app data movement but **does not replace authorization**; the server must still ensure the query targets only permitted accounts.

### 5.2. Why Are Blacklists Less Secure?

~~~javascript
// Not recommended: only deletes two currently known properties.
const response = { ...account };
delete response.passwordHash;
delete response.mfaSecret;
res.json(response);
~~~

If next week the database adds **`recoveryCodes`**, **`accessKey`**, or **`fraudDecision`**, this code can automatically expose the new fields via the API. An **allowlist** forces developers to review the contract before exposing any new property.

### 5.3. Do Not Use “String Masking” Instead of Data Restriction

~~~json
{
  "email": "l***@example.test",
  "passwordHash": "[MASKED]",
  "mfaSecret": "[MASKED]"
}
~~~

Masking can fit certain display cases, yet **still emitting secret field names and metadata in responses** usually has no justification. If the user does not need a field, **omitting the field completely** is safer. For sensitive data partially viewable by users, define masking levels and permissions per business policy; avoid applying the same mask across every data class.

## 6. Java/Spring Example: DTOs and Serialization Boundaries

In Java/Spring, returning a **JPA entity** directly from a controller can expose internal properties when Jackson serializes the object. Beyond data leakage, invoking lazy-loaded getters/relationships can trigger performance side effects or reference cycles.

### 6.1. Error-Prone Pattern

~~~java
@RestController
class ProfileController {
    private final UserAccountRepository repository;

    ProfileController(UserAccountRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/api/me")
    UserAccount me(Authentication authentication) {
        // RISK: returns entire entity including internal properties.
        return repository.findByUsername(authentication.getName())
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Account not found"));
    }
}
~~~

Assume the endpoint properly requires login. Even though `authentication.getName()` points to the right account, returning the entity can serialize `passwordHash` or `internalNotes` if getters and mapper configs allow it.

### 6.2. DTO Containing Only Function-Specific Properties

~~~java
public record SelfProfileResponse(
    String id,
    String displayName,
    String avatarUrl,
    String email
) {}

@RestController
class ProfileController {
    private final UserAccountRepository repository;

    ProfileController(UserAccountRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/api/me")
    SelfProfileResponse me(Authentication authentication) {
        UserAccount account = repository
            .findByUsername(authentication.getName())
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Account not found"));

        // Select only fields permitted in the current response.
        return new SelfProfileResponse(
            account.getId(),
            account.getDisplayName(),
            account.getAvatarUrl(),
            account.getEmail()
        );
    }
}
~~~

**Benefits:** the response type explicitly declares its public fields; new entity fields **do not automatically appear** in the API. Distinct DTOs can be defined for public profiles, self profiles, and support operations, each with dedicated authorization.

**Caution:** DTOs do not guarantee safety if developers put secrets inside the DTO or let unauthorized principals invoke the endpoint. Test both **which DTO is serialized** and **authorization paths**. Annotations like `@JsonIgnore` on entities help in some situations, but do not replace clear DTO/response contract design.

### 6.3. Access Policy by Role and Object

If there is an endpoint to read another user's profile:

~~~java
@GetMapping("/api/users/{id}/public")
PublicProfileResponse publicProfile(@PathVariable String id) {
    UserAccount account = repository.findById(id)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND, "Not found"));

    return new PublicProfileResponse(
        account.getId(),
        account.getDisplayName(),
        account.getAvatarUrl()
    );
}
~~~

Assume `PublicProfileResponse` declares only `id`/`displayName`/`avatarUrl` and the endpoint is genuinely authorized to expose these fields publicly. If even the profile's existence is restricted, check **object viewing permission** before returning data. For private profiles or tenant-scoped data, never use public routes as a shortcut around policy.

### 6.4. Managing Serializers and Mappings

- Never assume field names containing `private`, `internal`, or `secret` will be skipped by serializers by default.
- Audit autogenerated getters, record components, Lombok annotations, Jackson annotations, visibility settings, and shared mappers.
- If using `@JsonView` or distinct serializer groups, test the **exact view** per endpoint and avoid accidental fallbacks.
- Do not serialize an entire entity with `ObjectMapper` and strip fields from text afterward; that breaks easily on nested objects.
- If the repository performs early projections, still map to a response DTO rather than returning client-driven dynamic projections directly.

## 7. Property Read Authorization: Beyond Static Allowlists

Some fields are allowed for the owner or SUPPORT, yet forbidden for outsiders. Thus the response contract can vary by **caller**, though you should not blindly return more fields just because a request carries a generic role.

### Example Permission Matrix

| Field | Anonymous | USER viewing others | USER viewing self | Authorized SUPPORT |
| --- | --- | --- | --- | --- |
| Public `id` | Allowed | Allowed | Allowed | Allowed |
| `displayName` | Allowed | Allowed | Allowed | Allowed |
| `avatarUrl` | Allowed | Allowed | Allowed | Allowed |
| Private `email` | No | No | Yes, per policy | Only with appropriate support permission |
| Private `phone` | No | No | Yes, if functionally needed | Only if policy permits |
| `supportNotes` | No | No | No | Only with `support:notes:read` |
| `passwordHash` / `mfaSecret` | No | No | No | No |

This is purely an illustrative matrix. Approved policies are required per data category; protected data can depend on tenant, jurisdiction, purpose, profile state, or the relationship between principal and object.

### Common Mistakes

- **Checking permissions in the UI:** hiding email while the API still returns it.
- **Checking role alone:** SUPPORT has the role, yet is not permitted to view notes from another tenant.
- **Checking object ownership alone:** the owner sees every field, including `passwordHash`.
- **Trusting `fields` query parameters directly:** client passes `fields=secret` and the server returns it without checking each field.
- **Sharing one serializer:** admin and public responses share the same entity, with only the frontend trimming fields.

**Security principle:** object access rights, operation rights, and property rights are **three separate questions** that must all be satisfied before data leaves the server.

## 8. Dynamic Fields, Field Selectors, and Sparse Fieldsets

Many APIs let clients select fields to save bandwidth:

~~~http
GET /api/users/user-test-101?fields=id,displayName HTTP/1.1
Host: staging-api.example.test
Authorization: Bearer REDACTED_TEST_TOKEN
~~~

This feature is **safe only if the server restricts selection to the field set the principal is already permitted to read**. Risk arises when requests become dynamic projections without permission checks:

~~~javascript
// RISK: client decides every returned field.
const selected = String(req.query.fields || "").split(",");
const projection = Object.fromEntries(selected.map((field) => [field, 1]));
const account = await accounts.findOne({ id: req.params.id }, { projection });
res.json(account);
~~~

This example also risks reading the wrong object if `req.params.id` is not authorized.

### Better Design

1. The server computes **`allowedFields`** from the verified operation, principal, and object.
2. The client may request only a subset of `allowedFields`.
3. Unpermitted fields must be rejected or handled per contract, never read and filtered on the frontend.
4. Projections/database queries include only permitted fields.
5. Final DTOs/serializers still enforce an **allowlist**, never returning new properties by default.
6. Every API version or route alias enforces an equivalent policy.

~~~javascript
const publicFields = new Set(["id", "displayName", "avatarUrl"]);
const selfFields = new Set(["id", "displayName", "avatarUrl", "email"]);

function chooseFields(requested, isSelf) {
  const allowed = isSelf ? selfFields : publicFields;
  const values = requested === undefined
    ? [...allowed]
    : String(requested).split(",").map((value) => value.trim());

  if (values.length === 0 ||
      values.some((field) => !allowed.has(field))) {
    return null;
  }
  return [...new Set(values)];
}
~~~

This function only illustrates **selecting permitted fields**. Real applications must compute `isSelf` from server-verified principal/object data—never from a client-supplied flag—and bound the length/complexity of the `requested` list.

## 9. GraphQL: Clients Select Fields, Yet the Server Remains Responsible

GraphQL lets clients request specific fields. This **does not automatically solve data exposure**: the server must control which fields exist in the schema, which resolvers run, and what each principal may read.

### 9.1. Schema with Sensitive Fields

~~~graphql
# Illustrative schema needing review.
type User {
  id: ID!
  displayName: String!
  email: String
  internalNotes: String
  mfaSecret: String
}

type Query {
  user(id: ID!): User
}
~~~

If `User` exposes **`mfaSecret`** and resolvers/default field resolution return it to unauthorized clients, severe leakage occurs. **Hiding fields in GraphQL Playground or the frontend UI does not protect resolvers.**

### 9.2. Safer Design

- **Do not expose `mfaSecret`/`passwordHash`/`resetToken`** in GraphQL schemas meant for ordinary clients.
- Enforce **field authorization** at the resolver/policy layer for `email`, `internalNotes`, and tenant-scoped fields.
- If using separate schemas/types for different data classes, avoid auto-exposing entire entities.
- For unauthorized fields, enforce denial/null/error behavior per the defined GraphQL contract; ensure errors never leak secret values.
- Inspect **nested traversal, fragments, aliases, batching, and list queries**: a sensitive field can be requested through multiple paths.
- Set appropriate depth/complexity/request limits for resource protection, though these **do not replace field authorization**.

**Disabling introspection is not a field-level access control.** It may alter schema discoverability in an environment, yet resolvers must still enforce policy.

### 9.3. Simple Verification Query

~~~graphql
query TestPublicUser {
  user(id: "user-test-101") {
    id
    displayName
    email
    internalNotes
  }
}
~~~

Run queries like this only with **authorized test accounts/objects**. Policy expectation: unauthorized fields must **not return sensitive values** to regular users; the system may reject the query/field per contract. Never use queries containing real secrets or rely on the frontend simply not requesting that field.

## 10. Channels Beyond the Main JSON Body

### 10.1. List and Search Endpoints

A `GET /users/{id}` endpoint might use a proper DTO while `GET /users?search=` uses a generic MongoDB/JPA entity. Audit lists, searches, filters, pagination, sorting, batch endpoints, and bulk exports.

**Do not inspect one URL and infer all related operations are safe.**

### 10.2. Reports, CSV, and File Downloads

Reporting APIs may serve the same data as CSV, Excel, PDF, or file downloads. Each format can use a different mapping path and accidentally add private columns. This lesson focuses on **returned properties**, yet exports are still a form of response requiring data minimization and authorization.

### 10.3. Authentication, Validation, and Debug Errors

Error messages like “User not found: [serialized full object]” or logs exposed via debug endpoints can leak sensitive fields. Test both **success and error paths**, including parse failures and `400/401/403/404/500`, without attempting destructive errors or overload.

### 10.4. Caches and Shared Intermediaries

A profile response may be cached under a key that omits the principal, then served to another user. This is not merely “extra fields” but **cross-user data leakage via caching**. Check auth-aware caching and `Cache-Control` policies for private data.

### 10.5. Logs and Scanning Tools

Over-capturing raw HTTP traffic for analysis can also leak data into **CI artifacts, ZAP history, HARs, bug trackers, or observability tools**. Enforce redaction, TTL retention, report-access RBAC, and minimal evidence. Never copy real secrets into tickets just to prove a finding.

## 11. DAST Testing: Planning Before Sending Requests

DAST inspects **actual responses from the running application**. For excessive data exposure, the hard part is rarely sending requests—it is defining **which fields should not appear**. A scanner sees JSON, yet **cannot automatically know the business policy for every field**.

### 11.1. Prerequisites

- Approved **isolated staging** environment, host, port, endpoints, methods, and test window.
- **Synthetic data** populated in the testable fields so leakage can be verified; never use real data.
- Test accounts for **anonymous, user A, user B, SUPPORT, or ADMIN** per policy.
- Table of **allowed/denied** fields per operation and principal.
- Valid passing baseline requests with test accounts to distinguish `401/403` setup failures.
- RPS, concurrency, request budget, timeout limits, and stop conditions if system impact occurs.
- Prevent scanners from following redirects to third-party domains; never use production keys.

### 11.2. Contract Reference Matrix

| Case | Principal | Operation | Test data | Must include | Must not include |
| --- | --- | --- | --- | --- | --- |
| E-01 | Anonymous | `GET /users/A/public` | User A | `id`, `displayName`, `avatarUrl` | `email`, notes, secrets |
| E-02 | User A | `GET /api/me` | User A | `id`, `displayName`, `email` | `passwordHash`, `mfaSecret` |
| E-03 | User A | `GET /users/B/public` | User B | public fields | B's `email`, B's `phone`, B's notes |
| E-04 | Permitted SUPPORT | `GET /support/users/A` | User A | approved support fields | authentication secrets |
| E-05 | ADMIN lacking support permission | `GET /support/users/A` | User A | response per policy | `supportNotes` if unpermitted |
| E-06 | User A | `GET /users/A?fields=internalNotes` | User A | reject field or request per contract | `internalNotes` value |
| E-07 | User A | GraphQL `user(id:B)` | User B | public fields if allowed | private `email`, notes, secrets |
| E-08 | User A | `GET /orders/mine` | Order A with nested user | expected fields in order and nested user | nested `supportNotes`, `supplierCost` |

**Important:** the fields and endpoints above are examples. If actual policy treats email as public, the conclusion changes; if B's profile itself is private, E-03 must reject **the entire object**. Never use a hypothetical matrix to expand access rights.

## 12. Hands-On HTTP/JSON Verification

### 12.1. Valid Request on a Test Account

~~~http
GET /api/me HTTP/1.1
Host: staging-api.example.test
Authorization: Bearer REDACTED_TEST_TOKEN_A
Accept: application/json
~~~

Safe sample response per contract:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "user-test-101",
  "displayName": "Lan Demo",
  "avatarUrl": "/assets/avatar-demo.png",
  "email": "lan-demo@example.test"
}
~~~

Response needing review:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "user-test-101",
  "displayName": "Lan Demo",
  "email": "lan-demo@example.test",
  "passwordHash": "[REDACTED_TEST_HASH]",
  "mfaSecret": "[REDACTED_TEST_SECRET]",
  "internalRiskScore": 72
}
~~~

The values above are **synthetic data**. In the second response, you do not need to prove unauthorized login to conclude the server exposed sensitive properties to the client. Still, verify data classification, principal, and deployed revision before finalizing risk severity.

### 12.2. Reading Results Across Three Dimensions

1. **Object:** Is the request authorized to access this user/tenant/resource?
2. **Operation:** Is the principal permitted to invoke this endpoint or query type?
3. **Property:** Within an authorized object, is each field/nested field permitted for this principal and current purpose?

For example, the same **`200 OK`** status may be valid for `GET /api/me`, while the response still violates **property-level** policy by including `passwordHash`.

### 12.3. Field Presence vs. Masked Values

| Observation | What can be concluded? |
| --- | --- |
| JSON **lacks** the secret field | Matches field-exclusion contract; still check other routes |
| Secret field is `null` | No value in current sample; does not prove it won't leak when populated in DB |
| Secret field is `"[MASKED]"` | Masking is applied; check if field presence is necessary and enforced on all paths |
| Field holds real sensitive test value | Strong evidence of field leak if principal is unauthorized |
| Public field contains Tenant B data | Investigate BOLA/tenant authorization |
| `401/403` due to missing credentials | Authenticated properties have not been tested yet |

For reliable verification, fixtures should hold **non-empty synthetic values** in target properties, and evidence can be recorded as **field names + booleans/appropriate non-reversible hashes** rather than storing raw secret contents.

## 13. Using OWASP ZAP in API Property Testing

**ZAP** is useful for proxying and inspecting requests/responses, importing OpenAPI, spidering, and running web/API checks in authorized environments. However, **field-level authorization** usually requires tests aware of **contracts and roles**; do not assume default passive or active scans automatically recognize every unneeded field.

### Recommended Workflow

1. Define the context with approved **scheme/host/path/method**.
2. Import OpenAPI matching the exact staging build, or record requests from a valid test client.
3. Create separate sessions for user A, user B, and support roles; do not use an admin token for everything.
4. Run a low-impact baseline like `GET /api/me` and verify the real principal.
5. Capture HTTP History; inspect **response bodies, headers, nested JSON, error responses, and caches**.
6. Compare every field against the contract, not just status, severity, or endpoint names.
7. Test approved field selectors/GraphQL queries; never access unauthorized real data.
8. Monitor `401/403/429/5xx`, latency, request usage, and signs of session loss.
9. Export redacted evidence, recording role, revision, tool version, endpoints, and untested scope.

### Passive Scanning vs. Active Scanning

- **Passive scan** analyzes recorded messages; it does not automatically know every business-sensitive property.
- **Spider/API exploration** generates discovery requests, even when paired with passive analysis; keep budgets and scope limits active.
- **Active scan** sends additional test requests; on write APIs or sensitive fields, enable only when approved with safe fixtures.
- **API contract / authorization tests** supply exact oracles for which fields are permitted per principal.

An alert like “sensitive information in response” is a clue, yet deciding whether a **field is actually sensitive and returned against authorization** depends on the specific data, policy, and application.

## 14. Automated Response Verification with Allowlists

A test checking only **absence of `passwordHash`** easily misses a newly added field such as `recoveryCodes`. Use an **exact allowlist** for responses or schemas with explicit policies for additional properties.

### 14.1. Jest/Supertest on the Owner Endpoint

~~~javascript
// Jest/Supertest example: app and test tokens exist in CI environment.
test("self profile returns only approved properties", async () => {
  const response = await request(app)
    .get("/api/me")
    .set("Authorization", "Bearer " + TEST_USER_A_TOKEN)
    .expect(200);

  const allowed = ["avatarUrl", "displayName", "email", "id"];
  expect(Object.keys(response.body).sort()).toEqual(allowed);

  expect(response.body.id).toBe("user-test-101");
  expect(response.body).not.toHaveProperty("passwordHash");
  expect(response.body).not.toHaveProperty("mfaSecret");
  expect(response.body).not.toHaveProperty("supportNotes");
});
~~~

This example test should be integrated into the project; **`TEST_USER_A_TOKEN`** comes from fixtures/secret stores, never committed. Comparing the **exact key set** works well for tightly controlled contracts; if the API has optional fields or versioning, design the schema/allowlist accordingly.

### 14.2. Recursive Nested JSON Test

~~~javascript
function collectPropertyPaths(value, prefix = "") {
  if (Array.isArray(value)) {
    return value.flatMap((item) => collectPropertyPaths(item, prefix + "[]"));
  }
  if (value === null || typeof value !== "object") {
    return [];
  }
  return Object.entries(value).flatMap(([key, nested]) => {
    const path = prefix ? prefix + "." + key : key;
    return [path, ...collectPropertyPaths(nested, path)];
  });
}

test("order response excludes internal nested fields", async () => {
  const response = await request(app)
    .get("/api/orders/mine")
    .set("Authorization", "Bearer " + TEST_USER_A_TOKEN)
    .expect(200);

  const paths = collectPropertyPaths(response.body);
  expect(paths).not.toContain("orders[].customer.supportNotes");
  expect(paths).not.toContain("orders[].items[].supplierInternalCost");
});
~~~

**Note:** the path-collection helper illustrates nested fields, yet production tests should validate the **full schema per object type**, including branches absent from a minimal fixture. If the API returns a root array or another structure, adjust expectations and test data so nested paths are genuinely exercised.

### 14.3. JSON Schema or OpenAPI Response Validation

A response schema can specify explicitly:

~~~json
{
  "type": "object",
  "required": ["id", "displayName"],
  "properties": {
    "id": { "type": "string" },
    "displayName": { "type": "string" },
    "avatarUrl": { "type": ["string", "null"] }
  },
  "additionalProperties": false
}
~~~

In **JSON Schema**, `additionalProperties: false` forbids extra keys on **the current object being checked**; to check nested objects, define schemas at each nested level. With OpenAPI 3.0, `nullable` syntax differs from modern JSON Schema/OpenAPI 3.1: choose the dialect/schema matching your tool.

**Important:** declaring a schema in OpenAPI **does not automatically ensure the server returns only those fields**. Runtime/contract tests are required; documentation properties like `readOnly`/`writeOnly` also do not substitute for real property authorization.

### 14.4. Caller-Matrix Testing

A complete test suite should include:

- Anonymous → public DTO.
- User A → self DTO.
- User A → public DTO of user B, if permitted.
- User A → cannot read private DTO of B.
- Authorized SUPPORT → approved support fields.
- Unauthorized or cross-tenant SUPPORT → cannot read notes.
- ADMIN → only authorized fields, never authentication secrets.
- Field selectors or GraphQL queries → cannot expand fields beyond policy.

Checking only status codes and endpoint names while ignoring **the returned key set** misses many excessive data exposure bugs.

## 15. SAST: Where Semgrep and CodeQL Can Help

SAST does not observe live staging responses directly, yet helps locate **paths from entities/secrets to HTTP/serialization outputs**.

### 15.1. Source, Propagation, and Sink

| Location | Examples | What to inspect |
| --- | --- | --- |
| Source | Database entities, tokens/credentials, objects with PII | Which properties are sensitive under data classification? |
| Propagation | DTO mappers, object spread, mapping tools, nested relations | Does it copy fields too broadly or check permissions? |
| Sink | `res.json`, Spring controller returns, GraphQL field resolvers, file exports | Which properties ultimately get serialized? |
| Guard | Allowlist DTOs, projections, field permissions, authz policies | Applied on the right operation and across every call path? |

### 15.2. Suggested Semgrep Review Rule

~~~yaml
rules:
  - id: demo.javascript.response-entire-object
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Direct object return via res.json detected.
      Check whether the object contains internal/secret fields;
      use an allowlist DTO and verify property-level authorization.
    pattern: res.json($DATA)
    metadata:
      category: security
      confidence: LOW
      cwe:
        - "CWE-200: Exposure of Sensitive Information to an Unauthorized Actor"
~~~

This rule is **intentionally broad for learning triage**: `res.json` with safely mapped objects still matches; it does not know which fields are sensitive or allowed. Therefore, **do not use it as vulnerability proof or an immediate blocking gate**. To improve precision, write rules inspecting how responses are built (e.g., entity spreads/direct entity returns), use taint/dataflow where supported, and combine with API schemas.

### 15.3. CodeQL and Interprocedural Review

With properly modeled queries/languages, CodeQL can help trace sensitive data flowing through mappers/controllers/serializers or unsafe patterns. However, static analyzers **do not inherently know** which emails are public, which SUPPORT users have note permissions, or what JSON a custom serializer emits at runtime.

Finding review workflow:

1. Correct repository, commit, build, and rule version?
2. Which policy classifies the field as sensitive?
3. Does dataflow actually run from entity/secret through mapper to real response?
4. Are DTOs/projections and field authorization present along the path?
5. Do other serializers or routes behave differently?
6. Has the HTTP response been verified with appropriate accounts/fixtures?

**Do not treat zero SAST findings as proof of no excessive data exposure**; these bugs belong to data contracts and business context, not always detectable by syntax patterns.

## 16. Reading Findings, Handling False Positives, and Prioritizing Remediation

Suppose a DAST/API test log reports:

~~~text
Environment    : isolated staging
Revision       : sample-deploy-sha
Operation      : GET /api/me
Principal      : user-test-A
Finding        : sensitive object properties in API response
Observed keys  : id, displayName, email, passwordHash, mfaSecret
Expected keys  : id, displayName, email
Evidence       : sanitized JSON keys + trace/request ID
Status         : needs verification
~~~

### Verification Workflow

1. **Verify target:** Did the request reach the intended backend/revision, rather than a mock or old build?
2. **Verify principal:** Does the token/cookie belong to `user-test-A`? Did the scanner unintentionally attach admin credentials?
3. **Check fixture:** Do fields have non-empty values in test data, or only appear as schema keys?
4. **Check policy:** Is that field permitted for this principal/function?
5. **Check response:** Is the field in the **actual body**, headers, nested objects, or merely named in a schema?
6. **Trace code path:** controller → service → repository → DTO/serializer → response.
7. **Assess impact:** authentication data, PII, cross-tenant, internal metadata, cache, or public disclosure?
8. **Propose fix:** allowlist DTOs, field authorization, projections, and thorough tests.
9. **Retest:** run the exact request on the patched commit and compare keys/data across multiple principals.
10. **Close with evidence:** record conclusion, owner, scope, unscanned gaps, and redacted links.

### Conclusion Statuses

| Status | Criteria |
| --- | --- |
| **True positive** | Sensitive/unpermitted property actually appears in the test principal's response |
| **False positive** | Rule mistook field names in docs/schemas as returned fields; or field is proven public per policy |
| **Needs information** | Unclear principal, data classification, actual response, or policy |
| **Duplicate** | Two scanners report the same property, same endpoint, same root cause |
| **Risk accepted** | Verified risk accepted by authorized owner with conditions/expiration |

**False positive does not mean “low risk”**. A private email leaked to a small unauthorized group is still a real finding, even if prioritized below exposing `mfaSecret` to everyone.

### Prioritizing by Impact

Typically, **secret keys, authentication credentials, sensitive personal data, financial info, or cross-tenant data** take higher priority than an extra public UI field. Yet every decision still depends on reachability, affected object count, sensitivity, scope, and verified compensating controls. Tool severity is **triage input**, not an automatic verdict.

## 17. Integrating Property Checks into CI/CD

~~~mermaid
flowchart LR
    A["Commit / pull request"] --> B["Semgrep / CodeQL: serialization and field flow"]
    B --> C["Unit: DTO + mapping + allowlist"]
    C --> D["Build / deploy staging"]
    D --> E["A/B fixtures and role principals"]
    E --> F["API contract tests: field + object + function"]
    F --> G["ZAP / DAST within approved scope"]
    G --> H["Triage, coverage, and policy gate"]
    H --> I["Fix / retest / cleanup"]
~~~

| Step | Check | Evidence |
| --- | --- | --- |
| PR/SAST | Direct entity returns, object spread, unsafe serializers, or unguarded GraphQL fields | Rule ID, file/line, commit |
| Unit test | Exact DTOs, secrets do not appear automatically when fields are added to entities | Key sets/schemas and mapper tests |
| Integration/API test | Role/tenant/user A–B, public/private endpoints, nested fields | Sanitized responses, expected/observed |
| Staging DAST | HTTP headers/bodies, errors, cache, real operations | Target, tool version, coverage, request ID |
| Gate | Do verified findings exceed policy? | Decision, owner, priority, and time-bound exceptions |
| Retest | Closes root cause without breaking valid functions | Multi-role results on new commit |

### Keep Statuses Unambiguous

- **COMPLETED_NO_FINDINGS:** no defects found within scanned/tested scope; not a guarantee that the whole API is secure.
- **COMPLETED_WITH_FINDINGS:** alerts require triage, data verification, and authorization checks.
- **INCOMPLETE_AUTH:** scanner could not access operations requiring test accounts.
- **INCOMPLETE_COVERAGE:** missing roles, API versions, nested responses, GraphQL, or export formats.
- **FAILED_TOOL_OR_ENV:** tool/environment failure, not a passing security test.
- **STOPPED_FOR_SAFETY:** halted due to overload, scope breach, or unplanned data mutation.

A red contract test caused by a new field in the response does not automatically signify a critical flaw, yet it is a **mandatory review signal** before publishing that field. Conversely, if the new field is `passwordHash` or a token, handle it at high sensitivity even if the frontend ignores it.

## 18. Exercise: Public Profile, Self Profile, and Support

A staging app exposes three endpoints:

~~~text
GET /api/users/{id}/public
GET /api/me
GET /api/support/users/{id}
~~~

Policy: public may see only `id`, `displayName`, `avatarUrl`; owner may additionally see `email`; SUPPORT with `notes:read` may see `supportNotes` for objects within support scope. No endpoint may return `passwordHash` or `resetToken`.

Hypothetical results:

~~~text
T1 Anonymous GET /users/A/public
   -> 200; keys: id, displayName, avatarUrl, email

T2 User A GET /api/me
   -> 200; keys: id, displayName, avatarUrl, email, passwordHash

T3 User A GET /users/B/public
   -> 200; keys: id, displayName, avatarUrl

T4 SUPPORT with notes:read GET /support/users/A
   -> 200; keys: id, displayName, email, supportNotes

T5 SUPPORT without notes:read GET /support/users/A
   -> 200; keys: id, displayName, email, supportNotes

T6 User A GET /api/me?fields=id,resetToken
   -> 200; keys: id, resetToken
~~~

### Questions

1. What does T1 violate if private email is not public?
2. Is T2 safe because User A is viewing themselves?
3. Does T3 prove the entire authorization mechanism is correct?
4. How should T4 and T5 be distinguished?
5. Can T6 be fixed by removing the `fields` parameter from the frontend?
6. Which tests would you add to prevent regression when new database fields are added?

### Reference Answers

| Scenario | Analysis | Remediation |
| --- | --- | --- |
| **T1** | Public endpoint returns `email` outside contract | Use `PublicProfile` DTO with only public fields |
| **T2** | `passwordHash` remains a secret, not for self-profile APIs | Exclude from DTO and serializer, add deny test |
| **T3** | Only proves one case returns public fields properly | Also test object authorization, other roles, other routes, and nested data |
| **T4** | SUPPORT with `notes:read` in scope may view notes | Document policy and verify object is within scope |
| **T5** | SUPPORT lacking `notes:read` still seeing notes is a BOPLA suspect | Enforce server-side field authorization |
| **T6** | Client requesting `resetToken` is a bug if accepted by server | Field selector must intersect with principal-specific allowlist, never fix in UI |

To prevent regressions, add **contract tests comparing key sets**, schemas with `additionalProperties: false` on stable objects, role-based property tests, and serializer checks whenever entities/schemas change.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning entities/database documents directly | New fields or secrets leak automatically | Allowlist DTOs + projections |
| Hiding fields in the frontend | Data remains in HTTP responses | Filter and authorize on the server |
| Only deleting `passwordHash` from objects | Misses `mfaSecret`/`recoveryCodes` or new fields | Explicitly select each permitted field |
| Assuming admins may view all fields | Exposes secrets unnecessary for business | Property-level permissions, least privilege |
| Checking only object ID | Still returns internal fields on permitted objects | Separate property-level authorization |
| Checking only top-level JSON | Misses nested notes/costs | Recursive schema checks |
| Letting clients choose arbitrary `fields`/projections | Clients can request internal fields | Server-side allowlist intersection/validation |
| Treating GraphQL client field selection as security | Resolvers return unauthorized fields if queried | Minimal schemas and field-level checks |
| Believing disabling GraphQL introspection suffices | Resolvers still serve fields | Enforce authorization in resolvers/services |
| Checking only HTTP `200/403` | Unknown whether body carries forbidden fields | Compare response keys and synthetic content |
| Concluding safe because DAST saw no alerts | Scanners lack business data-need context | API contract tests and SAST/triage |
| Testing only `GET /me` | Misses lists, exports, errors, batches, caches | Inventory all operations and formats |
| Storing raw sensitive responses in CI | Data leaks via artifacts/logs | Redact, RBAC, retention, and minimize evidence |
| Suppressing because UI doesn't render the field | Server-side risk remains unaddressed | Verify response and fix serializer/DTO |

## 20. Checklist Before Closing a Finding

**Contract and authorization**

- [ ] Explicit allowed field list per operation, role, principal, and object type.
- [ ] Public, private, internal, and secret data classified per business rules.
- [ ] Object-level, function-level, and property-level authorization checked where relevant.
- [ ] `passwordHash`, tokens, `mfaSecret`, or equivalent secrets never returned in standard APIs.
- [ ] Field selectors, GraphQL resolvers, and nested responses do not escalate access.

**Source code and serialization**

- [ ] No full serialization of entities/documents containing unpermitted fields.
- [ ] Response DTOs/mappers use positive allowlists, not merely stripping a few secrets.
- [ ] Projections and field authorization execute before returning responses.
- [ ] Lists/searches/batches/exports, errors, headers, and caches inspected where relevant.
- [ ] Tests cover new entity fields and public/self/support DTOs.

**DAST and operations**

- [ ] Tested in an authorized environment with synthetic accounts and data.
- [ ] Role/tenant matrix, expected keys, and actual responses documented per case.
- [ ] Scanner actually logged in as the right principal and hit the target deploy.
- [ ] Bodies, nested JSON, headers, and alternate outputs checked; not just HTTP status.
- [ ] Minimal evidence saved with credentials/sensitive data redacted.
- [ ] Load, request caps, duration, redirects, and stop conditions enforced.

**Handover**

- [ ] Finding includes tool/rule version, commit, endpoint, principal, field, policy, and evidence.
- [ ] Clear justification for true positive/false positive/duplicate/needs information.
- [ ] Owner, priority, remediation plan, and multi-role regression tests assigned.
- [ ] Unauthenticated or low-coverage scans are not marked PASS.
- [ ] Retest confirms prohibited fields **no longer appear in responses** on the fixed build.

## Key Takeaways

**API response security is not merely returning HTTP 200 to the right caller.** After verifying a user may access a **function** and an **object**, the server must decide **which individual properties are allowed to leave the system**. Use **allowlist-based DTOs and projections, field-level authorization, schema/contract tests, and role-based test data**, rather than serializing full entities and hoping the frontend hides fields. Semgrep/CodeQL help trace sensitive data paths to serializers; ZAP and API tests verify real JSON/headers on staging. Verdicts and CI/CD gates must rest on policy, evidence, and coverage while protecting sensitive data inside test reports themselves.
