# Policy decision point

## 1. What is a Policy decision point?

A **Policy Decision Point (PDP)** is the component that evaluates access policies based on subject, action, resource, and context to render an authorization decision.

For example, an API receives a request to approve an invoice. The user has logged in successfully, yet the system still must know whether that person is allowed to approve this invoice. The PDP may evaluate roles, tenant, approval limits, invoice creator, and transaction status before returning an outcome.

PDP is a **logical role in IAM architecture**. It can be deployed as a separate service, a sidecar component running alongside an application, or a library inside the application. Having a PDP does not mandate that every request traverse a single central server.

The core point is separating policy evaluation responsibility from receiving requests and performing actions on resources. A decision holds protective value only when enforced properly by the enforcement component.

After this lesson, you will be able to explain PDP responsibilities, distinguish it from related components, design trustworthy evaluation contexts, and recognize risks with caching, failures, or data changing after a decision.

## 2. PDP in the authorization actors model

Authorization architectures commonly use the following names to divide responsibilities. One product may fulfill multiple roles, yet boundaries must stay clear in design and operations.

| Component | Responsibility | Example |
|---|---|---|
| Policy Administration Point — PAP | Manages creating, editing, approving, and publishing policies | Tool publishing invoice approval policy versions |
| Policy Decision Point — PDP | Evaluates policies against input data to produce a decision | Determines whether a user may approve a specific invoice |
| Policy Information Point — PIP | Supplies attributes or info serving evaluation | Source of approval limits, tenant relationships, and account status |
| Policy Enforcement Point — PEP | Blocks or allows operations per decisions and related conditions | Middleware or business code before updating an invoice |
| Identity Provider — IdP | Supplies authentication results and identity info per trust relationships | Organization’s login and MFA system |
| Business resource or service | Stores data and executes protected actions | Invoice management service |

### 2.1. PDP differs from PEP

The PDP answers the question “is this request permitted?”. The PEP is responsible for applying the answer to the actual execution path.

If the PDP returns deny yet the API still updates the database, the policy is not enforced. If another endpoint accesses the same resource without passing through permission checks, that endpoint can create a bypass path even when the PDP works accurately.

The PEP must also supply accurate context and enforce conditions accompanying decisions. Sending the wrong tenant or skipping resource-limiting conditions can render the evaluation result mismatched to the executed operation.

### 2.2. PDP differs from IdP

The IdP can confirm a user satisfied authentication methods. The PDP uses identity and related data to evaluate permissions for a specific request.

Successful MFA does not automatically allow viewing every resource. A valid access token is also insufficient to conclude every business action is permitted; the API must still check scope and applicable policies.

### 2.3. PDP differs from PAP and PIP

Permission to edit policies at the PAP can change how the PDP decides for many users. Permission to edit attributes at a PIP source can also alter outcomes, even if policy content does not change.

For example, someone not allowed to edit approval rules yet able to raise their own limit in the data source still has an escalation path. Protecting the PDP must go hand-in-hand with protecting policies and attribute sources it trusts.

## 3. Inputs to a decision

### 3.1. Subject, action, resource, and environment

An evaluation request typically has four primary groups of information:

| Group | Content | Example |
|---|---|---|
| Subject | Identity, status, roles, or relationships of the party to evaluate | Employee `emp_42`, belonging to tenant A, holding approver role |
| Action | Requested operation with clear semantics | `invoice.approve` |
| Resource | Identifier, type, and relevant attributes of the target | Invoice `inv_108`, tenant A, pending approval |
| Environment | Timing, authentication info, or execution conditions | Evaluation timestamp, verified authentication context |

Avoid using an ambiguous action like `write` if editing content, approving, and deleting carry different risks. Policies need sufficient semantics to distinguish critical actions.

### 3.2. Distinguishing users and executing workloads

An application may call an API on behalf of a user. In that case, the represented subject must be distinguished from the workload executing the call.

For example, the invoice service calls the payment service on behalf of `emp_42`. The decision may need to check both whether the invoice service is allowed to call that action and whether `emp_42` has permissions on the specific transaction.

Do not replace every request with a broadly privileged service account identity and drop user context. Conversely, a job running under its own permissions should not claim to represent a person merely because a client sent a `user_id` field.

### 3.3. Example evaluation context

