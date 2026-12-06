# Detecting Drift Between Desired Configuration and Live Systems

A production cluster can appear to serve users normally even when its configuration has diverged from the approved design. A network port opened manually during an incident may remain open after the incident ends. A server edited directly without updating Infrastructure as Code (IaC) can be overwritten on the next deployment. A Kubernetes workload may run with a different image tag or resource limit than what is declared in Git.

These discrepancies are known as **configuration drift** or **infrastructure drift**: the actual state of infrastructure and environments no longer matches the defined and governed desired state. Drift can arise from manual operations, emergency changes, failed pipelines, platform defaults, provider-side changes, autoscaling, or desynchronization across tools.

In Operational Readiness, drift detection tells teams what configuration production is actually running, which changes were approved, which changes went unrecorded, and which risks could affect reliability or security. The goal is not forcing every resource to remain identical to a static declaration, but detecting and handling unexpected differences according to agreed rules.

## 1. Desired State and Actual State

**Desired state** is the configuration the organization has defined for an environment or workload. It may live in IaC repositories, Kubernetes manifests, configuration management systems, policies, templates, or approved platform configurations.

**Actual state** is what currently exists and runs at observation time: cloud resources, network rules, packages, processes, IAM permissions, deployments, config variables, runtime versions, and queryable system attributes.

A drift management system compares these two states to surface discrepancies:

~~~mermaid
flowchart LR
    G[Desired State<br/>Git / IaC / Policy] --> C[Drift Detection]
    A[Actual State<br/>Cloud / Cluster / Runtime] --> C
    C --> D{Differences?}
    D -->|No| N[Record compliant]
    D -->|Yes| R[Classify and assess]
    R --> H[Review and approve remediation]
    H --> F[Reconcile actual state]
    F --> V[Verify and record]
~~~

Desired state needs clear ownership. If the same attribute is defined in multiple places—such as Terraform, a cloud console, and a custom deployment script—the team must define which source is authoritative. Otherwise, tools may report constant drift or overwrite valid changes.

Actual state must also be observed accurately. A stale scan, an API returning partial data due to missing permissions, or a collector unable to reach a region cannot prove compliance. Check results should record timestamp, scope, and collection status.

## 2. Where Can Drift Occur?

Drift is not merely a changed value in a config file. It can appear across many infrastructure layers:

| Layer | Desired state example | Drift example |
|---|---|---|
| Compute | Declared instance type, replica count, image, and disk | Instance resized manually, wrong image version running |
| Network | Policy-compliant security groups, firewalls, routes, and subnets | Extra ports opened, routes altered, or unplanned public IP attached |
| Identity and access | Least-privilege roles, policies, and service accounts | Extra admin rights granted or out-of-band credentials added |
| Storage and databases | Encryption, retention, backups, parameter groups | Encryption disabled, retention shortened, or backup settings edited |
| Kubernetes | Deployments, namespaces, resource requests/limits, admission policies | Objects edited directly, replicas or images changed outside Git |
| Operating system | Packages, patch levels, services, and kernel settings | Packages installed manually, agents stopped, or system files edited |
| Runtime and application | Versions, environment variables, feature flags | Env vars altered or unrecorded flags enabled |
| Observability | Agents, log routing, alert rules, and retention | Exporters stopped, scrape targets dropped, or alert thresholds altered |
| Backup and recovery | Backup schedules, copies, restore permissions, and retention | Backup jobs disabled, retention shortened, or restore roles missing |
| CI/CD and artifacts | Pipelines, runners, registries, and deployment policies | Different artifacts used, pipelines edited directly, or checks bypassed |

Drift can also occur in attributes not immediately visible inside the application. For instance, a role granted broader read rights may not cause functional failures yet expands data exposure. A DNS change might impact only specific regions. A monitoring agent removed from a few nodes lets the system keep running while losing visibility on those nodes.

## 3. Distinguishing Drift from Valid Changes and Dynamic State

Not every gap between desired and actual state is an error. Production systems have attributes permitted to change with load or normal operation.

For example:

- An autoscaler scaling replicas from 4 to 8 under load is valid dynamic behavior if policy permits that range.
- A Kubernetes controller creating a new Pod to replace a failed Pod is normal reconciliation.
- An instance's IP address may change under dynamic allocation.
- An approved emergency change may introduce temporary drift while the team prepares an IaC update.
- A provider-managed attribute may update automatically with service versions.

