# Managing Policy Exceptions with Approval and Expiration

In a shared cluster, protective policies keep teams operating under a consistent baseline: restricting container privileges, blocking host access, controlling images, isolating networks, capping resources, and scoping namespace permissions. However, certain infrastructure workloads or transition scenarios may require temporary exceptions. For instance, a network agent might need `hostNetwork`, a node observability tool might need read access to part of the host filesystem, or a legacy workload might need extra time to migrate to signed images.

Exceptions can be necessary, yet without clear scope, accountability, approval, expiration, and revocation, they easily turn into permanent bypasses that weaken the cluster's entire baseline. Effective exception management must answer: who is requesting it, why the current policy blocks the workload, which workloads are affected, what risk is being accepted, who approved it, what compensating controls apply, and when the exception automatically expires.

## 1. Baselines and Exceptions Serve Different Purposes

A baseline is the default set of rules applying to workloads across the cluster or a group of namespaces. For example:

- Disallowing `privileged: true` in application namespaces.
- Disallowing `hostNetwork`, `hostPID`, `hostIPC`, or arbitrary hostPath mounts.
- Requiring non-root containers, dropping Linux capabilities, and using appropriate seccomp profiles.
- Allowing images only from approved registries.
- Requiring CPU/memory requests and resource limits.
- Enforcing NetworkPolicies to restrict traffic flows between teams.
- Limiting ServiceAccounts and RBAC permissions according to least privilege.

An exception is a narrowly scoped decision allowing a specific workload or group of workloads to deviate from a specific rule under defined conditions. An exception must not invalidate the entire namespace or cluster baseline.

| Baseline | Controlled Exception |
| --- | --- |
| Applies by default to a defined group of workloads | Applies only to explicitly named subjects and rules |
| Remains active continuously until policy changes | Has a start date, expiration date, and revocation conditions |
| Governed by platform/security owners | Requires accountable requester, owner, and approver |
| Defines the minimum protection level | Documents justification, risk, and compensating controls |
| Changed through policy governance | Re-reviewed before renewal or scope changes |

An exception is not a substitute for policy. It is a bounded risk decision requiring evidence and auditability.

## 2. When Should an Exception Be Considered?

A request should be considered only after the team identifies the specific rule blocking the workload and presents valid technical or operational reasons.

| Scenario | Example Request | Questions Before Approving |
| --- | --- | --- |
| Infrastructure workload needing node access | CNI or node monitoring needs `hostNetwork` | Can a narrower CNI/agent interface be used? Can node pools and ports be restricted? |
| Reading host data | Log collector needs to mount a specific log directory | Can a log pipeline or a read-only mount on the exact path be used? |
| Legacy app not yet compliant | Image does not yet support non-root | Is there a rebuild plan, owner, and migration deadline? |
| Migration or incident response | Extra privileges needed briefly | Who monitors it, what actions are permitted, and how is access revoked afterward? |
| Third-party integration | Vendor agent needs a specific capability | Does vendor documentation prove the need and how to minimize privileges? |
| Policy transition | Namespace needs time to update manifests | Are there milestones, tracking metrics, and an end date? |

Do not grant exceptions simply because a manifest was rejected or a team prefers not to update its pipeline. Before accepting risk, evaluate alternatives: sidecars, narrower APIs, centrally managed host agents, runtime sandboxes, minimal capabilities, or application updates.

## 3. What Information Should an Exception Record Contain?

A thorough record lets approvers understand exactly what is being relaxed and enables automated expiration checks.

| Field | Required Content |
| --- | --- |
| ID / ticket | Unique request identifier linked to a ticket or change record |
| Requester | Person or team submitting the request |
| Workload owner | Team accountable for operating the workload throughout the exception |
| Approver | Authority accepting the risk; separate from the requester |
| Policy reference | Name, rule, and version of the excepted policy |
| Scope | Specific cluster, namespace, workload kind/name, or selector |
| Requested permission | Specific field/capability/traffic/registry allowed |
| Business/technical reason | Justification, impact if denied, and why standard solutions cannot be used |
| Risk assessment | Assets potentially impacted, threat scenarios, and impact severity |
| Compensating controls | Mitigations such as dedicated node pools, firewalls, read-only mounts, alerts, or enhanced monitoring |
| Valid from / expires at | Start and expiration timestamps with explicit timezone |
| Review date | Milestone to review before expiration |
| Exit plan | Work required to return to the baseline |
| Evidence | Test results, vendor docs, logs, tickets, and sign-offs |

