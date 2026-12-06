# Verifying Deployment Pipelines and Environment-Specific Access Permissions

A pipeline running green in a test environment does not prove that a service can be safely deployed to production. A pipeline might use the wrong artifact, skip a check step, fetch the wrong secret, deploy to the wrong account, or grant overly broad permissions to runners. Conversely, a pipeline with multiple approval steps can still be unsafe if credentials are shared across environments or if there is no evidence showing which version was deployed.

A readiness review needs to verify both **the path of the artifact** and **the permissions used by pipelines and operators in each environment**. The team must prove that artifacts are built, checked, signed, and promoted under control; each environment has appropriate access boundaries; deployment actions are recorded; and rollouts can be stopped or rolled back when results fail.

## 1. Objectives of a Secure Deployment Pipeline

A deployment pipeline is an automated or controlled sequence of steps to deliver a service version from source code to a running environment. A reliable pipeline must achieve these objectives:

- **Repeatability:** the same source revision and build inputs produce identifiable and verifiable artifacts.
- **Integrity:** artifacts are not replaced or modified outside approved processes.
- **Traceability:** commits, builds, dependencies, checks, approvers, and environments associated with a release are known.
- **Compatibility:** artifacts and configurations fit the target runtime, schema, dependencies, and environment.
- **Environment isolation:** permissions, secrets, networks, and resources for dev/test/staging/production are properly scoped.
- **Least privilege:** the pipeline only holds permissions required for the current step and target environment.
- **Stop and recovery capability:** gates, rollout controls, rollback/roll-forward mechanisms, and accountable owners exist.
- **Auditability:** sensitive actions carry identity, timestamp, purpose, and outcome.

Pipelines are part of the production system. If a pipeline can modify code, configuration, IAM, secrets, or databases, it can exert impact equivalent to service administrative privileges. Therefore, pipelines must be evaluated as operational and security components during ORR.

## 2. Distinguishing CI, Artifact Build, and CD

Stages are typically divided into:

- **Continuous Integration (CI):** fetches source, checks formatting/linting, runs unit/integration tests, analyzes code, and builds artifacts.
- **Artifact publication:** stores artifacts in a controlled registry or repository, attaching versions/digests and metadata.
- **Continuous Delivery/Deployment (CD):** promotes verified artifacts across environments, applies configurations, and deploys workloads.
- **Post-deployment verification:** verifies health, smoke tests, SLIs, logs, alerts, and business behavior after deployment.

CI success only proves that configured CI steps met their criteria. It does not prove a production deployment has the right permissions, right configuration, or recovery capability. Likewise, CD should not treat a successful apply command as proof that the service is usable.

### Build Once, Promote the Same Artifact

A useful principle is to build the artifact once from a defined source revision, then promote that exact artifact through test, staging, and production. Do not rebuild separately per environment because separate builds can pull different dependencies or produce different content.

Each artifact needs an immutable identifier, typically a digest or non-overwritable version. Environment-specific configuration is loaded at deployment time from the corresponding configuration source, while the binary/container image stays unchanged. If different builds are required due to target platforms or technical constraints, document the reason, build inputs, and relationships among artifacts.

For example, the `order-api` image is built from commit `abc123` with digest `sha256:...`. The pipeline deploys that exact digest to staging, runs checks, and then promotes the approved digest to production. Do not use mutable tags like `latest` as the sole release identifier.

## 3. Designing Stages and Quality Gates

A pipeline may include the following stages:

1. **Source validation:** identify repository, branch/tag, commit, and review status.
2. **Build:** create binaries or images from a controlled build definition.
3. **Automated tests:** run unit, integration, contract, and regression tests per scope.
4. **Security and dependency checks:** scan source, dependencies, images, IaC, and configuration against policies.
5. **Artifact publication:** push artifact to registry, compute digest, store metadata, and sign/attest if required.
6. **Deploy to test/staging:** use the exact environment's identity and secrets; verify migrations, config, and smoke tests.
7. **Approval/protection gate:** check promotion conditions, approvers, and change windows if applicable.
8. **Production rollout:** canary, rolling, blue-green, or another appropriate strategy.
9. **Post-deployment verification:** check health, representative transactions, SLIs/SLOs, and alerts.
10. **Release completion:** record version, outcome, actor, and evidence links.

