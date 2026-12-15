# Policy plane

## 1. What problem does the policy plane solve?

In an IAM architecture, the **policy plane** is the layer of responsibility dedicated to managing and using policies to determine whether an action is permitted in a specific context.

For example, someone is signed in and holds an expense approver role. The system still needs to know which documents they may approve, in which tenant, up to what limit, and whether they may approve documents they created themselves. Those conditions belong to access policy; successful authentication alone is not enough to answer them.

If every application hardcodes all conditions into `if` branches, the same rule can be implemented inconsistently. One service checks the tenant, another forgets; one updates the new limit, another still uses the old value. The policy plane makes policy responsibilities explicit and manageable.

This term describes a logical architectural layer, not necessarily a separate microservice. Policy management components can be centralized, while evaluation components sit next to applications or are embedded within them.

## 2. Distinguishing policy from authentication and business processing

A protected transaction typically requires distinct steps:

| Responsibility | Question | Example |
|---|---|---|
| Authentication | How was the calling subject or workload verified? | Checking session, token, and appropriate assurance level |
| Policy evaluation | Is the subject allowed to perform this action on this resource? | Allowing approval of documents belonging to a managed unit |
| Decision enforcement | Is the decision actually applied at the access point? | Blocking the request before changing document state |
| Business processing | How is the valid action executed? | Updating state and recording the approver |

The policy plane does not turn an unverified claim into truth. It needs input data from trusted sources and an enforcement point ensuring evaluation outcomes are respected.

Similarly, externalizing rules to a policy engine does not mean moving all business logic into it. Document calculations, transaction persistence, and consistency guarantees still belong in appropriate components. Access policy defines conditions under which execution is permitted, while business services are responsible for performing that action correctly.

## 3. Common roles

The following logical roles can be used to describe the design. An implementation may combine or separate them; names do not have to correspond to separate processes.

| Role | Common abbreviation | Responsibility |
|---|---|---|
| Policy administration | PAP — Policy Administration Point | Authoring, reviewing, and managing policy changes |
| Policy decision | PDP — Policy Decision Point | Evaluating requests against policies and input data |
| Decision enforcement | PEP — Policy Enforcement Point | Allowing, denying, or applying conditions at the access point |
| Information supply | PIP — Policy Information Point | Supplying attributes needed for evaluation from authoritative sources |
| Policy storage and distribution | Policy repository and distributor | Managing versions, publishing, and rollout state |

An illustrative diagram:

```mermaid
flowchart LR
    A[Policy Administration PAP] --> R[Approved version repository]
    R --> D[Policy distribution]
    D --> P[Policy evaluation PDP]
    I[Attribute sources PIP] --> P
    E[Enforcement point PEP] -->|Evaluation request| P
    P -->|Decision and conditions| E
    E -->|Execute only when permitted| S[Business resource]
```

The PEP usually sits on the request-handling path of an application, gateway, or service. In this description, it is the boundary between policy logic and actual actions, which does not mean all PEPs must belong to the same policy service.

Do not place the PEP only in the user interface. Hiding a button does not stop a caller from sending requests directly to the API. A gateway can check general conditions, yet the business service typically still needs resource-level checks that the gateway lacks sufficient data to understand.

## 4. Input contract of a decision

An evaluation request typically describes four groups:

```text
Subject: the acting principal
Action: the requested operation
Resource: the affected resource
Context: the context of the transaction
```

Illustrative example:

```json
{
  "subject": {
    "id": "user-demo-17",
    "tenant_id": "tenant-demo-a",
    "status": "active",
    "roles": ["expense_approver"]
  },
  "action": "expense.approve",
  "resource": {
    "id": "expense-demo-91",
    "tenant_id": "tenant-demo-a",
    "owner_id": "user-demo-22",
    "department_id": "department-demo-3",
    "state": "submitted"
  },
  "context": {
    "application": "expense-service",
    "correlation_id": "request-demo-05"
  }
}
```

This is an illustrative application schema, not a mandatory universal format. A real system may also need management relationships, limits, authentication assurance levels, or resource versions.

More important than field names is the **data source**:

- Subject identity must come from authentication mechanisms verified per the application's contract.
- Resource tenant, owner, and status must come from authoritative data, not by trusting client-declared copies.
- Roles, groups, and relationships must have sources, scope, and freshness suited to the decision.
- Actions must be mapped from server-side business operations, not allowing callers to rename them to a less restricted action.

If a request includes a `department_id` parameter, the system must not assume that value is the resource's actual unit. The client could send a unit they are allowed to manage while the resource belongs to another unit.

