# ABAC for PAM

## 1. What Problem Does ABAC Solve?

Attribute-Based Access Control (ABAC) is an approach to making authorization decisions based on attributes of the subject, resource, action, and relevant context. Rather than only asking whether a user holds a role, the system evaluates whether current attributes satisfy the policy for a specific operation. This understanding aligns with the definition of ABAC in NIST SP 800-162. [NIST ABAC Guide](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).

In Privileged Access Management (PAM), ABAC can support questions such as:

- Is the on-call engineer allowed to restart the exact service they are responsible for?
- Is production access being activated within an approved change window?
- Are the current device and authentication assurance level suitable for the sensitive operation?
- Which account is used, on which resource, and for how long?

After this lesson, learners can construct an attribute set with clear provenance, express policies around PAM tasks, identify decision and enforcement points, and test missing data, attribute changes, and privilege revocation.

ABAC is an authorization model. It does not by itself provide MFA, a vault, a session proxy, workflow approvals, or revocation mechanisms. Those components supply data and enforce the conditions that the policy requires.

## 2. Scenario: Roles Too Broad for a Short Task

An belongs to the payment operations team and is currently on call. A change permits restarting only the `payment-worker` service on `app-pay-01` during a maintenance window.

If An holds a standing production-wide administrative role, the privilege far exceeds the task's needs. If the organization creates a new role for every combination of person, host, window, and task type, the role catalog can become unmanageable.

A hybrid design can use a role to establish that An may request the operations task group, and then use ABAC to check the specific work details: exact service, exact resource, exact change, exact time, exact device, and exact authentication level. When conditions are satisfied, PAM grants the restart capability bounded to the needed duration.

The desired outcome is sufficient privilege for the authorized task, not a general administrative session accompanied only by a promise that the user will stay within bounds.

## 3. Four Attribute Categories in a PAM Context

| Category | Example Attributes | Governable Sources |
|---|---|---|
| Subject | Identity, account type, responsible team, on-call assignment | IdP, HR system, on-call schedule, workload catalog |
| Resource / object | Tenant, service, environment, owner, sensitivity level | Asset inventory, cloud inventory, service management system |
| Action | Read status, open session, restart service, retrieve credential | PAM API or capability catalog |
| Context | Time, work request, device, authentication assurance, approval | Server clock, ITSM, device service, IdP, PAM workflow |

Categorization serves modeling; actual schemas may be organized differently. What matters is accurately defining the meaning, source, and usage of each attribute.

Do not name actions too broadly, such as `admin`, when status reading must be distinguished from configuration changes. Actions must map to actual capabilities on the target; if everything routes to the same unrestricted `root` account, granularity in the policy has not become granularity of privilege.

For multi-resource requests, every resource must be evaluated. One host belonging to the right team does not prove that the entire submitted list of hosts falls within the allowed scope.

## 4. ABAC and RBAC Can Work Together

RBAC determines privileges by role; ABAC uses attributes and conditions to decide a specific request. The two models are not mutually exclusive.

For example:

```text
RBAC:
  A user with the payment-operator role may request payment operations tasks.

ABAC:
  Only allow service.restart when the user is currently assigned,
  the resource belongs to the right service and tenant, the change is valid,
  the time falls within the approved window, and security conditions are met.
```

A role can also be an attribute in a policy. However, if a rule only checks `role == admin` and allows everything, calling it ABAC adds no restriction.

