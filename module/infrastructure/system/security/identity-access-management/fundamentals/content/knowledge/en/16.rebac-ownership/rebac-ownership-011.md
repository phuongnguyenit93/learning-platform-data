# Direct Object Authorization

## 1. Checking Permissions on a Specific Object

Direct object authorization in this lesson means checking whether a subject is permitted to perform the requested action on that exact specific object. Minimal inputs must clearly identify who is calling, what they want to do, and which exact object is affected.

For example, Lan is allowed to use the document management feature. When Lan calls `GET /documents/doc-701`, the backend still must determine whether Lan has permission to read `doc-701`. Logging in successfully or accessing the `/documents` endpoint does not prove permission on every document in the system.

In ReBAC, permissions can come from owner, viewer, editor, team member, or modeled inheritance relationships. Regardless of where permission originates, the final operation still must be bound to the exact object being checked.

```text
authorize(subject, action, object, context)
    -> decision for this exact set of inputs
```

Distinguish two senses of the word “direct”:

- Directly checking permissions for the requested object: this is the responsibility of the access enforcement path.
- Direct grant: a permission-granting relationship stored directly between a subject and an object, such as Lan being a viewer of the document.

An object permission check can accept inherited permissions if policy allows them. Never look solely for direct grants and conclude the user lacks permission, nor infer that having any arbitrary relationship permits every operation.

