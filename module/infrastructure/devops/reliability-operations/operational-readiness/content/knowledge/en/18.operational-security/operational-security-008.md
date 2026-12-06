# Verifying Network Controls, Artifact Provenance, and Deployment Identities

A service may have reviewed code and a green build pipeline yet still not be production-ready if workloads can reach arbitrary network addresses, images are pulled from untrusted registries, or deployment pipelines share a single administrative credential. A flaw in any layer can introduce malicious code into production, expose data, enable lateral movement across workloads, or prevent operations teams from identifying who deployed the running version.

**Verifying network controls, artifact provenance, and deployment identities** is the process of proving three conditions across the delivery and operational path: network connectivity is constrained to business needs; artifacts are built, stored, and distributed from verifiable sources; and every deployment action is executed by an authorized identity with least privilege and full auditing.

These three layers form a chain of trust. Network controls restrict where workloads and pipelines can connect. Artifact provenance confirms which build process produced the software, from which source and dependencies, and that it remained unaltered. Deployment identity governs who or what automation may push artifacts into environments and modify resources. Within the DevOps Reliability Operations module, teams must verify these layers before production, capture evidence, and prepare runbooks for verification failures. An Operational Readiness Review (ORR) must confirm controls operate in practice, not merely on paper or in unused configs.

## 1. Mapping the Trust Chain from Source to Running Workload

A release typically crosses multiple boundaries:

1. A developer modifies source code or configuration.
2. Source is reviewed and merged into an authorized branch or revision.
3. A CI runner fetches source and dependencies to build.
4. The build produces an image, package, binary, or manifest.
5. The artifact is scanned, signed, and stored in a registry/repository.
6. The release pipeline verifies the artifact and promotion approvals.
7. The deployment identity accesses the cluster, platform, or cloud API.
8. Admission and runtime policies inspect the workload.
9. The workload runs and calls dependencies over the network.
10. Telemetry and audits record version, identity, and actions.

Each step produces or consumes evidence. Without linking steps via revisions, digests, build IDs, provenance, signatures, and deployment records, organizations struggle to prove running images truly came from reviewed source.

### Questions That Must Be Answered

| Layer | Verification Question | Typical Evidence |
|---|---|---|
| Network | Where can workloads receive traffic from and connect out to? | Network policies, firewall rules, flow logs, connectivity tests |
| Artifact source | Which repository and builder produced the artifact? | Source revision, build record, provenance/attestation |
| Artifact integrity | Does the artifact match what was built and approved? | Digest, signature verification, immutable registry record |
| Artifact security | Are there disallowed dependencies or policy-violating flaws? | SBOM, vulnerability scan, exception approvals |
| Deployment identity | Who or which service account deploys? | OIDC identity, workload identity, IAM/RBAC bindings |
| Authorization | Is that identity scoped appropriately? | Roles/policies, denied-action tests, access reviews |
| Runtime | Does the workload run the exact verified artifact? | Image digest, admission result, runtime inventory |
| Audit | Can we trace who deployed which version and when? | Deployment events, actor, approval, and change reference |

### Trust Boundaries

Trust boundaries separate domains with different trust levels or control authorities. Examples:

- Developer workstations and source control.
- Source control and CI runners.
- CI runners and artifact registries.
- Artifact registries and production clusters.
- Production workloads and external dependencies.
- Human operators and cloud control planes.
- Application namespaces and platform/system namespaces.

At each boundary, define identity, protocol, permissions, traversing data, verification methods, and required logs. Never treat internal networks, internal runners, or organizational registries as implicitly trustworthy.

## 2. Verifying Network Controls Under Least Privilege

Network security must restrict connections by source, destination, port, protocol, identity, and purpose. The goal is limiting blast radius when a workload is compromised while keeping essential dependencies reachable.

### Network Segmentation and Trust Zones

Environments can be partitioned into zones:

- **Public ingress:** entry points receiving user or partner traffic.
- **Application zone:** workloads processing business requests.
- **Data zone:** databases, caches, object storage, and message brokers.
- **Management zone:** administrative APIs, bastions, and deployment control planes.
- **Build zone:** CI runners, build caches, and release tooling.
- **Observability zone:** collectors, metrics, logs, and tracing backends.
- **External services:** payment providers, identity providers, or SaaS.

Segmentation does not require separate physical subnets on every platform. Security groups, firewalls, Kubernetes `NetworkPolicy`, service mesh authorization, private endpoints, or cloud policies may be used. What matters is that flows are enforced and testable.

### Ingress Control

Ingress covers connections entering a service or network zone. Define:

