# When Token Roles Are Not Enough for Fine-Grained Authorization

## Objectives and Context

Roles in an access token help an API know that the caller holds a certain group of responsibilities, such as `invoice-viewer` or `invoice-approver`. However, the `invoice-approver` role cannot yet answer whether this person is allowed to approve **the specific invoice being requested**. The invoice might belong to another tenant, exceed the approval limit, have been created by the caller themselves, or already be cancelled.

This lesson opens the Keycloak Authorization Services chapter with a design question: when can roles be used as the primary condition, when is it necessary to combine resources, actions, and context, and where do Authorization Services fit into the system?

After this lesson, learners can:

- Recognize the limitations of pure role checks in an API.
- Write authorization requirements in terms of subject, action, resource, and condition.
- Distinguish between role, scope, policy, and permission in an authorization model.
- Choose between business-logic checks in the API, using Keycloak Authorization Services, or coordinating both.
- Identify data sources and enforcement points so that authorization decisions take real effect.

The examples use language- and framework-agnostic APIs, suitable for centralized identity management, multi-tenant services, and operating Keycloak systems.

## 1. What Do Roles Solve Well?

A role represents a responsibility or permission group defined by the organization. In a small system, some actions genuinely only need to distinguish stable groups:

| Role | General permission in the illustrative application |
|---|---|
| `announcement-reader` | Read general internal announcements |
| `announcement-editor` | Author general announcements |
| `invoice-viewer` | Potentially participate in invoice viewing functionality |
| `invoice-approver` | Potentially participate in the approval workflow |

If everyone with `announcement-reader` is allowed to read the same set of announcements and there are no additional resource boundaries, a role can be a sufficiently simple authorization input. The API must still validate the token and enforce the policy on every request.

Roles are also useful when the system becomes more complex: they can serve as the first condition, determining whether the caller is even eligible for the approval action. The problem arises when the API generalizes that condition into permission over every object.

Example of an overly broad condition:

```text
if token has role "invoice-approver":
    approve(invoiceIdFromRequest)
```

This snippet ignores the relationship between the caller and the invoice. Swapping `invoiceIdFromRequest` can allow the same token to act on objects the user is not permitted to access.

A role should be expressed as **a general capability within a defined permission domain**. Whether a specific operation is permitted still depends on the application's model.

## 2. Example: Two People with the Same Role Must Receive Different Decisions

Suppose the system has the following data:

| Attribute | Lan | Minh |
|---|---|---|
| Role | `invoice-approver` | `invoice-approver` |
| Managed tenant | `tenant-a` | `tenant-a` |
| Approval limit | 50 million VND | 200 million VND |
| User identifier | `user-lan` | `user-minh` |

Invoice `INV-7001` has:

```json
{
  "id": "INV-7001",
  "tenant_id": "tenant-a",
  "created_by": "user-lan",
  "amount_vnd": 120000000,
  "status": "submitted",
  "version": 8
}
```

Hypothetical business policy:

```text
An invoice may be approved when all of the following hold:
- The caller has the invoice-approver role.
- The caller has approval rights in the invoice's tenant.
- The caller is not the creator of the invoice.
- The caller's approval limit is greater than or equal to the invoice amount.
- The invoice is currently in the submitted status.
```

Expected outcomes:

- Lan is denied because she is both the creator and has an insufficient limit.
- Minh can be permitted because he satisfies the conditions in the example.
- Someone with the same role who only belongs to `tenant-b` is denied.
- Minh is also denied if the invoice has transitioned to `cancelled`.

The exact same role appears in both the permitted and denied cases. Therefore, the role is a necessary condition of this policy, but not a sufficient one.

## 3. Signs That Roles in the Token Lack Information

### 3.1. Permissions Depend on a Specific Object

Requirements such as "may edit documents they own", "may view orders of the current tenant", or "may only read assigned records" all contain a relationship to a specific object.

Checking access to the `/invoices` feature does not replace checking permissions on `INV-7001`. Hard-to-guess IDs are not an authorization mechanism either. Users can obtain IDs from logs, URLs, shared links, or other APIs.

### 3.2. Permissions Depend on the Action

Permission to read an invoice differs from permission to edit, approve, cancel, or bulk-export. An overly broad `invoice-user` role can erase that distinction.