[OpenFGA's Direct Access documentation](https://openfga.dev/docs/modeling/direct-access) describes representing access permissions with relationship tuples and checking relationships against an authorization model. The remaining examples in this lesson are custom-designed models to explain principles, not default APIs or schemas of a product.

## 2. Permission to Access a Feature Is Not Enough for Permission on Data

| Check Layer | Question | Example |
| --- | --- | --- |
| Authentication | Which identity is sending the request? | Session or token verified as belonging to Lan |
| Function authorization | Can the identity use this feature? | Allowed to invoke document editing feature |
| Organization or tenant scope | Does the request fall within an allowed org scope? | Lan retains valid membership in `org-a` |
| Object authorization | Can the identity perform this action on this object? | Lan has permission to edit `doc-701` |
| Property authorization | Which data fields can be read or modified? | Lan edits title but cannot change owner |

These layers complement one another. Checking organization membership can block outsiders, yet does not protect private documents between two members of the same organization. Checking document-editing permission also does not mean the caller can modify the owner field or the grant list.

OWASP calls missing object-level control Broken Object Level Authorization — BOLA. In [API1:2023](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/), OWASP emphasizes that endpoints operating on objects received via IDs must check permissions for the requested action and object.

Never turn every decision into `hasRole("USER")`. A role is one fact; object authorization requires policy expressing the connection between a user's roles or relationships and the actual object.

## 3. Direct Object References and IDOR Vulnerabilities

Applications routinely put object identifiers in URLs, query strings, or bodies:

```http
GET /documents/doc-701
GET /attachments/download?attachmentId=file-22
POST /reports/export
Content-Type: application/json

{ "documentIds": ["doc-701", "doc-702"] }
```

These are direct object references. Using such references is not a vulnerability by itself. The bug appears when the backend uses the reference without required authorization checks.

Flawed design example:

```text
1. Backend authenticates the logged-in user.
2. Reads documentId from the request.
3. Queries the document by documentId.
4. Returns document content.
```

Without checking the relationship between caller and document, Lan can submit the ID of a document Lan is not allowed to read. IDs can become known via another valid path, logs, forwarded links, or data displayed elsewhere; there is no need to assume every ID is guessable.

UUIDs, random codes, or obfuscated IDs can reduce enumeration. They do not prove access permission. [OWASP IDOR Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html) distinguishes increasing identifier unpredictability from object-level authorization control.

Encrypting IDs does not create authorization either. If someone obtains the encrypted identifier of another resource, the backend still must determine what that person is allowed to do with that resource.

## 4. Illustrative ReBAC Model for Documents

### 4.1. Data and Relationships

The example has two organizations, used in this lesson as two data tenants:

| Object | Organization | Owner | Additional Relationship |
| --- | --- | --- | --- |
| `doc-701` | `org-a` | Bình | Lan has `READ` grant |
| `doc-702` | `org-a` | Chi | Lan has no grant |
| `doc-801` | `org-b` | Dũng | Lan has no grant |

Lan is an active member of `org-a`. That does not automatically grant read access to `doc-702`, even though it shares an organization with `doc-701`.

Edges can be presented in illustrative notation:

```text
organization:org-a#member@user:lan
document:doc-701#owner@user:binh
document:doc-701#viewer@user:lan
document:doc-702#owner@user:chi
```

```mermaid
flowchart LR
    L[Lan] -->|member ACTIVE| A[org-a]
    B[Binh] -->|owner| D1[doc-701]
    L -->|viewer / READ| D1
    C[Chi] -->|owner| D2[doc-702]
    D1 -->|belongs to| A
    D2 -->|belongs to| A
    D3[doc-801] -->|belongs to| O[org-b]
```

A graph does not determine the meaning of every edge on its own. Policy must state which operations an owner can perform, whether editors can read, and whether members enjoy shared document permissions.

### 4.2. Policy Chosen for the Lesson

The example picks four distinct actions: `READ`, `UPDATE`, `SHARE`, `DELETE`.

```text
CommonGate(subject, object, context):
    subject account is active
    context organization matches object organization
    subject has valid membership in that organization

READ or UPDATE:
    CommonGate AND (subject is owner OR has grant for exact action)

SHARE or DELETE:
    CommonGate AND subject is owner
```

In this model, directly granted permissions apply only to READ or UPDATE and may be time-bounded. UPDATE does not automatically imply READ. If a product wants editors to have both permissions, grant both actions or define an explicit derivation relationship.

Even an owner does not bypass CommonGate. If the owner's membership is suspended, the backend needs an administrative workflow to transfer ownership or handle the resource per policy; never drop the organization boundary automatically.

This is an illustrative choice. Another system might support external sharing or let an admin group delete documents. Those permission-granting paths must be added intentionally, never inferred from a role name or an unscoped `OR admin` expression.

### 4.3. Effective Permissions and Direct Grants

If team or parent-folder branches are added, the permission formula can expand:

```text
CanRead = CommonGate AND (
    Owner
    OR DirectReadGrant
    OR ReadThroughTeam
    OR ReadThroughParent
)
```

The backend still must check READ permission on the exact requested object. Deriving permission via a parent folder does not allow the backend to check an arbitrary folder and then read a document not belonging to that folder.

## 5. Server-Side Checking Flow

A clear enforcement flow consists of:

```text
1. Verify identity and establish context from trusted sources.
2. Normalize action from the endpoint's business operation.
3. Obtain the exact requested resource identifier.
4. Load minimal metadata and confirm resource scope.
5. Evaluate permission for subject + action + actual resource.
6. Perform the operation on the exact checked resource.
7. Return only permitted data and record required audit trail.
```

OWASP recommends checking permissions on every request and placing controls where resources are actually protected in the [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). A hidden button in the UI cannot replace backend checks.

### 5.1. Do Not Trust Client-Declared Owner or Membership

The following payload is not proof that Lan is owner:

```json
{
  "documentId": "doc-701",
  "ownerId": "user-lan",
  "organizationId": "org-a",
  "isMember": true
}
```

The backend must obtain the document's owner and organization from governed resource data. Principal comes from authenticated identity. Memberships and grants come from the authoritative authorization source or a replica meeting committed freshness.

The client may indicate which organization it wants to work in. That value is a choice requiring verification, not authority to alter query scope arbitrarily.

### 5.2. Do Not Leak Content Before Checking

The backend may need to load owner, organization, and version for evaluation. Loading internal metadata does not mean returning that metadata to the caller. Filenames, previews, comment counts, and download URLs can also be data requiring protection.

Never start streaming a file and check permissions afterward. Once part of the content has been sent, returning an error later cannot recall what was already exposed.

### 5.3. Place Controls on Every Access Path

REST, GraphQL resolvers, background jobs, WebSockets, preview endpoints, and attachment downloads can all reach the same object. Putting checks only on one controller may miss internal calls or another interface.

A business service or resource-access layer can serve as a shared enforcement point, combined with repository constraints per architecture. Know which point cannot be bypassed when the operation actually runs, rather than adding numerous annotations without verifying their effect.

## 6. Resource Identifiers and Nested Paths

### 6.1. Right Type, Right Scope, Right ID

An authorization identifier should include object type and appropriate namespace. `document:42` and `invoice:42` are not the same object just because both carry number 42.

If IDs are unique only within a tenant, the object's logical key must include tenant plus ID. Even if IDs are globally unique, tenant may still be an access condition requiring verification; uniqueness does not erase permission boundaries.

```text
Request:   subject=Lan, action=READ, object=document:org-a/doc-701
Decision:  valid solely for that exact subject, action, and object
```

### 6.2. Do Not Trust Parent–Child Relationships from URLs

Consider the path:

```http
GET /projects/project-a/documents/doc-701
```

The backend must confirm the document actually belongs to `project-a`, then check permissions under policy. Never check that Lan has permission on `project-a` and then fetch `doc-701` solely by global ID.

An illustrative metadata query:

```sql
SELECT id, project_id, organization_id, owner_id, version
FROM documents
WHERE organization_id = :verified_organization_id
  AND project_id = :project_id
  AND id = :document_id;
```

Scoped queries reduce the risk of matching the wrong object. They do not automatically check all grants on the document. If policy permits reading via project, the derivation path must use the exact project the document belongs to.

### 6.3. Do Not Swap the Object After Checking

An easily overlooked bug is checking `documentId` from the route while updating using `id` from the body. Choose one canonical identifier or force them to match before proceeding. If they conflict, reject the request instead of applying one object's permission decision to another object.

## 7. Java Illustration of Object-Specific Permission Checks

The Java 17 example below implements the lesson's simple policy: owner gets four actions, direct grants give only READ or UPDATE, and general conditions are always required. This code illustrates in-memory decisions only; it does not implement authentication, data queries, or cross-source consistency.

```java
import java.time.Instant;
import java.util.List;

public class DirectObjectAuthorizationExample {
    enum Action { READ, UPDATE, SHARE, DELETE }

    record Actor(
            String principalId,
            String organizationId,
            boolean accountActive,
            boolean membershipActive) {}

    record Document(
            String id,
            String organizationId,
            String ownerId) {}

    record DirectGrant(
            String principalId,
            String organizationId,
            String documentId,
            Action action,
            Instant expiresAt) {}

    static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    static boolean allowed(
            Actor actor,
            Action action,
            String requestedDocumentId,
            Document document,
            List<DirectGrant> grants,
            Instant now) {
        if (actor == null || action == null || document == null || now == null
                || !hasText(actor.principalId())
                || !hasText(actor.organizationId())
                || !hasText(document.id())
                || !hasText(document.organizationId())) {
            return false;
        }

        if (!actor.accountActive() || !actor.membershipActive()
                || !actor.organizationId().equals(document.organizationId())
                || !document.id().equals(requestedDocumentId)) {
            return false;
        }

        if (actor.principalId().equals(document.ownerId())) {
            return true;
        }

        if ((action != Action.READ && action != Action.UPDATE)
                || grants == null) {
            return false;
        }

        return grants.stream().anyMatch(grant -> grant != null
                && actor.principalId().equals(grant.principalId())
                && document.organizationId().equals(grant.organizationId())
                && document.id().equals(grant.documentId())
                && action == grant.action()
                && (grant.expiresAt() == null
                    || now.isBefore(grant.expiresAt())));
    }

    public static void main(String[] args) {
        Instant now = Instant.parse("2026-11-26T03:00:00Z");
        Actor lan = new Actor("user-lan", "org-a", true, true);
        Actor binh = new Actor("user-binh", "org-a", true, true);
        Actor suspendedLan = new Actor("user-lan", "org-a", true, false);

        Document document = new Document("doc-701", "org-a", "user-binh");
        List<DirectGrant> grants = List.of(new DirectGrant(
                "user-lan", "org-a", "doc-701", Action.READ,
                Instant.parse("2026-11-27T03:00:00Z")));

        System.out.println(allowed(
                lan, Action.READ, "doc-701", document, grants, now));
        System.out.println(allowed(
                lan, Action.UPDATE, "doc-701", document, grants, now));
        System.out.println(allowed(
                lan, Action.READ, "doc-702", document, grants, now));
        System.out.println(allowed(
                binh, Action.DELETE, "doc-701", document, grants, now));
        System.out.println(allowed(
                suspendedLan, Action.READ, "doc-701", document, grants, now));
    }
}
```

Expected output:

```text
true
false
false
true
false
```

The third call attempts to reuse metadata and grants of `doc-701` for a request asking for `doc-702`; the identifier check prevents applying the wrong decision. The last call has a READ grant but fails the membership condition.

`membershipActive` in Actor is strictly a backend-verified outcome for the exact `(principalId, organizationId)` pair at an appropriate time. Never bind client JSON directly into the Actor record. The lesson uses a Boolean to keep the example concise, not to treat self-asserted Booleans as proof of membership.

The snippet skips null grants; real store data needs schema validation and error monitoring. Never convert a grant-query error or engine error into a default grant. When adding a new action, revisit the policy: the owner branch returning true currently means the owner can perform every action in the defined enum.

The example lacks team or folder inheritance paths. If a system has those paths, effective permission checks must include them per policy while keeping subject, action, object, and organization bindings intact.

## 8. Object Permission Differs from Permission to Edit Every Field

Someone with UPDATE permission on a title does not necessarily have permission to change owner, organization, or the shared user list.

Update payloads must be constrained per business rules:

```json
{
  "title": "New Quarterly Plan",
  "description": "Updated content"
}
```

If an ordinary endpoint accepts the entire entity and copies every field into the database, a caller can include `ownerId`, `organizationId`, or `grants`. In that case, checking UPDATE on the old object does not prove permission to create the new privileged state.

Separate commands that modify content, change owner, and share documents. Each command gets its own action, checks, and updatable fields. Never treat an entity having a setter as grounds for letting anyone with UPDATE invoke that setter.

Creating resources also requires checking destination scope. Before a document exists there is no document to check ownership on, yet there is still the organization, project, or folder where it will be created. The backend must determine whether the caller can create there and how initial owner is assigned by policy.

If the client may choose owner on creation, require a corresponding capability. Otherwise, the backend sets owner from the authenticated principal or business rules, ignoring any owner field in the payload.

## 9. Operations Involving Multiple Objects

### 9.1. Moving and Copying

Moving a document from folder A to B is not just an UPDATE on the document:

```text
CanMove(user, document, source, destination):
    document actually belongs to source
    AND user can move document out of source
    AND user can create or place document in destination
    AND organization scope matches
    AND inheritance, sharing, and ownership rules after move are valid
```

If read permission inherits from the parent folder, changing parent can expose the document to a different set of people. Thus, permission checks for changing parent must consider sharing impact, not merely whether the new foreign key exists.

For copying, require permission to read or export source content, permission to create in destination, and policies for metadata and grants to copy. Never automatically copy old ACLs into a new organization.

### 9.2. Attaching Related Resources

Consider a comment-creation request containing `documentId` and `attachmentId`. Having permission to comment on the document does not prove permission to use that attachment. The backend must verify the attachment is eligible to link, belongs to an appropriate scope, and does not leak data from another object.

The same principle applies to attaching invoices to orders, changing a ticket's project, or picking an account to receive exported data. Every security-relevant reference in a command must be verified rather than checking only the first object of the request.

### 9.3. Sharing and Ownership Transfer

Read permission is not synonymous with permission to re-share read access. Under this lesson's policy, only owner through CommonGate gets SHARE. Even then, the sharing flow still must check whether the recipient, grant type, duration, and scope are permitted.

Ownership transfer must verify whether the recipient can receive ownership in the organization, the resource's post-transfer state, and the old owner's permissions. Updating an `owner_id` column does not replace the full related grant and revocation workflow.

## 10. Check and Use Must Bind to the Same State

Between checking permission and writing data, owner, parent, membership, or grants can change. This is TOCTOU risk — time of check to time of use.

```text
T0: Lan has an UPDATE grant on doc-701.
T1: Backend evaluates and permits Lan to update.
T2: Bình revokes the UPDATE grant.
T3: Backend writes changes based on the T1 decision.
```

The system must define whether operation T3 is valid under its chosen consistency model. You cannot merely say “checked at T1” without stating under which conditions a decision remains valid.

Within a single database, checks can run inside the same transaction, lock required rows, or use appropriate conditional updates. The example below protects only the document record's version and scope:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE organization_id = :verified_organization_id
  AND id = :authorized_document_id
  AND version = :evaluated_document_version;
```

The backend must inspect affected row count. If the update fails because version changed, never drop the version condition and retry using the old decision. Re-read and re-evaluate properly.

A version check on the document table does not detect grants deleted in another table or memberships suspended in another service. To guard against those changes as well, coordinate versions, transactions, constraints, or consistency mechanisms across the data that actually affects permissions.

In architectures with a separate PDP or relationship store, decisions can carry a revision and policy version if supported by the engine. The write path must know how to apply or bound the validity of that information. A decision ID meant solely for audit trails does not turn into a lock or permission-granting token on its own.

## 11. Batch Operations, Lists, and Data Exports

### 11.1. Never Check One ID and Process the Whole Array

A request with multiple IDs must check per object or use an equivalent permission query proven to uphold policy:

```json
{
  "documentIds": ["doc-701", "doc-702", "doc-801"],
  "operation": "export"
}
```

In the illustrative data, Lan can read `doc-701`, cannot read `doc-702`, and lacks `org-b` scope for `doc-801`. Allowing export of all three because the first element passed is wrong.

APIs must publish batch semantics. For example, choose one of two contracts:

- All-or-nothing: verify permissions and conditions for all objects before causing side effects, then execute under the chosen atomicity mechanism.
- Per-object outcomes: execute only permitted operations and return per-item status under a contract that leaks no unauthorized information.

Evaluating all permissions before writing does not automatically turn a distributed batch into an atomic transaction. If all-or-nothing is required, also handle rollbacks, concurrent changes, and partial execution failures.

### 11.2. Lists Are Also Object Access

A detail endpoint being blocked while a search endpoint returns titles, snippets, or download URLs of private documents still leaks data. Authorization must apply to list results and associated fields.

Filtering permissions after pagination can cause sparse pages or inconsistent cursors. Returning total counts before filtering can also reveal object existence. Design permission-aware queries, permission indexes, or filtering pipelines suited to policy and actual consistency levels.

Search indexes holding ACL replicas must also update when permissions change. If an index lags behind the authoritative source, re-check before returning sensitive content or before download and export operations.

### 11.3. Data Export Is a Separate Operation

Reading one record does not always mean permission to download all data or bulk-export. If business logic distinguishes READ and EXPORT, create a separate action with corresponding conditions.

Export jobs running after request receipt must know whether they run on behalf of the user or under an independently authorized service identity. A user having been permitted to create a job does not prove every object remains accessible at execution time.

## 12. Attachments, Object Storage, and Download Links

### 12.1. Check Attachments as Resources

File download paths must determine which document an attachment belongs to and whether policy inherits read access from the document. Never check `documentId` and then use an arbitrary `storageKey` supplied by the client.

```text
attachmentId
    -> server-side attachment metadata
    -> actual document and organization
    -> download permission check
    -> exact storage object or version
```

If clients can specify bucket, object key, or file path themselves, the backend can use service privileges to read the wrong object. Map from an authorized business identifier to a backend-managed storage location.

### 12.2. Issuing Download URLs Also Grants Access Capability

For signed URLs, check permissions before issuing the URL for the exact object and action. In Amazon S3, presigned URLs are described as a form of bearer token: anyone holding the URL can exercise the granted capability within its validity conditions. See [Amazon S3 Presigned URL documentation](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).

Accordingly, application design must weigh who might forward the URL, duration, read or write scope, and how URLs are kept out of logs or unintended sharing channels.

Revoking a grant in the application database does not necessarily stop an already-issued URL immediately. Check the actual expiration or revocation mechanisms of the storage platform. If every download must reflect current permissions, route downloads through a re-evaluating control point instead of issuing standalone capabilities.

An already-authorized download may also continue while permissions change, depending on how data is served. Describe the revocation level the product guarantees; never promise recalling data the user already downloaded.

## 13. Caching Must Not Bypass Object Authorization

### 13.1. Content Caches and Decision Caches Are Two Different Things

A content cache may hold a copy of a document to avoid reading storage repeatedly. That does not permit everyone to receive that document copy. The backend still must check permissions before serving protected content from cache.

A decision cache stores authorization results for a set of inputs. Semantically, the minimal key must reflect subject, action, object, and permission-affecting context:

```text
decisionKey = principalId + action + objectType + objectId
              + organizationContext + relevant versions or validity conditions
```

If outcomes depend on memberships, grants, parents, policies, or session assurance levels, the cache must reflect changes to those inputs. Including only `objectVersion` is insufficient when grants change without bumping object version.

A time-bounded permission must not remain valid past expiration simply because cache TTL is long. Never reuse a READ Permit for UPDATE, or a decision for `doc-701` for another document merely because they share a folder.

### 13.2. HTTP-Layer Response Caching

CDNs, reverse proxies, or application caches can also serve the wrong content if data classification and cache rules are misconfigured. The same document URL for multiple users does not mean content may be shared publicly.

Specify which responses are cacheable, which caches may store them, and which keys separate variants by permissions. Never assume adding a single header makes all layers safe; verify the behavior of the deployed architecture.

For intentionally public resources, policy must define what public means to read and in which states. When switching a document from public to private, old caches and URLs must also be handled in the revocation workflow.

## 14. Safe Denials and Audit Logging

### 14.1. Do Not Disclose More Than the API Contract

An API may choose to return 403 when the caller lacks permission, or use a not-found response to reduce object-existence disclosure in certain flows. The choice must stay consistent with product contracts and internal observability.

Whichever response is chosen, client messages must not disclose owner, document title, storage path, or grant lists just to explain the denial reason.

Object not found, denied by policy, and indeterminate due to permission-source failure are distinct causes. Internally distinguish them for investigation and alerting; externally you need not return all details.

If the authorization source times out, a stale cached result may be used only when validity policy explicitly permits it. Never default to allow simply because the permission service failed.

### 14.2. Logs Tied to the Exact Check Inputs

Illustrative record:

```json
{
  "requestId": "req-4401",
  "principalId": "user-lan",
  "organizationContext": "org-a",
  "action": "UPDATE",
  "objectType": "document",
  "objectId": "doc-701",
  "decision": "DENY",
  "reasonCode": "NO_UPDATE_RELATION",
  "policyVersion": "document-policy-3",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

Do not write access tokens, signed download URLs, secrets, or entire documents into logs. Audit read permissions must also be scoped; administering one organization does not automatically grant viewing another organization's logs.

Decision logs and enforcement logs should be linkable. A Permit result does not prove the operation succeeded; a transaction failure after authorization can lead to a different final outcome.

## 15. Suggested Test Matrix

The following cases are suggestions for testing design and implementation, not a claim that the lesson's code or endpoints were executed.

| Scenario | Assertion Under Illustrative Policy |
| --- | --- |
| Owner reads or deletes document in right organization | Allowed when general conditions hold |
| Viewer reads exact document with READ grant | Allowed |
| Viewer attempts UPDATE or SHARE with only READ grant | Denied |
| Member of same organization without grant or ownership | Denied private document |
| Grant matches user but wrong action | Grant not used to authorize |
| Grant matches user but wrong object ID | Grant not used to authorize |
| Metadata object differs from ID in request | Denied; never operates on wrong object |
| Grant expires right at `expiresAt` | Invalid per chosen time interval |
| Owner or viewer has suspended membership | Denied per CommonGate |
| Route parent mismatches document's true parent | No permissions inherited from spoofed parent |
| Route ID and body ID conflict | Never checks one object and modifies another |
| Client self-sends `ownerId` or `isMember` | Never used as permission proof |
| Move has source permission but lacks destination permission | Move blocked |
| Batch contains one unauthorized object | Matches published all-or-nothing or per-item contract |
| Search results include private documents | Leaks no snippets, titles, counts, or URLs outside rights |
| Permission revoked before write or job run | Meets chosen consistency and revocation model |
| Content present in cache or storage | Serving path preserves required permission checks |
| PDP or grant source errors | Never defaults to Permit |

Tests should use at least two users in the same organization and one user in another organization. Testing only cross-tenant cases can miss two same-tenant users mistakenly reading each other's private documents.

Re-test previews, attachments, exports, admin APIs, and other interfaces accessing the same object. One correct detail endpoint does not prove every entry point is correct.

With the illustrative code, verify invariants:

```text
READ grant never implies UPDATE grant.
Grant for doc-701 does not apply to doc-702.
Context differing from document's organization never yields Permit.
Inactive membership causes CommonGate to fail.
Without valid owner or grant path, deny.
Changing action or object requires re-evaluating the exact input set.
```

## 16. Common Design Mistakes

| Mistake | Why Is It Dangerous? | Proper Design Direction |
| --- | --- | --- |
| Checking only that user is logged in | Does not bind identity to object | Check specific subject, action, and object |
| Using only global USER or EDITOR role | Role says nothing about which document is accessible | Scoped roles and explicit object relationships |
| Relying solely on hard-to-guess IDs | IDs can leak via other paths | Always enforce object authorization |
| Checking only same tenant | Fails to protect private documents inside same tenant | Check effective grants or relationships on object |
| Looking only for direct grants when policy has inheritance | Wrongly denies valid paths via team or parent | Evaluate full effective-permission policy |
| Allowing UPDATE to edit owner and ACLs | Turns content editing into self-escalation | Separate actions and updatable data |
| Checking only first object in a batch | Remaining objects stay unprotected | Check each object or equivalent mechanism |
| Issuing download URL before checking | Access capability already handed out | Check before issuing exact URL |
| Reusing Permit when grants or context changed | Stale permissions continue taking effect | Bound validity and design proper revocation |

## 17. Self-Check Exercises

1. Lan is a member of organization A and has a READ grant on a document in A. Which conditions are missing if Lan wants to UPDATE or SHARE that document?
2. Why is replacing sequential IDs with UUIDs insufficient to fix missing object authorization?
3. An endpoint checks permissions on project from the route and then reads the document solely by global ID. Which relationship must be verified to prevent applying permissions to the wrong resource?
4. A READ grant is deleted while a decision cache and an issued download URL remain valid. How must those two mechanisms be handled differently?
5. Why is a version check on the document table insufficient to guard against membership being revoked in another service?
6. When READ permission can be derived from a team or parent folder, why is querying only the direct-viewer list insufficient?

Reference hints: action, object, and context are all components of the decision; effective permissions must follow derivation paths allowed by policy. Caches, download URLs, and write transactions have distinct validity conditions, so an accurate check at request start still must be coupled to real execution.

Direct object authorization ensures the right person performs the right action on the right object. Ownership, membership, and ReBAC relationships supply permission grounds; the backend must verify and enforce those grounds on every path that actually reads, edits, shares, or deletes resources.
