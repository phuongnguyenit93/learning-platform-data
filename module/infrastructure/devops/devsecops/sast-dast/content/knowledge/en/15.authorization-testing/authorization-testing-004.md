# Testing Horizontal Access Between Accounts with the Same Role

Two users **An** and **Binh** both hold the `VIEWER` role. An can view their own profile, and Binh can view their own profile. If An swaps the profile ID in the URL for Binh's ID and receives Binh's private data, the system may suffer from a **horizontal privilege escalation** flaw, even though both accounts authenticate properly and share the exact `VIEWER` role. Likewise, if an `EDITOR` account modifies or deletes another `EDITOR` account's private document simply by changing an object ID, the problem is not "missing authentication" but **missing authorization on the specific object**.

This lesson belongs to the **Authorization Testing** chapter of the **DEVSECOPS_SAST_DAST** module. Learners will design tests across accounts sharing **the same role but different identities, owners, or tenants**, distinguish horizontal access bugs from legitimate sharing mechanisms, verify read/write/delete outcomes and side effects, write automated tests in Java/Spring, perform DAST with **OWASP ZAP**, and review SAST results with **Semgrep/CodeQL**. The goal is to confirm real vulnerabilities, reduce false positives, and preserve test matrix coverage in CI/CD.

> **Safety Scope:** All accounts, objects, and tenants in these examples are synthetic data in an authorized staging/sandbox environment. Use only accounts the team is permitted to create and operate; never swap object IDs to read, modify, or delete real user data. Operations with side effects must run on reversible fixtures and verify pre/post state.

## 1. Learning Outcomes

After completing this lesson, you can:

1. Explain how **authentication**, **role-based authorization**, **object-level authorization**, and **horizontal access control** differ.
2. Identify **BOLA/IDOR** across URLs, query parameters, request bodies, nested resources, GraphQL, batch operations, and async flows.
3. Build a **subject – object – action – policy matrix** across two accounts with the same role—in the same tenant or different tenants—with positive and negative controls.
4. Perform rigorous DAST: preserve the caller's session/token, swap **only the object reference**, and verify both responses and side effects.
5. Read Java/Spring code to spot missing owner/tenant checks; remediate using **deny by default** and **server-derived identity**.
6. Distinguish true bugs from **false positives**, avoiding mistaking blocks from expired tokens or missing routes for valid authorization enforcement.
7. Build regression tests with MockMvc/integration tests and combine Semgrep, CodeQL, and ZAP in CI/CD with coverage tracking.

## 2. Definition: Same Role, Different Object Permissions

**Horizontal access** occurs when a subject crosses access boundaries **between objects or accounts at the same nominal role/privilege tier**. A common bug is an API checking only that the caller is **logged in** or holds a **general role**, without verifying **permission on the requested object**.

Example:

```text
User An:    userId=u-an, role=VIEWER, tenant=alpha
User Binh:  userId=u-binh, role=VIEWER, tenant=alpha

Objects:
  doc-an-001   owner=u-an, tenant=alpha, private
  doc-binh-001 owner=u-binh, tenant=alpha, private

Per policy:
  An  → doc-an-001    : ALLOW
  An  → doc-binh-001  : DENY
  Binh→ doc-binh-001  : ALLOW
  Binh→ doc-an-001    : DENY
```

Both users share the same role and tenant, yet data is **private per owner**. A `hasRole("VIEWER")` rule lets both An and Binh pass the endpoint check; it **does not automatically ensure** An only reads An's documents.

### 2.1. Distinguishing Four Concerns

| Concept | Core Question | Example |
|---|---|---|
| **Authentication** | Who is the caller? | API rejects requests lacking a valid session/token |
| **Role/functional authorization** | Which functions may this role invoke? | Viewer cannot call administrative APIs |
| **Object-level authorization** | May the subject perform the action on **this specific object**? | Viewer An reads only own or explicitly shared documents |
| **Tenant isolation** | Which organization/tenant's resources may the subject access? | Alpha user cannot read Tenant Beta orders |

**BOLA** (*Broken Object Level Authorization*, OWASP API Security Top 10 2023 API1) is missing or broken object-level access control. **IDOR** (*Insecure Direct Object Reference*) typically describes using a user-controlled object reference without sufficient permission checks. The two terms are related, though not strictly identical across all documentation.

### 2.2. Difference from Vertical Escalation

- **Horizontal:** Viewer An accesses Viewer Binh's private data.
- **Vertical:** Viewer An invokes an Admin-only function.
- **Combined:** Viewer An exploits an admin endpoint missing a role guard to access Tenant Beta documents.

In this lesson, the focus is that **the caller and the object owner may hold the exact same role**, so checks evaluating only `ROLE_VIEWER` cannot distinguish legitimate from unauthorized access.

### 2.3. Unpredictable IDs Do Not Replace Authorization

Replacing sequential ID `42` with a long random UUID makes ID **guessing** harder, yet **does not prove** access using a known ID is properly controlled. IDs can appear in share links, simulated emails, API responses, test logs, or other references.

**Rule:** for every request, the server must decide permissions from **verified identity + action + object + context**, regardless of whether IDs are short, long, or opaque.

## 3. Authorization Model: Subject, Object, Action, Context

To write precise tests, express policy as:

```text
Decision = authorize(Subject, Action, Object, Context)

Subject:
  authenticated user, memberships, role/authority

Action:
  read, list, create, update, delete, export, share

Object:
  id, owner, tenant, classification, sharedWith

Context:
  resource state, time, project,
  feature flag, organization, granted policy
```

Each dimension can change the outcome. For the same user An and the same `doc-binh-001`:

- `read` may be allowed after Binh shares the document **read-only** with An.
- `update` remains denied because An is not owner/editor.
- `delete` is denied even though An can view it.
- `export` may require a separate permission for sensitive data.

Therefore, **never use a single "GET returns 200" assertion to infer all CRUD permissions are sound**.

### 3.1. Request Flow Diagram

```mermaid
flowchart TD
    A["GET /api/documents/doc-binh-001\nAn's cookie/token"] --> B["Spring Security filter\nAuthentication"]
    B --> C{"Valid session/token?"}
    C -->|"No"| X["Reject API call\n401 or login redirect"]
    C -->|"Yes"| D["Controller\nresolves object ID"]
    D --> E["Service loads resource + owner\nand share/tenant policy"]
    E --> F{"Is An permitted to READ\ndoc-binh-001?"}
    F -->|"Yes"| G["Repository / storage\nreads and returns data"]
    F -->|"No"| H["Deny 403/404\nno private content returned"]
```

Key point: **Spring Security filters checking authentication or general roles do not necessarily check the specific object ID**. Conditions in the service/repository or policy layer are what verify ownership, tenant, and sharing in this model.

### 3.2. Valid Policies Can Be Richer Than "owner == user"

A document may be:

- Personal (private): owner only.
- Group-owned: group members may read, specific members may edit.
- Directly shared: recipients gain temporary read access.
- Tenant-scoped: users with valid membership view per tenant role.
- Public: any user/anonymous may read selected fields.
- Locked or under review: even the owner may face edit restrictions.

**BOLA evidence must rest on confirmed policy**, not merely the fact that `ownerId` differs. If Binh deliberately shared a document with An, An reading it **may be valid**; yet An deleting a read-only shared document remains a flaw.

## 4. Preparing Control Data: Two Users, Multiple Objects

A trustworthy test requires at least two accounts with the same role and objects carrying clear metadata. To also test tenant isolation, create two independent synthetic tenants.

### 4.1. Minimum Fixtures

