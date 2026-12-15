# Configuration drift monitoring

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Monitoring attack surface** chapter. It explains how to detect when a system's actual configuration diverges from its desired state or security baseline. Drift can arise from manual changes, pipelines, autoscaling, provider updates, or unauthorized actions. Monitoring drift helps catch new exposures, excessive permissions, disabled logging, and changes that weaken security boundaries early.

## 1. What is configuration drift?

**Configuration drift** is the divergence between the currently effective configuration and the approved desired configuration. The desired state may be described in Infrastructure as Code (IaC), configuration management, policies, baselines, or another authoritative configuration source.

Drift can occur across multiple layers:

- Cloud resources: public access, security groups, routes, IAM policies, encryption, or logging.
- Operating systems: services, packages, firewalls, users, permissions, and runtime settings.
- Containers and orchestration: images, manifests, privileged mode, network policies, service accounts, and admission rules.
- Applications: debug mode, feature flags, endpoints, CORS, session, and authentication settings.
- Databases and storage: network bindings, account privileges, backups, retention, and access policies.
- Monitoring and security controls: auditing, alerts, agents, log forwarding, and endpoint protection.

Not every discrepancy is a risk. A change may be approved yet not yet reflected in the declarative source; an emergency change may be needed to restore service. Conversely, a small change such as opening an extra port, granting wildcard permissions, or disabling auditing can create a new attack path. Therefore, drift must be detected, correlated against change records, and assessed by impact.

## 2. Why is continuous monitoring needed?

Cloud and application environments change frequently. If configuration is reviewed only at release time, a subsequent modification can persist undetected for a long time.

| Drift source | Example | Risk |
|---|---|---|
| Manual change | Operator opens a port or public access via console | Creates an entry point outside the review process |
| Faulty pipeline | IaC module or deploy parameter changes unexpectedly | Multiple resources receive weak configurations |
| Modified permissions | Role granted broad administrative privileges | Increases blast radius of credentials |
| Autoscaling | New instances use an outdated template or differ from baseline | Part of the system lacks uniform protection |
| Provider update | Service defaults or behaviors change | Effective configuration differs from expectations |
| Disabled agent | Audit or security agent stops sending data | Loss of detection and investigation visibility |
| Orphaned resource | Public IP, DNS record, or bucket loses its owner | Unmanaged exposure point |
| Unauthorized action | Attacker modifies firewalls, logging, or IAM | Conceals activity and escalates privileges |

Drift monitoring narrows the window between when configuration changes and when the organization detects and handles it. It is an integral part of attack surface change monitoring.

## 3. Defining desired state and sources of truth

To detect drift, you must define which state is authoritative. Configuration may be described across multiple sources: IaC, policy-as-code, baselines, manifests, configuration management systems, and approved parameters. Designate the authoritative source for each asset type and establish conflict-resolution rules.

A desired-state definition should include:

- Asset, environment, and applicable scope.
- Monitored attributes and desired values or conditions.
- Version of the module, policy, or baseline.
- Accountable owner and change approver.
- Criticality and consequences if the attribute changes.
- Valid exceptions, scope, and expiration.
- How observed state is collected and results verified.

For example, a security group may be declared in IaC with ingress allowed only from a load balancer. Desired state must specify port, protocol, source, and target resource. Checking merely whether the security group exists will fail to detect an added `0.0.0.0/0` rule.

Do not treat Terraform state or declarative files as full proof of the running configuration. Collect observed state from actual APIs, agents, or the control plane and compare it against desired state. If an attribute cannot be observed, record the gap explicitly instead of assuming zero drift.

## 4. Ways to detect drift

### Periodic comparison

On a schedule, collect live configuration and compare against desired state. Cadence can vary by risk: public assets, IAM, networking, and logging require more frequent checks than lower-criticality assets. Balance detection latency, API cost, and system load.

### Event-driven monitoring

Ingest events from cloud audit logs, control planes, configuration management systems, or deployment platforms when changes occur. This rapidly detects actions like enabling public access, adding IAM permissions, or disabling logging. Reconcile events against current state to avoid alerting on stale events or changes immediately reverted.

### Agents and runtime observation

