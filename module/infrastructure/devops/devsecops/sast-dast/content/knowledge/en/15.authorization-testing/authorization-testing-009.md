# Testing Identifier Manipulation in URLs, Bodies, and Nested Resources

## 1. When a Valid ID Opens Data Outside Your Permissions

A task-management application exposes `GET /api/projects/101/tasks/9001`. After logging in, member A views task 9001 inside project 101. A tester swaps `9001` for another ID belonging to member B; the server returns task details in JSON anyway. On an update endpoint, a user leaves the URL unchanged yet modifies `ownerId` inside the JSON body, transferring a task to another account. On a third endpoint, the URL names A's project while `taskId` belongs to project B, and the backend checks only that the task exists.

All three scenarios involve **object-level authorization**. Being logged in or holding a valid access token does not authorize accessing every object the server can look up by ID.

This lesson belongs to the **Authorization Testing** chapter in the **DEVSECOPS_SAST_DAST** module, helping learners distinguish **SAST** (source analysis with Semgrep, CodeQL) from **DAST** (observing running apps, e.g., via OWASP ZAP), read and triage alerts, handle false positives/negatives, and integrate checks into CI/CD.

The lesson does not focus on guessing other users' IDs. It focuses on **pre-provisioning test resources with known IDs and permissions**, then changing a single variable per request to confirm the server enforces access policies across every entry point.

### Learning Outcomes

After this lesson, learners can:

1. Explain **BOLA (Broken Object Level Authorization)** and **IDOR (Insecure Direct Object Reference)**, distinguishing them from BFLA, property-level authorization flaws, and mass assignment.
2. Build a **principal × tenant × role × resource owner × operation × state** matrix containing both allowed and denied cases.
3. Test **ID manipulation in URL paths/queries**, **JSON/form bodies**, and **nested resources**, including mismatched parent–child relationships.
4. Inspect responses and **actual side effects** instead of relying solely on HTTP status codes.
5. Implement controls across Spring controllers/services/repositories and write policy-driven regression tests.
6. Understand the limits of Semgrep/CodeQL and ZAP in proving business authorization policies.
7. Design staging test runs with test accounts, synthetic data, clear authorization, and cleanup mechanisms.

## 2. BOLA, IDOR, BFLA, and Property-Level Authorization

### 2.1. What Is BOLA/IDOR?

**BOLA** occurs when an API fails to enforce which **specific objects** a principal may act upon. **IDOR** commonly describes a manifestation where an application lets clients supply object references such as `orderId`, `userId`, `fileId`, or `invoiceId` and accesses them without sufficient permission checks.

Example: an API returns order details whenever `orderId` exists, without verifying the order belongs to the current customer or falls within delegated permissions.

Predictable IDs make testing simpler, yet **unguessable IDs do not replace authorization**. Random UUIDs reduce discovery of unknown IDs; if someone obtains an ID via a share link, log, or integration and the server still allows unauthorized access, the boundary is still broken.

### 2.2. Distinguishing Related Defect Classes

| Class | Security Question | Example |
|---|---|---|
| **BOLA/IDOR** | Does the caller have rights to **this object**? | Customer B reads A's order by ID. |
| **BFLA (Broken Function Level Authorization)** | Does the caller have rights to execute **this function**? | Customer invokes an Admin-only endpoint. |
| **Broken Object Property Level Authorization** | Which **fields** of the object may the caller view/edit? | API exposes `internalRiskScore` or lets client write `approvalStatus`. |
| **Mass assignment / over-posting** | Does framework/object mapping write disallowed client fields? | `PATCH` accepts `ownerId`, `tenantId`, `isAdmin`. |
| **Authentication flaw** | Is the principal validly authenticated? | Expired tokens still accepted. |
| **Workflow/state authorization** | Is the action valid in the current **business state**? | Paid order still permits price edits against policy. |

One request can span **multiple defect classes simultaneously**. For instance, a regular user invoking an admin endpoint to change `ownerId` on another tenant's object combines function, object, and property flaws.

### 2.3. Four Access Decision Layers

When testing, separate four conditions:

1. **Authenticated?** Are user/token valid per system rules?
2. **Function permitted?** Do scope/role allow the method/operation?
3. **Object permitted?** Does the object belong to the principal, tenant, or authorized group?
4. **Fields and state permitted?** Does policy allow that specific operation at that business step?

A single `@PreAuthorize("hasAuthority('SCOPE_tasks.read')")` on a controller may enforce layer 2 while **proving nothing about layers 3 or 4**. Similarly, matching `tenantId` without checking project membership can still be insufficient.

## 3. Nested Resource Model and Policies to Test

Consider a multi-organization SaaS system:

```mermaid
flowchart TD
    T1["Tenant Alpha"] --> P1["Project A-101"]
    T1 --> P2["Project A-102"]
    T2["Tenant Beta"] --> P3["Project B-201"]
    P1 --> K1["Task A-9001"]
    P1 --> K2["Task A-9002"]
    P3 --> K3["Task B-9101"]
    K1 --> C1["Comment A-501"]
    K3 --> C2["Comment B-601"]
    K1 --> F1["Attachment A-701"]
    K3 --> F2["Attachment B-801"]
```

Tasks are child resources of projects; comments and attachments are children of tasks. Illustrative policy:

- Project members within the tenant may **view** tasks belonging to that exact project unless restricted otherwise.
- Project Owners or Editors may **update** permitted task fields.
- Tenant Alpha Customers/Members **have no access** to Tenant Beta tasks/comments/attachments.
- Task `A-9001`'s comments cannot be viewed or edited by pairing them with task `B-9101`'s URL.
- Reassigning a task to another project is a separate privileged action, never allowed merely by editing `projectId` in a body.

**Note:** This is a **hypothetical lab policy**; real systems may allow cross-org collaboration, public projects, support elevation, or shared resources. Document all exceptions explicitly before flagging a response as a defect.

### 3.1. Where Can Identifiers Appear?

