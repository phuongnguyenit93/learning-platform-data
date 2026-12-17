# Inspecting Infrastructure, Container, and Deployment Environment Configurations

A pipeline can build source code properly, scan dependencies, and sign artifacts completely yet still deploy an insecure system if infrastructure or runtime environment configurations are flawed. Containers running as root, base images containing outdated packages, Pods mounting node filesystems, public storage, over-privileged workload service accounts, or overly permissive security groups can all invalidate source-layer controls.

Inspecting infrastructure, container, and deployment environment configurations (configuration security scanning) detects these flaws before they become running resources. The inspection scope spans Infrastructure as Code (IaC), Dockerfiles and images, Kubernetes manifests/Helm charts, cloud configuration, networking, identity, storage, runtime, and per-environment settings. Scanners automate finding rule violations; organizational policies define severity, context, owners, and release-blocking criteria.

For `DEVSECOPS_PIPELINE_SECURITY`, results must bind to commit, workflow, artifact digest, and target environment. Pull request checks prevent dangerous configurations from being merged; post-build image and manifest scans verify actual contents; admission/deployment gates validate final configurations prior to execution; drift monitoring detects post-deployment changes.

## 1. Configuration Inspection Scope

Do not restrict inspection to a single Terraform file or Dockerfile. Security configurations are formed across multiple layers and can change during template rendering, overlay merging, or environment value injection.

| Layer | Targets to Inspect | Misconfiguration Examples |
|---|---|---|
| IaC and cloud foundation | Terraform, CloudFormation, Bicep, Pulumi, modules, and policies | Security groups open to the whole Internet, public storage, encryption disabled |
| Container build | Dockerfiles, build arguments, base images, image layers | Running as root, mutable images, copying secrets into layers, unpatched packages |
| Container runtime | Runtime options, mounts, capabilities, namespaces, resource limits | Privileged mode, host sockets, host PID, broad writable filesystems |
| Kubernetes | Pod/Deployment/Job, Service, RBAC, NetworkPolicy, admission configs | Over-privileged service accounts, hostPath, missing resource limits, open ingress |
| Helm/Kustomize | Templates, values, overlays, and rendered manifests | Production values inadvertently inheriting debug mode or privileged flags |
| Cloud workload | VMs, managed containers, serverless, clusters, load balancers | Unprotected metadata endpoints, public admin ports, long-lived identities |
| Network | VPC/VNet, subnets, routes, firewalls, security groups, ingress/egress | Unrestricted egress, admin subnets reachable from workloads |
| Identity and secrets | IAM roles, service accounts, workload identity, secret references | Wildcard permissions, long-lived tokens, secrets injected unnecessarily into environment |
| Data and storage | Buckets, databases, volumes, backups, snapshots, encryption keys | Public read/write, unencrypted backups, cross-environment access |
| Runtime and host | OS baselines, kernels, daemons, agents, logging, and monitoring | Outdated agents, disabled auditing, unhardened container runtimes |

Checks must examine both declared and actual configurations. IaC may look secure while console edits or another controller modified live resources. Manifests may look clean while Helm values or admission mutations alter final output. One scan layer cannot represent all remaining layers.

## 2. Distinguishing Static Scans, Image Scans, and Live Environment Checks

Three check types address three distinct stages:

- **Static configuration scan:** reads IaC, Dockerfiles, Helm charts, and manifests before applying them. Catches risky configurations early without provisioning real resources.
- **Image/container scan:** inspects built image filesystems, packages, metadata, and configs. Detects outdated packages, default users, sensitive files, or unsuitable configurations.
- **Runtime/environment assessment:** inspects live resources and workloads, including IAM permissions, network exposure, storage policies, admission outcomes, and drift.

Passing at the IaC stage does not prove the live environment still complies with policy. Image scanning does not see security groups or IAM roles attached at deploy time. Cloud posture scanning does not replace inspecting Dockerfiles and image layers. Link results across resource IDs, image digests, deployment revisions, and environments.

## 3. Building Security Baselines by Resource Type

