# Configuration drift: detecting and controlling configuration divergence

**Configuration drift** is the condition where a system's actual configuration differs from its approved standard configuration or desired state. Divergence can arise when someone edits directly in a cloud console, another pipeline modifies a resource, an operating system auto-updates, a workload dynamically creates resources, a patch alters defaults, or an emergency change is never reconciled back into configuration management.

Drift is not always an incident. A change can be legitimate when approved and owned, yet still creates drift if the baseline has not been updated. Conversely, a small un-ticketed edit can expose public endpoints, grant broad permissions, or disable auditing. Therefore, drift detection must combine technical comparison with change context, executing identity, blast radius, and security policy.

In configuration attack surface management, drift signals that trust boundaries, access rights, or protective controls may have shifted outside process. A security group widening source access, an IAM role gaining permissions, a bucket switching to public access, a new Kubernetes `RoleBinding`, or disabled logging can open attack paths that architecture docs and IaC no longer reflect. The objective is knowing which configuration is effective, detecting divergence promptly, determining root causes, and returning systems to an approved state without destroying evidence or breaking legitimate operations.

## Where does configuration drift sit in the attack surface?

Configuration determines how assets are exposed, who can access them, how data is protected, and which events are logged. Drift can occur across cloud, networking, identity, operating systems, containers, Kubernetes, applications, databases, endpoints, SaaS, and CI/CD tooling.

~~~mermaid
flowchart TD
    BASE[Approved baseline<br/>IaC / policy / versioned config] --> COMPARE[Drift detection]
    ACTUAL[Actual effective configuration<br/>Cloud APIs / OS / network / runtime] --> COMPARE
    CHANGE[Change events<br/>Audit logs / deployment / operator] --> TRIAGE[Context and ownership]
    COMPARE --> DIFF[Observed differences]
    DIFF --> TRIAGE
    TRIAGE --> CLASSIFY{Authorized and expected?}
    CLASSIFY -->|Yes| UPDATE[Update baseline and evidence]
    CLASSIFY -->|No / unknown| RISK[Assess security impact]
    RISK --> DECIDE{Remediation decision}
    DECIDE -->|Safe and approved| REMEDIATE[Restore or correct configuration]
    DECIDE -->|Needs investigation| INVESTIGATE[Preserve evidence and investigate]
    REMEDIATE --> VERIFY[Verify effective state]
    INVESTIGATE --> VERIFY
    VERIFY --> BASELINE[Record outcome and improve controls]
    UPDATE --> BASELINE
~~~

The diagram depicts the overall lifecycle. Baselines may live in IaC repositories, policy engines, endpoint gold standards, or service catalogs. Actual state must be queried from authoritative platform APIs; stale state files or desired manifests do not by themselves prove running resources match.

### Configuration areas prone to drift

| Area | Configuration examples | Impact of drift |
|---|---|---|
| Cloud IAM | Role policies, trust relationships, service accounts, key permissions | Privilege escalation, cross-account access, or workload identity takeover |
| Network | Security groups, firewalls, routes, peering, DNS, load balancers | Public exposure, segmentation bypass, or lateral access |
| Storage | Bucket ACLs, public access, encryption, retention, lifecycles | Data leakage, lost backups, or data deletion |
| Compute/OS | SSH, packages, services, local accounts, kernel settings | Expanded service surface, persistence, or lost hardening |
| Kubernetes | RBAC, admission policies, NetworkPolicies, Pod Security, Secret mounts | Pod privilege, service account abuse, or lateral traversal |
| Application | Feature flags, CORS, auth settings, debug modes, rate limits | Control bypasses, exposed endpoints, or business logic abuse |
| Database | Network allowlists, role grants, auditing, encryption, backups | Out-of-scope data access or lost investigative trails |
| CI/CD | Runner permissions, workflows, deploy keys, environment approvals | Unauthorized builds/deploys and supply chain compromise |
| SaaS/admin | Sharing, SSO, MFA, retention, external integrations | Data exposure or loss of account control |
| Endpoint | EDR, firewalls, disk encryption, local admin, patch levels | Devices falling below security posture |