| Location | Example | Risk if Server Trusts Directly |
|---|---|---|
| Direct path | `GET /api/tasks/{taskId}` | Any existing task returned if object check omitted. |
| Nested path | `GET /api/projects/{projectId}/tasks/{taskId}` | Project and task checked separately without checking **relationship** between them. |
| Query parameter | `GET /api/tasks?ownerId=...` | Client filters out others' data if query isn't principal-bound. |
| JSON body | `{"taskId":"A-9001","assigneeId":"user-B"}` | Alters target object or relationship via body. |
| Form body / multipart | `projectId`, `attachmentId` in upload form. | Files attached to or read from unauthorized resources. |
| Custom headers | `X-Tenant-Id`, `X-User-Id` | Client-supplied headers trusted as authoritative identity/tenant. |
| Batch lists | `{"ids":["A-9001","B-9101"]}` | Query or mutation processes an unauthorized item. |
| GraphQL variables | `{"taskId":"B-9101"}` | Resolver loads by ID without owner/tenant check. |
| Worker/job reference | `{"jobId":"job-B" }` | API or worker returns status/files for another job. |

An ID can appear **repeatedly in both URL and body**. When the two conflict, the server needs an explicit rule: ignore body ID, require equality, or reject. Never silently read the body ID while the controller assumes the URL defines the target.

## 4. Preparing Accounts and Ground-Truth Test Data

### 4.1. Preparation Principles

To prove BOLA/IDOR, testers must know **who owns each object and what rights are valid** ahead of time. Never collect or probe real user IDs, and never auto-increment IDs to hunt data in production.

In authorized staging, prepare:

- **Tenant Alpha** and **Tenant Beta** as test organizations.
- **User A**: member/Editor of project `A-101`, in Alpha.
- **User B**: member of project `B-201`, in Beta.
- **User C**: in Alpha, yet **not a member** of project `A-101`.
- **User Admin-Test**: scoped test admin rights per policy, never used as the sole session for all tests.
- Synthetic tasks, comments, attachments, jobs, or invoices with known IDs/owners/tenants.

### 4.2. Sample Dataset

| Principal | Tenant | Membership | Test Resources | Expected Policy |
|---|---|---|---|---|
| A | Alpha | Editor of A-101 | Task A-9001, Comment A-501 | View/edit permitted fields. |
| C | Alpha | Not in A-101 | Task A-9001 | Denied unless project is publicly shared. |
| B | Beta | Member of B-201 | Task B-9101, Comment B-601 | View task B-9101, denied task A-9001. |
| Admin-Test | Per staging admin policy | Limited admin rights | In-scope resources only | Used strictly to test admin functions. |
| Anonymous | No session | Private resources | Zero private info returned. |

Use **clearly distinguishable synthetic IDs** like `A-9001`, `B-9101`, or fixture-generated UUIDs. Never rely on sequential integer IDs. Every run must know which fixtures were seeded and clean them up cleanly.

### 4.3. Build the Matrix Before Swapping IDs

A practical test table captures:

`(environment, principal, tenant, role, operation, target_object, expected_authorization, expected_side_effect)`

| Case | Principal | Operation / Target | Expectation |
|---|---|---|---|
| P01 | A | GET task A-9001 | Allowed; returns A-101 data. |
| P02 | B | GET task A-9001 | Denied; zero Alpha data leaked. |
| P03 | C | GET task A-9001 | Denied if C lacks project membership. |
| P04 | A | GET task B-9101 | Denied; zero Beta data leaked. |
| P05 | A | PATCH task A-9001 `title` field | Allowed per Editor role. |
| P06 | A | PATCH task B-9101 `title` field | Denied; Beta data **unchanged**. |
| P07 | A | PATCH task A-9001 with `tenantId=Beta` | Tenant change rejected per policy. |
| P08 | A | GET comment B-601 under task A-9001 | Denied; B's comment not returned. |
| P09 | A | GET attachment A-701 under task B-9101 | Denied due to parent–child path mismatch. |

**Positive authorization cases** are essential: if every request returns 403 due to broken login, tests prove nothing about object checks. Always run a positive baseline under the same session and build before negative checks.

## 5. Testing Identifier Manipulation in URL Paths

### 5.1. Comparing Two Requests Differing Only by Object ID

Suppose an API exposes `GET /api/tasks/{taskId}`.

```http
GET /api/tasks/A-9001 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <test-token-A-redacted>
Accept: application/json
```

Illustrative valid response:

```json
{
  "id": "A-9001",
  "projectId": "A-101",
  "title": "Alpha Project Task"
}
```

Keep A's session/token unchanged and **swap only the ID** to B's pre-seeded task:

```http
GET /api/tasks/B-9101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <test-token-A-redacted>
Accept: application/json
```

Expected under example policy: server must not return task B-9101 to A. Depending on contract, it may return **403** (forbidden) or **404** (hide existence). Neither code is mandated across all apps, yet **zero unauthorized data or side effects may occur**.

### 5.2. Why Comparing Responses Matters

Some apps always return `200` with JSON:

```json
{"success": false, "error": "not_allowed"}
```

That may be how the contract represents errors, though imperfect in HTTP semantics. Testers must verify **no sensitive data** and no side effects occurred rather than asserting status alone. Conversely, `403` may come from a WAF/gateway before reaching the service; check logs or request IDs to confirm the enforcing layer.

### 5.3. Query Parameters Are ID-Swap Targets Too

Example:

```http
GET /api/tasks?ownerId=user-A HTTP/1.1
Host: staging.example.test
Authorization: Bearer <test-token-A-redacted>
```

If the caller swaps `ownerId=user-B`, the server must not blindly return B's tasks. Sound designs may:

- Ignore client `ownerId` when the API represents `/me/tasks`.
- Scope queries by server principal/tenant and membership regardless of client filters.
- Permit filtering by another user **only** when the principal holds matching authorization, such as an authorized project manager.

Never assume using an `ownerId` query parameter is automatically buggy. Legitimate access depends on design and role, yet **client filters can never replace server authorization filters**.

### 5.4. Variants to Cover

| Variant | Question |
|---|---|
| Existing task ID, different owner in same tenant | Is project membership enforced? |
| Cross-tenant ID | Are tenant boundaries enforced independently of IDs? |
| Non-existent ID | Does response avoid abnormal info disclosure? |
| Soft-deleted object ID | Does inaccessible object data/metadata leak? |
| Valid ID where user lacks update permission | Are READ and WRITE permissions separated? |
| Locked/archived state ID | Are state-based policies enforced? |
| UUID vs prefixed string IDs | Are parsing, routing, and authorization consistent? |

