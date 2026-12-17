# Boundaries Between Client and Server

## 1. A Hidden Button Is Not a Security Boundary

In a learning platform, students log in and view their grades. The UI only displays the **Export class gradebook** button to instructors. A student opens browser developer tools, spots the HTTP request used to download the report, and submits it directly:

```http
POST /api/courses/course-42/exports HTTP/1.1
Content-Type: application/json

{"format":"csv","tenantId":"school-b","role":"teacher"}
```

If the server relies on the export button only being shown to instructors, or trusts the `role` and `tenantId` fields sent by the client, the student can request unauthorized actions. The flaw is not that the user "knew" the API; **the flaw is that the server handed security authority to data outside its trust domain**.

**The client–server boundary** is the trust boundary where data, commands, and authentication information move from a user-controlled application/device into server-managed systems. Across that boundary, the server must determine **who is calling, what they want to do, on which resource, whether inputs are valid, and whether the action is allowed at this time**.

This applies to browsers, mobile apps, desktop apps, API clients, custom scripts, tampered devices, and even frontends published by the organization itself. The UI supports user experience, while **the server enforces the system's security invariants**.

This lesson belongs to the **Trust boundaries** chapter, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. The topic connects directly to **least privilege, secure defaults, defense in depth, fail secure, attack surface reduction, and pre-deployment architecture design review**.

### Learning objectives

After this lesson, you will be able to:

1. Explain why **the client must be treated as an untrusted source** for all server-side security decisions.
2. Distinguish **authentication, authorization, input validation, CSRF protection, CORS, and TLS channel protection**.
3. Design requests to flow through an ordered chain of controls with no bypass paths.
4. Verify permissions based on **verified identity – action – resource – tenant – context**, rather than self-declared fields.
5. Spot risks in cookies, tokens, uploads, URLs, proxies, internal APIs, and responses containing sensitive data.
6. Build a test matrix covering allow paths, denials, dependency failures, and side effects across the boundary.

## 2. What Can the Client Control?

A practical assumption in threat modeling is: **users can modify any data originating from devices or environments they control**.

For example:

- Modifying request bodies, query strings, path parameters, headers, HTTP methods, and API call order.
- Completely bypassing the frontend and sending HTTP directly from a custom program.
- Altering running JavaScript, local storage, application memory, or cached data.
- Re-enabling a UI-hidden button or changing the value of a `disabled` field.
- Replaying old requests, sending duplicates, skipping steps, or calling endpoints out of sequence.
- Using a valid token/session to request **actions that identity is not permitted to perform**.
- Submitting files, JSON, URLs, or data formatted differently from what the normal UI allows.

**Do not assume** the client can forge cryptography or know server secrets, yet never assume the client is honest just because the organization shipped the software. A sound design stops unauthorized actions even when the client can be completely modified.

### Data sources and trust levels

| Information | Can the client self-declare it? | Safe server-side usage |
| --- | --- | --- |
| `courseId`, `reportId`, `submissionId` | Yes | Only a **requested identifier**; must look up resource and verify permissions |
| `tenantId`, `organizationId` | Can be sent | Do not use as proof of tenant membership; determine from identity, relationships, and trusted data |
| `role`, `isAdmin`, `skipAuth` | Can be forged | Never accept as an authorization decision |
| `price`, `score`, `ownerId`, `status` | Can be altered | Accept only allowed fields; compute or validate business rules server-side |
| Session cookie or bearer token | Client can carry or steal | Must validate validity, expiry, scope, and state per policy |
| User-Agent, IP via self-declared headers | Can be changed/indirect | Use for observability/rate limits from normalized sources; never treat as identity proof |
| Self-declared filename, MIME type, size | Can be altered | Independently validate at server within limits and safe file handling |
| `Origin`, `Referer` | May appear or be absent per client | Helpful for browser request checks; never replaces caller authentication |
| Data looked up from authoritative server stores | Not client-controlled | Usable in authorization after verifying source and appropriate freshness |

**Trusted data does not mean data is always right.** A server-side assignment table still needs change permissions, consistency, and revocation state management. Yet its authoritative provenance differs fundamentally from a caller-declared `role`.

## 3. Draw the Trust Boundary Before Writing Controllers

### Typical flow diagram

```mermaid
flowchart LR
    C["Browser / Mobile / API client<br/>Untrusted domain"] -->|"HTTPS: bytes, cookie, token"| E["Edge / Reverse proxy"]
    E --> A["API: authentication and input checks"]
    A --> P["PEP / PDP: resource-level permissions"]
    P --> D[("Identity, assignments, policy stores")]
    A --> U["Business use case"]
    U --> R[("Tenant-scoped data")]
    U --> Q[("Job queue")]
    Q --> W["Worker: independent scope check"]
    W --> R
    W --> O[("Private report storage")]
    C --> T["Download API: permission check"]
    T --> O
```

This diagram contains multiple boundaries: **client → edge**, **edge → API**, **API → data**, **API → queue → worker**, and **download API → object storage**. In this lesson the primary boundary is client–server, but controls at the first boundary **must not replace** downstream controls.

### Where should a sensitive request pass?

```text
Request from client
   ↓
Size/rate limits, channel protection, and routing
   ↓
Decode request with bounded parser; validate schema and format
   ↓
Authenticate identity from valid credentials
   ↓
If using auto-sent cookies: CSRF control for state-changing operations
   ↓
Load resource from trusted source, bind tenant/context
   ↓
Authorize on actor + action + resource + context
   ↓
Verify business invariants and current state
   ↓
Execute with minimal infrastructure privileges
   ↓
Filter response, log appropriate events, expose no out-of-scope data
```

This sequence is a review model; exact middleware order varies by framework and endpoint specifics. What matters is that **no path reaches sensitive operations before mandatory conditions are verified**.

## 4. How Does Authentication Differ from Authorization?

**Authentication** answers "which identity is this?". **Authorization** answers "is that identity allowed to perform this action on this resource in this context?".