- Permitted sources: public internet, CDN, load balancer, API gateway, partner networks, or internal services.
- Open ports and protocols.
- Where TLS terminates.
- Whether authentication and authorization occur at the gateway or service.
- Whether health checks are unnecessarily exposed externally.
- Whether management endpoints are public.
- Request, connection, and payload size limits.
- Logging for allow/deny decisions and connection sources.

Expose only genuinely required endpoints. Management APIs, debug endpoints, metrics endpoints, or admin consoles must never be public solely for operational convenience.

### Egress Control

Egress covers outbound connections from workloads. Egress is frequently overlooked, yet is vital for curbing data exfiltration and command-and-control traffic.

Determine:

- Which dependencies the workload calls.
- How destinations are identified (FQDN, IP range, service identity, or private endpoint).
- Whether public internet access is required.
- Which DNS resolvers and proxies are used.
- Whether direct connections to arbitrary IPs/ports are allowed.
- Whether data uploads and egress volumes are controlled.
- How the workload retries or fails when dependencies are unreachable.

Default-deny egress reduces risk, provided a dependency inventory is compiled first. Blocking without preparation can sever connections to DNS, identity providers, telemetry, payment providers, or certificate authorities. Changes require rollout, test, and rollback plans.

### East-West Traffic

East-west refers to traffic between workloads inside the environment. Never assume every service inside the same cluster or VPC is trusted.

Verify:

- Can Service A call Service B, or only authorized callers?
- Are namespaces or workload identities used in authorization?
- Is mTLS or suitable service-to-service authentication enabled?
- Do databases accept connections solely from required workloads?
- Can a compromised pod or container scan the entire cluster?
- Are connections to control planes and metadata endpoints restricted?

Network segmentation and service authorization should work together. Network policies constrain reachability; application authorization still checks request identity and permissions.

### Network Flow Control Matrix

| Flow | Expected Policy | Verification Method |
|---|---|---|
| Internet → public API | Only via approved ingress/gateway, TLS, and rate limits | External scan, gateway config, and request tests |
| Internet → database | Deny | External connection attempts rejected |
| App → database | Only required services/ports | Network policies and allow/deny tests |
| App → payment provider | Only permitted endpoints/protocols | Egress rules, DNS/proxy logs, and integration tests |
| App → metadata service | Blocked or constrained per platform | Egress policy and tests from workload |
| App → cluster control plane | Only authorized management components | Firewalls/RBAC and denied-action tests |
| CI runner → registry | Only approved registries/repositories | Runner egress policies and registry audits |
| CI runner → production API | Only release identity through controlled deploy paths | IAM/RBAC and network path tests |
| Workload → observability | Only required collectors/backends | Network policies and telemetry tests |
| Namespace A → Namespace B | Only declared service paths | `NetworkPolicy`/service mesh authorization tests |

## 3. Checking DNS, TLS, and Certificate Management

Network controls depend on DNS and TLS. Firewall rules can look correct while a service still connects to the wrong destination due to DNS hijacking or disabled certificate validation.

### DNS

Identify:

- Resolvers used by workloads and pipelines.
- Who manages internal and public zones.
- Whether split-horizon DNS or private zones exist.
- Who holds permissions to modify records.
- Whether DNS queries are logged and monitored.
- Whether egress domain allowlists are enforced.
- Behavior when resolvers fail or return unexpected addresses.
- How TTLs and caching affect failover.

Do not rely on static IPs if dependencies use dynamic addresses without an update mechanism. Equally, do not allow all domains simply because a few dependencies require internet access.

### TLS and mTLS

TLS protects data in transit and authenticates servers via certificates. Mutual TLS (mTLS) adds client certificate verification. For service-to-service traffic, mTLS helps workloads verify peers and reduces spoofing risk.

Verify:

- TLS versions and cipher policies per organizational standards.
- Certificate chain and hostname verification.
- How private keys are stored and accessed.
- Certificate expiration and rotation.
- Revocation or handling of exposed certificates.
- Whether mTLS identities map to authorization policies.
- Whether clients reject invalid certificates.
- Alerts ahead of certificate expiration.

Never disable certificate verification in production to bypass connection errors. When rotating certificates, maintain rotation procedures and compatibility tests.

### Certificate Lifecycle Management

Certificate inventories must capture owner, subject/SAN, issuer, location, expiry, purpose, renewal method, and consuming workloads. Ownerless certificates lacking expiration alerts can cause sudden outages.

Automate renewal where platforms support it, yet still verify new certificates are distributed and workloads reload them. A certificate renewed in a secret store without pod reloads leaves the workload using the old certificate.

## 4. Verifying Artifact Provenance

An artifact is the deployable output of a build: container image, binary, package, chart, bundle, or manifest. Verifying provenance proves the artifact originated from an approved source and build process.

