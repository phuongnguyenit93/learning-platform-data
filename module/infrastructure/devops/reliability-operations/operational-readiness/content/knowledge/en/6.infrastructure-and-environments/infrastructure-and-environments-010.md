# Verifying Environment Rebuildability from Managed Configurations

A production environment is truly operationally ready only when the organization can explain what configuration created it, who controls that configuration, and whether an equivalent environment can be rebuilt when needed. If infrastructure survives solely through manual operations, configurations scattered across personal laptops, or initialization steps known only to one person, incident recovery and operational handover rely on human memory. The Operational Readiness Review (ORR) must verify that environments can be recreated cleanly from managed definitions, versions, and state data.

Within module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, environment rebuildability is a core operational capability: it underpins recovery, node replacement, scaling, spinning up test environments, drift remediation, and disaster response. Having a repository with Terraform, Ansible, or manifests is not enough. Teams must prove that those configurations can run under realistic conditions, provision valid resources, integrate with dependencies, deploy workloads, and pass repeatable verification checks.

## 1. What Is Environment Rebuildability?

Environment reproducibility/rebuildability is the capability to provision a new environment or recover an existing one from managed configurations, versions, state data, and procedures. The rebuilt environment must satisfy defined attributes including networking, compute, storage, identity, policies, runtimes, observability, and required application connections.

An environment is rebuildable when:

- Infrastructure and configuration definitions reside in version-controlled managed sources.
- Versions of modules, providers, images, packages, and tools are explicitly pinned.
- Differences between development, staging, and production are intentionally managed.
- Secrets and access permissions are retrieved from secure management systems.
- State and metadata needed to manage resources are protected, backed up, and recoverable.
- Bootstrap workflows and dependency ordering are documented.
- Procedures can execute cleanly on a fresh or alternate environment.
- Outcomes are verified automatically or against evidenced checklists.

Do not equate "having Infrastructure as Code (IaC)" with "being rebuildable." Code may omit modules, rely on personal accounts, reference vanished images, miss unrecorded config values, or succeed only because the current environment has undocumented manual tweaks. Rebuildability must be proven through controlled execution.

### Rebuilding Does Not Always Mean Identical Values

Two environments can be architecturally and policy-equivalent while differing in resource IDs, IP addresses, encryption keys, data, and scale. Distinguish:

- **Configuration equivalence:** components, versions, policies, connectivity, and operational behaviors meet identical requirements.
- **Identity-preserving recovery:** restoring a resource or service with the identities, data, and bindings consumers need to keep working.
- **Data recovery:** restoring data from backups, snapshots, replication, or logs within RPO targets.

Provisioning a fresh server may achieve configuration equivalence yet fail to restore the service if DNS, certificates, database state, encryption keys, or transaction data are not recovered. ORR must establish which recovery class each component requires.

## 2. Managed Configurations and Sources of Truth

A managed configuration is a definition with an owner, versioning, change workflow, access controls, and verification method. A source of truth is the organizationally recognized authority defining desired configuration at a given time.

Sources of truth may include:

| Configuration type | Common managed source | Items to control |
|---|---|---|
| Infrastructure | IaC repositories | Networking, compute, storage, load balancers, databases, IAM, and policies |
| OS/runtime config | Configuration management, image pipelines | Packages, services, kernel settings, agents, and hardening |
| Container platform | Helm charts, Kubernetes manifests, GitOps repositories | Namespaces, workloads, resources, network policies, secret references, and autoscaling |
| Application | Repositories and release manifests | Versions, feature flags, endpoints, runtime options, and compatibility |
| Environment | Environment manifests or parameter stores | Regions, sizes, quotas, endpoints, domains, and environment-specific settings |
| Security policy | Policy as Code or policy governance systems | Permissions, encryption, network rules, audits, and guardrails |
| Secrets | Secret managers or key management systems | Secret references, read permissions, rotation, and audits |

Not everything needs to live in one repository. What matters is that every configuration has a designated source, owner, change process, and clear release linkage. Avoid maintaining the same setting in multiple places without precedence rules when they diverge.

### Desired Configuration vs. Actual State

IaC describes desired state. Management tools compare that state against live resources and propose or apply changes to converge on desired state. Actual state can shift due to deployments, autoscaling, emergency edits, console changes, or provider behavior.

