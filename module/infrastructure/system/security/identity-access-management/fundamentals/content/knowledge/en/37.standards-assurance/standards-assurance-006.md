# OWASP Authorization Cheat Sheet

An authenticated user may still be prohibited from reading a colleague's records, editing another team's documents, or granting administrative privileges. Authentication identifies the accessing subject; authorization decides **which actions that subject may perform on which resources under which conditions**. A valid login session does not replace an authorization decision.

The [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) compiles guidance for implementing application authorization. Key recommendation areas include: least privilege; deny by default; validate every request; select and configure tools carefully; use attributes and relationships when roles fall short; protect objects even when IDs are known; control static resources too; evaluate at trusted points; handle errors safely; log and test.

The sections below apply those principles to **a hypothetical multi-tenant document portal**. Policies, permission names, Java code, and illustrative data are constructed for this lesson; they are not code or business models mandated by OWASP.

## 1. Starting with Actions and Resources

Suppose the document portal serves two organizations, `tenant-a` and `tenant-b`. Each document has an owner and a state: `DRAFT`, `SUBMITTED`, or `APPROVED`. The system needs three actions:

| Action | Meaning in the Example |
|---|---|
| `READ` | Read a specific document |
| `EDIT` | Edit draft content |
| `APPROVE` | Approve a submitted document |

The product team agrees on this policy:

- The subject must be active and hold valid membership in the target organization.
- All actions in this lesson apply only to documents within the same organization; cross-tenant sharing is not supported yet.
- Reading requires `READ_DOCUMENT`, and the subject must be the document owner or also hold `READ_ANY_DOCUMENT`.
- Editing requires `EDIT_DOCUMENT`, being the document owner, and the document being in `DRAFT`.
- Approving requires `APPROVE_DOCUMENT`, the document being in `SUBMITTED`, and the approver being different from the document owner.
- Any case without a matching allow rule is denied.

This concretizes requirements instead of merely writing "users can read, admins can do everything." Role names can be used to assign permission sets, yet the final decision must still examine the document and action. In this example, an account administrator does not automatically gain permission to read business documents across all organizations.

Separating `READ_DOCUMENT` from `READ_ANY_DOCUMENT` also expresses broader permissions clearly. If an employee needs to read documents within their own department, the design team can add a department-relationship condition rather than immediately granting organization-wide read access.

## 2. From RBAC to Attribute and Relationship Conditions

Roles can answer "which job group does this employee belong to?" For a specific document, the system needs additional facts:

| Fact | Source in Illustrative Design | Impact on Decision |
|---|---|---|
| Account is active | Trusted identity service or account record | Locked accounts cannot continue |
| Organization membership | Server-side membership store | Prevents arbitrarily choosing an org via headers |
| Permissions within org | Server-verified permission mechanism | Roles in org A do not automatically apply to B |
| Document owner | Metadata from document store | Determines edit rights and non-self-approval rule |
| Document state | Current business data | Submitted documents can no longer be edited like drafts |

One way to read the policy is combining functional permissions with attributes and relationships. For example, `APPROVE_DOCUMENT` is a functional permission; `tenantId` and state are attributes; relationships like "requester is document owner" or "requester is not document owner" determine the outcome.

Do not rename a function to `abacCheck` and treat the problem as solved. What matters is that the right facts genuinely participate in the decision, come from trusted sources, and are enforced consistently. A short policy checking only `role == ADMIN` still fails to capture this document portal's requirements.

## 3. Establishing Trusted Context Before Evaluation