### Source Provenance

Record:

- Source repository and project.
- Commit or immutable source revision.
- Branch/tag and branch protection rules.
- Associated pull request or change review.
- Approvers.
- Dependency and lockfile versions.
- Build workflow and builder identity.
- Build parameters and toolchain versions.
- Build timestamp and build run ID.
- Resulting artifact digest.

Never rely on a tag name like `v1.2.3` as sole proof. Tags can be moved or pointed to different content. Digests uniquely identify the exact artifact contents.

### Build Provenance and Attestations

Provenance describes how an artifact was produced: source, builder, build process, and parameters. An attestation is a structured statement signed or verified by an identity, bound to a subject such as an artifact digest.

When verifying provenance, check:

- Does the subject digest match the artifact about to deploy?
- Is the builder identity on the trusted list?
- Do the source repository and revision comply with policy?
- Is the build workflow protected and reviewed?
- Do dependencies/toolchains comply with policy?
- Does the attestation carry a valid signature from a trusted issuer?
- Are the build timestamp and status valid?
- Are all required predicates or fields present?

The mere existence of a provenance file does not prove trustworthiness. Verify who generated it, who signed it, signature validity, and binding to the exact artifact digest.

### Artifact Signing

Signing verifies an artifact was not altered after signing and originated from an approved signer. Determine:

- Who owns the signing identity or key.
- How keys are protected and rotated.
- Which digest the signature binds to.
- Whether verification runs in CI, release pipelines, or admission controllers.
- How unsigned artifacts or invalid signatures are handled.
- Whether signing, verification, and key rotation are audited.

Use platform-appropriate identity and key management. Avoid storing plaintext signing private keys in repositories or runner images. With workload federation, prefer short-lived credentials and policies scoped by repository/workflow.

## 5. Controlling Artifact Registries and Promotion Workflows

Registries/repositories store built artifacts and distribute them to environments. They must ensure integrity, availability, access control, and traceability.

### Registry Controls

Verify:

- Approved registries/repositories.
- Authentication and authorization per project/team.
- Separated push and pull roles.
- Production pulls solely from permitted namespaces/repositories.
- Tag mutation is restricted.
- Artifact digests and metadata are preserved.
- Retention/cleanup never deletes artifacts actively used in production.
- Audits log pushes, deletions, overwrites, and pulls.
- Replication/mirroring preserves digests and signatures.
- Registry backups and recovery are tested.

Build identities may push to build repositories, yet should not modify production policies or deploy directly. Runtime identities only need pull access for permitted artifacts.

### Environment Promotion

An artifact should be built once and promoted with the same digest across environments where release processes allow. If each environment rebuilds from source, verify final artifacts share identical source and equivalent builds.

Example:

~~~text
source revision
      |
      v
trusted CI build
      |
      v
artifact digest + provenance + signature + SBOM
      |
      v
development verification
      |
      v
staging verification
      |
      v
production approval and verification
      |
      v
deploy exact verified digest
~~~

Promotion records should log artifact digest, environment, approving person or identity, timestamp, and policy check results. Never rely solely on mutable tags updated between environments.

### Pinning by Digest

Deploying by digest identifies exact image contents:

~~~yaml
image: registry.example.internal/commerce/order-api@sha256:0123456789abcdef...
~~~

The digest above is illustrative. Use real digests supplied by the registry and verify matching signatures/provenance. If production manifests reference only tags, the registry may serve different contents if a tag moves.

## 6. Using SBOMs and Vulnerability Policies

A Software Bill of Materials (SBOM) inventories software components inside an artifact, including packages, versions, and related metadata in a supported format. SBOMs help operations teams pinpoint affected artifacts when a dependency discloses a flaw or is recalled.

### SBOMs Must Bind to Artifacts

Verify:

- The SBOM is generated for the exact artifact digest.
- The SBOM tool and version are recorded.
- Package and version coverage is sufficient.
- Direct and transitive dependencies are represented.
- The SBOM is stored with artifact metadata or immutably linked.
- SBOMs can be queried by running digest.
- SBOMs update whenever artifacts change.

An SBOM does not by itself prove an artifact is safe. It supplies the inventory that vulnerability scanners and security reviews evaluate.

### Vulnerability Policies

Policies must distinguish severity, exploitability, exposure, and remediation options. Not all findings carry identical risk. Define:

- Severity thresholds that block releases.
- Whether active exploitation is factored in.
- Whether the package resides in the runtime image or only at build time.
- Whether a network exposure path reaches the affected component.
- Whether patches or workarounds exist.
- Whether exceptions have owners, reasons, expirations, and compensating controls.
- How findings are tracked post-deployment.