Agents on hosts, containers, or workloads can collect running services, packages, file permissions, processes, and settings. Protect agents, authenticate data sources, monitor heartbeats, and detect when agents are disabled or disconnected. Agent data does not replace cloud control-plane or network observation.

### Policy-as-code and admission control

Policies can check configurations in pull requests, pipelines, or at resource creation time. This prevents some drift prior to deployment. However, manual out-of-pipeline changes can still occur, so runtime state checking remains essential.

## 5. Drift monitoring architecture

A reference monitoring pipeline comprises desired-state sources, observed-state collectors, an evaluator, risk analysis, and a response workflow.

```mermaid
flowchart LR
    D[Desired state / IaC / Baseline]
    E[Change events / Audit logs]
    O[Observed state / Cloud API / Agents]
    C[Drift evaluator]
    R[Risk and exception context]
    A[Alert / Ticket / Response]
    D --> C
    E --> C
    O --> C
    C --> R --> A
    A -->|Approved remediation| D
```

The evaluator must normalize data before comparing. For example, list element ordering does not necessarily alter policy semantics; default values may be represented differently between APIs and IaC. Without normalization, the system generates excessive false positives. Conversely, over-normalization can obscure security-relevant differences such as source CIDRs, action permissions, or public access state.

Each drift finding should include asset, changed attribute, desired value, observed value, timestamp, actor or change source if known, risk level, evidence, owner, and handling status.

## 6. Classifying and prioritizing drift

Do not handle all drift in the same order. Prioritize based on asset, exposure, granted permissions, data, exploitability, and indicators of unauthorized change.

| Reference priority | Examples | Initial action |
|---|---|---|
| Urgent | Public database, wildcard admin permissions, auditing disabled on critical control plane | Verify immediately, restrict exposure or revoke permissions per response process |
| High | Administrative port widened, encryption disabled, service account given out-of-scope permissions | Assign to owner for prompt handling and track closely |
| Medium | Agent or log forwarding misconfigured across a group of workloads | Investigate root cause and remediate within SLA |
| Low / informational | Metadata not affecting policy or approved change not yet synced to declarative source | Update authoritative source and close finding with evidence |

These levels are illustrative; organizations must define their own criteria, SLAs, and escalation workflows. If drift appears attacker-induced, treat it as a security incident: preserve evidence, identify the actor, inspect related changes, and evaluate potential credential compromise.

## 7. Distinguishing legitimate drift from unauthorized drift

A change may be legitimate when backed by a change request, owner, approval, and expiry. To distinguish them, combine:

- Audit events: which principal made the change, from which source, and when.
- Change records: corresponding ticket, pull request, deployment, or emergency change.
- Desired state: commit or baseline version in effect at the time of change.
- Exception register: exceptions, approvers, and expiration dates.
- Observed state: current configuration following the change.

Do not automatically dismiss drift simply because the actor is an administrative account. Valid accounts can be compromised or misused. Cross-check against approved changes and action scope.

If an emergency change is accepted, record the rationale, actor, impact, compensating controls, and deadline to return to baseline. Once resolved, update the declarative source if the change is permanent or restore configuration to the desired state.

## 8. Responding to and remediating drift

The response workflow should include these steps:

1. Verify the finding and collect effective configuration alongside audit evidence.
2. Determine whether the change was approved and check for signs of intrusion.
3. Assess affected assets, data, permissions, and attack paths.
4. Select an action: restore desired state, create a time-bound exception, isolate the asset, or escalate to incident response.
5. Apply changes through a controlled configuration source and record the approver.
6. Collect new observed state, re-run the evaluator, and verify the finding is resolved.
7. Update tickets, owners, exceptions, and lessons learned to prevent recurrence.

Do not auto-remediate every drift without context. A new firewall rule may support an approved production change; automatically deleting it can cause an outage. Conversely, unauthorized public access may demand urgent action. Auto-remediation is appropriate only when assets, desired state, execution permissions, rollbacks, and impacts have been thoroughly tested.

## 9. Example: detecting a bucket opened to public access

A bucket storing internal reports is declared private in IaC. An operator modifies the policy via the console to allow public reads for temporary file sharing. The drift system receives the policy-change event, re-reads the effective policy, and compares it against desired state.