In a multi-tenant application, a tenant ID sent by the browser should only serve as context selection; the server must verify the subject is permitted to act in that tenant. Parameterized queries prevent injection but do not automatically ensure tenant isolation. These points are explained in the [OWASP Multi-Tenant Application Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

In the example, a request might contain:

```http
GET /tenants/tenant-a/documents/doc-731
X-Tenant-ID: tenant-b
```

If the route and header conflict, the application must follow an explicit contract rather than letting different layers pick different values. A design flow might use the route tenant as the initial selection, verify membership server-side, and build an immutable context for remaining processing.

```mermaid
flowchart TD
    A[Request with authenticated identity] --> B[Verify membership and permission set]
    B --> C[Look up document metadata in verified tenant]
    C --> D[Evaluate subject, action, and document]
    D -->|Allow| E[Read or update data within scope]
    D -->|Deny or missing facts| F[Halt operation and record outcome]
```

Evaluation context must never take `ownerId`, document state, or admin privileges from the request body. The browser may submit edited content, yet metadata deciding document ownership must come from the document management system. If users are permitted to transfer ownership, that is a separate action with its own policy.

## 4. A Java Policy Separated from Data Operations

The following snippet illustrates the policy in Java 17+. It only returns a decision; it does not read the database, update documents, or replace earlier identity and membership checks.

```java
import java.util.Set;

public final class DocumentPolicy {
    public enum Action { READ, EDIT, APPROVE }
    public enum State { DRAFT, SUBMITTED, APPROVED }
    public enum Decision { ALLOW, DENY }

    public enum Permission {
        READ_DOCUMENT,
        READ_ANY_DOCUMENT,
        EDIT_DOCUMENT,
        APPROVE_DOCUMENT
    }

    public record Subject(
            String id,
            String tenantId,
            boolean active,
            Set<Permission> permissions) {
        public Subject {
            permissions = permissions == null
                    ? Set.of()
                    : Set.copyOf(permissions);
        }
    }

    public record Document(
            String id,
            String tenantId,
            String ownerId,
            State state) {}

    public Decision decide(Subject subject, Action action, Document document) {
        if (subject == null || action == null || document == null) {
            return Decision.DENY;
        }

        if (!subject.active()
                || !present(subject.id())
                || !present(subject.tenantId())
                || !present(document.id())
                || !present(document.tenantId())
                || !present(document.ownerId())
                || document.state() == null) {
            return Decision.DENY;
        }

        if (!subject.tenantId().equals(document.tenantId())) {
            return Decision.DENY;
        }

        boolean owner = subject.id().equals(document.ownerId());
        Set<Permission> permissions = subject.permissions();

        boolean allowed = switch (action) {
            case READ -> permissions.contains(Permission.READ_DOCUMENT)
                    && (owner || permissions.contains(Permission.READ_ANY_DOCUMENT));
            case EDIT -> permissions.contains(Permission.EDIT_DOCUMENT)
                    && owner
                    && document.state() == State.DRAFT;
            case APPROVE -> permissions.contains(Permission.APPROVE_DOCUMENT)
                    && !owner
                    && document.state() == State.SUBMITTED;
        };

        return allowed ? Decision.ALLOW : Decision.DENY;
    }

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }
}
```

`Subject` must be constructed server-side from verified identity, membership, and permissions. Allowing a client to send JSON and instantiate `Subject` directly breaks the example's assumptions. Copying the permission set into an immutable set prevents other code from mutating it after context creation; it does not turn an untrusted permission source into a trusted one.

Each `switch` branch has explicit allow conditions. Unrecognized actions from the API must be rejected during input parsing, never silently defaulted to `READ` to proceed. When adding an action such as `DELETE`, the engineering team must define its corresponding policy instead of allowing it via a broad default branch.

The code represents only part of a real flow. Specifically, `active == true` does not guarantee active membership unless the context-building layer checks it. Errors reading the permission store must never fall back to a `Subject` holding all permissions "to keep the service running."

## 5. Enforcing Decisions Across Every Execution Path

In the document portal design, a shared business layer must ensure tasks only execute after an `ALLOW` decision. A conceptual flow:

```text
editDocument(authenticatedIdentity, selectedTenant, documentId, newContent):
    subject = loadVerifiedTenantSubject(authenticatedIdentity, selectedTenant)
    metadata = loadDocumentMetadata(subject.tenantId, documentId)
    decision = policy.decide(subject, EDIT, metadata)

    if decision != ALLOW:
        stop without changing the document

    update the authorized document with concurrency protection
```

The function names here describe flow logic, not library APIs. Requests via web UI, mobile app, or integration API must all pass through equivalent business constraints. If a background job runs under a service account, define the execution identity's permissions and delegated work scope; do not treat all internal jobs as unrestricted.

For example, the document-edit endpoint may be secure while a "copy content to new document" endpoint reads someone else's source document. The vulnerability arises because another read path exists. When inventorying access paths, include search, preview, version history, export, and batch jobs.

Hiding buttons in the UI only helps user experience. Users can send requests directly to the underlying endpoint. Similarly, a gateway layer that identifies the user likely lacks the facts needed to decide who may edit `doc-731`; the document-processing layer must still enforce object-level conditions.

## 6. Resource IDs Are Not Proof of Access Rights

IDOR occurs when a caller swaps an object reference and accesses data outside their permissions. UUIDs or unpredictable IDs reduce guessability, yet authorization checks remain necessary if an ID becomes known through another source. See [OWASP Insecure Direct Object Reference Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html).

In the document portal, Linh owns `doc-731`; Huy owns `doc-904`. Both belong to the same tenant with identical permissions, allowed only to read their own documents. If Huy changes the URL from his document to `doc-731`, the system must re-evaluate against Linh's document. The fact that Huy is allowed to call `/documents/{id}` does not prove Huy may read every `{id}` value.

A tenant-scoped metadata query in this design looks like:

```sql
SELECT id, tenant_id, owner_id, state, version
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id;
```

The tenant parameter comes from the server-verified context. After querying, the policy must still evaluate permissions, owner, and state. Being in the same tenant does not grant permission to read documents belonging to every tenant member.

For list endpoints, the engineering team must design authorized queries or filters so returned records, total counts, and pagination all accurately reflect allowed scope. An API returning the right list whose `totalCount` counts across all organizations still leaks information beyond the feature's intent.

### Preventing Gaps Between Check and Update

Suppose Linh is permitted to edit while the document is `DRAFT`, yet immediately afterward another request transitions the document to `SUBMITTED`. If the update statement does not check state or version, the stale request could modify an already-submitted version.

In the illustrative model, transactions and version checks can be combined; the update statement must preserve critical decision conditions:

```sql
UPDATE documents
SET content = :new_content,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND owner_id = :verified_subject_id
  AND state = 'DRAFT'
  AND version = :evaluated_version;
```

This is an additional safeguard after the authorization check, not a replacement for the full policy. If zero rows are updated, the application must handle the conflict or invalid condition—never re-running a stripped-down `UPDATE` without conditions to force success.

## 7. Covering Files, Exports, and Caches

In the example, documents can be converted to PDF files. The metadata API checks permissions, yet if the PDF sits in a public directory with a static URL, anyone knowing the URL can still download its contents.

A design aligned with the portal's policy stores files in private storage, maps files back to source documents, and checks download permissions before streaming data. Public marketing files can intentionally remain public; PDFs of internal documents must inherit their document's classification.

For export features, verify permissions for the exported document set and the output destination. Being authorized to trigger an export does not mean everyone may read the resulting file. If exports run asynchronously, the design team must define when to re-check permissions and how to handle revocations before the file is downloaded.

Caches can also create an alternate read path. OWASP multi-tenant guidance requires classifying cached data, including tenant in cache keys for tenant-dependent results, and checking permissions before serving protected data. Source: [OWASP Multi-Tenant Application Security Cheat Sheet, Cache & Session Isolation](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

For example, do not serve Linh's `ALLOW` decision to Huy merely because both requested the same document. A decision cache design must include every factor affecting the outcome—such as subject, tenant, action, resource, and policy or permission version. The team must define expiration, invalidation, and re-verification mechanisms rather than picking an arbitrary TTL and assuming revoked permissions take effect immediately.

## 8. Safe Denial and Sufficient Audit Evidence

In the document portal, a deny decision must halt the operation before updating content, generating export files, or emitting success events. Policy loading failures, missing metadata, or evaluation errors must likewise never enter the protected execution branch.

Responses to callers can be concise and consistent. For instance, if the system intentionally avoids disclosing whether a document exists in another tenant, the response should omit owner names or real org names. Details for investigation can be logged separately under operations read controls.

OWASP recommends logging authorization failures and sensitive actions while avoiding writing access tokens, passwords, session IDs, and sensitive data directly into logs. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html). An illustrative event:

```json
{
  "event": "authorization_decision",
  "requestId": "req-28",
  "subjectRef": "user-huy",
  "tenantRef": "tenant-a",
  "resourceRef": "doc-731",
  "action": "EDIT",
  "decision": "DENY",
  "reasonCode": "OWNER_REQUIRED",
  "policyVersion": "document-policy-v3"
}
```

This is an illustrative schema. In deployment, subject and resource references must also be classified, access-controlled, and retained for appropriate periods. Logs must suffice to explain a decision without becoming a duplicate of document contents. Untrusted data placed into events must be formatted safely to prevent log injection.

If Huy repeatedly attempts multiple unauthorized documents, operations can inspect the event sequence to distinguish user error from enumeration behavior. A single `DENY` event does not prove malicious intent; context and behavioral patterns guide follow-up actions.

## 9. Testing Both Horizontal and Vertical Privileges

OWASP WSTG guides testing access to functions or data using accounts with the same role but different identities, accounts with different roles, and unauthenticated or logged-out states. Source: [WSTG v4.2 — Testing for Bypassing Authorization Schema](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/02-Testing_for_Bypassing_Authorization_Schema/).

From the document portal's policy, the following scenarios can be built. These are test cases for learners to design in their own apps, not test results from a real project:

| Scenario | Expected Outcome |
|---|---|
| Linh has read permission and reads her own document in the same tenant | `ALLOW` |
| Huy only has permission to read his own documents, tries reading Linh's | `DENY` |
| User with `READ_DOCUMENT` and `READ_ANY_DOCUMENT` reads in the same tenant | `ALLOW` |
| User with all example permissions reads a document in another tenant | `DENY` |
| Linh has permission to edit her own draft | `ALLOW` |
| Linh edits her document that has already been submitted | `DENY` |
| User with approve permission approves their own document | `DENY` |
| User with approve permission approves another's `SUBMITTED` document in the same tenant | `ALLOW` |
| Locked account whose old permission set still lingers | `DENY` |
| Missing metadata, action, or subject context | `DENY` |

Unit tests for `DocumentPolicy` only prove the evaluation function matches tested cases. Integration tests must further prove the business layer actually invokes the policy, supplies trusted facts, and halts the operation when denied.

For example, an unauthorized-edit test should verify that document content and version remain unchanged, no success event is emitted, and no export task is created. Checking only that the response contains "denied" can miss data updates performed before returning the error.

For horizontal privilege testing, use two accounts with identical permissions owning separate documents. For vertical testing, use a read-only account to call the approval endpoint. For tenant boundary testing, use a highly privileged account in tenant A to access tenant B's document; this uncovers bugs where "broad permissions skip tenant checks."

## 10. Keeping Policy Accurate as the System Evolves

Business changes can render old policies insufficient. For instance, the product adds an "alternate approver" role or allows sharing a document with a partner organization. Before editing code, the design team must specify which resources are shared, which actions are allowed, expiration, and revocation.

In the current example, all cross-tenant access is denied. Do not patch `if shared then allow` in a single endpoint while ignoring download and export flows. Instead, model the sharing relationship and enforce it across all relevant document-access paths; unshared permissions remain restricted.

Frameworks and libraries enforce only part of a design. Engineering teams must understand the protection scope of route, method, static resource, and internal call configurations. A configuration protecting all `/api/**` routes might still leave files on another host exposed. When upgrading components, authorization tests must detect unexpected behavior shifts.

Permission revocation also needs an explicit contract. If Huy leaves the approvers group at 09:00, the system must know which requests can still use old permissions and for how long. Decisions on sessions, tokens, caches, and pending jobs must align with that requirement; you cannot just delete a role row and assume every component updates simultaneously.

## 11. Practice Exercises

### Exercise 1: Adding Document Deletion

Product requirements state that document owners may delete drafts, whereas approved documents can only be archived through a separate workflow. Add the action and allow conditions, identify server-fetched facts required, and list at least three cases that must be denied.

**Hint:** Separately evaluate functional permissions, ownership relationships, tenant, and state. Do not allow deletion merely because the edit endpoint already checks authentication.

### Exercise 2: Exposed Export File

The export-creation API checks permissions properly, yet the download URL requires no access decision. Anyone receiving the URL in chat history can download the file. Identify the missed access path and how to bind read permissions to export outputs.

**Hint:** Export files are protected resources too. Evaluate the downloader, data scope inside the file, timing of permission changes, and the file-serving mechanism.

### Exercise 3: Overly Broad Decision Cache

A cache stores `doc-731:EDIT = ALLOW` after Linh's valid request. Huy sends an edit request for the same document and receives that cached result. Explain why the bug occurs even though `DocumentPolicy` passes unit tests.

**Hint:** The cache dropped subject facts and substituted one request's decision for another's. Inspect cache key design, policy inputs, revocation mechanisms, and decision enforcement placement.

When applying the OWASP Authorization Cheat Sheet, the useful output is an explainable business policy, enforcement points covering all access paths, and evidence for both allowed and denied cases. Role names, ID formats, or framework choices only matter insofar as they serve those concrete conditions.