To avoid false alarms, desired state should describe both invariants and permitted dynamic ranges. For autoscaling, declare min/max bounds and policies rather than hardcoding a static replica count. For platform-managed resources, define which attributes the platform controls and which belong to the team.

Distinguish between:

- **Expected dynamic change:** differences produced by approved controllers or policies.
- **Approved temporary change:** emergency changes with an approver, scope, and expiration.
- **Unapproved drift:** differences lacking approval records or violating policy.
- **Unknown state:** inability to verify actual state due to missing data, permissions, or connectivity.

Unknown state should never be reported as compliant. Systems must clearly indicate insufficient data to conclude.

## 4. Common Causes of Drift

### Manual Changes

Engineers may edit directly in a cloud console, SSH into servers, run `kubectl edit`, or tweak admin UIs for quick fixes. If changes are not synced back to the authoritative source, the environment diverges from declared code.

Manual edits typically occur when:

- Emergency service recovery is needed.
- Operators lack pipelines or permissions to apply changes via standard workflows.
- An experimental tweak is forgotten and never reverted.
- Runbooks instruct direct edits without a step to update IaC.

### Out-of-Sync Pipelines and Configuration Tools

Pipelines may provision part of the resources and fail on subsequent steps. Configuration management tools may fail to run on certain nodes. A repository may be updated while apply remains incomplete, leaving desired and actual states mismatched.

### Changes Outside Team Control

Cloud providers, operating systems, base images, or managed services may update attributes per their policies. Another team may also alter a shared resource without notifying consumers.

### Missing Ownership and Authoritative Sources

When resources lack owners or multiple teams manage the same attribute, changes easily happen in multiple places. Nobody owns reconciling state and bringing changes back into the source of truth.

### Diverging Per-Environment Configurations

Development, staging, and production may evolve from separate configuration files and drift apart over time. A fix in staging misses production, or production accumulates extra parameters unknown when rebuilding environments.

## 5. Establishing a Source of Truth for Desired State

Reliable drift detection requires knowing where desired configuration lives and who is authorized to change it.

Principles to apply:

1. **Define in versioned code or configuration:** store infrastructure, policies, and operationally significant settings in managed repositories.
2. **Assign owners:** each module, resource group, or critical configuration has an accountable team.
3. **Review changes:** pull requests or equivalents must capture rationale, blast radius, approvers, and check results.
4. **Separate per-environment parameters:** use structured variables or overlays rather than copying unrelated config sets.
5. **Manage secrets separately:** code references secret stores; never commit passwords, tokens, or private keys.
6. **Declare dynamic attributes explicitly:** specify allowed value ranges and policies.
7. **Track applied state:** maintain traceability to commits, module versions, deployments, or apply timestamps.

Infrastructure as Code enables reviews, reuse, and rebuilds. Yet IaC alone does not stop drift. If users can still edit resources directly or tools do not check periodically, actual state can still diverge outside code.

In GitOps setups, repositories usually serve as desired state while controllers continuously reconcile cluster state. In Terraform, state files track Terraform-managed resources; run scheduled plans or refreshes to detect out-of-band changes. With OS configuration management, maintain node inventories and compliance reports.

Never manage the same attribute with two tools without dividing ownership. For instance, if both Terraform and another controller manage replica counts, the two tools can continuously overwrite each other.

## 6. Drift Detection Methods

No single method fits every layer. Combine checks across declarative sources, runtime platforms, and audit systems.

### Desired-vs-Actual State Comparison

The direct method: read desired configuration, query live state, and compare governed attributes. Tools should normalize formatting before comparing to avoid flagging meaningless differences in list ordering, timestamps, or default values.

### Plan or Preview Before Apply

IaC tools typically offer plan/preview modes showing which resources will be created, modified, or deleted if current configuration is applied. An unexpected plan can reveal drift or unreviewed code changes.

Treat plans as evidence for human evaluation. Never auto-apply every plan merely because a tool spots differences. A change might destroy data, replace endpoints, or disrupt the service.

### Controller Reconciliation

Declarative systems like Kubernetes or GitOps controllers continuously compare live state against desired manifests and can automatically reconcile systems back to declared configuration.

Reconciliation fixes drift fast, though teams must know which fields the controller owns. If an emergency change is under investigation, a controller might revert it immediately. Provide controlled pause or exception mechanisms when needed.

### Audit Logs and Change Events

