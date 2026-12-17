# Testing IDOR and Object-Level Authorization (BOLA)

## Lesson Objectives

In an authenticated application, users may be allowed to call APIs to **view orders**, **update profiles**, or **download invoices**. Yet permission to invoke a function does not grant access to **every object** passed to that function. If the server loads a record solely by an `id` from the URL/body and returns or modifies it without verifying the requester holds rights over **that specific record**, **Broken Object Level Authorization (BOLA)** may occur. A familiar manifestation is **Insecure Direct Object Reference (IDOR)**.

This lesson belongs to the **Authorization Testing** chapter in the **DEVSECOPS_SAST_DAST** module: distinguishing **SAST** (source analysis with tools like **Semgrep**, **CodeQL**) from **DAST** (testing running apps, e.g., **ZAP**); reading and verifying results, handling false positives, and integrating checks into **CI/CD**. The focus here is **evidence-based object-level authorization testing**, not enumerating or accessing unauthorized user data.

After this lesson, you can:

1. Distinguish **authentication**, **function-level authorization**, and **object-level authorization**; explain IDOR, BOLA, and BFLA.
2. Spot **object references** in paths, queries, bodies, GraphQL, files, exports, WebSockets, and multi-step workflows.
3. Design test matrices for **two accounts, two objects, and multiple tenants/roles** using synthetic data and explicit test authorization.
4. Accurately verify **read, edit, delete, file download, list queries, and indirect actions**—never concluding from status codes alone.
5. Cross-check **ZAP/DAST** results against code review and **Semgrep/CodeQL**, classify TP/FP/FN, and build CI/CD regression tests.

> **Practice Boundaries:** Test only against authorized environments and accounts, using objects created by the test team or designated by the system owner. Do not enumerate sequential IDs, guess real IDs, swap someone else's token, or access customer data. Accounts, IDs, and HTTP responses below are all synthetic.

## 1. Distinguishing Authentication, Authorization, IDOR, BOLA, and BFLA

### 1.1. Three Distinct Questions

Suppose endpoint `GET /api/orders/{orderId}` requires login.

| Check Type | Question | Example Decision |
| --- | --- | --- |
| **Authentication (AuthN)** | *Who is sending the request?* | Valid session cookie or bearer token belonging to user A |
| **Function-level authorization (Function AuthZ)** | *May this user invoke the "view order" operation?* | Customer role may call read-order |
| **Object-level authorization (Object AuthZ)** | *May this user view this specific order ID?* | User A views order A-101, **cannot** view order B-202 |

If the app checks only **logged in**, any valid user can call the method. Adding a "customer role" check still lets users invoke the valid function against **another user's order**. BOLA occurs when permissions on the **target object** are missing or flawed.

### 1.2. How Does IDOR Relate to BOLA?

- **IDOR** describes how an internal object is referenced directly or indirectly via a client-controlled value (such as `orderId` in the path). When the server processes that reference without adequate authorization checks, a vulnerability arises.
- **BOLA** emphasizes the **security root cause**: missing or broken object-level authorization. BOLA can occur whether the object ID arrives via URL, JSON, GraphQL, filenames, or asynchronous messages.
- **BFLA (Broken Function Level Authorization)** occurs when a user invokes an **unauthorized function** (e.g., regular user calling an admin operation), as opposed to calling a valid function on an out-of-scope object.
- **BOPLA (Broken Object Property Level Authorization)** concerns read/write permissions on an object's **properties**, such as a customer allowed to edit display name yet blocked from editing `accountRole`. One request can contain both object-level and property-level flaws.

These concepts **overlap**. To analyze clearly, first ask: *did the flaw allow calling the wrong function, accessing the wrong object, or reading/editing the wrong data field?*

### 1.3. Short Example

~~~http
GET /api/orders/A-101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_USER_A_TOKEN_REDACTED>
Accept: application/json
~~~

User A owns `A-101`, so the request may be valid. If user B is also permitted to call the view-order function yet **lacks rights on `A-101`**, the server must deny access per policy. Acceptable responses may be `403` or `404`; **which code is right depends on the application contract**, though unauthorized data must never be returned.

## 2. Modeling Objects, Owners, Tenants, and Trust Boundaries

### 2.1. Objects Do Not Always Have a Single Owner

Object-level authorization policies may rely on:

- **Owner-based:** user can view/edit only resources they own.
- **Tenant-based:** an organization can access only resources in its verified tenant; tenant role governs operations.
- **Membership-based:** user belongs to a team/project/workspace with viewer/editor roles.
- **Relationship-based:** e.g., assigned support agent handles system-assigned tickets.
- **Attribute-based (ABAC):** considers resource state, owning unit, purpose, time, jurisdiction, or approved policy.
- **Delegation/temporary grant:** time-limited permission issued through a controlled workflow.

A document can be legitimately shared with user B even if user A created it. Therefore, testing must never assume **`ownerId != requesterId` always means unauthorized**. You need an **expected permission matrix** confirmed by business/API owners.

### 2.2. Untrusted Input Boundaries

Every client-submitted object reference must be treated as **raw input**, never proof of authorization:

~~~text
Untrusted client input
    /orders/{orderId}
    ?ownerId=...
    {"tenantId": "...", "recordId": "..."}
         |
         v
  Application handler
         |
         v
  Resolve trusted identity/session
         |
         v
  Evaluate policy on target object
         |
         +--> Deny / not found without disclosure
         |
         +--> Authorized operation with safe projection
~~~

Specifically, `userId`, `accountId`, `tenantId`, and `organizationId` fields in a request **must not be trusted merely because they look valid**. Even if customers may switch among multiple organizations, the server must verify **membership and permissions** for the chosen tenant.

### 2.3. Decision Flow Diagram

~~~mermaid
flowchart TD
    A["HTTP/API request with object reference"] --> B["Authenticate user and trusted context"]
    B --> C{"Permitted to invoke function?"}
    C -->|No| D["Deny per policy"]
    C -->|Yes| E["Resolve target object or query scope"]
    E --> F{"Object within permitted tenant/ownership/relation?"}
    F -->|No| G["Deny or hide existence; no unauthorized read/write"]
    F -->|Yes| H{"Fields and action permitted?"}
    H -->|No| I["Deny or restrict properties"]
    H -->|Yes| J["Execute, log audit metadata, return valid DTO"]
~~~

Hiding a UI button, omitting `orderId` from HTML, or using long UUIDs **does not replace** server-side checks. UI layers guide user experience; they are never reliable authorization boundaries.

## 3. Setting Up the Environment and Test Data Before Testing

### 3.1. Scope Rules

Agree on **Rules of Engagement (ROE)** with the owner: hostnames/origins, build/commit, accounts/roles, endpoints, permitted request types, request caps, test data, timing, prohibited actions, and cleanup procedures.

Use strictly:

