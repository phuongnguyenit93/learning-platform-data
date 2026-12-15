# ReBAC and Multi-Tenant

## 1. Why Does ReBAC Need Tenant Boundaries?

In a multi-tenant application, multiple customers share one platform, yet each customer's data and administrative privileges must be constrained by design. A tenant is typically a customer organization, workspace, or unit granted its own operational scope.

ReBAC (Relationship-Based Access Control) decides permissions based on relationships between identities and resources. For example:

~~~text
Lan -> member of team Backend
team Backend -> editor of API Design document
=> Lan has edit permission on the document
~~~

In a single-organization app, this relationship path might suffice to express business rules. In a multi-tenant app, you must also know which organization Backend and the document belong to, which context Lan is acting in, and whether cross-tenant relationship paths are permitted.

A well-typed tuple can still violate tenant boundaries:

~~~text
document:a-api-design#editor@team:b-backend#member
~~~

If the document belongs to tenant A while the team belongs to tenant B, that relationship can open permissions from one organization to another. The engine does not necessarily consider this an error: if the model allows editor to accept team#member, the tuple can still pass schema validation.

This lesson uses a document management system as an example. The goal is building sufficiently fine-grained permissions inside each tenant while ensuring relationships between tenants appear only through designed and approved flows.

## 2. Distinguishing Tenant, Identity, and Access Context

| Component | Meaning | Example |
| --- | --- | --- |
| Tenant | Customer data and administration scope | organization:a |
| Principal | Identity executing the request | user:lan |
| Tenant membership | Which tenants the identity may join | Lan belongs to A and B |
| Active tenant | Tenant selected and verified for the request | Lan is working in A |
| Resource tenant | Tenant owning the resource | API document belongs to A |
| Relation | Concrete relationship leading to permission | Lan is editor via team Backend |
| Platform authority | Platform-level operational permissions | Support task granted a dedicated scope |

One identity can belong to multiple tenants. Thus, “user is logged in” and “user belongs to a tenant” are both insufficient to prove permission on a specific resource.

A tenant also does not necessarily equal an identity provider or email domain. Two customers can share a login provider. One organization can use multiple identity providers. Merging or linking accounts must rely on controlled identity mapping.

If identity sources can issue the same subject ID, the backend must canonicalize identities by issuer and subject or via a unique internal ID. Never use unverified emails as keys to merge users across tenants.

### 2.1. Client-Selected Tenant Is an Input Requiring Verification

A URL like /tenants/a/documents/42 or header X-Tenant-ID can select the operational scope. It does not prove the caller is allowed to act inside that tenant.

The backend must bind this selection to the authenticated identity and current tenant permissions. For workloads or API keys, check the set of tenants the credential is allowed to serve rather than faking a user with membership.

