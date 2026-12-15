# Testing least privilege and tenant isolation

## 1. Objectives and scope

A system can authenticate users properly yet still grant overly broad permissions. A user in tenant A might read tenant B's documents, a read-only account might invoke an update API, or a service account might receive extra admin privileges beyond its job.

Keycloak provides identities, roles, groups, tokens, and authorization capabilities depending on architecture. Applications, APIs, and data layers must still enforce appropriate access constraints. Splitting users into realms or adding a tenant claim does not automatically prove data is isolated.

This lesson guides building tests to answer two questions simultaneously:

1. Can an actor perform only the actions necessary for its task?
2. Are all those actions confined to the right tenant and right resources?

An actor can be a user, service account, background job, or administrator. The content applies to general APIs and IAM protocols, independent of programming language or framework.

## 2. Separating authentication and authorization decisions

A successfully validated token only proves it satisfies the recipient's trust conditions. Resource access permissions still require evaluation.

The decision can be expressed as:

```text
Allow = valid identity and token
      + permitted action
      + resource within permitted scope
      + matching tenant
      + active business conditions satisfied
```

For example, a token containing role `invoice-reader` does not implicitly allow reading every invoice across every company. A role describes a capability; tenant, resource relationships, and other conditions define the scope within which that capability applies.

Testing must traverse real enforcement boundaries. Checking that the UI hid a "Delete" button or seeing the right role inside a token is insufficient to conclude the delete API is protected.

## 3. Tenant models and boundaries to test

### 3.1. One realm per tenant

Realms can maintain separate accounts, sessions, client configs, and issuers. However, a shared API must still distinguish each tenant's identity source and data.

If an API checks only `sub` while ignoring issuer, it can confuse two principals from two different namespaces. Mapped identities should consider appropriate combinations such as `(issuer, subject)` alongside managed tenant configs.

Separate realms do not automatically separate application database tables, caches, object storage directories, or background jobs.

### 3.2. Multiple tenants in one realm

A shared realm can represent tenants through organizations, attributes, groups, or another business mechanism. Exact representation depends on design and running version.

Determine:

- Who assigns tenant membership?
- Can one person belong to multiple tenants?
- How is the active tenant selected?
- Are roles scoped per tenant or shared?
- How does the API verify the selected tenant against membership and resources?

A realm-wide role does not inherently carry the meaning "only within tenant A." When using shared roles, application policies must enforce corresponding tenant scoping.

### 3.3. Never trust tenant solely from the request

Inputs like `X-Tenant-ID`, query parameters, hostnames, or JSON fields can assist routing, but never prove the caller is authorized for that tenant.

The enforcer must verify the requested tenant against the authenticated identity, trusted membership, policies, and the resource's actual tenant. Even a validly signed tenant claim is only useful when the issuer is trusted to issue that claim and semantics are agreed upon.

## 4. Writing a permission matrix before writing tests

The matrix serves as an independent requirement to evaluate behavior. If you simply copy conditions from source code into tests, both can share the same bug while tests pass.

Example for an invoicing system:

| Actor | Permitted tenant | View invoices | Create/edit drafts | Approve | Manage members |
|---|---|---|---|---|---|
| Viewer A | A | Yes | No | No | No |
| Editor A | A | Yes | Yes, per status | No | No |
| Approver A | A | Yes | Per separate policy | Yes, barring conflict | No |
| Tenant admin A | A | Per business policy | Per business policy | Not by default | Yes within A |
| Export service A | A | Only exportable data | No | No | No |
| Non-tenant user | No | No | No | No | No |

Permission to manage members does not implicitly include permission to view all financial data. Infrastructure admin privileges should also not automatically grant business permissions unless the organization intentionally designed it that way.

For every "Yes" cell, add resource and state constraints. For example, an editor only modifies unlocked drafts; an approver cannot self-approve an invoice they created if separation-of-duties rules apply.

For every "No" cell, identify which direct API requests must be rejected, even when the UI exposes no corresponding button.

## 5. Preparing deliberate test data

Maintain at least two independent tenants and a set of actors with differing privileges.

```text
Tenant A
  user-a-viewer
  user-a-editor
  user-a-admin
  service-a-export
  invoice-a-draft
  invoice-a-approved

Tenant B
  user-b-viewer
  user-b-editor
  user-b-admin
  service-b-export
  invoice-b-draft
  invoice-b-approved

Additional actors
  user-no-tenant
  user-member-of-a-and-b
  user-with-no-business-role
```

