# Policy

In authorization, a **policy** specifies which subjects are or are not permitted to perform an action on a resource under defined conditions. Policy turns business requirements such as “only assigned individuals may approve invoices” into rules a system can evaluate and enforce consistently.

A policy is not merely a list of role names. It can consider roles, granted permissions, resource attributes, ownership relationships, tenants, business states, and authentication levels. It must also define behavior when no rule matches, data is missing, or multiple rules yield conflicting outcomes.

In an IAM platform, policy connects an authenticated identity to actual access rights. Passwords, MFA, sessions, or SSO establish evidence of the subject; authorization policy decides what that subject may do at request time.

After this lesson, learners can describe the inputs to an authorization decision, distinguish policy from enforcement mechanisms, read a policy example, and identify flaws that grant broader access than intended.

## 1. What question does a policy answer?

An authorization request is commonly represented as:

```text
Request = (subject, action, resource, context)
Decision = evaluate(policySet, Request, trustedData)
```

Where:

| Component | Meaning | Example |
|---|---|---|
| `subject` | Subject requesting access | User, workload, service with delegated authority |
| `action` | Action requested | `invoice.read`, `invoice.approve`, `invoice.export` |
| `resource` | Specific resource or set of resources | An invoice of tenant A |
| `context` | Context used for decision-making | Active tenant, timestamp, authentication level, access channel |

NIST describes ABAC as determining permission to perform operations by evaluating attributes of the subject, object, operation, and potentially environment against rules or relationships. This is one way of expressing policy, not a requirement that every application use the same language. [NIST SP 800-162 — ABAC Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)

A validly logged-in user can still receive a deny decision. For example, someone allowed to read invoices may not be allowed to approve them, and someone allowed to approve in tenant A may not have rights over the same resource type in tenant B.

Actions should also align with business semantics, not just HTTP methods. Two POST endpoints might perform “save draft” and “approve”; using the same generic permission for both blurs business distinctions.

## 2. Policy vs. role, permission, and UI checks

| Concept | Responsibility |
|---|---|
| Role | Groups responsibilities or permission sets, e.g., accountant |
| Permission | Capability to perform an action within a defined scope |
| Policy | Rules deciding whether a permission or access right applies to a specific request |
| Policy engine | Component evaluating rules against inputs |
| Enforcement point | Component blocking or allowing operations per the decision |
| User interface | Displays available actions to support user experience |

Hiding the “Approve” button does not protect the endpoint if a client can still send requests directly. Likewise, a `canApprove: true` value sent by the browser is not evidence the server should accept.

RBAC can express policy via user, role, and permission relationships. ABAC adds attribute-based conditions. Relationship-based control can check who is the owner, project member, or resource assignee. These models can be combined with clear intent.

Example:

```text
Role: accountant
Granted permission in tenant: invoice.approve
Policy on an invoice:
    right tenant
    invoice pending approval
    approver is not creator
    amount does not exceed granted limit
    authentication proof meets requirements
```

Having the permission is a necessary condition in the example, not a sufficient one. The policy also checks whether it applies to the current resource and context.

## 3. Basic components of a policy

A policy model typically needs to specify:

1. **Scope of applicability:** types of subjects, actions, and resources considered by the rule.
2. **Conditions:** relationships or attributes that must be satisfied.
3. **Effect:** allow or deny when the rule matches.
4. **Combining behavior:** handling when multiple relevant rules apply.
5. **Default:** behavior when no allow basis exists.
6. **Version and owner:** who is accountable and which version is active.

A policy may also require enforcement to carry a constraint, such as returning only permitted fields or issuing short-lived download links. Distinguish a mandatory condition of the decision from a hint used solely for UX.

For example, “allowed to view profile but must mask sensitive fields” is not enforced if the backend returns all data and merely hides fields in the browser. The data-returning component must enforce the restriction before data leaves the protected boundary.

Names like `ADMIN`, `SUPER_USER`, or `OWNER` carry no special power unless the system explicitly defines their meaning. Do not add an “admin is always allowed” branch to every policy if policy still requires tenant bounds or separation of duties.

## 4. Invoice approval policy example

Suppose a multi-tenant system requires:

- Subject must be active and hold approval permission in the target tenant.
- Invoice belongs to the exact server-verified tenant.
- Invoice is in pending-approval state.
- Approver is not the invoice creator.
- Amount and currency fall within the granted limit.
- Authentication context satisfies the approval operation's policy.

The representation below is a **self-defined illustrative YAML model**, not syntax guaranteed to run on XACML, Cedar, OPA, or a Java framework:

```yaml
id: invoice-approve
version: 1
target:
  action: invoice.approve
  resourceType: invoice
effect: ALLOW
conditions:
  all:
    - "subject.status == ACTIVE"
    - "subject.memberships contains context.tenantId"
    - "context.tenantId == resource.tenantId"
    - "subject.permissions[context.tenantId] contains invoice.approve"
    - "resource.status == SUBMITTED"
    - "resource.createdBy != subject.id"
    - "resource.currency == subject.approvalCurrency"
    - "resource.amount <= subject.approvalLimit"
    - "context.authenticationSatisfiesPolicy == true"
defaultDecision: DENY
```

`context.tenantId` here is the server-verified context, not just a client-sent `tenantId`. Accounts can belong to multiple tenants; the application must check membership and permissions for the active tenant.

`resource.amount`, `resource.createdBy`, and `resource.status` must come from trusted resource data. Do not use corresponding values in the approval request body if a client could modify them to satisfy conditions.

Comparing amounts requires consistent numeric types and units. Do not compare strings or compare an amount in one currency against a limit in another currency. Such data details directly affect policy semantics.

In an illustrative policy set containing only the allow basis stated above, the following cases evaluate as:

| Request | Expected outcome |
|---|---|
| Sufficient permission, right tenant, right state, not self-approving, within limit | Allow if all remaining conditions hold |
| Has permission but resource belongs to another tenant | Deny |
| Is the invoice creator | Deny per separation-of-duties requirement |
| Invoice already approved | Cannot re-approve via the same rule |
| Amount exceeds limit | Deny |
| Missing mandatory attribute or mismatched data type | Do not grant permission on undetermined data |

If another policy is later added for the same action, verify it does not open a path bypassing mandatory constraints. A condition in policy A does not automatically become a global guardrail for every policy B.

## 5. Attribute sources determine policy trustworthiness

A correct expression can still grant access erroneously if inputs are self-declared by the requester. Both the rules and their data sources must be governed.

| Attribute | Source to establish |
|---|---|
| Subject identity | Verified authentication result and identity mapping |
| Account status | Authoritative identity store or management service |
| Tenant roles and permissions | Currently effective grant data |
| Resource owner, tenant, state | Store or service owning the resource |
| Authentication timestamp and method used | Server-verified session or proof |
| Evaluation time | Server-side time source |
| Delegation relationship | Verified delegation proof and scope |

A validly signed token does not mean every claim may be used for every purpose. Check issuer, audience, proof type, and attribute meaning per agreement. A claim describing a job title is not automatically equivalent to permission to approve a resource type.

Attributes also have freshness. A user may have just had permissions revoked or a resource may have just moved tenants while a cache still holds stale state. Design must define acceptable latency and how authorization data is updated or invalidated.

Missing data should not be turned into a convenient value that makes conditions pass. For instance, a missing limit does not mean an unlimited limit; a missing tenant does not mean a system-wide shared resource.

Identifiers referenced in policies also need stability. If permissions are granted to a reusable name, a later holder of that name could inadvertently inherit the previous holder's rights. Use internal identifiers with clear lifecycles and scopes rather than relying solely on display names.

## 6. Who manages, evaluates, and enforces policy?

An authorization architecture can separate logical responsibilities:

| Component | Responsibility |
|---|---|
| PAP — Policy Administration Point | Manages and publishes policies |
| PDP — Policy Decision Point | Evaluates and produces decisions |
| PIP — Policy Information Point | Supplies attributes needed for evaluation |
| PEP — Policy Enforcement Point | Requests decisions and enforces them at the access boundary |

XACML uses the concepts PDP, PEP, and PIP to describe deciding, enforcing, and providing attributes. Separating responsibilities clarifies where actions must be blocked, even if the components reside in the same process. [OASIS XACML 3.0](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html)

```mermaid
flowchart LR
    A[Request with established subject] --> B[PEP at resource-protecting service]
    B --> C[PDP evaluates policy]
    D[PAP manages policy versions] --> C
    E[PIP or trusted attribute sources] --> C
    C --> F[Decision and accompanying constraints]
    F --> B
    B --> G[Block or execute operation within scope]
```

