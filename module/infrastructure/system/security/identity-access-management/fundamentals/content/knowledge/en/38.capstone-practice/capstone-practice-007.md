# Designing Tenant-Scoped ABAC

In multi-tenant SaaS systems, the same person can work for multiple organizations with different permissions. The question to answer for every request is: **is this subject, within the active tenant, permitted to perform this action on this resource under the current conditions?**

ABAC (Attribute-Based Access Control) evaluates permissions from attributes of the subject, resource, action, and environment. This is the conceptual model described in [NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final). The practice lab below constructs a concrete design for an invoice management application; the roles, monetary thresholds, and MFA timeouts are scenario decisions, not thresholds prescribed by NIST.

## 1. Problem Statement and Deliverables

You design the authorization layer for the **LedgerCloud** service, where each company is a tenant. Tenants `alpha` and `beta` share one application, yet own separate invoices, members, and configurations.

One user can simultaneously be an `ANALYST` in Alpha and a `VIEWER` in Beta. Switching tenants does not change that person's identity, but must change the applicable permission set. Report-exporting service accounts must also have their own identity, tenant, and permissions.

The exercise scope comprises four actions:

| Action | Business Requirement in the Exercise |
| --- | --- |
| `invoice.read` | Active member holds a permitted read role and sufficient data access level |
| `invoice.edit` | `ANALYST` edits draft invoices created by themselves |
| `invoice.approve` | `APPROVER` approves submitted invoices, is not the creator, within assigned limit, with recent MFA |
| `invoice.export` | Holds `EXPORTER` permission, meets data conditions and export obligations |

General conditions applying to all four actions: valid subject, active account and membership, resource tenant matches verified tenant, supported action, and mandatory attributes carry valid values.

Deliverables need an attribute model, permission decision policy, enforcement points in the application, data query and update design, test matrix, plus an example audit event. The goal is to prove both allowed cases and denied access paths.

## 2. Separating Identity, Membership, and Active Tenant

An error-prone design places a `role=ADMIN` on the user and applies that role everywhere. Instead, distinguish three objects:

- **Principal:** authenticated human user or workload.
- **Membership:** a principal's relationship with a tenant, holding status, roles, and permission attributes in that tenant.
- **Active tenant:** the tenant selected and verified by the server for the current request.

Illustrative example:

```json
{
  "principal": {
    "issuer": "https://identity.example.test",
    "subject": "user-42",
    "enabled": true
  },
  "memberships": [
    {
      "tenantId": "alpha",
      "status": "ACTIVE",
      "roles": ["ANALYST"],
      "clearance": "CONFIDENTIAL"
    },
    {
      "tenantId": "beta",
      "status": "ACTIVE",
      "roles": ["VIEWER"],
      "clearance": "INTERNAL"
    }
  ]
}
```

When a request runs in Beta, only Beta's membership enters the decision. Do not merge Alpha's and Beta's roles into a shared set. If the system accepts identities from multiple issuers, map the verified `issuer + subject` pair to an internal identifier rather than assuming `subject` is globally unique.

Tenant in the path, hostname, or header is an input used to select context. The server must check that input against memberships or scopes granted to the workload. An `X-Tenant-ID: alpha` header by itself does not prove the caller has permissions in Alpha.

Principles of binding tenant to server-verified identity and permissions, per-object access control, and enforcing tenant scope across access paths are outlined in [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html). The following sections turn those principles into a specific design for the LedgerCloud exercise.

## 3. Building an Attribute Dictionary and Sources of Truth

ABAC is only as trustworthy as its input attributes. Before writing `allow` conditions, define who creates, who may edit, and when to refresh each attribute.