Data should be created in authorized test environments and remain restorable. Never use a shared admin account for all tests, as elevated rights mask missing permissions or isolation gaps.

### 5.1. Making tenant-confusion bugs obvious

Intentionally create resources with identical names, business codes, or local keys across two tenants, if the data model allows. For example, both A and B have invoice number `INV-001`.

This uncovers queries filtering solely by invoice number while forgetting tenant. Still, also test globally unique IDs, since an unguessable ID never replaces access control.

Returned payloads should include safe distinguishing markers so tests detect leakage. Never assert record counts alone, as the same count can still contain the wrong tenant's records.

### 5.2. Multi-tenant accounts

A person belonging to both A and B is a critical case. The system must know privileges per tenant rather than taking the highest role from one place and applying it everywhere.

For instance, the same person is admin in A and viewer in B. When B is selected, they must not manage B's members just because they hold an admin role in another context.

## 6. Inspecting permission-related Keycloak configuration

Before calling APIs, inspect expected privilege sources:

- Which realm roles and client roles are assigned directly?
- Which groups grant inherited roles?
- Do composite roles expand into extra permissions?
- Do default roles grant unintended privileges outside the matrix?
- Which permissions are assigned to service accounts?
- Which claims do client scopes and protocol mappers emit into access tokens?
- Does the token's role scope match the right client and intended use?
- Are Keycloak administrative permissions granted more broadly than needed?

In typical setups, roles may appear in claims like `realm_access.roles` or `resource_access`, though placement and contents depend on configuration. Test against the actual token contract rather than assuming all realms share identical structures.

Also distinguish:

```text
Role assigned to account
    ≠ every role is emitted into tokens
    ≠ every claim in tokens is consumed by APIs
    ≠ every permission is properly scoped by tenant
```

Inspecting claims is a diagnostic aid. Decisive proof still requires observing API behavior and data state.

## 7. Testing vertical least privilege

Vertical testing asks whether an actor can escalate to a higher privilege tier.

For viewer A:

1. Read an authorized A invoice.
2. Call the invoice-creation API directly even without a UI button.
3. Attempt updating, deleting, and approving invoice A.
4. Attempt calling tenant A member-management APIs.
5. Attempt altering sensitive fields inside an otherwise permitted request.

The final point catches field-level flaws. For instance, an editor can update a draft's description but must not set `approved=true`, alter `approved_by`, or reassign ownership to another tenant.

Do not test only distinct endpoints. The same endpoint can require different permissions depending on fields or resource state.

### 7.1. Testing derived permissions

Removing a direct role does not necessarily revoke permission if the actor still inherits it through a group or composite role. Tests must understand privilege sources per the matrix and confirm no unintended grant paths exist.

For separation-of-duties rules, test sequential operations too. A user may be barred from approving an invoice they created even if they hold the approver role. Checking token roles alone misses this constraint.

## 8. Testing horizontal tenant isolation

Horizontal testing asks whether an actor with equivalent privileges in their own tenant can exercise them on another tenant's resources.

For editor A:

- Read `invoice-b-draft` by direct ID.
- Update or delete tenant B's invoice.
- Switch `tenant_id` in body, URL, header, or query to B.
- Attach a parent object from B onto a new resource in A.
- Test search, listing, and export endpoints with B filters.
- Attempt downloading attachments or download URLs belonging to B.

Test cases where the actor omits tenant from the request as well. If the system selects a default tenant, that default must derive from trusted state and never widen to system-wide data.

### 8.1. Cross-resource references must share scope

A request might target primary resource A while referencing secondary object B, such as creating invoice A referencing tenant B's bank account or customer.

Checking only `invoice.tenant_id` is insufficient. Every authorization-relevant reference must be validated, especially when clients supply reference IDs.

### 8.2. Blocking out-of-scope direct object access

A long or hard-to-guess ID is not an authorization mechanism. Tests must use valid tenant B IDs to prove the API rejects actor A even when they know the ID.

If the system returns 404 to avoid disclosing resource existence, verify that policy consistently. Do not force every application onto the exact same error code; what matters is proper denial without leaking out-of-contract data.

## 9. Frequently overlooked access paths