Production resources are not the only ones needing drift control. Build runners, management hosts, registries, backup accounts, or staging environments with connectivity into production can also serve as entry points to critical systems.

## Desired state, actual state, and baselines

Detecting drift requires knowing what desired configuration looks like and where actual configuration is fetched. Distinguish three concepts:

- **Desired state:** the declared or approved state a system must achieve.
- **Actual/effective state:** the live configuration enforced by control planes, operating systems, or applications.
- **Baseline:** a versioned set of rules and standard values with owners, scopes, effective timestamps, and exception workflows.

Baselines may come from IaC, configuration management, policy-as-code, security standards, or approved catalogs. A system may layer baselines: organization-wide standards, environment standards, workload standards, and resource-specific exceptions.

### Baselines require context

Configuration values cannot be judged apart from asset roles. For instance, port `443` open to the Internet suits a public web gateway yet not an internal database. Log-read rights suit a SIEM collector yet not a business application.

Baselines should define:

- Applicable resources or asset groups.
- Environment, account/project, region, and owner.
- Desired values or policy conditions.
- Criticality and processed data sensitivity.
- Source of truth and baseline version.
- Effective start/end timestamps.
- Approved exceptions, justifications, and expirations.
- Detection and remediation methods.

Do not force one identical configuration across all environments when requirements differ. Production, development, sandbox, and disaster recovery may hold different valid values, provided differences are explicitly documented and approved.

## Distinguishing drift from other change types

| Concept | Meaning | Example |
|---|---|---|
| Configuration drift | Actual state diverges from approved baseline | Firewall rule gains source `0.0.0.0/0` |
| Planned change | Approved change with updated baseline | IaC PR modifies instance size |
| Configuration sprawl | Scattered, unstandardized, hard-to-govern configs | Differing config files for the same service |
| State drift | IaC tool state diverges from live resources | Stale Terraform state after console edit |
| Policy drift | Enforced policies differ from standard or approved versions | Admission policy disabled on one cluster |
| Runtime variance | Temporary difference from autoscaling or normal operation | Replica count scales with load |
| Configuration debt | Legacy configs or accumulated unretired exceptions | Legacy TLS version retained for compatibility |

State drift is related yet not identical to all configuration drift. Terraform state can be refreshed to mirror altered resources, yet doing so does not restore resources to desired configuration. Likewise, a controller may reconcile Kubernetes objects while failing to catch changes outside its managed scope.

## Sources of configuration drift

Drift can originate from human actions, automation, platform shifts, or unexpected modifications:

- **Manual console changes:** operators edit IAM, firewalls, buckets, or databases directly in cloud UIs.
- **Out-of-band API calls:** scripts, CLIs, vendor tools, or integrations alter resources outside standard pipelines.
- **Emergency response:** incident teams temporarily open networking, elevate rights, or disable controls to restore service.
- **Compromised identities:** attackers use valid credentials to modify configurations and maintain persistence.
- **Pipeline divergence:** multiple pipelines or tools manage the same resource, overwriting each other.
- **Autoscaling/runtime controllers:** systems automatically spawn or modify resources by load, schedule, or health.
- **Platform default changes:** cloud providers, OS packages, or managed services update defaults.
- **Patches and upgrades:** software updates alter config files, service behavior, or permissions.
- **Secret/certificate rotations:** versions or references rotate while baselines remain un-updated.
- **Restores and recovery:** resources restored from snapshots or backups carry stale configuration.
- **Partial deployments:** pipelines apply half a change before failing.
- **Human error:** editing the wrong account, region, environment, role, or resource.

Drift from a valid cause can still degrade security. For instance, temporarily opening a port during an incident may be needed for minutes; if the rule stays open and the exception lacks an expiration, an emergency edit becomes a permanent risk.

## Attack paths emerging from drift

Drift can satisfy preconditions letting attackers cross previously protected boundaries:

| Drift | Potential attack path | Signals to monitor |
|---|---|---|
| IAM role gains wildcard permission | Compromised workload reads secrets or administers resources | Policy diffs, role updates, unusual API calls |
| Trust policy permits unexpected principal | Attacker assumes role from another account/identity | Trust relationship changes and assume-role events |
| Security group opens management port publicly | Scanning and exploitation of SSH/RDP/admin services | Ingress rule changes and network flows |
| Bucket switches to public | Unauthenticated data access | ACL/policy/public access changes |
| Audit logs disabled or retention cut | Lost evidence and blinded detection | Logging configuration changes |
| Kubernetes `RoleBinding` grants `cluster-admin` | Pod/service account controls cluster | RBAC object changes and subject mappings |
| NetworkPolicy deleted | Workloads communicate laterally unexpectedly | Policy deletions and new network flows |
| Database allowlist broadened | Connections from unapproved networks | Firewall/DB access rule changes |
| MFA/conditional access relaxed | Internal accounts more easily compromised | Identity policy updates and sign-in risks |
| Debug mode or admin endpoint enabled | Stack trace, secret, or admin action exposure | Application config/version changes |

Prioritize drift by configuration impact and exploitability. A tiny edit to a trust policy can outweigh a large diff in tags or resource limits. Never judge solely by diff line count.

## Drift detection methods

No single method fits every asset. Combine scheduled reconciliation, event-driven monitoring, and runtime verification.

### Scheduled comparison

Scheduled jobs query actual state from APIs or agents, normalize data, and compare against baselines. Suited for periodic audits of cloud resources, OS settings, database configs, and SaaS policies.

Strengths:

- Broad applicability and coverage reporting.
- Detects persistent divergence even without complete event logs.
- Easy to track trends over time.

Limitations:

- Detection lag between modification and scan.
- API rate limits or collector failures can create blind spots.
- Short-lived resources can appear and vanish between scans.
- Requires handling defaults, dynamic fields, and eventual consistency to curb false positives.

### Event-driven detection

Systems ingest events from cloud audits, control planes, Kubernetes audits, configuration management, or endpoint telemetry to evaluate changes as they happen.

Strengths:

- Rapid detection of IAM, network, storage, and logging edits.
- Attaches actor, API action, request ID, and timestamp.
- Supports rapid response to sensitive edits.

Limitations:

- Events can arrive late, drop, get filtered, or omit certain mutation types.
- Some events record only requests, not final resulting state.
- Requires handling duplicate, out-of-order, and multi-step changes.
- Requires cross-checking actual state to confirm outcomes.

### Agent-based configuration monitoring

Agents on endpoints or servers collect packages, services, file permissions, registries, policies, and settings. Some tools employ file integrity monitoring or configuration compliance agents.

Suited for OSes, servers, endpoints, and self-managed workloads. Protect agents, credentials, transport channels, collector configs, and admin rights. If attackers disable agents or compromise hosts, reported data loses trustworthiness.

### IaC/GitOps comparison

IaC tools or GitOps controllers compare desired state against live resources. This spots out-of-repository modifications and supports reconciliation.

Never treat plans or diffs as sole proof. Verify whether providers/APIs read all attributes, whether state is fresh, which fields are ignored, and whether the controller genuinely manages that resource.

### Runtime policy evaluation

Policy engines or admission controls evaluate configurations at creation/update time, preventing new drift. For example, admission policies block privileged workloads or public storage at request time.

Runtime policies do not necessarily fix pre-existing drift. Pair with detection to find legacy resources and remediation to bring them into compliance.

## Normalizing data before comparison

Comparing raw JSON or YAML typically generates noisy diffs. Certain fields are platform-generated, dynamic over time, or security-neutral. Before comparing, normalize configurations per resource semantics.

Steps:

1. Fetch actual state from authoritative APIs/agents.
2. Determine resource identity and version/etag if present.
3. Transform data into a canonical schema.
4. Exclude or normalize non-baseline dynamic fields.
5. Normalize ordering of lists/sets where order is insignificant.
6. Normalize default values only after verifying semantics.
7. Retain security-sensitive fields such as principals, ports, source CIDRs, public access, encryption, and logging.
8. Compare semantically by policy, not merely string equality.
9. Attach diffs to owners, environments, and fetch timestamps.

Never drop fields merely because they change frequently. A field can be both dynamic and sensitive—for instance, trust relationships or source ranges may update regularly yet still require strict control.