Splitting actions into `view`, `edit`, `approve`, `cancel`, and `export` makes policies clearer to write. You should not merely map HTTP methods to permissions while ignoring business semantics: a `POST` could be creating a record, submitting for approval, or restoring data, each with very different conditions.

### 3.3. Permissions Depend on Attributes and Relationships

Tenant, department, sensitivity level, monetary limit, and creator–approver relationship can all change the outcome. Roles do not contain all of those values and relationships.

ABAC evaluates attributes of the subject, object, action, and possibly the environment against policies; this is the approach described in [NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final). In the invoice example, the role can still be an attribute of the subject combined with tenant, limit, and resource status.

For requirements involving document sharing by project group or manager–employee relationships, a relationship-based model can also be useful. That does not mean Keycloak inherently has a complete business relationship graph; the relationship source and integration mechanism must be designed.

### 3.4. Permissions Depend on Time and Current State

An already-issued access token does not automatically update its contents whenever an invoice's status or a task assignment changes. If the API only verifies the signature and reads roles from the token, it does not yet know that the invoice was just cancelled or that access in a project was just revoked.

Shortening token lifetimes can reduce part of the identity information staleness, but it does not replace checking the current business state. Re-logging in also does not guarantee by itself that the API enforces the "do not approve invoices you created" condition.

### 3.5. The Number of Roles Starts Growing with the Data

A design smell worth revisiting is roles such as:

```text
invoice-approver-tenant-a-under-50m
invoice-approver-tenant-a-under-200m
invoice-approver-tenant-b-under-50m
invoice-approver-project-117
invoice-approver-project-118
```

Not every role containing a tenant name is wrong. However, when every new resource, limit, or status requires a new role, the organization will have to manage a permission catalog that changes alongside business data. Revoking, reviewing, and explaining permissions become much harder.

Composite roles can group roles for convenient assignment, but they cannot automatically compute ownership relationships or invoice status. Adding groups does not solve the problem either if the application still ignores the target resource.

## 4. Writing Decisions Using Four Information Groups

Instead of starting with a new list of roles, write the authorization requirement in the form:

```text
Which Subject performs which Action on which Resource under what Context?
```

| Group | Example in this lesson | Recommended data source |
|---|---|---|
| Subject | Issuer, subject ID, role, tenant membership, limit | Verified token and governed identity/permission source |
| Action | `invoice:approve` | Determined by the API from the operation being executed |
| Resource | `INV-7001`, tenant A, 120 million, created by Lan | Authoritative business data store |
| Context | Timestamp, invoice version, required authentication level | Server clock, transaction state, and verified context |

The API should not take the amount, tenant, or creator sent by the caller and treat it as the truth of the stored invoice. Even if the body is `{"tenant_id":"tenant-a","amount_vnd":1000}`, the server still needs to read the current data of `INV-7001` to evaluate the approval operation.

Similarly, `X-User-Role: invoice-approver` does not replace a role obtained from a verified source. Even signed claims need their provenance examined: can the user self-edit the source attribute, which mapper issues the claim, and is the claim appropriate for the receiving audience?

A conceptual model for the example:

```text
permit = hasRole(subject, "invoice-approver")
         AND mayApproveInTenant(subject, invoice.tenantId)
         AND subject.id != invoice.createdBy
         AND subject.approvalLimit >= invoice.amount
         AND invoice.status == "submitted"
```

This is a policy specification, not syntax entered directly into Keycloak. How each condition is expressed—whether through built-in policies, API logic, or an integration component—depends on the deployment's capabilities and data sources.

## 5. What Do Authorization Services Add to Keycloak?

Keycloak Authorization Services allow you to model resources, scopes, policies, and permissions, combining authorization mechanisms. The core components include:

| Concept | Meaning in the invoice model |
|---|---|
| Resource server | `invoice-api`, the service that owns and protects the resources |
| Resource | An invoice type or an instance such as `INV-1042` |
| Authorization scope | An action such as `view` or `approve` |
| Policy | A condition to be evaluated, e.g., requiring the approval role |
| Permission | Links protected resources/scopes with the applicable policies |