If the PDP returns “Deny” yet the controller still executes the write operation, the policy has no effect. Conversely, the frontend displaying “unauthorized” does not prove the backend has a PEP in the right place.

Not every request must call a remote PDP server. Policies can be evaluated in a library, sidecar, or centralized service. Deployment choices must weigh consistency, latency, availability, and data distribution; enforcement responsibility must always exist.

A gateway can check coarse permissions before routing, but the resource-owning service typically still needs to check specific objects and business state. A gateway seeing only a URL often cannot tell who created an invoice or whether it is already approved.

## 7. Outcomes are not just a boolean value

An engine may distinguish allow, deny, no applicable policy, or unable to evaluate. For example, XACML has `Permit`, `Deny`, `NotApplicable`, and `Indeterminate` outcomes; combining rules are specified in its model.

For applications consuming decisions, ask: **Which exact outcome actually permits this operation?**

| Situation | Handling under the example's safe model |
|---|---|
| Clear allow outcome and mandatory constraints met | Execute within scope |
| Deny outcome | Do not execute |
| No policy for a new action | Do not implicitly grant permission |
| Missing data or evaluation error | Do not convert into allow |
| Engine unresponsive | Handle service error or deny per contract; never skip check |

OWASP recommends deny by default and checking permissions on every request. Practically, every granted right needs a basis, and a single missed access path can undermine controls on all other paths. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

An application may return a step-up-required status when authentication strength is insufficient. That status must not be treated as permitting the sensitive action. After additional authentication, re-evaluate using current data and state.

If a decision carries mandatory requirements such as masking fields, the PEP must fulfill them before returning data. Do not ignore the requirement simply because an “Allow” value appears elsewhere in the response.

Messages to clients should not expose full policy contents, sensitive attributes, or resource existence. Usage of 403, 404, or business error codes must align with non-disclosure requirements and the API contract.

## 8. Multiple applicable policies: combining rules must be defined

Suppose two rules exist:

```text
Policy A: anyone with invoice.approve permission may approve.
Policy B: creators may not self-approve their own invoices.
```

If a creator also holds the approval permission, the two rules yield conflicting outcomes. The system needs explicit combining rules, independent of which policy happens to be read first from the database.

Some models use deny-overrides, permit-overrides, or ordered evaluation. Specific names and behaviors depend on the engine; never take knowledge from one tool and blindly apply it to all others.

For example, Cedar has deny-by-default semantics where any matching `forbid` policy overrides matching `permit` policies. This is Cedar's defined behavior, not an automatic rule of every policy language. [Cedar — Policy Effects](https://docs.cedarpolicy.com/policies/syntax-policy.html#effect)

Even when choosing deny-overrides, understand how the engine handles errors and missing attributes. A “no self-approval” condition failing due to missing `createdBy` must not let a broad allow branch bypass the business requirement.

Mandatory constraints such as tenant boundaries, account state, and separation of duties must be checked on the **final decision**, even when exceptions or privileged roles exist.

## 9. Enforcement at the resource and avoiding timing bugs

An illustrative processing flow for the approval action:

```text
subject = resolveVerifiedSubject(request)
tenantContext = resolveAuthorizedTenant(subject, request)
resource = loadAuthorizationRelevantInvoiceData(request.invoiceId)

decision = evaluatePolicies(
    subject,
    action = invoice.approve,
    resource,
    tenantContext,
    verifiedAuthenticationContext
)

if no explicit allow permission:
    do not approve invoice

enforce mandatory decision constraints
update invoice conditionally on checked state and version
record appropriate audit result
```

Loading a resource to evaluate does not mean permission to return the whole resource to the client. Read only necessary data through a controlled internal path, and never disclose protected data before the decision.

### Checked, then data changes

For example, at 10:00:00 the policy allows approval because the amount is within limit. Before the write commits, another request increases the amount. If the approval write does not check state or version, it may approve an invoice different from the data evaluated.

This is the time-of-check to time-of-use problem. Transactions, locks, or conditional updates on version and state may be needed depending on architecture. A valid decision on a stale snapshot does not protect an operation running on new data.

### Lists, exports, and bulk operations