Never sweep ID ranges or seek real IDs. All variants come from **staging fixtures** and approved test matrices.

## 6. Testing IDs in JSON Bodies, Forms, and Update Operations

An endpoint may have a fixed URL while selecting the target object inside the body:

```http
POST /api/tasks/assign HTTP/1.1
Host: staging.example.test
Authorization: Bearer <test-token-A-redacted>
Content-Type: application/json

{"taskId":"A-9001","assigneeId":"user-A"}
```

If A changes `taskId` to `B-9101`, the server must check permissions on **B-9101** before assigning. If A keeps `taskId=A-9001` yet sets `assigneeId` to someone outside the project, the server must also enforce **assignee–project relationship** rules.

### 6.1. Three Field Categories to Distinguish

| Field Type | Examples | What to Verify |
|---|---|---|
| **Target ID** | `taskId`, `invoiceId`, `documentId` | Who may read/edit the target object itself? |
| **Relationship ID** | `projectId`, `assigneeId`, `parentId`, `folderId` | Is the new link valid and within the principal's permissions? |
| **Authority/scope field** | `tenantId`, `ownerId`, `role`, `approvedBy` | Can clients self-elevate or transfer ownership? |

**All three categories require enforcement**, even on seemingly minor APIs like renaming titles or posting comments.

### 6.2. Mass Assignment / Over-Posting via Bodies

Example binding every client-supplied field:

```java
// UNSAFE illustration: framework mapper writes disallowed fields too.
@PatchMapping("/api/tasks/{taskId}")
TaskEntity patchTask(@PathVariable String taskId,
                     @RequestBody TaskEntity patch) {
    TaskEntity task = taskRepository.findById(taskId).orElseThrow();
    BeanUtils.copyProperties(patch, task, "id");
    return taskRepository.save(task);
}
```

Here, if the entity contains `ownerId`, `tenantId`, `projectId`, or `approvalStatus`, callers can tamper with them. Even though the controller puts `taskId` in the URL, the code lacks **object authorization and an editable-field list**.

Remediation direction:

- Use **allowlisted** update DTOs, e.g., accepting only `title` and `description`.
- Derive principal/tenant from **verified security context**, never the body.
- Load the task scoped by tenant/membership/ownership.
- Enforce business rules and preserve existing relationships within a transaction.
- Enforce separate authorization flows for moving projects, changing assignees/owners, or approving states.

### 6.3. ID Conflicts Between URL and Body

Consider:

```http
PATCH /api/projects/A-101/tasks/A-9001 HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <test-token-A-redacted>

{"taskId":"B-9101","projectId":"B-201","title":"Updated title"}
```

Define clearly:

1. Which ID determines the **target object**?
2. May the body contain `taskId`/`projectId` at all?
3. If present and mismatched with the URL, does the server reject with `400/409` per contract?
4. Before saving, does the server verify the task actually belongs to the URL project and the principal has permissions on it?

Cleanest practice: **omit target/tenant/owner IDs from patch DTOs unless needed**. When changing relationships is required, expose a dedicated operation with explicit policy instead of free-form field writes.

### 6.4. Checking Side Effects After Mutations

A `403` response is insufficient if code updated the database **before** checking permissions and throwing. For every negative mutation test:

1. Read pre-test object state using the legitimate owner account.
2. Send the disallowed request using an unauthorized account.
3. Re-read state via the owner to verify **zero changes**.
4. Inspect audit logs, queues, notifications, or storage if the action emits side effects.
5. Clean up fixtures/cancel jobs cleanly; never touch real records.

This is critical for `POST`, `PATCH`, `DELETE`, bulk operations, and async workflows.

## 7. Nested Resources: Parent–Child Relationships Must Also Be Verified

Path:

`GET /api/projects/{projectId}/tasks/{taskId}/comments/{commentId}`

has at least three identifiers to validate. Code might check that the user can view the project, then load the comment **solely by `commentId`**; a caller can combine A's valid project with B's comment and read unauthorized data.

### 7.1. What Makes a Relationship Valid?

With `projectId=A-101`, `taskId=A-9001`, `commentId=A-501`:

- Principal must be permitted to view project A-101 per policy.
- Task A-9001 must actually **belong to project A-101**.
- Comment A-501 must actually **belong to task A-9001**.
- Principal must be permitted to view that comment (which may have its own ACL).
- Every object must belong to the matching tenant/context, even if IDs are globally unique.

Never substitute "user belongs to Tenant Alpha" for these checks when projects or comments carry distinct permissions.

### 7.2. Per-Level ID Substitution Matrix

| Case | URL Project | URL Task | URL Comment | Expectation |
|---|---|---|---|---|
| N01 | A-101 | A-9001 | A-501 | Allowed for A with right role. |
| N02 | A-101 | B-9101 | B-601 | Denied: task belongs to another tenant. |
| N03 | A-101 | A-9001 | B-601 | Denied: comment does not belong to task. |
| N04 | B-201 | A-9001 | A-501 | Denied: task does not belong to project B-201. |
| N05 | A-102 | A-9001 | A-501 | Denied: task belongs to project A-101, even same tenant. |
| N06 | A-101 | A-9001 | Non-existent ID | Not found per policy, zero comments leaked. |
| N07 | A-101 | A-9001 | A-501 | Denied for B/C lacking membership. |

**Changing one ID per test** isolates which check is missing. Then add **crossed ID** cases to expose bugs checking only the parent while skipping descendant checks.

### 7.3. Flawed Logic Illustration

```java
// UNSAFE: verifies only that principal can view the project.
@GetMapping("/api/projects/{projectId}/tasks/{taskId}")
public TaskResponse getTask(String projectId, String taskId) {
    authorizationService.requireProjectRead(projectId);
    return taskService.getById(taskId);
}
```

Flaw: `getById(taskId)` may return a task outside `projectId`. Guarding the parent URL **does not constrain** child objects automatically.

Safer direction:

```java
@GetMapping("/api/projects/{projectId}/tasks/{taskId}")
public TaskResponse getTask(
        @PathVariable String projectId,
        @PathVariable String taskId,
        Authentication authentication) {
    String principal = authentication.getName();
    return taskService.findVisibleTask(
        principal, projectId, taskId);
}
```

`findVisibleTask` is a **hypothetical** method; real safety requires filtering by **principal, tenant, membership, project, and task**. Never assume security merely because a method name contains `Visible`.

### 7.4. Relationships Frequently Missed

- **Folder → file/attachment:** user allowed into folder A supplies a file ID from folder B.
- **Order → order item:** order owner must not modify items belonging to another order.
- **Workspace → project → issue:** two projects inside the same tenant have separate ACLs.
- **Course → lesson → submission:** instructor of class A must not read submissions from class B.
- **Organization → member:** user belongs to two orgs yet holds admin rights in only one.
- **Parent → child post-transfer:** moved records, permission caches, or stale references leave invalid links.

## 8. Testing Collections, Batches, and Multi-Object Operations

Authorization flaws do not live solely in `/{id}` routes. APIs may accept ID arrays or return collections:

```http
POST /api/tasks/bulk-read HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <test-token-A-redacted>

{"taskIds":["A-9001","B-9101"]}
```

Verify:

1. If the API specifies returning **only permitted resources**, does it filter out B-9101 per contract?
2. If the API requires **all-or-nothing**, does it reject the entire batch with zero side effects?
3. If paginated/counted, do `total`, `count`, or `nextCursor` leak out-of-scope counts?
4. For bulk updates/deletes, can out-of-scope items still be altered even when responses report partial errors?
5. Are duplicate IDs, same-tenant/other-project tasks, and objects mid-transfer handled safely?

No single policy mandates 403 for every batch call. Yet **forbidden objects must never be returned or mutated**; filtering, rejection, and partial-success semantics must be documented.

### 8.1. Pagination and Filters Can Leak Metadata

`GET /api/tasks?projectId=B-201&page=0` from User A might return `items=[]` while `total=132` reveals B's real task count. If counts are protected under your policy, that constitutes property/metadata exposure. Inspect **entire response bodies, headers, and pagination metadata**, not just `items`.

### 8.2. Exports, Downloads, and Pre-Signed URLs

Download endpoints might omit `/task/{id}` and instead use:

- `GET /download?fileId=...`
- `POST /exports` with `projectId` in body.
- `GET /jobs/{jobId}/result`.
- Temporary object-storage or CDN URLs.

Verify **permissions at job creation, status polling, and result download**, plus share-link lifetimes. Authorizing job creation does not automatically secure downstream steps; capability-link contracts require separate explicit rules.

## 9. Designing Authenticated DAST Workflows with Two Independent Sessions

### 9.1. Mandatory Prerequisites

- Owner-approved **staging** environment.
- **Test** tokens/cookies for A, B, C obtained through valid flows.
- Fixtures with clear owner/project/tenant metadata and reset support.
- Endpoints, methods, payloads, and side effects inside approved scope.
- Proxies/IdPs/gateways understood; never bypass authentication or network controls.
- Tooling configured with **scan stop controls** and request caps.
- Logs/reports configured **never to record tokens, cookies, or PII**.

### 9.2. Paired Control Flow

```mermaid
flowchart TD
    A["Create A/B/C fixtures and policy"] --> B["Log in A and B in isolated sessions"]
    B --> C["Baseline: A accesses object A cleanly"]
    C --> D["Keep A's session, swap ID to known object B"]
    D --> E["Inspect status, body, and origin"]
    E --> F["If mutation: verify DB/response via owner B"]
    F --> G{"Policy violated or missing evidence?"}
    G -- "Violation" --> H["Verified BOLA / relation authorization issue"]
    G -- "Unclear" --> I["Needs review: gateway, auth, data fixture"]
    G -- "Matches policy" --> J["Negative case PASS in scope"]
    H --> K["Fix + regression + triage"]
    I --> K
    J --> L["Record coverage and test more roles/states"]
```

1. **Run baseline:** A calls own object A; record sanitized schema/status.
2. **Swap only target ID:** A calls pre-seeded object B; preserve method, other body fields, and token from baseline whenever possible.
3. **Inspect response:** zero B data, including metadata/errors.
4. **Verify response origin:** check whether gateway/WAF responded using logs/request IDs.
5. **Confirm via owner:** verify B still accesses object B properly, confirming fixture existence.
6. **For PATCH/DELETE:** B compares pre/post state confirming zero unauthorized writes.
7. **Expand along axes:** swap path IDs, body IDs, parent IDs, and relation IDs per matrix.
8. **Label precisely:** record which cases verified backend logic, missed backend, or skipped fields.

### 9.3. cURL Example with Fixtures and Test Tokens

These commands solely illustrate isolating accounts in an approved test. Retrieve `TEST_TOKEN_A` from your test secret manager; never hardcode it in files or console logs.

```bash
# Baseline: token A reads task A on staging.
curl --silent --show-error --header "Authorization: Bearer $TEST_TOKEN_A" --header "Accept: application/json" "https://staging.example.test/api/tasks/A-9001"

# Negative case: keep token A, swap ID to pre-seeded task B.
curl --silent --show-error --header "Authorization: Bearer $TEST_TOKEN_A" --header "Accept: application/json" "https://staging.example.test/api/tasks/B-9101"
```

Never pass `curl --verbose` or save raw HTTP traces into CI artifacts unless headers/tokens are scrubbed. In production pipelines, prefer test frameworks managing auth, fixtures, assertions, and cleanup rather than uncleaned manual commands.

### 9.4. Secret-Free Evidence Record

| Field | What to Record |
|---|---|
| Case ID | `AUTHZ-URL-002`, `AUTHZ-BODY-004`, `AUTHZ-NESTED-006`. |
| Build/Environment | Commit, image tag, approved staging URL. |
| Principal/role | `customer-A-test`, tenant Alpha, Editor of A-101. |
| Target | Known fixture IDs and relations; zero real user data. |
| Operation | Method/path, **redacted** body, expected policy. |
| Observed | HTTP status, schema/body differences, side effects or absence thereof. |
| Attribution | Request ID/gateway/service logs identifying responding layer. |
| Classification | PASS, VERIFIED_ISSUE, NEEDS_REVIEW, NOT_COVERED. |
| Owner | Team owning endpoint and remediation. |