```json
{
  "request_id": "req_739",
  "subject": {
    "id": "emp_42",
    "status": "active",
    "tenant_id": "tenant-a",
    "role_assignments": [
      {
        "role": "invoice-approver",
        "tenant_id": "tenant-a"
      }
    ]
  },
  "actor": {
    "id": "invoice-api-prod",
    "type": "workload"
  },
  "action": "invoice.approve",
  "resource": {
    "id": "inv_108",
    "type": "invoice",
    "tenant_id": "tenant-a",
    "status": "pending",
    "created_by": "emp_17",
    "amount": 12000000,
    "currency": "VND",
    "version": 7
  },
  "approval_limit": {
    "amount": 20000000,
    "currency": "VND"
  }
}
```

This is an illustrative data contract, not a mandatory format of a product. In actual implementations, fields must come from verified sources. The PDP may fetch some attributes itself via PIPs rather than receiving everything from the PEP.

JSON having `status: active` does not prove the account is active. What decides is who established that value, how the source was authenticated, and whether the data is fresh enough for the action under consideration.

## 4. Data trustworthiness matters as much as policy content

### 4.1. Do not let clients decide authorization attributes

Values such as roles, tenants, limits, or resource owners should not be trusted merely because they appear in a user’s request.

For example, if an API lets a client send `resource.tenant_id` and forwards that value unchanged to the PDP, the caller can declare a tenant they are permitted to access while `resource.id` actually belongs to another tenant. An accurate decision on forged data still yields improper access.

The PEP must load or confirm resource attributes from authoritative sources. Subject attributes must come from verified authentication contexts and appropriate permission-management sources. If using token claims, both the token and claim semantics must be verified per design.

### 4.2. PIPs need authoritative sources and freshness requirements

Each critical attribute should have an authoritative source. HR systems may govern employment status; the invoice service governs invoice amount and status; provisioning workflows govern roles and limits.

It must be defined how stale data is allowed to be. A role copy from the previous day may be unsuitable for privileged operations needing fast revocation reflection.

If a required attribute is missing or a supplying source fails, the PDP must have a way to represent that condition. Do not substitute missing values with convenient defaults like “unlimited” or “active”.

### 4.3. Protect the path calling the PDP as well

The PDP needs to know who is allowed to send requests and supply which data types. If any client can impersonate a trusted PEP and send arbitrary roles, separating services fails to establish the desired security boundary.

Communication channels must be protected, callers authenticated, and usage scopes restricted. Decision responses must also bind to the exact request and context the PEP is processing.

The PDP often touches sensitive data during evaluation. Do not turn the permission-query interface into an oracle letting unauthorized parties enumerate accounts, resources, or internal relationships.

## 5. How does the PDP evaluate policies?

### 5.1. Combining roles, attributes, and relationships

The PDP may evaluate RBAC, ABAC, or resource-relationship policies, depending on the model.

- **RBAC** organizes permissions by roles, such as `invoice-approver`.
- **ABAC** evaluates attributes and context, such as tenant, limit, and resource status.
- **Resource relationships** identify creators, owners, or members of relevant scopes.

These approaches can be combined. Holding the approver role is one condition, yet tenant and whether the person is self-approving an invoice they created must still be checked.

### 5.2. Example invoice approval rules

Suppose the application has an illustrative policy:

1. The account must be allowed to operate.
2. The user holds the approver role in the exact tenant of the invoice.
3. The user may not self-approve an invoice they created.
4. The invoice must be pending approval.
5. The amount lies within the granted limit, with clear currency handling.
6. Authentication context must meet the operation’s requirements if specified by policy.

The logic can be expressed conceptually:

```text
If required data is missing or invalid:
    Do not produce an allow result

If account is not active:
    Deny

If lacking matching role in the resource’s tenant:
    Deny

If approver is also the invoice creator:
    Deny

If invoice status is no longer pending:
    Deny

If amount exceeds limit or currency condition is not met:
    Deny

If mandatory authentication condition is not met:
    Deny or return result requiring additional verification per system contract

If all necessary conditions are met:
    Permit with evaluated scope and constraints
```

This is policy-explaining pseudocode, not directly deployable code. Real systems must define data types, attribute sources, error handling, and rule-combining semantics.

### 5.3. Combining multiple policies requires explicit rules

One request may simultaneously fall under organizational, tenant, role, and resource policies. It must be defined how conflicts are handled when policies produce different results.

