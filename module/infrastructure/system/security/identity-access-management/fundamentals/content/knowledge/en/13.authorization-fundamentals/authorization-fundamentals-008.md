# Subject-Resource-Action

## 1. Asking the right question when checking permissions

In an identity and access management system, knowing who the caller is does not suffice to allow them to perform a business operation. An employee who has logged in successfully may still be barred from viewing a colleague's profile, editing a finalized invoice, or granting administrative rights to someone else.

The basic unit for expressing an access request is the **subject — resource — action** triple:

> Which subject wants to perform which action on which resource?

Example: “User Lan wants to edit the Finance department's budget plan document.” Breaking this sentence into data gives:

| Component | Illustrative value | Question to answer |
|---|---|---|
| Subject | Lan's authenticated identity | Who is requesting execution? |
| Resource | Document `doc-752` in organization `org-a` | Which specific object is being accessed or modified? |
| Action | `document.update` | Which business operation is requested? |

The system feeds this triple into the authorization policy, combining necessary conditions such as account status, ownership relationships, organization, and document state. The outcome can be allow or deny; some mechanisms also return obligations to enforce, such as masking sensitive fields.

This document uses “resource” to refer to the protected resource. In access control literature, “object” is also commonly used with the same meaning. NIST describes ABAC as evaluating attributes of subjects, objects, operations, and environmental conditions against policy. That is one way to implement decisions based on the triple, rather than the triple belonging exclusively to ABAC. [Source: NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

## 2. Subject: the identity requesting the action

### 2.1. A subject can be a person or a workload

The subject is the entity the authorization decision evaluates. Depending on the system, this may be:

- An interactive user via a browser or mobile app.
- A service account running scheduled tasks.
- A workload such as a service, pod, or queue-processing worker.
- An identity representing a party calling on behalf of a user, if the authorization model clearly distinguishes those parties.

Do not implicitly equate a subject with a `users` record meant for humans. For example, a report-export service may read a specifically granted dataset without having rights to change employee passwords or add administrators.

### 2.2. Identities must be stable and scoped

Display names or email addresses are not always suitable keys for identifying subjects. They can change, be reused, or appear across multiple identity issuers.

For a system accepting multiple identity providers, a useful modeling approach keeps the pair distinct:

```text
SubjectIdentity = (trustedIssuer, subjectIdWithinIssuer)
```

For example, `subjectId=42` issued by system A does not automatically refer to the same person as `subjectId=42` issued by system B. Linking two identities must be an intentional process, not matching identical strings or emails and merging them automatically.

After authentication, the application can map the external identity pair to a stable internal ID. Relationships such as document owner then reference that internal ID. What must be preserved is the boundary between identity domains.

### 2.3. Distinguish identity from permission attributes

A subject can carry several facts:

```text
identity       = internal user u-27
accountState   = ACTIVE
membership     = member of org-a
department     = finance
roles          = [editor]
authentication = session that passed required auth steps
```

These facts have different sources and lifecycles. A user identifier may be long-term stable, while membership or roles may have just been revoked. Holding an unexpired token does not mean every permission inside it still reflects current state.

For sensitive permissions, the design must define clearly when current permission data is looked up, when cached data is acceptable, and the maximum time a revoked permission may remain effective.

### 2.4. Do not take the subject from an arbitrary request field

The following example is insufficient to establish the current user:

```http
PATCH /documents/doc-752
X-User-Id: u-27
Content-Type: application/json

{"title":"New budget"}
```

If callers can set `X-User-Id` themselves, that value is merely untrusted data. The subject must come from a verified authentication mechanism or a protected internal channel with an explicit trust contract. A client-sent header cannot become proof of identity merely by renaming it `trustedUserId`.

## 3. Resource: the specific protected object

### 3.1. Resource type vs. a specific resource

`Document` is a resource type. `doc-752` is a specific instance of that type. Checking “allowed to use the document-editing feature” may be a necessary condition, yet fails to answer whether the caller may edit `doc-752` specifically.

A resource model for authorization might include:

```text
type           = document
id             = doc-752
tenantId       = org-a
ownerId        = u-27
projectId      = project-19
state          = DRAFT
classification = INTERNAL
```

Not every problem requires all these fields. Include in decisions only the facts that serve policy, while specifying which system is authoritative for each fact.

### 3.2. A resource is not just a database row

The following objects may also require access control:

- A collection such as an account's transaction list.
- A sensitive field such as salary or national identification number.
- A downloadable file, backup, or exported report.
- A queue, secret, encryption key, or administrative function.
- An object that does not yet exist, such as a document being created inside a folder.

For creation operations, you cannot require checking the ID of an object not yet created. Instead, check creation permission on its containing resource, for example:

```text
subject  = u-27
resource = folder-19 belonging to org-a
action   = document.create
```

The server then establishes protected attributes of the new document, such as organization and owner, per business rules. Clients must not self-assign a different organization or privileged owner without corresponding permissions.

### 3.3. IDs help locate objects, not prove permissions

When a user supplies `doc-752`, the system only knows which document they want to reference. Predictable IDs, hard-to-guess UUIDs, or long paths do not replace permission checks on the located document.

A common flaw is checking that the user is logged in, then calling `findById(id)` and returning all data. Callers can swap IDs to reference someone else's document. The core issue is the missing binding between subject, specific resource, and action, not merely how IDs are generated.

### 3.4. Resource attributes must come from trustworthy sources

Suppose the submitted body contains:

```json
{
  "documentId": "doc-752",
  "tenantId": "org-a",
  "ownerId": "u-27"
}
```

Do not conclude from that body alone that the document belongs to `org-a` and is owned by `u-27`. The server must look up authoritative metadata for `doc-752`. If an endpoint allows changing the owner, that change itself must have its own action and policy.

Routine content-update permission should also not automatically include editing access-control attributes. An account permitted to edit `title` is not thereby permitted to edit `tenantId`, `ownerId`, or the share list.

## 4. Action: the requested business action

### 4.1. Use actions clear enough for policy to express intent accurately

Actions such as `read`, `write`, and `delete` are useful but can be too coarse. In some systems, split them further:

```text
document.read
document.update
document.share
document.transferOwnership
document.archive
document.export
```

Reading one document in the UI and exporting thousands of documents to a file can have very different impacts. Splitting actions helps apply permissions, additional authentication, and auditing appropriately per business semantics.

However, do not turn every technical detail into a new permission. Action boundaries should align with meaningful differences in data, impact, and authority.

### 4.2. HTTP methods are not the entire permission semantics

An endpoint `POST /documents/doc-752/share` performs sharing, not merely a “POST” operation. An endpoint `GET /documents/export` can disclose a large dataset. Policies must map routes and business operations to stable actions.

The checked action must match the operation the server actually executes. Do not let a client send `action=document.read` in the body and use that value to authorize a code branch that deletes the document.

### 4.3. Do not infer relationships between actions implicitly

`document.update` does not implicitly imply `document.share`. `document.read` does not implicitly include `document.export`. If a system supports permission inheritance, that relationship must be explicitly declared and tested.

Similarly, a role named `admin` does not specify scope. An administrator of `org-a` may manage documents in that organization while holding no rights whatsoever in `org-b`.

## 5. The triple combined with context and policy

The decision model can be written as:

```text
decision = authorize(subject, resource, action, context, policy)
```

Context adds factors of the current access attempt, such as timestamp, achieved authentication level, device, or intended purpose. Context does not replace the triple; it answers which conditions must hold when the subject performs the action on that object.

Example policy for an internal document system:

```text
Allow document.update when simultaneously:
  subject account is active;
  subject has active membership in the resource's organization;
  subject holds document.update permission in that organization;
  subject is the resource owner;
  resource is not frozen.

All other cases are denied.
```

This is an illustrative policy chosen for the lesson. Another product might allow editorial team members to edit each other's documents. In that case, swap the relationship condition for the appropriate rule; never treat “must be owner” as a universal law for every application.

Context values also need trustworthy sources. Server-determined time differs from a `currentTime` field sent by the client. A `mfaCompleted=true` flag in the body does not prove the session completed multi-factor authentication.

### Decision table for the same document

Suppose `doc-752` belongs to `org-a`, is owned by Lan, and is editable:

| Subject and current facts | Action | Result under illustrative policy | Deciding condition |
|---|---|---|---|
| Lan, `org-a` member, has update permission | `document.update` | Allow | Sufficient permission, right org, right owner |
| Minh, `org-a` member, has update permission | `document.update` | Deny | Not the owner |
| Lan, `org-a` membership revoked | `document.update` | Deny | No longer holds valid membership |
| Lan, has update permission but document frozen | `document.update` | Deny | Resource state does not permit |
| Lan, has update permission but lacks share permission | `document.share` | Deny | Update permission does not include sharing |
| `org-b` administrator | `document.update` | Deny | Permissions in another organization do not apply |

This table shows that the outcome can flip when a single component or relevant attribute changes. Everything cannot be reduced to “logged in and has a role.”

## 6. How the triple appears in RBAC, ABAC, and relationship-based models

Subject-resource-action is a way to describe an access request. RBAC, ABAC, and relationship-based models are ways to organize data and policies to answer that request.

| Permission organization | Prominent data | How it applies to the request |
|---|---|---|
| RBAC | Subject's roles and permissions tied to roles | `editor` role supplies `document.update` within granted scope |
| ABAC | Attributes of subject, resource, and context | Same organization, matching department, document unfrozen |
| Relationship-based | Relationships between subject and resource or related groups | Subject is owner or member of document's editorial group |

These approaches can be combined. An application might use roles to grant basic actions, membership to scope organizations, and ownership to scope specific objects.

What must be checked when combining them is the logical structure. For example:

```text
same_organization AND has_update_permission AND is_owner
```

differs completely from:

```text
same_organization OR has_update_permission OR is_owner
```

In the second expression, merely sharing the organization suffices to bypass every remaining condition. Plausible-sounding condition names do not guarantee their logical combination matches business intent.

## 7. Execution flow: checks must attach to the real operation

A processing flow may include the following steps:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Executing service
    participant I as Verified identity context
    participant R as Resource metadata store
    participant P as Policy evaluator
    C->>S: Request to update doc-752
    S->>I: Obtain verified subject and organization
    S->>R: Load authoritative facts for doc-752
    S->>P: Subject + resource + document.update + context
    P-->>S: Allow or deny
    alt Allowed and relevant state remains valid
        S->>R: Perform concurrency-protected update
        S-->>C: Return permitted result
    else Denied or unable to confirm permission
        S-->>C: Deny operation
    end
```

The place that blocks or allows the operation to proceed is commonly called the policy enforcement point. The decision computation part can be a function inside the application or a separate component. What matters is that every business entry point passes through appropriate enforcement.

Hiding the “Edit” button in the UI only supports UX. Callers can still send requests directly. Protecting only the controller may also be insufficient if the same business logic is invoked via consumers, background tasks, or another endpoint.

Applications should deny when no allow rule exists and check permissions on every access request that needs protection. OWASP emphasizes these two principles in its authorization guidance. [Source: OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

If a check cannot retrieve required data or the policy evaluator errors, never convert that error into “allow.” The system can distinguish operational errors from policy denials in internal logs while still ensuring unauthorized operations do not run.

## 8. Java illustration: evaluating on verified facts

The example below uses Java 17 syntax and a simple model: all permissions in `tenantPermissions` apply only to the subject's `tenantId`. The system lets members with read permission view documents in the same organization; updating further requires being the owner and the document not being frozen.

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class DocumentAuthorization {
    public enum Action {
        READ, UPDATE
    }

    public enum Decision {
        PERMIT, DENY
    }

    public record SubjectId(String issuer, String localId) {
        public SubjectId {
            Objects.requireNonNull(issuer);
            Objects.requireNonNull(localId);
        }
    }

    public record Subject(
            SubjectId id,
            UUID tenantId,
            boolean accountActive,
            boolean membershipActive,
            Set<Action> tenantPermissions) {
        public Subject {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
            tenantPermissions = Set.copyOf(tenantPermissions);
        }
    }

    public record DocumentFacts(
            UUID id,
            UUID tenantId,
            SubjectId ownerId,
            boolean frozen) {
        public DocumentFacts {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(ownerId);
        }
    }

    public static Decision decide(
            Subject subject,
            DocumentFacts resource,
            Action action) {
        if (subject == null || resource == null || action == null) {
            return Decision.DENY;
        }
        if (!subject.accountActive() || !subject.membershipActive()) {
            return Decision.DENY;
        }
        if (!subject.tenantId().equals(resource.tenantId())) {
            return Decision.DENY;
        }
        if (!subject.tenantPermissions().contains(action)) {
            return Decision.DENY;
        }

        return switch (action) {
            case READ -> Decision.PERMIT;
            case UPDATE -> subject.id().equals(resource.ownerId())
                    && !resource.frozen()
                    ? Decision.PERMIT
                    : Decision.DENY;
        };
    }
}
```

This function clarifies the three components without framework dependencies. `Subject` holds facts about the caller; `DocumentFacts` holds looked-up facts of the object; `Action` expresses the business operation the server intends to run.

The records only hold data; they do not prove the data is accurate. Constructing `Subject` must be done by server code that authenticated the caller and resolved membership. Constructing `DocumentFacts` must rely on an authoritative resource store. Never deserialize these two records straight from client JSON and call `decide`.

The example also intentionally omits an “admin can do everything” branch. If administrative rights are needed, model the exact admin type, scope, and granted actions. A broad label should not accidentally disable organizational boundaries.

When integrating into business logic, only `Decision.PERMIT` allows proceeding. `DENY`, fact-construction errors, or policy-retrieval errors must all block the operation. The code illustrates the decision part and does not yet include authentication, data queries, HTTP handling, transactions, or permission revocation.

## 9. Scenarios requiring careful resource identification

### 9.1. Moving a document between two folders

Moving `doc-752` from `folder-a` to `folder-b` can affect multiple resources. Policy may simultaneously require permission to move the document, permission to remove from the source folder, and permission to add to the target folder.

You cannot check only the source folder and allow moving into a folder the subject cannot use. Similarly, if the move changes the organization or inherited permissions, check those consequences as part of the business operation.

### 9.2. Lists, search, and pagination

`document.list` does not necessarily mean reading every document in the database. A collection may need to be constrained by organization and the set of viewable objects.

If a global page is fetched and filtered in memory, result counts, total records, or pagination can leak out-of-scope data and give broken UX. When possible, push appropriate permission conditions down into the query or use a listing mechanism that accurately represents the permitted object set.

Query filtering must be equivalent to the actual policy. `tenant_id = ?` protects organizational boundaries, but is insufficient if private documents by user or project still exist within an organization.

### 9.3. Bulk operations

For a request to update 100 documents, do not sample one document to decide for the whole batch. There may be 99 valid objects and one belonging to another organization.

Business logic must clearly pick one of two approaches: the entire batch runs only if every object is allowed, or process each object with its own outcome. Both must ensure unauthorized objects are not modified and responses do not leak unauthorized information.

### 9.4. Data fields and privileged operations

A profile-update endpoint often receives many fields. `profile.update` for display name does not automatically allow updating `salary`, `role`, `accountState`, or account-recovery details.

Field-level checks, splitting commands by business action, or splitting endpoints may be needed. Whichever approach is chosen, avoid mapping the entire body onto entities and altering fields the caller may not edit.

## 10. Delegation, SSO, and workload identities

SSO helps an application establish identity from a shared login mechanism. After logging in, the application must still resolve permissions for its own resources and actions. Federated identity supplies an input to the decision, not automatic full business permissions.

In flows acting on behalf of a user, clarify at least two roles:

```text
represented user  = Lan
calling workload  = reporting-service
resource          = org-a revenue report
action            = report.export
```

An illustrative policy may require the user to be allowed to export reports, the workload to be allowed to call the export API, and the delegation to remain valid for that exact purpose. This is a design choice for the example; actual permission combining must follow the system's delegation contract.

If a service simply uses its own powerful account and ignores the represented user, it can become a privileged deputy performing requests the user is not allowed to run. Therefore, logs and decisions should retain enough information on both the actual caller and the represented subject when needed.

A token scope or claim must also be interpreted relative to the target resource and API contract. A claim is merely an issued fact; the application's policy determines which actions on which objects that fact allows.

## 11. Check timing, concurrent changes, and background tasks

### 11.1. Permissions valid at check time may differ at use time

Suppose the service reads `doc-752` with `frozen=false`, allows the update, and then another process freezes the document before the update is written. Without coordination, the operation can run on a state no longer satisfying policy.

Depending on architecture, use conditional updates with record versions, appropriate locks, or re-check relevant facts before writing. A transaction helps only if the isolation level and query pattern actually protect the invariants needed; putting two statements in one transaction does not automatically eliminate all concurrent changes.

If policy and resource data live across multiple systems, define clearly which conditions can be guaranteed atomically, which changes have propagation lag, and how to proceed when sufficiently trustworthy data cannot be fetched. Never promise an old `PERMIT` remains valid indefinitely.

### 11.2. Caches must bind sufficient facts

Caching solely by `subjectId` confuses read with edit permissions, or confuses documents of two organizations. Keys and refresh mechanisms must reflect resource, action, scope, policy version, and attributes capable of flipping the decision.

There is no single cache TTL suitable for every permission. For high-risk operations, design explicit permission-revocation targets and choose mechanisms meeting those targets.

### 11.3. Queues and schedules do not erase permission problems

A report-export request is queued at 09:00 but runs at 10:00. In between, the requester may have left the organization or lost export rights.

The system must define whether tasks run under current permissions or an authorization snapshot captured at intake time. If using time-bounded delegation, record scope and expiration; if using current permissions, the executing worker must re-check using current facts. Never assume “already queued” equals permitted to run forever after.

## 12. Observing decisions and verifying policies

A useful audit record might contain:

```text
requestId     = req-918
subjectId     = u-27
actorId       = reporting-service, if applicable
tenantId      = org-a
resourceType  = document
resourceId    = doc-752
action        = document.update
decision      = DENY
reasonCode    = RESOURCE_FROZEN
policyVersion = document-policy-v3
```

Do not log access tokens, passwords, or entire document contents just to explain permissions. Logs also require access control and appropriate retention policies.

Detailed reasons help operators analyze decisions, though they need not be returned verbatim to clients. A message like “Finance department confidential document exists, but you lack permission” can disclose the very information needing protection. Response contracts should specify when to use permission-denied errors, when to hide object existence, and still preserve internal traces for investigation.

To verify a policy, start from a permitted request and vary one fact at a time:

| Change from valid case | Expected result in the example |
|---|---|
| Change subject to someone else in same org | Update denied if ownership relationship is missing |
| Change resource to document in another org | Denied even if action and role remain unchanged |
| Change action from read to share | Does not inherit read or update permissions |
| Revoke membership while keeping login session | Blocked per designed permission-update mechanism |
| Spoof `ownerId` or `tenantId` in body | Does not alter authoritative facts used to decide |
| Invoke same business logic via consumer or other endpoint | Still subject to corresponding policy |
| Unable to retrieve mandatory permission fact | Unauthorized operation does not run |

These are verification scenarios for learners to apply during implementation. They do not replace defining the business policy: to test accurately, first agree on who can do what, on which resources, and under which conditions.

## 13. Applied exercise

An application has three organizations. Each project belongs to one organization, and each document belongs to one project. Project members can read documents, editors can update content, and only project managers can share documents externally.

Model the following three requests using subject, resource, and action:

1. Lan reads a document in a project where Lan is a member.
2. Lan updates a document of another project within the same organization.
3. A background task exports a document on Lan's behalf after Lan has left the project.

For each request, identify which facts come from authenticated identity, which facts are looked up from the resource, and which facts can change before execution time.

Analysis hints:

- The first request requires membership in the exact project and read permission, not merely comparing organizations.
- The second request requires checking editor permission for the exact project containing the document; sharing an organization is insufficient under the stated policy.
- The third request requires clarifying the task's delegation contract and when permissions are evaluated. The background task's technical privileges do not replace Lan's permissions.

Once the model is clear, express each policy as verifiable conditions and point out where in the service the operation must be blocked if conditions are not met. This ties identity modeling, entitlement lifecycles, auditing, and least privilege into a single concrete access decision.
