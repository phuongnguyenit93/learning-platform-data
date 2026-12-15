# Resource Server, Resource, Scope, Permission, and Policy

## 1. From Authenticated User to Permitted Operation

Keycloak can authenticate users, issue tokens, and put roles into tokens. However, an API often needs to answer a more specific question: **is this user allowed to perform this operation on this object in the current context?**

For example, an invoicing system has two people who both hold the `invoice-reader` role. One belongs to the finance department of tenant A, and the other belongs to tenant B. Having the same role is not enough to conclude that both are allowed to read tenant A's invoices.

Authorization Services provide a model for representing resources, actions, and decision rules. The five foundational concepts are:

| Concept | Question answered | Example |
| --- | --- | --- |
| Resource server | Which API or service owns the protected resource domain? | `invoice-api` |
| Resource | What is the protected object or unit? | Invoice `INV-1042` |
| Scope | What does the caller want to do with the resource? | `read`, `approve`, `export` |
| Policy | What conditions are used to decide? | Has the invoice-approver role and belongs to the accounting group |
| Permission | Which policies govern access to a specific resource or scope? | The `approve` permission on `INV-1042` linked to review policies |

These components do not replace one another. Resource describes the object; scope describes the action; policy describes the conditions; permission connects the conditions to the object or action to be protected.

## 2. Overall Model and Enforcement Location

Consider a system with a browser, an invoice API, and Keycloak:

```mermaid
flowchart LR
    U[User via application] -->|Request to read invoice| API[Invoice API: enforcement point]
    API -->|Determine resource and scope| CHECK[Permission check]
    CHECK -->|Request decision or permissions| KC[Keycloak Authorization Services]
    KC --> RS[Resource server invoice-api]
    RS --> R[Resource INV-1042]
    R --> S[Scope read]
    S --> PERM[Invoice read permission]
    PERM --> POL[Linked policies]
    KC -->|Result or permission token| CHECK
    CHECK -->|Allow or deny| API
```

The diagram shows logical responsibilities. Not every deployment calls Keycloak on every HTTP request. The API can check permissions inside an already-issued token, use an online decision result, or apply appropriate caching mechanisms.

Two roles must be distinguished:

- **Policy decision point:** evaluates policies and produces an authorization result; Keycloak assumes this role in the Authorization Services model.
- **Policy enforcement point:** blocks or allows the request to proceed at the API, gateway, or component protecting the resource.

Merely enabling Authorization Services and creating policies does not automatically protect an API. The API must validate the token and enforce the result. If an endpoint skips permission checks, policy configuration in Keycloak will not prevent the endpoint from returning data.

A frontend application is not a trustworthy enforcement boundary either: users can call the API directly even if the action button is hidden in the UI.

## 3. Resource Server: The Resource Management Domain

In Keycloak Authorization Services, a resource server is typically configured through a client representing the protected API. This client has Authorization capabilities enabled depending on the version and deployment configuration.

Example:

```text
Realm: company
Client representing the API: invoice-api
Data domain: invoices
Business scopes: read, approve, export
```

The browser login client and the client representing the resource server can be two separate clients:

```text
invoice-web  -> UI application handling login
invoice-api  -> API owning resources and receiving access requests
```

This keeps login configuration, redirect URIs, and UI security characteristics separate from the API's authorization domain. Do not expose the resource server's secret to an application running in the browser.

A resource server defines the boundary containing related resources, scopes, permissions, and policies. Two APIs sharing a scope named `read` do not automatically share permissions. Read permission in the `invoice-api` domain does not automatically grant read permission in the `payroll-api` domain.

When a token or authorization request specifies a target audience, the exact resource server must be verified. The right scope name with the wrong target audience is still no basis for granting access.

### The Calling Subject and the Resource Server Are Separate Concerns

An API may hold its own credentials to manage configuration or make machine-to-machine calls. Those credentials do not prove that the current user is allowed to access every resource.