Policy must carry consistent meaning across reading one object, searching lists, exporting files, and bulk operations. Do not filter permissions only on the detail screen while an export endpoint returns all data from other tenants.

Query scoping can be pushed into the data layer to fetch only permitted records. Ensure filters implement exact policy semantics, including pagination, result counts, and sensitive fields; do not merely filter a few elements after data has left the protected boundary.

## 10. Caches, tokens, and permission freshness

A decision depends on multiple pieces of data. Caching solely by `subjectId` easily causes a decision for one action or resource to be reused for another.

A cache key, if used, must reflect influential inputs and appropriate versions, such as:

```text
subject + entitlementVersion
action
resource + resourceAuthorizationVersion
tenantContext
relevantAuthenticationContext
policyVersion
```

This list is a design suggestion, not a guarantee that concatenating these fields makes caching automatically correct. Time-based, relational, or dynamic state conditions further bound decision lifetime.

Someone whose rights were just revoked may still carry an unexpired token holding old rights. The system must define where freshness is checked, acceptable latency, and required synchronization or revocation mechanisms. A valid token signature does not update grants that changed after issuance.

For workloads calling on behalf of users, distinguish service identity, user identity, and delegation scope. Do not trust an arbitrary `userId` header from an internal network to infer permissions. At the same time, do not use a service's broad permissions to fulfill every user-submitted request.

Reviewing permissions is also part of the account lifecycle: switching organizations, changing jobs, ending delegations, or disabling identities can require fresh policy data. Do not evaluate permissions only at initial login and keep them indefinitely in the session.

## 11. Policy is a product requiring lifecycle management

A policy change can open permissions for many accounts simultaneously. Treat it as an impactful change, whether policy lives in code, a database, or a separate configuration store.

A workflow may include:

1. Describe business requirements and mandatory constraints.
2. Identify owners, scope, and attribute sources.
3. Author policy with clear schemas, data types, and combining semantics.
4. Test both permitted scenarios and scenarios that must be blocked.
5. Review permission changes and release traceable versions.
6. Deploy, monitor decisions, and track user impact.
7. Revoke expired exceptions and update per the entitlement lifecycle.

Do not allow users who merely hold application usage rights to modify policies or their own permission sources. Authoring, approving, and publishing policies should be separated when risk warrants it.

A privileged exception must specify who can use it, for which actions, in which scope, and when it expires. Do not turn an unaudited bypass flag into the default emergency-support mechanism.

A rollback is also a permission change. If an older version contained rights revoked due to an incident, reverting to that version can reopen invalid permissions. Review the restored content, not merely whether the system can load the old file.

## 12. Verifying and auditing decisions

Policy tests must cover denied requests, missing data, tenant boundaries, and state changes. Tools like OPA provide policy testing mechanisms, yet evaluating an expression must still pair with integration tests at the enforcement point. [Open Policy Agent — Policy Testing](https://www.openpolicyagent.org/docs/policy-testing)

For the invoice-approval example, invariants to verify include:

- Changing the resource ID does not grant permission in another tenant.
- A read permission is insufficient to approve or export data.
- Creators cannot self-approve when prohibited by policy.
- Missing status, limits, or mandatory data sources do not broaden permissions.
- Newly added unconfigured actions do not automatically gain permission.
- Direct endpoints, bulk jobs, and admin paths do not bypass decisions.
- Engine errors or unrecognized responses do not lead to executing the operation.
- Resource changes after evaluation do not commit an operation outside permitted bounds.

A decision event can record:

```text
decisionId: correlation ID
subjectReference: subject identifier suitable for auditing
action: invoice.approve
resourceReference: resource reference ID
tenantReference: verified tenant
decision: DENY
reasonCode: SEPARATION_OF_DUTIES
policySetVersion: evaluated version
occurredAt: decision timestamp
```

Do not log passwords, OTPs, bearer tokens, or full business documents into policy logs. Store enough to explain decisions while restricting data and read access by function.

An “Allow” log only shows that a decision was generated; it does not prove the operation executed successfully or that all accompanying obligations were applied. Cross-check both decisions and business outcomes during investigations.

Policy is effective when rules are sound, data is trustworthy, and every protected access path enforces the corresponding decision. Missing any one of those three parts, even a detailed policy document may fail to uphold the permission boundaries the system intends.