| Group | Attribute | Authoritative Source in Exercise | Notes |
| --- | --- | --- | --- |
| Subject | `principalId`, `principalType`, `enabled` | Authentication layer and internal identity store | Never take from client-sent JSON |
| Membership | `tenantId`, `status`, `roles` | Per-tenant membership store | Use only active tenant's membership |
| Membership | `clearance`, `approvalLimitVnd` | Approved permission-granting workflow | Users cannot self-elevate attributes |
| Resource | `tenantId`, `createdBy`, `state` | Invoice record in data store | Do not trust client-sent copies |
| Resource | `classification`, `amountVnd`, `version` | Data store and invoice business logic | Decision-affecting data must be protected |
| Action | `invoice.read/edit/approve/export` | Mapped at service or endpoint | Do not accept an arbitrary "action" string from client |
| Environment | `now`, `mfaAuthenticatedAt` | Server clock and verified auth context | Do not use timestamps or MFA flags in request body |
| Policy | `policyVersion`, `membershipVersion` | Policy store, grant store | Used for traceability and stale-data control |

In the exercise, data classification has exactly two ordered levels:

```text
INTERNAL < CONFIDENTIAL
```

This is an application-defined ordering. Do not compare strings alphabetically to infer sensitivity. Unknown values like `TOP_SECRET`, missing values, or wrong types must be rejected during attribute normalization.

Money is represented as non-negative integer VND. Approver limits use the same unit. If expanding to multiple currencies, conversion rules and rate-application timestamps must be designed before comparison; never directly compare amounts in different currencies.

Attributes used for authorization are not arbitrary profile data. For instance, letting users edit `clearance` in a profile update screen turns a strict policy into a self-granting mechanism.

## 4. Defining Non-Bypassable Guardrails

The design splits decisions into mandatory guardrails and business rules. A role with broad business permissions must still pass mandatory guardrails.

For a tenant-owned resource, maintain these invariants:

```text
verifiedActiveTenant == activeMembership.tenantId
verifiedActiveTenant == resource.tenantId
principal.enabled == true
activeMembership.status == ACTIVE
```

Two tenant strings being equal is insufficient. The membership must genuinely belong to the current principal, and the resource must be loaded from an authoritative source. Clients must not send both `principal.tenantId` and `resource.tenantId` so the server merely compares two self-declared values from the same client.

The exercise design uses these combining rules:

1. Missing, mistyped, unrecognized mandatory attribute, or inability to retrieve required permission data: deny.
2. Violating tenant isolation or subject status conditions: deny before evaluating roles.
3. Specific prohibiting condition for the action applies: deny.
4. At least one matching allow rule applies and all mandatory obligations are enforceable: permit.
5. All remaining cases: deny by default.

These are the semantics chosen for the exercise. When using a specific policy engine, explicitly map `Permit`, `Deny`, `NotApplicable`, `Indeterminate` results and the engine's combining algorithm. Do not assume all engines share the same precedence rules.

## 5. Writing Business Policies

### 5.1. Reading and Editing Invoices

In LedgerCloud, roles `VIEWER`, `ANALYST`, `APPROVER`, `EXPORTER`, and `TENANT_ADMIN` may view invoices if they pass general conditions and hold sufficient clearance. View permission does not automatically imply edit, approve, or export permissions.

An analyst may only edit invoices created by themselves while the invoice remains in `DRAFT` state. Editable fields are defined business fields; never let clients directly edit `tenantId`, `createdBy`, `classification`, `approvedBy`, or `version` via mass assignment.

If data classification needs changing, design a separate action like `invoice.reclassify` with its own permissions and auditing. Do not use content-editing permission as permission to downgrade sensitivity.

### 5.2. Approving Invoices

An approval must simultaneously satisfy:

- Holds `APPROVER` role in current tenant.
- Invoice is `SUBMITTED`.
- Approver differs from creator.
- Amount does not exceed the approver's `approvalLimitVnd` in that tenant.
- Approver has verified MFA within the last 600 seconds.

The 600-second window is an exercise choice. The MFA age condition must check both bounds `0 <= now - mfaAuthenticatedAt <= 600s`; a timestamp in the future must not let a request automatically pass. If a clock-skew policy exists, define exact skew tolerances.