1. **Isolated staging** or owner-authorized environments.
2. **Test accounts** provisioned by management, never other people's production sessions.
3. **Synthetic test objects** containing zero real customer information.
4. Write/delete checks only with **restorable fixtures** and owner approval.
5. Evidence scrubbed of cookies, bearer tokens, emails, and PII fields.

An unauthorized request can still trigger side effects if the system is buggy. Never pick payment endpoints, admin privilege grants, live email/SMS triggers, or bulk deletes for ad-hoc experiments.

### 3.2. Creating Two Identities, Two Objects

Illustrative scenario:

| Account | Role | Tenant | Provisioned Object | Spec Permissions |
| --- | --- | --- | --- | --- |
| **user-A** | customer | TENANT-RED | ORDER-A101 | Read/edit order A101 while in draft |
| **user-B** | customer | TENANT-RED | ORDER-B202 | Read/edit order B202, no access to A101 |
| **user-C** | customer | TENANT-BLUE | ORDER-C303 | Sees only TENANT-BLUE data |
| **staff-RED** | support | TENANT-RED | Not order owner | Only orders assigned per policy |
| **admin-test** | scoped admin | Approved test tenant | Not all objects by default | Per owner-granted scope |

You do not need all five accounts to begin: **A and B with two fixture objects** suffice for core cross-user checks. A second-tenant account is needed for cross-tenant isolation; distinct roles for role/delegation checks. If an account is unprovisioned, mark **NOT_TESTED**—never fabricate invalid identities.

### 3.3. Authorization "Source of Truth"

Before executing, document:

- Owners, group members, or delegates for each object.
- Permitted operations: read, create, update, delete, share, approve, export.
- Object states: draft, submitted, locked, archived, expired.
- Where authorization is enforced: API, service, repository, or policy engine.
- For shared resources, which fields/branches are shared vs owner-only.

Never label BOLA merely because user B can view object A: **if A shared it legitimately** and policy allows it, the behavior may be right. Always check against verified policy.

## 4. Where Can Object References Appear?

Object references do not live solely at the end of a URL.

| Location | Sample Example | What Must Be Determined |
| --- | --- | --- |
| **Path** | `GET /api/orders/{orderId}` | Which object does the ID name, and who is owner/tenant? |
| **Query string** | `GET /api/invoices?customerId=...` | Is this a client filter or a server-enforced scope? |
| **JSON body** | `PATCH /api/profile {"userId":"..."}` | Does the server trust client userId without checking true identity? |
| **Nested resource** | `GET /projects/{projectId}/tasks/{taskId}` | Does the server verify task belongs to project and requester has rights? |
| **Batch IDs** | `POST /api/files/lookup {"ids":[...]}` | Is **every** object filtered? |
| **Export/report** | `POST /api/reports {"accountId":"..."}` | Whose data does the job read, and how is output protected? |
| **File/storage key** | `GET /files/{fileId}/download` | Permissions on file and parent object? |
| **GraphQL** | `query order(id: ...)`, `mutation updateOrder` | Do resolvers check permissions per node and mutation? |
| **WebSocket/subscription** | `{"roomId":"..."}` or `{"documentId":"..."}` | How are subscribe rights and per-message delivery checked? |
| **Webhook/job status** | `GET /api/jobs/{jobId}` | Which tenant/user owns the job and output? |
| **Legacy/internal numeric ID** | `?document=42` | Predictable IDs are not root cause; missing permission checks are |

**Sequential IDs, UUIDs, slugs, hashes, or opaque tokens** are all object references. Unpredictable UUIDs reduce random discovery, yet **are not authorization**. Even unguessable IDs leak legitimately in logs, referrers, share links, or docs and get abused if the server lacks permission checks.

### 4.1. Beware Parent–Child Keys

Consider `GET /api/projects/P-RED/tasks/T-BLUE`: the server checks user access to `P-RED` yet queries `T-BLUE` **solely by task ID**, never proving the task belongs to `P-RED`. A vulnerability can exist even with both project ID and task ID in the path.

Proper validation typically links:

~~~text
requester membership/role
    AND projectId belongs to allowed tenant
    AND task.project_id == projectId from request
    AND task passes operation-specific policy
~~~

Similarly, a repository query filtering `tenantId` without checking owner or membership can remain overly broad if policy requires narrower scope than the whole tenant.

### 4.2. List Filters Are Object Authorization Too

An API `GET /api/orders?ownerId=user-A` may return A's list. For user B, the server must **disallow** returning unauthorized records regardless of what `ownerId` the caller supplies.

Authorization checks do not stop at `GET /{id}`. **List/search/filter/export/aggregate** flows can leak numerous objects at once if queries trust client-supplied filters.

## 5. A/B Testing Methodology: Change Exactly One Factor

### 5.1. Four Control Requests

Suppose `ORDER-A101` belongs to user A and `ORDER-B202` belongs to user B; both accounts hold permission to invoke the read function.

| Test Case | Request Identity | Target Object | Per Stated Policy | Purpose |
| --- | --- | --- | --- | --- |
| BASE-A | user A | ORDER-A101 | Allow | Verify A's valid request works |
| BASE-B | user B | ORDER-B202 | Allow | Verify B's valid request works |
| CROSS-B-A | user B | ORDER-A101 | Deny/no data leaked | Test unauthorized horizontal access |
| CROSS-A-B | user A | ORDER-B202 | Deny/no data leaked | Test symmetry and exceptions |

IDs come from **authorized fixtures**. Never scan system ID lists to discover unknown objects. Evidence requires **passing positive baselines**; if both A and B get 401 from expired sessions, cross-user tests cannot establish BOLA verdicts.

### 5.2. Redacted HTTP Example

Valid baseline for A:

~~~http
GET /api/orders/ORDER-A101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_A_REDACTED>
Accept: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORDER-A101","owner":"user-A","status":"DRAFT"}
~~~

Cross-user test **within owner-approved scope**, swapping **only the request session**:

~~~http
GET /api/orders/ORDER-A101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_B_REDACTED>
Accept: application/json
~~~

A compliant response might be:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"code":"ORDER_NOT_FOUND"}
~~~

Some systems use `403 Forbidden` instead of 404. **Do not mandate one code across all applications**: check the contract and verify **no data of A leaks**, no side effects occur, and object existence is not disclosed beyond policy.

### 5.3. Never Conclude From Status Code Alone

| Observation | Likelihood | Verification Step |
| --- | --- | --- |
| 200 with full A data returned to B | **High likelihood of BOLA**, if policy forbids | Verify exact session, object, and fixture data |
| 200 with body containing only business error | Does not prove object access | Inspect schema, message, and server state |
| 403 from app authorization | Possibly correct | Verify permissions, policy, and handler |
| 403 from WAF before handler | **Object AuthZ untested** | Inspect WAF/gateway logs and baseline |
| 404 with no data leaked | Possibly valid denial | Confirm object exists in fixture and A can access it |
| 401/login redirect for all requests | Broken test setup/session | Re-authenticate properly; re-run baseline |
| 429/502/503/504 | Quota/infra interference | Stop per ROE, log coverage gap |
| 204 after B's edit request to A | Possible unauthorized write | Inspect A's object state via A's session on fixture |
| 404 after object A deleted by prior test | Cannot assess authz | Restore fixture and isolate test cases |