Never grant indefinite exceptions. Exceptions need expiration dates and reviews prior to renewal.

### Base Images and Dependencies

Control:

- Base images originate from approved sources.
- Images are pinned by digest or immutable version.
- Dependency lockfiles are reviewed.
- Packages come from trusted repositories.
- Builds do not fetch arbitrary scripts from the internet.
- Toolchains and build plugins have explicit versions.
- Artifacts are scanned prior to promotion.
- Rebuilds occur when base images or dependencies develop critical flaws.

## 7. Verifying CI/CD and Deployment Identities

A deployment identity is the identity a pipeline, controller, or human uses to modify an environment. If all pipelines share one administrative credential, compromising one pipeline allows deploying malicious code or altering out-of-scope resources.

### Distinguishing Identity Types

- **Human identity:** developers, release managers, operators, and approvers.
- **CI build identity:** pipelines reading source, fetching dependencies, and producing artifacts.
- **Artifact publishing identity:** pushes artifacts and metadata to registries.
- **Deployment identity:** updates workloads or infrastructure in specific environments.
- **Runtime workload identity:** workloads accessing databases, secrets, or cloud APIs while running.
- **Platform/controller identity:** schedulers, GitOps controllers, or orchestrators reconciling state.
- **Break-glass identity:** emergency access via dedicated workflows.

Never merge these identities when their tasks and blast radii differ. For example, build jobs do not need permissions to delete production databases; runtime workloads do not need permissions to deploy new versions.

### Prefer Short-Lived Credentials and Federation

OIDC/workload federation lets CI runners obtain short-lived credentials from clouds or platforms using verified claims rather than storing long-lived access keys in secret stores.

Policies must constrain:

- Issuer and audience.
- Repository/project.
- Branch, tag, or protected environment.
- Workflow identity or pipeline definition.
- Target environment.
- Credential lifetime.
- Granted role.

Verify actual claims. Allowing the right issuer without restricting repository/workflow can let unrelated pipelines assume the same role.

### Separating Build and Deploy Permissions

Reference authorization model:

| Identity | Required Permissions | Permissions Not Granted by Default |
|---|---|---|
| CI build | Read source, dependencies, run build/test | Deploy production, delete registry artifacts |
| Artifact publisher | Push to designated build repositories | Edit IAM or deploy |
| Release approver | Approve promotions within scope | Modify artifacts or sign on behalf of builder |
| Deployment pipeline | Deploy verified digests into assigned environments | Administer entire cloud organization |
| Runtime workload | Access required business dependencies | Deploy, administer registries, or read unrelated secrets |
| GitOps controller | Reconcile assigned namespaces/clusters | Global `cluster-admin` if unnecessary |
| Break-glass operator | Constrained, audited emergency actions | Standing daily privileges |

### Human Approval and Separation of Duties

For production, define who may request deployments, who approves them, and which identity executes them. One person should not self-approve their own privileged changes where policy mandates separation of duties.

Approvals must bind to artifact digest, release/change ID, and environment. If approval binds only to a tag name, the tag could change after approval.

## 8. RBAC, Policies, and Control-Plane Permissions

Role-Based Access Control (RBAC) assigns permissions by role. Define roles at every layer: source control, CI platform, registry, cloud IAM, Kubernetes API, secret manager, and deployment tools.

### Least Privilege

For each identity, document:

- Accessible resources.
- Permitted actions: read, write, create, update, delete, approve.
- Scope: repository, namespace, project, account, cluster, or environment.
- Permission duration.
- Grant, review, and revocation mechanisms.
- Approving owner.
- Audit source.

Avoid overly broad roles such as Owner, Administrator, or `cluster-admin` when deploying only to one namespace. Destructive permissions or security-control modifications require separate approvals and alerting.

### Policy as Code and Admission Control

Policy as code expresses deployment requirements as reviewable, versioned, testable rules. Admission control rejects non-compliant workloads before they run.

Example policies:

- Accept images only from approved registries.
- Require images to be pinned by digest.
- Require valid signatures and provenance.
- Disallow privileged containers unless an exception exists.
- Disallow host network or host path mounts outside policy.
- Require workloads to declare resource requests/limits.
- Disallow running as root when unnecessary.
- Allow only approved service accounts.
- Require secrets to reference the secret manager or approved mechanisms.
- Require network policies for workloads needing isolation.

Test policies in audit mode before broad enforcement if legacy workloads exist. When shifting to enforce mode, roll out by namespace or service with exception owners and remediation plans.

### Denials Must Be Clear and Investigable

When policy rejects a deployment, messages should state which rule failed, artifact digest, identity, environment, and remediation steps. Generic errors push release teams toward bypassing policies. Bypasses must be controlled and audited, never silent workarounds.