A baseline is the minimum set of approved requirements for a resource type or workload. Baselines need an owner, version, scope, and change process. Never apply a single rule set to every workload: databases, public web services, batch workers, and CI runners have different requirements.

Example baseline categories:

- **Compute:** supported OS/images, security patches, non-root where applicable, resource limits, metadata protection, and logging.
- **Container:** images pinned by digest, unprivileged users, minimal capabilities, read-only root filesystem where feasible, non-privileged, and no host socket mounts.
- **Kubernetes:** dedicated service accounts, least-privilege RBAC, Pod Security controls, NetworkPolicies, resource requests/limits, probes, and secret handling.
- **Network:** public ingress only through approved entry points, no public admin ports, least-privilege egress, and subnet segmentation.
- **Storage:** private by default, encryption at rest, per-workload access policies, logging, and retention.
- **Identity:** short-lived roles, constrained audience/subject, avoiding wildcards or long-lived credentials where better options exist.
- **Observability:** audit logs, runtime events, and alerts for privilege and sensitive resource changes.

Baselines should distinguish mandatory requirements from recommendations. For instance, a read-only root filesystem is a strong goal, though some applications require temporary writable volumes. Exceptions must clearly document rationale and compensating controls.

## 4. Scanning Infrastructure as Code Before Applying

IaC allows infrastructure changes to be reviewed like source code. Static scanners read Terraform, CloudFormation, Bicep, Kubernetes YAML, or other templates to detect public exposure, overly broad permissions, missing encryption, and unsafe defaults.

Workflow should include:

1. Format and validate syntax and schemas.
2. Scan policies across IaC source and resolved modules.
3. Render templates/plans where possible to evaluate final values.
4. Review diffs of resources to be created, modified, or destroyed.
5. Run policy gates before apply.
6. Retain reports, commit, tool version, and policy version.
7. Post-apply, reconcile live configurations against desired state.

Example with Terraform:

```sh
terraform fmt -check -recursive
terraform validate
terraform plan -out=tfplan
```

Then run organization-approved scanners/policy engines against source and/or plan JSON. Never treat `terraform validate` as a security scan: it primarily checks syntax/provider schema validity and does not determine whether a configuration is secure. Plans may contain sensitive values; protect plan files and outputs, and never print secrets into logs.

## 5. Common IaC Flaws to Detect

Rules should focus on practical impact and exposure scope:

| Category | Signals to Check | Risk |
|---|---|---|
| Public network | Security groups/firewalls exposing admin ports or overly broad source ranges | Internal services reachable from the Internet or untrusted networks |
| Storage | Public buckets/containers, broad ACLs, anonymous access | Data leakage or tampering |
| Encryption | Volumes, databases, object storage, or backups unencrypted per policy | Data exposure in storage or backups |
| Identity | IAM wildcards, admin privileges, trust policies without subject constraints | Workloads or principals exercising permissions beyond their role |
| Secrets | Hardcoded secrets, sensitive outputs/logs, secrets in state | Credentials leaked via repositories or artifacts |
| Logging | Audit/data access logging disabled or insufficient retention | Impaired detection and investigation of unauthorized access |
| Network routing | Uncontrolled routes to management subnets or metadata endpoints | Lateral movement or access to sensitive services |
| Backup | Public snapshots, unencrypted backups, or overly broad restore permissions | Data exposure and unauthorized restoration |
| Availability | Missing resource limits, health checks, or required redundancy | Resource exhaustion or service disruption |

Not every `0.0.0.0/0` configuration carries the same meaning. Public HTTPS ingress via a load balancer may be intentional; open SSH/RDP or database ports generally pose high risk. Rules must examine port, protocol, source, target, environment, and approved architecture rather than blindly matching CIDR strings.

## 6. Evaluating IAM and Workload Identity in IaC

IAM privileges are often hard to judge solely by action counts. A role may list many actions yet be tightly constrained by resources and conditions; conversely, a seemingly narrow action can allow broad data access. Scanners should flag wildcards, admin policies, open trust relationships, and impersonation rights, then require contextual review.

Check points:

- `Action: "*"` or resource wildcards in sensitive policies.
- Principals/trust policies permitting unspecified accounts, tenants, or workloads.
- Missing or overly broad OIDC subject/audience conditions.
- Roles able to assume other roles forming privilege escalation chains.
- Service accounts permitted to read secrets, create Pods, or modify RBAC unnecessarily.
- Long-lived credentials embedded in configs or user data.
- Registry write, artifact signing, and deployment permissions bundled into one identity.

Policies must match permissions to job functions. For example, a build job may need to read dependencies and write staging artifacts, not deploy to production. A signing job should sign only qualifying artifacts and lack rights to alter source or release policies.

## 7. Inspecting Dockerfiles and Container Build Definitions

Dockerfiles form part of the software supply chain because each build instruction can fetch packages, run scripts, and produce layers. Pre-build Dockerfile checks catch weak defaults; post-build image scans inspect actual results.

Items to verify:

- Whether an unprivileged `USER` is specified for the runtime stage.
- Whether base images come from approved sources and are pinned by digest.
- Whether installed packages are updated and unnecessary caches/package manager metadata are removed.
- Whether secrets are passed via `ARG`, `ENV`, build context, or layers.
- Whether the entire repository, `.git`, `.env` files, or credentials are copied into the image.
- Whether unverified install scripts or binaries from unverified URLs are executed.
- Whether `ADD` URLs or curl-pipe-shell scripts run without checksum/signature verification.
- Whether unnecessary shells, compilers, or debug tools remain in the runtime stage.
- Whether health checks, signal handling, and process limits are appropriate.

Multi-stage Dockerfile example:

```dockerfile
FROM golang:1.24@sha256:APPROVED_BUILDER_DIGEST AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/service ./cmd/service

FROM gcr.io/distroless/static-debian12:nonroot@sha256:APPROVED_RUNTIME_DIGEST
COPY --from=build /out/service /service
USER 65532:65532
ENTRYPOINT ["/service"]
```

Digests here are placeholders to be replaced with approved real digests. Versions shown only illustrate separating builder and runtime stages; select currently supported images, update via process, and verify app compatibility. Multi-stage builds reduce build tools in runtime images, though they do not by themselves prove the binary is safe.

## 8. Scanning Images Post-Build

Scanning Dockerfiles pre-build cannot see all final packages and files. Image scanners should inspect layers, package manager databases, binaries, configs, and metadata. Results must bind to image digests rather than tags alone.

Detection categories:

- OS packages and application libraries with advisories.
- End-of-life or unapproved base images.
- Default user set to root or dangerous runtime settings.
- Secrets, private keys, tokens, or sensitive config files inside layers.
- Unknown-origin binaries, setuid files, or unusual file permissions.
- Unnecessary shells/debugging tools inside production images.
- Unexpected licenses or components absent from the expected SBOM.
- Missing image metadata labels/owner/version or untraceable provenance.

Example Trivy image command:

```sh
trivy image --scanners vuln,misconfig,secret \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  registry.example.internal/team/service-api@sha256:FULL_DIGEST
```

This is a sample command; pin Trivy versions, verify available scanners/modules, and tune severities to policy. A zero-error scan run does not mean an image is risk-free if the scanner failed to download databases, missed packages, or skipped an unsupported format. Retain scan status, database timestamp, report, and digest.

## 9. Do Not Confuse Image Scans with Running Container Scans

An image is an immutable input prior to execution; a container is a running instance with its own runtime config, mounts, networking, identity, and state. A compliant image can still be launched with `--privileged`, host networking, `hostPath`, or improper secret mounts.

Therefore, checks must cover:

- Image digest and signature/provenance.
- Runtime security context: UID/GID, capabilities, seccomp, LSM, and privilege escalation.
- Namespaces, host networking/PID/IPC, and device mappings.
- Volume mounts, writable paths, and host filesystem access.
- Network policies, egress, and metadata endpoints.
- Service accounts, workload identities, and secret injection.
- Resource limits, process limits, and health/readiness probes.
- Logging, runtime monitoring, and update policies.