### Gates Must Have Explicit Criteria

Each gate must answer:

- What is checked and which data source is used?
- What are the pass/fail criteria?
- Which results may be overridden and who holds authority?
- When it fails, where does the pipeline stop and what state are resources left in?
- Are logs or evidence artifacts available for review?

For example, a security scan should not just show a "passed" status if policy allows ignoring all findings. State the blocked severities, approved exceptions, expiration dates, and owners. Similarly, test coverage is only one signal; do not rely on a single coverage threshold to assert release quality.

### Controlling Pipeline Changes

Pipeline definitions, reusable workflows, build scripts, and deployment templates are all code capable of altering release behavior. Review changes, protect branches, vet actions/plugins used, and restrict pipeline permissions. Avoid granting pipelines triggered by untrusted pull requests access to production secrets or write permissions to official registries/releases.

## 4. Artifact Provenance and Release Integrity

Artifact provenance describes where an artifact came from, by which process it was created, and with what inputs. It is the basis for verifying that a production artifact is indeed the artifact that passed all check steps.

Information to attach to a release:

- Repository and commit SHA.
- Build workflow/pipeline version and run ID.
- Builder identity, build time, and build environment.
- Dependency lockfile, base image, and toolchain version.
- Artifact name, version, and immutable digest.
- Test reports, security scans, SBOM, and relevant policy results.
- Signature or attestation if adopted by the organization.
- Approvers and promotion history across each environment.

### Digest, Signature, and Attestation

A digest identifies artifact content at the time of calculation. A signature helps verify the signing source and integrity per trust policy. An attestation records claims about the build process or checks performed. They complement each other; a digest alone does not prove the artifact came from trusted source, and a signature is only meaningful when signing keys and identities are protected.

Production pipelines should verify digests and, where policy dictates, verify signatures/attestations before deploying. Registries must restrict overwrite/delete permissions and maintain appropriate retention. Do not allow every pipeline or developer to write to artifact repositories used for production.

### SBOM and Dependency Provenance

A Software Bill of Materials (SBOM) lists software components in an artifact according to the tool's format and granularity. SBOMs aid impact investigation when dependency vulnerabilities or license issues arise. Bind the SBOM to the exact artifact digest and maintain a process to update it when dependencies change.

An SBOM does not by itself prove there are no vulnerabilities. Combine it with scans, policies, vulnerability data sources, and finding remediation workflows. Record the scan timestamp since vulnerability data can change after an artifact is built.

## 5. Promotion Across Environments

Promotion advances the same verified release to the next environment according to defined conditions. Each environment may have different gates because risk levels and usage purposes differ.

| Environment | Purpose | Common Checks | Deployment Permissions |
|---|---|---|---|
| Development | Fast feedback for developers | Build, unit tests, lint, basic checks | Developer or CI identity scoped to dev |
| Integration/Test | Verify cross-component interactions | Integration/contract tests, schema, dependencies, and test data | CI/CD identity restricted to test |
| Staging/Pre-production | Production-like rehearsal | Smoke, load, security, migration, config, and release rehearsal | Separate deployment identity with appropriate gates |
| Production | Serve real users | Approval/protection, rollout, SLIs, alerts, and post-deploy checks | Separate production identity and policy-compliant approvers |

Do not promote solely because the same branch was deployed in staging. Prove matching artifact digests, validated target configuration, compatible migrations and dependencies, and passing mandatory gates.

### Separating Artifacts and Environment Configuration

Artifacts should remain unchanged across environments. Varying values such as database endpoints, feature flags, resource limits, and secret references are drawn from environment-specific configuration. Validate configuration before deploying and record a non-secret config version/hash.

If an artifact must be changed after staging, treat that release as a new artifact and re-run required checks. Do not directly modify an image or package after signing/attestation while keeping the old digest or release identity.

## 6. Access Boundaries Across Environments

Each environment requires clear identity and permission boundaries. The goal is that a bug or leaked credential in dev/test does not automatically permit changes to production.

### Separating Accounts, Projects, Subscriptions, or Clusters