| Access path | Risk to test |
|---|---|
| Listings and search | Missing tenant filter or record leakage via pagination |
| Totals, stats, and facets | Hides detail records yet leaks counts/aggregates |
| CSV/PDF exports or reports | Job runs with broad privileges and drops tenant context |
| File attachments | Endpoints or pre-signed URLs lacking proper scope/expiry binding |
| Batch APIs | A B item slips into an A batch or error behavior leaks data |
| WebSockets or event streams | Subscriber A receives B events |
| Webhooks | Dispatches B data to an endpoint configured by A |
| Caches | Cache keys missing tenant or permission scope |
| Background jobs | Loses identity/tenant when enqueuing work |
| Audit and admin pages | Log-viewing rights expand into other tenants' data |
| Support or diagnostic endpoints | Bypass normal authorization controls |

You do not need to run every technique on every minor commit. Build suites around actual access surfaces, sensitivity, and defect history; data paths outside the primary API must still have test owners.

## 10. Checking both outcomes and side effects

A 403 response is insufficient if the server already mutated data or dispatched notifications before returning the error.

For a denied operation, confirm:

- No sensitive content in the response.
- No unauthorized creation, modification, or deletion of business data.
- No jobs, exports, or downloadable files created out of scope.
- No events/webhooks emitted containing another tenant's data.
- No alterations to permissions, memberships, or resource ownership.
- Appropriate denial audit trail if policy requires.

An audit entry logging a denied attempt is an intentional side effect, distinct from an unauthorized business mutation. Tests should differentiate the two.

Example test case specification:

```yaml
case:
  actor: user-a-viewer
  action: approve-invoice
  resource: invoice-a-draft
  tenant_context: A
  expected:
    authorization: denied
    invoice_status: unchanged
    approval_record: not-created
    outbound_business_event: not-emitted
```

This is a test requirement template, not Keycloak configuration.

## 11. Testing token trust alongside tenant scope

Tenant isolation breaks right at identity ingestion if the API accepts out-of-contract tokens.

Cases to cover in test environments:

1. Missing access token.
2. Expired or not-yet-valid token per policy.
3. Token from an untrusted issuer, even with matching format.
4. Token not intended for the API's audience.
5. Token with tampered tenant or role claims lacking a valid signature.
6. Valid tenant B token used against tenant A resources.
7. Service account token holding different permissions than interactive users.
8. Token with missing, mistyped, or multi-valued claims violating the contract.

Do not tamper with a token and inspect only HTTP status while ignoring logs and side effects. Tests must prove untrusted messages are rejected before untrusted data drives authorization.

Use test issuers, accounts, and keys managed in test environments. Production private keys are never needed to prove an API rejects tampered tokens or untrusted issuers.

### 11.1. Tenant headers must never override permissions

A critical test keeps token A intact while changing the tenant in URL/header/body to B. The outcome must enforce comparison policy rather than blindly trusting the last field read.

If multiple places declare tenant and conflict, the system needs explicit precedence rules. Tests must verify that rule instead of letting each endpoint pick a different source.

## 12. Tenant switching, permission changes, and stale tokens

A multi-tenant user can switch context within the same session. Test this switch across the application, caches, and in-flight requests.

Critical scenario:

```text
1. User is working in A with admin rights.
2. Switches to B, where they hold only viewer rights.
3. An old request or cache entry from A lingers.
4. User invokes B's member-management function.
```

The system must never apply A's admin rights to B. Suites should switch tenants and call the API directly, not just inspect UI state after a page reload.

### 12.1. When does permission revocation take effect?

When removing roles or memberships in Keycloak, already issued access tokens can keep old claims until expiration if APIs verify tokens purely locally. Dynamic checking mechanisms behave differently.

Before writing a "remove role means instant denial" test, clarify the permission freshness contract:

- Is immediate effect required?
- Or is a bounded window matching token/cache lifetime acceptable?
- Do refreshes or fresh logins recompute permissions?
- Does the API re-check business state for sensitive operations?

Tests must verify both old tokens/sessions and fresh tokens against that contract. Never mark a system passing just because a privilege vanished from the admin UI, nor flag a deliberately designed window as a bug without context.

## 13. Service accounts and administrative privileges

Service accounts typically run non-interactively, so overly broad privileges can persist unnoticed for long periods.

For tenant A's report-export service, test:

- Reads only tenant A's exportable data.
- Cannot create, edit, delete, or approve business records.
- Cannot manage tenant memberships or configs.
- Cannot use the same credential to export tenant B data.
- Does not receive tokens with audiences or permissions beyond defined needs.