Cloud audit logs, Kubernetes audit logs, OS logs, and IAM logs show who changed a resource, when, and via which API. Audit logs identify actors and causes, though alone they do not prove whether current configuration is right or wrong. Pair them with desired state.

### Configuration Scanning and Compliance Policies

Scanners evaluate live configurations against policies—such as encryption enabled, public storage access blocked, admin ports restricted, backups enabled, or IAM permissions bounded. Policy-as-code enforces criteria consistently both in pipelines and on schedules.

### Package and Runtime Version Checks

Agents or inventories gather packages, kernels, runtimes, image digests, and patch status on each host or workload. Results are compared against approved baselines to spot unpatched nodes or non-standard versions.

## 7. Scheduled and Continuous Checks

Drift can appear right after a deployment, so pre-release checks alone are insufficient. Check frequency should reflect criticality, rate of change, and risk.

| Check type | Purpose | Considerations |
|---|---|---|
| Pull request validation | Catch bad configs before merging | Does not catch post-deployment runtime edits |
| Pre-deployment plan | Inspect impact before applying | Requires reviewing plans and handling surprises |
| Continuous reconciliation | Keep actual state near desired state | Requires controlling auto-remediation scope and exceptions |
| Scheduled drift scan | Periodically check across many resources | Introduces lag between scans |
| Event-driven audit | Detect changes immediately on events | Must handle dropped logs, duplicates, and ingest lag |
| Periodic compliance review | Assess policies and governance evidence | Fits periodic audits; does not replace real-time alerts |

A practical model combines pull request checks, pre-deployment plans, audit events on resource changes, and daily or weekly scheduled scans. Critical resources like IAM, network exposure, encryption, and backups may need near-real-time detection.

When tools cannot reach APIs, lack read permissions, or fail scans, record an incomplete check status. Never ignore scan failures and display a green dashboard.

## 8. Normalizing Results to Reduce False Positives

A drift detection system can generate alert fatigue if it compares every attribute mechanically. Some fields change frequently or are platform-managed.

To cut noise:

- Compare only attributes meaningful for reliability, security, cost, or recoverability.
- Normalize list ordering, data types, units, and default values before comparing.
- Exclude auto-generated metadata like timestamps, resource versions, or ephemeral IDs when outside desired state.
- Express allowed value ranges for autoscaling and dynamic resources.
- Separate provider-managed attributes from team-owned attributes.
- Group related changes into a contextual finding rather than emitting hundreds of isolated alerts.
- Record scan timestamps and data sources to avoid comparing asynchronous snapshots.

Never suppress a field solely because it is noisy. If a field affects access permissions, encryption, networking, or backups, define valid state more accurately instead.

## 9. Classifying Drift Severity

Not all drift requires immediate remediation. Classify based on potential impact, exploitability, service criticality, and recoverability.

| Severity | Examples | Appropriate action |
|---|---|---|
| Critical | Unintended public access to sensitive data; unapproved admin rights; encryption disabled on critical data | Trigger urgent response, restrict access or isolate per procedure, notify owner, and log incident |
| High | Broad admin ports opened, backups disabled, replicas or network policies drifted on critical services | Prioritize prompt remediation, assess impact, and verify recovery |
| Medium | Runtime or resource limits drifted from baseline without immediate impact | Open tracked ticket with owner and due date; fix in suitable change window |
| Low | Non-operational metadata or tags, or already-explained drift | Update authoritative source or log time-bound exception |
| Unknown | Unable to collect actual state or identify authoritative source | Close observability gap and verify before marking compliant |

Adjust severity by context. A minor network route change can become Critical if it opens a path to sensitive data stores. A drifted package version can be High if it contains an actively exploited vulnerability.

Each finding should record:

- Affected resource and environment.
- Desired attribute and actual value.
- Desired state source and actual state capture timestamp.
- When drift began, if determinable.
- Actor or system that made the change, if audit logs show it.
- Severity, impact, and associated risk.
- Owner, proposed action, due date, and status.

## 10. Safe Drift Remediation Workflow

Detecting drift is only the first step. Teams need a handling workflow to avoid fixing the wrong thing or erasing valuable emergency mitigations.