In Terraform, state tracks mappings between code resources and live objects. State does not replace desired configuration and must not serve as the sole backup of infrastructure. In Kubernetes, controllers continuously reconcile desired state against actual state. In Ansible, inventories, playbooks, roles, and variables determine how configurations apply to nodes.

A rebuild workflow must clearly answer:

- Where is the desired definition?
- What state or metadata is needed to manage live objects?
- Who is authorized to modify each source?
- Which changes reconcile automatically and which require approval?
- When configuration and live resources diverge, who investigates and decides remediation?

## 3. Managing Versions and Dependencies for Consistent Reproduction

Running IaC today can produce different results tomorrow if modules, providers, images, or packages use floating versions. Rebuildability requires pinning components involved in environment creation.

Items to lock or version-control:

- IaC and configuration management tool versions.
- Providers, modules, and dependent libraries.
- Base images, container images, and OS packages.
- Runtime, agent, and application versions.
- Platform service schema or API versions.
- Templates, policies, and bootstrap scripts.
- Artifacts promoted across environments.

Prefer immutable version references or digests where supported. A tag like **latest** can change contents silently with no diff in the repository. Package repositories and image registries must enforce artifact retention policies so older versions remain retrievable during recovery.

### Controlled Module Reuse

Shared IaC modules cut duplication and standardize configurations. Yet changes to shared modules can affect many environments. Require:

- Pinned module versions per workload.
- Change reviews and changelogs.
- Standalone module tests and integration tests with representative configs.
- Trackable and reversible upgrade procedures.
- An owner accountable for compatibility and support.

Do not force-upgrade every environment simultaneously just because a new module version dropped. Evaluate impact and promote changes methodically.

### Same Artifact, Environment-Specific Configuration

Applications should be built once and promoted using the exact tested artifact across environments. Differences like endpoints, replica counts, regions, quotas, or feature flags come from managed environment configuration. Never rebuild a separate artifact for production if doing so alters executable contents without traceability.

High-level flow diagram:

~~~mermaid
flowchart LR
    A[Config change in Git] --> B[Review and checks]
    B --> C[Plan / Validate]
    C --> D[Approve]
    D --> E[Apply to environment]
    E --> F[Verify resources and policies]
    F --> G[Deploy released artifact]
    G --> H[Smoke tests and readiness checks]
    H --> I[Collect ORR evidence]
~~~

Actual workflows may use pipelines, GitOps controllers, or config management tools. Regardless, teams must know who approves production changes and how to halt or roll back when checks fail.

## 4. Separating Configuration, Secrets, State, and Data

A primary reason environments fail to rebuild is mixing distinct categories of data. Code belongs in Git, while secrets, state, and business data require separate handling.

| Category | Examples | Management approach |
|---|---|---|
| Non-sensitive configuration | Region, instance class, replica count, default feature flags | Version control, review, and pipelines |
| Secrets | Passwords, API tokens, private keys, credentials | Secret manager, least privilege, rotation, and audits |
| IaC state | Resource IDs, attributes, and tool-managed mappings | Secure backend, locking, backups, and access controls |
| Business data | Database records, objects, messages, or files | Backup/replication, retention, encryption, and restore tests |
| Artifacts | Images, packages, binaries, and manifests | Versioned/digest-pinned registries, access control, and retention |
| Recovery metadata | DNS records, certificates, key references, account/region mappings | Controlled documentation and tested recovery procedures |

### Secrets Do Not Belong in Source Configuration

Repositories may store secret names or lookup paths, never secret values. Pipelines or workloads fetch secrets from a secret manager using authorized identities. Verify:

- Secret read rights are scoped by workload and environment.
- Secrets are not passed via command lines or exposed in insecure logs.
- Rotation does not break connectivity or trigger unplanned restarts.
- Procedures exist to reissue or recover access when rebuilding in another region.
- Audit logs record accesses and modifications.

If a secret cannot be recovered or reissued, infrastructure may rebuild yet fail to connect to dependencies. Manage credential lifecycles and identity bootstrapping as part of readiness.

### State Backends and Recoverability

For stateful IaC tools, remote backends normally provide sharing, locking, and access controls. Establish:

- Who can read, write, or restore state?
- How locking prevents concurrent applies?
- Whether state versioning or backups are enabled?
- How to recover state if the backend fails or is deleted accidentally?
- How to handle lost state mappings while live resources still exist?
- Whether state is protected against leaking sensitive attributes?

Never recreate everything simply because state disappeared. First reconcile live resources, restore state backups, import existing objects, or follow recovery procedures. Applying with blank or broken state can create duplicates, delete live resources, or disrupt production.

## 5. Bootstrap Dependencies and Rebuild Ordering

Environments often depend on foundational services that must exist before pipelines run. For example, pipelines need identity to authenticate, secret managers for credentials, networking to reach providers, DNS to resolve endpoints, and artifact registries to pull images. Trying to build everything in one pass without bootstrap ordering traps recovery in circular dependencies.

Define environment build layers:

1. **Root foundation:** accounts/subscriptions/projects, billing, quotas, emergency identities, base networking, and deploy permissions.
2. **Platform services:** DNS, KMS, secret managers, artifact registries, state backends, logging, and monitoring.
3. **Workload infrastructure:** compute, clusters, databases, storage, load balancers, and service policies.
4. **Runtime and applications:** agents, packages, container workloads, app configs, and service discovery.
5. **Verification and handover:** smoke tests, health checks, alert tests, owner sign-off, runbooks, and on-call access.

Not every organization uses exactly five layers. The point is clarifying order and special handling steps. Maintain an independent bootstrap path for services that recovery pipelines rely on—such as controlled break-glass access or off-site copies of bootstrap configs.

### Ordered Dependency Analysis

| Component | Needed before building what? | How to handle if missing? |
|---|---|---|
| Identity / deployment roles | Any resource provisioning | Bootstrap permission workflow and audit |
| Network / DNS | Provider APIs, state backend, registry, workloads | Provision base network first or use approved management path |
| KMS / Secret Manager | State encryption, secret retrieval, workload identity | Recover keys and access via dedicated procedure |
| State backend | IaC infrastructure management | Restore backend/state before applying workloads |
| Artifact registry | Pulling exact versioned images/packages | Registry replica or artifact recovery procedure |
| Monitoring / logging | Observing deployment and operations | Provision early or use independent bootstrap observability |

Any component inside the bootstrap chain lacking a recovery plan becomes a single point of failure for the entire rebuild process.

## 6. Repeatable Environment Rebuild Workflow

A repeatable workflow needs explicit inputs, preconditions, ordering, outputs, and success criteria. Automate as much as practical while keeping approval gates for sensitive changes.

### Step 1: Select Baseline and Scope

Record which environment to rebuild, config version, app release, region, account/project, resource profile, and recovery target. Clarify whether this is a net-new build, component replacement, scaling, or disaster recovery—each affects state and data handling differently.

### Step 2: Check Preconditions

Confirm permissions, quotas, networking, DNS, KMS, secret managers, state backends, registries, and bootstrap dependencies. Verify credentials are valid, required artifacts exist, and approvers are designated.

### Step 3: Fetch Configuration and Pin Versions

Check out the exact approved commit or tag. Pin providers, modules, packages, and images by version or digest. Fetch environment values from managed stores and reference secrets securely. Never edit configs directly on pipeline runners without saving changes.

### Step 4: Validate and Generate Change Plans

Run formatting, validation, linting, policy checks, and dependency checks. With IaC, generate plans detailing resources to add, modify, or destroy. Review destructive changes, permission shifts, network rules, storage, and databases. If a plan deviates from expectations, halt and investigate before applying.

### Step 5: Approve and Apply

Authorized approvers sign off per environment and risk tier. Pipelines apply configurations using granted identities. Record commit, version, actor, timestamp, plan, and outcome. Prevent concurrent applies against the same state or resource scope.

### Step 6: Verify Post-Build Configuration

Confirm resources exist with right attributes, policies, and connectivity. Verify routes, DNS, certificates, security groups/network policies, storage mounts, database connectivity, runtimes, and telemetry. Run a drift check immediately after applying.

### Step 7: Deploy Workloads and Check Readiness