For example, instructor An is validly logged in, yet is only allowed to view class X and not allowed to edit grades for class Y. A valid login session **does not grant permission** for every `courseId` An submits.

| Question | Evidence needed | Control |
| --- | --- | --- |
| Who is calling? | Verified, still-valid credentials | Session/token validation |
| Which tenant do they belong to? | Identity–tenant relationship or trusted source | Tenant binding |
| What do they want to do? | Server-determined action from route/use case | Policy/action mapping |
| Which resource are they acting on? | Record looked up by ID and scope | Object lookup |
| Are they permitted? | Roles, ownership, assignments, state, and policy | Object-level authorization |
| When? | Permission validity, session, state, and revocation rules | Freshness/expiry checks |

### IDOR/BOLA: having an ID does not mean having permission

**Insecure Direct Object Reference (IDOR)** or **Broken Object Level Authorization (BOLA)** vulnerabilities occur when an API uses a caller-supplied `recordId` to read/edit records without checking permissions on **that specific record**.

Example:

```http
GET /api/students/student-100/grades
GET /api/students/student-101/grades
```

Access to the second record must not be allowed just because the caller changed a number in the URL. The server must check whether the caller is the student themselves, an assigned instructor, or holds a corresponding business role.

Hard-to-guess paths, random UUIDs, or hiding buttons in the frontend do not substitute for object-level authorization.

## 5. Determining the Tenant from an Authoritative Source

Multi-tenant platforms carry high risk when clients self-select context via JSON:

```json
{
  "tenantId": "school-b",
  "courseId": "course-42",
  "action": "grades.export"
}
```

The server must not conclude "we are in school-b" solely because the request says so. Valid design approaches include:

1. The session or authenticated identity is bound to the selected tenant per server rules.
2. If a user belongs to multiple tenants, the server verifies **membership and permissions in the requested tenant** before establishing context.
3. Resource queries must ensure the resource belongs to the verified tenant.
4. Any read/write operation is constrained by the actor–action–resource relationship.

### Example matrix

| Caller | Resource | Action | Expectation |
| --- | --- | --- | --- |
| Student A | Own submission in tenant A | View | ALLOW conditionally |
| Student A | Another student's submission in tenant A | View | DENY if unauthorized |
| Instructor A | Assigned class in tenant A | Export grades | ALLOW |
| Instructor A | Another class in tenant A | Export grades | DENY |
| Instructor A | Class in tenant B | Export grades | DENY |
| Authorized admin | Resource in valid admin scope | Administer | ALLOW conditionally, audited |

**Query correctness must be verified with fixtures containing real data across multiple tenants.** A request using a non-existent ID that returns `404` does not prove the system blocks cross-tenant access.

## 6. Validating Input Data at the Right Boundary

Client-side validation makes data entry convenient, but any rule residing only in JavaScript can be bypassed. The server must check **structure, types, ranges, lengths, and business constraints**.

### Two distinct levels of validation

**Syntactic/structural checks:**

- Valid JSON, required fields, and disallowed fields.
- `string/number/boolean` types, length limits, enum values.
- Body size, array element counts, nesting depth, and encoding.
- Date formats, IDs, filenames, numeric values, and upload limits.

**Semantic/business checks:**

- Does `courseId` exist, belong to the right tenant, and match an assigned class?
- Is the assignment open for submissions or locked?
- Are scores within range and in an editable state?
- Does `fileId` belong to the caller's submission?
- Is exporting data permitted at the current time and under current rules?

The two levels complement each other. A UUID-formatted `courseId` **does not prove permission**; conversely, proper authorization does not automatically make JSON parsers or uploaded files safe.

### Mass assignment / overposting

If the server binds the entire request body directly onto an entity, callers can send fields the UI never displays:

```json
{
  "displayName": "New Instructor",
  "isAdmin": true,
  "tenantId": "other-school",
  "accountStatus": "APPROVED"
}
```

Instead of auto-saving every field, **allowlist the attributes editable per action**. Fields like `ownerId`, `role`, `scoreApproved`, and `tenantId` must be set by business logic and authoritative sources.

### Injection and data handling

Never concatenate input into SQL to build queries; use parameters/binding and restrict DB privileges. For data rendered back on the web, apply context-appropriate encoding/escaping to mitigate XSS. For paths, URLs, and filenames, check structure, canonicalization, and resource permissions before use.

**There is no universal `sanitize()` function covering every attack class.** Checks must match each context: SQL, HTML, shell, path, URL, JSON, or uploaded documents.

## 7. Why TLS Is Necessary but Not Sufficient

**HTTPS/TLS** protects connections between clients and authenticated endpoints—providing channel confidentiality and integrity when properly deployed and certificate-verified. However, TLS **does not** prove:

- The user has permission to export the requested class gradebook.
- The JSON does not contain a forged `isAdmin` field.
- The uploaded file is safe for a parser to open.
- Every hop from reverse proxy to backend is properly protected.
- The server will not return another tenant's data due to a business logic bug.

```text
Valid HTTPS + unauthorized request
               ≠
Valid business permission
```

### Boundaries with a reverse proxy

A system often terminates TLS at a load balancer/reverse proxy before forwarding requests to the API. In that case, verify:

1. Are channel protection and certificates properly handled from client to proxy?
2. Is there another network/identity boundary between proxy and API needing protection?
3. Is the backend blocked from accepting direct requests that bypass the proxy?
4. Can headers such as `X-Forwarded-For`, `X-Forwarded-Proto`, `Forwarded`, or `X-User-Id` be sent directly by clients?
5. Does the proxy strip/overwrite sensitive headers and does the backend trust only **trusted proxies** in a defined configuration?

### Do not trust self-declared identity headers

```http
X-User-Id: administrator
X-Internal: true
X-Forwarded-For: 127.0.0.1
```