If a request carries user context, the evaluation flow must preserve the user's identity or a properly designed delegation mechanism. Do not replace the user's token with a privileged service account token and treat the result as the user's permissions.

## 4. Resource: The Object to Protect

A resource is the representation of an object or unit to which the system wants to control access. It may correspond to an invoice, document, project, or a set of resources sharing common rules.

A resource may contain attributes such as:

| Attribute | Meaning |
| --- | --- |
| ID | Internal identifier of the resource in the authorization system |
| Name | Name for management and identification |
| Type | Resource type, e.g., `urn:example:invoice` |
| URI | Address or path associated with the resource |
| Scopes | Actions modeled for the resource |
| Owner | Resource owner per the model in use |
| Attributes | Additional metadata such as tenant ID or department |

Illustrative design example:

```json
{
  "name": "invoice:INV-1042",
  "type": "urn:example:invoice",
  "uris": ["/invoices/INV-1042"],
  "scopes": ["read", "approve", "export"],
  "attributes": {
    "tenant_id": ["tenant-a"],
    "department": ["finance"]
  }
}
```

This is a data model for explanation, not a universal request contract for every admin endpoint. When configuring via API, you must use the exact schema for the endpoint and deployed version.

### Distinguishing Business ID and Authorization ID

`INV-1042` is the business ID of the invoice. The resource ID issued by Keycloak may be a different value. The application must maintain a clear, consistent mapping between these two IDs.

Do not use `rsname` or a mutable display name as a security key if the enforcement contract requires a stable ID. Do not let the caller self-declare a resource ID and skip matching it against the actual invoice being read.

For example, if the URL requests `INV-1042` but the token only grants permission for `INV-2000`'s resource, the API must deny it. Both resources having the `read` scope does not make them equivalent.

### Metadata Is Not Yet an Authorization Rule

Adding the attribute `tenant_id=tenant-a` to a resource does not automatically create the condition "only tenant A users may read". That condition must be supported and properly checked by a policy or enforcement logic.

Similarly, an owner does not automatically have all permissions just because the owner's name appears on the resource. The owner's permissions depend on the configuration and permission management mechanism in use, including UMA-related capabilities if enabled.

URIs do not automatically protect endpoints either. Mapping requests to resources depends on the enforcement point and the matcher rules of the integration tool. Do not assume all tools interpret wildcards or URI patterns the same way.

## 5. Scope: Actions Within the Resource Domain

An authorization scope represents an action or capability that can be requested on a resource, such as:

```text
read      -> view invoice details
approve   -> approve invoice
export    -> export invoice data
```

Scopes should express business behavior clearly enough to write rules and tests. You do not have to use exact HTTP method names as scopes.

| Endpoint | Resource | Reasonable scope |
| --- | --- | --- |
| `GET /invoices/INV-1042` | Invoice `INV-1042` | `read` |
| `POST /invoices/INV-1042/approval` | Invoice `INV-1042` | `approve` |
| `GET /invoices/INV-1042/export` | Invoice `INV-1042` | `export` |

Two requests both using `GET` can still require different scopes. Exporting a file containing sensitive data can carry a different risk than viewing a summary screen.

Conversely, multiple endpoints may perform the same business action and share a scope. Defining scopes should follow permission boundaries, not merely how API routes are split.

### Authorization Scope Differs from OAuth/OIDC Scope

In the same ecosystem, several concepts share the word "scope":

| Concept | Example | Role |
| --- | --- | --- |
| OIDC scope | `openid`, `profile`, `email` | Related to the login protocol and requested claims |
| Client scope in Keycloak | A reusable group of mappers and scope configs | Organizes client token configuration and role scope mappings |
| Authorization scope | `read`, `approve` of `invoice-api` | Describes actions on resources in Authorization Services |

Do not infer that having the string `read` in the `scope` claim of any access token is sufficient to read every invoice. The enforcement point must check permissions according to the exact contract, including resource, action, and audience.