Do not default to “one allow rule is enough” if that breaks tenant isolation or separation-of-duties constraints. For example, general read permission should not inadvertently override a rule forbidding access to out-of-tenant resources.

A design may choose deny-overrides for mandatory constraints, or use another combining mechanism with defined semantics. What matters is that policy authors and enforcers interpret it identically, including when no rule applies.

## 6. Decision outcomes and enforcement conditions

### 6.1. More than a single boolean value

Some systems provide PEPs only permit or deny results. Other models additionally distinguish cases where no policy applies and cases that cannot be evaluated.

| Conceptual outcome | Meaning | Handling to define |
|---|---|---|
| Permit | Policy permits within evaluated context | PEP performs only the returned action and constraints |
| Deny | Policy denies | Do not perform the requested action |
| Not applicable | No matching policy to conclude for the request | Do not default to permit; apply system default rule |
| Indeterminate | Cannot evaluate fully, e.g. missing attributes or error | Do not treat as permit; handle error or escalate per design |

Exact names and structures depend on technology. The PEP must understand the contract of the PDP in use. If no valid permit decision is received, it should not perform the protected action.

### 6.2. Decisions can include constraints or obligations

A PDP may return scope-limiting conditions or obligations the PEP must carry out, such as checking resource version or recording trails required by the operation.

```json
{
  "decision_id": "dec_215",
  "request_id": "req_739",
  "decision": "permit",
  "policy_revision": "invoice-policy-42",
  "constraints": {
    "resource_id": "inv_108",
    "tenant_id": "tenant-a",
    "expected_resource_version": 7
  },
  "obligations": [
    {
      "type": "record_approval_audit"
    }
  ]
}
```

The response above is an example internal contract. The PEP needs mechanisms to enforce those fields; the PDP returning a constraint does not make the database automatically obey it.

If an obligation is mandatory and the PEP does not support or cannot execute it, do not ignore it and proceed as an unconditional permit. Recording audits beforehand or within the transaction must be designed per system requirements.

For list-reading operations, constraints may restrict tenants, data rows, or returned fields. The PEP must translate those limits into safe queries and data handling. Do not execute arbitrary code snippets or queries merely because they appear in a policy response.

### 6.3. Decisions must bind to the right request

A decision for `invoice.approve` on `inv_108` must not be reused for another invoice or a delete action. If subject, actor, resource, attributes, or context change, the old decision may no longer fit.

`decision_id` primarily supports correlation and auditing in this model. It does not become a bearer credential allowing anyone holding the ID to perform operations.

## 7. Coordination flow among PEP, PDP, and PIP

```mermaid
sequenceDiagram
    actor User as User
    participant API as API and PEP
    participant PDP as Policy Decision Point
    participant PIP as Trusted attribute source
    participant Store as Business resource
    participant Audit as Auditing
    User->>API: Request invoice approval
    API->>API: Verify authentication context and determine action
    API->>Store: Fetch required resource attributes
    Store-->>API: Resource data and version
    API->>PDP: Request decision with verified context
    PDP->>PIP: Fetch supplementary attributes
    PIP-->>PDP: Data per permitted source and scope
    PDP->>PDP: Evaluate applicable policy version
    PDP-->>API: Decision and related constraints
    alt Valid allow decision exists
        API->>API: Check and apply execution conditions
        API->>Store: Perform change with concurrency control
        Store-->>API: Transaction outcome
        API->>Audit: Record execution outcome linked to decision
        API-->>User: Return actual outcome
    else Denied or unable to evaluate
        API->>Audit: Record outcome per policy
        API-->>User: Deny or return appropriate error
    end
```

The diagram illustrates one possible deployment. The PDP may already possess required attributes or use another retrieval method. Regardless of choice, which data is trusted and which PEP enforces results must be known.

A gateway may check permissions at the API route level, yet the application may still need a PEP close to data to evaluate specific invoices. Gateway checks should not be considered sufficient if the gateway lacks necessary business context.

## 8. When data changes after a decision

### 8.1. Risk between check time and use time

The PDP might permit approval when the invoice has a value of 12 million VND and version 7. Before the API writes the change, another request updates the amount to 120 million VND. If the API still uses the old decision, the actual operation no longer matches the permitted context.

This is the **time of check to time of use (TOCTOU)** problem—where data or conditions change between checking time and using the result.