Deploy the exact approved artifacts, environment settings, and migrations. Run smoke tests, health checks, connectivity tests, log/metric/trace checks, and alert routing tests. Confirm critical business flows work and owners accept responsibility.

### Step 8: Store Evidence and Hand Over

Archive pipeline runs, commits, redacted plan/apply outputs, policy/test results, resource inventories, smoke tests, dashboards, and operational confirmations. Update runbooks if workflows or dependencies changed. Document any remaining manual steps and their owners.

## 7. Validating via Clean or Alternate Environments

A successful pipeline run against an existing environment does not prove the environment can be built from scratch. Existing environments may harbor manually created resources or legacy configs.

Stronger validation rebuilds inside a clean environment, sandbox, or alternate account/namespace from the exact managed baseline. Tests must confirm:

- Zero local config files on personal laptops are needed.
- Zero individual employee credentials are needed.
- Zero undocumented console clicks are needed.
- Artifacts and modules resolve from managed registries/repositories.
- Pipelines can bootstrap required dependencies.
- Provisioned resources comply with baselines and policies.
- Workloads boot and connect to dependencies.
- Observability and alerting work.
- Re-running the workflow produces no unintended changes.

### Types of Rebuild Tests

| Test type | Purpose | Evidence |
|---|---|---|
| Clean build | Provision fresh environment from baseline | Pipeline run, inventory, policy checks, and smoke tests |
| Single-node rebuild | Replace a failed host or worker | New node receives right config, workloads recover, telemetry complete |
| Component recreation | Rebuild database replica, cluster, or service | Provisioning outcome, connectivity, and data checks |
| Disaster recovery exercise | Recover in standby region or account | Timeline, actual RTO/RPO, data, and business confirmation |
| Repeatability test | Re-run pipeline on identical baseline | Zero unexpected diffs; idempotent result |
| Drift remediation test | Introduce controlled drift then detect/fix | Drift report, approval, and reconcile outcome |

You do not have to wipe production to test every rebuild. Use sandboxes, ephemeral environments, namespaces, or alternate failure domains to validate. Production tests require bounded scope, approvals, blast-radius limits, stop conditions, and recovery plans.

### Idempotency and Re-runnability

An idempotent workflow can run repeatedly with the same inputs without causing unintended changes once desired state is reached. This matters when pipelines fail mid-run or operators must retry failed steps.

Idempotency does not mean commands never change anything. The first run creates resources; subsequent runs recognize existing resources and confirm state. For non-idempotent actions—such as minting new credentials, sending emails, running migrations, or issuing transactions—add duplicate guards and explicit state tracking.

## 8. Detecting and Handling Configuration Drift

Configuration drift is divergence between actual state and managed desired state. Drift arises from:

- Direct edits in cloud consoles or on servers.
- Emergency hotfixes not synced back into repositories.
- Autoscaling or self-adjusting platform systems.
- Provider default or API behavior changes.
- Partial or interrupted pipeline applies.
- Another team modifying a shared resource.
- Secrets, certificates, or policies rotated out-of-band.

Not every discrepancy is drift needing automatic overwrite. Some attributes are dynamic or intentionally managed by operational tooling. Clarify which resources IaC owns, which may vary automatically, and which fields comparisons should ignore.

### Drift Handling Workflow

1. Detect via plans, refreshes, GitOps diffs, config compliance, or inventory comparisons.
2. Classify drift: approved change, emergency change, automated change, or unauthorized change.
3. Assess impact on security, recoverability, performance, and dependencies.
4. Pick action: bring valid changes into the source of truth, reconcile back to baseline, or hold a time-bound exception.
5. Review and approve changes as needed.
6. Apply in an appropriate window, verify outcomes, and close the finding.
7. Record root cause and improve permissions, pipelines, or processes to prevent recurrence.

Never run blind auto-remediation in production. A plan might try deleting a resource due to broken state mapping while that resource holds live data. Check impact, state, and ownership before applying.

### Drift Example

An engineer temporarily widens a network rule to troubleshoot connectivity. The fix helps resolve the incident, yet is never added to IaC. The next plan proposes narrowing the rule. Applying immediately could break connectivity; ignoring it indefinitely leaves overly broad access open.