### Secrets and sensitive data

Detecting drift does not require retrieving plaintext secrets. Instead, compare:

- Secret identifiers and version references.
- Rotation timestamps and active/revoked states.
- Key policies, authorized readers, and encryption settings.
- Certificate issuers, subjects, expirations, and fingerprints per policy.
- Metadata or digests engineered not to disclose secrets.

Never hash weak passwords or low-entropy secrets for comparison; those hashes facilitate offline guessing. When verifying secret contents is necessary, use dedicated mechanisms inside secret managers or control planes, keeping plaintext/hashes out of drift logs.

## Severity assessment

Prioritize drift by security impact and exploitability rather than age alone. Factors:

- Does the resource have Internet exposure or sit strictly on private networks?
- Is data sensitive, multi-tenant, or regulated?
- Can principals reach secrets, databases, or control planes?
- Does the change weaken MFA, encryption, auditing, or segmentation?
- Is it immediately exploitable or gated by further preconditions?
- Is there evidence of a valid actor or change ticket?
- Does drift affect one resource or multiple accounts/regions/clusters?
- Can it be restored safely and quickly?
- Do compensating controls limit impact?

| Priority | Example | Action |
|---|---|---|
| Critical | Public exposure of sensitive data, unexpected admin rights, auditing disabled in critical environments | Verify immediately, isolate or restore control per incident process, preserve evidence |
| High | Firewall opens management ports, trust policy broadened, privileged RBAC or weakened encryption | Triage rapidly, identify actor/change, remediate with approval |
| Medium | Baseline mismatch from valid un-synced edit, hardening setting skewed with compensating controls | Confirm owner, ticket, and expiration; update baseline or restore |
| Low | Non-sensitive fields, tags, or metadata with no policy impact | Log, batch, and handle on schedule |

Priority must reflect actual context. Drift covered by compensating controls still requires an owner and expiration; never downgrade automatically simply because exploitation has not been observed.

## Drift handling workflow

Every drift finding must pass through triage, verification, decision, and post-remediation validation.

### 1. Confirm the finding

Verify timestamp, data source, resource ID, environment, baseline version, and actual state. If collectors errored or APIs returned partial payloads, do not conclude the resource changed. Re-fetch snapshots from authoritative sources.

### 2. Classify the change

Determine whether drift is a planned change, emergency change, runtime variance, platform default change, pipeline conflict, or unauthorized change. Cross-reference tickets, PRs, deployment records, approvals, audit logs, and actor identities.

### 3. Assess impact

Trace linked resources, data, principals, network paths, and workloads. Determine whether the edit widened privileges, created public exposure, disabled controls, or blinded audits. Evaluate whether attackers could have exploited the state while drift persisted.

### 4. Preserve evidence

Capture current config, diffs, API events, actors, request IDs, timestamps, logs, and tickets. When compromise indicators appear, avoid applying changes immediately if doing so overwrites evidence or destroys investigative state.

### 5. Choose remediation

- Restore to the approved baseline.
- Update the baseline if the change was valid and approved.
- Retain temporarily under a scoped, time-bound exception.
- Isolate resources or credentials if compromise indicators exist.
- Escalate to incident response when unauthorized access is possible.

### 6. Remediate with control

Select authorized tools and owners; assess dependencies, maintenance windows, service impact, and rollback/forward-fix paths. For high-risk changes, require approvals or dual control. Never run auto-remediation on critical resources without understanding impact.

### 7. Verify actual state

Re-query APIs/agents/runtimes after remediation. Inspect policies, network reachability, permissions, and auditing. Never rely solely on pipeline exit codes or tool "success" statuses.

### 8. Update baselines and prevent recurrence

If approved, update IaC/configs/policies and evidence. If unauthorized, pinpoint process gaps: overly broad console access, competing pipelines, shared credentials, missing policy guardrails, or missing alerts. Assign owners and deadlines for corrective actions.

## When should drift be auto-remediated?

Auto-remediation shortens exposure windows yet can also cause outages, disrupt investigations, or overwrite emergency fixes.

### Suitable for automation when