Records must never state merely "needs special permissions for the app to run." Specify the exact field relaxed, which object, which namespace, which node pool, and why less-privileged configurations cannot solve it.

### Scope Must Be Narrow

Order of preference when choosing scope:

1. A specific workload identified by kind/name and namespace.
2. A group of workloads carrying platform-controlled labels with tightly bounded selectors.
3. A dedicated namespace for infrastructure components, if every workload in it needs the same exception.
4. Cluster scope only when the function truly operates cluster-wide and carries matching senior approval.

Avoid broad selectors like `matchLabels: {team: platform}` if multiple teams can apply that label freely. Labels used to match exceptions must be protected via admission policies or metadata update permissions. If requesters can self-assign labels to enter a selector, the exception boundary is no longer trustworthy.

## 4. Approval Workflow and Separation of Duties

An exception workflow should have clear lifecycle states:

```mermaid
flowchart TD
    A[Request submitted] --> B[Platform validates scope and policy]
    B --> C[Security / risk review]
    C --> D{Approved?}
    D -->|No| E[Rejected with reason]
    D -->|Yes| F[Record approval and expiry]
    F --> G[Admission enforcement activates exception]
    G --> H[Monitor and review]
    H --> I{Renewal approved before expiry?}
    I -->|Yes| J[New expiry and evidence]
    J --> H
    I -->|No| K[Exception expires and is revoked]
    K --> L[Workload returns to baseline]
```

### Roles

- **Requester:** describes the need, workload, duration, and evidence.
- **Workload owner:** owns technical operation, compensating controls, and the exit plan.
- **Platform team:** validates scope, affected policies, enforceability, and cluster impact.
- **Security/risk approver:** evaluates risk and decides approval or rejection within authority.
- **Policy administrator:** implements the approved exception in the admission/policy engine.
- **Auditor/reviewer:** audits history, evidence, expirations, and process compliance.

In small teams, one person may hold multiple operational roles, yet requesters must never self-approve their own risk. Policy implementers should also not fabricate evidence that an exception was approved.

### Approval Steps

1. Requester submits a record with scope, policy reference, justification, and duration.
2. Platform verifies the policy actually blocks the workload, selectors are not overly broad, and alternatives were evaluated.
3. Security/risk owner evaluates threat scenarios, affected assets, and compensating controls.
4. Approver records the decision, conditions, expiration date, and evidence in the change management system.
5. Policy administrator deploys the exact approved exception object or policy rule.
6. Admission tests confirm in-scope workloads are permitted while out-of-scope workloads remain blocked.
7. Systems track expiration, alert ahead of expiry, and revoke when no valid renewal exists.

Do not implement exceptions from chat messages or labels added by requesters to namespaces. Admission must rely on an authoritative approval state.

## 5. Expiration and Lifecycle States

Exceptions must have a concrete expiration timestamp. "Temporary," "until migration finishes," or "until further notice" are not machine-verifiable deadlines.

A reference lifecycle:

| State | Meaning | Permitted Actions |
| --- | --- | --- |
| Draft | Record being prepared | Add scope and evidence |
| Pending approval | Awaiting authorized decision | Not treated as an active exception by admission |
| Approved | Approved and valid for the defined window | Admission allows the exact scope and policy rule |
| Active | Workload actively using the exception | Monitor, audit, and verify compensating controls |
| Renewal pending | Renewal requested prior to expiry | Existing exception remains valid only up to original `expiresAt` |
| Expired | Past expiration timestamp | Admission refuses continued application of the exception |
| Revoked | Revoked prior to expiry | Admission stops allowing immediately once revocation takes effect |
| Closed | Workload returned to baseline and evidence archived | Read-only history and audit |

### Choosing Duration

Keep durations as short as practical to complete the objective. For example:

- Incident response: a few hours or the duration of the incident window.
- Configuration migration: a few days or one sprint, with checkpoints.
- Vendor workloads: tied to confirmed contract or upgrade schedules.
- Long-term infrastructure exceptions: require periodic review and re-approval, never indefinite validity.

Every timestamp must include a timezone or use UTC format such as `2026-12-15T10:00:00Z`. Avoid date-only expirations without time if admission performs exact comparisons.

## 6. Kubernetes Does Not Automatically Expire Custom Exceptions

Kubernetes supports TTL on specific resource types, such as `ttlSecondsAfterFinished` on Jobs. However, there is no universal `expiresAt` field that automatically expires arbitrary policy exceptions, labels, annotations, RBAC bindings, or admission rules.