The policy plane must also distinguish the calling workload's identity from the user identity the workload represents. An authenticated workload does not automatically hold all permissions of the user; delegation context must be verified and scoped per flow.

## 5. Expressing rules without creating unintended permissions

An illustrative policy for approving a document might require all of the following simultaneously:

```text
Permit expense.approve when:
  subject is authenticated as required
  AND account is active
  AND subject's tenant matches the resource
  AND subject holds the approver role in the corresponding scope
  AND subject is authorized to manage the document's unit
  AND document is in submitted state
  AND subject is not the document creator
  AND document amount is within the applicable limit
```

If monetary amounts and limits are compared, the data contract must also define units and currency. A numeric value without clear semantics can lead to wrong evaluation even when the policy expression is syntactically valid.

Roles in the example provide coarse conditions; attributes and relationships narrow the specific scope. This is how models like RBAC and ABAC or relationship checks work together, rather than treating them as mutually exclusive choices.

Conflicting rules need a clearly defined combining mechanism. Do not assume an engine always defaults to deny-overrides, permit-overrides, or first-applicable. Actual semantics depend on the chosen model and configuration.

There should be a way to explain why a decision was made using appropriate reason codes. However, responses returned to external clients do not need to expose all internal attributes or policy structures.

## 6. Evaluation results must be enforced properly

An illustrative response from a PDP might contain:

```json
{
  "decision": "permit",
  "decision_id": "decision-demo-12",
  "policy_version": "expense-policy-7",
  "reason_code": "approval_conditions_satisfied",
  "obligations": [
    {
      "type": "record_approval_audit"
    }
  ]
}
```

An `obligation` in this example is a mandatory condition accompanying a permit decision, per the contract between PDP and PEP. If the PEP does not understand or cannot fulfill a mandatory obligation, it must not arbitrarily ignore it and proceed as an unconditional `permit`.

Not all engines use the same set of states. A system may distinguish permit, deny, not-applicable, and indeterminate. Applications must map them explicitly; for protected actions, errors or lack of a valid decision must not accidentally become a permit.

A processing skeleton might look like this:

```text
handleApproveRequest(request):
    subject = authenticateAndResolveTrustedSubject(request)
    resource = loadResourceInAuthorizedNamespace(request.resourceId)
    input = buildPolicyInput(subject, resource, action="expense.approve")
    decision = evaluatePolicy(input)

    requireSupportedDecision(decision)
    requirePermit(decision)
    requireMandatoryConditionsCanBeSatisfied(decision)

    performApprovalWithConsistencyChecks(resource, decision)
    recordRequiredAuditWithoutUnnecessaryIdentityData()
```

This is pseudocode illustrating responsibilities. It does not by itself solve atomicity between permission check, resource update, and audit logging; the system must design those guarantees according to the action's risk level.

### Avoiding time-of-check to time-of-use gaps

If the document changes owner, state, or amount after evaluation but before update, the decision may no longer hold. Services need mechanisms such as resource version checks, conditional updates, or transactional coordination to ensure the action executes against the permitted state.

Decisions should not be reused as a blanket pass for all resources. If an evaluation result is stored or passed along, bind it to the exact subject, action, resource, and relevant validity conditions.

## 7. Centralized or distributed evaluation?

Policy governance can be centralized while choosing where evaluation runs based on operational requirements.

| Model | Characteristics | Trade-offs to manage |
|---|---|---|
| Shared remote PDP | Applications send evaluation requests to a central service | Network latency, availability dependency, load, and scope of sent data |
| Sidecar / local PDP near application | A component near the application evaluates distributed policies | Policy freshness, configuration sync, and operating multiple instances |
| Embedded library | Evaluates inside the same process as the application | Version compatibility, library updates, and deployment consistency |
| Hybrid | Some decisions local, some requiring a central source | Needs clear contracts on authority and path-selection conditions |

A local PDP does not mean zero network dependencies: it may still need group data, relationships, or account statuses from a PIP. Conversely, a central PDP may use caches, so one cannot assume every decision uses the absolute latest data.

The choice should depend on decision type, freshness requirements, latency budget, and blast radius during failures. Do not compare only policy-expression evaluation time while overlooking the cost of fetching input data.

## 8. Policy lifecycle and version distribution

A policy change can open or close access across many applications. Therefore, the lifecycle should have clear steps:

```text
Author change
  → validate schema and semantics per contract
  → test permit and deny scenarios
  → review and approve per impact level
  → publish deterministic version
  → verify evaluation points received and activated it
  → monitor outcomes and handle rollback when needed
```

Versions must be specific enough to trace the exact content used for a decision. A mere `latest` label does not tell which ruleset an application applied at a given time.