OWASP recommends treating client-sent tenant IDs as selection inputs and verifying permitted scope server-side. [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

### 2.2. Active Tenant Differs from All Tenants with Membership

Lan may be a member of A and B while the current request has workspace B open. If the product specifies each request operates in one tenant at a time, Lan's permissions in A must not automatically apply in B's request.

This context matters for list queries, caches, batch operations, and audits. It also prevents cases where the UI displays B while the backend accidentally applies broader permissions from A.

A multi-tenant aggregation endpoint can exist, yet must be designed explicitly as a different flow specifying per-resource scope and corresponding permissions.

## 3. Three Condition Groups That Must Work Together

For this lesson's single-tenant internal flow, decisions can be expressed as:

~~~text
Permitted to execute operation
    = valid identity and session
      AND verified tenant context
      AND resource belongs to context tenant
      AND valid ReBAC permission exists on the resource
      AND additional operation conditions are met
~~~

These conditions protect different dimensions:

- Tenant scope limits which customer's data the request operates on.
- ReBAC determines specific permissions inside that scope.
- Identity status, session assurance level, and environmental conditions constrain permission usage.

Filtering solely by same tenant can over-privilege every member inside the tenant. Checking only the graph without context lets a multi-tenant user access a legitimate resource inside the wrong request scope.

The rule “every resource in this lesson has exactly one owning tenant” is a business invariant. Data models and write APIs must protect that invariant rather than merely stating it in documentation.

## 4. Choosing How to Organize Authorization Data

### 4.1. One Shared Store for Multiple Tenants

Tenants share one graph or one store. Tenants, teams, and resources have distinct IDs, while boundaries are enforced via the model, relationship data controls, and application layer.

The advantage is ease of expressing global identities or cross-organization sharing within the same authorization domain. The challenge is every write path, query, and admin tool must keep tenant scope intact.

A single relationship-write bug can affect multiple customers if credentials have store-wide write access. Hence, using a shared store must pair with controls on actors, object scope, and writable relations.

### 4.2. Separate Store per Tenant

Each tenant has its own store. The backend routes requests to stores based on a governed mapping.

In OpenFGA, a store holds model versions and tuples; data in other stores does not participate in the same evaluation. [OpenFGA Store Concept](https://openfga.dev/docs/concepts).

Separating stores creates a boundary for authorization data, yet does not complete tenant isolation by itself. If the backend accepts an arbitrary storeId from the client or misconfigures the tenant -> store mapping, it can still check and read the wrong scope.

Separating stores also does not automatically equal separating databases, credentials, or physical infrastructure. Distinguish logical boundaries inside the engine from deployment-level isolation actually provided by the system.

### 4.3. Comparing Options

| Criterion | Shared Store | Per-Tenant Store |
| --- | --- | --- |
| Cross-tenant permissions | Can be modeled in the same graph if designed | Requires external bridges or coordination |
| Model management | Easy to share one model across tenants | Must track model rollouts across many stores |
| Routing errors | Must preserve exact object and tenant scope | Must preserve exact tenant-to-store mapping |
| Relationship write errors | Risk of creating invalid cross-tenant edges | Still risk of writing to wrong store with broad credentials |
| Operations | Fewer stores but graph has broader blast radius | More provisioning and monitoring units |
| Auditing | Needs accurate tenant filtering in shared data | Still needs to link tenant, store, and actor |

No single option fits every system. Choose based on sharing requirements, isolation level, operational scale, and admin service privilege scope.

## 5. Illustrative Model for Intra-Tenant Access

The example below uses OpenFGA DSL syntax. Relations were designed for this lesson; the model does not replace checking data invariants in the write layer.

~~~text
model
  schema 1.1

type user

type organization
  relations
    define member: [user]
    define admin: [user]
    define participant: member or admin

type team
  relations
    define organization: [organization]
    define assigned_member: [user]
    define org_participant: participant from organization
    define member: assigned_member and org_participant

type document
  relations
    define organization: [organization]
    define owner: [user]
    define editor: [user, team#member] or owner
    define viewer: [user, team#member] or editor
    define org_participant: participant from organization
    define can_view: viewer and org_participant
    define can_edit: editor and org_participant
    define can_share: owner and org_participant
~~~

Reading the model layer by layer:

1. An organization participant is a member or admin of that organization.
2. An effective team member must be both assigned_member and a participant of the organization tied to the team.
3. Viewer, editor, and owner define permission paths on the document.
4. can_view, can_edit, and can_share also require the user to be a participant of the organization tied to the document.

An organization admin counts as a participant, yet does not automatically get viewer on all documents. If business rules give admins permission to read or govern all documents, add that to the model explicitly.

A document owner has editor and viewer under the example's rules. However, an owner who leaves the organization will lose can_* permissions once no longer org_participant.

### 5.1. Invariants the Model Does Not Guarantee Automatically

Enforce at least the following conditions in data and write flows:

~~~text
Each team belongs to exactly one organization.
Each document belongs to exactly one organization.
A team shared on an internal document must belong to the same organization as the document.
Subjects granted relationships must meet organizational rules.
No uncontrolled write path bypasses these conditions.
~~~

Declaring organization: [organization] allows only the corresponding object type. It does not enforce a limit of “exactly one” organization tuple per object.

If a document is mistakenly attached to both organizations A and B, the org_participant set can expand across both. Controlling parent organization cardinality is therefore part of protecting tenant boundaries.

### 5.2. Initial Valid Data

~~~text
organization:a#member@user:lan
organization:b#member@user:lan
organization:a#admin@user:minh
organization:b#member@user:bao

team:a-backend#organization@organization:a
team:a-backend#assigned_member@user:lan

team:b-backend#organization@organization:b
team:b-backend#assigned_member@user:bao

document:a-api-design#organization@organization:a
document:a-api-design#owner@user:minh
document:a-api-design#editor@team:a-backend#member
~~~

The object#relation@subject form is readable notation for tuples. IDs with prefixes a or b are illustrative only; the engine does not interpret them as tenants on its own.

~~~mermaid
flowchart LR
    L["Lan"] -->|"member"| OA["organization A"]
    L -->|"member"| OB["organization B"]
    L -->|"assigned_member"| TA["team Backend A"]
    TA -->|"organization"| OA
    TA -->|"member granted editor"| D["API Document A"]
    D -->|"organization"| OA
    M["Minh"] -->|"owner"| D
    B["Bảo"] -->|"member"| OB
    B -->|"assigned_member"| TB["team Backend B"]
    TB -->|"organization"| OB
~~~

### 5.3. Results According to the Graph

| Question | Result |
| --- | --- |
| Is Lan a member of team Backend A? | Yes |
| Does Lan have can_edit on API Document A? | Yes |
| Does Lan have can_share on API Document A? | No |
| Does Bảo have can_view on API Document A? | No |
| Does Minh have can_share on API Document A? | Yes |
| Can Bảo read all B documents just for being a member of B? | Not derived by the model |

Lan receives document A permissions from the graph because Lan has a path via team Backend A and is a participant of A. Bảo has no valid path to document A.

These results are only part of the enforcement decision. The model does not yet use the request's active tenant. If Lan is acting in context B, the enforcement layer of the internal flow still must block access to document A per the chosen contract.

## 6. Why Checking Tenant Membership Still Is Not Enough

### 6.1. One Person Can Belong to Multiple Tenants

Suppose Hà is a member of both A and B, yet is assigned_member only of team Backend B. Hà has not been shared directly or indirectly on API Document A.

~~~text
organization:a#member@user:ha
organization:b#member@user:ha
team:b-backend#assigned_member@user:ha
~~~

With the valid initial data, Hà does not have can_view on API Document A.

Now a buggy write path adds:

~~~text
document:a-api-design#editor@team:b-backend#member
~~~

Hà is an effective member of Backend B and simultaneously a participant of A. Both the editor and org_participant conditions on document A can evaluate true. Thus, Hà's can_edit can become true even though the shared team belongs to the wrong tenant under internal rules.

This is a key counterexample: intersecting “has document permission” with “is a member of the document's tenant” does not prove every edge along the permission path resides within that tenant.

### 6.2. Protecting Relationship Structure

For internal sharing flows, the API must check that the receiving team's organization equals the document's organization before writing the tuple.

Similarly, document -> folder, folder -> workspace, or team -> team relationships can carry permissions across multiple hops. Specify which edge types must stay same-tenant and which are permitted to cross tenants.

Checking only at the endpoint makes structural relationship bugs harder to catch for a multi-tenant user than in tests that use one separate user per tenant.

The model is only part of the constraint. Controlling every write path, validating existing data, and testing multi-membership cases are essential to preserve the intended structure.

## 7. Binding Request Context to Resource Permissions

### 7.1. Access Flow Within One Tenant

For an internal endpoint, a reference flow is:

~~~text
readDocument(session, selectedTenantId, documentId):
    principal = authenticateAndResolveIdentity(session)
    require principal is active

    context = resolveAndValidateTenantContext(
        principal, selectedTenantId
    )

    document = repository.findMetadata(
        tenantId = context.tenantId,
        documentId = documentId
    )
    require document exists in that scope

    decision = authorization.check(
        user = principal.id,
        relation = "can_view",
        object = canonicalDocumentObject(document),
        store = trustedStoreMapping(context.tenantId),
        model = configuredModelForStore()
    )
    require decision is a valid ALLOWED result

    return repository.readWithinValidatedScope(document)
~~~

This is design pseudocode, not a specific API or SDK. The flow intentionally searches for the resource under the verified tenant, constructs the authorization object from server-side data, and selects the store via a trusted mapping.

Never check permission on a client-supplied object and then read data from another object. If the resource can change tenant or state while the request runs, use consistency mechanisms, version checks, or appropriate re-evaluation.

### 7.2. Choosing Context Protection in Application vs. Model

Context conditions can live in the engine or as constraints in middleware and the business layer, provided every access path passes through that mechanism.

OpenFGA provides guidance for cases where users belong to multiple organizations and permissions also depend on the logged-in organization. The guide distinguishes permissions in the resource-owning organization from permissions in the shared-to organization. [Authorization Through Organization Context](https://openfga.dev/docs/modeling/organization-context-authorization).

If using contextual tuples or context data, the backend must build them from verified context. Letting clients self-submit a tuple saying “currently in A” without verification only shifts the tenant-selection flaw into engine inputs.

Context-based access permissions must also be reflected in caches. An Allow outcome for Lan in context A must not be reused automatically for a request in B.

## 8. Controlling Relationship Writes

### 8.1. Tuple-Write Privilege Differs from Tenant Admin Permission

A service credential might hold capability to write tuples across the entire store. That does not mean an admin of A can use that credential to modify any object in the store.

The backend must separate the service's technical capability from the requester's business scope. Each operation must verify actor, tenant, resource, modifiable relation, and receiving subject.

For example, when Minh shares API Document A with Backend A:

1. Authenticate Minh and verify context A.
2. Load document and team metadata from authoritative sources.
3. Verify both document and team belong to A per internal sharing flow.
4. Verify Minh has can_share on that exact document.
5. Verify the granted permission type lies within Minh's delegated scope.
6. Write the change and audit log through a controlled mechanism.

Never accept free-form relations from the client and write them verbatim. An “add viewer” endpoint must not allow changing the relation field to owner or organization.

Administering tenant A also does not automatically grant permission to administer the store-wide model. Changing a shared model can alter permissions of every tenant, so it belongs to a different operational scope.

### 8.2. Enforcing Same-Tenant Constraints at the Data Source

If relationships are managed in a business database and then synchronized to the graph, database constraints can enforce several invariants.

The conceptual SQL schema below illustrates internal sharing between documents and teams in the same tenant:

~~~sql
CREATE TABLE team (
    tenant_id VARCHAR(100) NOT NULL,
    team_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (tenant_id, team_id)
);

CREATE TABLE document (
    tenant_id VARCHAR(100) NOT NULL,
    document_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (tenant_id, document_id)
);

CREATE TABLE document_team_editor (
    tenant_id VARCHAR(100) NOT NULL,
    document_id VARCHAR(100) NOT NULL,
    team_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (tenant_id, document_id, team_id),
    FOREIGN KEY (tenant_id, document_id)
        REFERENCES document (tenant_id, document_id),
    FOREIGN KEY (tenant_id, team_id)
        REFERENCES team (tenant_id, team_id)
);
~~~

The same tenant_id participates in both foreign keys. Consequently, a sharing row cannot link a document in A with a team existing only in B.

This is an example for a relational data source, not OpenFGA's tuple storage schema. It does not protect the graph if another API allows writing invalid relationships directly.

This constraint also does not check whether the caller has sharing permission. The backend still must check actor and action. Foreign keys protect link integrity; they do not replace authorization.

### 8.3. Synchronization and Reconciliation

If the authoritative source commits a transaction and the graph updates asynchronously, tie changes to a version or stable event identifier.

Events may carry owning tenant, canonical object, relationship change, and source version. The synchronizer must verify the origin and authorized scope rather than trusting an arbitrary tenant_id inside a payload.

Late-arriving stale events must not restore a revoked permission. Retry and idempotency mechanisms must preserve ordering or reconcile against latest state per design.

Reconciliation should detect anomalies such as:

- Documents or teams with no organization, or multiple organizations.
- Internal sharing relationships pointing to another tenant's team.
- Objects no longer existing in the authoritative source while retaining permissions.
- Tuples in the graph lacking valid provenance.
- Models or stores mismatching managed tenant configuration.

Detecting mismatches does not mean blindly deleting every unusual record. Handling flows must distinguish bugs from intentionally designed cross-tenant shares while avoiding overwriting newer changes with stale snapshots.

## 9. Intentional Cross-Tenant Sharing

### 9.1. Cross-Tenant Access Is Not Always a Bug

Company A may invite partner B to view a project. This is a legitimate requirement if the product supports cross-organization collaboration.

What must remain clear is distinguishing an intentionally granted sharing relationship from a bad edge in an internal flow. Never fix collaboration needs by dropping all tenant checks.

A cross-tenant grant should specify:

~~~text
Resource-owning tenant: A
Resource: specific project or document
Recipient: a chosen user or member set of B
Actions: view, comment, or edit within scope
Administrative rights: yes or no, with concrete definition
Duration and revocation conditions: per sharing contract
Grantor and basis: recorded
~~~

The document still belongs to A. Sharing with B does not transfer ownership, grant resource deletion, or let B's admin edit A's memberships.

### 9.2. Sharing with Individuals vs. an Entire Organization

Sharing directly with user Hà creates permissions bound to the chosen identity. Sharing with organization B#participant can open permissions to everyone currently counted as a participant of B, depending on the model.

If B adds members, new people can automatically gain access via that userset grant. That is a decision delegating member governance to B, not merely a way to reduce tuple counts.

A dedicated partner group or guest identity on the resource owner's side can restrict scope. Each approach must define membership source, guest administration, and when changes take effect.

Never casually add guests to A's regular member relation just to pass the org_participant condition. If other resources grant permissions to all members of A, that operation can open permissions beyond the sharing goal.

### 9.3. Resource Owner Context vs. Recipient Context

In collaboration flows, the recipient's active tenant might be B while the resource tenant is A. Thus, the internal endpoint's “both tenants must match” check does not apply verbatim.

An explicitly designed check path is required:

~~~text
User is acting in B
    AND has appropriate membership or authority representing B
    AND A granted access to the chosen user or group in B
    AND grant remains valid for the exact resource and action
    AND A's enforcement conditions are satisfied
~~~

The model in section 5 serves internal access and does not yet implement this flow. To support B2B collaboration, add corresponding relations, conditions, or delegation workflows, and update tests.

At the data layer, use a controlled shared-read path for the exact granted object. Never turn every query into a tenant-unscoped query just because some resources are shared.

### 9.4. Sharing Differs from Platform Support Privileges

SaaS provider support staff may need to view a tenant's data to troubleshoot an incident. This is a different privilege class from customer membership.

Support workflows should explicitly record the real actor, granted tenant, action set, duration, and authorization basis under operational policy. Never use a platformAdmin flag to bypass all boundaries across every endpoint.

If a service acts on behalf of a user, keep both service identity and represented user in the audit trail. Service credentials able to read the graph do not become proof that the end user has permission to read the document.

## 10. Ownership in Multi-Tenant Environments

### 10.1. Object Owner and Owning Tenant

Owner is a permission relationship on a resource. Owning tenant is a data scope. The two values are not identical.

In the example, Minh is owner of a document in A. If Minh's account also belongs to B, that does not make the document appear in B or let B's admin manage the document.

Transferring owner from Minh to Lan within A can be a resource administration operation. Moving a document from A to B is a data-boundary migration requiring examination of many more relationships.

### 10.2. Moving a Resource to Another Tenant

Keeping the same ID and changing only one organization tuple can leave behind:

- Team editors from the old tenant.
- Parent folders or projects belonging to the old tenant.
- Owners no longer eligible in the new tenant.
- Old sharing links and file access paths.
- Caches, search indexes, or audit data still tagged with the old tenant.

A tenant-transfer workflow must determine which relationships are kept, migrated, or revoked, along with the update order for data and graph.

Without cross-system transactions, a temporary unservable state, versioned migration, or consistency-confirming workflow may be needed. Never claim migration finished solely because one database write succeeded.

Migration also requires explicit permissions in both source and target scopes under product policy. A document owner does not necessarily have permission to export data to another customer.

## 11. Caching, Consistency, and Revoking Tenant Membership

### 11.1. Caches Must Reflect Decision Scope

An illustrative cache key for authorization results might include:

~~~text
store_id
+ authorization_model_id
+ principal_id
+ active_tenant_context
+ resource_identity
+ relation_or_action
+ relevant_authorization_state
~~~

This is a conceptual structure. Systems using conditions, contextual tuples, or session assurance levels must also include corresponding inputs.

Adding only tenant to the key is insufficient if resource ID or principal ID is canonicalized incorrectly. Conversely, globally unique resource IDs do not make active tenant redundant if decisions depend on context.

Data caches must still be guarded before returning results. An object already present in cache does not permit skipping the current request's permission check.

### 11.2. Revoking Organization Membership

In the section 5 model, deleting Lan's membership in A removes org_participant in A if Lan has no other participant path, such as admin of A.

Even if an old editor tuple remains, can_edit and can_view will not derive for Lan through the org_participant condition when evaluated on new data.

This is a helpful property of an eligibility layer, yet data freshness still must be handled:

~~~text
Identity source removed membership
    -> has the graph received the change yet?
    -> is the query reading a stale cache?
    -> is the application holding a stale Allow result?
    -> do long-running tasks re-evaluate permissions?
~~~

In OpenFGA, HIGHER_CONSISTENCY bypasses the engine's cache to query the database; this option does not populate a relationship not yet synced to the database. [Query Consistency Modes](https://openfga.dev/docs/interacting/consistency).

Revocation commitments must account for the entire data pipeline, caches, and enforcement points, not just one parameter on a Check call.

### 11.3. Sessions, Background Jobs, and Events

A direct request, an export job running minutes later, and a webhook do not necessarily have the same context readily available.

For tenant-scoped tasks, messages must carry or reference producer-verified scope, actor, object, and appropriate action. Consumers must verify trusted message channels, reconstruct context, and evaluate active permissions per the operation's requirements.

Never fall back to a default tenant when context is missing. A job allowed to run platform-wide must be identified as a platform-scoped task with its own permissions and logic.

When one job serves multiple tenants, preserve scope per unit of work. Never leave the previous tenant's context in a global variable, thread local, connection, or cache to be picked up by the next tenant.

## 12. Protecting Read Paths Beyond Primary Endpoints

### 12.1. List Queries and Search

A document-open endpoint checking can_view does not guarantee search or document-list endpoints uphold tenant scope.

Apply scope per verified context and appropriate object permissions. Never load all documents from a shared graph or database and hide them only in the UI.

Details like titles, result counts, author names, and snippets can also require restriction. Hiding the main body is insufficient if metadata from another tenant still appears.

When using a graph query to list authorized objects, preserve the exact store, context, and object mapping to business data. Never take a permission list computed without active tenant and use it for a single-tenant endpoint.

### 12.2. Files and Download URLs

A document may reference files in object storage. A PDP permitting document reads does not mean every related file download path is protected.

The backend must verify the file belongs to the exact document and tenant, then check the action before downloading or creating access URLs. Paths containing a tenant prefix are merely naming conventions if the access mechanism does not enforce that scope.

Time-bounded download URLs also create a permission usage window. When a user's membership is revoked, URL revocability depends on storage mechanics and URL issuance, not automatically solved by deleting tuples in the graph.

### 12.3. Same Scope from Check to Use

A common integration bug checks permissions on document A while the repository or storage layer reads an object chosen from another parameter.

Bind the check outcome to the canonical object retrieved from a trusted source. When resource tenant, ownership, or parent changes between check time and use time, handle it per the system's consistency mechanism.

Data-filtering layers, database constraints, and graph authorization support different aspects. Never assume one protective layer hides identifier mismatches in another layer.

## 13. Auditing and Investigating Tenant Isolation Incidents

A decision record should allow distinguishing the request's tenant, the resource-owning tenant, and the store actually queried.

Illustrative audit schema proposed by the lesson:

~~~json
{
  "decision_id": "decision-705",
  "actor_id": "user:lan",
  "acting_service": "document-api",
  "active_tenant": "a",
  "resource_tenant": "a",
  "resource": "document:a-api-design",
  "requested_relation": "can_view",
  "authorization_store": "shared-production-store",
  "authorization_model": "model-release-17",
  "access_path": "INTERNAL_TENANT",
  "decision": "ALLOWED",
  "enforcement_outcome": "DOCUMENT_RETURNED"
}
~~~

Values are illustrative only. Store ID and model ID in real implementations must come from actual configuration and evaluation, never filled with a latest label after the request completes.

For cross-tenant sharing flows, add grant ID or reference information pointing to the sharing basis. Do not treat every case where active_tenant differs from resource_tenant as a violation if the system permitted a specific collaboration flow.

Relationship-write events should state actor, tenant, source and target objects, relation, change origin, and write result. If the sync pipeline has lag, distinguish authoritative-source commit from graph application.

Centralized audit data may contain information across many tenants. Log read access must also be scoped: admin A does not automatically view B's logs, while platform auditors need their own appropriate permission.

During investigations, check all of these possibilities:

- Request selected the wrong tenant or store.
- Graph has an out-of-scope sharing edge.
- User holds multiple memberships masking the bug.
- PDP evaluated correctly while repository read the wrong object.
- Cache held data or decisions from a prior context.
- Valid B2B sharing was misclassified as a bug.
- Membership was revoked at source but had not taken effect on the execution path.

Never put tokens, credentials, or full customer content into audits just for extra context. Keep necessary identifiers and evidence within controlled access scope.

## 14. Essential Test Matrix

The tests below are suggestions for this lesson's design, not results from running a concrete system. Both model, relationship data, and enforcement integration tests are needed.

| Scenario | Assertion |
| --- | --- |
| Lan has permission on A document, request in A | Gets can_view and reads exact document |
| Lan has permission in A while internal request is in B | Request does not use A permissions to cross B scope |
| Bảo belongs only to B and only team B | Cannot read document A |
| Two tenants share the same local document ID | Mapping and queries never confuse objects |
| User has memberships A and B, permissions only in B | Does not automatically have permissions on A resources |
| Attempt internal share of A document with B team | API rejects before writing relationship |
| Inject bad edge into test data | Detect which model might Allow and test extra safeguards |
| One document has two organizations | Blocked on write path or detected by data validation |
| Only org membership, no document permission | Cannot read all documents in the organization |
| Owner leaves organization and has no other participant path | can_* permissions do not continue through participant check |
| Admin A calls admin API for B object | Cannot use A admin rights in B scope |
| Client chooses different storeId or modelId | Backend uses controlled mapping and configuration |
| Cache Allow created in context A | Never wrongly reused for context B |
| B2B share grants viewer only | Does not gain editor, can_share, or ownership transfer |
| B2B grant expires | Corresponding share path stops granting per freshness commitment |
| Engine times out or evaluation errors | Does not execute operation without a valid allow result |
| Job runs after actor loses permissions | Handled per task re-evaluation rules |
| Resource moves from A to B | Does not keep old grants violating target policy |

Multi-tenant user cases are mandatory for products supporting multiple memberships. Testing only user A separately and user B separately allows an intersection with tenant membership to hide a bad edge instead of proving full graph isolation.

Testing the graph directly can show that a bad relationship still produces Allow. When a design relies partly on authoritative-source validation, test that exact validation mechanism and ensure no other write path bypasses it.

Beyond authorization decisions, test actual returned content, object storage, list endpoints, search results, and audits. One accurate Check call does not prove the entire request used the right resource.

## 15. Mental Traps Leading to Cross-Tenant Access

| Flawed Reasoning | Problem | What to Verify |
| --- | --- | --- |
| Tenant ID on every object means isolation | IDs do not constrain relationship paths automatically | Graph structure, write paths, and enforcement points |
| User is member of A so reads all A data | Membership is only an eligibility condition | Per-object and per-action permissions |
| Intersecting with member A means every edge belongs to A | Multi-tenant users can traverse bad edges | Tenant of teams, parents, and resources on related edges |
| Separate stores mean no tenant checks needed | Backend can still route mistakenly | Trusted mappings and credential scopes |
| Being owner allows moving resource to another tenant | Object ownership does not equal customer data migration permission | Source permissions, target permissions, and migration policy |
| Having B2B sharing means dropping tenant filters everywhere | Expands scope beyond granted resources | Explicit sharing flow for exact objects |
| Editing graph alone suffices on revocation | Caches, sessions, and jobs can hold stale state | Freshness across the entire execution path |

## 16. Applied Exercises

### Scenario 1: Bad Edge with Valid Membership

Hà is a participant of A and B, and a member of team Backend B. A sync bug writes team Backend B as editor of document A.

Using the section 5 model, point out why org_participant A is insufficient to block Hà's permission. Identify the write path needing tenant constraints and how to detect existing bad graph data.

### Scenario 2: Context Switching When User Belongs to Multiple Organizations

Lan has edit permission on document A yet currently has workspace B open. An internal request submits A's document ID.

Identify blocking points in tenant context, repository lookup, and authorization context. Then analyze the case where a dedicated B2B collaboration endpoint exists: which conditions must change and which must remain?

### Scenario 3: Right Store, Wrong Database Query

The backend selects A's store properly and receives Allow for a document in A. The repository queries solely by local document ID, which can collide between A and B.

Explain why an accurate authorization outcome can still lead to returning wrong data. Propose how to bind the checked identifier to the query and actual file used.

### Scenario 4: Partner Revocation

A shared viewer with a partner group from B. A wants to stop sharing immediately once the contract ends.

List the relevant facts and states: grant, group membership, graph projection, decision caches, issued download URLs, and running export tasks. Determine at which point the system can confirm revocation according to its commitments.

ReBAC flexibly expresses permissions by resource relationships. In multi-tenant systems, that flexibility must pair with clear data boundaries: identifying the right tenant, maintaining sound graph structure, and enforcing decisions on the exact object checked.