When supported by the platform, separate environments along appropriate administrative boundaries. For example, dev/test and production have separate accounts or subscriptions, separate network segments, separate secret stores, and separate quotas. Cluster/namespace isolation can be useful, but it does not fully replace account boundaries if cluster or cloud admin privileges remain shared.

There is no single isolation model. Decisions must be based on blast radius, security requirements, manageability, and cost. Even on a shared platform, prove that policies prevent lower-environment identities from accessing production resources.

### Role-Based Access Control

RBAC assigns permissions by role rather than ad-hoc grants per individual. Common roles include:

- **Developer:** reads logs/metrics and deploys to dev; no default permission to modify production.
- **Test/QA:** runs tests and deploys to test per process.
- **Release manager:** coordinates releases, confirms conditions, and monitors rollouts.
- **Production deployer:** automated identity with restricted deployment permissions on designated production resources.
- **Approver:** approves promotions or sensitive changes per policy.
- **Operator/on-call:** observes, handles incidents, and executes granted operational actions.
- **Security/platform administrator:** manages policies, identities, and platforms under segregated privileges.

Roles are illustrative. Map them to actual IAM/RBAC, specifying who can grant permissions, who can approve, and who can modify policies. Avoid allowing the same identity to modify pipelines, self-approve, and deploy to production without additional controls.

### Least Privilege and Action-Based Permissions

Permissions must be restricted by:

- Environment/account/project/namespace.
- Specific resource or resource group.
- Required actions: read, deploy, update, delete, secret read, IAM change.
- Validity duration and usage conditions.
- Invocation source: workflow, branch, repository, or workload identity.

For example, an application deployment pipeline may be allowed to update a deployment and read the service's referenced secrets in the production namespace, but must not be granted permission to create IAM administrators, delete backups, or alter account-wide network policies.

## 7. Using Workload Identity and Short-Lived Credentials

Long-lived credentials in CI/CD pose a major risk: if leaked in logs, artifacts, or runners, an attacker can use them until revoked or expired. When supported by the platform, prefer workload identity federation or OIDC so pipelines receive short-lived credentials.

### General OIDC Flow

1. The CI runner issues an identity token with claims about issuer, audience, repository, branch/ref, workflow, or environment.
2. Cloud IAM or the identity provider verifies issuer, audience, and trust conditions.
3. If claims match policy, the pipeline is issued short-lived session credentials for the designated role.
4. Credentials may only be used within their validity window and granted permission scope.
5. Audit logs record principal/role, session, resource, and action.

Trust policies must restrict claims tightly enough. Do not check only a generic issuer; restrict audience, repository/project, branch or tag, workflow, and environment as supported by the platform. Avoid allowing any branch or any repository in an organization to assume a production role.

### Short-Lived Credentials Are Not Automatically Safe

Short-lived tokens can still be abused during their validity window if a workflow or runner is compromised. Limit scope, control workflow sources, harden runners, avoid printing tokens to logs, and monitor sensitive actions. If static secrets are unavoidable, ensure owners, secure storage, rotation, expiry, auditing, and revocation plans exist.

### Separating Identities by Environment and Purpose

Do not use one deploy role with permissions across all environments. Create separate identities for dev/test/staging/production, each with its own trust policy and permission set. A build identity might only write artifacts; a deploy identity might only read artifacts and update workloads; a migration identity holds separate permissions, is gate-triggered, and is audited.

## 8. Managing Secrets in the Pipeline

Pipelines may need secrets to access registries, database migrations, signing services, or deployment platforms. Secrets must be fetched from a secret manager using the job's identity with restricted read permissions.

Principles:

- Never hard-code secrets in repositories, Dockerfiles, workflow YAML, scripts, or test fixtures.
- Do not pass secrets via command-line arguments if there is risk of exposure in process listings or shell history.
- Log masking is a risk-reduction layer, not an excuse to print secrets or allow arbitrary debug dumps.
- Scope secrets by environment and job; do not expose production secrets to pull requests from forks or untrusted branches.
- Prefer short-lived secrets, dynamic credentials, and workload identities.
- Maintain rotation, expiry, revocation, and suspected-leakage response procedures.
- Avoid leaving secrets in artifacts, caches, build logs, test reports, or workspace files after a job finishes.