### 8.2. Binding decisions to write conditions

One approach is performing conditional updates or appropriate transactions, checking resource version and status at write time. If the resource changed, the operation does not proceed with the old decision and instead reloads data and re-evaluates per design.

Versions must reflect changes capable of affecting policy. If the amount changes while the version does not, version constraints will not protect that case.

This mechanism addresses resource changes, yet subject permissions or policies can change at independent sources. The system still must define consistency models and acceptable windows between decision and execution, especially for high-risk operations.

### 8.3. Asynchronous jobs need their own policy

A request permitted to enter a queue is not necessarily permitted to execute hours later under all new conditions. It must be decided whether permissions are checked upon receipt, upon execution, or at both times.

If a job executes on behalf of a user, trustworthy delegation context and its limits must be preserved. Do not let a self-declared user field in a message become an authorization basis for a broadly privileged worker.

## 9. Centralized or distributed PDP deployment

| Deployment approach | Advantages | What must be managed |
|---|---|---|
| Shared PDP service | Single place to evaluate and observe many applications | Network latency, availability, interface protection, and tenant isolation |
| PDP running alongside application | Reduces network dependency per decision | Distributing policies, versions, and attribute data to each location |
| Embedded PDP inside application | Integrates directly into processing flow | Library upgrades, avoiding config drift, and missed enforcement points |

Centralized policy administration can pair with distributed evaluation. For example, the PAP publishes approved policy versions for multiple local PDPs to use. Policy bundle origins, update capability, version observability, and handling points that have not received new versions must be checked.

Do not pick an architecture based on latency alone. A fast decision relying on overly stale permission data may fail revocation requirements. A full central service that frequently goes unavailable can also disrupt valid operations.

## 10. Caching decisions and handling failures

### 10.1. Caches must reflect factors affecting decisions

Caching can reduce evaluation cost, yet a key containing only `user_id` and API path is usually insufficient.

Depending on policy, decisions can depend on:

- Subject identity and domain.
- Executing workload and delegation relationship.
- Action, resource, and tenant.
- Version of resource attributes, roles, or related permissions.
- Policy version.
- Authentication context and time conditions.

If a factor can change the outcome without being reflected in caching keys or invalidation mechanisms, the cache can return an invalid decision.

Cache lifetimes must match tolerance for stale data. Caching deny results also has impact: newly granted permissions may remain unusable until caches update.

Per-access obligations still must be executed when reusing cached results if the contract requires it. Do not skip recording an operation merely because the permit decision came from cache.

### 10.2. Revocation must consider the entire data chain

New state may pass through identity sources, PIPs, attribute caches, PDPs, and PEP caches. Tokens or sessions can also carry stale data.

When revocation is needed, you must know which layers hold info and when resources actually stop accepting access. A change at the source does not prove decisions at every PEP have changed.

### 10.3. When PDP or PIP does not respond

Timeouts, missing data, or evaluation errors are not allow results. For protected actions, the PEP must deny or defer when no valid policy-compliant decision exists.

Some architectures allow using confirmed fallback policies or data within explicit scopes and lifetimes. This must be risk-designed behavior, not automatically skipping checks when the central service fails.

Sensitive operations may need stricter conditions than low-risk ones. Error states must be clearly exposed to operations while avoiding leaking excessive resource info to unauthorized parties.

## 11. Policy governance and separation of responsibilities

Policies are components capable of altering access rights at large scale. Who may edit, who approves, which versions are published, and applied scopes must be governed.

A lifecycle may include drafting, evaluating relevant cases, approving, publishing, monitoring, and superseding as needed. Critical rules such as tenant isolation or prohibiting self-approval must be reviewed whenever changes could affect them.

Rolling back to a prior version must consider security changes made since then. Restoring an old policy version can inadvertently reopen revoked permissions or remove a new constraint.

Responsibilities commonly needing separation:

| Actor or team | Responsibility |
|---|---|
| Business or data owner | Defines permission semantics, resource scope, and business constraints |
| Policy administration team | Expresses, publishes, and manages policy versions |
| Application team | Supplies accurate context, implements PEPs, and enforces constraints |
| Attribute source owner | Ensures semantics, edit permissions, and data quality |
| Operator | Operates PDPs, PIPs, and distribution paths within assigned scope |
| Audit or security team | Reviews trails, risks, and exceptions per assignment |