Similarly, declaring the `approve` scope on a resource only states that the action is modeled. It does not yet grant approval permission to any user.

## 6. Policy: Decision Conditions

A policy represents a rule that evaluates one or more conditions. Those conditions can be based on roles, groups, users, clients, time, or other capabilities supported by the version and configuration.

Examples:

| Policy | Conceptual condition |
| --- | --- |
| `is-invoice-reviewer` | Subject has the invoice reviewer role |
| `belongs-to-finance` | Subject belongs to the designated finance group |
| `within-approval-window` | Timestamp falls within the allowed range |
| `approval-eligibility` | Aggregates the review policies using the chosen strategy |

A policy can be reused across multiple permissions. For example, `is-invoice-reviewer` can participate in approval permissions across multiple resource types.

A role is a fact for a policy to evaluate, not necessarily the entire decision. The `invoice-reviewer` role may be a necessary condition but still insufficient if the requirement also includes tenant, group, or invoice status restrictions.

Not every business condition has a built-in policy. Rules like "the approver must not be the invoice creator" or "approve only when the total amount does not exceed the current limit" may require application data and logic, or an appropriate extension mechanism. Do not assume declaring attributes automatically enables these comparisons.

### A Policy Can Be Reused, but Must Retain Its Meaning

If the `is-invoice-reviewer` policy is used by multiple permissions, changing that policy's condition will affect all of those permissions.

Therefore, policy names should reflect stable conditions. Do not change a role-checking policy into "every employee is allowed" just to quickly fix a denied case on one endpoint.

## 7. Permission: Connecting Resources with Conditions

A permission specifies which resources or scopes are protected by which policies. This is where the question is answered: **for this specific object or action, which set of conditions must be applied?**

Two common groups:

| Permission type | Focus | When to use |
| --- | --- | --- |
| Resource-based permission | One or more resources, or resources of a type per configuration | When conditions need to be attached at the resource domain level |
| Scope-based permission | One or more scopes, with appropriate resource constraints | When permissions must be distinguished by actions like `read` and `approve` |

Resource-based permissions should not be assumed to grant only a narrow action by default. You need to verify their effect on scopes and permission requests in the actual configuration. If the requirement needs each action clearly distinguished, scope-based permissions usually express that contract more directly.

With scope-based permissions, you must not only select the right scope but also define the right resource scope. A permission applying to a scope across many resources may be broader than intended.

Design example:

```text
Permission: invoice-1042-read
  Resource: invoice:INV-1042
  Scope: read
  Policy: is-finance-reader

Permission: invoice-1042-approve
  Resource: invoice:INV-1042
  Scope: approve
  Policy: approval-eligibility
```

In this example, someone allowed to read is not necessarily allowed to approve. The two permissions can rely on different conditions even when applied to the same resource.

### Resource Type Helps Reuse Configuration

If many invoices of the same kind share common rules, you can design permissions by resource type where supported instead of manually creating an identical configuration for every invoice.

However, a type only classifies resources. Assigning type `urn:example:invoice` does not automatically give invoices the same owner, tenant, or access permissions. If applying permissions by type, you must ensure it does not open permissions across all invoices when the requirement only permits a subset.

## 8. Aggregating Policies: OR, AND, and Majority Have Different Meanings

When multiple policies participate in a decision, the aggregation strategy directly affects the outcome. Common names include:

| Strategy | General meaning |
| --- | --- |
| `Affirmative` | Only at least one positive result is needed at that aggregation layer |
| `Unanimous` | All participating policies at that layer must permit |
| `Consensus` | Positive results must outnumber negative results; a tie does not produce a permit |

Suppose the business requires having the reviewer role **and** belonging to the finance group:

| Has reviewer role | Belongs to finance group | Required outcome |
| --- | --- | --- |
| No | No | Deny |
| Yes | No | Deny |
| No | Yes | Deny |
| Yes | Yes | Permit, if other conditions are also satisfied |