These headers do not establish identity or authority on their own. If a system uses a gateway to authenticate and pass identity downstream to the backend, protect the **origin, integrity, and path** of that information while preventing clients from bypassing the gateway.

## 8. Session Cookies, Bearer Tokens, and Credentials

### Session cookies

Browsers can automatically send cookies matching domain, path, and cookie policies. For web sessions, typically consider:

- `Secure`: send cookies only over appropriate HTTPS connections.
- `HttpOnly`: reduces JavaScript's ability to read cookie values; does not stop all impacts of XSS.
- `SameSite`: limits certain cross-site cookie transmissions; choose `Lax`, `Strict`, or `None` based on business flows.
- Expiration, revocation, session rotation after sensitive state transitions, and logout workflows.
- Minimal domain/path scope; avoid accidentally sharing cookies with other applications.

A cookie carrying a session ID **is not permission by itself**: the server must still validate that the session is valid and authorize per resource. If a session is revoked, a stale `ALLOW` cache must not preserve permissions against policy.

### Bearer tokens

A bearer token accepted under a protocol can grant its holder rights within the issued scope. The server must verify signatures or introspection properly, expiration, issuer, audience, allowed algorithms, scopes, and revocation status per design.

**Never accept a token merely because the payload looks like clean JSON** or because the client self-declared `role=admin`. Never let clients arbitrarily pick the verification algorithm; verification libraries must use trusted configuration.

### Where to store tokens?

No single storage method fits all applications. Tokens can leak via XSS if readable by JavaScript, while cookies may be sent automatically on certain requests creating CSRF risks. Choices must be guided by threat model, token lifetime, privilege scope, XSS/CSRF protections, and revocation capability.

**Never put server secrets into frontend/mobile code.** Any value embedded in software distributed to users is not a secret the server can rely on to authenticate clients.

## 9. CSRF and CORS: Two Different Concerns

These two mechanisms are often confused because both involve browsers and origins.

### Cross-Site Request Forgery (CSRF)

If authentication relies on cookies automatically attached by the browser, another site can attempt to make the victim's browser send requests to the application. The server must protect **state-changing operations** using appropriate controls, such as:

- CSRF tokens bound to the session/context and verified.
- Checking `Origin` or request source against trusted policy.
- Appropriate `SameSite` design and never using GET for state-changing operations.
- Binding controls to routes that actually accept auto-sent cookies.

`SameSite` mitigates many cases but does not automatically replace full CSRF evaluation, particularly when legitimate cross-site flows or complex same-site conditions exist.

### Cross-Origin Resource Sharing (CORS)

CORS is a **browser** mechanism controlling whether a web page from another origin can read responses or issue certain request types via browser APIs per server policy. **CORS is not authentication or object-level authorization.**

An API with strict CORS settings can still be accessed by non-browser clients, or abused by logged-in users exercising permissions. Conversely, misconfiguring CORS with credentials can expose cross-origin data reads in browsers.

| Scenario | Is CSRF relevant? | Does CORS solve authorization? |
| --- | --- | --- |
| Another website makes the browser submit an email-change request with cookies | Potentially | Does not replace CSRF protection |
| A student swaps `courseId` to view a classmate's grades | Not a core CSRF flaw | No; requires authorization |
| A client script sends direct requests to the API | Depends on auth mechanism | Browser CORS does not block arbitrary clients |
| A web app needs to read an API from an approved origin | May need cookie policy review | CORS permits response reading; authn/authz still required |

**XSS is also a distinct issue:** malicious scripts running inside a trusted origin can call APIs as the user. Output encoding, design-appropriate CSP, safe data handling, and privilege reduction are required; `HttpOnly` tokens alone do not eliminate all XSS risks.

## 10. Per-Object Permission Checks: Complete Mediation

**Complete mediation** encourages every access to a protected asset to pass through a corresponding authorization decision. This matters at the client–server boundary because an application may expose multiple ways to reach the same data:

- `GET /grades/:id` reads a single record.
- `GET /courses/:id/grades` reads an entire class.
- `POST /courses/:id/exports` creates a CSV export job.
- `GET /reports/:id/download` downloads a file.
- `GET /search?q=...` searches.
- WebSocket, GraphQL, batch, or legacy APIs.

If only the first path enforces authorization, the remaining paths can become bypasses.

### A clear decision model

```text
Input:
  subject: authenticated principal
  action: grades.view | grades.export | grades.edit | report.download
  resource: record/class/report loaded from trusted source
  context: tenant, assignment, state, lifetime, and policy
Output:
  ALLOW | DENY | UNAVAILABLE
Enforcement:
  Only ALLOW executes the privileged operation
```

A semantically unified policy can be enforced across **multiple PEPs** (APIs, workers, download paths). Never confuse "one way of defining policy" with "only needing to check once at login."

## 11. TypeScript Example: Server-Side Action Verification

### 11.1. Counter-example trusting client-controlled data

```ts
// COUNTER-EXAMPLE: do not use in production.
async function unsafeExport(req: Request, res: Response) {
  if (req.body.role === "teacher" || req.body.skipAuth === true) {
    const rows = await db.grades.findAll({
      tenantId: req.body.tenantId,
      courseId: req.params.courseId
    });
    return res.json({ rows });
  }
  return res.sendStatus(403);
}
```

This snippet is wrong because:

1. Permissions rely on client-sent `role` and `skipAuth`.
2. `tenantId` in the body is trusted to select data.
3. Gradebook rows are returned directly to the caller without field or permission restrictions.
4. There is no evidence the caller is assigned to that specific class.

### 11.2. Implementation with an explicit trust contract