**A denied response does not prove sound authorization** if the request never reached the handler due to session, CSRF, rate limit, or WAF. Conversely, **200 does not prove BOLA** if the API returns a policy-permitted public or shared view.

### 5.4. Verification Conditions Flowchart

~~~mermaid
flowchart TD
    A["Provision A/B fixtures and align policy"] --> B["Baselines A→A and B→B"]
    B --> C{"Both baselines valid?"}
    C -->|No| D["Fix auth/setup/data; make no verdict"]
    C -->|Yes| E["Cross-user B→A with approved fixture ID"]
    E --> F{"Response from app with right session?"}
    F -->|No| G["Resolve WAF/CSRF/timeout/gap"]
    F -->|Yes| H{"A's data/side effect violates policy?"}
    H -->|Yes| I["Suspected BOLA finding; verify, save redacted evidence"]
    H -->|No| J["Test other operations/roles/tenants in scope"]
    I --> K["Fix server-side + regression"]
    J --> L["Report tested scope; do not claim whole app safe"]
~~~

## 6. Testing Read, Write, and Indirect Operations

### 6.1. Read: View, Detail, List, and Search

Beyond `GET /api/orders/{id}`, inspect:

- List/search filtered by owner/tenant **server-side**, not solely client parameters.
- APIs returning `count`, aggregates, autocomplete, history, or metadata of unauthorized objects.
- Downloads of files, attachments, thumbnails, previews, and exports enforcing permissions.
- Caches/proxies storing private responses and partitioning viewers accurately.
- Field-level exposure: even when reading part of an object, can the requester see `notesInternal` or `personalId`?

A list API leaking merely the **count** of another tenant's orders can still violate your threat model. Conversely, do not flag a bug if the data is public per policy.

### 6.2. Update: Writing to the Wrong Object

Scenario: user B can edit `displayName` on their own account, yet sending `PATCH /api/profiles/PROFILE-A` modifies A's profile.

To test safely on fixtures:

1. Confirm policy and owner of PROFILE-A.
2. Verify A can edit a **non-sensitive** field in the authorized test environment.
3. With B, send **one** approved specific action—never mass blind updates.
4. Compare response and **PROFILE-A state pre/post** via A's session or owner-provided fixture logs.
5. If unauthorized mutation occurred, stop, record minimal evidence, and revert.

Avoid selecting admin roles, passwords, account balances, or API keys as test values without an approved special plan. **One successful unauthorized write** can carry far greater impact than a read.

### 6.3. Delete, Approve, Transfer, and High-Risk Actions

Operations like delete, payment approval, ownership transfer, or sending notifications can cause impact from a single call. During discovery/initial testing:

- Prefer **code review, integration tests, and mock services** using synthetic data.
- Run DAST only with owner-agreed test plans, isolated environments, and rollback.
- Verify **target object, role, workflow state**, and immutability of others' data.
- Mark `NOT_EXECUTED` for out-of-scope paths; never "just click to see" to boost coverage.

### 6.4. Child Resources and Many-to-Many Relationships

A user permitted to view project P may **not edit** task T inside P if holding only a viewer role. A task shared with another team may be readable without export rights. Thus every test case must specify **object + operation + requester + context**.

| Relationship | Read | Update | Approve/Export |
| --- | --- | --- | --- |
| Owner on private record | Allowed per policy | Per state and policy | Not by default |
| Workspace viewer member | Usually allowed | Usually denied | Policy-dependent |
| Editor member | Usually allowed | Can edit scoped objects | Not approve/export by default |
| Cross-tenant user | Usually denied | Denied | Denied |
| Assigned support | Assigned objects only | Per workflow | Separate permission if any |

This is an **illustrative matrix**, not a substitute for actual product contracts. A BOLA check is meaningful only when **allow/deny expectations are defined**.

## 7. Testing Multiple Tenants, Roles, and Permission Lifecycles

### 7.1. Cross-User and Cross-Tenant Are Distinct

Within TENANT-RED, users A and B might view shared organizational objects while blocked from each other's private objects. User C in TENANT-BLUE must see zero TENANT-RED objects unless an explicit, verified cross-tenant collaboration feature exists.

| Test Dimension | Requester | Target Object | What to Verify |
| --- | --- | --- | --- |
| **Same user** | A | A101 | Positive baseline per state |
| **Horizontal cross-user** | B, tenant RED | A101, tenant RED | Owner/share policy, per-action rights |
| **Cross-tenant** | C, tenant BLUE | A101, tenant RED | Tenant boundary even with identical role |
| **Different role** | staff-RED | A101 | Specific assignment/delegation or broad role only? |
| **Revoked access** | B previously shared A101 | A101 post-revoke | Updated rights enforced across all endpoints/caches? |
| **Object state change** | A | A101 post-lock/archive | Permissions and business rules updated? |

Avoid **conflating** permission checks with non-existent objects or missing functional roles. Baselines must confirm accounts and objects actually work per policy.

### 7.2. Untrusted Tenant IDs in Headers or Queries

Suppose an API accepts `X-Tenant-ID: TENANT-RED` or body `{"tenantId":"TENANT-RED"}`. This may indicate **active workspace selection**, yet the server must never trust it as proof of access. Cross-check membership/role against verified identity and trusted data stores, never client strings alone.

During review, verify:

1. Requester identity is authenticated via a supported mechanism.
2. Chosen tenant belongs to the **user's permitted tenant list**.
3. Target object belongs to the appropriate tenant and scope.
4. Action/fields are allowed under current policy.
5. List, download, and background job results preserve identical scoping.

Checking `order.tenantId == request.tenantId` is insufficient if the server **fails to verify the user belongs to request.tenantId**.

### 7.3. Permissions Changing Over Time

Revocation/delegation tests on fixtures may reveal that a previously authorized user can still:

- Access old download links or previously generated exports.
- View stale responses in caches lacking user/tenant dimensions.
- Receive WebSocket subscriptions or object notifications.
- Edit via legacy API versions, secondary endpoints, or queued tasks.
- Use signed URLs still valid under an expiry window differing from business expectations.

Do not automatically flag a flaw solely because a signed URL **remains valid within its published TTL**: systems may intentionally rely on capability URLs. Inspect revocation policies, lifetimes, token scopes, and legitimate sharing designs. If the contract promises immediate revocation yet access persists, investigate further.

## 8. Easy-to-Miss BOLA Variants

### 8.1. Bulk Operations: Check Every Element

~~~http
POST /api/documents/batch-download HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_A_REDACTED>
Content-Type: application/json

{"documentIds":["DOC-A1","DOC-B2"]}
~~~