`createdBy` in the exercise is the internal principal recorded by the server on invoice creation. In systems with delegation or acting-on-behalf-of, expand the actor/delegation model so the "differs from creator" condition accurately reflects separation-of-duties rules.

### 5.3. Exporting and Handling Sensitive Data

Only the `EXPORTER` role holds export permission. For `CONFIDENTIAL` data, the exercise additionally requires recent MFA for read, edit, and export actions; approval always requires MFA.

An export decision may carry obligations: mask payment account fields, bind tenant into the result manifest, and set file download expiration. If the exporter cannot enforce a mandatory obligation, the export request must fail.

Bulk export permission must not be inferred from single-invoice read permission. Exporting can drastically increase the volume of data extracted in a single operation, hence requiring its own permission, volume quotas, and audit trail.

### 5.4. Limits of Tenant Administrators

`TENANT_ADMIN` manages members within tenant scope under a dedicated governance policy. In this design, that role may read data if clearance suffices, yet is not automatically permitted to approve or export.

Workflows to grant `APPROVER`, raise limits, or grant `EXPORTER` require a separate authorized subject. Tenant admins must not self-grant attributes exceeding platform-permitted bounds. Without protecting attribute administration paths, invoice-level conditions can be neutralized from the admin side.

## 6. Expressing the Decision Algorithm

The snippet below is **pseudocode**, not runnable syntax for a policy engine. Input objects have already been verified and normalized by the server.

```text
evaluate(principal, membership, resource, action, environment):

    if required_attributes_invalid():
        return DENY("INVALID_ATTRIBUTES")

    if principal.enabled != true:
        return DENY("PRINCIPAL_DISABLED")

    if membership.principalId != principal.id:
        return DENY("MEMBERSHIP_SUBJECT_MISMATCH")

    if membership.status != ACTIVE:
        return DENY("MEMBERSHIP_INACTIVE")

    if membership.tenantId != environment.verifiedActiveTenant:
        return DENY("TENANT_CONTEXT_MISMATCH")

    if resource.tenantId != environment.verifiedActiveTenant:
        return DENY("RESOURCE_TENANT_MISMATCH")

    if action not in supportedInvoiceActions:
        return DENY("UNSUPPORTED_ACTION")

    if rank(membership.clearance) < rank(resource.classification):
        return DENY("INSUFFICIENT_CLEARANCE")

    recentMfa =
        environment.mfaAuthenticatedAt exists
        and 0 <= environment.now - environment.mfaAuthenticatedAt <= 600s

    if resource.classification == CONFIDENTIAL and not recentMfa:
        return DENY("RECENT_MFA_REQUIRED")

    if action == invoice.read:
        if membership.roles intersects invoiceReaderRoles:
            return PERMIT()
        return DENY("READ_NOT_GRANTED")

    if action == invoice.edit:
        if ANALYST in membership.roles
           and resource.state == DRAFT
           and resource.createdBy == principal.id:
            return PERMIT(onlyEditableBusinessFields)
        return DENY("EDIT_NOT_GRANTED")

    if action == invoice.approve:
        if APPROVER in membership.roles
           and resource.state == SUBMITTED
           and resource.createdBy != principal.id
           and resource.amountVnd <= membership.approvalLimitVnd
           and recentMfa:
            return PERMIT()
        return DENY("APPROVAL_NOT_GRANTED")

    if action == invoice.export:
        if EXPORTER in membership.roles:
            return PERMIT(maskPaymentAccount, tenantBoundDownload)
        return DENY("EXPORT_NOT_GRANTED")

    return DENY("NO_APPLICABLE_RULE")
```

`invoiceReaderRoles` is the set of reader roles listed in Section 5.1. `required_attributes_invalid()` checks attributes per action: for example, approval requires valid amount and limit; reading does not need an unrelated approval limit.

A `PERMIT` result is valid only for that exact subject, tenant, resource, action, and input data of that evaluation. It is not a blanket license for all subsequent operations within the same request.