Secret references should be versioned or recorded via metadata so it is clear which credential a release used, without recording secret values in the release manifest. For certificates or signing keys, manage trust chains, rotation, and the ability to verify previously signed artifacts.

## 9. Approvals, Separation of Duties, and Protected Environments

Production deployments typically require additional controls compared to test. Mechanisms may include protected environments, required reviewers, change windows, branch protection, signed release tags, or change tickets.

### Approvals Must Have Context

Approvers need visibility into:

- Artifact digest and source revision.
- Test/security gate results and open findings.
- Environment, rollout scope, and timing.
- Associated migration/config changes.
- Risks, rollback plan, and stop conditions.
- Post-deploy accountable owner and dashboards to monitor.

An approve button without context or an automated approval that fails to check actual conditions creates only an illusion of control. Record approver identity, timestamp, approved target, and any overrides.

### Separation of Duties

For high-risk changes, the person proposing or building the artifact may not simultaneously be the production approver. Organizations may require two reviewers, security approval, or change authority depending on change type. The same rigor need not apply to every release; policies should be risk-based and aligned with internal regulations.

### Emergency Deployment

Emergency processes need to be fast yet controlled: activation criteria, authorized personnel, temporary permission scope, auditing, verification methods, and post-incident review. Do not use shared admin accounts or bypass all gates without logging. Afterward, revoke temporary permissions and update the change record.

## 10. Verifying Environment-Specific Access Permissions

Do not simply read an IAM policy and conclude permissions are correct. Verify granted permissions, credential acquisition paths, and actual identity behavior.

### Permission Matrix

| Identity | Dev | Test | Staging | Production |
|---|---|---|---|---|
| Developer user | Read/write per role | Read or run tests per policy | Restricted read if needed | No default deploy permission |
| CI build identity | Build and write artifacts per scope | No deploy permission needed | No deploy permission needed | No runtime permission |
| CI test deploy identity | May deploy to test | Deploy/test resources | No default permission | No permission |
| Staging deploy identity | Not needed | Read artifacts | Deploy staging | No permission |
| Production deploy identity | Not needed | Read artifacts if policy allows | Promote verified releases | Restricted workload deployment |
| Migration identity | Per corresponding environment | Run test migrations | Rehearse migrations | Separate permissions, time limit/gate, and audit |
| Break-glass operator | Not used routinely | Not used routinely | Per policy | Time-bound, audited emergency access |

This matrix is a reference template. Actual permissions must be based on platform resources and actions. Specifically, a "deploy" permission can indirectly allow executing code under a service account's privileges; evaluate the runtime permissions the workload receives as well.

### Positive and Negative Testing

- **Positive test:** a valid identity can perform its assigned action, such as deploying the right service into the designated namespace.
- **Negative test:** an identity cannot perform out-of-scope actions, such as a staging role failing to read production secrets, a developer failing to modify production deployments, or a build identity failing to delete release artifacts.

Negative tests are crucial because policies may contain wildcards, inherited permissions, or broader role bindings than expected. Testing must be conducted safely against test resources or using appropriate policy simulation mechanisms—never attempt to delete or modify production resources to prove access is denied.

### Checking Indirect Permissions

A pipeline might lack direct database access yet have permission to update a deployment to run an arbitrary container using a service account with database admin privileges. Evaluate the full privilege chain:

`pipeline identity -> deploy permission -> workload/service account -> data/secret access`

Similarly, permission to edit pipeline templates or reusable workflows can lead to code execution with production secrets. Protect workflow sources, runners, artifacts, and deploy permissions alike.

## 11. Deployment Strategies and Stop Conditions

Pipelines must deploy in a manner that limits blast radius and provides signals for continuation decisions.

### Rolling Deployment

Replaces old instances with new instances in batches. Check readiness, remaining capacity, PodDisruptionBudget if using Kubernetes, cross-version compatibility, and behavior when a rollout is paused.

### Canary Deployment