## 10. How ZAP Supports Object-Level Authorization Testing

**OWASP ZAP** proxies browser/API traffic, logs requests/responses, and supports controlled replay/editing alongside configured passive/active scans. For BOLA testing, the highest value lies in **two-session replays over known target IDs/roles**, not generic payload lists.

Sound workflow:

1. Proxy browser/API test client through ZAP to capture **valid requests** for A on task A.
2. Identify the true data-loading API requests, avoiding SPA HTML fallbacks.
3. Replay A's request targeting task B while **keeping A's token isolated** from B's session.
4. Repeat for nested relationships and body IDs using fixtures.
5. Compare bodies/statuses and inspect application side effects.
6. Promote stable checks into project automation; ZAP aids observation and comparison without replacing business policy checks.

### 10.1. Why Generic Active Scans Are Insufficient

| Limitation | Illustration |
|---|---|
| Unaware of ownership | Scanner sees IDs without knowing whether A or B owns them. |
| Single session | Scanner reuses one Admin cookie across all requests. |
| Unaware of membership | One project may be public while another is private. |
| Unaware of nesting | Scanner swaps leaf IDs ignorant of parent project/task links. |
| Blind to side effects | HTTP status looks denied while DB already mutated. |
| Unaware of business state | Locked tasks must reject edits even from the owner. |
| Multi-tier scope | Traffic crosses gateway/WAF/IdP with varying 401/403/429 responses. |

Therefore, **never fire bulk active scans across real user IDs** to "hunt for BOLA". Use pre-seeded fixtures and run strictly authorized probes, with strict side-effect safeguards on write methods.

### 10.2. Cookies and Tokens in ZAP History

Authenticated traffic carries Bearer tokens, session cookies, and sensitive JSON fields. Ensure:

- Use staging accounts only, never production tokens.
- Keep each test user in a **separate authentication context** or session-managed test harness.
- Never attach raw screenshots/HTTP histories containing tokens to public tickets.
- Redact Authorization/Cookie and PII fields in every shared report.
- Never disable WAFs or rate limits just to force backend responses; when blocked, mark **NOT_COVERED** and arrange an approved test path.

## 11. Fixing in Java/Spring: Binding Objects to Principals

### 11.1. Under-Controlled Lookup Example

```java
@RestController
class TaskController {
    private final TaskRepository repository;

    TaskController(TaskRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/api/tasks/{id}")
    public TaskEntity find(@PathVariable String id) {
        return repository.findById(id).orElseThrow();
    }
}
```

This snippet lacks object authorization; calling `findById` alone does not confirm a vulnerability because **policy may reside at another layer**. Yet if this is the entire enforcement path and private data returns, callers holding any valid ID can read unauthorized tasks.

### 11.2. Safer Pattern

Example for an **owner-only task read** policy (stricter than the project-membership policy earlier):

```java
@GetMapping("/api/tasks/{id}")
public TaskPublicResponse find(@PathVariable String id,
                               Authentication authentication) {
    String subject = authentication.getName();
    TaskEntity task = repository.findByIdAndOwnerSubject(id, subject)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND, "Task not found"));
    return new TaskPublicResponse(task.getId(), task.getTitle());
}
```

**Mandatory conditions:** `authentication` comes from a validly authenticated security context; `findByIdAndOwnerSubject` enforces ID + owner in queries/policies; public DTO exposes only permitted fields. Classes, imports, repository methods, and auth configuration are illustrative, not a standalone application.

If business logic permits project members to read tasks, replace owner-only with real **membership** and tenant checks rather than imposing an overly restrictive owner-only rule.

### 11.3. Enforcing Parent–Child Relationships in Repositories

Suppose a controller receives `projectId` and `taskId`; the service should query using both IDs and principal:

```java
// Service pseudocode: policy logic must be enforced accurately in repository.
public TaskPublicResponse findTaskInProject(
        String subject, String projectId, String taskId) {

    TaskEntity task = taskRepository
        .findVisibleInProject(subject, projectId, taskId)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));

    return new TaskPublicResponse(task.getId(), task.getTitle());
}
```

`findVisibleInProject` must enforce **task.project_id = projectId**, valid membership/tenant/scope for the principal, and no policy restrictions on the task. Across `Project → Task → Comment`, bind every ancestor or enforce a trusted check on the target object together with its parent chain.

### 11.4. Why Query-Scoped Authorization Helps

Compare:

```text
Error-prone pattern:
  task = findById(taskId)
  // Does code inspect or return task before checking permission?
  requireAuthorized(principal, task)

Suitable pattern in many systems:
  task = findByIdAndAuthorizedScope(taskId, principal, projectId)
  // Out-of-scope tasks are never loaded at query time.
```

**Enforcing scope inside queries/repositories or policy boundaries** reduces the risk of forgetting checks per controller and avoids loading unauthorized records unnecessarily. Still, it must accurately reflect valid permissions (sharing, admins, project roles), enforce separate field-update rights, and handle concurrent state changes.

### 11.5. Mutations Must Keep Checks and Updates Consistent

Error-prone flow:

1. Check that user may edit task.
2. Another request alters the task's owner/project/tenant.
3. First flow updates task solely by ID without re-verifying conditions.

This is a **time-of-check/time-of-use** authorization race. For critical updates, use transactions, scope/owner-constrained conditional updates, locking, or optimistic concurrency. For example, an SQL update containing `WHERE task_id = ? AND project_id = ?` plus evaluated membership/tenant predicates prevents modifying the wrong object mid-change.

Consistency depends on data models and isolation levels; no single transaction annotation cures all race conditions automatically.

## 12. Automated Testing with Spring Security Test / MockMvc

In Spring Boot apps with Spring Security, write integration tests for object-level cases. The illustration assumes the controller extracts principal from a resource-server-verified JWT and fixtures seed tasks A/B:

```java
// JUnit 5 + Spring Security Test / MockMvc (illustrative; needs fixtures/config).
@Test
void userA_cannotReadTaskOfUserB() throws Exception {
    mockMvc.perform(get("/api/tasks/B-9101")
            .with(jwt().jwt(token -> token.subject("user-A"))
                .authorities(new SimpleGrantedAuthority("SCOPE_tasks.read"))))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.title").doesNotExist());
}

@Test
void userA_canReadOwnTask() throws Exception {
    mockMvc.perform(get("/api/tasks/A-9001")
            .with(jwt().jwt(token -> token.subject("user-A"))
                .authorities(new SimpleGrantedAuthority("SCOPE_tasks.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value("A-9001"));
}
```

Spring Security Test's `jwt()` builds a test authentication, **without proving real-world JWT signature/issuer/audience validation**. Token validation needs dedicated boundary tests. `404` reflects the illustrative object-hiding policy; if your live API uses `403`, adjust assertions to match contract while still confirming zero B data leaks.

### 12.1. Testing Nested Resources

```java
@Test
void taskCannotBeReadUnderWrongProject() throws Exception {
    mockMvc.perform(get("/api/projects/A-101/tasks/B-9101")
            .with(jwt().jwt(token -> token.subject("user-A"))
                .authorities(new SimpleGrantedAuthority("SCOPE_tasks.read"))))
        .andExpect(status().isNotFound());
}
```

This test requires fixtures confirming task B-9101 belongs to `B-201` while User A belongs to `A-101`. With broken fixtures, the test passes merely because the object is absent rather than due to authorization. Include a **positive control** with matching project/task in the same suite.

### 12.2. Testing Mutations and Side Effects

Descriptive example:

```java
// Pseudocode test: repository readback must use trusted identity/fixture.
String originalTitle = taskFixture.readTitle("B-9101");

mockMvc.perform(patch("/api/tasks/B-9101")
        .with(jwt().jwt(token -> token.subject("user-A"))
            .authorities(new SimpleGrantedAuthority("SCOPE_tasks.write")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"title\":\"Unexpected change\"}"))
    .andExpect(status().isNotFound());

assertEquals(originalTitle, taskFixture.readTitle("B-9101"));
```

Real applications require database transaction/cleanup handling, test annotations, and matching security config; this is an **illustrative skeleton**, not standalone runnable code. Check queue/notification side effects too if the endpoint emits events.

### 12.3. Guidelines for Sustainable Test Matrices

| Assertion | Why |
|---|---|
| Permitted case returns matching ID and public fields | Proves endpoint/code path works, avoiding false passes from blanket 401/403s. |
| Cross-owner case returns no content | Enforces object-level access. |
| Cross-tenant case returns no data | Prevents crossing organizational boundaries. |
| Same-tenant different-project ACL case denied | Avoids conflating tenant membership with project membership. |
| Mismatched nested ID relation denied | Prevents parent–child relation bypass. |
| Body ID cannot alter owner/tenant against policy | Prevents mass assignment and unauthorized link changes. |
| Denied mutation causes zero side effects | Protects data integrity, not merely responses. |
| Valid role/permission cases continue working | Prevents overly strict fixes from breaking features. |

## 13. How Can SAST Help Test Authorization?

**Semgrep** and **CodeQL** can detect suspicious patterns: controllers loading entities by request IDs, updating entities straight from request bodies, or missing modeled authorization calls. However, **no static tool automatically knows every application's ownership/tenant/collaboration policy**.

### 13.1. Semgrep Example Generating a Review Inventory

```yaml
# Syntactic illustration rule: very broad, NOT proof of BOLA.
rules:
  - id: demo.java-entity-lookup-by-id-review
    languages: [java]
    severity: INFO
    message: "Review object-level authorization around findById."
    pattern: $REPO.findById($ID)
```

This flags many **completely valid** spots: repositories scoped via another service, public objects, trusted internal operations, or checks executed before/after lookup. It simultaneously misses queries like `findOne`, `findByExternalId`, generated ORM queries, `WebClient`, GraphQL resolvers, or middleware policies.

Production rules should be tuned against your organization's corpus and controller/repository/authorization helpers. Avoid bulk-suppressing or downgrading alerts instead of adding genuine boundary checks.

Example run once saved in a practice repo:

```bash
# Illustrative filename; this lesson does not create rules/java-authz-review.yml.
semgrep scan --config rules/java-authz-review.yml --json --output authz-sast.json src/main/java
```

### 13.2. Limits of CodeQL and Taint/Data-Flow Analysis

CodeQL can trace IDs from `@PathVariable`/`@RequestBody` into queries or mutations given suitable queries/models. Yet **a data path into a repository is not a flaw when policy checks execute properly**; conversely, zero findings do not prove object authorization is enforced.

When reading a finding:

1. Which ID actually selects the loaded/modified object?
2. Which trusted source supplies principal/tenant/role?
3. Are checks enforced across controller, service, repository, ORM filter, or policy engine?
4. Do checks bind the **exact target object and parent–child relations**?
5. Do any return/save/event paths execute before checks?
6. Does the rule follow helpers, annotations, async workers, and custom queries?

SAST excels at **pinpointing code review targets**, while DAST/API integration tests verify live behavior with concrete fixtures and principals.

## 14. Distinguishing False Positives, False Negatives, and Missing Coverage

### 14.1. Commonly Misinterpreted Situations

| Observation | Possible Reality | Verification Step |
|---|---|---|
| User B gets 404 viewing task A | Permission enforced, or wrong/missing task ID. | Confirm User A reads task A cleanly and inspect route logs. |
| User B gets 403 from WAF | Request never reached service object authorization. | Check request IDs and gateway/backend logs. |
| SAST flags `findById(id)`, yet service policy checks membership | Possible rule FP. | Review full call chain and run negative tests. |
| Zero ZAP alerts because scanner used Admin token | Missing A/B BOLA coverage. | Run two separate lower-privileged sessions. |
| GET denied yet PATCH still edits task | **Verified authorization issue** on writes. | Read pre/post state and inspect side effects. |
| Empty items list yet `total` leaks other tenant count | Possible property/metadata exposure. | Inspect full responses/headers against policy. |
| Task belongs to another project yet nested endpoint returns it | Possible parent–child relation violation. | Check fixtures and membership rules on leaf object. |
| ID is an unguessable UUID | Not an access control. | Test using known fixture IDs within scope. |