Never conclude a container is secure solely from image scan results. Evaluate the configuration the orchestrator or runtime actually enforces.

## 10. Inspecting Kubernetes Manifests and Pod Security

Kubernetes manifests declare workloads and the permissions they receive in a cluster. Common misconfigurations involve privileged mode, host namespaces, `hostPath`, capabilities, service accounts, RBAC, network exposure, and resource limits.

Check Pod/Container `SecurityContext`:

- `runAsNonRoot: true` and an appropriate `runAsUser`.
- `allowPrivilegeEscalation: false` when workloads do not need escalation.
- `privileged: false`.
- Drop default capabilities, adding only approved ones.
- `readOnlyRootFilesystem: true` if supported by the application.
- Baseline `seccompProfile`, typically runtime default or a tested custom profile.
- Avoid `hostPID`, `hostNetwork`, and `hostIPC` without special justification.
- Never mount sensitive `hostPath` paths, especially runtime sockets and system directories.

Example Pod with restrictive security context:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: service-api
  template:
    metadata:
      labels:
        app: service-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: service
          image: registry.example.internal/team/service-api@sha256:FULL_DIGEST
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
```

This manifest is a starting example, not a universal template for every application. Add dedicated writable volumes if the app needs temporary storage, probes, and network policies. `automountServiceAccountToken: false` is appropriate only when the container does not call the Kubernetes API; if it does, assign a dedicated service account with least-privilege RBAC.

## 11. Inspecting RBAC and Service Accounts

Even a non-root Pod can cause major impact if its service account holds cluster-admin privileges. RBAC checks must examine Roles/ClusterRoles, RoleBindings/ClusterRoleBindings, and permissions workloads actually exercise.

Signals requiring review:

- `cluster-admin` or wildcard `verbs`, `resources`, or `apiGroups`.
- Permissions to create Pods/Jobs in namespaces containing sensitive secrets or service accounts.
- Unjustified `get/list/watch secrets` permissions.
- Permissions to create/modify RoleBindings, ClusterRoleBindings, or service accounts.
- `impersonate`, `bind`, or `escalate` privileges.
- Default service accounts shared across unrelated workloads.
- Auto-mounted tokens when the application never calls the Kubernetes API.

Create one service account per application or functional group. When workloads require API access, use projected service account tokens or workload identity with scoped audience, expiry, and permissions. Never place admin kubeconfigs or long-lived tokens inside images or container environments.

## 12. Inspecting NetworkPolicy and Exposure

NetworkPolicies in Kubernetes or firewalls/security groups in the cloud restrict traffic between workloads and external networks. Missing egress restrictions can allow a compromised container to reach metadata services, control planes, databases, or unnecessary external endpoints.

Verify:

- Ingress allows only approved sources and ports.
- Egress is limited to required service dependencies and DNS/endpoints.
- Sensitive namespaces cannot be reached by untrusted workloads.
- Admin endpoints are not directly public.
- Metadata endpoints are protected at the platform layer; do not rely solely on NetworkPolicy if the CNI does not enforce that path.
- Load balancers, ingress controllers, and service types do not accidentally expose backends publicly.
- NetworkPolicy is actually supported/enforced by the active CNI.

Do not assume having a NetworkPolicy YAML means traffic is blocked. Some CNIs or cluster configurations may not enforce policies as expected. Verify dataplane capabilities and test connectivity from canary workloads.

## 13. Inspecting Secrets and Environment Variables in Deployment Environments

Secrets can leak via manifests, image layers, environment variables, command lines, debug endpoints, logs, or crash dumps. Storing a Kubernetes Secret does not automatically guarantee encryption or access control; check encryption at rest, RBAC, external secret providers, and how workloads receive credentials.

Practices:

- Never hardcode secrets in IaC, Dockerfiles, Helm values, or manifests.
- Never place secrets in build arguments, image labels, or artifacts.
- Use secret managers or workload identity to provision credentials at runtime.
- Mount secrets only into containers/volumes that require them.
- Never share one credential across multiple applications or environments.
- Rotate and revoke secrets on lifecycle schedules; prefer short-lived tokens.
- Restrict Secret read permissions and audit accesses.
- Log masking does not replace avoiding writing secrets to logs.

Scanners can flag strings resembling tokens or private keys, with both false positives and false negatives. If a finding is a test fixture, verify and apply a narrow suppression; never disable secret scanning repository-wide.

## 14. Inspecting Cloud and Storage Configurations

Cloud configuration scanners must inspect access control, exposure, encryption, logging, and lifecycle. For object storage, policies must verify public access, cross-account sharing, write/delete rights, and encryption. For databases, verify public endpoints, network ACLs, encryption, backups, and credential rotation.

Critical resources:

- Object storage buckets/containers and access policies.
- Databases, caches, message brokers, and snapshots.
- VM disks, managed volumes, backups, and image snapshots.
- KMS keys, key policies, rotation, and decrypt permissions.
- Load balancers, API gateways, DNS, and TLS certificates.
- Security groups, firewalls, route tables, subnets, and peering.
- Audit logging, flow logs, access logs, and retention.
- Cloud identity roles, trust policies, and service principals.

Policies must distinguish intentional public access on web endpoints from unnecessary public exposure of data. For public resources, require TLS, authentication, WAF/rate limiting, or service-appropriate controls. For sensitive data, prefer private endpoints and identity-based access control.

## 15. Rendering Templates and Inspecting Final Configurations

Helm, Kustomize, Jsonnet, and templating systems construct final manifests from multiple files and environment values. Scanning raw templates can miss values injected via values files or overlays.

Workflows should inspect at least two levels:

1. **Source templates:** detect dangerous configurations declared directly, unsafe defaults, and parameters capable of weakening policy.
2. **Rendered output:** inspect manifests after applying target values, overlays, and environment variables.

Helm example:

```sh
helm lint ./chart
helm template service-api ./chart \
  --values values-production.yaml > rendered-production.yaml