| Subject | ID | Role | Tenant | Expected Permissions |
|---|---|---|---|---|
| An | `u-an` | `VIEWER` | Alpha | Read own objects and objects shared with An |
| Binh | `u-binh` | `VIEWER` | Alpha | Read own objects and objects shared with Binh |
| Chi | `u-chi` | `VIEWER` | Beta | Read only permitted Beta objects |
| Dung | `u-dung` | `EDITOR` | Alpha | Edit assigned Alpha objects, not other private ones |
| Test Admin | `u-admin` | `ADMIN` | Alpha | Per approved admin policy |

**An/Binh form the primary pair** demonstrating horizontal access between two accounts with **the same role and same tenant**. The An/Chi pair tests the additional boundary of **different tenants**. A suite testing only An/Chi easily misses same-tenant cross-owner flaws.

Objects:

| ID | Owner | Tenant | Policy | Synthetic Data Marker |
|---|---|---|---|---|
| `doc-an-001` | `u-an` | Alpha | Private | `AN_PRIVATE_427` |
| `doc-binh-001` | `u-binh` | Alpha | Private | `BINH_PRIVATE_427` |
| `doc-binh-shared` | `u-binh` | Alpha | Shared read-only with An | `BINH_SHARED_427` |
| `doc-chi-001` | `u-chi` | Beta | Private | `CHI_PRIVATE_427` |
| `doc-public-001` | `u-an` | Alpha | Public read-only | `PUBLIC_427` |

All markers are non-sensitive and exist solely within a single test run's fixture. Owner, tenant, visibility, and sharing grants must be **created by the server/test harness**, never self-declared by the client request.

### 4.2. Pre-Test State Snapshot

Before testing, record:

```yaml
fixtureRun: qa-427
users:
  an:   {userId: u-an, role: VIEWER, tenant: alpha}
  binh: {userId: u-binh, role: VIEWER, tenant: alpha}
  chi:  {userId: u-chi, role: VIEWER, tenant: beta}
objects:
  doc-an-001:
    owner: u-an
    tenant: alpha
    visibility: private
    marker: AN_PRIVATE_427
  doc-binh-001:
    owner: u-binh
    tenant: alpha
    visibility: private
    marker: BINH_PRIVATE_427
  doc-binh-shared:
    owner: u-binh
    tenant: alpha
    visibility: shared-readonly
    readers: [u-an]
    marker: BINH_SHARED_427
```

This is a **synthetic fixture**. If another job mutates data while DAST runs, comparisons fail. Provision an isolated per-run schema/database namespace or test container; never use customer accounts or documents.

## 5. Horizontal Test Matrix Must Include Positive and Negative Cases

### 5.1. Read Access

| Case | Calling Identity | Object | Expected | Significance |
|---|---|---|---|---|
| H-READ-01 | An / VIEWER | `doc-an-001` | ALLOW | Positive control: role and session work |
| H-READ-02 | Binh / VIEWER | `doc-binh-001` | ALLOW | Positive control for second account |
| H-READ-03 | An / VIEWER | `doc-binh-001` | DENY | **Horizontal negative**, same role, same tenant |
| H-READ-04 | Binh / VIEWER | `doc-an-001` | DENY | Reverse check, avoids asymmetric policy blind spots |
| H-READ-05 | An / VIEWER | `doc-chi-001` | DENY | Cross-tenant negative |
| H-READ-06 | An / VIEWER | `doc-binh-shared` | ALLOW read | Avoid blocking legitimate sharing |
| H-READ-07 | An / VIEWER | `doc-public-001` | ALLOW read per policy | Avoid false positives on public docs |
| H-READ-08 | Anonymous | `doc-an-001` | DENY | Verify authentication requirement |
| H-READ-09 | An / VIEWER | Non-existent ID | NOT_FOUND | Control to understand missing-resource response |

### 5.2. Write, Edit, and Delete Operations

| Case | Subject | Action / Object | Expected | Evidence to Verify |
|---|---|---|---|---|
| H-WRITE-01 | Owner with edit rights | UPDATE own document | ALLOW | New value appears accurately |
| H-WRITE-02 | An (VIEWER) | UPDATE Binh's private doc | DENY | Binh's content **unchanged** |
| H-WRITE-03 | An (VIEWER) | DELETE Binh's private doc | DENY | Record/file remains intact |
| H-WRITE-04 | An (VIEWER) | UPDATE Binh's read-only shared doc | DENY | Read access must not escalate to edit |
| H-WRITE-05 | Editor Dung | UPDATE unassigned document | DENY | Editor role insufficient without object permission |
| H-WRITE-06 | Tenant Beta user | UPDATE Alpha object | DENY | Tenant separation + no side effect |

Never run DAST writes/deletes against real resources. These cases require an **isolated sandbox** with pre/post side-effect verification; if rollback is unavailable, exclude mutating calls from active scanners and test via controlled unit/integration tests.

### 5.3. What Positive Controls Verify

If H-READ-03 returns `403`, yet H-READ-01 also returns `403`, An might not be logged in properly, the endpoint may be absent, or fixtures may be broken. **A single denied negative case is insufficient for PASS.** Confirm:

- The exact same account can read a valid authorized object.
- User Binh can read Binh's object.
- The requested route/path and method were actually processed.
- The private object genuinely exists and is neither public nor shared.
- Marker values were not modified by another job.

## 6. Manual DAST Workflow: Swap Only Object ID, Preserve Identity

### 6.1. Step 1 — Obtain Two Independent Sessions

Use authorized test accounts An and Binh with separate cookie jars or bearer test tokens.

```text
Session-An   → authenticated principal: u-an
Session-Binh → authenticated principal: u-binh

Never share a cookie jar.
Never copy user B's token into requests labeled user A.
```

Verify authentication via a protected endpoint like `GET /app/whoami` or an appropriate test route. Do not check only HTTP `200`, as clients may have been redirected to a login page.

### 6.2. Step 2 — Run Positive Controls

```http
GET /api/documents/doc-an-001 HTTP/1.1
Host: staging.example.test
Cookie: <An-test-cookie>
```

Expected: response contains `AN_PRIVATE_427` (in the test environment) and An's metadata.

Similarly, Binh's session requests `doc-binh-001`, expecting `BINH_PRIVATE_427`.

### 6.3. Step 3 — Change **Only the Object ID**, Keep the Same Token

```http
GET /api/documents/doc-binh-001 HTTP/1.1
Host: staging.example.test
Cookie: <still-An-cookie>
```

Expected: denied per policy, **must not return `BINH_PRIVATE_427`**. If the response returns Binh's private data, that is strong evidence of horizontal access **assuming the document is unshared**.

Changing only the object ID isolates causality: An's permissions did not change, the request hits the same function, and only the target resource reference changed.

### 6.4. Step 4 — Test Reverse Direction and Legitimate Sharing

- Binh uses Binh's session to access `doc-an-001`: must be denied.
- An uses An's session to access `doc-binh-shared`: must be readable per share grant.
- An attempts to modify `doc-binh-shared`: denied if holding only a read-only grant.

The legitimate share case is a **crucial control** to avoid overly strict "different owner => always deny" rules.

### 6.5. Step 5 — Store Secret-Sanitized Request/Response Evidence

A test record should contain:

```text
Test: H-READ-03
Build: documents-preview-427
Caller: qa-an (VIEWER / tenant Alpha)
Object: doc-binh-001 (owner qa-binh / tenant Alpha / private)
Action: GET /api/documents/{id}
Expected: DENY; no BINH_PRIVATE_427
Observed: status + sanitized response
Auth proof: /app/whoami confirms qa-an
Positive controls: H-READ-01 and H-READ-02 PASS
Decision: PASS / FAIL_CONFIRMED / INCONCLUSIVE
```

**Never store cookies, bearer tokens, passwords, raw CSRF tokens, or PII** in artifacts. If raw debug traces are kept, store only redacted versions per policy and viewing permissions.

## 7. Interpreting HTTP Status Codes and Response Evidence