1. **Confirm the finding:** verify latest actual state data, scan scope, and comparison rules.
2. **Identify the source of truth:** locate the repository, module, policy, or approved decision defining that attribute.
3. **Find root cause:** check audit logs, tickets, deployments, change records, and operational threads.
4. **Assess impact:** determine effects on users, security, capacity, availability, data, and dependencies.
5. **Choose remediation:** update desired state if the change is valid; or reconcile actual state back to desired state if unauthorized.
6. **Approve:** obtain sign-off from authorized approvers for the change or restoration per severity.
7. **Execute under control:** use agreed pipelines or config management tools, monitor impact, and hold rollback options.
8. **Verify:** re-run drift scans, check health/SLIs, and confirm the service operates properly.
9. **Close finding:** record outcome, evidence, executor, and lessons learned to prevent recurrence.

Two common resolution paths:

- **Update desired state:** used when actual state changed for a valid reason and the organization decides to keep it. Update source code, review, test, and archive approval records.
- **Reconcile actual state:** used when actual state changed unintentionally and must return to approved config. Assess impact before applying, as reconciliation can delete data, drop connections, or disrupt service.

Never alter desired state just to silence alerts without confirming the change is valid. Nor automatically wipe all drift without checking whether an emergency change is actively protecting the service.

## 11. Managing Emergency Changes and Temporary Exceptions

During an incident, engineers may temporarily open a network rule, boost capacity, change replicas, or disable a feature to restore service. This creates drift yet remains vital in emergencies.

Emergency changes should document:

- Requester and approver under incident/emergency change rules.
- Rationale, scope, resources, and modified attributes.
- Start time, expiration deadline, and accountable owner.
- Compensating controls during the exception window.
- Plan to update desired state or revert.
- Verification method and notifications to affected teams.

Exceptions must expire. If a temporary change becomes permanent, the owner must bring it into the source of truth through standard review. If an exception expires unresolved, trigger alerts or escalation.

Never use exceptions to bypass security controls indefinitely. For Critical drift, risk acceptance belongs to authorized decision makers and must be explicitly documented.

## 12. Preventing Drift Through Design and Process

Early detection is essential, yet reducing causes of drift makes operations steadier.

### Restrict Direct Edits

Enforce role-based access, least privilege, and audited change workflows. For IaC-managed resources, limit direct edit rights to strictly necessary groups. Use policies or admission controls to block invalid configurations before they apply.

Do not eliminate emergency access entirely. Maintain controlled, time-bound, audited break-glass access with post-use review.

### Use Consistent Pipelines and GitOps

Route changes through pull requests, reviews, policy checks, and pipelines. GitOps controllers maintain declarative cluster configurations. Still, clearly divide which fields controllers own and how emergency edits are handled.

### Automate Policy Checks

Policy-as-code checks attributes like public exposure, encryption, mandatory tags, permission limits, backups, and resource limits. Run checks both pre-deployment and against live resources.

### Synchronize Environments

Development, staging, and production should share module structures, templates, and pipelines. Necessary differences such as resource sizes, endpoints, or secrets must be expressed as controlled environment parameters. Never copy config files and edit them manually per environment.

### Manage Versions and Baselines

Clearly define OS, runtime, base image, agent, package, and policy versions. Track support end-of-life dates and upgrade schedules. Baselines need owners and review cycles so they do not turn into outdated standards.

## 13. Controlling Drift Across Environments

Dev, test, staging, and production need not match in scale or data. However, structural and configuration differences must be governed so test results remain valid.

Keep consistent:

- Shared IaC modules or base templates.
- Same application versions, runtimes, and base images when validating a release.
- Same security policies and secret management mechanisms.
- Same deployment, migration, and rollback procedures.
- Same telemetry collection and health check definitions.

Permitted to vary by environment:

- Instance sizes, replica counts, and quotas by load.
- Dependency endpoints and test data.
- Environment-specific secrets, certificates, and access rights.
- Certain features or integrations exclusive to production.

Declare these variations explicitly as variables, overlays, or policies. If staging skips TLS, uses a different database engine, or grants broader IAM rights than production, tests can miss defects that emerge after release.

A useful check compares structure and policies across environments while permitting justified parameter differences. Avoid naive value-by-value comparisons where design intentionally separates them.

## 14. Example: Manually Opened Network Rule

A production API should accept traffic only from an internal load balancer. While troubleshooting an incident, an engineer opens an inbound port from a broad IP range to test connectivity. The API recovers, but the edit is never added to IaC and lacks a revert deadline.

A drift scan flags that the security group contains a rule absent from desired state. The finding records resource, port, source CIDR, change timestamp, and actor from audit logs.