**Finding:** `public_access` attribute changed from `disabled` to `enabled`; the asset contains internal data; no matching change request or exception exists. Priority escalates because the data is externally reachable.

**Response:** verify data scope and access history, contact the owner, disable public access per the approved emergency workflow, revoke any shared URLs or credentials if present, inspect access logs, and assess whether data was downloaded. Afterward, re-verify the effective policy, update the ticket, and review permissions allowing bucket modifications.

Example drift record:

```text
asset: internal-report-bucket
property: public_access
desired: disabled
observed: enabled
source: cloud-control-plane-event
change_actor: operator-account
change_record: not_found
data_classification: internal
risk: high
action: verify_access_logs_and_restore_private_policy
owner: storage-platform-team
```

This record is illustrative. In practice, verify inherited policies, higher-level public access blocks, signed URLs, ACLs, and other access paths before concluding the bucket is secured.

## 10. Reducing false positives and protecting monitoring data

Drift monitors can misreport when APIs return different ordering, default fields are omitted, resources are recreated, or providers change representations. To improve quality:

- Normalize structures and values before comparison while preserving security-meaningful differences.
- Bind findings to stable asset IDs, accounts/projects, regions, and environments.
- Handle ephemeral resources according to lifecycle and owner.
- Cross-check events against current state rather than relying solely on event streams.
- Document unobservable attributes and data source limitations.
- Use scoped, time-bound exceptions; never create permanent allowlists just to lower alert counts.

Desired state, observed state, and audit logs can contain sensitive information about topology, accounts, roles, and resource names. Restrict access, encrypt data at rest and in transit, protect logs against tampering, and avoid placing secrets in alerts or tickets.

## 11. Testing the drift monitoring system

Test detection, classification, and response capabilities:

1. Modify a security group to open a port outside desired state; confirm events and drift findings are generated.
2. Add out-of-policy IAM permissions; confirm the evaluator detects the exact principal, action, and resource.
3. Disable auditing or an agent on a workload; the system must alert on lost telemetry rather than treating missing data as zero drift.
4. Deploy a legitimate configuration change through the pipeline and update desired state; ensure no persistent finding remains after convergence.
5. Introduce an emergency change with a time-bound exception; confirm the finding attaches the exception and reappears upon expiration.
6. Introduce drift via the console outside the pipeline; confirm event-driven or periodic scans detect it.
7. Create and delete an ephemeral resource; confirm inventories and findings close with the lifecycle, leaving no orphaned assets.
8. Simulate a provider representing the same value in two equivalent forms; verify normalization prevents false alerts.
9. Test auto-remediation in a test environment; verify permissions, conditions, rollback, and auditing.
10. Verify read permissions on dashboards and logs; ensure only authorized personnel can view infrastructure details.

Track time from change to detection, time from detection to remediation, percentage of drift with owners, overdue exceptions, false positives, assets lacking telemetry, and failed auto-remediations. Break down metrics by risk level and asset type.

## 12. Configuration drift monitoring checklist

- [ ] Desired state has an authoritative source, version, owner, and clear scope.
- [ ] Observed state is collected from appropriate APIs, control planes, or runtime.
- [ ] Both periodic and event-driven detection exist for critical assets.
- [ ] Evaluators normalize data without ignoring security differences.
- [ ] Findings record desired value, observed value, actor/source, timestamp, and evidence.
- [ ] Drift is classified by exposure, permissions, data, and attack paths.
- [ ] Legitimate changes are linked to change records or time-bound exceptions.
- [ ] Lost telemetry or disabled agents are detected separately.
- [ ] Auto-remediation has tested conditions, permissions, rollbacks, and auditing.
- [ ] Findings are retested after remediation and desired-state sources updated.
- [ ] Logs and dashboards are protected from unauthorized access or modification.
- [ ] Metrics track detection latency, remediation time, false positives, and overdue exceptions.

## Conclusion

Configuration drift monitoring compares actual state against desired security state to detect unexpected changes. It requires clear authoritative sources, reliable runtime data, semantic comparison, risk-based classification, and a response workflow tied to change records. Continuous monitoring paired with post-remediation retesting helps detect configurations expanding the attack surface early.