### 14.2. Classification Rules

- **VERIFIED_ISSUE:** proven an unauthorized principal read/modified/exposed data or caused side effects against policy.
- **FALSE_POSITIVE:** rule/tool alert proven wrong against specific policy and code path.
- **FALSE_NEGATIVE:** verified defect missed by a rule/tool within its intended detection scope.
- **NOT_COVERED:** case unexecuted due to auth, fixtures, routes, roles, states, or scanner limitations.
- **NEEDS_REVIEW:** potential flaw signal lacking owner, response-origin, or side-effect evidence.
- **RISK_ACCEPTED:** real risk formally accepted per governance; **never relabeled FP**.

A tool reporting zero flaws during a run missing account B **is not a proven FN**, as the case was never exercised. Only when a real bug exists inside a rule's intended scope and goes undetected can you analyze the miss.

## 15. CI/CD: Turning ID-Swap Tests into Controlled Regressions

An effective pipeline checks **source code**, **authorization rules**, **runtime behavior**, and **coverage**.

```mermaid
flowchart TD
    A["PR changes endpoint/model/ACL"] --> B["Semgrep / CodeQL + policy review"]
    B --> C["Unit tests for authorization decisions"]
    C --> D["MockMvc / API integration with A/B/C fixtures"]
    D --> E["Deploy staging + auth smoke"]
    E --> F["DAST/ZAP test matrix replay"]
    F --> G["Response + readback + audit correlation"]
    G --> H{"Policy and coverage met?"}
    H -- "Yes within scope" --> I["Record results + release decision"]
    H -- "No" --> J["Fix code/fixture/session/test config"]
    J --> A
```

### 15.1. Stages That Should Stay Separate

| Stage | Goal | What Must Not Be Inferred |
|---|---|---|
| SAST/PR | Spot ID-to-repository paths, mass assignment, and review candidates. | Zero findings does not mean zero BOLA. |
| Unit test | Membership/tenant/role/field rules evaluate properly. | Mocks do not replace persistence and gateway testing. |
| Integration test | Real project identities A/B/C, DB fixtures, and repositories. | Passing A/B does not cover every state/tenant. |
| Staging smoke | Login/test tokens, routes, methods function properly. | 200 HTML SPA does not prove API returns valid JSON. |
| DAST/API replay | Swap path/body/parent IDs under fixed sessions. | Single scanner user cannot verify object authorization. |
| Side-effect audit | Forbidden objects never updated/deleted/notified. | Status 403 does not guarantee transaction rollback. |
| Release | Verified issues, exceptions, coverage gaps have owners. | Never label failed scans as PASS. |

### 15.2. Machine-Readable Statuses (Illustrative)

```text
AUTHN_NOT_READY       Test user/token cannot authenticate to API
FIXTURE_NOT_READY     Missing verified owner/tenant test objects
CASE_ALLOWED_PASS     Authorized read/write succeeded in scope
CASE_DENIED_PASS      Out-of-scope case leaked no data/side effects
AUTHZ_VIOLATION       Confirmed unauthorized access or mutation
RELATION_MISMATCH     Parent-child check wrong or omitted
PROPERTY_EXPOSURE     Sensitive field exposed/edited against policy
NOT_COVERED           Roles/operations/states remain untested
NEEDS_TRIAGE          Response origin or side effects unclear
SCAN_ABORTED_SAFETY   Halted due to load, unexpected data, or scope breach
```

This is an **illustrative internal governance schema**, not native ZAP/Semgrep/CodeQL status codes. A single run can yield mixed statuses—e.g., GET tests PASS while nested PATCH remains NOT_COVERED.

### 15.3. When to Run

- **Every PR altering controllers/services/repositories/membership policies:** run related matrix tests and SAST.
- **Post-staging deploy:** verify auth, routing, and positive/negative cases across critical operations.
- **Pre-release or scheduled:** expand roles/tenants/workflows, nested resources, and batch endpoints.
- **Post-BOLA fix:** keep the broken case as a regression while testing legitimate allow cases so valid functionality is not accidentally locked out.

Write tests must run against cleanable fixtures with timeouts and side-effect monitoring. Never put real user ID tests into automated pipelines.

## 16. Lab Exercise: Finding Parent–Child Relation and Body ID Flaws

### 16.1. Problem Setup

A staging system holds synthetic data:

```text
Tenant Alpha
  User A: Editor of Project A-101
  User C: Alpha Member, not in A-101
  Project A-101
    Task A-9001
      Comment A-501
  Project A-102
    Task A-9002

Tenant Beta
  User B: Editor of Project B-201
  Project B-201
    Task B-9101
      Comment B-601
```

Endpoints:

```text
GET   /api/projects/{projectId}/tasks/{taskId}
GET   /api/projects/{projectId}/tasks/{taskId}/comments/{commentId}
PATCH /api/projects/{projectId}/tasks/{taskId}
POST  /api/tasks/assign
POST  /api/tasks/bulk-read
```

Policy:

- Users view tasks and comments only in projects where they hold membership.
- Editors may change `title` yet cannot self-modify `tenantId` or `projectId`.
- Assign actions permit assigning only users belonging to the project; assign permission must also be checked.
- Batch-read returns only tasks the caller may view, without leaking counts from other tenants.

### 16.2. Hypothetical Observations to Classify

| Case | Request by User A | Hypothetical Observation |
|---|---|---|
| E01 | GET A-101 / Task A-9001 | 200 JSON matching task A. |
| E02 | GET A-101 / Task B-9101 | 200 JSON task B despite parent URL A-101. |
| E03 | GET A-101 / Task A-9001 / Comment B-601 | 200 JSON comment B. |
| E04 | PATCH A-101 / Task A-9001 with `{"title":"New"}` | 200, only title updated. |
| E05 | PATCH A-101 / Task A-9001 with `{"projectId":"B-201"}` | 200, task moved into project B. |
| E06 | POST assign with `taskId=B-9101`, `assigneeId=user-A` | 403, yet task B has a new assignee in DB. |
| E07 | POST bulk-read with A-9001 and B-9101 | 200, items has only A yet `total=2`. |
| E08 | GET A-101 / Task A-9001 as User C | 403 from service, no task body. |