## 9. Managing Deployment Secrets and Credentials

Credentials can exist in pipelines, runners, registries, cloud APIs, clusters, secret managers, and workloads. Know where they are created, who can read them, and how they rotate.

### Secret Inventory

Record:

- Secret name/reference—never the secret value.
- Owner and consuming services.
- Credential type and permissions.
- Storage location.
- How workloads retrieve the secret.
- Rotation interval or expiry.
- Auditing and alerting.
- Revocation procedure upon exposure.
- Rotation dependencies.
- How new credentials are tested.

Never write secret values, private keys, or tokens into inventories, logs, Markdown, tickets, or pipeline outputs.

### Protection Principles

- Use a secret manager or workload identity.
- Prefer short-lived tokens.
- Never hardcode secrets in source or images.
- Avoid passing secrets via command-line arguments if visible in process lists or logs.
- Restrict secret read access by service and environment.
- Separate production secrets from dev/staging.
- Redact secrets in logs.
- Rotate upon suspected compromise.
- Revoke credentials of inactive runners or users.
- Test rotation without causing outages.

### Credential Compromise

Runbooks must specify how to:

1. Disable or revoke the exposed credential.
2. Prevent compromised identities from fetching new credentials in pipelines/workloads.
3. Inspect audit logs to determine executed actions.
4. Check whether artifacts, deployments, or network configs were altered.
5. Create new credentials with appropriate scope.
6. Redeploy or restart workloads if necessary.
7. Reconcile state and close the incident with approvals.

Never merely rotate a secret without checking what actions occurred under the old credential.

## 10. Verifying Runtime Workloads Match Approved Artifacts

An artifact may pass verification in CI yet runtime runs a different digest due to mutable tags, manifest overrides, or out-of-pipeline changes.

Reconcile:

- Artifact digest in the release record.
- Digest declared in the deployment manifest.
- Actual digest of the running image.
- Signature/provenance verification results.
- Admission policy results.
- Deployment actor and change reference.
- Runtime namespace, cluster, and environment.
- Rollout history and change timestamps.

With GitOps, distinguish the human modifying desired state in Git from the controller identity reconciling it. Both require auditing. Never treat the controller as the sole actor without tracing the commit and approval that altered desired state.

### Runtime Drift

Drift occurs when actual state diverges from approved configurations or desired state. Examples:

- Image digests swapped.
- Containers created manually.
- Network policies loosened.
- Service accounts or role bindings altered.
- Secret references pointed elsewhere.
- Admission policies disabled.
- New public endpoints or ports opened.

Establish detection, owners, and handling procedures. Not all drift should auto-revert immediately; emergency changes may receive retroactive approval under break-glass policies. Yet every drift must be logged and reconciled.

## 11. Testing Controls with Allow and Deny Scenarios

Inspecting configurations alone does not prove policies are enforced. Test both valid and invalid cases.

### Network Tests

- Connections from public internet to databases must be denied.
- Workload A can call only declared dependencies.
- Workloads cannot reach metadata endpoints if prohibited by policy.
- DNS resolves only through permitted resolvers/zones.
- Invalid certificates must be rejected.
- Egress to unapproved domains is blocked.
- Pipeline runners cannot reach production APIs directly outside the deployment identity.

### Artifact Tests

- Signed artifacts with valid provenance are accepted.
- Unsigned artifacts are rejected.
- Signatures from untrusted identities are rejected.
- Provenance with disallowed source revisions is rejected.
- Manifest digests mismatching attestations are rejected.
- Images from registries outside the allowlist are rejected.
- Artifacts with above-threshold vulnerabilities are blocked or require valid exceptions.
- Tag mutations do not cause deployments to use digests outside release records.

### Identity Tests

- CI build identities cannot deploy to production.
- Artifact publishers cannot delete or overwrite promoted artifacts if policy forbids it.
- Deployment identities deploy only to assigned namespaces/environments.
- Runtime workloads cannot read secrets of other services.
- Users outside release approver groups cannot approve production.
- Expired credentials or wrong issuers/audiences are rejected.
- Break-glass is audited, alerted, and revoked upon expiration.
- Unauthorized users cannot alter network policies or admission rules.

### Negative Tests Must Be Safe

Execute deny tests in approved environments or against test resources. Never delete production artifacts, break policies protecting live services, or cause network outages just to prove a control works.

## 12. Monitoring and Alerting Across the Three Control Layers

Security controls need telemetry to detect drift, bypasses, or verification failures.

### Network Telemetry

Monitor:

- Firewall allow/deny counts.
- Network policy deny events.
- New or anomalous egress destinations.
- DNS query failures and unusual domains.
- TLS handshake failures and certificate expirations.
- New public endpoints/services.
- Unusual flow volumes or data egress.
- Security group/firewall rule changes.

### Artifact Telemetry

Monitor:

- Artifact pushes/deletions/overwrites.
- Signature verification failures.
- Missing or invalid provenance/attestations.
- Missing SBOMs or digest mismatches.
- Vulnerability findings exceeding thresholds.
- Registry policy changes.
- Artifact pulls from unauthorized sources.
- Runtime image digests differing from release records.

### Identity Telemetry

Monitor:

- Anomalous logins or token issuances.
- Unexpected OIDC federation claims.
- Role binding/IAM policy changes.
- Privileged deployments.
- Deployments outside release windows or lacking approvals.
- Anomalous secret access.
- Expired credentials or failed rotations.
- Break-glass activations.
- Denied API actions and privilege escalation attempts.

### Alerts Need Owners and Actions

A useful alert specifies identity, resource, environment, timestamp, violated policy, change reference, and runbook. For example, a "signature verification failed" alert should guide quarantining the artifact and verifying digest and builder rather than emitting a generic error.

## 13. Pre-Production Verification Workflow

Checks can be structured sequentially from network to runtime:

1. **Create a trust-boundary map.** Document network zones, source control, builders, registries, deployment platforms, and runtime.
2. **Inventory network flows.** Identify ingress, egress, east-west, DNS, TLS, and management paths.
3. **Verify network policies.** Check allowlists, appropriate default-deny, flow logs, and negative tests.
4. **Identify artifact sources.** Record repositories, revisions, dependencies, builders, and build workflows.
5. **Verify artifact integrity.** Check digests, signatures, provenance, and SBOMs.
6. **Apply vulnerability policies.** Assess findings, exceptions, owners, and expirations.
7. **Inventory deployment identities.** Separate human, build, publish, deploy, runtime, and controller identities.
8. **Review authorization.** Check RBAC/IAM scopes, short-lived credentials, JIT, and separation of duties.
9. **Review secrets.** Verify storage, access permissions, rotation, and revocation procedures.
10. **Check admission/runtime.** Verify workloads run only approved artifacts and configurations.
11. **Run allow/deny tests.** Test both legitimate behaviors and actions that must be denied.
12. **Verify audits/alerts.** Reconcile actors, digests, policy results, and deployment events.
13. **Drill incidents.** Practice revoking credentials, quarantining artifacts, and restoring network policies in appropriate environments.
14. **Record ORR evidence.** Owners, outcomes, residual risks, exceptions, and review dates.

~~~mermaid
flowchart TD
    A["Map trust boundaries"] --> B["Verify ingress, egress, east-west, DNS and TLS"]
    B --> C["Verify source revision and trusted builder"]
    C --> D["Verify artifact digest, signature, provenance and SBOM"]
    D --> E["Apply vulnerability and promotion policy"]
    E --> F["Verify CI/CD and deployment identities"]
    F --> G["Verify RBAC, secrets and approvals"]
    G --> H["Verify admission and runtime digest"]
    H --> I["Run allow/deny and incident tests"]
    I --> J["Review audit, alerts and ORR evidence"]
~~~

## 14. Sample Security Verification Record

The template below illustrates recording verification status for a service. It is not a standard schema of any cloud provider, registry, or cluster.

~~~yaml
deployment_security:
  service: order-api
  owner: commerce-platform
  environment: production

  network:
    ingress:
      allowed_sources:
        - approved-api-gateway
      public_management_endpoint: false
    egress:
      policy: allowlist
      allowed_dependencies:
        - order-database
        - payment-provider
        - observability-collector
    east_west:
      default_policy: deny
      service_authentication: mtls
    dns:
      resolver: approved-internal-resolver
    tls:
      certificate_validation: required
      expiry_alert_days: 30

  artifact:
    source_repository: approved-commerce-repository
    protected_revision_required: true
    trusted_builder: approved-ci-workflow
    immutable_digest_required: true
    signature_verification: required
    provenance_verification: required
    sbom_required: true
    vulnerability_policy: approved-release-policy
    registry: approved-production-registry

  identities:
    build_identity: scoped-ci-build
    publish_identity: scoped-artifact-publisher
    deploy_identity: production-order-api-deployer
    runtime_identity: order-api-workload
    short_lived_credentials: required
    production_approval: required
    least_privilege_review: passed

  runtime:
    admission_policy: enforced
    deployed_digest_matches_release: verified
    runtime_drift_monitoring: enabled

  evidence:
    network_negative_test: "link-to-test"
    signature_verification: "link-to-verification"
    provenance_record: "link-to-attestation"
    sbom_report: "link-to-sbom"
    identity_access_review: "link-to-review"
    deployment_audit: "link-to-audit"
    incident_runbook: "link-to-runbook"

  exceptions:
    count: 0
    owner: null
    expiry: null

  review:
    reviewer: security-and-service-owners
    reviewed_at: "YYYY-MM-DD"
    next_review: "YYYY-MM-DD"