If these two conditions are combined using `Affirmative`, someone with only the role but not in the group can still be permitted at that layer. That is a modeling error even though each individual policy returned the right result.

An aggregate policy can be used to combine policies into a single composite condition. When multiple aggregation layers exist, you must inspect both the strategy inside the aggregate and the strategy on the permission and related evaluation layers. One layer using AND does not guarantee the entire final decision is AND.

Keycloak also has the concept of positive or negative logic in policies. Inverting a policy's logic is not equivalent to creating a system-wide "deny always wins" mechanism. Do not deduce results from a policy name like `deny-export`; inspect the truth table and actual aggregation path.

## 9. Walking Through the Invoice Approval Example

Business requirement:

> Users with the `invoice-reviewer` role who belong to the finance group may request invoice approval. The system must still prevent cross-tenant access and disallow approving closed invoices.

Division of responsibilities:

| Component | Configuration or responsibility |
| --- | --- |
| Resource server | Client `invoice-api` |
| Resource | Representation of invoice `INV-1042` |
| Scope | `approve` |
| First policy | Check `invoice-reviewer` role |
| Second policy | Check finance group |
| Aggregate policy | Combine the two conditions requiring all to be satisfied |
| Permission | Bind `approve` on the target resource to the aggregate policy |
| API | Identify the exact invoice, verify tenant, current status, and enforce the permission result |

For tenant and status restrictions, you must determine where they are actually checked. If those conditions are not yet properly expressed and evaluated in Keycloak, the API must check them using authoritative data from the business system.

Do not treat `tenant_id` from the request as the sole basis. The API must cross-check the subject and the invoice against established, trusted tenant relationships.

A sound processing flow:

1. The API validates the token and identifies the subject.
2. The API looks up the invoice by ID within the permitted tenant context.
3. The API maps the invoice to its resource and identifies the `approve` scope.
4. The API obtains or verifies the permission decision for the exact subject, resource server, resource, and scope.
5. The API checks the current business status and remaining constraints.
6. Only when all mandatory checks pass does the API record the approval and audit log.

Business checks and updates must ensure consistency, avoiding cases where the invoice changes status after the check but before the write. An already-issued permission token does not freeze the business state of the invoice.

## 10. How Are Permissions Carried to the API?

In appropriate Authorization Services flows, Keycloak can issue a token containing granted permissions, commonly called an RPT (Requesting Party Token). The token represents the granted permissions, not just the caller's identity.

Illustrative snippet:

```json
{
  "aud": "invoice-api",
  "authorization": {
    "permissions": [
      {
        "rsid": "<keycloak-resource-id-for-INV-1042>",
        "rsname": "invoice:INV-1042",
        "scopes": ["read"]
      }
    ]
  }
}
```

The exact claim format depends on the flow and configuration. The API must use the agreed contract rather than inferring permissions from a JSON example.

With the snippet above, the `read` permission does not grant `approve`. Nor does it grant `read` for another invoice.

Checks in the API include:

- The token has a valid signature, issuer, and lifetime.
- The token is used for the exact target audience per the API contract.
- The permission corresponds to the exact resource being accessed.
- The required scope is present in the granted permissions.
- Business constraints outside the token are still enforced.

Decoding a JWT just to look at its payload is not token verification. Having a token with a valid role does not automatically mean the required permission for a resource has been granted.

Another integration option is fetching decisions online from the authorization service rather than only reading a permission token. Choosing the flow depends on latency requirements, policy freshness needs, and the enforcement point's capabilities. Regardless of the choice, connection errors or invalid responses must never turn into a permit for a protected resource.

## 11. Avoid Confusing Configuration Permissions with Business Permissions

Permissions to manage resources, scopes, policies, or permissions are administrative rights over the authorization system. They are different from `read` or `approve` permissions on an invoice.

A subject allowed to edit policies can alter grant conditions for others. Therefore, configuration administration must be separated from regular business callers.