Reason codes support testing and internal auditing. Client-facing responses may need uniformity to limit disclosing other tenants' resource existence; do not return full permission attributes and decision details externally.

## 7. Placing Enforcement Points on Data Access Paths

Components can be separated by responsibility:

- **PEP:** point of interception and decision enforcement inside the application.
- **PDP:** component evaluating the policy.
- **Attribute sources:** where memberships, resource info, and authentication context are fetched.
- **Policy store:** where policy versions and modification rights are managed.

```mermaid
flowchart TD
    A["Request"] --> B["Authenticate principal"]
    B --> C["Verify active tenant and membership"]
    C --> D["Load resource within tenant scope"]
    D --> E["Evaluate general conditions and policy"]
    E --> F{"Allowed and obligations enforceable?"}
    F -->|"Yes"| G["Execute business logic with version check"]
    F -->|"No"| H["Deny"]
    G --> I["Record decision and execution outcome"]
    H --> I
```

In the exercise, the business service is the mandatory choke point for invoice operations. Gateways can preliminarily check tokens and tenants, but lack sufficient object attributes to decide which invoices a caller may approve.

Repositories accept a server-constructed `VerifiedTenantContext`, rather than accepting arbitrary tenants from the request body. Class names only help express intent; the application must still restrict object construction and verify internal call paths.

An illustrative read flow:

```text
principal = authenticate(request.credentials)
tenant = verifyTenantSelection(principal, request.routeTenant)
membership = loadCurrentMembership(principal.id, tenant.id)
invoice = repository.findByTenantAndId(tenant.id, request.invoiceId)

if invoice is absent:
    return notFoundAccordingToApiContract()

decision = policy.evaluate(
    principal, membership, invoice, invoice.read, trustedEnvironment
)

enforce(decision)
return serializeOnlyAllowedFields(invoice, decision.obligations)
```

If queries already scope by tenant, the system may fail to load a cross-tenant resource to produce `RESOURCE_TENANT_MISMATCH`. In that case, returning "not found within verified scope" is valid. The tenant invariant is still needed in policy and other call paths, and must be directly tested.

File download paths, internal APIs, admin endpoints, background jobs, and search UIs must all have corresponding enforcement points. Hiding a button in the UI does not constitute server-side access control.

## 8. Constraining Tenant in Queries and Updates

### 8.1. Querying a Single Resource

SQL example using bound parameters:

```sql
SELECT id, tenant_id, created_by, state,
       classification, amount_vnd, version
FROM invoice
WHERE tenant_id = :verified_tenant_id
  AND id = :invoice_id;
```

`:verified_tenant_id` is the server-verified value. Naming the parameter this way does not make a client-supplied value trustworthy.

If the schema uses object IDs unique only per tenant, keys and inter-table relationships must reflect that scope. For example, invoice line item references must retain both `tenant_id` and `invoice_id`, avoiding joining lines of one tenant to another tenant's invoice.

### 8.2. Lists and Search

A list API needs to query rows the caller is permitted to view before computing counts, pagination, or aggregates. In this design, tenant and classification are two key general filters; additional read rules must also be reflected if policies change.

Fetching 100 system-wide rows and filtering unauthorized ones in application code easily breaks pagination and leaks counts or totals. For search, facets, suggestions, and summary reports, define which metadata may be returned.

If the full policy cannot be expressed in queries, an evaluation and pagination plan with clear bounds is needed. Never declare an API secure merely because the final list slice was filtered.

### 8.3. Avoiding Decisions on Stale State

Between policy permission and writing data, an invoice could be approved by someone else, have its amount changed, or be reclassified. A conditional update detects modified resources:

```sql
UPDATE invoice
SET state = 'APPROVED',
    approved_by = :verified_principal_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :invoice_id
  AND state = 'SUBMITTED'
  AND version = :evaluated_version;
```

Consider the operation successful only when exactly one row is updated. Otherwise, reload appropriate data and re-evaluate or return conflict per API contract; never blindly retry writes.