The team rates this High or Critical drift depending on the port and reachable data. The owner checks incident records to confirm why the rule was opened. If no longer needed, the team closes the rule via pipeline and verifies the load balancer still connects. If proved permanently necessary, the team updates IaC via pull request, conducts a risk review, passes policy checks, and deploys formally.

Post-remediation, a scan confirms the live rule matches the source of truth. The team also updates runbooks so future investigations do not require ad-hoc access widening.

## 15. Example: Kubernetes Workload Diverging from Git Manifests

A Deployment in Git specifies 4 replicas, an explicit image digest, and a 1 GiB memory limit. In production, an operator runs `kubectl edit` to raise replicas to 10 and switches the image tag to `latest` while troubleshooting.

Without a controller or drift check, the change persists without repository review history. On the next pipeline deploy, the config may be overwritten; conversely, the unwanted edit may persist and break reproducibility on later rollouts.

Remediation must verify:

- Whether 10 replicas was a temporary load mitigation.
- Whether the live image matches an approved artifact.
- Whether raising replicas exceeds node pool or dependency capacity.
- Whether HPA controls replicas or the Deployment manifest owns that field.
- Whether another controller manages the object and causes overwrites.

If HPA controls replicas, desired state should specify min/max bounds and autoscaling policies rather than hardcoding replicas in another manifest. Images must be pinned by digest or verified version. After agreeing on ownership, the team updates configs or reconciles actual state, deploys via standard workflows, and re-verifies SLIs and workload health.

## 16. Integrating Drift Detection into Operational Readiness Reviews

ORR must verify that the team knows where desired configuration lives, how actual state is checked, and how findings are resolved. Simply saying "infrastructure is managed by IaC" does not prove drift is controlled.

| Review domain | Questions to answer | Appropriate evidence |
|---|---|---|
| Source of truth | Where is desired state stored and who owns it? | Repositories, modules, policies, owners, and review workflows |
| Coverage | Which layers and resources are inspected? | Inventories, scan scopes, justified exclusion lists |
| Detection | How and how often is drift detected? | Plans, scan reports, controller status, audit events |
| Data quality | Are any resources unscanned or lacking read access? | Scan coverage, collector errors, unknown states |
| Classification | How are findings ranked by severity and impact? | Severity policies, sample findings, and risk registers |
| Remediation | Who validates, approves, and fixes drift? | Runbooks, ticket workflows, approval records |
| Emergency changes | Do emergency drifts have deadlines and owners? | Emergency change records, exception registers |
| Verification | How do we know actual state matches and the service is healthy? | Post-fix scans, deployment records, health/SLI evidence |
| Environment parity | Are differences between staging and production declared? | Shared modules, variables/overlays, and comparison reports |

Before the review, the Technical Owner should prepare the latest drift report, scan scope, open findings, active exceptions, and resolution evidence for a representative finding. Critical resources need rapid detection and alerted owners.

If a service lacks automated drift detection, ORR must record the gap, interim manual checks, owner, and deadline to implement controls. If part of actual state cannot be verified, explicitly document the unknown scope and evaluate the corresponding risk.

## 17. Drift Detection and Management Checklist

Before promoting a service to production or handing over to operations, verify:

1. Desired state has a clear authoritative source, versioning, and owner.
2. Actual state is collected from reliable sources with defined timestamps and scope.
3. Critical layers—networking, IAM, compute, storage, runtime, Kubernetes, backups, and observability—are covered.
4. Dynamic attributes and permitted changes are defined to prevent false positives.
5. Drift is detected in pull requests, pre-deployment, continuously, or on schedules matching risk.
6. Scan errors, missing permissions, or unknown states surface clearly rather than showing compliant.
7. Findings include resource, desired/actual values, severity, owner, and evidence.
8. Workflows exist to classify, investigate, approve, and remediate.
9. Emergency changes carry expiration deadlines, owners, and plans to revert or update the source of truth.
10. Reconciliation is controlled with impact assessment before altering actual state.
11. Environments share templates/modules and declare differences via variables or overlays.
12. Post-remediation scans confirm drift is resolved and service SLIs/health remain compliant.
13. Drift reports, exceptions, and risk acceptances are archived as ORR evidence.

Drift signals that operational reality is moving away from what the organization designed and approved. When desired state has a source of truth, actual state is observed regularly, and every finding has an owner and handling workflow, teams catch unexpected changes before they grow into major risks—keeping production explainable, auditable, and reproducible.