Keycloak can issue a token containing evaluated permissions, called a Requesting Party Token (RPT). The application must enforce the corresponding permissions at the resource server. See [Authorization Services Guide](https://www.keycloak.org/docs/latest/authorization_services/).

Authorization Services should not be understood as a switch that automatically turns every existing access token into row-level permissions. You must determine which resources are modeled, what information policies receive, and how the API checks the result.

It is also necessary to distinguish two uses of the word "scope":

- In OAuth/OIDC flows, scopes like `openid` are part of the protocol request.
- In the Authorization Services model of this example, `approve` represents an action on a protected resource.

Do not infer that a token having the string `approve` in any claim permits approving every invoice. The meaning of a permission must be bound to a specific resource server, resource, and verification contract.

## 6. Decision and Enforcement Are Two Separate Responsibilities

An architecture can separate the policy administration point, the policy decision point, and the policy enforcement point. In the example below, Keycloak participates in policy evaluation, while the API protects the business operation.

```mermaid
flowchart LR
    U[User] -->|Approval request and token| API[Invoice API: enforcement point]
    API -->|Read invoice and current version| DB[(Business data store)]
    API -->|Evaluation request per designed integration| PDP[Keycloak Authorization Services]
    PAP[Manage resources, scopes, policies, and permissions] --> PDP
    PDP -->|Permission result| API
    API -->|Update only when permission and conditions remain valid| DB
    API --> AUDIT[Audit decision and operation]
```

The diagram represents an architectural model; it does not prescribe that every request must call Keycloak directly. A system may use RPTs, on-demand evaluation, or caching within permitted bounds. Regardless of the choice, the API must still ensure permissions are applied for the exact subject, action, tenant, and resource.

Common roles:

- **PAP**: where the model and policies are administered.
- **PDP**: where policies are evaluated and decisions are made.
- **PEP**: where actual operations are blocked or allowed.
- **PIP**: source of information supporting evaluation.

The enforcement point must sit where it can block resource access. If the frontend merely hides the Approve button while the API performs no check, users can still call it directly. If the gateway only checks the role without knowing which tenant the invoice belongs to, the API owning the invoice still needs object-level permission checks. This division of responsibilities aligns with [OWASP Authorization Patterns](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Patterns_Cheat_Sheet.html).

Keycloak does not automatically read every business table in the application's database. If a policy needs limits or status, the architecture must choose the authoritative source, how data is fed into evaluation, and staleness bounds. For transactional invariants, checking directly in the API may still be necessary even when using a centralized PDP.

## 7. Do Not Turn Multiple Mandatory Conditions into Alternatives

A dangerous mistake is configuring "has approver role" and "correct tenant" as two branches where satisfying just one branch grants access. When that happens, someone with the approver role in tenant A can cross the boundary into tenant B.

If the business requires all conditions simultaneously, the expression must preserve the AND semantics. In Keycloak's aggregated policy, the `Unanimous` strategy requires all policies to return a positive result; `Affirmative` requires only one positive result; `Consensus` relies on positive results outnumbering negative ones. See the [decision strategy section for aggregated policy](https://www.keycloak.org/docs/latest/authorization_services/index.html#_policy_aggregated).

Do not apply strategy names mechanically. Negated policies, other permissions covering the same resource, and combinations across layers can all affect the final decision. You must test denied cases, especially cases that satisfy only part of the conditions.

Example matrix to uphold:

| Has role | Correct tenant | Not creator | Sufficient limit | Status submitted | Decision |
|---|---|---|---|---|---|
| Yes | Yes | Yes | Yes | Yes | May permit |
| Yes | No | Yes | Yes | Yes | Deny |
| Yes | Yes | No | Yes | Yes | Deny |
| Yes | Yes | Yes | No | Yes | Deny |
| Yes | Yes | Yes | Yes | No | Deny |
| No | Yes | Yes | Yes | Yes | Deny |

"May permit" still assumes a valid token and that general API conditions are met. This table does not grant permission to a forged token just because the business data appears to match.

## 8. Keep Permission Checks Consistent with Data Changes

Suppose Minh is permitted to approve when the invoice has an amount of 120 million and version 8. Before the update command runs, another process modifies the amount to 300 million. If the system still uses the old decision, the approval limit has been exceeded.

This is the gap between the time of check and the time of use (TOCTOU). Risk can be reduced through transactions, locking, or version checks, depending on the data store and operation type.

Illustrative pseudocode:

```text
identity = verifyTokenAndResolvePrincipal(request.accessToken)
action = "invoice:approve"
invoice = repository.loadCurrentInvoice(request.invoiceId)

facts = buildTrustedAuthorizationFacts(identity, invoice, action)
decision = authorization.evaluate(facts)

if decision does not permit this exact subject, action and invoice:
    deny

updated = repository.approveIfUnchanged(
    invoiceId = invoice.id,
    expectedVersion = invoice.version,
    expectedStatus = "submitted",
    approvedBy = identity.subject
)

if not updated:
    rejectAndRequireFreshEvaluation()
```

`authorization.evaluate` is a conceptual application interface, not a built-in Keycloak API name. `approveIfUnchanged` must be executed atomically by the storage mechanism; checking the version with a read followed by an unconditional write will not achieve this goal.

If other critical conditions can also change, such as limits or assignment status, the design must define the consistency level and acceptable lag for them. A cached decision should not live longer than the permission revocation window required by the product.

## 9. When Should Which Solution Be Used?

| System characteristic | Reasonable design direction to consider |
|---|---|
| Few features, each role accesses the same stable dataset | RBAC in the API with a clear role contract |
| Permissions depend on owner and state, single service owns the data | Roles combined with business checks in the service |
| Multiple services need shared policies and permission administration | Evaluate Authorization Services with a PEP mechanism in each service |
| Resource sharing, multiple scopes and permissions needing centralized management | Resource/scope/policy/permission model may be suitable |
| Very large or rapidly changing data relationships | Evaluate the resource model, attribute sources, performance, and permission query approach before putting every object into Keycloak |

Using Authorization Services has costs: resource design, lifecycle synchronization, policy operations, decision observability, API integration, and availability handling. A problem that only needs `owner_id == subject_id` within one service may not need the entire centralized mechanism.

Conversely, duplicating the same complex policy across multiple APIs can cause services to interpret permissions differently. In that case, centralized policy management has value, but it must be demonstrated that the APIs enforce the same semantics and receive sufficient trusted data.

There is no single role-count threshold for every system. The key sign is when roles can no longer express permission questions over resources without generating numerous exceptions, or when policy changes begin causing drift across multiple services.

## 10. Non-Negotiable Operational Requirements

With the proposed model for the invoice problem, the following behaviors must be defined before deployment:

- **Missing information:** if tenant, limit, or policy is not found, do not infer broader permissions.
- **PDP unavailable:** define denial behavior and whether cached decisions may be used within approved bounds; do not fall back to role-only checks to approve transactions.
- **Caching:** cache keys must distinguish subject, action, resource, tenant, and relevant data; caching by user ID alone is insufficient.
- **Lists and exports:** checks on detail screens do not protect search, analytics, or export APIs. Queries must respect the granted data scope.
- **Policy changes:** version management, permission reviews, and rollback capability when unintended permission openings are detected.
- **Auditing:** record subject, action, resource, tenant, outcome, sufficient reason, and correlation ID; avoid logging full tokens or unnecessary sensitive data.

The deny-by-default principle and per-request permission checks are foundations emphasized in the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). For list APIs, permission filters must be designed where the query can enforce them properly; do not load all records and accidentally return unauthorized rows.

## 11. Design Self-Assessment Exercise

Given the requirement: "Users with the `document-editor` role may edit documents in projects of which they are a member, if the document is not locked; users with the `document-owner` role may share documents, but must not share outside the tenant."

Identify:

1. The subject and the data source proving project membership.
2. The resource being checked: document type or each specific document.
3. Scopes corresponding to editing and sharing.
4. Which attributes come from the token and which come from the database.
5. Which conditions must be re-checked upon writing data.
6. The enforcement points protecting the edit API, share API, and list export API.

One direction for an answer is to use roles for general capability, project membership for object scope, tenant for organizational boundary, and lock status for the business condition. Authorization Services can administer and evaluate the modeled parts; the service owning the documents must provide trusted data and ensure the final operation obeys the decision.

Being able to answer these questions accurately shows that the design has moved from "what roles does the token have" to "is this principal allowed to perform this action on this resource at this time". That is the point where fine-grained authorization should be added, while still keeping roles as a useful component of the policy.