~~~

Values in the template are illustrative. Dependency lists, resolvers, registries, identities, policies, and verification statuses must reflect the real environment. Never write secrets, tokens, or private keys into records.

## 15. Runbooks for Network, Artifact, and Identity Incidents

Runbooks must enable on-call teams to isolate, stop ongoing changes, and recover in a safe sequence.

### Network Policy Blocks a Valid Dependency

- Identify service, source/destination, port, and onset time.
- Inspect policy changes and flow logs.
- Verify DNS, routes, certificates, and service identities.
- Cross-check dependency inventory and change records.
- If an emergency exception is required, restrict source/destination/port and expiration.
- Test connectivity and monitor post-change.
- Revoke the exception once the standard policy is fixed.

Never open all egress to resolve a single blocked dependency. Pinpoint the exact required flow.

### Invalid Artifact Signature or Provenance

- Halt promotion/deployment of the artifact.
- Quarantine the affected digest if a process exists.
- Verify registry, builder identity, and signing identity.
- Compare source revision, build record, and digest.
- Check for key compromise or pipeline modification.
- Rebuild the artifact from a trusted builder if appropriate.
- Verify signatures, provenance, SBOMs, and vulnerability policies.
- Assess environments that already deployed that digest.
- Save evidence and open a security incident if signs of compromise appear.

Never bypass signature checks just to push a release through. Any exception requires formal approval and narrow scope.

### Deployment Credential Exposed

- Revoke or disable the credential/identity per procedure.
- Stop pipelines or sessions using the affected identity.
- Inspect deployment, IAM, network, and secret changes in audits.
- Identify which artifacts/digests were deployed.
- Assess runtime workloads and access logs.
- Create a new identity with least-privilege scope.
- Redeploy or rotate workload credentials if needed.
- Verify no old tokens or role bindings remain.
- Complete incident review and update access policies.

### Artifact Registry Unavailable

- Assess impact on new pulls and running workloads.
- Check registry health, replication, and quotas.
- Use an approved mirror/cache if available.
- Verify digests/signatures still match.
- Avoid switching to untrusted registries just to keep deploying.
- Assess release RTO and rollback capability.
- Document recovery constraints and notify owners.

## 16. Periodic Reviews and Change Management

Controls can erode over time as services, dependencies, registries, runners, identities, or environments are added. A one-time readiness review does not replace continuous verification.

### When to Re-Review?

- Adding ingress/egress dependencies.
- Changing subnets, VPCs, clusters, namespaces, or service meshes.
- Changing registries, builders, signing services, or CI workflows.
- Changing base images, build toolchains, or dependency policies.
- Changing deployment identities or IAM roles.
- Changing admission policies, network policies, or secret managers.
- Exposing new public endpoints or management paths.
- Moving regions, accounts, or cloud providers.
- Changing release/approval workflows.
- Detecting credential compromise or artifact integrity issues.

### Drift Detection

Compare live configurations against approved policies:

- Firewall/security group rule drift.
- Deleted or loosened `NetworkPolicy` objects.
- New IAM/RBAC bindings.
- Registry allowlist or retention changes.
- Disabled admission policies.
- Deployed image digests mismatching release records.
- Workloads running under unlisted service accounts.
- Expiring certificates or invalid issuers.

Every drift needs severity, owner, remediation deadline, and a decision on whether to auto-revert or require approval. Legitimate emergency changes must be documented afterward per break-glass policy.

## 17. Feeding Results into Operational Readiness Review

ORR must confirm the three control layers form a verifiable chain from source to running workload.

Questions to answer:

- Are trust boundaries and dependency maps clear?
- Do ingress, egress, and east-west flows have owners and allowlists?
- Is default-deny or an equivalent control enforced where appropriate?
- Are DNS, TLS, certificate rotation, and management access verified?
- Do artifacts have source revisions, builder identities, and build records?
- Do digests, signatures, provenance, and SBOMs match the exact same artifact?
- Do vulnerability exceptions have owners and expirations?
- Does the registry enforce push/pull separation, immutability, and auditing?
- Are build, publish, deploy, and runtime identities separated by task?
- Are credentials short-lived, minimally scoped, with rotation/revocation procedures?
- Do production approvals bind to digests and change references?
- Do admission policies reject non-compliant artifacts or workloads?
- Do runtime digests match release records?
- Do tests prove network denials, unauthorized deployments, and invalid artifacts are rejected?
- Can audits trace actor, artifact, approval, and environment?
- Are runbooks ready for network blocks, artifact compromise, and credential compromise?