Similarly, the Protection API and UMA capabilities related to resource management, permission tickets, or permission sharing have their own authentication models and lifecycles. Do not hand administrative tokens or resource server credentials to the frontend just so the frontend can "request permissions itself".

If the application lets users share their own resources, the owner, sharing scope, and recipient permissions must be explicitly designed. Do not assume that using Authorization Services means the application automatically has a complete resource-sharing workflow.

## 12. Choosing Resource Granularity

There are two common design approaches, each with trade-offs:

| Modeling approach | Advantages | Things to handle |
| --- | --- | --- |
| One resource per business object | Clear per-object authorization, convenient when each object has distinct permissions | Synchronizing creation, updates, deletion; number of resources and permissions can grow large |
| Resource representing an object type or domain | Fewer authorization objects, easier to apply common rules | Must have a reliable way to check tenant, owner, or specific object at enforcement time |

No single choice is right for every system. If each invoice has its own sharing mechanism, a per-invoice model may fit. If permissions depend primarily on tenant and rapidly changing business state, consider which parts of the decision belong in the application.

When each object has a resource, design the synchronization lifecycle:

- Create the object and register the resource with failure handling.
- Store a reliable ID mapping.
- Update metadata when owner or tenant changes.
- Revoke or delete the resource when the object reaches end-of-life per policy.
- Prevent accidental permission re-grants due to ID reuse or stale mappings.

Do not treat authorization data as an arbitrarily stale replica if that staleness opens access to someone no longer permitted.

## 13. Verifying the Model with an Access Matrix

A configuration saving successfully does not prove the model is correct. Every dimension of the **subject – resource – scope** triple, along with relevant context, must be tested.

| Test case | Expected outcome |
| --- | --- |
| User with read permission requests `read` on the right invoice | Permit |
| Same user requests `approve` when conditions are not met | Deny |
| User with reviewer role but missing mandatory group | Deny |
| User with group but missing mandatory role | Deny |
| User meets all conditions, right tenant, invoice still approvable | Permit |
| User with same role but belonging to another tenant | Deny |
| Token granting permission for a different invoice | Deny |
| Invoice closed even though token is still valid | Deny per business rules |
| Missing token or token with wrong issuer or audience | Deny |
| No applicable permission | Deny per chosen enforcement mode |
| Authorization service unavailable and no valid reusable decision | Do not grant permission automatically |

Keycloak's policy evaluation tool can be used to inspect the outcome of each condition. However, that check does not prove the API mapped the URL correctly, verified the token properly, or blocked cross-tenant access. Additional tests through real API request paths are required.

If caching or finite-lifetime permission tokens are used, also test scenarios where a policy changes after permission was granted. The system must understand the lag before changes take effect at the enforcement point and choose lifetimes matching the risk.

## 14. Common Modeling Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating scopes without creating permissions | Action name exists without a proper grant path | Link resource/scope to policies via permissions |
| Having policies unused by any permission | Policy has no effect on intended requests | Verify links from permissions to policies |
| Using `Affirmative` for simultaneously mandatory conditions | One satisfied condition may suffice to permit | Write the truth table and choose the right strategy per layer |
| Checking only the `read` scope, ignoring resource ID | Permission for one object can be used for another | Verify both exact resource and action |
| Trusting a tenant attribute automatically isolates data | Cross-tenant access | Ensure a policy or application check actually enforces the boundary |
| Declaring URIs and skipping API checks | API still returns data directly | Install enforcement points on all protected access paths |
| Using a service account token to arbitrarily represent users | Decision evaluated against the wrong subject | Preserve the right identity and delegation flow |
| Testing only permitted cases | Overly broad permissions go undetected | Run negative tests with different tenants, resources, and scopes |
| Keeping overly broad default configs in production | Out-of-contract requests may still be permitted | Review initial resources, permissions, and policies actually created |

The resource server defines the protection domain; the resource defines the object; the scope defines the action; the policy defines the condition; the permission connects them into an evaluable rule. The model is complete only when the enforcement point checks the result accurately and all data access paths obey that boundary.