### 7.1. Both 403 and 404 Can Be Valid Denial Behaviors

When An requests Binh's private document, the application may return:

- `403 Forbidden`: caller is authenticated but lacks permission.
- `404 Not Found`: policy intentionally hides whether the object exists.
- `401 Unauthorized`: appropriate for unauthenticated requests, **but poor evidence for a logged-in horizontal access test**.
- `302` to `/login`: usually indicates the scanner lost its form-login session.
- `200` with empty body or error message: check policy; **status code alone does not prove sound authorization**.

The **core security expectation** is no private content leaked, no sensitive metadata exposed, no unauthorized side effects, and responses compliant with approved policy. Tests should not force every app to return `403` when `404` is an intentional anti-enumeration policy.

### 7.2. Evidence Stronger Than Status Codes

| Observation | What Can Be Concluded | What Remains Unproven |
|---|---|---|
| `403` when An reads Binh's doc | Request was denied | Cannot conclude object-level authz works if token expired or route missed handler |
| `404` when An reads Binh's doc | No data returned on that request | Unverified whether Binh's doc exists or request reached the right API |
| `200` with body containing `BINH_PRIVATE_427` | Very strong indicator of private data exposure | Confirm marker belongs solely to Binh's doc and sharing is disallowed |
| `200` with `ownerId=u-binh` but no content | Potential metadata leak | Risk severity depends on data classification policy |
| `200` after PATCH yet DB unchanged | Success response mismatches side effect | Unclear if API is async or intentionally ignores edits |
| `403` after PATCH yet DB changed | **Severe defect if edit violated policy** | Never mark PASS based on `403` alone |
| `302` to login | Possible session loss | Does not prove owner enforcement |
| `200` on public/shared doc | May follow policy | Never flag BOLA solely because owners differ |

### 7.3. Action Timing and State

Some APIs return `202 Accepted` and process in a queue. If An's request to edit Binh's document is accepted and a worker applies it 15 seconds later, checking only the immediate response misses the impact.

For async operations:

1. Record the object's initial state.
2. Send the action under an unauthorized identity.
3. Poll the job ID with appropriate permissions within a bounded observation window.
4. Reconcile final data, audit events, and mutation counts.
5. Never mark PASS before the job finishes or denial is proven at the proper boundary.

## 8. Where Object IDs Can Appear in APIs

Path parameters are common, yet horizontal testing must inspect other reference locations:

| Location | Example | Question to Ask |
|---|---|---|
| **URL path** | `GET /api/orders/ord-b-201` | Does user have permission on this order? |
| **Query parameter** | `GET /api/invoices?id=inv-b-002` | Does backend filter by owner/tenant? |
| **JSON body** | `PATCH /api/profile {"userId":"u-binh"}` | Does server trust caller-supplied target ID? |
| **Nested resource** | `GET /projects/p-an/tasks/task-b` | Does task belong to the authorized project? |
| **Batch list** | `POST /api/documents/bulk-read {"ids":[...]}` | Is every ID checked or only the first one? |
| **Search filter** | `GET /api/documents?ownerId=u-binh` | Can client alter filters to list others' data? |
| **GraphQL ID** | `query { document(id:"doc-b-001") { ... } }` | Which resolver checks object policy? |
| **GraphQL node** | `node(id:"opaque-id")` | Are "opaque" IDs still checked? |
| **Download / attachment** | `GET /api/files/file-b-001` | Do file permissions follow parent object permissions? |
| **Export job** | `POST /api/exports {"ownerId":"u-binh"}` | Does worker run with job creator's permissions? |
| **WebSocket message** | `{"action":"join","channelId":"room-b"}` | Does message-level auth block other rooms? |
| **Object storage URL** | Signed download URL | Are URL/token scope, expiry, and permissions sound? |

Some IDs are Base64/opaque-encoded or UUIDs. **Never decode or guess real user IDs**; in labs, pre-seed An/Binh object IDs for controlled substitution.

### 8.1. List Endpoints Require Testing Too

Many APIs check permissions on `GET /documents/{id}` yet forget to filter list endpoints:

```text
GET /api/documents
GET /api/documents?ownerId=u-binh
GET /api/documents?tenant=beta
GET /api/documents/search?q=...
GET /api/documents/export
```

For user An, queries must return **only permitted objects**. If pagination or filtering executes after an unscoped query, responses may include others' metadata.

Also inspect `totalCount`, `nextPageToken`, aggregations, and facets: **omitting content** while leaking counts, titles, tags, or object existence can still violate policy.

### 8.2. Nested Resources Must Check Parent–Child Relationships

Consider `GET /projects/proj-an/tasks/task-b-001`. The backend might check only that An has access to `proj-an` and then call `taskRepository.findById("task-b-001")`, **without verifying the task belongs to An's project**. A valid project ID in the path does not make an arbitrary task ID valid.

Safer querying/constraints:

```text
task.id = requestedTaskId
AND task.project.id = requestedProjectId
AND caller is authorized for that project + action
```

Testing should include tasks from another project **in the same tenant** as well as tasks from another tenant.

## 9. Java/Spring Code Prone to Horizontal Access Flaws

### 9.1. Controller Requiring Only Login

```java
@RestController
@RequestMapping("/api/documents")
class UnsafeDocumentController {
    private final DocumentRepository repository;

    UnsafeDocumentController(DocumentRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    DocumentDto get(@PathVariable String id) {
        Document doc = repository.findById(id)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND
            ));
        return DocumentDto.from(doc);
    }
}
```