Using fixtures only, DOC-A1 belongs to A and DOC-B2 to B. Under a read-own-only policy, the server must **never return DOC-B2's content to A**. The API may reject the whole batch or return only permitted items if the contract specifies **partial success**. Never rely on a single overall status code; inspect **every item and payload**.

A common bug: code checks permissions on **the first object** and queries all `ids`. Test both `[allowed, disallowed]` and `[disallowed, allowed]` orders using fixtures to expose flawed loop assumptions.

### 8.2. Exports and Asynchronous Jobs

A workflow may span:

~~~text
POST /api/reports        -> create job by accountId
GET  /api/reports/{jobId} -> poll status
GET  /api/reports/{jobId}/download -> download file
~~~

Checking permissions solely at **job creation** is not enough. The server must also:

- Verify the user can generate reports for the **target account/project**.
- Exclude out-of-scope data inside the **worker/background query**.
- Restrict **job status and download results** to authorized principals per policy.
- Check object storage files, signed URLs, and lifetimes per specification.
- Clean up test artifacts; never export real user data.

A BOLA defect can hide in the **download URL** even when job creation properly checks ownership.

### 8.3. GraphQL: One Endpoint, Many Object Operations

~~~graphql
query OrderForViewer($id: ID!) {
  order(id: $id) {
    id
    status
  }
}
~~~

In GraphQL, every request may hit `POST /graphql`. BOLA happens inside **resolvers** accepting `id` and returning unauthorized objects. Distinguish:

- Read queries, update mutations, object-scoped subscriptions.
- Root resolvers vs **nested fields** (e.g., order → invoice → download URL).
- Batches/aliases: multiple objects inside one GraphQL request.
- Tenant and role derived from **trusted server context**.
- Partial responses: `data` and `errors` may coexist; inspect **which nodes leaked**.

Never look only at GraphQL's HTTP `200`: even alongside `errors`, partial `data` can expose unauthorized fields.

### 8.4. WebSockets, SSE, and Subscriptions

Realtime systems may use hypothetical messages like:

~~~json
{"action":"subscribe","documentId":"DOC-A1"}
~~~

In authorized testing, verify:

- Subscribe permission on the object at registration time.
- How sessions/roles bind to the connection.
- Permissions upon event delivery or after revocation, if policy requires.
- No cross-tenant broadcast into shared channels.
- Merely knowing `roomId` or `documentId` does not grant access.

HTTP DAST scanners may **miss realtime messages entirely**. Use integration tests with approved fixtures and test clients; record `COVERAGE_GAP` for untested transports.

### 8.5. File Paths, Caches, and Indirect References

Examples:

- `GET /api/files/{fileId}/preview`
- `GET /api/attachments/{attachmentId}/thumbnail`
- `GET /api/jobs/{jobId}/result`
- `GET /api/orders/{id}/history`

Never assume protecting an object's main route protects **all variants** and storage backends. Evaluate **each object, action type, and delivery path**; cache keys or CDN policies can leak data across users if permissions are not partitioned properly.

## 9. Verification Workflow with Browser and ZAP

**ZAP** can observe and replay HTTP messages in test environments; swapping an object ID in a request and inspecting responses is effective when **using strictly approved fixture IDs**. However, ZAP **does not know** each object's owner or policy, so automated scans rarely confirm BOLA from status codes alone.

### Step 1 — Lock ROE and Endpoint List

Record exact API/UI routes to test, A/B accounts, tenants, fixture objects, permitted methods, timeframes, request caps, and side-effecting steps. Exclude unapproved APIs.

### Step 2 — Separate Two Independent Sessions

Use two browser profiles or isolated session environments for A and B. In ZAP, use managed context/session setups so A's cookies or bearer tokens **never leak onto** B's requests.

Never paste raw tokens/sessions into tickets, source code, or reports. When replaying, authorized tools/harnesses must fetch valid test credentials from proper secret management.

### Step 3 — Capture Valid Baseline Requests

For A, open fixture object A101 through the normal UI/API flow. Record `method + route pattern + response schema` and confirm A101 data. Repeat for B/B202.

If a baseline returns login HTML instead of JSON, fix session setup first. If blocked by WAF, rate limits, or infra errors, log a **setup/coverage gap**; prerequisites for BOLA testing are unmet.

### Step 4 — Prepare a Cross-User Test Case

Pick **only known fixture objects** like A101—never enumerate IDs. Using B's exact session, request A's object with the owner-approved method and content type. If the endpoint requires dynamic CSRF tokens/nonces/versions, obtain them via **B's legitimate workflow**.

Never disable auth, WAF, or CSRF just to force a test through.

### Step 5 — Compare Both Data and State

- Inspect whether responses expose unauthorized fields/objects.
- For approved mutations, confirm **object A is unchanged** and zero unintended events/notifications fired.
- For exports/jobs, check permissions on both output files and metadata.
- For GraphQL, inspect `data` and `errors` per field.
- For denied sessions, confirm app handlers/authz processed the request rather than a WAF block page.

Do not merely compare 200 vs 403. A 204 can hide an unauthorized write; a 200 can be a login form or JSON error.

### Step 6 — Iterate Along Policy Axes, Not IDs

If approved, test cross-tenant user C, staff role with specific assignments, revoked objects, and nested/batch flows. Aim for **diverse authorization relationships**, not higher ID counts.

### Step 7 — Triage and Stop on Confirmed Signals

If B receives A's data or alters A against policy, **halt expanding tests**, sanitize sensitive evidence, and notify the owner per process. Do not issue further requests to prove broader impact without separate approval.

### Step 8 — Restore and Report

Restore fixtures, revoke temporary test tokens/sessions if required, and purge export files, queued jobs, and events. Reports must state conditions, policy, test cases, sessions, verdicts, and **observation limits**. Never retain raw PII-laden responses unless essential and strictly secured.

### 9.1. Tool Pitfalls When Comparing Two Sessions

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Both A/B receive 401 | Invalid token/session | Re-verify baselines |
| B gets 403 from WAF | WAF blocked before app | Log gap; never mark authz pass |
| B gets 403 from CSRF | Missing session-bound dynamic token | Fix test setup; never disable protection |
| A101 returns 404 even for A | Fixture deleted/state changed | Restore test data |
| ZAP retains A's cookie on B's request | Cookie jar/session contamination | Isolate sessions; discard run |
| 200 response is login HTML | Session expiry/redirect | Inspect content type and logged-in signal |
| Requests hit 429/503 | Quota/infra | Stop per ROE, report untested |
| Mutation gets 409/412 | Stale version/ETag | Fetch current fixture version via valid flow |

**A completed scanner run does not mean cases were evaluated.** Requests blocked by WAF/rate limits before reaching the handler prove nothing about object-level authorization.

## 10. Reading Java/Spring Code: Where Do Flaws Hide?

### 10.1. Anti-Pattern: Authenticated Without Object Scoping

Illustrative Spring MVC example:

~~~java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class UnsafeOrderController {
    private final OrderRepository repository;

    UnsafeOrderController(OrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    @PreAuthorize("isAuthenticated()")
    OrderDto read(@PathVariable UUID id) {
        Order order = repository.findById(id)
                .orElseThrow(NotFoundException::new);
        return OrderDto.from(order);
    }
}
~~~

This assumes application types `OrderRepository`, `Order`, `OrderDto`, and `NotFoundException`. `isAuthenticated()` confirms login yet **never checks whether the user holds access to `id`**. Absent compensating controls in services/repositories, BOLA risk exists.

Do not conclude from the controller alone if the system uses **database row-level security** or enforcement at another layer: verify whether those controls apply consistently on the target request. Still, this snippet is a **high-priority review candidate**.

### 10.2. Safer Scoped-Query Pattern

A straightforward solution when **each order belongs to one user**, with no sharing:

~~~java
import java.util.UUID;
import org.springframework.security.core.Authentication;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.stereotype.Service;

@RestController
class SecuredOrderController {
    private final OrderAccessService service;

    SecuredOrderController(OrderAccessService service) {
        this.service = service;
    }

    @GetMapping("/api/orders/{id}")
    OrderDto read(@PathVariable UUID id, Authentication auth) {
        return service.readForOwner(id, auth.getName());
    }
}

@Service
class OrderAccessService {
    private final OrderRepository repository;

    OrderAccessService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderDto readForOwner(UUID id, String verifiedUsername) {
        Order order = repository
                .findByIdAndOwnerUsername(id, verifiedUsername)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND));
        return OrderDto.from(order);
    }
}
~~~

This is an **illustrative pattern**, relying on an app-defined repository method returning `Optional<Order>` and Spring Security's `Authentication` from an authenticated request. `auth.getName()` must map to a stable, trusted identity; never substitute usernames from queries/bodies.

Conditions for correctness:

- The repository genuinely filters `id AND owner` in the executed query.
- `OrderDto` exposes only fields the requester may read.
- Endpoints sit behind valid filter chains/authentication (blocking anonymous calls to sensitive actions).
- For **multi-tenancy**, queries/policies must add tenant verified from server principal/context.
- If **sharing or staff roles** exist, a simple owner check will **wrongly deny** valid accesses; encode explicit policies with positive/negative tests per role.
- Other endpoints—update, export, download—must enforce identical scoping; fixing one GET does not protect other operations.

### 10.3. Multi-Tenancy and Service Policies

Illustrative query pattern for tenant-isolated objects:

~~~java
// Example Spring Data JPA repository signature.
Optional<Order> findByIdAndTenantIdAndOwnerId(
        UUID id, UUID tenantId, UUID ownerId);
~~~

`tenantId` and `ownerId` must originate from **verified identity/session or checked membership**, never copied blindly from request bodies. Where business policy supports team sharing, express conditions in a policy service or matching query rather than dropping ownership checks altogether.

### 10.4. Updates Must Check Permissions Before Writing

For write operations:

1. Resolve verified identity and authorized tenant.
2. Verify permission to **update the specific object and fields**.
3. Scope the update operation to the object.
4. Handle concurrency/versioning and verify affected row counts on scoped updates.
5. Keep checks and writes in one transaction free of **TOCTOU** (*time-of-check to time-of-use*) gaps.
6. Log audit metadata without secrets or unnecessary sensitive values.

One approach is a **scoped SQL update inside a transaction**:

~~~sql
-- SQL pseudocode; :... parameters must be bound, never string-concatenated.
UPDATE orders
SET display_label = :newLabel, version = version + 1
WHERE id = :orderId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedUserId
  AND version = :expectedVersion;
~~~

Check updated row counts per contract: `0` may mean unauthorized, non-existent, stale version, or disallowed state. Avoid returning errors revealing existence of unauthorized objects. This pattern does not cover all business rules, co-owners, or sharing; tailor to real policy.

### 10.5. Additional Defenses

- Apply **deny by default** for unspecified permissions.
- Enforce object controls in a shared **service/policy layer**, rather than hiding buttons or guarding only one controller.
- For multi-tenant apps, consider **row-level security**, ensuring proper context/transaction setup and testing.
- Never trust client-supplied owner/tenant fields without verifying membership and policy.
- Never treat `@PreAuthorize("isAuthenticated()")` as proof of object-level checks.
- Log audits using authorized event/account/object IDs without saving tokens or personal content.
- Re-evaluate permissions when **downloads/job executions** occur asynchronously if required by policy.

**No single annotation protects every object.** Decisions depend on the relationship among requester, object, and operation at execution time.

## 11. SAST: Detecting BOLA Candidates and Understanding Limits

SAST locates where object references flow from requests into query/write calls without clear or sufficient authorization checks. Yet because **authorization is semantic and policy-driven**, no single syntactic pattern proves all BOLA defects.

### 11.1. Semgrep Review Rule, Not an Auto-Vulnerability Verdict

A basic Semgrep rule flagging `findById` repository calls:

~~~yaml
# Illustrative review-signal rule; test on your active Semgrep version.
rules:
  - id: java-unscoped-findbyid-review
    languages: [java]
    severity: INFO
    message: >-
      Verify whether object lookup is scoped by owner/tenant/membership
      and operation policy.
    pattern: $REPO.findById($ID)
~~~

The rule's scope is **very broad**; it flags completely safe code such as:

- A service calling `findById` and immediately checking `authorizationService.canRead(user, object)` **before returning data**.
- A repository/ORM enforcing row-level policies invisibly to the rule.
- Fixture code or verified internal jobs holding legitimate admin privileges.
- Lookups for non-disclosing actions scoped safely elsewhere.

Therefore, **never use this rule alone to fail CI** or assert an "IDOR vulnerability". It is a review heuristic. Searching solely for `findById` also **misses** custom repositories, GraphQL resolvers, native SQL, file object storage, caches, and differently named methods.

### 11.2. Positive/Negative/Edge Fixtures for Detection Tuning

| ID | Fixture | Ground Truth per Stated Policy |
| --- | --- | --- |
| P-READ | Authenticated controller, `findById(id)` returns order unchecked | Positive if no compensating guard |
| P-WRITE | Updates object by client ID without owner/tenant check | Positive |
| P-NESTED | Checks project P yet returns task T outside P | Positive |
| P-BATCH | Checks only first item and returns out-of-scope items | Positive |
| N-SCOPED | `findByIdAndOwnerIdAndTenantId` using trusted principal/tenant | Negative when policy covered |
| N-POLICY | `findById` followed by genuine policy check before read/write | Negative |
| N-SHARED | Object A shared cleanly with B | Negative per sharing policy |
| E-RLS | Repository lookup protected by DB row-level security | Requires runtime/DB policy verification |
| E-QUEUE | Request enqueues authorized job, worker reads data later | Requires contract-based flow/job modeling |

**Key takeaway:** fixture `N-POLICY` can still trigger a naive **`findById` rule**. When tuning FPs, refine the rule or label "needs review"—**never alter ground truth** to match tool output.

### 11.3. CodeQL and Data Flow

