# Detecting Drift Between Deployed Configuration and Source

A service may appear healthy while its live configuration has diverged from what is managed in the repository. Someone may edit replica counts directly on the cluster, change a production environment variable outside the pipeline, open a security group manually, or override a Helm value in the deployment environment without a matching Git commit. These discrepancies are called configuration drift. They undermine environment reproducibility, cause the next deployment to overwrite a critical hotfix, or complicate incident investigations because source code no longer describes the running system.

In `DEVOPS_ALERTING_STRATEGY`, drift detection is part of actionable operational alerting. You must identify the source of truth, compare desired state against live state, filter out controller-managed fields, classify authorized versus unauthorized changes, and notify the right owner. The goal is detecting operationally meaningful drift early without paging on every metadata field updated automatically by controllers or cloud providers.

## 1. What is configuration drift

Configuration drift occurs when deployed resource configuration or state differs from the declared, approved state in the managed source.

Examples:

- The repository declares 4 replicas, but the live Deployment was manually scaled to 1.
- Source requires container images by approved digest, yet the cluster runs a different digest.
- Terraform defines a security group allowing one CIDR block, yet a broader rule was added manually in the cloud console.
- Helm values in Git specify a 1 GiB memory limit, while the live release runs with 2 GiB from an out-of-band override.
- A production environment variable was edited directly in the deployment platform with no commit or change record.
- A policy, IAM binding, network route, or feature flag was modified outside managed workflows.

Drift does not always mean a bug. An emergency change may be approved and applied directly to restore service. The problem arises when that change is never backported to the managed source, lacks an owner, or persists beyond its permitted window.

## 2. Distinguishing source state, desired state, and live state

To detect drift accurately, distinguish configuration layers:

| Layer | Meaning | Examples |
|---|---|---|
| Source state | Code, templates, IaC, and configuration values in version control | Terraform, Helm chart, Kustomize overlay, Kubernetes YAML |
| Desired state | Final intended configuration after rendering templates, merging overlays, and injecting managed environment parameters | Rendered manifests for production |
| Applied state | Configuration accepted by the deployment tool or API | Helm release revision, Terraform state after apply, API response |
| Live/observed state | Current state read back from the cluster or provider | Running Deployment, existing cloud resource |

Comparing raw source files directly against live objects produces false positives because source files omit Helm values, Kustomize overlays, admission defaults, or environment parameters. Comparisons must use the exact rendered desired state for the matching environment and source revision.

Applied state and live state can also diverge—for example, when a controller adjusts replicas or someone edits a resource post-apply. Therefore, define clearly which layers your drift detector compares and what the comparison intends to verify.

## 3. Choosing a source of truth for each resource type

Not every configuration shares the same management source. Before creating alerts, inventory resources and their sources of truth.

| Resource type | Typical source of truth | States to compare |
|---|---|---|
| Kubernetes workload | Git repository, Helm chart, or Kustomize overlay via GitOps | Rendered manifest vs. live spec |
| Cloud infrastructure | Terraform/OpenTofu or equivalent IaC | Refreshed planned state vs. remote resource |
| CI/CD pipeline | Pipeline definition in repository | Running pipeline vs. approved revision |
| Container image | Release manifest and artifact registry | Running image digest vs. approved digest |
| Runtime configuration | Config repository, config service, or release bundle | Loaded config version/hash vs. released version |
| IAM/security policy | Policy-as-code and change workflow | Live policy/bindings vs. approved policy |
| Feature flags | Audited, approval-gated flag management system | Per-environment flag values vs. expected state |

Each resource should have a single primary source of truth per managed field. If GitOps manages a Deployment while an autoscaler manages replica counts, explicitly assign `spec.replicas` ownership to the autoscaler. If Terraform manages networking while another controller manages dynamic rules, separate ownership boundaries instead of letting two systems overwrite the same field.

## 4. Causes of drift

Drift can arise from processes, tooling, or runtime behavior:

- **Manual change:** an operator edits directly via cloud console, `kubectl edit`, or UI.
- **Emergency hotfix:** an edit made to restore service that has not yet been committed back.
- **Inconsistent pipelines:** environments receive differing values via CI/CD variables, secrets, or template overrides.
- **Version mismatch:** a pipeline deploys a different image/tag than the tested artifact.
- **Controller mutation:** an autoscaler, admission webhook, operator, or cloud controller updates fields it owns.
- **Defaulting/normalization:** an API server or provider injects defaults, normalizes formatting, or reorders lists.
- **State divergence:** Terraform state, GitOps caches, or inventories are stale.
- **Unclear ownership:** multiple tools manage one resource or nobody owns the configuration.