- Policies and desired states are unambiguous and owned.
- Remediation is idempotent and tested.
- Resources are low-risk or changes have narrow blast radius.
- Pre/post verification and rollback exist.
- No active incident/maintenance exceptions apply.
- Actions neither delete data nor destroy evidence.
- Automated actions emit audits and alerts.

Examples to consider: restoring mandatory tags, closing clearly identified test rules, or correcting an endpoint setting to an approved baseline.

### Requires human review before fixing when

- Drift touches admin IAM, trust policies, KMS keys, logging, or core networking.
- Resources may be supporting active incident response.
- Changes may be approved emergency edits not yet synced to baselines.
- Remediation risks locking out operators or disrupting services.
- Actual state is incomplete or collectors are unreliable.
- Ownership is unclear or multiple controllers contend.

Never automatically delete every resource absent from IaC. Resources may stem from autoscaling, managed services, controllers, or incident processes. Confirm ownership and lifecycles prior to deletion.

## IaC and GitOps in drift management

### Terraform and state refresh

Terraform normally refreshes resource details from providers during planning, then compares actual state with configuration. Plans reveal unexpected changes. Refresh-only planning proposes updating state to reflect out-of-band edits; applying it updates state without restoring the resource back to code configuration.

Reference commands:

~~~bash
terraform plan
terraform plan -refresh-only
~~~

Read plans carefully before applying. When the goal is restoring resources to declared configuration, inspect diffs and apply corrective plans; never apply refresh-only assuming it fixes resources. Protect state backends and plan artifacts as they can hold sensitive data.

### Kubernetes and GitOps

Kubernetes controllers continuously reconcile certain resources toward desired state. GitOps controllers compare Git manifests against clusters and, per configuration, alert or auto-reconcile drift.

Illustrative diff command:

~~~bash
kubectl diff -f ./manifests/
~~~

Diffs preview expected changes between manifests and live resources; they are not a full cluster security posture audit. Defaulting, admission mutations, controller-managed fields, and server-side apply ownership create differences requiring contextual interpretation.

### One resource needs one clear source of management

If Terraform, GitOps controllers, console automation, and operators simultaneously manage the same field, systems overwrite one another. Assign ownership by resource or field, designate sources of truth, and define how emergency changes coordinate. Never pit drift auto-remediation against another active controller.

## Example: drift exposing a storage bucket publicly

A production bucket is declared private in IaC. An operator or attacker uses credentials authorized to edit bucket policies to enable public access. Cloud audit logs capture the API update; configuration monitoring detects public access diverging from baseline.

~~~mermaid
sequenceDiagram
    participant A as Actor
    participant C as Cloud control plane
    participant L as Audit log
    participant D as Drift detector
    participant S as Security responder
    participant B as Bucket
    A->>C: Update bucket policy
    C->>B: Apply public access change
    C->>L: Record actor and API event
    L->>D: Change event
    D->>B: Read effective policy
    D->>D: Compare with approved baseline
    D->>S: High severity drift alert
    S->>S: Preserve evidence and assess exposure
    S->>C: Approved remediation
    C->>B: Restore private policy
    D->>B: Verify actual state
    D->>S: Confirm remediation
~~~

Handling workflow:

1. Verify the exact bucket, account, and effective policy; avoid confusing intentionally public buckets with drifted private ones.
2. Preserve current policy, actor, API request ID, timestamp, and access logs.
3. Check change tickets, PRs, approvals, and deployment schedules.
4. If unapproved, classify as unauthorized drift and assess which data could have been accessed.
5. Restore private policy or apply isolation measures per incident processes.
6. Inspect ACLs, access points, organization policies, IAM permissions, and alternate access paths.
7. Re-verify via read-only API queries and authorized access tests.
8. Reconcile changes back into IaC, add policy guardrails, and review the actor/permissions causing drift.

Never purge audit logs or merely close alerts after fixing the policy. Determine how long the bucket remained public, which data may have been accessed, and whether the modifying credential was compromised.

## Designing a Configuration drift inventory

Each asset or config group needs a record tracking baselines, actual-state sources, owners, and handling.