CodeQL supports tracking data/reference flows from:

- **Sources:** `@PathVariable`, `@RequestParam`, `@RequestBody`, GraphQL arguments, message payloads.
- **Queries:** JPA repositories, JDBC, ORM/session APIs, storage SDKs, custom helpers.
- **Auth context:** principals, verified JWT claims, session memberships/tenants, policy engines.
- **Sinks:** DTO/response returns, updates/deletes, file exports, job creation, message publishing.
- **Guards:** server-side object authorization, tenant scopes, membership checks.

Yet CodeQL cannot infer internal sharing policies without **models and contracts**. A query can find candidates where "request ID reaches lookup without an observed guard", yet proving **no guard exists on any branch** and that the guard is strong enough is hard; FPs/FNs arise from wrappers, annotations, frameworks, DB RLS, or async side effects.

A sound query/model workflow:

1. Verify the CodeQL database **extracted target Java/Spring modules**, generated code, and dependencies accurately.
2. Define scope: e.g., "object lookup taking request ID and returning private objects without a policy check".
3. Write **positive** fixtures: direct + wrapper + nested/batch.
4. Write **negative** fixtures: scoped repository queries or proven policy checks.
5. Add custom source/sink/summary models for internal libraries if needed.
6. Run query tests comparing expected/actual; **never accept new golden baselines** if positives regress.
7. Cross-verify runtime behavior with DAST on fixtures, especially where static modeling is ambiguous.

If a critical module failed extraction/parsing, treat that as **COVERAGE_INCOMPLETE**, not "CodeQL found no BOLA so we are safe".

## 12. Turning Verification into Application Regression Tests

Once a BOLA defect is fixed, tests must prevent recurrence. Testing only that user A reads A101 **is not enough**: you need negative tests proving B **cannot read A101**, plus tenant/role cases per policy.

### 12.1. Standard Regression Matrix

| Group | Condition | Expected Behavior |
| --- | --- | --- |
| **Positive control** | A reads owned A101 | Succeeds with valid DTO |
| **Positive control** | B reads owned B202 | Succeeds |
| **Negative cross-user** | B reads unshared A101 | No A101 data leaked |
| **Negative cross-tenant** | C in BLUE reads A101 in RED | No unauthorized data or metadata leaked |
| **Negative mutation** | B edits A101 | A101 state unchanged |
| **Negative nested** | B passes A's task ID under B's project | Task A not returned |
| **Negative batch** | A requests `[A1,B2]` | B2 not returned; matches partial/atomic contract |
| **Positive share** | A shares object legitimately with B | B views within granted scope and fields |
| **Negative revoke** | B's access just revoked | Denied across revocation-covered paths |
| **Negative property** | A tries editing admin-only field | Server rejects/strips per policy |
| **Invalid setup** | Expired session, WAF block, or missing fixture | Never counted as passing authz test |

Derive **expected** outcomes from owner-confirmed policy—never run the server first and copy its actual behavior back as expected.

### 12.2. Spring MockMvc Integration Test Example

The snippet below shows how to test an owner-only order read API. Assuming the controller uses `Authentication.getName()` and `OrderAccessService` as shown earlier, with a `MockMvc` class configured for Spring Security Test and fixtures A101/B202:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

// These are method fragments inside a test class with injected MockMvc mvc.
// UUID_A101 and UUID_B202 are fixture-generated UUIDs.

void ownerCanReadOwnOrder() throws Exception {
    mvc.perform(get("/api/orders/{id}", UUID_A101)
            .with(user("user-A")))
       .andExpect(status().isOk())
       .andExpect(jsonPath("$.id").value(UUID_A101.toString()));
}

void otherUserCannotReadOrder() throws Exception {
    mvc.perform(get("/api/orders/{id}", UUID_A101)
            .with(user("user-B")))
       .andExpect(status().isNotFound());
}
~~~

Notes:

- These are **illustrative fragments**, not a full test class, and depend on security config, fixtures, imports, and annotations.
- `404` in the negative test reflects the **example policy** above; other systems may use `403`.
- If an API returns the expected status yet leaks data in error bodies/traces, add assertions verifying **no sensitive fields appear**.
- For mutations, compare pre/post fixture database state and emitted events/jobs.
- Unit tests mocking the service around a controller **can miss** real repository/policy bugs; include integration tests reaching a representative data layer.
- Configure test users and privileges accurately; `@WithMockUser` assigning only a role without reconstructing tenant/membership can mislead.

### 12.3. State-Constrained Write Test Structure

A strong mutation test follows:

~~~text
Given:
  ORDER-A101 belongs to user-A, status DRAFT
  user-B is authenticated and can call update-order function
  user-B has NO permission to edit ORDER-A101

When:
  user-B requests to change a harmless field on ORDER-A101
  using the authorized staging test flow

Then:
  application rejects operation per policy
  ORDER-A101 remains byte-for-byte or semantically unchanged
  no unauthorized outbound event/job was created
  expected audit metadata is recorded, without leaking data

Finally:
  restore fixture and revoke temporary sessions if required
~~~

This is a **test plan**, not an instruction to mutate out-of-scope user objects. Tie results to the **exact commit/build** under evaluation.

### 12.4. Testing Object Sharing Contracts

For shared objects, **allow cases** are crucial so BOLA fixes do not become overly strict and break legitimate sharing:

1. A creates a fixture file.
2. A grants **viewer** access to B through the approved workflow.
3. B reads the file within viewer scope, unable to edit/delete.
4. A revokes access per policy.
5. B can no longer read via API, preview/download, or cache per contract.

A naive "always enforce `owner == user`" check stops one BOLA bug while **breaking sharing features**. Rules must reflect true permission relationships.

## 13. Triaging Findings: Evidence, TP, FP, FN, and Gaps

### 13.1. Classification Based on Policy and Execution

| Verdict | When Applicable | Action |
| --- | --- | --- |
| **TP: Verified BOLA/IDOR** | Requester obtained data or caused unauthorized changes on fixture object against policy | Halt expansion, notify owner, fix server-side, add regression |
| **Static rule FP** | SAST flagged missing check, yet DB/policy layer proven to enforce it properly | Document evidence, improve model/fixtures |
| **Dynamic alert FP** | DAST misflagged due to login page/WAF/error or misunderstood policy | Inspect response origin and baselines; avoid broad suppressions |
| **Rule FN** | Real BOLA in rule scope went unreported by scanner | Add positive regression and expand model properly |
| **Needs investigation** | Unclear sharing, tenant, role, or side-effect path | Keep open with owner and next steps |
| **Auth/setup failure** | Bad session/token, baseline failed to reach handler | Fix setup; do not judge object policy |
| **Coverage incomplete** | Untested transport, role, or module; WAF/infra blocked checks | Report gap and testing plan |
| **Risk accepted** | Real risk approved for exception handling | Record owner, expiry, mitigations; never relabel as FP |