In AWS IAM implementations, one way to apply ABAC is matching principal tags against resource tags. This is an example of using attributes on a specific platform and does not mean every service or every PAM product supports the same set of conditions. [AWS ABAC Documentation](https://docs.aws.amazon.com/IAM/latest/UserGuide/introduction_attribute-based-access-control.html).

When moving from RBAC to a hybrid model, keep the purpose of each layer clear: roles define requestability, ABAC narrows each use, and target mechanisms enforce concrete privileges. Avoid creating multiple independent permitting layers where one layer can reopen privileges another layer aims to restrict.

## 5. Attribute Quality Is Part of the Security Boundary

A properly written rule can still grant wrong access if attributes are inaccurate, stale, or controlled by the requester themselves. Attribute governance must be designed alongside policy design, rather than treated as an afterthought after rules are written.

NIST SP 800-205 focuses on considerations when implementing attributes in access control systems. This lesson applies that approach by requiring every attribute used in PAM to have a definition, an authoritative source, and handling behavior when it cannot be verified. [NIST Guidance on Attributes for Access Control](https://csrc.nist.gov/pubs/sp/800/205/final).

An attribute contract should state:

- Name and meaning: what does `resource.environment` mean in the organization?
- Type and value domain: does it accept only `lab`, `staging`, `production`, or other values?
- Authoritative source and who has permission to modify it.
- Observation time, version, and freshness limits.
- Behavior when missing, invalid, inconsistent, or expired.

For example, `on_call` should not be a checkbox selected by the user on a form. It must come from a governed on-call schedule or assignment. `device_compliant` must also have a trusted source and expiration, not a self-asserted header.

Distinguish user-supplied data from verified data. A ticket ID entered by a user is an input for lookup; it is not yet proof that the ticket authorizes the work.

## 6. Example Normalized Input Schema

The following data illustrates server-constructed context after authentication and source reconciliation. This is not a payload whose values the client is allowed to decide in full:

```json
{
  "subject": {
    "id": "idp-lab:user-an",
    "type": "human",
    "status": "active",
    "roles": ["payment-operator"],
    "allowed_tenants": ["tenant-lab-a"],
    "on_call_services": ["payment"]
  },
  "action": "service.restart",
  "resources": [
    {
      "id": "asset-app-pay-01",
      "version": 12,
      "tenant": "tenant-lab-a",
      "service": "payment",
      "environment": "production"
    }
  ],
  "request": {
    "id": "PAM-LAB-902",
    "revision": 1,
    "service_name": "payment-worker",
    "requested_duration_minutes": 10
  },
  "context": {
    "change_reference": "CHG-LAB-082",
    "authentication_evidence_reference": "auth-lab-902",
    "device_evidence_reference": "device-check-lab-91",
    "approval_reference": "approval-lab-902"
  }
}
```

References in `context` must resolve to data verifiable against the policy. A string named `approval_reference` does not prove an approval exists, remains valid, or matches the required revision.

Tenant, service, and environment must be looked up from the resource catalog by normalized identifier. Do not trust client-sent resource attributes when the client could alter them to make conditions match.

With this schema, server time, change scope, and verification results are also needed. They are omitted to keep the example readable, not because they can be omitted from decisions when policies require them.

## 7. Decision and Enforcement Components

An architecture can separate responsibilities:

| Component | Responsibility in PAM Design |
|---|---|
| Policy Administration Point, PAP | Author, test, and publish policies |
| Policy Information Point, PIP | Supply attributes from governed sources |
| Policy Decision Point, PDP | Evaluate requests and attributes against policies |
| Policy Enforcement Point, PEP | Block or execute operations per results and mandatory obligations |

The PDP returning a result does not equal granting privileges at the target. The PEP must verify that the result belongs to the exact request, remains valid, and that accompanying obligations can be fulfilled.

```mermaid
flowchart LR
    U[Person or workload] --> E[PEP at PAM API or gateway]
    E --> D[PDP]
    I[PIP and attribute sources] --> D
    A[PAP and versioned policies] --> D
    D -->|Decision and limits| E
    E -->|Scoped privilege| T[Vault, proxy, or target system]
    E --> L[Grant and usage evidence]
```

These responsibilities can be implemented within the same product or across multiple services. What matters is that every controlled access path has an enforcement point. A UI hiding a restart button is not a boundary if the restart API still allows direct calls.

## 8. Building a Policy for a Specific Task

For the `payment-worker` restart example, policy intent could be:

```text
Allow service.restart request when:
  - subject is an active user and eligible to request payment operations;
  - subject is currently assigned to the payment service;
  - every resource belongs to an allowed tenant and the payment service;
  - change authorizes the exact resource, service, and action;
  - current time is within the change window;
  - approval matches the exact request and revision, satisfying separation of duties;
  - device and authentication evidence meet operation conditions;
  - requested duration does not exceed the allowed limit;
  - enforcement layer can bound the task and store mandatory evidence.
```

The 10-minute maximum in the example is a lab choice, not a universal standard. If a user requests 30 minutes, the system must deny, request adjustment, or propose a new scope per workflow; do not silently alter it and assume all parties agreed.

Conditions must match the same request. Do not combine a valid change for resource A with another approval for resource B to permit resource C.

Independent prohibitive conditions must also be defined: disabled account, out-of-tenant resource, or subject self-approving their own request when policy forbids it. An action-permitting rule must not accidentally override these constraints.

## 9. Evaluation Pseudocode for the PAM Example

The code below expresses business logic, not the syntax of a policy engine:

```text
function evaluateRestart(input, verifiedFacts):
    if not validSchema(input) or input.resources is empty:
        return DENY("invalid-request")

    if mandatoryFactsMissingInvalidOrStale(verifiedFacts):
        return INDETERMINATE("required-attributes-unverified")

    if input.subject.status != ACTIVE:
        return DENY("inactive-subject")

    if any resource is outside subject.allowedTenants:
        return DENY("tenant-boundary")

    if violatesSeparationOfDuties(input.request, verifiedFacts):
        return DENY("separation-of-duties")

    if input.action != SERVICE_RESTART:
        return NOT_APPLICABLE

    if not subjectEligibleForPaymentOperations(input.subject):
        return DENY("not-eligible")

    if not everyResourceMatchesAssignedService(input, verifiedFacts):
        return DENY("resource-scope-mismatch")

    if not changeCoversExactActionResourcesAndWindow(input, verifiedFacts):
        return DENY("change-scope-or-time-mismatch")

    if not approvalMatchesRequestRevision(input.request, verifiedFacts):
        return DENY("approval-not-satisfied")

    if not deviceAndAuthenticationMeetPolicy(input, verifiedFacts):
        return DENY("security-context-not-satisfied")

    if not durationWithinLimit(input.request):
        return DENY("duration-too-long")

    return PERMIT(
        exactResources = input.resources,
        exactService = input.request.serviceName,
        action = SERVICE_RESTART,
        maximumDuration = permittedDuration(input),
        obligations = [SCOPED_EXECUTION, DURABLE_AUDIT]
    )
```

`verifiedFacts` must be constructed from trusted sources. Function names do not substitute for actual checks. For example, verifying a change requires checking scope, status, window, and relationship to the work; merely seeing that a change ID exists is not enough.

The empty-list check is meaningful: an "every element is valid" expression can evaluate to true for an empty set in some implementations, but that must not turn into permission across all resources.

The pseudocode does not yet define how it combines with other policies. That part must be designed separately, especially when there are tenant, resource, action, and exception policies.

## 10. PDP Outcomes, Data Errors, and Policy Combining

A system can distinguish the following outcomes:

| Outcome | Meaning in This Lesson's Model | How the PEP Handles It |
|---|---|---|
| `Permit` | Policy permits with defined scope and conditions | Execute only when mandatory constraints and obligations are met |
| `Deny` | A condition does not permit | Do not grant access |
| `NotApplicable` | This policy does not apply to the request | Do not infer that access was permitted |
| `Indeterminate` | Cannot evaluate reliably due to error or missing data | Do not grant access until resolved |

This is a result model for design; concrete engines may represent it differently. PAM workflows may also have states awaiting approval or requiring additional authentication. Those states are not temporary permits to execute the task.

A policy-combining approach must be chosen. In this lesson's example, mandatory prohibitive conditions take precedence over permitting rules; grant only when an appropriate permitting result exists and no mandatory constraint is violated. Do not assume every engine or every rule set has this semantics.

Missing attributes must not default to the least restrictive value. If `environment` is missing, do not default to `lab`; if account status cannot be verified, do not default to active. Type errors must also be handled: the string `"false"` should not be interpreted as a valid boolean through permissive type coercion.

## 11. Enforcement Obligations: A Permit Decision Is Not Yet Effective Access

A decision may require conditions such as durable logging, duration limits, allowing only one task, or using a specific target account. If the PEP cannot enforce mandatory conditions, the decision must not be treated as an unconditional permit.

For restarting `payment-worker`, the execution layer can provide a constrained task instead of a general administrative shell. Arguments, targets, and privileges of the execution mechanism must be checked so the task cannot become a way to run arbitrary commands.

If PAM issues credentials for an account with very broad privileges, while the policy only allows restarting one service, it must be proven which mechanism prevents using the broader privileges. Policy text does not automatically reduce the privileges of an operating system account.

Scope across layers must also remain consistent. Permission to open a session to `app-pay-01`, permission to log into the target account, and permission to elevate privileges within the session are different checks. ABAC at the PAM gateway does not automatically configure policy on the target host without corresponding enforcement integration.

For evidence, define what must happen before granting access and what is finalized afterward. If durable storage is mandatory and the write operation fails, do not simply ignore the error and proceed with the task.

## 12. Attributes Changing Between Decision and Use

ABAC often uses dynamic data. Between decision and execution, a user may go off-call, a resource may change environment, or a change may be canceled.

The decision must be bound to the exact subject, request and revision, resolved resource set, action, policy version, and decision expiration. Attribute versions or snapshot references can be stored to explain the basis, while re-checking conditions that must still hold true at activation.

Do not allow a decision intended for one host to become permission on a group of hosts whose membership changes without re-evaluation. Similarly, if a capability name stays the same while its underlying permissions change, an old result does not prove the new scope was permitted.

For running sessions, define which events trigger revocation and which component enforces it. Ending an on-call shift does not automatically close all sessions unless a mechanism is implemented for that goal.

Distinguish decision lifetime, lease lifetime, and target process lifecycle. A background task can continue after a session closes; if the work requires handling that task too, appropriate policies and mechanisms are needed.

## 13. Caching and PDP Availability

Caching can reduce latency, but authorization results can only be reused within designed conditions. Caching by username alone is insufficient when decisions also depend on resource, action, device, time, and policy.

Cache keys and TTLs must account for factors that can alter outcomes: subject, scope, policy version, permission version, authentication context, and relevant conditional data. Do not retain a permit result longer than the mandatory bounds it depends on.

Upon critical changes, such as disabling an account or revoking a grant, it must be known which system invalidates cached results and what the actual latency is. Do not claim immediate revocation if enforcement nodes still use stale caches.

If the PDP or an attribute source fails, do not fall back to permitting all access. There can be waiting branches, denials, still-valid cached decisions within permitted bounds, or a separate emergency procedure. Each branch needs clear conditions and evidence.

Across multiple nodes, policy and data consistency must be checked. Two nodes running two different versions may return different outcomes for the same request; this is an operational issue requiring observation and reconciliation.

## 14. Governing Permissions to Modify Attributes and Policies

Permission to modify an attribute used in authorization can have an impact similar to permission to modify policies. For example, if a user can change `resource.environment` from `production` to `staging`, less restrictive rules for `staging` may be applied wrongly.

Control who can modify tenants, service owners, data classifications, eligible groups, and exception states. Record changes and evaluate affected grants rather than only protecting policy files.

A policy release process may include owners, reviews, scenario test suites, versioning, canary rollouts, and rollback plans. Policy editors should not create exceptions for themselves bypassing organizational accountability controls.

Shadow evaluation can be run to compare expected decisions against live traffic before enabling enforcement. However, shadow mode does not prove the target layer restricts tasks or revokes properly; those parts still require testing in an authorized environment.

Policies and attributes need sufficient documentation so others understand why a request is permitted. Too many overlapping rules with obscure names can make ABAC less explainable rather than more accurate.

## 15. Evidence for Audit and Investigation

A decision event should link to subject, resource, action, timestamp, policy version, involved rules, and reason code. For critical attributes, store source or evidence references needed to explain the decision at that time.

After the decision, it should link to the grant, target account, actual session or task, and revocation result. Logging `Permit` in the PDP does not prove the task ran; logging task success at the target must also be reconciled to confirm it was the authorized action.

Do not store passwords, full tokens, or private keys in policy logs. HR, device, and work attributes also need read access limits and retention periods aligned with purpose.

Signals to monitor include spikes in missing-attribute errors, unusual denials after policy releases, privileges persisting after revocation, and label edits immediately prior to privilege activation. Also monitor collection failures: missing decision logs do not automatically mean no privileged activity occurred.

## 16. Acceptance Test Suite in the Lab

Prepare authorized mock accounts, resources, and changes. Test both PDP decisions and actual privileges at the PEP/target.

| Scenario | Expected Outcome in This Lesson's Model |
|---|---|
| Right on-call person, right change, target, and window | Allow exact task within duration |
| Appropriate role but resource belongs to another tenant | Deny by tenant boundary |
| One host matches service, another host is out of scope | Do not permit entire request just because one host is valid |
| Empty resource list | Do not turn into wildcard or unrestricted scope |
| Missing or invalid environment value | Do not default to a less restrictive environment |
| Client self-sends on-call or compliant flag | Do not treat as verified attribute |
| Change exists but does not authorize restart | Do not grant access solely on ticket existence |
| Requester self-approves when policy forbids | Deny per separation of duties |
| Resource added after decision was made | Re-evaluate new revision |
| Capability changes permission content after decision | Do not use old decision for uncontrolled new scope |
| PEP cannot fulfill mandatory obligation | Do not grant unconditional access |
| Account disabled while cached result remains | Handle per verified revocation commitment |
| PDP or attribute source unresponsive | Do not automatically grant broader access |
| Direct API call bypassing UI | Equivalent authorization checks still apply |
| Lease expires while session is running | Actual behavior matches lifecycle design |

Test time and duration boundaries: just before, right at, and after allowed windows. Standardize handling of end boundaries and time zones across the system; do not let clients determine current time for policies.

Each test case should store normalized input, relevant source data, decision, actual privileges, and final outcome. Missing-data tests also need clear expectations rather than only writing tests for favorable requests.

## 17. Lab Exercise: Designing ABAC for a PAM Task

Select a lab task, such as reading status or restarting a service. Define a sufficiently narrow action and enforcement mechanism first, then select the attributes actually needed to authorize that task.

Write contracts for each attribute, author a policy with clear tenant boundaries and resource scope, and describe outcomes when data is missing or rules do not match. Define policy combining, enforcement obligations, duration, and re-check conditions.

Finally, execute test cases for valid requests, out-of-scope attempts, attribute tampering, and source failures. A satisfactory design ensures eligible users receive only required privileges, attributes are verified from appropriate sources, and decisions link to actual activity and subsequent revocation.