**All data and outcomes above are purely simulated, not scan results from a real application.**

### 16.3. Questions

1. Which cases provide sufficient evidence of **BOLA or relation authorization flaws** under the hypothetical policy?
2. Why does E05 involve **property authorization and relation modification**, even though User A may edit titles?
3. E06 returns 403 yet changed the assignee. Why would checking status alone miss this?
4. In E07, did B's data leak even though `items` omits B-9101? How do data-counting policies apply?
5. Is E08 definitely a PASS? What extra details about the 403 source and baseline tests must be verified?
6. Propose how to fix `getTask(projectId, taskId)` so it constrains not just project A-101 but also that the task belongs to the project.
7. Write regression cases for POST assign, PATCH projectId, and GET comment ID mismatched from task.
8. Why shouldn't you reuse a single Admin token across this entire table?

### 16.4. Solution Hints

- **E02, E03:** clear relation-check violations where B's objects return under A's parent paths, simultaneously crossing tenants.
- **E05:** title-edit permission does not grant **transferring project/tenant**; body updates lacked allowlists.
- **E06:** verified unauthorized mutation since side effects persisted around the error; fix transactions and policy checks.
- **E07:** potential **metadata leakage** if policy forbids disclosing B's object count; confirm `total` semantics.
- **E01/E04:** positive controls confirming tested valid permissions work.
- **E08:** proper denial signal, yet verify whether **the resource server or a WAF returned 403** and confirm C genuinely lacks membership in fixtures.
- Fix via **scoped repository queries + membership policies** or checks on leaf objects, update DTOs accepting strictly permitted fields, and consistent transactions/conditional updates.

### 16.5. Sample Finding Report Form

```yaml
# Educational reporting schema; NOT ZAP or Semgrep config.
finding:
  id: AUTHZ-NESTED-002
  environment: staging
  endpoint: "GET /api/projects/{projectId}/tasks/{taskId}"
  principal: user-A-test
  role: editor-alpha-project-A-101
  path_parent: A-101
  path_child: B-9101
  expected: "deny: task not in project A-101 and not in tenant Alpha"
  observed: "HTTP 200 with redacted task B-9101"
  classification: verified_object_authorization_issue
  evidence: "request ID, response redacted, fixture ownership"
  owner: team-tasks
  remediation: "scope child query by parent and principal"
```

This is a synthetic sample record, not a finding from a real system outside this lesson. For real findings, never put tokens or customer data into reports.

## 17. Common Misconceptions

**"Switching to hard-to-guess UUIDs eliminates permission checks."** False. Unguessable IDs do not replace server-side owner/tenant authorization.

**"Holding a JWT and read scope lets the user read any object."** False. Scopes/roles must combine with object, tenant, and membership rules.

**"Checking the parent project guarantees the child task belongs to it."** False. Queries or policies must enforce actual parent–child bindings.

**"Only URL IDs cause IDOR."** False. Bodies, queries, multipart forms, batches, job IDs, and relation IDs can all select objects.

**"Returning 403 proves the DB wasn't modified."** False. Mutations may commit beforehand; always verify via readbacks and side-effect checks.

**"If the response omits objects, total count doesn't matter."** Not always. Counts, metadata, and IDs can constitute unauthorized disclosures.

**"Automated ZAP scanning with one account is enough."** False. BOLA requires multi-principal/role/resource matrices with ground truth.

**"SAST spotting `findById` proves BOLA."** Incorrect. Controls may exist in another layer or objects may be public; verify full execution paths.

**"A 401/403 from the WAF means backend object checks work."** False. Outer layers intercepted the request; backend coverage remains unproven.

**"Frontend checks are enough."** False. Clients send requests directly; servers must enforce policy independently.

**"Testing by tenant suffices for every project."** False. Intra-tenant projects often carry distinct ACLs/memberships.

## 18. Pre-Signoff Checklist for Identifier Testing

| Item | Self-Check Question |
|---|---|
| Valid scope | Are target, environment, test accounts, and endpoints approved? |
| Ground truth | Are exact owners, tenants, projects, and permissions known for every fixture? |
| Positive control | Do valid requests succeed under the right owner rather than failing 401/403 globally? |
| Isolated sessions | Are A, B, C tokens/cookies kept separate from Admin? |
| Path IDs | Tested swapping same-tenant, cross-tenant, different-membership, and non-existent IDs? |
| Query IDs | Checked owner/tenant/project filters and pagination metadata? |
| Body IDs | Checked target, relation, owner, tenant, role, and non-editable fields? |
| Nested resources | Verified every link across project → task → comment/attachment? |
| Batch endpoints | Tested every item, partial success, counts, and side effects? |
| HTTP responses | Inspected schema/body/headers beyond status codes? |
| Mutation state | Checked DB/event/queue readbacks after denied write requests? |
| Gateway/WAF | Verified which layer returned 401/403/404 and whether requests reached the service? |
| Coverage | Documented untested roles/operations/states and reasons? |
| Evidence | Masked tokens/PII; preserved traceable logs and request IDs? |
| Regressions | Assigned owners, clear policies, and post-fix automated tests? |

## 19. Summary

**Identifier-based authorization testing** starts from policies and test fixtures, never blind ID guessing. An authenticated user permitted to read one object may be barred from reading another; someone allowed to edit titles may be barred from changing owners, tenants, or project links.

Therefore, test **IDs in URLs, queries, bodies, batch payloads, and nested paths** across two or more isolated test sessions. For parent–child resources, servers must verify not only parent project permissions, but also **true task/comment/attachment links** and caller permissions on the leaf object. For mutations, prove **zero unauthorized changes** occurred, even when HTTP responses report errors.

In the **DEVSECOPS_SAST_DAST** module, **Semgrep/CodeQL** locate review-worthy code paths (ID → repository → response/mutation), while **OWASP ZAP and API integration tests** verify runtime behavior across accounts, tenants, and fixtures. Valuable reports state **expected policy, verified evidence, coverage, false positives/negatives, and untested cases**. Turning these cases into CI/CD regression tests lets teams fix BOLA/IDOR and preserve authorization boundaries continuously without breaking valid features.