Policy bundles must be protected for origin and integrity by design. Hashes help detect differing content, but a hash accompanying data from the same untrusted source does not by itself prove the bundle was authorized for release.

During distribution, incomplete loads or mixing part of a new configuration with part of an old one must be handled. Activating an entire verified version atomically helps avoid unintended hybrid states.

Rollbacks also need control. An older version might contain permissions that were since revoked; rolling back policy code should not accidentally restore all old permission states. Systems must separate evaluation-logic versions from active entitlement data and lifecycle events.

If multiple tenants have different policies, administrative permissions and version namespaces must preserve tenant boundaries. Someone permitted to edit one tenant's policies does not inherently gain permission to edit platform configuration or another tenant's policies.

## 9. Data freshness, caching, and permission revocation

A decision depends at least on policy and input data. Keeping fresh policy while using stale user groups can still yield outcomes that violate the desired state.

Types of caches must be distinguished:

| Cache type | Stored data | Risk when stale |
|---|---|---|
| Policy cache | Rules and evaluation configuration | New conditions or limits not yet applied |
| Attribute cache | Groups, account status, relationships | Continued use of changed permissions or statuses |
| Decision cache | Result for a specific set of inputs | Reused for a context no longer applicable |
| Claims in tokens | Snapshot of attributes at issuance time | Permissions changed while token still carries old values |

Decision caches need keys covering the factors that truly affect the outcome. Omitting tenant or resource from the key can cause one transaction's result to be mistakenly applied to another.

Cache expiration is not a promise of instant revocation. Acceptable lag must be defined alongside refresh, invalidation, or supplemental status check mechanisms. For sensitive actions, relying solely on stale claims in tokens may fail to meet system freshness requirements.

Do not extend allow-decision retention purely to cut PDP request volume without evaluating the impact on permission revocation. Cached deny decisions can also delay legitimate newly granted access; both directions must be understood.

## 10. Behavior under missing data or failures

The policy plane needs clear contracts when the PDP is unresponsive, PIP times out, policy bundles are unavailable, or evaluation results are invalid.

| Situation | Design question |
|---|---|
| Missing required attribute | Deny, request additional input, or fail with what error? |
| PDP unavailable | Are valid local policies available, and for which actions may they be used? |
| Policy too stale | What are the version age limit and stop-using behavior? |
| Mandatory obligation cannot be satisfied | How does the PEP block the action and record the outcome? |
| No applicable rule | By what contract does the application map the result? |

If a mode exists using pre-stored data or policies, its scope, lifetime, and applicable actions must be defined upfront. It is not a mechanism to auto-grant full access when central services fail.

Clearly distinguish "denied due to insufficient permissions" from "unable to complete evaluation" in operational data. Both can result in not performing the action, yet their causes and remediations differ.

Do not handle every error with a default value of `true`. Such behavior turns a dependency failure into an access control bypass.

## 11. Observability and governance of the policy plane itself

A decision event can record decision ID, correlation ID, action type, outcome category, policy version, duration, and bounded reason codes. Add identifiers or attributes only with clear purpose and appropriate access controls.

Do not log raw tokens, profiles, group lists, or sensitive resource data in every evaluation log. Decision explainability should be balanced against minimizing data copied into observability systems.

Useful metrics include evaluation error rate, PDP and PIP latency, active versions, policy bundle age, synchronization status, and count of unsatisfied mandatory obligations. Increasing denial rates must be viewed alongside policy changes and traffic; they do not automatically imply an attack or deployment bug.

The policy plane also needs IAM for itself: who can author, approve, publish, activate, and read evaluation data. Policy administration permissions can affect more resources than a single business entitlement, so clear scopes and change trails are required.

## 12. Common architectural mistakes

| Mistake | Consequence |
|---|---|
| Having only a PDP without a reliable PEP | Decisions are produced yet actions can still bypass them |
| Trusting client-declared owner, tenant, or roles | Callers can falsify evaluation inputs |
| Packing all permissions into one broad role claim | Cannot express resource scope and contextual conditions |
| Caching decisions while omitting input factors | Wrongfully permitting or denying transactions |
| Evaluating first then modifying resource without rechecking state | Gap between checked conditions and actual action |
| Updating policies without verifying running versions | Enforcement points may apply different rules |
| Ignoring unsupported obligations | Conditional decisions are turned into unconditional permits |
| Permitting by default when dependencies fail | Operational failures become access control vulnerabilities |

A policy plane with clear responsibilities helps organizations manage rules consistently, yet ultimate security depends on input data, enforcement points, and deployment lifecycles. The questions that must always be answerable are: **who decides, based on what data and version, and which component guarantees that decision is applied to the right action?**