```

Then run schema validation and policy scanning on `rendered-production.yaml`. Rendered files may contain sensitive values depending on the chart; never store outputs containing secrets in logs or public artifacts. If secrets resolve at runtime from external providers, inspect references and access rights rather than embedding real secrets in manifests.

Never scan only default values. Scan the exact values files used for staging/production and check overlays selected by the release workflow.

## 16. Detecting Drift Between IaC and Live Environments

Configuration drift happens when live resources diverge from states declared in IaC or baselines. Causes include console edits, other automation, controllers, hotfixes, or unauthorized actions.

Drift detection should:

- Compare live resource state against approved configurations.
- Classify security-relevant changes such as opened ports, public storage, IAM edits, or disabled logging.
- Record actor, timestamp, and change source if audit logs provide them.
- Create owned findings/tickets with priority levels.
- Block or require approval for high-risk drift.
- Reconcile back to desired state through change management.
- Avoid blindly auto-reverting every change if doing so could cause outages or data loss.

Do not treat `terraform plan` in a repository as full proof of cloud state if state files or resources were changed out of band. Check drift via APIs/control planes or posture management tools and reconcile against the source of truth.

## 17. Policy as Code and Security Gates

Policy as Code turns baselines into testable, consistently enforced rules. Rules can evaluate IaC source, plan JSON, rendered Kubernetes manifests, or admission requests. OPA/Rego, Conftest, and other scanners/policy engines are options; choose based on formats, enforcement points, and governance workflows.

Simple Rego policy example rejecting privileged containers in a hypothetical input schema:

```rego
package pipeline.container

deny[msg] {
  container := input.spec.template.spec.containers[_]
  container.securityContext.privileged == true
  msg := sprintf("container %q must not run privileged", [container.name])
}