Three readiness statuses can be used:

| Status | Conditions Related to Security Verification |
|---|---|
| **Ready** | Network, artifact provenance/integrity, and deployment identities are verified; deny tests, audits, and runbooks pass |
| **Ready with actions** | Controlled exceptions remain with owners, expirations, compensating controls, and authorized acceptance |
| **Not ready** | Running artifacts cannot be verified, deployments use uncontrolled credentials, or critical network exposures remain unrestricted |

Different services may use different tools per layer, yet require equivalent evidence. ORR evaluates control outcomes and operability, not merely the presence of a security product.

## 18. Example: Verifying an Order API Release

A team prepares to release Order API to Kubernetes. Source is reviewed; CI builds a container image and pushes to an internal registry; a GitOps controller deploys the image to production.

### Network

The team defines:

- Internet reaches the API only via an approved gateway.
- Pods receive traffic only from the gateway and authorized services.
- Order API connects only to declared databases, payment provider, and telemetry collector.
- The database is non-public.
- Management endpoints are reachable only from the management zone.
- mTLS is enabled for internal services per policy.

Connectivity tests confirm allowed flows work and connections to the database from unrelated namespaces are denied.

### Artifact

The release record logs source commit, build workflow, builder identity, image digest, provenance, signature, and SBOM. Vulnerability scanning surfaces one finding, assessed and resolved per policy prior to promotion. Production manifests reference the verified digest.

Admission policies reject tag-only images and images lacking valid signatures. The team confirms the staging-tested image shares the exact digest queued for production.

### Identity

The CI build identity only reads source and builds artifacts. The artifact publisher only pushes to build repositories. The deployment identity updates only the Order API production namespace. The GitOps controller reconciles only its assigned cluster scope. The runtime workload identity accesses only required databases and secrets.

Production promotion requires approval bound to the digest and change reference. Audits record approver, deployment actor, revision, and rollout outcome.

### ORR Evidence

ORR reviews network flow tests, denied connection tests, provenance/signature verifications, SBOMs and vulnerability reports, IAM/RBAC reviews, admission denial tests, runtime digest comparisons, and deployment audits. The team also drills revoking the deployment credential in a test environment and verifies the pipeline can no longer deploy using the old token.

Once all essential controls pass and remaining exceptions are accepted under proper authority, the service owner can issue a readiness decision backed by clear evidence.

## 19. Common Mistakes

**Trusting the entire internal network.** One compromised workload can move laterally. Restrict east-west traffic and authenticate service identities.

**Controlling only ingress.** Workloads can still exfiltrate data or call untrusted endpoints. Maintain egress inventories and policies.

**Using tags as artifact proof.** Tags are mutable. Require digests, signatures, and provenance.

**Checking artifacts only in CI.** Manifests or registries can change post-build. Re-verify at promotion/admission and reconcile runtime digests.

**Treating SBOMs as safety certificates.** An SBOM only lists components. Pair it with vulnerability policies, risk assessments, and remediation.

**Sharing credentials for build and deploy.** A compromised build pipeline can alter production. Separate identities and permissions.

**Storing long-lived access keys in runners.** Compromised runners expose credentials. Prefer federation and short-lived tokens.

**Using admin privileges to resolve deploy errors.** Widens blast radius. Scope roles by environment and namespace.

**Skipping deny-path tests.** Configurations may look right without being enforced. Test allow and deny across network, artifacts, identities, and APIs.

**Failing to bind approvals to digests.** Approved contents may differ from deployed contents. Approvals must bind to immutable artifacts.

**Ignoring runtime drift.** Workloads may run images or policies diverging from release records. Maintain runtime inventories and drift alerts.

**Leaving break-glass unaudited.** Emergency privileges can turn into standing access. Enforce time limits, alerts, and post-use reviews.

## Conclusion

Verifying network controls, artifact provenance, and deployment identities requires proving the path from source to running workload is protected at every boundary. Network policies restrict connections; artifact provenance, signatures, digests, and SBOMs verify origin and contents; deployment identities, RBAC, short-lived credentials, and approvals govern who may change production.

Controls are trustworthy only when tested under both allow and deny scenarios, paired with drift telemetry and runbooks for network, artifact, or credential compromises. When ORR can trace dependencies, artifact digests, builders, approvers, deployment actors, and runtime state with evidence, operations teams have a clear basis for safe deployment and service handoff decisions.