| Field | Information to record |
|---|---|
| Asset/config ID | Identifier for asset or config group |
| Resource scope | Account/project, region, cluster, host, app, or tenant |
| Owner | Technical team and accountable person |
| Environment | Production, staging, development, or DR |
| Config domain | IAM, network, storage, OS, Kubernetes, app, database, or SaaS |
| Baseline source | IaC repo, policy, config management, or approved standard |
| Baseline version | Commit, release, policy version, and effective time |
| Actual-state source | Cloud API, agent, control plane, runtime, or SaaS API |
| Detection method | Scheduled scan, event-driven, agent, IaC/GitOps, or runtime policy |
| Normalization rules | Dynamic fields, defaults, ignored fields, semantic comparisons |
| Security controls | Encryption, logging, MFA, networking, IAM, and data protection |
| Drift record | Changed fields, before/after references, detection time, and duration |
| Change context | Actor, API event, ticket, PR, approval, and request ID |
| Exception | Reason, approver, scope, compensating controls, and expiry |
| Severity | Impact, exposure, privilege, data sensitivity, and exploitability |
| Remediation | Owner, action, deadline, rollback, and verification |
| Evidence | Snapshots, audit references, scan results, and post-checks |
| Lifecycle | Active, exception, remediating, resolved, or retired |

Never store plaintext secrets or unnecessary personal data in drift records. Use references to controlled, redacted logs/snapshots. For secret fields, record versions/references and rotation states rather than values.

## Configuration drift discovery and assessment workflow

### 1. Define asset scope

List cloud accounts/projects, networks, identities, storage, databases, hosts, clusters, applications, SaaS, endpoints, and pipelines. Record owners, data tiers, environments, and assets capable of affecting production.

### 2. Identify authoritative baselines

Locate approved config sources: IaC, GitOps, configuration management, policy-as-code, OS hardening standards, or service catalogs. Record versions, scopes, exceptions, and effective dates. Never infer baselines from current state without owner confirmation.

### 3. Select actual-state sources

Determine which APIs, agents, audit events, or runtime control planes report effective state. Verify collector permissions, freshness, API coverage, eventual consistency, and read failure handling.

### 4. Normalize and compare

Normalize fields, defaults, ordering, and resource identities. Preserve security attributes; drop only verified dynamic fields. Compare against resource semantics and policies rather than raw text alone.

### 5. Classify and prioritize drift

Cross-reference change tickets, PRs, actors, deployments, autoscaling, and exceptions. Evaluate public exposure, privileges, data, exploitability, duration, and blast radius.

### 6. Investigate and select remediation

Preserve evidence, identify root causes, inspect for compromise indicators, and decide among restoring, updating baselines, granting exceptions, or escalating to incident response. Assess service impact and dependencies prior to modifying.

### 7. Remediate and verify

Execute via approved owners/tools. Re-query actual state, test permissions, network paths, logging, and data protections. Close findings only with post-fix state evidence.

### 8. Update inventories and prevent recurrence

Record drift, actor, root cause, remediation, baseline version, and evidence. Add guardrails, reduce manual permissions, clarify ownership, or improve event/scan coverage.

## Post-remediation testing and verification

Testing must demonstrate detectors catch real modifications and remediation workflows cause no harm:

- Modifying a security field in a sandbox creates a finding for the exact resource and field.
- Approved changes correlate against tickets/PRs and can update baselines.
- Unapproved changes classify as unauthorized or unknown.
- Event detectors and scheduled scans do not miss persistent changes.
- Duplicate or out-of-order events do not trigger dangerous repeated remediation.
- Collector errors or stale data report as coverage gaps rather than false PASS results.
- Dynamic fields and defaults do not generate uncontrolled false positives.
- Secret values never appear in logs or diffs.
- Drift severity reflects exposure, privileges, data sensitivity, and blast radius.
- Auto-remediation executes strictly on allowlisted resources with post-checks.
- Emergency exceptions carry owners, expirations, and compensating controls.
- Remediation is verified from live actual state post-application.
- Cloud audit logs, Kubernetes audits, and endpoint evidence persist per retention.
- Controllers/IaC ownerships do not conflict during reconciliation.