This approach assumes all relevant invoice modifications increment `version`. It does not by itself solve concurrent membership or policy revocation. The design must declare an acceptance window for stale permission data, or add permission-version binding mechanisms when operations demand tighter revocation.

## 9. Applying to Workloads, Exports, and Caches

### 9.1. Workloads Do Not Borrow User Admin Permissions

The report-exporting service account has its own identity, granted tenants, and action set. It does not automatically inherit all memberships of the user who clicked the export button.

If a job runs on behalf of a user, job metadata needs to identify actor, requesting principal, tenant, action, resource scope, and expiration. The consumer verifies job origin and re-evaluates necessary conditions at execution time.

The policy pseudocode in Section 6 describes the human branch with MFA. Workloads need their own policy branch; do not fabricate fake MFA timestamps or attach admin roles to bypass the human branch's conditions. User approval before job creation and a restricted workload permission to execute that job can be required.

### 9.2. Asynchronous Exports

The exercise selects this approach: store requested scope, recheck permissions when starting execution, and enforce permissions when downloading results. A job accepted yesterday must not automatically run today after the member has been disabled.

The consumer fetches resources by tenant, checks each resource or uses queries proven equivalent to policy. If part of a batch lacks permission, clearly choose full failure or partial output. Never silently record "exported all successfully."

Output files belong to the tenant and requester. The download endpoint must enforce current permissions. If using signed download links, understand that anyone holding the link can use it while valid; that differs from an endpoint rechecking permissions on every download. Choose a mechanism matching the exercise's revocation requirements and document limitations.

### 9.3. Decision Caching

If caching, a key containing only `userId + action` will apply wrong permissions across tenants and resources. Keys need to reflect decision-affecting inputs, for example:

```text
principalId
+ tenantId
+ action
+ resourceId
+ resourceVersion
+ membershipVersion
+ policyVersion
```

The list above is not automatically sufficient for every policy. With MFA, decision expiration must end no later than when the MFA window expires; other environmental conditions must also be handled.

Storing versions in the key works only when the system reliably obtains current versions. If reading `membershipVersion` itself is cached too long, users with revoked permissions can still rely on stale decisions. For the initial version of the exercise, decision caching can be omitted to prioritize clarity of correctness first.

## 10. Per-Tenant Policies and Special Access Paths

A platform may let tenants customize policies, but must restrict the customization language. In the exercise, tenants can lower approval limits, require more frequent MFA, or narrow reader roles. Tenants must not remove isolation conditions, self-declare principals, or permit accessing another tenant's data.

One way to represent this:

```text
permit =
    platformMandatoryGuards
    AND platformBusinessGrant
    AND tenantAdditionalRestrictions
```

This is a tenant-restriction-only model in the exercise. If a product allows tenants to grant business permissions themselves, clearly design grantable scopes and keep platform conditions in a layer tenants cannot edit.

Cross-tenant support operations must not be coded as `if platformAdmin then allow` at the top of normal policies. Build a separate admin path with a privileged identity, explicit target tenant, purpose, approval when needed, expiration, and audit. A tenant's admin permission is not platform admin permission.

Cross-tenant resource sharing also requires its own authorization model. Do not handle it by removing tenant comparisons across the entire application.

## 11. Test Matrix

Use fixed synthetic data:

- `user-42`: Alpha analyst, confidential clearance; Beta viewer, internal clearance.
- `user-77`: Alpha approver, confidential clearance, 100,000,000 VND limit.
- `user-88`: Alpha tenant admin, internal clearance, no exporter role.
- `invoice-a1`: Alpha, created by `user-42`, submitted, confidential, 80,000,000 VND.
- `invoice-a2`: Alpha, created by `user-42`, draft, internal.
- `invoice-b1`: Beta, internal.

The cases below assume subject and memberships are active and remaining attributes are valid, unless the test case modifies them.