Putting `expiresAt` in an annotation or ticket stores only metadata. Without admission checking timestamps and a controller revoking expired rules, the exception can continue functioning past the documented date.

To enforce expiry reliably, combine:

1. **Exception registry:** stores state, scope, approver, and `expiresAt` in a controlled source.
2. **Admission enforcement:** before accepting an object, verifies the exception is Approved/Active, matches scope, and the current time has not passed `expiresAt`.
3. **Expiry controller/automation:** detects expired exceptions, transitions them to Expired, and removes or disables related bindings/rules.
4. **Alerting:** warns ahead of expiry, when controllers fail to run, or when expired exceptions are still in use.
5. **Audit trail:** preserves expired/revoked records for investigation and accountability.

Admission checks serve as a critical gate: if controller cleanup lags, admission must still reject new requests relying on expired exceptions. Cleanup controllers tidy configurations and statuses; do not rely solely on delayed object deletion.

### Illustrative Exception YAML Record

The following example illustrates a hypothetical custom resource used as an exception registry. `governance.example.com/v1` and `PolicyException` are not built-in Kubernetes APIs; they require an organization-deployed CRD, controller, and admission integration. The fields in `spec` represent an illustrative model and cannot be applied with `kubectl apply` unless a corresponding CRD is installed.

```yaml
apiVersion: governance.example.com/v1
kind: PolicyException
metadata:
  name: node-observer-hostpid-2026-12
  namespace: governance
spec:
  policyRef: restricted-host-namespaces
  rule: deny-host-pid
  scope:
    namespaces:
      - observability
    workload:
      kind: DaemonSet
      name: node-observer
  requestedBy: team-observability
  owner: platform-observability
  reason: "Node process metrics require host PID visibility"
  compensatingControls:
    - "Dedicated infrastructure node pool"
    - "Non-root container and drop all capabilities"
    - "Read-only root filesystem and RuntimeDefault seccomp"
  validFrom: "2026-12-02T08:00:00Z"
  expiresAt: "2026-12-16T08:00:00Z"
  reviewAt: "2026-12-12T08:00:00Z"
  exitPlan: "Replace host PID inspection with the approved node telemetry agent"
status:
  phase: Approved
  ticket: SEC-4821
  approvedBy: security-on-call
  approvedAt: "2026-12-02T08:00:00Z"
```

In production systems, `status` should be managed via a status subresource by an authorized workflow/controller; requesters should only create or update request fields in `spec`. Never trust `approvedBy` if requesters can write or modify it. Separate request creation permissions from approval and activation permissions; admission should trust only state written by an authorized controller or service account.

## 7. Admission Enforcement Must Validate Both Scope and Expiration

Admission policies are the proper gate to prevent new or updated objects from using invalid exceptions. An exception is valid only when all conditions hold:

- Policy reference matches the excepted rule.
- Namespace and workload kind/name or selector fall within scope.
- The exception was approved by an authorized identity.
- Current time falls between `validFrom` and prior to `expiresAt`.
- The exception has not been revoked.
- Required compensating controls remain present in the Pod spec or deployment environment.

Avoid broad wildcards unless strictly needed. If an exception permits `hostPID`, it must not inadvertently permit `hostNetwork`, `hostIPC`, `privileged`, or hostPath. Scope each rule to specific fields.

### Example Verification Logic

Admission logic can be expressed as:

```text
on Pod CREATE or UPDATE:
  find exception matching policy rule and exact workload scope
  if no exception:
    enforce baseline policy
  else if exception.status is not Approved/Active:
    deny request
  else if now < validFrom or now >= expiresAt:
    deny request
  else if exception is revoked:
    deny request
  else if required compensating controls are missing:
    deny request
  else:
    allow only the explicitly excepted fields
```

This is illustrative pseudocode, not direct syntax for a specific admission engine. ValidatingAdmissionPolicy suits conditions evaluated against the admitted object and configured parameter resources; it does not natively query arbitrary external exception registries or provide a real-time clock inside CEL expressions. When looking up approval state, comparing `expiresAt` against current time, or checking revocation state, use webhooks/controllers or a policy engine explicitly supporting external data and time evaluation. With Kyverno, Gatekeeper, or other solutions, verify exact data sources, caching, timeouts, and behavior when dependent APIs are unreachable; do not assume all engines behave identically.

### Fail Closed or Fail Open?

If admission cannot verify exception status due to a registry/API failure, the decision must match your threat model. For high-risk exceptions such as privileged mode, host namespaces, or sensitive hostPath mounts, failing closed is usually preferable: reject new objects until verification succeeds. However, operate the registry with HA, short-lived caches, and runbooks so a governance outage does not halt all deployments.