Routes a small percentage of traffic or a user group to the new version first. Monitor error rate, latency, saturation, and business metrics before expanding. Canaries need representative traffic; 1% of traffic might miss tenants or uncommon flows.

### Blue-Green Deployment

Prepares a parallel new environment, verifies it first, and then shifts traffic. Evaluate the cost of doubling compute resources, data synchronization, sessions, queues, DNS, and ability to switch back to the old environment. If both versions write data simultaneously, schemas must be compatible.

### Feature Flags

Feature flags decouple code deployment from feature activation. Flags need owners, scopes, safe defaults, auditing, and expiration dates. Disabling a flag does not automatically undo data or side effects already generated.

### Rollout Stop Conditions

The pipeline or release controller should stop when:

- Health checks, smoke tests, or core transactions fail.
- Error rate, latency, availability, or burn rate exceeds defined thresholds.
- Migration errors, config mismatches, or dependency compatibility errors occur.
- New replicas fail readiness, crash-loop, or show abnormal saturation spikes.
- Security gates or artifact verification fail.
- An identity receives out-of-scope permissions or accesses the wrong environment.

Thresholds must be defined upfront and linked to actions: pause, roll back, disable flag, shift traffic, or trigger the incident process. Do not automatically roll back when doing so could cause data loss or worsen state; apply the appropriate runbook.

## 12. Release Rollback and Recovery

Release rollback shifts traffic or workloads back to a previously known-safe version. It may involve rolling back images, manifests, configurations, feature flags, or traffic routing. However, application rollback does not automatically reverse database migrations or side effects already committed.

Before permitting automated rollback, confirm:

- The old artifact still exists with the exact digest and can be pulled from the registry.
- The old version is compatible with the current schema and data.
- Old configuration and secret references remain valid.
- Queues/events are handled safely when consumers revert to the previous version.
- There are no destructive migrations or new data that old code cannot understand.
- Traffic/sessions can shift back without causing duplicates or dropped requests.
- Smoke tests and SLIs exist to confirm rollback success.

If rollback is unsafe, options may include rolling forward, disabling functionality via feature flags, shifting traffic to degraded mode, or executing data recovery under a separate procedure. Decisions require an owner and evidence.

### Testing Rollback

Do not merely store rollback scripts. Rehearse them in staging or a representative environment, measure execution time, verify data state, and check alerts. Record application versions, configs, schemas, secret versions, and operation order. If the procedure requires special production permissions, test those permissions in an approved exercise.

## 13. Auditing, Logging, and Release Evidence

Every deployment must generate a record traceable from source to runtime. At a minimum, record:

- Release ID, artifact digest, and source commit.
- Pipeline/workflow ID, run URL or log reference, and pipeline version.
- Builder/deployer identity and target environment.
- Config version/hash and safe secret reference metadata.
- Test, scan, signature/attestation, and gate results.
- Approver, change ticket, and overrides if any.
- Deployment strategy, start/end timestamps, rollout percentage, and outcome.
- Post-deployment verification, SLI snapshot, alerts, and incidents if any.
- Rollback/roll-forward actions, actors, and outcomes.

Audit logs must be protected against unauthorized modification or deletion per organizational requirements. Never log secrets, tokens, or private keys. During investigations, logs must allow identifying the principal and action without exposing credentials.

### Linking Releases to Runtime State

Applications should safely expose version/build metadata via endpoints or telemetry so operators know which instances are running. Release ID, commit SHA, and config version can be attached to metrics/logs/traces in a cardinality-controlled manner. Avoid using labels with unbounded values or sensitive data.

## 14. Example: Promoting a Release Through Staging to Production

A team releases `order-api` from commit `f31a9c2`. CI runs lint, unit tests, integration tests, dependency scans, and builds the container image. The artifact is pushed to the registry with an immutable digest, accompanied by an SBOM and build metadata.

The staging pipeline deploy identity has permission only to update workloads in the staging account/namespace and read staging secrets. After deployment, the pipeline runs smoke tests, checks database connectivity, runs synthetic order transactions, and monitors error rate/latency. The release record stores the digest, config version, and results.