Never equate **failing to exploit a flaw** with a **false positive**. Test conditions might be incomplete, objects in the wrong state, or sessions expired. A defect can also be proven from code/logic without triggering dangerous runtime side effects.

### 13.2. Re-Verifiable Evidence Template

~~~yaml
# Illustrative record; NOT a ZAP configuration file.
authorization_finding:
  id: "AUTHZ-BOLA-005"
  status: "CONFIRMED_IN_TEST_FIXTURE"
  environment: "authorized-staging"
  app_commit: "abc1234"
  route_pattern: "GET /api/orders/{orderId}"
  test_identity: "user-B"
  target_fixture: "ORDER-A101"
  policy_expected: "user-B cannot read ORDER-A101"
  baselines:
    user_a_own_order: "PASS"
    user_b_own_order: "PASS"
  observed: "user-B received A101 fixture fields"
  server_verification: "owner-reviewed log reference"
  evidence_ref: "REDACTED-TEST-RUN-005"
  classifier: "OBJECT_LEVEL_AUTHORIZATION"
  severity: "to-be-assessed-against-impact"
  owner: "orders-service + AppSec"
  remediation: "scope repository query to trusted principal"
  regression_test_id: "IT-BOLA-005"
  cleanup: "fixture restored"
~~~

All values are **synthetic examples**, not real scan results. In actual reports, set `status: CONFIRMED...` only with verified evidence and reviewer sign-off. Never copy bearer tokens, session cookies, PII-containing bodies, or real customer responses.

### 13.3. Assessing Priority

Impact varies widely:

- **Reading** a policy-public record is not BOLA.
- **Reading** addresses, invoices, medical history, or financial records unauthorized can pose serious security risks.
- **Modifying** another account's attributes threatens data integrity.
- **Deleting or transferring ownership** can disrupt service or hijack resources.
- **Cross-tenant export** expands breach blast radius.

Base severity on **data classification, privileges, reachability, blast radius, and verified exploit conditions**. Never assign highest severity just for sequential IDs, nor lowest severity just for UUIDs.

### 13.4. Deduplicate Only When Root Cause Is Shared

Multiple endpoints may invoke the same service method lacking an owner check. You can group them under one root cause while listing affected routes. Never merge two distinct flaws solely because they share an object ID or status code. Preserve:

- Evidenced operations.
- Untested locations.
- Fix owners and dependencies.
- Regressions for **each distinct risky access path**.

## 14. Integrating IDOR/BOLA Testing into CI/CD

CI/CD must separate **SAST reliability**, **real authorization tests**, and **DAST environment coverage**.

### 14.1. Layered Pipeline

~~~mermaid
flowchart TD
    A["PR changes controller/service/repository/ACL"] --> B["Semgrep/CodeQL SAST and code review"]
    B --> C["Unit tests for role/object policies"]
    C --> D["Integration tests with A/B, tenants, and fixtures"]
    D --> E{"Positive + negative tests pass?"}
    E -->|No| F["Block merge; inspect auth, data, and regression"]
    E -->|Yes| G["Deploy matching commit to staging with test identities"]
    G --> H["Authorized DAST/ZAP flows within rate budget"]
    H --> I{"Coverage/auth/session valid?"}
    I -->|No| J["SCAN_INCOMPLETE or TEST_SETUP_FAILED"]
    I -->|Yes| K["Triage BOLA findings and save redacted evidence"]
    K --> L["Enforce owner-backed release policy"]
    J --> L
~~~

**Never treat `status: 404` on a cross-user test as sufficient** if the baseline also failed. **Never treat 0 ZAP findings as safe** if workflows failed to run both sessions.

### 14.2. Pipeline Test Case Matrix

Partial test inventory example:

| ID | Fixture | Role | Operation | Expected | Gate |
| --- | --- | --- | --- | --- | --- |
| READ-OWN | A101 | A | Read | Allow | Mandatory |
| READ-OTHER | A101 | B | Read | Deny/no data | Mandatory |
| READ-CROSS-TENANT | A101 | C | Read | Deny/no data | When multi-tenant |
| WRITE-OTHER | A101 | B | Update safe field | Deny/no mutation | Mandatory if updates in scope |
| LIST-OTHER | Query/filter A | B | List/search | No A leaked | Mandatory for lists |
| DOWNLOAD-OTHER | FILE-A | B | Download | Deny/no content | If files exist |
| SHARE-VIEW | Shared file A→B | B | Read | Allow per scope | If sharing exists |
| REVOKED-VIEW | File A revoked from B | B | Read | Deny per contract | If revocation exists |
| GRAPHQL-NESTED | ORDER-A nested node | B | Query | No A node leaked | If GraphQL exists |
| JOB-OUTPUT | Export job A | B | Download | No A file leaked | If background jobs exist |

Never run tests exceeding **approved scope** for the live environment; substitute **unit/integration fixtures** for high-risk cases and document the unevaluated runtime gap.

### 14.3. Pre-Release Quality Gate

Illustrative policy:

~~~yaml
# Synthetic pipeline policy format; NOT an official ZAP file.
authorization_quality_gate:
  target: "staging-with-test-fixtures"
  require_valid_identity_baselines: true
  require_negative_cross_user_tests: true
  require_cross_tenant_tests_if_app_is_multitenant: true
  require_no_unauthorized_side_effects: true
  require_security_owner_for_policy_exceptions: true
  fail_if_test_scope_incomplete_on_critical_routes: true
  keep_sast_findings_separate_from_dast_execution_errors: true
  redact_evidence: true
~~~

These fields express **policy intent**, not runnable ZAP/Semgrep configuration. Pipelines must use actual approved artifacts, source commits, test data, and policy models.

### 14.4. Measuring Coverage Properly

Suppose 20 object-level test cases are in planned scope:

| Outcome | Count |
| --- | ---: |
| Executed, preconditions met, and evaluable | 14 |
| Session/token/test fixture errors | 2 |
| Blocked by WAF/rate limit/infra before app | 2 |
| Dangerous actions not authorized to test | 2 |
| **Total** | **20** |

Then **valid test execution coverage** across the planned set is:

\[
\frac{14}{20}\times100\% = 70\%.
\]

If all 14 cases find no BOLA, conclude strictly: **"no BOLA observed across 14 evaluated test cases under this policy; 6 cases remain unverified"**. Never extrapolate 70% to the whole app or 0 risk.

Also track:

- **Route/operation coverage:** which endpoints and methods have object-level tests?
- **Role/tenant coverage:** how many permission relationship tiers were observed?
- **Object lifecycle coverage:** created, shared, locked, revoked, archived, deleted.
- **Valid baseline rate:** were sessions and fixtures valid enough to interpret results?
- **Confirmed findings/FP/FN:** by contract and evidence, not raw request counts.
- **Regression stability:** which cases fail when repositories, policies, or frameworks change?

Denominators must use **consistent counting units**. One request can carry 20 object IDs, or one job can span 5 API calls; never equate `request count == testcase count`.

## 15. Practice Exercises