Execute inside sandboxes or test resources. Never deliberately open public databases, grant admin roles, or disable logging in production to test detectors. In production, use approved changes on safe, reversible settings.

## Maintaining baselines and drift detection across lifecycles

Configuration drift demands ongoing management as assets, platforms, and security requirements evolve. Re-review when:

- Adding cloud accounts, projects, regions, clusters, hosts, or SaaS tenants.
- Updating baselines, IaC modules, policies, or configuration management.
- Cloud provider APIs, OS versions, Kubernetes versions, or managed service defaults change.
- Modifying IAM roles, trust policies, network routes, firewalls, or public endpoints.
- Altering encryption, key policies, backups, logging, or retention.
- Changing autoscaling, controllers, GitOps ownership, or deployment pipelines.
- Rotating secret/certificate versions, processes, or access policies.
- Following emergency changes, incident responses, or disaster recoveries.
- Repeated drift, false positives, or collector coverage drops occur.

Set cadences by risk: event-driven for IAM, networking, public access, keys, and logging; frequent scheduled scans for critical settings; longer cycles for low-sensitivity metadata. Cadences should reflect attacker exploitation timelines and recovery capacity rather than solely tool constraints.

Useful metrics:

- Percentage of assets with owners and approved baselines.
- Percentage of assets with current actual-state coverage.
- Mean time to detect changes (MTTD).
- Time from detection to verification and remediation.
- Unauthorized drift count by domain/environment.
- Overdue exceptions count.
- Percentage of findings closed with post-verification evidence.
- False positive rate and reopened finding rate.
- Recurring drift counts by root cause.
- Assets with failing collectors or coverage gaps.

Never optimize metrics by auto-closing findings or loosening baselines. Metrics must reflect real risk and evidence quality.

## Common misconceptions

- **Every drift is an attack.** Drift can stem from legitimate edits, runtime variance, or default shifts; confirm actor and context.
- **Every approved change is safe.** Approvals can be mistaken or lack security review; baselines still require policy and testing.
- **IaC state equals actual state.** State can go stale or miss resources outside managed scope.
- **Refresh-only plans fix drift.** They primarily sync state to live resources without restoring desired configuration.
- **Raw JSON diffing suffices.** Dynamic fields and defaults add noise while semantic shifts can be missed.
- **Events are unnecessary if scheduled scans exist.** Dangerous changes can persist long before the next scan.
- **Event logs reflect final state.** Events show requests/operations; re-read resources to verify actual state.
- **Auto-remediation always lowers risk.** It can delete valid resources, overwrite emergency edits, or cause outages.
- **Secrets can be hashed arbitrarily for comparisons.** Weak secret hashes risk offline guessing; compare safe references/versions and metadata.
- **One baseline fits every environment.** Roles, exposure, and operational needs vary across resources and environments.
- **Clearing an alert means remediation succeeded.** Close findings only after actual state and linked controls pass verification.
- **Drift applies only to cloud.** OSes, Kubernetes, applications, SaaS, endpoints, and CI/CD also drift.

## Self-check

1. What is configuration drift and how does it differ from a planned change?
2. Distinguish desired state, actual/effective state, and baseline.
3. Which causes can produce drift without an attack?
4. Which attack paths can drift in IAM, networking, storage, or logging open?
5. What are the trade-offs between scheduled comparison and event-driven detection?
6. Why must configurations be normalized prior to comparison?
7. When should auto-remediation be used vs. requiring human approval?
8. How does Terraform `refresh-only` differ from restoring resources to desired configuration?
9. Which fields belong in a Configuration drift inventory?
10. What evidence is required before closing a drift finding?

## Conclusion

Configuration drift is the gap between live state and approved baselines. It can originate from manual edits, competing pipelines, platform shifts, autoscaling, incidents, or unauthorized actions; impacts include privilege escalation, public exposure, blinded logging, or broken segmentation. Effective control requires owned, versioned baselines, authoritative actual-state sources, semantic comparisons, combined event and scheduled detection, risk-based triage, controlled remediation, and post-fix verification. When every drift ties to actors, change context, evidence, and corrective actions, organizations shorten exposure windows and prevent recurring divergence.