When promoting to production, the protected environment requires the approver to review the release diff, scan results, migration plan, rollout strategy, and rollback conditions. The production deploy identity receives short-lived credentials via OIDC with a trust policy restricted to the repository, workflow, and environment. This identity has permission to update designated workloads and read required secret references, with no account-wide administrative privileges.

The pipeline deploys a 5% traffic canary and monitors order creation transactions, p95 latency, error rate, and database saturation. If conditions remain within thresholds, the rollout expands in stages. If errors breach thresholds, the pipeline pauses and triggers the runbook; the team verifies schema compatibility before rolling back to the old image.

In the ORR, the team provides identical artifact digests in staging and production, provenance, gate reports, OIDC trust policies, the IAM matrix, negative tests proving the staging identity cannot read production secrets, approval records, canary metrics, rollback drills, and audit logs. Thus, readiness conclusions rest on behavior and evidence rather than merely a green pipeline status.

## 15. Workflow for Verifying Pipelines and Environment-Specific Permissions

```mermaid
flowchart TD
    A[Reviewed source revision] --> B[CI build and automated tests]
    B --> C[Scans, SBOM, and policy checks]
    C --> D[Publish immutable artifact and provenance]
    D --> E[Deploy to test using test identity]
    E --> F[Integration/smoke/performance checks]
    F --> G[Promote same digest to staging]
    G --> H[Protected gate and approval]
    H --> I[Verify artifact, config, and production identity]
    I --> J[Canary/rolling/blue-green deployment]
    J --> K[Post-deploy SLIs and business verification]
    K --> L{Criteria met?}
    L -->|Yes| M[Complete release and audit]
    L -->|No| N[Pause, rollback, or roll-forward]
    N --> O[Verify recovery and record]
    O --> M
```

### Verification Steps

1. **Review pipeline definition:** confirm source, actions/plugins, runners, permissions, and trigger conditions.
2. **Verify artifact:** build a sample release and verify digest, provenance, SBOM, and signature per policy.
3. **Verify promotion:** prove staging and production receive the exact same artifact digest.
4. **Verify identity:** verify actual principal, token claims, role assumptions, and environment-specific permissions.
5. **Negative access tests:** verify lower-environment identities are denied access to production resources.
6. **Verify secrets:** confirm secrets are fetched from the right store/environment, do not appear in logs/artifacts, and have rotation/revocation.
7. **Rehearse release:** execute deploy, pause, resume, and post-deploy verification in an appropriate environment.
8. **Rehearse rollback:** restore the previous release and verify schema, config, secrets, queues, and SLIs.
9. **Review audit:** trace a release from commit to runtime and confirm every action has an attributed identity.

## 16. Common Mistakes

- **Green pipeline equals production ready:** pipelines can skip runtime, permission, or configuration checks.
- **Building separately per environment:** artifacts can differ despite having the same release label; hard to prove what was tested is what was deployed.
- **Using mutable tags as release identifiers:** tags can point to different content after testing.
- **One credential for all environments:** a flaw in test can open a path to production.
- **Granting runners admin permissions to avoid permission errors:** blast radius is too large and auditing is difficult.
- **Checking direct permissions only:** deploy permissions can indirectly grant runtime privileges to workloads.
- **Assuming OIDC alone is secure enough:** overly broad trust policies or unprotected workflows can still obtain production roles.
- **Assuming log masking is enough to protect secrets:** secrets can still leak into artifacts, caches, debug outputs, or process arguments.
- **Approvals without context:** approvers do not know the digest, tests, migrations, and rollback conditions being approved.
- **Staging mirroring production means identical permissions:** environments need similar configuration, but identities and secrets must remain isolated.
- **Assuming image rollback is always safe:** schemas, data, events, and side effects may be incompatible with older versions.
- **Deploy command succeeding means release is complete:** transactions and SLIs must be verified post-deploy.
- **Skipping IAM negative tests:** policies can inadvertently grant access via wildcards or inherited roles.
- **Shared emergency access without auditing:** hard to determine who modified production and hard to revoke access.

## 17. Evidence Required in an Operational Readiness Review

ORR requires an evidence package connecting pipeline, artifact, identity, deployment, and recovery.