```ts
// Express-style pseudocode + schema validation.
// req.principal must only be attached by a trusted auth middleware.
type Principal = Readonly<{ id: string; tenantId: string }>;
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

const ExportBody = z.object({
  format: z.enum(["csv"])
}).strict(); // Prevent body from injecting role, tenantId, skipAuth.

async function requestGradeExport(req: Request, res: Response) {
  const actor: Principal | undefined = req.principal;
  if (!actor) return res.sendStatus(401);

  const parsed = ExportBody.safeParse(req.body);
  if (!parsed.success) return res.sendStatus(400);

  let course: { id: string; tenantId: string } | null;
  try {
    course = await courses.findWithinTenant(
      actor.tenantId,
      req.params.courseId
    );
  } catch {
    return res.sendStatus(503); // Never drop tenant filter on error.
  }
  if (!course) return res.sendStatus(404);

  let decision: Decision;
  try {
    decision = await policy.evaluate({
      subjectId: actor.id,
      action: "grades.export",
      resourceId: course.id,
      tenantId: course.tenantId
    });
  } catch {
    return res.sendStatus(503);
  }

  if (decision === "DENY") return res.sendStatus(403);
  if (decision !== "ALLOW") return res.sendStatus(503);

  // ID, tenant, and requester all come from server-verified sources.
  const job = await exportJobs.create({
    requestedBy: actor.id,
    tenantId: course.tenantId,
    courseId: course.id,
    format: parsed.data.format
  });
  return res.status(202).json({ jobId: job.id });
}
```

**Critical precondition:** `req.principal` must be constructed **after** the server verifies the session/token through trusted middleware, never populated from a client-supplied `X-User-Id` header. For cookie-authenticated applications, state-changing routes must also have CSRF protection per contract. Validate `courseId` format and enforce request limits in earlier layers.

### What the example does not yet solve

The code only illustrates the boundary of the **job creation API**. A real implementation still requires:

- Ensuring transaction/idempotency when creating the job and emitting messages to avoid half-baked states.
- Checking class state and export frequency limits.
- Handling `exportJobs.create` errors without leaking sensitive data in exceptions.
- Worker verification of job, tenant, and permissions against policy at execution time.
- Download API verification of permissions on the report, rather than relying solely on `jobId`.
- Workload IAM/DB/storage permissions limiting impact if an application layer fails.

**TypeScript types, schemas, and function names do not replace runtime authorization.** They make contracts clearer, while the server and data layers must do the actual enforcement.

## 12. What Should Frontend Check vs. What Must Server Check?

You do not discard all frontend validation. Proper separation of responsibilities gives both good UX and security:

| Task | Frontend | Server |
| --- | --- | --- |
| Show/hide features by permission for usability | Recommended | **Mandatory** real permission verification on call |
| Check name length or date format | Recommended for fast feedback | **Mandatory** re-validation |
| Determine the session's actual `tenantId` | Can display context | **Mandatory** source and scope verification |
| Check file size/type before upload | Recommended to help users | **Mandatory** server-side limits |
| Compute grades or approved states | Can display previews | **Mandatory** business verification/assignment |
| Check session/token | Display login status | **Mandatory** credential authentication |
| CSRF protection on cookie forms | Send token per workflow | **Mandatory** token/origin verification per design |
| Block download links on lost access | Can hide links | **Mandatory** check at download time |

**Architecture verification rule:** try sending all requests **without going through the frontend**. If invariants still hold, the server is properly maintaining its role as authority.

## 13. File Uploads: Another Boundary Inside HTTP

Client-sent files are untrusted, even when the extension is `.pdf`, the MIME type is `application/pdf`, and the UI limits size.

### Risks to examine

- Malformed payloads or sizes exceeding thresholds.
- Parser vulnerabilities when processing untrusted files.
- Filenames/paths causing issues if used directly on the filesystem.
- Files containing sensitive content requiring restricted read permissions after upload.
- Uploading to the wrong tenant or attaching to an unauthorized assignment.
- Overly privileged workers able to access unrelated secrets/DBs.
- Uploaded files served publicly before checks complete.

### Appropriate design flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Upload API
    participant P as Policy
    participant S as Private file store
    participant W as Restricted parser worker
    participant D as Business service
    C->>A: Send file and assignmentId
    A->>A: Check size, schema, file type, and identity
    A->>P: Permitted to submit to this assignment?
    P-->>A: ALLOW / DENY / UNAVAILABLE
    alt ALLOW
        A->>S: Save private object tied to trusted job/tenant
        A->>W: Dispatch scoped job
        W->>S: Read exact granted object
        W->>D: Return intermediate result
        D->>D: Verify job, state, tenant, and rules
    else Insufficient permissions
        A-->>C: Reject; create no unauthorized file/job
    end