The right workflow logs the emergency change, evaluates rationale and duration, updates baseline config if kept or restores the designed rule, then verifies connectivity and policies. ORR evidence must show drift is detected, owned, and handled procedurally.

## 9. Maintaining Parity Across Environments

Development, staging, and production need not match in scale, yet should share architectural principles, deployment workflows, policies, and config pipelines closely enough for tests to stay meaningful.

Explicitly manage differences in:

- Regions, zones, and accounts/projects.
- Instance sizes, replica counts, storage classes, and quotas.
- Endpoints, domains, certificates, and secret references.
- Data sources and test datasets.
- Feature flags, rate limits, and access policies.
- Integrations with external providers or systems.

Avoid maintaining separate config branches without promotion rules. Use shared modules with controlled environment variables or overlays. Production configs require independent review and write protection while still building on tested base definitions.

### Promoting Across Environments

A sound promotion flow preserves the exact tested artifact and commit while swapping environment-specific config values. Each promotion should record:

- Artifact/version/digest.
- Configuration commit or tag.
- Environment values or parameter set version.
- Prior test results.
- Approver and timestamp.
- Deployment and post-deployment verification results.

If production requires an architectural difference for scale or security, document it and add targeted checks. Never assume staging is fully representative if configs or dependencies differ materially.

## 10. Recovering Infrastructure and Data in One Plan

Rebuilding infrastructure alone does not restore data. A fresh environment may have VMs, clusters, database instances, and networks yet lack data or keys to decrypt backups. Recovery plans must link provisioning with backups, restores, DNS, identity, certificates, and dependencies.

### Components to Account For

| Component | Recovery details |
|---|---|
| IaC repositories and modules | Commits/tags, module/provider versions, and required artifacts |
| State backends | State backups/versions, locking, and access permissions |
| Identity and permissions | Deployment roles, workload identities, break-glass, and audits |
| KMS and secrets | Keys, secret references, decryption rights, and rotation |
| Networking and DNS | VPC/VNets, routes, firewalls, resolvers, zones, and records |
| Compute and platforms | Clusters, node pools, VMs, storage classes, and runtimes |
| Databases and object storage | Backups, snapshots, logs, encryption, restores, and consistency checks |
| Application artifacts | Digest-pinned images/packages, manifests, and migrations |
| Observability | Agents, collectors, dashboards, alert rules, and notification routes |
| External integrations | Certificates, allowlists, callback URLs, quotas, and credentials |

### RTO and RPO

RTO (Recovery Time Objective) is target time to restore service after disruption. RPO (Recovery Point Objective) is maximum tolerable data loss measured in time. Both targets must align with business journeys and be validated by drills.

Never equate pipeline runtime with RTO. RTO normally spans detection, decision, permission escalation, infrastructure build, data restore, integration wiring, workload deployment, verification, and traffic cutover. Some steps parallelize, while bootstrap dependencies force sequential steps.

Record actual durations for every step during drills. If RTO misses targets, find bottlenecks and adjust architecture or procedures. If backup age exceeds RPO, adjust backup frequency, replication, or log shipping.

## 11. Securing the Rebuild Process and Deployment Permissions

Environment-building pipelines often hold power to create resources, grant permissions, open networks, spin up databases, or change policies. If pipelines are compromised or source configs altered unauthorizedly, impact can be severe.

Required controls:

- Least-privilege pipeline permissions scoped by environment.
- Separation of read, plan, approve, and apply roles where risk warrants.
- Branch protections, mandatory reviews, and change controls.
- Audit logs covering commits, pipeline runs, actors, and apply results.
- Pre-deployment scans for secrets, dependencies, and policies.
- Verifying artifacts and modules from trusted registries.
- Prohibiting personal credentials in production pipelines.
- Protecting state, backups, signing keys, and secret managers.
- Revoking permissions when staff or workloads change.

Emergencies may require break-glass access. Gate it with usage conditions, expiration, logging, notifications, and post-incident review. Reconcile all emergency changes back into the source of truth or revert cleanly to avoid lingering drift.

## 12. Evidence Required in Operational Readiness Reviews

ORR checks more than whether a repository exists. Reviewers verify execution and recovery capabilities within committed scope.