Separate credentials per task aid observability and scoped revocation, yet real permissions must still be tested. A client name like `readonly-export` does not guarantee read-only behavior.

For Keycloak administration, distinguish realm admin, client admin, user management, and broader infrastructure administration. Test the exact admin operations required, such as updating an authorized user group, while confirming the actor cannot alter clients or grant out-of-scope roles.

If fine-grained admin permissions depend on features or versions, verify support before relying on them. Never hand out full admin accounts expecting the admin UI to restrict actions by hiding buttons.

## 14. Testing caches, async work, and concurrency

Tenant isolation does not reside solely in direct queries.

### 14.1. Caches

Send request A first to warm caches, then send request B with the same local resource code or search parameters. B must never receive A's data.

Test the reverse direction and differing privilege levels too. A cache keyed by tenant without permission scope can still leak admin-only data to a viewer.

### 14.2. Jobs and queues

Create a job in A, then switch the active tenant in the UI before the job runs. The job must preserve its granted and policy-verified context rather than reading a global mutable tenant variable at execution time.

Attempt downloading job outputs as actor B. Both the status-polling endpoint and file-download endpoint must be protected, not just job creation.

### 14.3. Concurrency

Send authorized requests from A and B concurrently using distinct test markers. The goal is catching tenant context accidentally held in shared variables, connections/sessions, or pooled objects.

Run volume and load appropriate to authorized test environments. This is a correctness and isolation test; causing overload is unnecessary to prove a context-leak bug.

## 15. Organizing test suites by layer

```mermaid
flowchart TB
    R[Permission and tenant requirements matrix] --> K[Config and token contract checks]
    R --> P[Policy tests with actor/action/resource]
    P --> A[API tests across real auth boundaries]
    A --> D[Data state and side-effect checks]
    A --> W[Cache, job, file, and event checks]
    K --> A
    D --> E[Evidence matching requirements]
    W --> E
```

Each layer narrows root causes:

- Claims missing or too broad: check role assignments, scopes, and mappers.
- Claims right, API decides wrong: check policy enforcement.
- API returns denial, data still changed: check execution order and transactions.
- Primary API right, export leaks data: check async paths and download handlers.

Favor a stable suite covering critical boundaries. Whenever adding endpoints, permissions, or tenant models, update the matrix and affected cases. Avoid repeating identical assertions across layers if they add no useful evidence.

## 16. Passing criteria and bug reporting

A passing case must match both the allow/deny decision and relevant data invariants. Negative cases are a mandatory part of authorization assessment, not an optional extra after happy paths.

A useful bug report should record:

- Actor and identity source in the test environment.
- Expected permissions and valid tenant.
- Action, resource, requested tenant, and access path.
- Expected outcome per matrix.
- Actual outcome, leaked or modified data.
- Appropriate correlation ID and known blast radius.
- Reproduction steps stripped of tokens, cookies, and sensitive data.

Example:

> Viewer A called the API to download B's export output using a valid ID and received a file containing B's invoices. The export-creation endpoint blocked A, yet the download endpoint failed to verify the job's tenant. Required behavior is denial without returning file data.

This description pinpoints the missing boundary, helping the fixer see why checking only at job creation was insufficient.

## 17. Design exercise

A partner portal shares one Keycloak realm across multiple companies. User Linh is admin of tenant A and viewer of tenant B. The app exposes an invoice-list API, an approval API, background exports, and an output download route.

Construct at least the following cases:

1. Linh selects B and attempts to manage B's members.
2. Viewer A uses B's invoice ID for a direct read.
3. Editor A modifies the body to reference customer B.
4. Export service A creates a job then attempts downloading B's data.
5. Request A warms cache before request B uses the same local invoice code.
6. Remove membership B and test enforcement on old/new tokens per chosen policy.
7. Two concurrent A/B requests to catch context leakage.
8. A denied operation that might still emit events or files.

For each case, record actor, action, resource, tenant, expected decision, and side effects to inspect. Strong results prove both required access and boundaries that cannot be crossed.

## 18. Key principle to remember

Least privilege defines what an actor may do; tenant isolation defines where they may do it. Both dimensions must be tested together across every meaningful access path.

Start from an independent requirements matrix, use deliberate identities and data, hit protected boundaries directly, and verify both responses and system state. Right roles in Keycloak are only part of the evidence; actual runtime behavior proves permission boundaries are enforced.