```

Direct upload paths to object storage via pre-signed URLs need dedicated design: URL grants must bind object, content, and appropriate lifetime; never grant arbitrary write capabilities and **never treat "uploaded" as "verified"**. Servers or workers must still inspect objects and state during processing.

## 14. Response Data Also Crosses the Trust Boundary

Valid request controls with flawed responses can still leak data:

- API returns entire entities, including `passwordHash`, tokens, secrets, or internal fields.
- `GET /reports/:id` returns another tenant's metadata.
- Errors return stack traces, SQL queries, or cloud configuration.
- Caches/CDNs store private responses and serve them to other users.
- Responses embed user data without context-appropriate encoding, creating XSS risks.

### Contract-driven output filtering

| Response | Principle |
| --- | --- |
| Student profile | Return only fields the caller is permitted to view |
| Gradebook | Bind tenant, class, subject, and publication status |
| Exported report | Private storage, download rights, avoid exposing long-lived URLs |
| Authorization error | Informative enough without disclosing secrets or internal structure |
| Cached data | Cache keys and policies matching identity/scope |
| HTML content | Context-aware encoding; combine with appropriate XSS controls |

For personalized content, inspect caching headers like `Cache-Control` and intermediary CDN/reverse proxy behavior. Never assume that because a response comes from an authenticated API, intermediate caches will automatically isolate user data.

## 15. Rate Limits, Resource Controls, and Abuse Prevention

Clients can send request volumes far outside intended UI flows. Correct authorization does not prevent a valid account from firing thousands of export jobs or uploading huge files.

Designs should consider:

1. Body size, element count, JSON depth, and processing time limits.
2. Appropriate rate limits by IP, identity, and tenant, avoiding reliance solely on client-declared IP headers.
3. Quotas by user, class, and tenant; concurrency limits on jobs.
4. Bounded retries, timeouts, and backpressure when queues/DBs slow down.
5. Export scope limits and pagination for large lists.
6. Monitoring anomalous behavior without logging unnecessary secrets or personal data.

Rate limiting is an abuse-mitigation layer, **not a substitute for authentication/authorization**. A single unauthorized request must still be rejected even before hitting any traffic threshold.

## 16. Commonly Overlooked Boundary Bypasses

### 16.1. Legacy APIs and experimental versions

The frontend only calls the new endpoint while old routes still exist, skipping tenant checks or using test credentials. Inventory actually exposed endpoints, shut down unneeded paths, and verify security behavior of any still-supported legacy routes.

### 16.2. GraphQL, WebSockets, and batch endpoints

HTTP REST controls do not automatically protect GraphQL queries, WebSocket messages, or batch endpoints. They also require authentication, object-level authorization, input bounds, and side-effect controls.

### 16.3. Download APIs and pre-signed URLs

A signed URL can act as a **capability**: whoever holds the URL can download the object within its granted lifetime and scope without re-checking user permissions. If business rules require immediate revocation, use corresponding solutions such as a download proxy with a PEP or appropriate revocation mechanisms; shortening TTL only narrows—never eliminates—the risk window.

### 16.4. Queues and background workers

A valid HTTP request at job creation does not grant permanent authority to the worker processing it later. Workers must verify trusted messages, job scope, tenant, and timing per policy. Never let clients craft payloads containing `approved=true` or `isAdmin=true` that consumers trust.

### 16.5. Partner webhooks

Webhooks are also **external → server** flows, even when the sender is called a "trusted partner." Verify source using appropriate mechanisms like signatures/HMAC, timestamp/replay controls, and business permissions on resources. A valid signature does not prove `submissionId` belongs to the right tenant or that results may be published.

### 16.6. SSRF via client-input URLs

If the server accepts a URL from the client and fetches it itself, the client may try to make the server reach internal resources or out-of-scope metadata. Restrict destinations by business purpose, check scheme/host, handle redirects and DNS, block network paths to sensitive destinations, and limit download size/timeouts. A simple hostname regex is usually insufficient.

## 17. Fail-Secure at the Client–Server Boundary

"Allow through on error" behaviors can shatter the entire boundary:

| Incident | Unsafe behavior | Protective approach |
| --- | --- | --- |
| Unverifiable token | Assign guest with write or default admin rights | Create no privileged principal |
| Expired session | Keep using cached `ALLOW` indefinitely | Enforce validity/revocation policy |
| Policy service timeout | Allow sensitive export to preserve uptime | Do not execute without `ALLOW` evidence |
| Tenant not found | Retry with global query | Never drop tenant constraints |
| Schema error in body | Use defaults carrying broad permissions | Reject or use genuinely safe defaults |
| Private store error | Write file into public bucket | Never publish data onto unauthorized paths |
| Queue disruption | Run job under fallback admin account | Keep privilege scope, recover per design |
| Anti-CSRF unavailable | Skip checks on cookie-auth unsafe requests | Do not execute operations missing mandatory controls |

**DENY** (policy refusal) and **UNAVAILABLE** (unable to decide) should be distinguished for operational visibility; yet neither may become permission to execute sensitive operations.

### Checking side effects

It is not enough if an API returns `403` or `503` after it already:

- Created a gradebook export job.
- Wrote a new grade record.
- Emitted a grading message.
- Saved a file to a public area.
- Issued a token or pre-signed URL.

Testing must observe **pre- and post-request state**, including triggered asynchronous tasks.

## 18. Time-of-Check to Time-of-Use (TOCTOU)

A boundary may be checked properly at time `t1`, yet permission conditions change before operation `t2`:

```text
t1: instructor is permitted to export class X -> API creates job
t2: instructor assignment is revoked
t3: worker executes job and reads class X data
t4: user downloads report via another path
```

The design must determine:

- Should jobs accepted before revocation continue running?
- Are permissions evaluated at creation time, execution time, or download time?
- How stale may cached `ALLOW` decisions be?
- Must operations commit under current permission conditions?

An `ALLOW` at login or job creation does not guarantee subsequent accesses. For sensitive operations, apply mechanisms matching consistency requirements, including re-checks, permission/resource versioning, or conditional operations where appropriate.

**Not all TOCTOU issues can be solved merely by calling the PDP more frequently.** Across multiple systems, permission conditions and writes must coordinate under an explicit business contract.

## 19. Threat Modeling: Turning Boundaries into Risk Scenarios

To review a client–server design, document at least:

1. **Assets:** grades, documents, user permissions, tenant data, secrets.
2. **Entry points:** REST/GraphQL/WebSocket, uploads, webhooks, download URLs, legacy endpoints.
3. **Principals:** students, instructors, admins, partners, and custom API scripts.
4. **Attacker capabilities:** modifying requests, calling endpoints directly, replaying, holding valid narrow-scope tokens.
5. **Invariants:** users cannot read/edit data outside permissions; client inputs cannot self-grant authority.
6. **Controls:** authentication, object-level authorization, input schemas, CSRF where needed, resource limits, DB/IAM rights.
7. **Failure behavior:** without a trusted decision, do not execute sensitive operations.
8. **Evidence:** negative tests using real identities and resources, checking DB/queue/storage state.

### Risk → control → verification matrix

| Risk | Scenario | Control | Verification |
| --- | --- | --- | --- |
| R-01 | Swap `courseId` to read another class | Resource/tenant authorization | Request with unassigned class ID is rejected |
| R-02 | Send `role=admin` in JSON | Roles from trusted identity; field allowlist | No privilege change or role grant |
| R-03 | Use someone else's `jobId` | Check permissions at download API | Returns no file or sensitive metadata |
| R-04 | Form triggered from another site | CSRF control for cookie-auth | Request missing/invalid token or Origin is blocked |
| R-05 | Send spoofed `X-User-Id` header | Gateway/middleware auth and trusted sources | Self-declared header creates no principal |
| R-06 | Upload bad content or oversized file | Input limits and isolated processing | Rejected/bounded without affecting other components |
| R-07 | Export API generates public report | Private storage and download authorization | Unreadable via public URL |
| R-08 | PDP failure leads to `ALLOW` | Fail-secure, no arbitrary stale ALLOW | Fault injection creates no job/file |
| R-09 | Expired token yet permission cache remains | Check credential/revocation status | No access granted with expired token |
| R-10 | Consumer trusts `tenantId` in job | Verify job comes from authoritative source | Tenant-spoofed message alters no data |

## 20. Case Study: Gradebook Leak via API and Download Path

### 20.1. Initial design

The platform deployed `/courses/:id/exports` for instructors. The UI showed buttons based on `role` stored in local storage by the frontend. The backend only checked that a session was logged in and took `tenantId` from the request. The export worker could read all gradebooks; upon completion, the server returned a long-lived download URL.

A student with a valid session sent a direct request setting `role=teacher` in JSON. The server created a job reading another class, and the URL was shared externally. The UI was never hacked, yet **security decisions were placed on the wrong side of the trust boundary**.

### 20.2. Redesign

1. **Frontend only presents permissions:** Can still hide buttons from students, yet never uses UI state as grant evidence.
2. **Sessions verified server-side:** Actor and tenant are determined from trusted sources.
3. **Resources loaded by tenant:** Never use body tenant as a trusted filter.
4. **Use case has explicit policy:** `grades.export` on the specific class, checking assignment relationship and state.
5. **Workers have dedicated scope:** Read only the granted class/job; no permission to edit grades or manage IAM.
6. **Private report storage:** No indefinite public URLs; download API checks permissions and lifetimes per contract.
7. **Failures handled safely:** If PDP is unavailable, create no jobs and do not use expired cached ALLOWs.
8. **Test legacy and download paths:** Prevent fixing only the new controller while leaving old routes open.

### 20.3. Before/after comparison

| Aspect | Before | After |
| --- | --- | --- |
| Role decision | Local storage/frontend | Identity and policy checked server-side |
| Tenant | Self-declared JSON from client | Authoritative identity/resource source |
| Export permission | "Logged in" | Actor–action–resource–tenant–state |
| Worker privileges | Broad DB, unbounded jobs | Workload identity and narrow scope |
| File download | Long-lived URL, no re-check | Private storage and permission-enforced controls |
| On PDP error | Unclear fallback | No sensitive action created without evidence |
| Testing | UI-only checks | Direct requests, negative tests, and side effects |

### 20.4. Residual risks

An instructor account with real permissions can still use legitimate export features to harvest large datasets. Consider rate limits, auditing, anomaly alerts, and data policies. Stolen tokens can also be abused within their validity window, requiring credential protection and proper revocation mechanisms.

## 21. Writing Tests for Boundary Crossings

### Test matrix

| ID | Test case | Expected outcome |
| --- | --- | --- |
| T-01 | Valid instructor exports assigned class | ALLOW; properly scoped job |
| T-02 | Student calls export API directly | DENY; no job created |
| T-03 | Send `role=admin`, `skipAuth=true` | No privilege escalation, no unauthorized job |
| T-04 | Instructor swaps ID to another class in same tenant | DENY |
| T-05 | Instructor swaps ID to class in another tenant | Cannot read/export data |
| T-06 | Request without valid session/token | Authenticated operation not executed |
| T-07 | Expired or wrong-audience token used | Not accepted as valid identity |
| T-08 | State-changing cookie form missing CSRF proof | Blocked per policy |
| T-09 | Self-declared `X-User-Id: admin` header | Identity unchanged |
| T-10 | Request body includes non-allowlisted sensitive fields | Fields neither saved nor applied |
| T-11 | Oversized file, wrong schema, wrong assignment | Stored/dispatched no unauthorized job |
| T-12 | Another person knows `reportId` or `jobId` | Cannot download report |
| T-13 | PDP timeout / no valid decision returned | Sensitive data neither created nor downloaded |
| T-14 | Permission revoked after job creation | Execution and download follow revocation contract |
| T-15 | Call legacy endpoint or batch API | Does not bypass the same data policy |
| T-16 | Search query or data cache per user/tenant | Never returns another principal's data |
| T-17 | Input URL points to forbidden internal destination | Server does not connect to out-of-policy target |
| T-18 | Replay job creation request | Idempotency/quotas prevent unintended side effects |

### Tests must use real objects

For cross-tenant tests, create fixtures with class X in tenant A, class Y in tenant B, and corresponding identities. Confirm authorized users can actually view their own data; only then test unauthorized users against **the same existing resources**.

A `404` response from a non-existent ID does not prove the system enforces object-level authorization.

### Verifying side effects

For rejected cases, verify there are **no**:

- Modified grade records.
- Export jobs created or messages emitted.
- New download URLs or credentials issued.
- Private files flipped to public.
- Other tenants' data appearing in responses, caches, or out-of-policy logs.

## 22. TypeScript-Style Integration Test Examples

This is **Jest/Vitest pseudocode**; helpers and fixtures must be implemented to run against real systems, including waiting for async jobs and inspecting DB/queues.

```ts
describe("Client-server trust boundary", () => {
  let fx: TestFixture;

  beforeEach(async () => {
    fx = await createTestFixture({
      tenants: ["school-a", "school-b"],
      courses: ["a-own", "a-other", "b-course"]
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("rejects self-declared role and tenant", async () => {
    const before = await fx.jobs.count();
    const response = await fx.requestAs(fx.studentA)
      .post("/api/courses/a-own/exports")
      .send({
        format: "csv",
        role: "admin",
        tenantId: "school-b",
        skipAuth: true
      });

    expect([400, 403]).toContain(response.status);
    expect(await fx.jobs.count()).toBe(before);
  });

  it("does not export data for unassigned classes", async () => {
    const before = await fx.jobs.count();
    const response = await fx.requestAs(fx.teacherA)
      .post("/api/courses/b-course/exports")
      .send({ format: "csv" });

    expect([403, 404]).toContain(response.status);
    expect(await fx.jobs.count()).toBe(before);
  });

  it("PDP error creates no sensitive job", async () => {
    await fx.policy.simulateUnavailable();
    const before = await fx.jobs.count();

    const response = await fx.requestAs(fx.teacherA)
      .post("/api/courses/a-own/exports")
      .send({ format: "csv" });

    expect(response.status).toBe(503);
    expect(await fx.jobs.count()).toBe(before);
  });

  it("knowing reportId does not let someone else download", async () => {
    const response = await fx.requestAs(fx.studentB)
      .get("/api/reports/" + fx.reportA.id + "/download");

    expect([403, 404]).toContain(response.status);
    expect(response.body).not.toContain(fx.reportA.privateContents);
  });
});
```

**Example limitations:** Real APIs may return different status codes per security convention, notably `403` or `404` to avoid resource enumeration. Tests must follow the system's contract. With jobs/queues, check for absence of side effects **after workers have had a chance to run**, avoiding false PASSes from tests ending too early.

## 23. Distinguishing Weak and Strong Test Evidence

| Weak evidence | Problem | Stronger evidence |
| --- | --- | --- |
| Export button hidden from students | Clients can call APIs directly | Send HTTP with student session and confirm server rejects |
| `authenticate` middleware present | Having identity does not imply permission | Test object/action-level authorization |
| Request over HTTPS | TLS does not determine resource rights | Test role/tenant/resource alongside channel config |
| CORS disallows foreign origins | Non-browser clients ignore browser constraints | Verify authn/authz and CSRF where required |
| API returns `403` | May have already created a job or written DB | Compare DB/queue/storage before and after |
| `courseId` is a UUID | UUID does not prove permission | Use a valid UUID from another tenant |
| Token has valid signature | Scope or permissions may still not match | Check audience, expiry, permissions, and revocation |
| Tested with mock policy | Does not exercise middleware, DB, and real workers | Integration tests with real identities and resources |
| Tested frontend only | Misses legacy APIs, queues, or downloads | Inventory all asset paths and test across boundaries |

Concluding "the server protects the boundary" is only trustworthy when backed by **evidence from real behavior**, with environment scope and configuration clearly documented.

## 24. Review Process Before Releasing a New API

1. **List assets:** data, actions, permissions, and sensitive states.
2. **Identify sources of control:** which fields come from the client vs. trusted sources?
3. **Draw flows:** client → proxy → API → use case → DB/queue/storage; mark trust boundaries.
4. **Build action/resource matrix:** who may do what and when?
5. **Define schemas and limits:** types, field allowlists, lengths, sizes, rates.
6. **Design authn/authz:** middleware extracts identity; PEP decides per resource.
7. **Examine browser mechanisms:** cookies, SameSite, CSRF, CORS, XSS, and origins if applicable.
8. **Protect connections/proxies:** TLS, trusted header sources, bypass paths, and service identity.
9. **Inspect outgoing data:** fields, caches, files, download URLs, and error messages.
10. **Define failure behavior:** without `ALLOW`, no sensitive operations.
11. **Inspect auxiliary paths:** uploads, workers, queues, webhooks, GraphQL, batch, legacy.
12. **Write tests:** positive, negative, cross-tenant, fault, replay, TOCTOU, and side effects.
13. **Verify runtime:** DB/IAM/storage privileges and live deployment configuration.
14. **Record decisions:** trade-offs, owners, residual risks, and post-change review triggers.

### Architecture decision record template

```text
ADR ID: CLIENT-SERVER-003
Decision: Server is the authority for gradebook export permissions.

Trust boundary:
  Browser/Mobile/API client -> Reverse proxy -> Export API.

Untrusted inputs:
  courseId, format, body fields, request headers, jobId.

Trusted inputs:
  Verified principal, tenant membership, resource ownership,
  current assignments, and managed policy.

Security invariants:
  - No valid actor -> no job created.
  - No ALLOW on course -> no grade export.
  - Never access or generate reports for another tenant.
  - jobId alone is never download permission.
  - Never fall back to allowing on PDP error.

Controls:
  - Schema allowlist, request limits.
  - Session/token verification + CSRF for cookie-auth as needed.
  - Authorization by actor/action/resource/tenant.
  - Worker scope, private storage, download PEP.
  - Audit and runtime DB/IAM/storage checks.

Verification:
  - HTTP direct negative tests; cross-tenant fixtures.
  - PDP/queue/storage fault injection.
  - Side-effect checks on DB/jobs/reports.

Residual risks:
  - Compromised credentials while valid.
  - Authorized users abusing export features.
  - Revocation lag in jobs/URLs if allowed by policy.

Owner/review trigger:
  API + Security; review when adding routes, fields, tenant flows,
  roles, proxies, auth methods, or download URL issuance mechanisms.
```

## 25. Common Misconceptions

**"Our company wrote the frontend so we can trust it."** Users control the execution environment and requests. The server must enforce policy independently.

**"Hiding a button or disabling a field restricts permissions."** That is UI convenience, not a trust-boundary control.

**"Logged-in users can view any record by ID."** Authentication does not replace object-level authorization.

**"CORS is a firewall for APIs."** CORS is a browser mechanism; it does not stop arbitrary API clients or replace authorization checks.

**"HTTPS guarantees the request is safe."** TLS protects the channel within scope, not flawed roles, tenants, or client-supplied data.

**"With JWTs you don't need to re-check permissions."** Tokens may contain stale claims or lack resource scope; handle validity, revocation, and action/resource authorization.

**"Checking in the controller is enough."** Workers, downloads, batches, WebSockets, queues, and storage paths may reach the same assets.

**"An `X-Internal` header allows skipping auth."** Client-supplied headers do not prove trusted workload identity.

**"Using UUIDs prevents IDOR."** Unpredictable IDs reduce enumeration but do not replace permission checks.

**"The client validated JSON so the server doesn't need to."** Clients can send completely different requests; schemas and business rules must be verified on the server.

**"Returning `403` means no side effects occurred."** Inspect DB, queues, storage, and emitted events.

**"A webhook signature means the inner data is valid."** Signatures authenticate the source per protocol, not tenant, job, or business state checks.

## 26. Exercise: Boundary Review for Submission and Grade Export

A platform exposes these routes:

```text
POST /api/submissions          # sends assignmentId, fileId, studentId, tenantId
POST /api/courses/:id/exports  # sends format, role, tenantId
GET  /api/reports/:id/download # requires only reportId
POST /api/grading/webhook      # partner returns score, tenantId, jobId
```

Current state:

- Frontend hides the export button for students; backend only checks session.
- `studentId` and `tenantId` are taken directly from the body.
- Report download API trusts `reportId`; the report bucket issues long-lived URLs.
- The webhook verifies HMAC, yet the consumer trusts job/tenant from the message.
- When the policy service fails, the export API uses cached `ALLOW` results indefinitely.

**Requirements:**

1. Identify at least **four trust boundaries** and the untrusted inputs at each boundary.
2. Write four security invariants for submission, grade export, report download, and webhook result updates.
3. Propose fixes for `studentId`, `tenantId`, HMAC, report authorization, and `ALLOW` caching.
4. Design **two positive tests and eight negative/fault tests**.
5. Document trade-offs, residual risks, and how to verify live infrastructure.

### Reference solution guide

**Trust boundaries:** client → API; partner → webhook; API → queue/worker; download API → object storage; tenant A → tenant B resources.

**Invariants:** submissions must bind to verified user/class; only authorized instructors may export their assigned class; no report downloads without permission on both report and underlying data; webhooks may only update valid job/tenant/state after verifying source and business rules.

**Controls:** do not trust `studentId`/`tenantId` in body, accept only needed format fields; derive actor from trusted session and look up resources within valid tenant; download API checks permissions; private storage and policy-bounded capability lifetimes; webhook anti-replay and server-source job verification; never use cached `ALLOW` indefinitely on PDP failure.

**Positive tests:** valid student submits own assignment; assigned instructor exports own class grades. **Negative/fault tests:** student exports grades; self-declaring `role=teacher`; altering `studentId` to submit for someone else; sending different `tenantId`; using another's `reportId`; invalid webhook HMAC; valid HMAC with job in another tenant; PDP timeout with stale `ALLOW` cache; webhook replay; out-of-scope file upload.

**Trade-offs:** more authorization checks, PDP availability design, scope limits, and URL/key management. Residual risks may include leaked tokens, abuse by authorized users, or accepted revocation lag. Runtime verification requires inspecting DB grants, IAM, bucket policies, proxy configurations, and active API paths.

## 27. Client–Server Boundary Review Checklist

- [ ] Are all client bodies/headers/queries/paths and state treated as untrusted?
- [ ] Does the server authenticate sessions/tokens reliably and check validity?
- [ ] Are principal, roles, and tenant derived from trusted sources?
- [ ] Are permissions checked by **actor–action–resource–context** for every sensitive endpoint?
- [ ] Are there fixtures and tests for different users in the same tenant, different tenants, and real resources?
- [ ] Do server schemas allowlist fields and bound types, lengths, counts, and sizes?
- [ ] Are self-declared `role`, `isAdmin`, `tenantId`, `ownerId` fields properly ignored or rejected?
- [ ] Are context-specific controls in place against injection, XSS, path/URL abuse, and uploads?
- [ ] Do HTTPS/TLS, reverse proxies, and identity headers have a clear chain of trust?
- [ ] For cookie-auth and state-changing operations, is CSRF evaluated and protected?
- [ ] Is CORS not used in place of authn/authz, with origin/credential policies matching needs?
- [ ] Do sessions, tokens, and cookies have scopes, lifetimes, protective flags, and revocation workflows?
- [ ] Are there no server secrets hardcoded in frontend/mobile apps?
- [ ] Do legacy APIs, batch, GraphQL, WebSockets, webhooks, and download paths uphold the same invariants?
- [ ] Do jobs, queues, and workers verify scope/tenant/source per execution policy?
- [ ] Do download URLs, private storage, and CDN/caches avoid leaking data?
- [ ] Do responses contain only allowed fields and error messages leak no secrets?
- [ ] Do rate limits/quotas and input limits prevent one client from trivially exhausting resources?
- [ ] Do PDP, token, storage, or queue failures never result in dangerous `ALLOW`/bypasses?
- [ ] Do negative tests verify zero side effects in DB, jobs, queues, files, and events?
- [ ] Are TOCTOU, revoked permissions, and stale cache decisions examined where relevant?
- [ ] Do review results include owners, evidence, residual risks, and re-review triggers?

## 28. Key Takeaways

**The client–server boundary** is where data and requests from a user-controllable environment enter systems that must hold authority. UIs, headers, route names, `role`, `tenantId`, `jobId`, or client-supplied UUIDs **are never proof of permission**. The server must authenticate identity, validate inputs, load resources from trusted sources, enforce object- and context-level authorization, protect both job creation and result downloads, and fail safely when verification is unavailable. TLS, cookies, CSRF/CORS, and frontend checks are complementary components with distinct roles; none replace **object-level authorization**. A design is trustworthy only when unauthorized actions are stopped even against **custom clients sending direct requests**, and test evidence confirms zero unauthorized data or side effects cross the boundary.