deny[msg] {
  container := input.spec.template.spec.containers[_]
  container.securityContext.allowPrivilegeEscalation != false
  msg := sprintf("container %q must disable privilege escalation", [container.name])
}
```

This illustrates a specific input schema; actual schemas depend on the resource and policy engine. The second rule may need explicit handling for missing fields depending on engine semantics. Write unit tests for policies covering valid, invalid, and missing-field configurations.

Gates can be placed at several stages:

| Stage | Checks | Decision |
|---|---|---|
| Pull request | IaC, Dockerfile, Helm source, policy diff | Block critical flaws before merge |
| Build | Image scan, package/config scan, secret scan | Block artifacts failing baseline |
| Pre-release | Rendered manifests, deployment values, signature/provenance | Block promotion if config or evidence is invalid |
| Admission/deploy | Policy on workload requests and image digests | Reject non-compliant workloads |
| Runtime | Drift, cloud posture, workload behavior | Alert, isolate, or open change per severity |

Never allow an untrusted job to modify policies and evaluate itself against those altered policies. Policies must be reviewed and fetched from an independently access-controlled source.

## 18. Selecting Scanners by Layer

No single scanner covers every configuration layer. Combine tools by input type:

| Layer | Example Tools/Tool Categories | Usage Scope |
|---|---|---|
| IaC | Checkov, Trivy config, tfsec-compatible rules, cloud-native policy scanners | Terraform, cloud templates, and infra config |
| Container image | Trivy, Grype, registry scanners | Packages, vulnerabilities, secrets, and partial misconfigurations |
| Kubernetes manifests | kube-linter, Kubescape, Polaris, or policy engines | SecurityContext, RBAC, network, and workload config |
| Kubernetes cluster | kube-bench and suitable posture/runtime tools | Cluster/node baseline checks within supported scope |
| Policy as Code | OPA/Conftest, Gatekeeper, Kyverno | Enforce rules on files, admission requests, or clusters |
| Cloud posture | CSPM/cloud security posture tools and API inventory | Public exposure, IAM, storage, logging, encryption, and drift |

This list is illustrative, not an endorsement of complete coverage or universal fit. Verify versions, rule sets, provider support, update cadence, and scanner limitations before gating on any tool. Avoid running redundant scanners without unifying finding deduplication and ownership.

## 19. Normalizing Findings and Prioritizing Remediation

Configuration findings need enough context for operations teams to understand impact and fix the right layer. Rule severity should not be the sole criterion; consider exposure, data sensitivity, permissions, environment, and exploitability.

Findings should include:

- Resource/file/path and relevant line or attribute.
- Rule ID, scanner, and rule set version.
- Severity rating and rationale.
- Environment, account/project, cluster/namespace, and owner.
- Exposure (public/private), data classification, and permissions involved.
- Remediation guidance and verification evidence.
- Commit, build run, image digest, or resource ID.
- Status: open, triaged, fixed, accepted/exception, or false positive.

Prioritize public sensitive resources, over-privileged credentials/identities, privileged containers on shared nodes, public storage containing sensitive data, and paths to metadata/control planes. An isolated dev configuration may carry lower priority than production, yet still needs an owner and remediation deadline.

## 20. Handling False Positives and Exceptions

Scanners may misread context or be unaware that a configuration is mitigated at another layer. For instance, a security group opening a port might only accept traffic from a restricted load balancer; a volume might not require encryption under specific data policies; a container needing temporary writes might use an `emptyDir` instead of a writable root filesystem.

Never delete findings or disable rules globally for a single exception. Workflow should:

1. Verify the resource, environment, and actual configuration.
2. Confirm the rule matches the provider/runtime version.
3. Inspect compensating controls and enforcement evidence.
4. Record rationale, resource scope, owner, approver, and expiry.
5. Suppress the exact finding/resource/version; avoid broad wildcards.
6. Re-evaluate when the resource, environment, or baseline changes.

Production exceptions require appropriate authorized approval and an explicit expiry. When an exception expires, gates must re-evaluate. Never let an exception on one resource automatically apply to an entire module or cluster.

## 21. Handling Scanner Errors or Incomplete Data

Scanners may fail to parse modules, fetch provider schemas, reach registries, or recognize a resource type. These states do not equate to secure configurations.

Distinguish clearly:

- `PASS`: all mandatory rules ran and no policy violations were detected.
- `FAIL`: violations exceeded thresholds or mandatory rules were breached.
- `WARN`: findings require monitoring, though policy allows continuation.
- `UNKNOWN`: scanner lacks support or sufficient data to conclude.
- `ERROR`: scanner or data feed encountered an operational failure.
- `EXEMPT`: finding exempted under a valid audited exception.

For production releases, policies generally must fail closed on mandatory checks. If a degraded mode is permitted, it must be time-bound, audited, and require compensating reviews before deploy. Never use `continue-on-error` or ignore exit codes without preserving distinct `unknown`/`error` states.

## 22. Checking Runtime Configuration Post-Deployment

Some deviations appear only after admission mutation, service mesh injection, secret injection, or controller reconciliation. Therefore, inspect configurations after apply and while workloads run.

Post-deployment checks may include:

- Effective Pod spec after admission mutations.
- Actual pulled runtime image digest.
- Effective service account and RBAC permissions.
- Volume mounts, secret projections, and filesystem permissions.
- NetworkPolicies and actual connectivity.
- Container capabilities, UID, seccomp, and privileged status.
- Effective cloud IAM roles, instance profiles, or workload identities.
- Load balancers, ingresses, firewalls, and public exposure.
- Active logging, auditing, and monitoring.

Bind results to deployment revision and resource UID. When controllers mutate Pod specs, retain both the desired manifest and effective state for comparison. Never include secret values in reports; record only references, versions, or presence status where needed.

## 23. Drift and Emergency Changes

Direct hotfixes via cloud consoles or clusters can resolve incidents yet create drift from IaC. If left unrecorded and unmerged back into the source of truth, the next apply may overwrite fixes or leave unreviewed configurations in place long-term.

Emergency change workflow:

1. Record operator, ticket, rationale, and affected resources.
2. Assess whether the change widened permissions, exposure, or weakened logging.
3. Create corresponding IaC/manifest updates once the incident stabilizes.
4. Re-run scanners and review the diff.
5. Reconcile live state with the source of truth.
6. Close the drift or record a time-bound exception if immediate sync is infeasible.

Never blindly auto-roll back all drift without assessing impact. A manual change may be an active incident mitigation. However, unowned security changes left outside change management create lasting risk.

## 24. Linking Configuration Results with Artifacts and Deployments

IaC scans describe intended infrastructure; image scans describe container contents; deployment scans describe manifests/environments. For traceability, store corresponding identifiers:

- Repository, commit, and workflow revision.
- IaC plan ID or rendered manifest digest.
- Container image digest and SBOM reference.
- Scanner version, policy version, and data timestamp.
- Cloud account/project, region, cluster, namespace, and resource ID.
- Deployment revision, release ID, and approval reference.

If an image digest stays constant while Kubernetes manifests change, re-evaluate deployment policies. If an IaC commit stays constant while cloud resources are altered out of band, drift scans must raise new findings. Never attach a single generic pass result to an entire release if it verified only one layer.

## 25. Example Pipeline Checking IaC, Images, and Manifests

The pseudocode below illustrates separate gates:

```yaml
stages:
  - validate
  - config_scan
  - build
  - image_scan
  - render_deploy
  - deploy_gate