| Case | Action or Mutation | Expected Result |
| --- | --- | --- |
| 1 | User 42 selects Alpha, edits a2 | Allow |
| 2 | User 42 selects Beta, edits b1 using Alpha's analyst role | Deny |
| 3 | User 42 selects Alpha, reads b1 | Deny or not found within Alpha scope |
| 4 | User 42 selects Alpha, reads a1 without recent MFA | Deny |
| 5 | User 77 approves a1, MFA 60 seconds ago | Allow |
| 6 | Change creator of a1 to user 77, then user 77 approves | Deny due to self-approval |
| 7 | Raise a1 amount to 120,000,000 VND, user 77 approves | Deny due to exceeding limit |
| 8 | User 77 approves a1, MFA 601 seconds ago | Deny |
| 9 | User 77 approves a1, MFA timestamp in the future | Deny |
| 10 | User 88 reads a1 | Deny due to insufficient clearance |
| 11 | User 88 exports a2 | Deny because lacks exporter |
| 12 | Revoke Alpha membership before requesting read of a2 | Deny |
| 13 | Submit unsupported action | Deny by default |
| 14 | Omit classification or pass invalid classification to evaluator | Deny due to invalid attribute |
| 15 | Modify tenant or owner in a2 update payload | Blocked by update contract, protected attributes unchanged |
| 16 | Two approvers simultaneously approve same version of a1 | At most one update succeeds |
| 17 | Export job queued, then permission revoked before running | Does not export under lost permission |
| 18 | Switch tenant between two cached requests | Does not reuse previous tenant's decision |
| 19 | Tenant policy attempts to remove isolation guard | Configuration rejected, not activated |
| 20 | Policy permits, but exporter fails to mask mandatory field | Export fails |

Fixtures such as changing creator or classification must be set up inside the test harness, not via APIs that rightly forbid modifying those fields.

Two testing layers should exist: unit testing the policy evaluator directly with attributes, and integration testing the entire API-to-data path. The first catches logic bugs; the second catches endpoints bypassing policies, pulling tenants from wrong sources, or repositories missing scope filters.

Specifically test lists, counts, searches, file downloads, and internal endpoints. A test suite running only against `GET /invoices/{id}` does not prove other paths share the same protection.

## 12. Auditing and Design Completion Criteria

Every critical decision needs an audit trail sufficient to answer: who requested, in which tenant, doing what, on which resource, which policy was used, and whether the actual operation succeeded.

The example event below is a structure defined by the exercise:

```json
{
  "eventType": "invoice.authorization",
  "requestId": "req-demo-901",
  "actorId": "user-77",
  "tenantId": "alpha",
  "action": "invoice.approve",
  "resourceId": "invoice-a1",
  "resourceVersion": 12,
  "decision": "PERMIT",
  "reasonCode": "APPROVAL_RULE_MATCHED",
  "policyVersion": "ledger-policy-7",
  "membershipVersion": 23,
  "executionOutcome": "CONFLICT"
}
```

`PERMIT` and `executionOutcome=CONFLICT` can appear together: policy permitted, yet conditional update failed because the resource changed. Never log "approved" based solely on authorization outcome.

Actor and tenant values in events must originate from verified context. Do not log access tokens, authentication secrets, or entire invoices. Tenant audit viewing permissions must be tenant-scoped; reading platform-wide audits requires a separate permission.

The design passes when you can explain and prove these points:

1. A principal holds multiple memberships, yet each request uses only the permissions of the exact selected tenant.
2. Decision-affecting attributes have authoritative sources and protected mutation paths.
3. Tenant isolation and subject status conditions always take precedence over business permissions.
4. Reading, editing, approving, and exporting each have distinct conditions, including separation of duties and limits.
5. APIs, queries, concurrent updates, background jobs, and result downloads all have enforcement points.
6. Permission revocation, caching, and decision obligations have clear semantics.
7. Cross-tenant, missing-data, and state-change test cases produce expected outcomes.

The most important takeaway of this practice lab is turning "correct tenant" into a verifiable condition across every access path. ABAC provides a way to express permissions via attributes; design security still depends on attribute sources, administrative scope, and the application actually enforcing decisions.