Drift alerts must help distinguish these causes. Valid controller mutations should not page as unauthorized edits. Conversely, a running image digest differing from an approved release poses a far higher risk than reordered annotations.

## 5. Detecting drift in GitOps and Kubernetes

GitOps controllers continuously compare desired state in Git against cluster state. On mismatch, controllers may report `OutOfSync`, generate diffs, or auto-reconcile depending on policy.

Key concepts to distinguish:

- **Diff:** detecting a difference between two states.
- **OutOfSync:** live state diverges from desired state under the GitOps controller's comparison.
- **Reconciliation:** controller attempting to drive live state back to desired state.
- **Prune:** deleting live resources no longer present in desired state when policy allows.
- **Health:** operational status of the workload; a resource can be `Synced` yet `Unhealthy`, or `OutOfSync` while still serving traffic.

Do not equate `OutOfSync` with a service outage. Drift signals configuration consistency; health/SLIs reflect runtime impact. Security policy drift may demand urgent action even before SLIs degrade, whereas a benign annotation diff may only need a ticket.

In Kubernetes, focus comparisons on declared, managed fields. Fields such as `status`, `metadata.resourceVersion`, `metadata.managedFields`, creation timestamps, or admission-injected defaults change continuously and are not actionable drift.

## 6. Detecting drift in Terraform and IaC

With IaC, remote state can shift outside the `plan`/`apply` workflow. Refresh provider state and inspect planned diffs before acting.

Common inspection commands in Terraform workflows:

~~~bash
# Create a read-only plan to inspect expected changes after refreshing state
terraform plan -refresh-only

# Create a standard plan to see differences between configuration and remote state
terraform plan
~~~

These commands inspect state without applying changes. Check the plan, workspace, backend, account, and region carefully before running. Never leak plan outputs containing secrets or sensitive data into public logs or alerts.

Some providers exhibit eventual consistency or represent fields differently across APIs. Plans may show diffs caused by defaulting, computed fields, or API normalization. Understand resource schemas and provider versions to separate real drift from representational differences.

Never run `terraform apply` automatically to "fix drift" before knowing who changed what and why. Applying blindly can destroy or replace resources, trigger downtime, or wipe out an active emergency fix.

## 7. Normalizing data before comparison

A reliable drift detector compares canonicalized configurations rather than raw text. Two YAML files might order keys differently yet represent identical objects; an API server might sort a list; default fields might be omitted in source yet materialized in live state.

A canonicalization pipeline can include:

1. Render templates using exact chart versions, overlays, and environment values.
2. Normalize JSON/YAML formatting and data types.
3. Strip predefined runtime fields managed automatically by API servers or controllers.
4. Normalize collection ordering where semantics permit.
5. Preserve meaningful differences such as image digests, ports, policies, resource requests/limits, and network rules.
6. Compare by field ownership and resource identity.
7. Record desired version, observed version, timestamp, and data source.

Never strip all "dynamic" fields using a blanket global ignore list. An annotation managed by a controller in one cluster might carry critical config in another. Ignore rules require an owner, justification, scope, and review expiration.

## 8. Identifying meaningful drift and setting priority

Not every difference warrants a page. Evaluate by field type, environment, blast radius, and sensitivity.

| Drift example | Risk | Suggested response |
|---|---|---|
| Production image digest differs from approved release | Could run untested or untrusted code | High/critical depending on impact; verify release immediately |
| Replica count differs from desired, owned by HPA | Likely normal autoscaling behavior | Do not alert on drift when field ownership excludes replicas |
| Memory limit edited out-of-band | Risks OOMs or wasted capacity | Warning/high depending on margin and headroom |
| Security group opened to broader source range | Expands attack surface | High/critical per security policy |
| IAM binding grants admin access outside policy | Privilege escalation risk | Page security/platform per policy |
| Controller-added annotation | No effect on desired configuration | Controlled ignore |
| Production feature flag toggled outside change records | Can alter business behavior | High depending on feature and blast radius |
| Terraform owner tag modified | Impacts governance/inventory, minimal direct runtime impact | Ticket or warning |

Severity should reflect risk and impact. Priority also accounts for remediation deadlines, change windows, and recoverability. Security drift may demand immediate response while the service looks healthy; a missing tag can wait for business hours.

## 9. Attaching provenance to verify deployed configuration

To verify live state matches an approved release, each deployment should carry verifiable provenance metadata:

- Git commit SHA or release ID.
- Immutable container image digest.
- Chart version and rendered configuration revision.
- Environment, cluster, namespace, and deployment timestamp.
- Pipeline run ID and deploying identity.
- Change ticket or approval reference if required by policy.
- Released config bundle/version or checksum.

Workload metadata example:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/version: "2026.12.01"
  annotations:
    delivery.example.com/git-commit: "7f3a2c1"
    delivery.example.com/image-digest: "sha256:abc123..."
    delivery.example.com/config-revision: "cfg-1842"
    delivery.example.com/pipeline-run: "deploy-5821"
~~~

These values are illustrative. Labels and annotations must hold only non-sensitive metadata. Never record tokens, secrets, URLs with credentials, or user data in provenance fields. When digest is the primary verification anchor, compare the actual running digest inside the Pod/Task against the approved release digest—never trust mutable image tags alone.

## 10. Detecting divergence across code, artifacts, and runtime config

Drift is not limited to infrastructure. Verify the chain from source to runtime:

1. **Source revision:** is the approved commit on the expected branch/tag?
2. **Build artifact:** which commit produced the artifact, and does it carry digest and provenance?
3. **Deployment manifest:** does the rendered manifest reference the intended image/config version?
4. **Deployment record:** did the pipeline deploy the exact artifact to the target environment?
5. **Live workload:** are running containers/tasks executing the exact image digest and configuration?
6. **Runtime config:** did the service load the new config version, or is it serving stale cached config/secrets?

A green pipeline does not guarantee healthy live state if someone edits manually afterward or nodes lag behind in rollout. A GitOps controller reporting `Synced` does not prove the application reloaded config if the process reads files only at startup. Monitor both rollout status and the config version reported by the running service where supported.

## 11. Metrics for drift detection

A drift detector can export standardized metrics for Prometheus monitoring:

| Metric | Meaning |
|---|---|
| `config_drift_resources_total` | Count of resources currently in drift by scope and type |
| `config_drift_fields_total` | Count of fields differing from desired state by severity |
| `config_drift_last_detected_timestamp_seconds` | Timestamp of most recent drift detection |
| `config_drift_oldest_unresolved_timestamp_seconds` | Start timestamp of oldest unresolved drift |
| `config_drift_scan_success_timestamp_seconds` | Most recent successful scan timestamp |
| `config_drift_scan_errors_total` | Count of errors reading desired/live state or computing diffs |
| `deployment_source_revision_info` | Running revision/deployment metadata for cross-checking |

Bounded labels can include `service`, `environment`, `cluster`, `namespace`, `resource_kind`, `owner`, `drift_class`, and `severity`. Avoid putting resource UIDs, ephemeral full resource names, field values, secrets, or diff payloads into labels. Keep diff details in an access-controlled store and include only reference IDs/links in alerts.

Define `config_drift_resources_total` unambiguously as either a current gauge or an event counter. If tracking currently drifted resources, use a gauge updated per scan; if counting newly discovered drift events, use a counter. Never change a metric's semantics over time while keeping the same name.

## 12. Prometheus alert examples for persistent drift

Suppose an exporter publishes gauges for drifted resources and successful scan timestamps:

~~~yaml
groups:
  - name: configuration-drift
    rules:
      - alert: ProductionConfigurationDriftDetected
        expr: |
          config_drift_resources_total{
            environment="production",
            drift_class!="ignored"
          } > 0
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Production configuration differs from desired state"
          description: "Inspect resource, owner, field diff, and change records in the drift dashboard."

      - alert: CriticalConfigurationDriftDetected
        expr: |
          config_drift_resources_total{
            environment="production",
            severity="critical"
          } > 0
        for: 1m
        labels:
          severity: critical
          team: platform-security
        annotations:
          summary: "High-risk configuration drift detected in production"
          description: "Verify IAM, network policy, or artifact provenance per the runbook."

      - alert: ConfigurationDriftScannerStale
        expr: |
          time() - config_drift_scan_success_timestamp_seconds > 15 * 60
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Drift scanner has not completed a successful scan recently"
~~~

This illustrates an internal schema rather than default metrics from Kubernetes, Terraform, or GitOps controllers. Ensure the `severity` label is normalized by the exporter; otherwise split metrics by drift class or apply controlled mappings. The stale scanner alert must also handle completely missing series using target/collector monitoring or `absent_over_time` as appropriate.

Do not page immediately on transient rollout diffs. `for` filters brief transitions, though it does not replace field-ownership classification and drift categorization. For IAM/security drift or mismatched image provenance, enforce risk-based wait durations rather than one blanket timer.