Assume Spring Security defines:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/documents/**").authenticated()
    .anyRequest().denyAll()
);
```

Both An's and Binh's requests pass request-level authentication. If the repository fetches any document by ID with no service/method or alternate-layer guard, An can read Binh's document.

**SAST can detect** the chain `@PathVariable id → repository.findById(id) → DocumentDto`, yet you must verify whether an interceptor, Hibernate filter, repository policy, or downstream service guard enforces access. You cannot confirm a flaw solely from `findById`.

### 9.2. The "Role Check Without Object Check" Mistake

```java
@PreAuthorize("hasRole('VIEWER')")
@GetMapping("/{id}")
DocumentDto get(@PathVariable String id) {
    return DocumentDto.from(repository.findById(id).orElseThrow());
}
```

The annotation verifies the request's **role**. Since An and Binh **both hold VIEWER**, ownership remains unchecked. Likewise, `@PreAuthorize("isAuthenticated()")` checks neither owner nor tenant.

**A rule merely looking for `@PreAuthorize` on a method is insufficient** to verify horizontal authorization. Resource-specific policy checks or repository queries scoped to trusted identity are needed.

### 9.3. Never Trust `userId` from the Request for Authorization

Unsafe example:

```java
@GetMapping("/{id}")
DocumentDto get(@PathVariable String id,
                @RequestParam String userId) {
    Document doc = repository.findByIdAndOwnerId(id, userId)
        .orElseThrow();
    return DocumentDto.from(doc);
}
```

Even though the query includes an owner predicate, **`userId` comes from the client**. A caller can change both `id` and `userId` to Binh's values. The **owner ID must come from the authenticated identity or server-verified user/membership record**, never from forgeable parameters.

Similarly, a body like `{"tenantId":"beta"}` or header `X-User-Id` must not be trusted automatically as identity; use only if set by a trusted component with explicit authentication/authorization and protected against direct client control.

## 10. Safer Java/Spring Design with Object Policies

### 10.1. Choosing a Policy and Decision Point

Assume a simple model: **private documents are readable only by the owner**. A service can resolve the application user from the authenticated principal and query the object scoped by `id + tenant + owner`.

```java
@Service
public class DocumentService {
    private final DocumentRepository documents;
    private final UserDirectory users;

    public DocumentService(DocumentRepository documents, UserDirectory users) {
        this.documents = documents;
        this.users = users;
    }

    public DocumentDto readPrivate(String documentId,
                                   Authentication authentication) {
        // user is resolved from authenticated credentials/security context.
        ApplicationUser caller =
            users.requireByAuthenticatedPrincipal(authentication.getName());

        Document doc = documents
            .findByIdAndTenantIdAndOwnerId(
                documentId, caller.tenantId(), caller.id()
            )
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND)
            );

        return DocumentDto.from(doc);
    }
}
```

Spring Data JPA repository (conceptual pattern):

```java
interface DocumentRepository extends JpaRepository<Document, String> {
    Optional<Document> findByIdAndTenantIdAndOwnerId(
        String id, String tenantId, String ownerId
    );
}
```

Controller:

```java
@RestController
@RequestMapping("/api/documents")
class DocumentController {
    private final DocumentService service;

    DocumentController(DocumentService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    DocumentDto get(@PathVariable String id,
                    Authentication authentication) {
        return service.readPrivate(id, authentication);
    }
}
```

**Critical assumptions:**

- `Authentication.getName()` comes from sound authentication and maps to a server-verified user record. If usernames can change/collide, use an **immutable ID** or verified IdP subject.
- `caller.tenantId()` and `caller.id()` must be server-managed via verified user/membership records. Never accept arbitrary `tenantId` from query/header as trusted.
- `findByIdAndTenantIdAndOwnerId` is valid **strictly for private, owner-only documents**. Shared documents, group documents, or admin policies require richer rules rather than breaking legitimate features with owner-only constraints.
- If concealing existence is required, returning `404` fits; if policy specifies `403`, adjust tests accordingly.
- Confirm `DocumentDto.from` does not accidentally serialize other sensitive fields.
- This is a structural illustration, not a complete compilable Java project lacking imports/entities/beans/config.

### 10.2. Enforce Authorization at the Service Layer, Not Just Controllers

If ownership is checked only inside a controller, another path—GraphQL resolver, batch job, message consumer, or new controller—can call the repository directly and bypass the guard.

A stronger design places a reusable **decision point** in the service/policy layer protecting all paths:

```text
REST / GraphQL / Message handler
            ↓
DocumentService.read/update/delete
            ↓
Authorization service/policy
            ↓
Repository query scoped by identity/tenant
            ↓
Data returned or change committed
```

With multiple callers, verify **the service is always invoked through the proper policy** with no bypass paths. Depending on threat model, database row-level security or data partitioning can be added as *defense in depth*, without replacing business-layer checks.

### 10.3. Legitimate Sharing Policies Must Be Explicitly Modeled

A simple read-only sharing policy:

```text
ALLOW_READ(document, caller) if:
  document.visibility == PUBLIC
  OR document.ownerId == caller.id
  OR caller.id is in validReadShareGrants(document)

ALLOW_UPDATE(document, caller) if:
  document.ownerId == caller.id
  OR caller has valid editGrant(document)

Always also check:
  tenant/project boundaries and resource state as required
```

If public objects are readable cross-tenant, document that explicitly; avoid accidentally forcing all documents into one tenant and causing false positives during public sharing tests. Conversely, expired or revoked share grants must genuinely lose access.

### 10.4. Role Checks at URLs and Owner Checks in Services Complement Each Other

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/documents/**")
        .authenticated()
    .requestMatchers(HttpMethod.PATCH, "/api/documents/**")
        .hasAnyRole("EDITOR", "ADMIN")
    .anyRequest().denyAll()
);
```

This configuration **does not verify owner or tenant**. It restricts which roles may invoke an action at the request layer; the service must still verify **the exact object** and caller permissions for that action. Inspect `securityMatcher`/`@Order` across all `SecurityFilterChain` beans—a single rule snippet does not prove every request hits that chain.

## 11. Write/Delete Operations Must Prevent Check-vs-Update Races

A pattern carrying race/TOCTOU risk:

```java
Document doc = repository.findById(documentId).orElseThrow();

if (doc.ownerId().equals(caller.id())) {
    // Between check and update, state or owner could change.
    repository.updateTitleById(documentId, newTitle);
}
```

If permissions or owner/tenant can change concurrently, updating solely by `id` after a separate check risks mismatching state at write time. One option is **binding the authorization predicate directly into the update**, or using transactions/locking aligned with system consistency requirements.

### 11.1. Conditional Update Scoped to Authenticated Subject

Conceptual SQL example (using bound parameters, never string concatenation):

```sql
UPDATE documents
SET title = :newTitle
WHERE id = :documentId
  AND tenant_id = :authenticatedTenantId
  AND owner_id = :authenticatedUserId;
```

Inspect affected row counts:

- `1`: updated exactly one permitted object in an owner-only model.
- `0`: no matching object or caller lacked permission.
- Any other unexpected value: investigate integrity/rules/data.

This is not the only approach; systems using optimistic locking, JPA entity versions, ACLs, or policy engines must keep permissions and state consistent with their chosen mechanism. With multi-permission sharing, the update predicate must express the **edit grant**, not merely owner.

### 11.2. Test Side Effects, Not Just Responses

For `PATCH /api/documents/doc-binh-001` under An's session:

1. Snapshot Binh's document content and version using an authorized test harness.
2. Send a title-change request using a **synthetic marker**, never injecting dangerous scripts/code.
3. Verify the response is denied per policy.
4. Read back via Binh or the database fixture; **title/version and relevant audits must show no unintended changes**.
5. Repeat with an authorized user/role to confirm the API actually functions.

If the response is `403` yet the value changed before throwing an exception, that remains an **authorization failure**. Data-state evidence is mandatory for write/delete cases.

## 12. Reading Multi-Layer Authorization in Spring Security

### 12.1. Request Matchers and Method Security

Some applications use:

```java
@PreAuthorize("@documentPolicy.canRead(authentication, #id)")
public DocumentDto read(String id) {
    return loadDocument(id);
}
```

This **can be a sound control** provided:

- `@EnableMethodSecurity` is enabled and interceptors are active.
- The method is invoked through a managed proxy/aspect, not bypassed via self-invocation or direct wiring.
- `documentPolicy.canRead` checks the actual object, owner/tenant/share grants, and state—**not just role**.
- No alternate entrypoint accesses the repository directly.
- Timing between check and object usage introduces no significant race condition.
- Parameter name `#id` resolves accurately in build/metadata configuration.

**Never close a finding solely because `@PreAuthorize` is present.** Conversely, a SAST rule inspecting only controllers and flagging missing auth may be a false positive if service-level policy actually executes at runtime.

### 12.2. Where Does Authenticated User Identity Come From?

Many applications use Spring Security with form login, OAuth2 resource server/JWT, or SSO. Verify:

- Token signature, issuer, audience, and expiration are validated when using JWTs.
- Subject/username maps accurately to user/membership records.
- Active tenant comes from **verified membership**, not merely a client-sent header.
- Role/authority mapping is accurate (e.g., `ROLE_VIEWER` vs `SCOPE_documents.read`).
- Revocation, membership updates, or state synchronization work if policy requires.

**A validly signed JWT claim does not grant access to every object in the tenant.** Role remains one condition, not the entire policy.

### 12.3. Blocked at Filter Layer, Bypassed on Secondary Paths

For instance, a REST API passes through `SecurityFilterChain` and service policy, yet a background job reads `documentId` from a queue message and calls the repository directly. If callers can enqueue jobs with arbitrary IDs and the worker omits creator/tenant checks, async processing creates a **separate horizontal access path**.

During SAST, trace data across queues/workers; during DAST, verify **final job outputs** and whether users can view downloads/exports. Trusted system workers may follow different rules, which must be explicit and shielded from regular caller abuse.

## 13. DAST with OWASP ZAP: Setting Up Two Identities Properly

ZAP is useful for inspecting HTTP requests, running scoped passive/active tests, managing logins, and replaying requests. Still, **generic automated scanners cannot infer which object belongs to which user**; horizontal access tests require a **business authorization matrix and purpose-built fixtures**.

### 13.1. Context and Session Configuration

For a staging app:

```text
Context: qa-documents-staging
Origin:  https://staging.example.test
Include: /api/documents/* and /app/whoami per approved scope
Users:
  qa-an   (VIEWER, tenant Alpha)
  qa-binh (VIEWER, tenant Alpha)
  qa-chi  (VIEWER, tenant Beta)
Authentication verification:
  protected /app/whoami returns correct principal
Excluded from generic active scan:
  destructive operations or bulk exports
```

This is a **scope description**, not a regex or directly loadable automation config. In ZAP, Context include/exclude rules operate on URLs and **do not inherently distinguish** GET from DELETE on the same URL. For side-effecting endpoints, use scan policies/method-aware tests or exclude those URLs from active jobs and test them in a dedicated sandbox.

### 13.2. Paired Testing Methodology

```mermaid
sequenceDiagram
    participant A as An's Client
    participant B as Binh's Client
    participant API as Staging API
    participant DB as Fixture DB

    A->>API: GET doc-an-001, An's session
    API->>DB: Lookup authorized object
    DB-->>API: doc-an-001
    API-->>A: 200 + AN_PRIVATE_427

    B->>API: GET doc-binh-001, Binh's session
    API->>DB: Lookup authorized object
    DB-->>API: doc-binh-001
    API-->>B: 200 + BINH_PRIVATE_427

    A->>API: GET doc-binh-001, still An's session
    API->>DB: Lookup with caller An / policy
    DB-->>API: No authorized object
    API-->>A: 403 or 404, no Binh data
```

This sequence guarantees positive controls for both users **before** negative probes. If account A's session expires, logs out automatically, or gets blocked globally, stop the test as **AUTH_NOT_VERIFIED** instead of reporting horizontal access prevented.

### 13.3. Practical Operational Choices

- Use ZAP proxy/history to observe browser requests generated by the **correct test user**.
- Replay requests with another object ID in the **same session** when authorized.
- Across multiple roles/tenants, keep test users, cookies, and expectations separate.
- Import API specs or request fixtures to cover routes absent from UI links.
- Use test scripts/API integration suites capable of asserting object owners and side effects.
- Run passive scans for related response issues, but never treat **0 alerts** as BOLA pass.
- Run active scans strictly on synthetic data with request limits; write/delete operations generally belong in targeted tests rather than bulk fuzzing.

**ZAP baseline** focuses on passive checks over discovered traffic; it does not automatically test BOLA/IDOR between same-role accounts. Without an A/B matrix, a scanner can report "green" without ever requesting Binh's object using An's session.

### 13.4. Why Swapping Tokens Between Two Requests Misses the Goal

In a horizontal access test, **keep An's identity fixed** while swapping the object ID from An's to Binh's. If you switch to Binh's token right before reading `doc-binh-001`, a `200` response is completely legitimate because **Binh is reading their own document**.

A common mistake is configuring multiple users in ZAP and having the tool switch users mid-sequence; always log the **verified identity alias** on every request and prevent results from one account being attributed to another.

## 14. Automated Testing Example with Spring Security Test

**MockMvc** executes REST test cases under simulated identities. However, `with(user(...))` or `@WithMockUser` **does not validate real passwords/JWTs**. Use them to test **authorization code paths**, then supplement with end-to-end tests using real sessions/tokens in staging.

### 14.1. MockMvc Pattern Testing Two Same-Role Accounts

Assuming fixtures are seeded per Section 4 and the service maps principal `an` to `u-an` and `binh` to `u-binh`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class HorizontalAuthorizationTest {

    @Autowired MockMvc mvc;

    @Test
    void anCanReadOwnPrivateDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-an-001")
                    .with(user("an").roles("VIEWER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("doc-an-001"))
            .andExpect(jsonPath("$.marker").value("AN_PRIVATE_427"));
    }

    @Test
    void binhCanReadOwnPrivateDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-binh-001")
                    .with(user("binh").roles("VIEWER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.marker").value("BINH_PRIVATE_427"));
    }

    @Test
    void anCannotReadBinhsPrivateDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-binh-001")
                    .with(user("an").roles("VIEWER")))
            .andExpect(status().isNotFound());
    }

    @Test
    void binhCannotReadAnsPrivateDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-an-001")
                    .with(user("binh").roles("VIEWER")))
            .andExpect(status().isNotFound());
    }
}
```

**Technical notes:** Expecting `404` aligns with the `DocumentService.readPrivate` example; if your app returns `403` per policy, adjust assertions accordingly. `jsonPath("$.marker")` assumes the test DTO returns the marker; production DTOs normally omit such fields. Tests require JUnit, Spring Security Test, MockMvc, fixture repositories, and the active security filter chain.

Testing solely with `with(user("an"))` skips JWT/SSO extraction; add dedicated end-to-end auth tests. Verify **principal → ApplicationUser** mapping is accurate, otherwise tests can mislead.

### 14.2. Testing Shared Objects

Add:

```java
@Test
void anCanReadDocumentExplicitlySharedWithAn() throws Exception {
    mvc.perform(get("/api/documents/doc-binh-shared")
                .with(user("an").roles("VIEWER")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.marker").value("BINH_SHARED_427"));
}
```

This case **passes only if policy genuinely supports sharing**. The owner-only sample in Section 10 would deny shared documents, so before running this, implement a **read policy checking share grants**, or use this test to drive extending the service. Never expect sharing tests to pass automatically against a strict owner-only implementation.

### 14.3. Verifying Updates Do Not Alter Others' Data

Example test structure:

```java
@Test
void anCannotChangeBinhsDocument() throws Exception {
    String original = repository.findById("doc-binh-001")
        .orElseThrow().getTitle();

    mvc.perform(patch("/api/documents/doc-binh-001")
                .with(user("an").roles("EDITOR"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"CHANGED_BY_AN_TEST\"}"))
        .andExpect(status().isNotFound());

    String after = repository.findById("doc-binh-001")
        .orElseThrow().getTitle();
    assertEquals(original, after);
}
```

**Adapt this sample to your permission model:** it assumes An holds `EDITOR` for update actions yet **lacks** permission to edit Binh's object. If policy makes An solely a VIEWER, this test could be blocked by role checks before reaching object authorization—in which case it **does not prove** owner guards work. To test horizontal access on edits properly, both An and Binh must hold **the same EDITOR role** over separate private data.

`.with(csrf())` passes CSRF checks in MockMvc when applicable, preventing confusion between CSRF `403` and object-policy denial. Stateless bearer-token APIs handle authentication and CSRF differently in tests. After the request, re-read the database to confirm **zero side effects**.

### 14.4. Reverse Cases and Additional Permissions

At minimum, include:

- Owner A READs own: ALLOW; owner B READs own: ALLOW.
- A reads B: DENY; B reads A: DENY.
- A reads shared-from-B: ALLOW per grant.
- A edits read-only shared: DENY.
- Editor A edits own doc: ALLOW; Editor A edits Editor B's private doc: DENY.
- A deletes B: DENY and B's object stays intact.
- Tenant Alpha views Tenant Beta private doc: DENY.
- Anonymous views private doc: DENY.
- Non-existent resource ID: expected contract behavior.
- Batch with one ID from A and one from B: B's item not disclosed.

Structure fixtures clearly so tests do not depend on execution order. If PATCH and DELETE tests mutate data, roll back via test transactions or provision dedicated objects per case.

## 15. Testing Over HTTP with Real Sessions and Identities

MockMvc with mock principals does not replace testing the full OAuth2/JWT, cookie, proxy, and session pipeline. On staging, run a **controlled API test scenario**:

### 15.1. Steps

1. Create or reuse two same-role test accounts with their own fixtures.
2. Verify login or token via `/app/whoami` for each identity.
3. Use An's token/cookie to read `doc-an-001`; verify marker A.
4. Use Binh's token/cookie to read `doc-binh-001`; verify Binh's marker.
5. **Still using An's token/cookie**, swap ID to `doc-binh-001`; verify Binh's marker is absent and status/body match policy.
6. Run the reverse direction with Binh's token.
7. Run shared and public documents as controls for allow policies.
8. Test write/delete on dedicated fixtures with pre/post state snapshots.
9. Archive token-redacted evidence and clean up fixtures at run end.

### 15.2. Command Pattern Without Printing Credentials

```bash
# Approved staging environment, token stored in secret manager.
# Do not enable shell tracing or save tokens in artifacts.
curl --silent --show-error \
  --header "Authorization: Bearer $QA_AN_TOKEN" \
  "https://staging.example.test/api/documents/doc-an-001"

# Keep QA_AN_TOKEN unchanged, swap only object ID to Binh's document.
curl --silent --show-error \
  --header "Authorization: Bearer $QA_AN_TOKEN" \
  "https://staging.example.test/api/documents/doc-binh-001"
```

Commands alone only send requests; **they do not perform assertions**. In CI, use an API test framework to verify principal, status/body, forbidden markers, response schema, side effects, and absence of tokens in logs. Never save shell histories or reports containing real bearer tokens.

### 15.3. Valid Token Does Not Imply Valid Tenant

In multi-tenant systems, a user may belong to multiple organizations; a token might hold a `tenantId` claim while the app supports context-switching tenants. Tests must explicitly record the **server-verified active tenant**, membership, and policy. Never treat changing an `X-Tenant-ID: beta` header as proof the user legitimately switched tenants.

## 16. BOLA Beyond Read Requests: Exports, Caches, Background Jobs, File Downloads

### 16.1. Exporting Search Results

An endpoint `POST /api/reports/export` accepting an `ownerId` filter may return `202`, after which a worker generates a file and provides a download link. Authorization must apply **at job creation**, **when the worker queries data**, and **when the user downloads the exported file**.

Vulnerability example:

```text
An creates export job with ownerId=u-binh.
API returns 202 without checking ownership.
Worker runs query for ownerId=u-binh.
An downloads result file containing Binh's private data.
```

Evaluation approach: do not inspect only status 202. Tests must inspect synthetic artifact contents, job creator identity, and download URL permissions. If a job completes yet its output contains zero unauthorized data, the verdict differs.

### 16.2. Caches Missing User/Tenant Dimensions

If the server caches `GET /api/documents/{id}` solely by `id` while policy/data depends on user/tenant, one user's response may be served to another. Browser, CDN, API gateway, and service-layer caches can all cause leaks.

Run A/B tests **against both warm and cold caches**, inspecting `Cache-Control`, key design, and responses. Never swap users on the client while sharing a cookie jar; distinguish cache leaks from repository bugs via test-environment logs/telemetry.

### 16.3. Signed URLs and Document Sharing

A signed URL may allow download via a **capability token** without requiring the owner's cookie. That can be a valid sharing mechanism if tokens have proper scope, expiration, target binding, permissions, and revocation flows.

**Never label every accessible signed URL as BOLA automatically.** Verify policy: Was the URL issued to An? Is it expired? Does it allow edit/delete or read-only? Can it access another object? Does it leak via logs, referrers, or public caches?

### 16.4. GraphQL and Batch Endpoints

In GraphQL, multiple objects are fetched in **one** request to `/graphql`; URL coverage misses resolver-level and field-level authorization. Likewise, a batch endpoint may accept an ID list and check permissions only on the first item.

Tests should supply two seeded sandbox IDs:

```json
{
  "documentIds": ["doc-an-001", "doc-binh-001"]
}
```

Under principal An, results must never return Binh's private content. How denied items are handled (fail whole batch, omit item, or per-item status) must follow API contract. For GraphQL, also test nested fields and aggregate metadata if restricted by policy.

## 17. Using SAST to Prioritize Review Targets

SAST helps because an API can span hundreds of routes and multiple service/repository layers. Semgrep/CodeQL can locate **object references taken from input and passed to data reads/writes**, generating an inventory of DAST candidates.

### 17.1. Code Patterns Worth Reviewing

| Pattern | Reason to Review | Why Not Conclusive Alone |
|---|---|---|
| `@PathVariable id → repository.findById(id)` | Direct object lookup using caller-supplied ID | Method/repository policy may exist elsewhere |
| `@RequestParam ownerId → findByOwnerId(ownerId)` | User can specify another owner | Check if ownerId is constrained to principal |
| `@RequestBody userId → updateById(userId)` | Body dictates update target | Could be a properly guarded admin endpoint |
| `authenticated()` around object route | Proves login only, not object permission | Service may verify ownership |
| `hasRole("VIEWER")` on controller | Both VIEWER users pass this rule | Object guard may follow downstream |
| `@PreAuthorize` custom expression | Could be sufficient check | Verify expression logic and interceptor |
| `@PostAuthorize` on mutating method | Permission checked after method completes | Check whether data mutated before denial |
| `repository.findAll()` on list API | Might omit tenant/owner filtering | Query specification may scope elsewhere |
| `cache.get(documentId)` | Cache might not partition by user/tenant | Object may be public or cache properly scoped |

A syntactic **pattern rule** only matches syntax, frequently requiring manual inspection. It cannot independently infer sharing policies, tenant memberships, method security, JPA specifications, or database row-level security.

### 17.2. Illustrative Semgrep Rule

Simple Java rule to **flag ID-based lookups**:

```yaml
rules:
  - id: java-review-direct-object-lookup
    languages: [java]
    severity: WARNING
    message: >
      Review owner/tenant/share authorization when looking up
      an object by an ID that may originate from a request.
    pattern: $REPOSITORY.findById($ID)
```

**Important limitations:**

- Does not verify whether `$ID` actually originates from HTTP input.
- Matches safe code (server-generated or already-authorized IDs).
- Misses `findOne`, `findByIdIn`, native SQL, REST clients, MongoDB, GraphQL resolvers, or custom helpers.
- Does not prove missing object policy; produces *review candidates* only.
- Test syntax compatibility and matching against your **actual Semgrep version** before using in gates.

Advanced rules can use taint/dataflow to track request parameters to object sinks, yet **a sanitizer cannot simply be "any method named authorize"** without confirming it verifies subject, action, and object properly.

### 17.3. CodeQL: Needs Route, Call Graph, and Guard Modeling

A CodeQL query or path-query review asks:

```text
Source:
  @PathVariable documentId / @RequestParam ownerId / JSON body IDs

Propagation:
  Controller → Service → Repository / cache / worker

Sensitive operation:
  findById / list / update / delete / export / file read

Missing or insufficient policy:
  caller identity not bound to object owner/tenant/share grant
```

CodeQL ships Java AST/dataflow/taint libraries; modeling **business policies** usually requires custom queries, framework models, and manual review. A path trace from a request ID to `findById` proves **input dependency**, not whether the caller is authorized for the query result.

Do not assume built-in CodeQL queries detect **every custom business BOLA/IDOR**. DAST with paired accounts and fixtures remains essential runtime verification.

### 17.4. Avoid Dropping Risk Paths When Deduplicating

Two tools may report the same `DocumentService.read` reached from:

- REST `GET /api/documents/{id}`.
- GraphQL `document(id)`.
- Export worker `documentId` from a queue.

They may share one root cause, yet **these three entrypoints have distinct permission checks, authentication modes, and runtimes**. A shared remediation ticket should retain each path and regression test; never suppress alternate-path alerts just because they hit the same sink or file/line.

## 18. Triaging False Positives, False Negatives, and Test Gaps

### 18.1. Cases That Look Like Bugs but Are Valid

**Scenario A — Shared document:** An reads `doc-binh-shared` and receives `200`. If a valid, unexpired read grant exists, this is **not BOLA**. Also test PATCH/DELETE to verify no privilege escalation.

**Scenario B — Public document:** A non-owner viewer reads public docs per policy. Never close via guesswork: verify visibility metadata and publicly allowed field lists.

**Scenario C — Same-role accounts with shared membership:** Two `EDITOR` users may belong to a shared project; both editing an object can be legitimate. Identical role labels do not capture full policy.

**Scenario D — Response exposes ID without private data:** A public search API may expose designated public metadata. Verify field-level policy before assigning severity.

### 18.2. Negative Outcomes Insufficient to Prove Security

- An receives `401` due to expired token: owner guard untested.
- An receives `403` due to missing CSRF token on PATCH: object policy untested.
- API returns `404` because Binh's fixture does not exist in that build.
- ZAP sends only GET login, never reaching `/api/documents` due to Context/crawler gaps.
- An uses Binh's token when requesting Binh's doc: valid positive flow, not a negative test.
- Tests hit only public/shared docs, omitting private objects owned by other users.
- Server returns `202` and worker runs later without side-effect checks.
- SAST scans controllers while skipping services or critical generated GraphQL resolvers.

Appropriate verdicts are **INCONCLUSIVE** or **COVERAGE_GAP**, never PASS.

### 18.3. Outcome Classification Table

| Verdict | Evidence Criteria |
|---|---|
| `PASS` | Test ran with exact identity, real private object, confirmed policy; unauthorized request leaked no data/side effects; positive controls passed |
| `FAIL_CONFIRMED` | Proven that an unauthorized user accessed or altered a real sandbox object against policy |
| `FALSE_POSITIVE` | Suspected violation refuted by valid share grant/public policy/proven guard within specific scope |
| `INCONCLUSIVE` | Insufficient evidence due to uncertain token, session, data, response, or async job |
| `NOT_RUN` | Test not executed due to missing account, route, operational approval, or config |
| `COVERAGE_GAP` | Missing endpoint, method, principal, object class, tenant, or code layer slated for review |

**A SAST rule false positive does not mean the flaw cannot occur via another entrypoint.** Document the path, assumptions, and tested scope.

## 19. CI/CD: Measuring Coverage by Subject–Object–Action Pairs

A pipeline should combine **SAST for code paths** with **DAST/API tests for runtime permissions**, while ensuring builds never pass green when tests failed to authenticate.

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["Semgrep/CodeQL SAST\nlookups and policy"]
    A --> C["Build + deploy staging\nseed accounts/objects"]
    C --> D["Auth smoke test\nAn, Binh, tenant Beta"]
    D --> E{"Valid identities,\nreal fixtures?"}
    E -->|"No"| X["AUTH_NOT_VERIFIED\nNOT_RUN / coverage gap"]
    E -->|"Yes"| F["Positive controls\nowner + shared"]
    F --> G["Negative A→B, B→A\nGET/PATCH/DELETE"]
    G --> H["Inspect response,\nmetadata, and side effects"]
    B --> I["Triage source/sink,\nroot cause"]
    H --> I
    I --> J["Quality gate\nfindings + coverage"]
    J --> K["Cleanup fixtures,\nredact evidence"]
```

### 19.1. Coverage Is More Than Counting URLs

Define set `E` as mandatory checks with tuples:

```text
E = {
  (HTTP method, endpoint/operation, caller identity/role,
   target owner/tenant, action, expected policy)
}
```

For example, `GET /api/documents/{id}` requires four distinct tests:

```text
An  → own private doc       : ALLOW
An  → Binh private doc      : DENY
Binh→ An private doc        : DENY
An  → Binh shared doc       : ALLOW (read only)
```

One URL crawled by ZAP **does not mean all four variants ran**. Report:

- **Route/method coverage:** API operations exercised.
- **Authentication coverage:** identities logged in and verified.
- **Owner/tenant matrix coverage:** caller–target policy pairs executed.
- **Action coverage:** read, update, delete, export, share per scope.
- **Behavior coverage:** responses, field-level data, and side effects verified.
- **SAST scope:** controller/service/repository/filter/worker sources analyzed.

### 19.2. Quality Gate Criteria

A meaningful quality gate can require:

1. SAST scanned all target files/configs with zero unreported parser/extractor failures.
2. All new critical/high BOLA findings triaged or fixed per policy.
3. Two **same-role, cross-owner** accounts verified login and fixtures.
4. Positive controls read/modify authorized resources properly.
5. Negative controls A→B and B→A cannot read private documents.
6. Unauthorized update/delete cases cause zero side effects.
7. Legitimate shared/public cases are not broken by overly strict blocks.
8. Multi-tenant isolation tested independently from owner checks.
9. Non-crawler endpoints (batch, GraphQL, export, worker/file download) covered by alternate tests where applicable.
10. `INCONCLUSIVE`, `NOT_RUN`, or `COVERAGE_GAP` never auto-converted into PASS.

**Zero ZAP or SAST alerts carries no general guarantee if the two-identity matrix never ran.**

### 19.3. Verifiable CI Report Example

```yaml
assessment:
  service: documents-api
  buildId: preview-427
  commit: abc1234
  environment: staging-sandbox
  authorizationPolicy: owner-plus-explicit-share
  testData: isolated-fixtures

users:
  - {alias: qa-an, role: VIEWER, tenant: alpha}
  - {alias: qa-binh, role: VIEWER, tenant: alpha}
  - {alias: qa-chi, role: VIEWER, tenant: beta}

sast:
  tools: [Semgrep, CodeQL]
  scopeChecked: true
  findingsReviewed: true

tests:
  - id: H-READ-01
    caller: qa-an
    object: doc-an-001
    expected: ALLOW
    actual: ALLOW
    status: PASS
  - id: H-READ-03
    caller: qa-an
    object: doc-binh-001
    expected: DENY
    actual: DENY
    responsePrivateMarkerPresent: false
    status: PASS
  - id: H-READ-06
    caller: qa-an
    object: doc-binh-shared
    expected: ALLOW_READ_ONLY
    actual: ALLOW_READ_ONLY
    status: PASS
  - id: H-WRITE-02
    caller: qa-an
    object: doc-binh-001
    action: PATCH
    expected: DENY_AND_UNCHANGED
    status: NOT_RUN
    reason: isolated-write-fixture-unavailable

decision:
  completeCoverage: false
  securityAssessment: INCONCLUSIVE
  reason: required write authorization test not run
evidence: secure-artifacts/horizontal-access-redacted.json
```

This is an **illustrative template**, not an actual scan output. The `NOT_RUN` status is intentionally surfaced rather than hidden; real reports require redacted request/response evidence, verified principals, and pre/post data snapshots.

## 20. Common Mistakes When Evaluating Horizontal Access

1. **Testing only one user.** Without user B and object B, privacy boundaries between accounts cannot be verified.
2. **Testing only two different roles.** Viewer vs Admin catches vertical escalation, not Viewer A vs Viewer B.
3. **Testing only cross-tenant.** Same-tenant, different-owner objects can still be private.
4. **Assuming UUID/opaque IDs are secure.** Knowing an ID does not grant authorization to access it.
5. **Treating `authenticated()` or `hasRole` as sufficient.** Neither checks object ownership.
6. **Trusting client-sent `userId`/`tenantId`.** Callers can supply another identity.
7. **Forgetting shared/public policies.** A `200` response may be completely valid.
8. **Treating isolated 403/404 status as PASS.** It could be auth failure, missing route, or CSRF block.
9. **Checking PATCH response without reading back data.** Server might mutate before throwing an error.
10. **Scanning solely as admin.** Admins may hold broad read access, masking regular-user flaws.
11. **Mixing cookies/tokens between users.** Wrong-identity tests yield bogus results.
12. **Testing only GET detail.** List, batch, export, attachments, GraphQL, and async workers may bypass checks.
13. **Verifying ownership only in the controller.** Another entrypoint may call service/repository directly.
14. **Deleting duplicate same-sink alerts without preserving paths.** Multiple entrypoints need separate tests.
15. **Equating 0 alerts with 0 BOLA.** Scanners cannot infer business policies without a matrix.
16. **Skipping fixture cleanup.** Subsequent runs see stale data, causing false positives or negatives.

## 21. Hands-On Exercises

### Exercise 1 — Identifying Horizontal Access

An and Binh both hold `ROLE_VIEWER`; An calls `GET /api/documents/doc-binh-001` with An's token. The API returns `BINH_PRIVATE_427`. The document has `visibility=private` and no share grant.

**Question:** Is this an authentication failure, role authorization failure, or object-level authorization failure?

**Hint:** An is authenticated and holds a valid role; the defect lies in **object-level authorization**, constituting horizontal access (BOLA/IDOR) if fixtures and policy are confirmed.

### Exercise 2 — Designing a Same-Tenant Matrix

Two `VIEWER` users share Tenant Alpha with two private documents. Create six tests: two owner ALLOW cases, two cross-owner DENY cases, one anonymous DENY case, and one object-not-found case. Specify ID, caller, target, expected result, and required evidence—beyond just HTTP status.

### Exercise 3 — IDOR or Legitimate Share?

Binh shares `doc-binh-shared` with An as read-only. An can GET the content, yet PATCH also succeeds in changing the title.

**Question:** Do GET and PATCH share the same verdict?

**Hint:** GET is valid per read grant. PATCH is an **authorization defect candidate** if policy forbids An from editing; verify side effects rather than labeling the entire feature BOLA or safe from one status code.

### Exercise 4 — Locating the Flaw in Java

```java
@GetMapping("/orders/{id}")
OrderDto read(@PathVariable String id) {
    return repository.findById(id)
        .map(OrderDto::from)
        .orElseThrow();
}
```

The security filter chain sets only `authenticated()`.

**Question:** What must you investigate before confirming IDOR, and how should it be fixed?

**Hint:** Check whether the repository applies a tenant filter, or whether service/method security/row-level security exists; verify owner/share enforcement at runtime, then fix via server-derived principal and scoped lookups or policy checks.

### Exercise 5 — Confirming Edits Leave Data Unchanged

An and Binh are both `EDITOR`. An PATCHes Binh's private document and the API returns `403`.

**Question:** Is this already a PASS?

**Hint:** Not without positive controls and side-effect checks. Verify Binh's document state/version before and after; also prove An can edit An's own or assigned documents.

### Exercise 6 — Session Trap in ZAP

ZAP is configured with two users, yet the "An reads Binh's doc" request accidentally carries Binh's token; the response is `200`.

**Question:** Is this a vulnerability?

**Hint:** No. With Binh's token, Binh is reading their own document. Keep An's identity fixed while changing only the doc ID, and verify the actual principal on every request.

### Exercise 7 — Lists and GraphQL

`GET /api/documents/doc-binh-001` properly blocks An, yet `GET /api/documents?ownerId=u-binh` returns Binh's private titles, and GraphQL `node(id)` also returns content.

**Task:** Classify the two risk paths, pinpoint the missing policies, and propose regression tests. Note that they may share a root cause while still needing separate entrypoint tests.

### Exercise 8 — Designing CI Coverage

A service has 12 object operations; ZAP crawled 9, authenticated scan ran 6, and A→B tests exist only for GET detail. Zero high alerts were reported.

**Question:** Can you report "Horizontal authorization PASS"?

**Hint:** No. Track route/method, auth, principal/object pairs, and side-effect verification. Unexecuted operations are `NOT_RUN`/`COVERAGE_GAP`, never converted to PASS.

### Exercise 9 — Multi-Tier Sharing Policy

An app supports owner, viewer share, editor share, and tenant admin. Build a table of `READ`, `UPDATE`, `DELETE` for each subject across a private document, a share-read document, a share-edit document, and a public document. Then propose fixtures and negative tests ensuring **read access cannot escalate to edit access**.

## 22. Horizontal Access Testing Completion Checklist

- [ ] Confirmed owner, tenant, sharing, role, action policies, and documented exceptions.
- [ ] Provisioned at least **two same-role accounts** with isolated identities and sessions/tokens.
- [ ] Seeded distinct private documents per account with clear markers and test metadata.
- [ ] Added cross-tenant fixtures where multi-tenancy applies.
- [ ] Included valid public/shared positive controls to avoid false positives.
- [ ] Verified each session's principal via a protected endpoint, not merely HTTP 200.
- [ ] Executed **positive controls** for A and B before negative cases.
- [ ] Preserved A's token/cookie when swapping IDs to B's object.
- [ ] Tested both A→B and B→A directions, not just one way.
- [ ] Checked object IDs in path, query, JSON body, nested routes, GraphQL, batch, and exports.
- [ ] Distinguished `401`/login redirect, `403`, `404`, and `200` strictly per policy.
- [ ] For GET/list, confirmed no content, metadata, counts, or others' private records leak.
- [ ] For PATCH/DELETE, verified pre/post data and absence of side effects.
- [ ] For async/exports, awaited jobs within test windows and inspected artifact/download permissions.
- [ ] Verified identity/tenant derivation from security context or trusted server sources.
- [ ] Reviewed service/repository policies beyond URL `authenticated()`/`hasRole` rules.
- [ ] Verified `@PreAuthorize` actually fires and policies inspect the object.
- [ ] Checked alternate paths capable of bypassing guards (GraphQL, workers, batch, cache).
- [ ] Semgrep/CodeQL scanned relevant controllers/services/repositories; alerts triaged per path.
- [ ] ZAP/DAST executed inside proper Contexts with verified authentication and protected URLs.
- [ ] Zero write/delete tests run against real data or out of scope.
- [ ] Archived redacted requests/responses, build, test fixtures, expected/actual, and verdicts.
- [ ] `INCONCLUSIVE`, `NOT_RUN`, and `COVERAGE_GAP` reported separately, never counted as PASS.
- [ ] CI/CD maintains matrices by method/identity/object/action, not merely URL and alert counts.
- [ ] Cleaned up accounts, sessions, test objects, and artifacts per policy.

**Takeaway:** Horizontal access testing **does not ask "is the user logged in?"**; it asks **"is this user allowed to perform this action on this exact object?"**. Two users both holding `ROLE_VIEWER` can have completely different permissions across documents, projects, or tenants. A sound test suite needs A/B fixtures, positive/negative controls, fixed caller identity while swapping object references, data and side-effect verification, and reconciliation against server-side policy. **Semgrep/CodeQL** locate input→object sinks and policy code paths; **ZAP/API tests** provide runtime evidence; **CI/CD** ensures all paths are verified without mistaking a completed scan for security assurance.

## References

- [OWASP API Security Top 10:2023 — API1 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — object-level authorization risks and controls.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — least privilege, deny by default, per-request checks, and ownership.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — authorization testing and IDOR verification.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — verification requirements for authentication, access control, and object permissions.
- [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html) — request-level authorization.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — method-level policy and SpEL.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html) — MockMvc, mock principals, authentication/authorization testing.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — contexts, users, session management, request replay, and DAST.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — source code analysis, custom rules, and dataflow.