| Topic | Evidence | Evaluation question |
|---|---|---|
| Source of truth | Repositories, owners, branch protection, review history | Where does canonical config live and who can change it? |
| Versioning | Tool/provider/module/image/package versions | Can the exact deployed components be re-fetched? |
| Pipelines | Pipeline definitions, permissions, run history, and logs | Can workflows run without personal laptops? |
| Bootstrap | Dependency diagrams, accounts, identities, networks, and state backends | Can prerequisites initialize in the right order? |
| Secrets | Secret manager references, access policies, rotation records | Can a new environment fetch credentials securely? |
| State | Backend, locking, backups, and restore evidence | Can resource management continue and mappings recover? |
| Clean rebuild | Results from clean or sandbox rebuilds | Can environments spin up from managed baselines? |
| Repeatability | Re-run results, post-apply plans/diffs | Do subsequent runs avoid unintended changes? |
| Drift | Drift reports, incident/change records, and remediation | Is drift detected, classified, and resolved? |
| Environment parity | Config comparisons between staging and production | Are differences intentional and governed? |
| Data recovery | Backup/restore tests, RTO/RPO, and consistency checks | Can infrastructure and data recover together? |
| Security | IAM, policies, audits, secret scans, and artifact provenance | Does the rebuild flow hold proper permissions and traceability? |
| Handover | Runbooks, owners, on-call schedules, access rights, and escalation | Can operations execute or coordinate rebuilds? |

Good evidence matches the exact version and scope, including timestamp, executor, outcome, and source link. Standalone screenshots help illustrate yet do not replace pipeline runs or re-auditable reports. If only a rebuild plan exists without ever running it, mark it explicitly as untested.

### Minimum Readiness Criteria

Before handing over a service, prove:

- Infrastructure and runtime configs have a source of truth and owners.
- Module, provider, image, and artifact versions are pinned.
- Secrets, state, and data are governed by appropriate mechanisms.
- Bootstrap dependencies and build order are documented.
- Fresh-build or replacement workflows have succeeded in a suitable environment.
- Post-apply and post-workload verification checks exist.
- Drift can be detected and resolved.
- Production permissions and approvals are controlled.
- Backup/restore and recovery targets are validated per criticality.
- Operations holds runbooks, access rights, and support contacts.

If any step requires manual execution, document the executor, required permissions, instructions, evidence, and backup coverage if that person is absent. Critical manual steps should be automated or rehearsed to avoid single-person dependency.

## 13. Example: Rebuilding the Environment for an Order-Processing Service

Suppose an Order Processing API runs on Kubernetes using a managed database, message broker, secret manager, and centralized observability. The team must prove it can recreate production in a standby region if the primary region fails.

**Sources of truth:** An IaC repository manages networking, clusters, database parameters, load balancers, and policies. A GitOps repository manages namespaces, deployments, service accounts, resource requests/limits, and network policies. Release manifests pin image digests. Secret manager stores credentials and certificates; repositories hold only references.

**Bootstrap:** The team restores account roles and deploy permissions; provisions networking and DNS; verifies KMS/secret manager; restores the state backend; provisions clusters and databases; and wires the broker, observability, and workload identities.

**Deployment:** The pipeline checks out the exact approved commit and released artifact. Plans are reviewed, approved, and applied. GitOps controllers deploy workloads with standby-region configs. Databases restore from backups/logs within agreed RPO. Migrations pass compatibility checks before running.

**Verification:** The team verifies network paths, DNS, certificates, secret access, database connectivity, consumer lag, queues, logs/metrics/traces, and alerts. Smoke tests place a test order and confirm states and events process properly. Reconciliation runs before opening live traffic as planned.

**ORR evidence:** Archive pipeline runs, IaC/GitOps commits, image digests, plan/apply outputs, bootstrap timings, restore durations, consistency check outcomes, smoke tests, alert tests, and exercise minutes. Compare actual timings against RTO/RPO. If database restore exceeds targets, that gap must be closed before claiming recovery readiness.

This example shows that spinning up a fresh cluster is only half the job. An environment is ready only when identities, secrets, state, data, brokers, observability, and business journeys are all recovered and verified.

## 14. Sample Rebuildability Verification Record

Use this structure to log a verification run. Adapt fields to actual tooling and governance models.