An operator should not need permission to freely edit all policies just to view PDP status. Similarly, read access to logs does not implicitly include permission to alter attribute data or trust-source keys.

## 12. Auditing decisions and execution outcomes

A PDP may record that a request was permitted, yet the subsequent business operation may still fail because the resource changed. Conversely, if an application has a bypass path, actions may occur without corresponding decisions.

Two types of evidence must be distinguished:

1. **Decision evidence:** which PDP, which policy, which context or attribute references, and what evaluation outcome.
2. **Execution evidence:** which conditions the PEP enforced, whether the actual action succeeded or failed, and which resource was affected.

Identifiers like request ID and decision ID connect both sides. If a workload is involved, both executing identity and represented user must be preserved when appropriate.

Do not store passwords, full tokens, or all personal attributes in logs. References to protected attribute snapshots or minimal data sufficient to explain decisions may be used. Logs must be protected from unauthorized modification and deletion.

Useful operational signals include:

| Signal | Meaning to examine |
|---|---|
| Evaluation latency and timeouts | Is the PDP or attribute source slowing down access paths? |
| Error or indeterminate rates | Is there missing data, type errors, or source failures? |
| Policy versions at PDPs | Are any points evaluating under unexpected versions? |
| Attribute and cache freshness | Are revocations or permission changes reflected as required? |
| Decisions vs. business outcomes | Is there drift due to skipped conditions or changed data? |
| PEP coverage | Are there resource access paths not yet appropriately protected? |

An increasing denial rate does not prove the PDP is malfunctioning. It may reflect new policies or invalid access attempts. Root causes must be inspected before modifying rules to make metrics look cleaner.

## 13. Scenarios to verify during implementation

| Scenario | Expected behavior under illustrative policy |
|---|---|
| Right role yet invoice belongs to another tenant | Deny |
| Invoice creator also holds approver role | Deny self-approval |
| Client self-sends higher limit than source data | Do not trust self-declared value |
| Required attribute missing due to PIP failure | Do not permit using favorable default value |
| Amount changes after PDP permits | Write condition detects change and re-handles per design |
| PEP does not understand mandatory obligation | Do not execute as unconditional permit |
| Cache holds result for another resource | Do not reuse out of scope |
| Role revoked yet token or cache is stale | Reflect defined limits and revocation mechanism |
| PDP timeout | Do not automatically drop permission checks |
| Another endpoint or job accesses same data | Still has enforcement point and appropriate context |

This table is a design and integration verification guide. Real cases must adhere to the permission model, PDP–PEP contract, and requirements of the system being implemented.

## 14. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| “Having a PDP means resources are automatically protected.” | A PEP must sit on the access path and apply decisions accurately. |
| “PDPs only check roles.” | They can evaluate roles, attributes, relationships, and context. |
| “User completed MFA so the PDP must permit.” | MFA is authentication info; permissions still depend on action and resource. |
| “Data sent to PDP is trustworthy because it’s internal JSON.” | Source, supplying authority, and freshness of each data group must be checked. |
| “A Permit works for all subsequent calls.” | Decisions bind to specific context, scope, and conditions. |
| “PDP returns constraints so the application needs nothing further.” | The PEP must understand and enforce those constraints. |
| “Caching by user ID is enough.” | Action, resource, tenant, version, and context can alter outcomes. |
| “If PDP fails, let traffic pass to keep the system running.” | Without a valid decision, handle per designed safe failure behavior. |
| “PDP permitting means the transaction succeeded.” | Evaluation outcome and execution outcome are two distinct events. |
| “Centralizing policies requires centralized evaluation.” | Policies can be centrally governed and distributed to distributed PDPs. |

## 15. Key takeaways

- The PDP evaluates policies; the PEP enforces; the PAP manages policies; the PIP supplies information for evaluation.
- Decisions must rely on subject, action, resource, and context from trustworthy sources.
- Successful authentication or a valid token does not replace authorization on resources.
- Policy combination rules, non-applicable cases, and evaluation errors must be defined.
- Decisions may include constraints or obligations that the PEP must carry out fully per contract.
- Caches, stale data, and changes between check and execution can invalidate a decision.
- Architecture must maintain control points across all relevant access paths, including asynchronous tasks.
- Auditing must link policy decisions with actual actions and outcomes at resources.