| Evidence Group | Contents | Review Question |
|---|---|---|
| Pipeline definition | Workflows, triggers, runners, reusable actions, permissions, and gates | Is the pipeline reviewed and protected against untrusted changes? |
| Build provenance | Commit, build ID, builder, toolchain, and dependencies | Can the origin of the artifact be determined? |
| Artifact integrity | Digest, registry policy, signature/attestation, SBOM | Is the production artifact the exact tested artifact? |
| Promotion history | Digests per environment, config versions, and gate results | Are the same artifact and right configuration promoted to the right target? |
| IAM/access matrix | Users, CI identities, deploy roles, approvers, and resource scopes | Are permissions isolated by environment and least privilege? |
| OIDC/trust policy | Issuer, audience, repository, branch, workflow, and environment claims | Can only trusted workflows obtain production roles? |
| Secret controls | Secret manager, references, rotation, auditing, and log handling | Are secrets prevented from leaking or being used across environments? |
| Approval/change record | Approvers, release scope, risks, exceptions, and timestamps | Do production decisions have sufficient context and separation of duties? |
| Deployment verification | Rollout logs, smoke tests, SLIs, alerts, and business checks | Is the service usable after deployment? |
| Recovery evidence | Rollback drill, compatibility, RTO, and recovery outcomes | Can the service roll back safely when a release fails? |
| Audit | Principal, action, resource, timestamp, and outcome | Is there complete traceability of who did what in which environment? |

Evidence should record timestamp, environment, release ID, artifact digest, policy version, and verifier. A point-in-time IAM config snapshot is insufficient if permissions are inherited from groups, organization policies, or other roles; effective permissions must be traced and actual behavior tested.

### Pre-Go-Live Review Questions

- Does the pipeline have source control, reviews, and trusted triggers?
- Is the artifact built once, identified immutably, and promoted with the same digest?
- Are build provenance, SBOM, signatures/attestations, and scan results bound to the exact artifact?
- Do quality gates have clear pass/fail criteria, exceptions, and owners?
- Do dev/test/staging/production have separate identities, secrets, and permissions?
- Do OIDC trust policies properly restrict repository, branch, workflow, audience, and environment?
- Are developer or staging identities denied access to production resources?
- Do deploy roles hold indirect permissions exceeding the workload's scope?
- Do production approvals include sufficient information, separation of duties, and auditing?
- Do canaries/rollouts have stop conditions based on health, SLIs, and business transactions?
- Has rollback been rehearsed and verified compatible with schemas, configs, secrets, and events?
- Can a release be traced from commit to production instances and approvers?

## 18. Pipeline and Access Verification Checklist

1. Are pipeline definitions, runners, and reusable workflows reviewed, versioned, and protected?
2. Are source revisions, build inputs, dependencies, and artifact digests traceable?
3. Are artifacts built once, stored immutably, and promoted with exact digests across environments?
4. Do tests, security scans, SBOMs, signatures/attestations, and policy gates produce clear results?
5. Does each environment have appropriate accounts/projects/namespaces, networks, secret stores, and identities?
6. Do CI build, test deploy, staging deploy, production deploy, and migrations have separate identities?
7. Are permissions least-privilege by resource, action, environment, and duration?
8. Do OIDC trust policies restrict issuer, audience, repository, branch, workflow, and environment?
9. Have negative tests proven dev/test/staging identities cannot access production resources?
10. Are secrets fetched securely, absent from logs/artifacts/caches, and covered by rotation/revocation?
11. Do production approvals, separation of duties, and emergency access have policies/auditing?
12. Do rollouts have canary/health/SLI gates, pause conditions, and accountable owners?
13. Have rollback/roll-forward procedures been tested for schema, config, secret, and message compatibility?
14. Do release records contain commit, digest, config version, identity, approver, outcome, and audit links?
15. Do remaining exceptions and residual risks have owners, deadlines, and authorized risk acceptance?

Verifying deployment pipelines alongside environment-specific access permissions enables the team to prove the right artifact was delivered to the right place, by an identity with just enough permissions, through agreed-upon gates. When provenance, promotion, environment isolation, approvals, rollouts, and rollbacks all have evidence, ORR can evaluate production deployment readiness based on a traceable and operable chain of controls.