## 13. Distinguishing drift from controller-managed mutations

Certain live fields change continuously by design:

- HPA updates `spec.replicas`.
- Deployment controllers create ReplicaSets and update rollout status.
- Admission webhooks inject sidecars, labels, or security contexts.
- Service controllers assign cluster IPs or load balancer addresses.
- Cloud providers add metadata or computed fields.
- Certificate controllers renew certificates and update secret references.

Before ignoring a field, determine which controller owns it and whether the mutation falls within an approved contract. In Kubernetes, `managedFields` can assist investigating field managers, though you should not rely blindly on raw `managedFields` alone when apply tools or controllers record inconsistent managers.

Best practice is declaring ownership at the field/resource level in GitOps/IaC policies—for instance, HPA owns replica count while Git owns image, resource requests/limits, and environment variables. The detector then ignores legitimate replica scaling while still alerting if an image digest is modified.

## 14. Triage and remediation workflow for drift

When an alert fires, responders should follow this sequence:

1. Identify resource, field, environment, cluster/account, and drift start time.
2. Open the rendered desired state matching the exact commit, chart, overlay, and environment variables.
3. Inspect live state and canonicalized diff; confirm it is not a controller-managed field.
4. Check deployment history, audit logs, pipeline runs, and change tickets.
5. Determine whether the change came from a release, automation, emergency hotfix, or out-of-band edit.
6. Assess impact on availability, security, capacity, data integrity, and SLOs.
7. Assign an owner and classify as expected/approved, unauthorized, or unknown.
8. Choose remediation: update source, retain time-bounded hotfix, roll back, or reconcile per change process.
9. Verify live state matches the target and the alert resolves.
10. Document root cause, actor, approvals, and preventive actions.

Never reconcile before verifying which state is authoritative. If an uncommitted hotfix is keeping the service up, auto-syncing can revert the hotfix and re-trigger an outage. Conversely, if a dangerous IAM binding was added without authorization, waiting for the next scheduled deployment leaves an active security gap open.

## 15. Remediation: fix source or fix live state?

Remediation depends on whether the change is valid:

| Scenario | Remediation path |
|---|---|
| Approved change missing from Git/IaC | Update source, review, test, and merge; then reconcile from source |
| Emergency hotfix still needed | Log change record, backport change to source promptly, test, and set exception deadline |
| Unauthorized out-of-band change | Audit, assess impact, restore desired state via process, and review access controls |
| Valid controller-driven drift | Update ownership/ignore policies or desired-state model to reflect the controller |
| Drift from pipeline deploying wrong artifact | Halt rollout, identify right artifact/revision, and redeploy via release process |
| Unclear source of truth | Pause auto-remediation, establish owner and governance rules before modifying |

Never delete resources or run `apply` blindly based solely on drift counts. Read the diff, understand dependencies, prepare backups/rollbacks where needed, and confirm change scope. Production modifications must follow organizational authorization and approval rules.

## 16. Preventing recurring drift

Detection is only half the solution. Reduce opportunities for out-of-band drift:

- Enforce GitOps/IaC as the standard workflow and restrict direct edit access.
- Apply RBAC, least privilege, and JIT access for production changes.
- Mandate change records for emergency edits with strict deadlines to backport hotfixes to source.
- Use admission policies/policy-as-code to reject invalid configurations.
- Pin images by digest or immutable artifacts rather than mutable tags alone.
- Attach release provenance and verify source revisions at runtime.
- Separate field ownership across GitOps, HPA, operators, and cloud controllers.
- Schedule periodic drift scans and run scans after major change events.
- Periodically review ignore rules, exceptions, and production privileges.
- Monitor audit logs and alert on modifications to sensitive resources.

Do not forbid all emergency access outright. Provide a controlled, audited, time-bounded break-glass path paired with post-incident synchronization back to source.

## 17. Designing drift dashboards and notification content

A drift dashboard should enable responders to decide actions without hunting across tools. Display:

- Drifted resource counts by environment, service, cluster, and owner.
- New drift, persistent drift, and temporarily approved drift.
- Field categories: image, replicas, resource limits, IAM, network, config, or policy.
- Desired revision versus live revision/digest.
- First-detected timestamp and most recent scan timestamp.
- Change tickets, audit events, pipeline runs, and access-controlled links to diffs.
- Scanner/collector health so responders know data is fresh.