Never cache Approved states indefinitely. Caches require short TTLs and handling for exceptions revoked or expired while cached entries remain live.

## 8. Compensating Controls Must Mitigate the Specific Risk

Compensating controls are not a generic checklist. They must directly reduce the threat scenarios introduced by relaxing the policy.

| Exception | Primary Risk | Applicable Compensating Controls |
| --- | --- | --- |
| `hostNetwork` | Expands node network and host port access | Bind specific interfaces/ports, host firewall, CNI host policies, dedicated node pool, endpoint authentication |
| `hostPID` | Visibility into node processes and metadata | Non-root, drop capabilities, seccomp, restrict proc access, dedicated node pool, audit |
| `hostPath` | Read/write access to node filesystem | Mount exact path, read-only, avoid `/`, `/proc`, `/sys`, `/dev`, and runtime sockets |
| `privileged` | Broad kernel/device privileges | Replace with minimal capabilities; if impossible, dedicated cluster/node pool and enhanced monitoring |
| Egress policy exception | Workload can call out-of-scope endpoints | Specific FQDN/IP/port, egress proxy, DNS logging, TLS, and alerts |
| Registry exception | Risk of running unapproved images | Digest pinning, image scanning, signature verification, namespace restriction, and expiration |
| RBAC exception | Expanded API permissions | Specific resources/verbs, namespace scope, binding expiration, and API audit logging |

Compensating controls must be backed by tests or evidence. Stating "configure firewall" is insufficient; specify which rule restricts which port, on which node pool, and who verified it.

## 9. Renewals Must Be Fresh Decisions

Exceptions must not auto-renew merely because workloads still use them. Ahead of expiration, alert the owner and approver to re-evaluate:

- Does the original reason still exist?
- Is a compliant application version or alternative solution ready?
- Do scope and compensating controls remain accurate?
- Have there been incidents, threat model changes, or updated baseline policies?
- Is the renewal period short enough and backed by a concrete exit plan?

Renewals must record the approver, timestamp, updated justification, and new expiration. Never backdate `expiresAt` or reuse old approvals without a new audit record.

Without a renewal decision before expiration, the exception must expire. New or updated workloads must conform to the baseline. For running workloads, define the enforcement policy: admission can block Pod replacements/rollouts using the excepted config while old Pods continue running. Therefore, the expiry controller should raise tickets/alerts and trigger the approved migration or workload retirement plan.

## 10. Revocation and Handling Running Workloads

Revoking an exception means more than deleting an annotation. Know which workloads rely on the excepted permission and what happens when it is withdrawn.

Revocation procedure:

1. Mark the exception Revoked/Expired in the authoritative registry.
2. Admission stops accepting new Pods or updates relying on that exception.
3. Controller removes the policy binding/exception matcher or updates policy to restore baseline enforcement.
4. Identify running Pods that still violate the baseline.
5. Perform replacement rollouts, manifest fixes, or workload shutdown per plan.
6. Verify new Pods comply with the baseline and compensating controls are retired if no longer needed.
7. Archive evidence of revocation, actor, and completion timestamp.

Do not assume admission automatically deletes running Pods when an exception expires. Admission mainly evaluates incoming API requests. Checking existing workloads after policy changes requires controller/audit scans comparing live objects against the baseline to raise alerts or trigger remediation.

For high-risk exceptions revoked urgently, you may need to cordon nodes, isolate networks, or terminate workloads. Because such actions affect availability and data, an incident commander or authorized lead should decide per runbook.

## 11. Break-Glass: Emergency Exceptions

Break-glass is an emergency workflow granting temporary privileges or relaxing policies to restore service or prevent damage. It is not a shared account or a way to bypass auditing.

A break-glass workflow requires:

- An incident reason and incident ID.
- An individual actor identity authenticated with MFA.
- Minimal privilege scope targeting specific namespaces, workloads, or nodes.
- Very short expiration with automatic revocation.
- Complete logging of every API action and policy change.
- An observer or second approver when circumstances permit.
- Mandatory post-incident review within a set deadline.
- A plan to return workloads to the baseline and rotate credentials if needed.

If the process allows single-person activation when waiting for a second approver is impossible, enforce mandatory post-event audit, immediate alerts, and immutable logs. Never use break-glass to legitimize long-lived exceptions.

## 12. GitOps and Preventing Policy Drift