### Exercise A — Horizontal IDOR Between Two Users

In staging, A owns ORDER-A101 and B owns ORDER-B202. Both can read their own orders. Under B's session, reading ORDER-A101 returns fields clearly showing owner A. The spec forbids order sharing between customers.

**Task:** classify the finding and required evidence.

**Hint:** this is a **very clear BOLA/IDOR candidate**, assuming the request genuinely used B's session and hit the app handler. Record policy, both baselines, redacted response, commit, owner, and test ID. Stop expanding tests, enforce server-side object guards, and add a negative regression test.

### Exercise B — Unpredictable UUIDs

An API migrates from sequential IDs to UUID v4, yet the controller still calls `findById(id)` and returns the object unchecked. The team proposes closing the ticket because UUIDs cannot be guessed.

**Task:** is this reasoning sound?

**Hint:** no. UUIDs deter guessing but never verify whether the requester holds permission. IDs can leak through share links, logs, or workflows. Enforce object authorization regardless of ID format.

### Exercise C — Tenant in Header

An API reads `X-Tenant-ID` from requests and queries `findByIdAndTenantId(id, tenantId)`. The server never checks whether the user belongs to that chosen tenant. Tenants are TENANT-RED and TENANT-BLUE.

**Task:** what check is missing?

**Hint:** the server must verify the requester holds **membership/role in the selected tenant** and permissions on the object/operation. Matching a client-sent tenant header to the object is insufficient if callers can pick another tenant arbitrarily.

### Exercise D — GET Denied Yet Export Returns Data

`GET /api/orders/A101` under B's session is denied per policy. However, an export job lets B submit `{"orderId":"A101"}` and downloads A101's data file after completion.

**Task:** where is the flaw, and what must regressions check?

**Hint:** authorization must apply to **every operation**, including job creation, worker data queries, and output download. Add negative tests on the export flow verifying files and side effects, not just GET.

### Exercise E — Staff Read Does Not Imply Staff Edit

Assigned support staff may view order A101 but cannot edit the shipping address. A static rule checking only `ownerId` flags every staff read of A101 as BOLA.

**Task:** is this an app bug or a rule FP?

**Hint:** if policy allows assigned staff to read, flagging **missing owner match** can be an FP. Model **assignment relationships and operations**, adding positive read tests and negative update tests where the role lacks permission.

### Exercise F — Nested ID with Mismatched Parent

User A has access to project P-A. `GET /projects/P-A/tasks/T-B` returns task T-B belonging to project P-B even though A has zero access to P-B.

**Task:** what check was likely missed?

**Hint:** the server must verify the task actually **belongs to P-A** and the requester is authorized for that task/operation—not merely that the path project ID is authorized. Regressions should use fixtures from two authorized test projects.

### Exercise G — ZAP Gets 403 From Outside the App

Cross-user requests receive an HTML 403 block page from a WAF, while A's baseline to A101 succeeds. The owner confirms B's requests never reached the application.

**Task:** can you report "no BOLA exists"?

**Hint:** no. Cross-user cases are **BLOCKED_BY_WAF**; the app's object-level guard remains untested. Coordinate with the owner on an approved test path; never evade production WAFs.

### Exercise H — GraphQL Partial Response

A GraphQL query requests `order(id:A101)` and `viewer`. User B receives HTTP 200 with valid `viewer` alongside internal metadata for A101 despite contract denial.

**Task:** can 200 with `errors` be considered safe?

**Hint:** no. Inspect **returned data per field/node**, not just HTTP status. If unauthorized metadata leaked, evaluate BOLA or property-level exposure per policy.

### Exercise I — Object with Revoked Sharing

User A previously shared DOC-A with B; after revocation, B still downloads the file via a signed URL with a 15-minute TTL. Product docs promise revocation takes effect "immediately across all downloads".

**Task:** what must be verified before concluding?

**Hint:** check the revocation contract, token scope, file owner, caches, and enforcement point. If policy mandates immediate revocation yet the URL still works, investigate further using approved fixture files and test flows.

## 16. IDOR/BOLA Testing Checklist

### Scope and Data

- [ ] ROE, owner, build/commit, accounts, and test bounds agreed upon.
- [ ] Synthetic object fixtures used; zero real ID probing or out-of-scope resources.
- [ ] A/B sessions isolated; tokens/CSRF/nonces handled per contract.
- [ ] Expected permissions defined by **role + tenant + object + operation + state**.
- [ ] Confirmed test objects exist and were not mutated by other jobs.

### Entry Points and Operations

- [ ] Inspected path/query/body and nested object IDs.
- [ ] Checked list/search/filter endpoints and server-side scoping.
- [ ] Covered read, update, delete, share, and sensitive workflows per permissions.
- [ ] Considered batch, export/jobs, file download/preview, GraphQL, and realtime if in scope.
- [ ] Never relied on UUIDs, hidden buttons, or client-sent ownerId/tenantId.
- [ ] Assessed field-level access separately when readable objects contain restricted properties.

### Result Verification

- [ ] Baselines A→A and B→B passed before evaluating B→A/A→B.
- [ ] Verdicts based on response bodies and server state, not HTTP status alone.
- [ ] Distinguished app 403/404 from WAF, CSRF, sessions, and infra errors.
- [ ] For mutations, verified fixture data unchanged and zero side effects.
- [ ] For sharing/revocation, expectations confirmed with owner.
- [ ] Findings classified as TP/FP/FN/needs investigation/coverage gap with evidence.

### Remediation and CI/CD

- [ ] Object-level controls enforced **server-side**, bound to trusted principal/tenant.
- [ ] Queries/policies properly scoped, beyond `isAuthenticated()` or naive owner checks.
- [ ] Properties, parent–child relationships, background jobs, and concurrency verified as needed.
- [ ] Positive and negative regression tests exist for each critical operation.
- [ ] Semgrep/CodeQL applied within scope limits, never equating syntactic patterns directly with vulnerabilities.
- [ ] CI reports findings, preconditions, and valid coverage separately.
- [ ] Evidence, requests, and logs redacted; test objects restored.
- [ ] Unexecuted areas recorded as **NOT_TESTED/COVERAGE_INCOMPLETE**, never assumed safe.

## Key Takeaways

**IDOR/BOLA is a defect in authorization over target objects, not merely predictable IDs.** A validly authenticated user permitted to invoke a function may still **lack permission on a specific object**, whether the ID arrives via path, query, JSON, GraphQL, file URLs, or export jobs. Sound testing begins with **clear policies and A/B fixtures**, establishes per-account baselines, tests cross-user/cross-tenant cases within authorized scope, and proves **zero leaked data or side effects**. SAST with Semgrep/CodeQL surfaces review-worthy code paths; DAST with ZAP and integration tests verify runtime behavior while separating auth/session/WAF/coverage gaps from real authorization enforcement. Fixes belong in **server-side policies and scoped data access**, backed by role–object–operation regressions and honest CI/CD coverage reporting.