Notifications should state service, environment, resource kind, owner, drift class, duration, and links to diffs/runbooks. Never dump raw diffs containing secrets or sensitive data into chat or email. Alerts must answer: what drifted, where, who owns it, and which evidence to inspect.

## 18. Testing the drift detector and alert path

Before enabling production alerts, test these scenarios:

| Scenario | Expected outcome | What to confirm |
|---|---|---|
| Git-managed field edited directly on cluster | Drift detected | Diff pinpoints exact resource and field |
| HPA changes replica count | No drift alert if HPA is owner | Field ownership rules apply properly |
| Admission webhook injects sidecar | No false alert when mutation is approved | Canonicalization/ignore rules are narrowly scoped |
| Image digest differs from approved release | Alert matching artifact risk tier | Runtime digest compared accurately |
| IAM policy opens permissions beyond baseline | Appropriate security alert | Audit events and owners linked |
| Environment-specific Helm values/overlays change | Compared against environment-rendered manifest | Not comparing raw source templates to live state |
| Transient drift clears below `for` threshold | No page if policy requires sustained drift | Duration tracking and resolution behave accurately |
| Persistent drift | Alert fires and routes to owner | Age, severity, and routing accurate |
| Scanner/API unreachable | Telemetry/scanner stale alert fires | Missing data is not interpreted as zero drift |
| Approved hotfix | Drift holds exception/expiry or source is updated | Audit trail, owner, and deadline clear |
| Reconcile restores desired state | Live state matches again and alert resolves | No accidental deletions or overwriting valid changes |

Use staging or isolated test resources. Never intentionally alter IAM, networking, or sensitive production workloads to test detectors without proper planning and approvals.

## 19. End-to-end example: production image differs from approved release

The repository and release manifest specify `checkout` must run image digest `sha256:aaa...`. After a direct manual edit, one production workload runs `sha256:bbb...`. Health checks remain green and error ratios have not risen, yet provenance no longer matches the approved release.

The drift detector spots the image digest mismatch and alerts the platform/service owner. The on-call responder:

1. Verifies the desired digest from the release manifest and approved commit.
2. Reads the live Pod spec and actual image ID, not just the tag.
3. Checks pipeline history, audit logs, and change records to find who/what made the edit.
4. Determines whether the new digest belongs to an approved hotfix or an unauthorized change.
5. If an authorized hotfix, updates source/release records and runs tests before reconciling.
6. If unauthorized, evaluates security and operational impact, then restores the approved digest via standard process.
7. Confirms rollout completion, consistent runtime digests, and drift alert resolution.

This example shows drift can pose risk before SLIs degrade. Drift alerts catch deployment provenance mismatches, while health/SLO alerts continue tracking runtime user impact.

## 20. Common pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Comparing raw source YAML to live objects | False positives from defaulting, rendering, and controller mutations | Compare rendered, canonicalized desired state |
| Treating every `OutOfSync` as an outage | Unnecessary pages and diluted severity | Classify by field, scope, and impact |
| Ignoring all dynamic fields | Misses real security or configuration tampering | Ignore by ownership, rationale, and expiration |
| Auto-reconciling immediately upon detection | Can wipe out active hotfixes or vital fixes | Verify owners/change records before remediating |
| Trusting image tags alone | Misses mutable tags repointed to different digests | Compare immutable image digests/provenance |
| Failing to monitor stale scanners | Missing scan data mistaken for zero drift | Alert on collector health, scan timestamps, and expected inventory |
| Two controllers managing the same field | Endless drift or controllers overwriting each other | Establish field ownership and a single source of truth |
| Failing to backport hotfixes to Git | Drift recurs on the next deploy | Enforce owners and deadlines to commit urgent fixes |
| Embedding full diffs/secrets in alerts | Sensitive data leakage | Send metadata and access-controlled links only |

## 21. Key principles to remember

- Distinguish source state, rendered desired state, applied state, and live state.
- Assign one source of truth and owner per resource/field.
- Detect drift via canonicalized comparison accounting for controller ownership and runtime fields.
- Track provenance from commit, artifact digest, and deployment manifest through runtime.
- Classify drift by risk; neither treat every diff as an outage nor dismiss every diff as harmless.
- Monitor scanners/collectors so stale or missing data is never mistaken for zero drift.
- Never auto-reconcile before checking hotfixes, audit trails, and change impact.
- Backport approved edits to source; handle unauthorized edits under security/change management.
- Keep drift alerts separate from yet linked to health/SLO alerts to see both config causes and user impact.
- Test controller mutations, image mismatches, IAM/network drift, hotfixes, stale scanners, and remediation in safe environments.