In GitOps environments, policy and exception records should be managed as versioned configuration. Changes require pull requests, reviews, approvals, and commit history. Controllers reconcile repository state into clusters.

Key principles:

- Store exception manifests in protected directories/repositories; separate merge rights from routine deploy rights.
- Prevent requesters from modifying `Approved` status in Git without proper review.
- Run CI policy tests to catch broad selectors, missing expirations, missing owners, or over-privileged exceptions.
- Reconcile cluster state against the GitOps source; alert on manual exceptions or policy drift.
- Use controllers to catch expired exceptions even if the repository has not yet been updated.
- On revocation, update both the GitOps source and registry state so controllers do not recreate the exception on the next reconcile loop.

Deleting an exception directly in the cluster while the GitOps repository still holds an Approved manifest allows the controller to recreate it. Conversely, updating only Git while admission caches or controllers lag can leave an exception active briefly. Procedures must define the authoritative source and maximum revocation latency.

## 13. Monitoring and Auditing Exceptions

Treat exceptions as operational objects with a lifecycle, not one-time approvals to forget.

Recommended metrics and reports:

- Total Active exceptions by policy, namespace, team, and risk level.
- Expired exceptions not yet fully revoked.
- Exceptions within 7 days of expiration.
- Pending or rejected renewal requests.
- Mean time from request to approval and from expiry to closure.
- Admission allows/denies triggered by exceptions.
- Policy registry or controller errors, stale caches, or fail-closed admission events.
- Workloads remaining non-compliant after exception expiration.

Audit records must answer: who requested, who approved, who implemented, which rule was excepted, which object used it, when it started/expired/revoked, and what evidence confirms the workload returned to baseline.

### Periodic Reviews

- Daily: check upcoming expirations, controller errors, and expired exceptions still in use.
- Weekly: owners confirm Active exceptions remain necessary and compensating controls work.
- Monthly or per governance cycle: security/platform review high-risk exceptions, broad selectors, and repeatedly renewed exceptions.
- Post-incident or major change: re-evaluate threat models and baseline policies.

Review cadence should reflect risk. Host namespace or privileged exceptions demand tighter oversight than a controlled egress endpoint exception.

## 14. Operational Example: hostPID Exception

Suppose the observability team needs `hostPID` for a DaemonSet collecting process metrics. The application namespace baseline rejects host namespaces.

**Request:** the team submits an exception specifically for DaemonSet `node-observer` in namespace `observability`, referencing rule `deny-host-pid`, explaining why node PID visibility is required, and providing a migration plan to a standardized node telemetry agent.

**Evaluation:** platform confirms `shareProcessNamespace` is insufficient because the agent must inspect host processes. Security requires running non-root, dropping capabilities, using `RuntimeDefault` seccomp, a read-only root filesystem, and dedicated infrastructure nodes.

**Approval:** the approver grants a 14-day exception, recording ticket, owner, expiration date, and review date. Admission permits `hostPID: true` only for that exact DaemonSet, namespace, and approved rule.

**Monitoring:** alerts fire 4 days before expiry. The owner demonstrates the replacement node agent collects required metrics in staging and production.

**Revocation:** the exception transitions to Expired/Revoked, admission rejects new Pod templates with hostPID, and GitOps updates the DaemonSet to remove `hostPID`. Controllers verify new Pods are Ready without hostPID; the record is closed while preserving audit history.

If the workload still needs hostPID after 14 days, the team must submit a renewal request with fresh evidence. Running workloads never auto-renew exceptions.

## 15. Troubleshooting Exceptions That Do Not Work or Do Not Expire

| Symptom | Possible Cause | Inspection Steps |
| --- | --- | --- |
| Workload still rejected despite Approved exception | Scope mismatch, wrong policy reference, start time not reached, or stale cache | Check admission response, registry record, namespace/kind/name, and timestamps |
| Out-of-scope workload permitted | Overly broad selector, requester-assigned label, or incorrect admission match | Check selectors, label edit permissions, and negative admission tests |
| Expired exception still allows Pod creation | Admission skips expiry check or Approved cache TTL too long | Check expiry checks, cache TTL, clock synchronization, and webhook logs |
| Controller deletes exception yet GitOps recreates it | Source manifest still holds Approved state | Check repository, reconcile events, and authoritative source |
| Old Pods keep running after exception expires | Admission checks only new API requests; no inventory/remediation scan | Scan existing workloads and run rollout/containment per runbook |
| Requester self-sets `approvedBy` and gets accepted | Admission trusts requester-controlled fields | Separate approve/activate permissions, verify identity, and trust only controller-managed registry |
| Admission rejects many workloads during registry outage | Fail-closed lacking suitable HA/cache/runbook | Check registry availability, webhook timeouts, cache TTL, and break-glass workflow |
| No evidence of who revoked exception | Audit logging or workflow omits actor/timestamp | Cross-check API audit logs, Git history, and tickets; add immutable audit trail |