jobs:
  validate_iac:
    stage: validate
    script:
      - terraform fmt -check -recursive
      - terraform validate

  scan_iac:
    stage: config_scan
    script:
      - run_iac_scanner --policy policy/iac/
      - run_policy_tests policy/iac/

  build_image:
    stage: build
    script:
      - build_image_with_approved_builder
      - push_to_staging_and_record_digest

  scan_image:
    stage: image_scan
    script:
      - scan_image_by_digest
      - create_sbom_and_scan_attestation

  render_manifest:
    stage: render_deploy
    script:
      - render_environment_values
      - validate_rendered_manifest
      - scan_rendered_manifest

  deploy_gate:
    stage: deploy_gate
    script:
      - verify_signature_provenance_and_digest
      - verify_environment_policy_and_approval
      - deploy_exact_digest
```

This is pseudocode, not native syntax for any specific CI provider. Jobs must transfer artifacts/reports through integrity-protected channels rather than shared writable workspaces accessible by both untrusted and privileged jobs. `deploy_exact_digest` must use the verified digest rather than re-resolving tags.

## 26. Protecting Scanners and Policy Repositories

Scanners and rule sets are pipeline components and must therefore be protected:

- Pin scanner versions or govern updates via change workflow.
- Verify download sources and checksums/signatures of scanner images/binaries.
- Manage rule sets and policies in protected repositories.
- Review changes that relax strictness or add exceptions.
- Prevent untrusted pull requests from editing policies and passing against their own edits.
- Separate scanner administration, policy administration, and deployment permissions.
- Record tool version, rule version, policy version, and feed timestamp.
- Test rules with valid/invalid fixtures prior to broad rollout.
- Protect reports from tampering after job completion.

An outdated scanner may miss new resource types or rules. Track versions and update periodically, while avoiding unreviewed updates that unexpectedly alter release outcomes. Canary new rule sets before mandatory system-wide enforcement.

## 27. Metrics and Continuous Improvement

Metrics should reveal coverage and remediation velocity, not just finding counts.

Reference metrics:

- Percentage of repositories scanning IaC/Dockerfiles/manifests on pull requests.
- Percentage of released images scanned by digest.
- Percentage of production workloads with security contexts and network policies meeting baseline.
- Percentage of cloud resources with audit logging, encryption, and identified owners.
- Count of severe findings by exposure, environment, and resource type.
- Mean time from detection to remediation.
- Percentage of active exceptions and average exception age.
- Ratio of scanner runs in `pass` state versus `unknown`/`error`.
- Count of security drifts detected and time to resolution.
- Percentage of deployments with audit records linking image digest, manifest revision, and policy version.

Never aim to lower findings by disabling rules or broadening suppressions. Tracking false-positive rates, reopened findings, and expired exceptions helps evaluate policy quality.

## 28. Pre-Deployment Checklist

Before promoting artifacts or applying infrastructure changes, verify:

- [ ] IaC source has been validated, scanned, and resource diffs reviewed.
- [ ] Terraform plans/rendered outputs are protected and checked for the exact environment.
- [ ] IAM roles, trust policies, and service accounts follow least privilege.
- [ ] Public exposure, security groups, firewalls, and egress are approved.
- [ ] Storage, databases, backups, and snapshots have proper access/encryption/logging.
- [ ] Dockerfiles use approved base images, digest pinning, and introduce no secrets into layers.
- [ ] Final images are scanned by digest; packages, secrets, and configurations are evaluated.
- [ ] Containers run non-root where appropriate, drop capabilities, and are non-privileged outside exceptions.
- [ ] No host sockets, `hostPath`, or host namespaces are mounted outside allowlists.
- [ ] Kubernetes manifests/Helm charts are rendered and scanned with target environment values.
- [ ] RBAC, service accounts, NetworkPolicies, resource limits, and probes meet baseline.
- [ ] Secrets are provisioned through proper mechanisms, never hardcoded or stored in artifacts/logs.
- [ ] Admission/deployment policies enforce verified digests and security contexts.
- [ ] Runtime state is checked post-apply; drift and out-of-band changes have owners.
- [ ] Scanner/policy/feed versions and pass/fail/unknown statuses are recorded.
- [ ] Exceptions have scope, approver, compensating controls, and expiry.
- [ ] Audit records link commit, image digest, resource ID, and deployment revision.

## 29. Application Principles

Inspect configurations at all three points: IaC and manifests before apply, images after build, and live environments before/after deployment. Use baselines tailored to workload type, Policy as Code, and layer-appropriate scanners; render templates using exact target environment values; verify IAM, networking, storage, secrets, runtime security contexts, and drift.

Bind findings to commit, image digest, resource ID, and deployment revision so teams know which configuration introduced the risk and which environments are affected. Handle pass, fail, warn, unknown, and exception states explicitly; protect scanners, rule sets, and policies from untrusted job edits. Allow publication/deployment only when mandatory gates pass or valid exceptions exist, and continue runtime monitoring to detect drift once systems operate.