~~~yaml
environment_rebuild_test:
  environment: "order-processing-production-dr"
  purpose: "Verify rebuilding environment from managed configurations"
  baseline:
    infrastructure_commit: "[approved commit]"
    platform_config_commit: "[approved commit]"
    application_artifact: "[image digest]"
    toolchain:
      iac: "[version]"
      provider: "[version]"
      module: "[version]"
  prerequisites:
    identity: "verified"
    network_and_dns: "verified"
    kms_and_secrets: "verified"
    state_backend: "restored_and_locked"
    artifact_registry: "available"
  execution:
    pipeline_run: "[run id]"
    operator: "[role or team]"
    started_at: "[timestamp]"
    completed_at: "[timestamp]"
    result: "passed_with_findings"
  validation:
    infrastructure_policy: "passed"
    workload_smoke_test: "passed"
    observability_alert_test: "passed"
    data_consistency: "pending"
  recovery_targets:
    rto_target: "[approved target]"
    rto_actual: "[measured duration]"
    rpo_target: "[approved target]"
    rpo_actual: "[measured data loss window]"
  findings:
    - item: "Verify consistency after restore"
      owner: "[responsible team]"
      due: "[date]"
  approval:
    reviewer: "[operations reviewer]"
    decision_maker: "[authorized role]"
~~~

Bracketed values are placeholders for real data. Never submit this template as completed evidence. Results must link to pipeline runs, test reports, backup/restore records, and archived governance decisions.

## 15. Common Mistakes

**Having IaC without testing rebuilds.** Code may lack dependencies or rely on manual resources. Run clean rebuilds in isolated environments and archive results.

**Failing to pin versions.** Shifting modules, providers, or images produce different outcomes on later runs. Pin versions or digests and enforce artifact retention.

**Putting secrets in Git or pipeline logs.** Risks credential leaks and ties recovery to unmanaged secrets. Use secret managers and workload identities.

**Treating state as canonical config or full backup.** State is merely resource-tracking metadata and can contain sensitive info. Protect, back up, and test state recovery separately.

**Ignoring bootstrap dependencies.** Pipelines cannot build secret managers or state backends if they depend on them first. Define bootstrap layers and independent recovery paths.

**Running undocumented staging differences.** Tests may misrepresent production. Manage overlays and evaluate discrepancy impacts.

**Auto-remediating drift blindly.** Applies can delete or alter data-bearing resources. Classify drift, inspect plans, and approve before reconciling.

**Checking only that resources exist.** Running VMs or clusters do not mean workloads work. Verify connectivity, data, observability, alerting, and business journeys.

**Measuring RTO by provisioning time alone.** Recovery also spans permissions, data restores, DNS, workloads, verification, and traffic cutover. Time the entire recovery chain.

**Failing to sync emergency changes back to the source of truth.** Drift piles up and future rebuilds wipe out critical hotfixes. Update canonical configs or revert cleanly post-incident.

## 16. Review Closing Checklist

Before ORR signs off on environment rebuildability, verify:

- Source of truth, owners, and review workflows are clear.
- Infrastructure, runtime, policy, and environment configurations are version-controlled.
- Toolchains, providers, modules, images, and artifacts can be retrieved at exact versions.
- Secrets are referenced securely; bootstrap access and rotation are confirmed.
- State backends enforce locking, backups, and tested recovery procedures.
- Bootstrap dependencies have defined ordering and fallback plans if root components fail.
- Clean rebuilds or alternate-environment tests have succeeded.
- Re-running workflows introduces no unexpected changes.
- Drift is detected, classified, approved, and remediated.
- Differences across environments are documented and justified.
- Data backup/restore is tested alongside infrastructure provisioning.
- Actual RTO/RPO are measured and compared against approved targets.
- Workloads, connectivity, telemetry, alerts, and business journeys are verified.
- Runbooks, access rights, owners, and escalation contacts are handed over.
- Remaining gaps have owners, due dates, and appropriately authorized sign-offs.

Environment rebuildability is proven only when teams can create or recover environments from managed configurations, fetch exact dependencies and required data, verify post-deployment behavior, and store auditable evidence. Only then do infrastructure replacement, scaling, and incident recovery become repeatable operational capabilities rather than procedures trapped in a few individuals' memories.