General inspection commands:

```bash
# View existing namespaces and workloads
kubectl get namespaces --show-labels
kubectl get deployments,daemonsets,statefulsets,pods -A -o wide

# Inspect admission policies/bindings if the cluster uses this API
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings

# Inspect exception resources if a CRD is installed
kubectl api-resources | grep -i exception
kubectl get policyexceptions -A

# Inspect details of a workload rejected by admission or warned by policy
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
```

`policyexceptions` is an illustrative resource name; the actual name depends on your installed CRD/policy engine. Not every cluster has `ValidatingAdmissionPolicy` or an exception CRD. Check API discovery before running commands and inspect webhook/controller logs when verifying admission decisions.

## 16. Common Misconceptions

- **Putting `expiresAt` in an annotation expires the policy automatically:** incorrect. Admission must evaluate time and controllers/automation must revoke it.
- **An approved exception exempts all Pods in the namespace:** incorrect. Scope must be limited to specific workloads and rules.
- **Requesters can set `approved: true` themselves:** unsafe. Approvals must come from authorized identities/workflows.
- **Deleting the exception object is enough:** insufficient if GitOps recreates it, admission caches hold stale entries, or old Pods still run.
- **Admission revocation automatically deletes running Pods:** incorrect. Inventory scans and remediation are needed for existing workloads.
- **Renewal just means editing the expiration date:** renewals require risk review, evidence, and fresh approval.
- **Break-glass can skip auditing:** incorrect. Emergency access demands even stricter recording of actor, scope, duration, and post-incident review.
- **RBAC alone restricts dangerous Pod spec fields:** incorrect. Admission policies are required to inspect object contents.
- **Broader exceptions are easier to operate:** incorrect. Broad scope increases blast radius and obscures which workloads use the exception.
- **An expired exception means workloads are already safe:** incorrect. Verify new Pods comply with the baseline and old Pods have been replaced or handled.

## Self-Check

**Scenario 1:** A team requests `hostNetwork` for an entire namespace because one DaemonSet needs to bind node ports. Propose how to narrow the scope and apply compensating controls.

**Scenario 2:** An exception carries annotation `expiresAt: 2026-12-01T00:00:00Z`, yet Pods still pass admission on December 2. Which components might be missing or misconfigured?

**Scenario 3:** A requester creates an exception object with `approvedBy: security-team` and `status: Approved`. Why must admission not trust these fields if the requester can write them?

**Scenario 4:** An exception expired and admission rejects new Pods, yet old Pods continue running with `hostPID`. What steps complete revocation?

**Scenario 5:** GitOps keeps recreating an exception after an operator deleted it directly in the cluster. Which source must be updated, and how do you prove the exception is truly revoked?

**Scenario 6:** A critical incident requires immediate temporary access without waiting for standard approval. What must the break-glass workflow record and restrict?

Suggested Answers:

1. Grant the exception only to the specific DaemonSet using namespace, kind/name, or protected selectors; restrict node pool, ports/interfaces, host firewall, non-root, capabilities, and duration.
2. Annotations are only metadata. Admission may not evaluate expiry, the controller failed to revoke, caches haven't expired, clocks drifted, or policy matchers ignore the timestamp field.
3. Requesters could forge approvals. Separate request creation from approval/activation rights, verify identity, and trust only state written by authorized workflows/controllers.
4. Mark Expired/Revoked, block new Pods, update the GitOps source, roll out the DaemonSet without hostPID, verify old Pods are gone, and audit completion evidence.
5. Update the authoritative repository/source so controllers do not recreate the exception. Verify the registry, admission decisions, GitOps reconciliation, live Pod specs, and revocation audit records.
6. Record incident ID, individual actor/MFA, minimal scope and permissions, short duration, full action auditing, immediate alerts, observer if possible, post-incident review, and a revocation plan.

Effective exception management requires an owned and approved record, narrow scope, admission-enforced expiration, controller revocation, an audit trail, and a verifiable exit plan. Without valid renewal, workloads must return to the baseline; an exception persisting merely because nobody cleaned it up is a governance failure that must be detected and resolved.
