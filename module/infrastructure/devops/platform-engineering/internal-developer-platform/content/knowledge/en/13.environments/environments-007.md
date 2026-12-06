# Preserving Environment Reproducibility from Versioned Inputs

Imagine a development team created a test environment for **orders-api** on Monday. By Friday, another developer picks the same template name, runs the same “Create environment” command, yet gets a different PostgreSQL version, new network rules, an image whose contents changed despite the same tag, and a test dataset containing different cases. Both believe they are verifying the exact same system, yet results are no longer comparable.

An **Internal Developer Platform (IDP)** only delivers effective self-service when a developer can say: **“I need to rebuild the environment used to test this release”** and the platform knows exactly **which inputs created that environment**, which inputs must be substituted safely, which parts cannot be reproduced identically, and **what evidence confirms the recreation meets its purpose**.

Within the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is designed as an **internal product** enabling developers to self-create services, provision resources, and deploy via golden paths—connecting the **service catalog, software templates, self-service APIs, policy guardrails, CI/CD, platform operations, and developer experience measurement**. This topic focuses on **environment reproducibility from versioned inputs**, a cross-cutting requirement across Platform Engineering, DevOps, SRE, security, and application teams.

Core message:

> **An environment is reproducible when required inputs are identified, version-pinned, or governed by explicit resolution rules; provisioning is repeatable; and outcomes are verified by critical properties—not merely an “apply succeeded” message.**

This lesson explains the boundary between recreation and data recovery, building environment blueprints/lock manifests, managing IaC and dependency versions, configuration, secrets, test data, drift, policies, lifecycles, evidence, and common failure modes.

## 1. What Does “Reproducing an Environment” Mean?

**Environment reproducibility** is the ability to recreate an environment from a **version-identified input contract** to reach state and behavior satisfying **published equivalence criteria**.

The key is **functional equivalence for the goal**, not necessarily **byte-for-byte identity**. Two environments provisioned from the same blueprint may have different IPs, different resource IDs, certificates issued at different times, or rotated secrets. As long as network policies, resource types, API contracts, schemas, and test behaviors hold, they still qualify as successfully reproduced.

### Levels that may be required

| Level | What to reproduce | Appropriate evidence |
| --- | --- | --- |
| **Structure/topology** | Resource types, network boundaries, account/region policies, dependency relationships. | IaC plans, provider inventory, policy checks. |
| **Runtime** | Kubernetes/runtime versions, controller capabilities, application artifact. | Version/digest, observed runtime, health probes. |
| **Configuration** | Non-secret settings and override resolution. | Config revision/hash, schema validation, effective config checks. |
| **Identity and permissions** | Workload holds exact permitted access. | IAM evaluation, positive/negative access tests. |
| **Test data** | Schema and fixtures reproducing test results. | Migration version, fixture version/seed, dataset checks. |
| **Behavior** | User flows, APIs, and integration tests that must pass. | Test results, contract tests, and smoke tests. |
| **Operations** | Required logs, metrics, backup/recovery capabilities. | Observability checks, runbooks, and policy evidence. |

A preview used for UI review may need lower equivalence than an environment validating pre-production migrations. Therefore, **reproducibility must tie to environment purpose and risk profile**, never becoming a blanket promise of “100% identical to production.”

## 2. Distinguishing Reproducibility, Repeatability, Immutability, and Recovery

Frequently confused concepts:

| Concept | Question | Example |
| --- | --- | --- |
| **Reproducibility** | Can an environment meeting equivalence criteria be rebuilt from known inputs? | Rebuild `orders-pr-217` from blueprint and artifact digest. |
| **Repeatability** | How consistently does the same process yield results under similar conditions? | Creating previews with the same profile repeatedly without errors. |
| **Idempotency** | Does resending the same intent create extra resources or unintended mutations? | Retrying Create does not provision two databases. |
| **Immutability** | Is an artifact/input version protected from content changes once published? | Image pinned by digest. |
| **Reconciliation** | How are desired state and observed state compared and drift handled? | GitOps detects wrong replica count. |
| **Backup/restore** | Can saved data/state from an earlier timestamp be restored? | Restore PostgreSQL from backup. |
| **Disaster recovery** | Can services and data recover within RPO/RTO targets? | Recover app + DB + DNS after a region outage. |

**Recreate is not restore.** Terraform can provision a fresh empty database of the same type, yet it cannot restore millions of production orders. Data recovery requires backups/replication, RPO/RTO targets, verification procedures, and separate permissions.

**Idempotency does not automatically guarantee reproducibility.** A duplicate create request is deduplicated, yet if the blueprint still pulls the `latest` image tag, today's environment and next week's may differ.

## 3. Four Input Groups to Identify

To reproduce an environment, model at least four layers:

1. **Desired blueprint:** topology, runtime type, resource plans, network, quotas, and policies.
2. **Workload release:** artifact digest, config revision, migration/contract requirements, and workload type.
3. **Data/identity dependencies:** dataset profile/seed, secret references, IAM/workload identity, and upstream bindings.
4. **Execution context:** cloud account/region, cluster capabilities, provider APIs, capacity, external service versions, and timestamp.

Not every execution context attribute can be frozen. Providers update APIs, certificates expire, or cloud regions run out of capacity. Thus, specify **pinned attributes**, **constraint-bounded attributes**, and **runtime-discovered attributes**.

### Versioned input matrix

| Input | Version identifier/key to store | Store raw value in manifest? |
| --- | --- | --- |
| Software template | Template ID + version/commit | Store reference and appropriate metadata. |
| Environment blueprint | Blueprint ID + revision/hash | Store managed declaration. |
| IaC module | Source + immutable commit/digest or controlled version | Store source/ref; zero credentials. |
| IaC provider | Provider name, version constraints, and lock selection | Store lockfile/provider identity. |
| Container image | OCI digest + registry reference | Store digest; tag for display only. |
| Helm chart / deployment package | Chart version + immutable source/commit/digest if available | Store source/ref and values version. |
| Config | Config schema + revision/hash + precedence | Non-secret values or references only. |
| Secret | Secret manager ref + policy/version strategy | **Never** store plaintext secrets. |
| Workload identity | Identity profile/policy revision | Store scope and reference, never access tokens. |
| Data fixture | Generator version, dataset ID, seed, schema version | Store recipe; data payload per policy. |
| Database schema | Migration ID/version and compatibility requirements | Store references, do not copy real DB. |
| External dependency | API contract version, sandbox/live profile, target policy | Store logical binding and verification strategy. |
| Platform policy | Policy bundle ID/version + decision evidence | Store rule/reference and evaluation timestamp. |

This list is an **input contract**, not a requirement that every system use the same file format.

## 4. Relationship Model of Environment Versions

An environment can have multiple incarnations (re-provision runs), deployments, and resource bindings. **Template version** differs from **blueprint revision**, **artifact version**, and **observed runtime version**.

~~~mermaid
erDiagram
    TEAM ||--o{ ENVIRONMENT : owns
    ENVIRONMENT_CLASS ||--o{ ENVIRONMENT : defines_profile
    ENVIRONMENT ||--o{ ENVIRONMENT_RUN : instantiated_as
    BLUEPRINT_REVISION ||--o{ ENVIRONMENT_RUN : specifies
    ENVIRONMENT_RUN ||--o{ RESOURCE_BINDING : provisions
    RESOURCE ||--o{ RESOURCE_BINDING : used_by
    ENVIRONMENT_RUN ||--o{ DEPLOYMENT : hosts
    ARTIFACT ||--o{ DEPLOYMENT : runs
    CONFIG_REVISION ||--o{ DEPLOYMENT : configures
    DATASET_RECIPE ||--o{ ENVIRONMENT_RUN : seeds
    POLICY_BUNDLE ||--o{ ENVIRONMENT_RUN : evaluated_by
~~~

**Environment** is the logical object developers see. **Environment run/incarnation** is a specific provisioning instance with its own request/run ID, timestamp, input resolution, resource IDs, and lifecycle. Separating the two prevents bugs when a PR closes and reopens, creating fresh resources under the same environment name.

### Identifier examples

| Key | Hypothetical example | Immutable or mutable? |
| --- | --- | --- |
| `serviceId` | `orders-api` | Stable per service. |
| `environmentId` | `orders-pr-217` | Stable per PR/profile scope. |
| `incarnationId` | `orders-pr-217/run-03` | Every recreate receives a new ID. |
| `blueprintRevision` | `env-blueprints@commit-4a31` | Immutable if source is protected. |
| `artifactDigest` | `sha256:...` | Bound to artifact content. |
| `configRevision` | `orders-test-cfg-18` | Per config publication. |
| `dataRecipe` | `orders-fixtures-v3/seed-217` | Per reproducible dataset. |
| `resourceRef` | `cloud/account-a/region-a/db-628` | Specific provisioned resource; may differ per incarnation. |

Never use **branch name or namespace name** as the sole key across all history: names can be reused or changed while resource IDs, owners, or permissions differ.

## 5. Blueprint Is the Contract; Lock Manifest Is Proof of Resolved Versions

Separate two artifacts:

- **Environment blueprint:** describes **intent** and allowed options, e.g., “testing, shared sandbox, PostgreSQL small plan, synthetic fixtures.”
- **Resolved environment manifest/lock record:** captures **concrete input versions** and sources resolved at provisioning time, e.g., template commit, IaC provider versions, artifact digest, and config revision.

A blueprint may allow a **supported version range**; upon provisioning, record the exact chosen value. Otherwise, two requests using the same profile at different times can yield different results without traceability.

### Declarative blueprint (hypothetical)

~~~yaml
# Illustrative schema for an IDP, not a pre-installed standard API/CRD.
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentBlueprint
metadata:
  name: orders-preview-small
  labels:
    environmentClass: testing
spec:
  ownerPolicyRef: policy://team-owned-preview/v3
  isolationProfile: sandbox-namespace
  runtimeProfile: kubernetes-preview-standard
  infrastructure:
    sourceRef: git://platform/blueprints/orders-preview
    revision: commit-4a31
    databasePlan: postgres-ephemeral-small
  deployment:
    templateRef: template://services/http-api/v7
  data:
    recipeRef: dataset://orders-fixtures/v3
    seedSource: proposal-id
  lifecycle:
    defaultTtlHours: 24
    maxLifetimeHours: 168
  checks:
    - network-isolation
    - identity-bound
    - dataset-ready
    - workload-health
~~~

URIs and IDs are illustrative only. A real blueprint must pass schema validation, edit authorization, ownership checks, and compatibility with supported runtimes; this YAML cannot be applied verbatim to Kubernetes.

### Resolved lock record (hypothetical)

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: ResolvedEnvironmentInputs
metadata:
  environmentId: orders-pr-217
  incarnationId: run-03
spec:
  blueprint:
    source: git://platform/blueprints/orders-preview
    revision: commit-4a31
  provisioner:
    moduleRevision: commit-b72e
    providerLockRef: artifacts://platform/locks/preview-2026-12
  runtime:
    profileRevision: kubernetes-preview-standard/v6
    capabilitySet: preview-capabilities/v3
  workload:
    serviceId: orders-api
    sourceRevision: commit-abc123
    artifactRef: registry.example.org/orders-api
    artifactDigest: sha256:illustrative-placeholder
    configRevision: orders-test-cfg-18
  data:
    recipeRef: dataset://orders-fixtures/v3
    seed: 217
    schemaVersion: orders-schema-18
  security:
    policyBundleRef: policy://team-owned-preview/v3
    workloadIdentityProfile: identity://orders/test-restricted/v2
    secretRef: secret://team-checkout/test/orders-api
    secretVersionPolicy: current-approved-at-provision
  constraints:
    region: sandbox-region-a
    isolationTier: shared-sandbox
~~~

**The placeholder digest is invalid** for running real images. Keys and paths are hypothetical schemas; real lockfiles require content hashes/signatures if integrity verification is mandated.

Important: **`secretVersionPolicy: current-approved-at-provision`** does not pin one secret value across time. If reproducing a credential version is needed for investigation, use controlled mechanisms/permissions; never retain old secrets outside retention, rotation, and security policies.

## 6. “Same Inputs” Does Not Guarantee “Same Outputs”

Sources of *nondeterminism* can make two environments differ even with identical blueprint versions:

- Cloud generates different resource IDs, IPs, timestamps.
- Managed databases select newer auto-applied provider patch versions.
- Mutable image tags or IaC module branches change content.
- Helm charts reference mutable base images.
- Current secret versions rotate between runs.
- External sandbox APIs change behavior or rate limits.
- Fixture generators use system random seeds or current wall-clock time.
- Capacity constraints force schedulers onto different zones/nodes.
- Runtime controllers, admission policies, and CRDs get upgraded.
- Stateful data mutates after creation.

Thus, environments need a **reproduction contract** stating:

1. Inputs that **can and must be pinned**.
2. Inputs **resolved per policy** whose outcomes must be recorded.
3. Attributes **permitted to vary** (IDs, timestamps, IPs) while satisfying constraints.
4. **Verification assertions** proving required equivalence.
5. Elements **impossible or forbidden to reproduce** (production data, revoked secrets).

Never claim “100% deterministic” when cloud APIs, data, and external dependencies sit outside your control.

## 7. Architecture Flow: From Request to Reproducible Evidence

~~~mermaid
flowchart TB
    DEV["Developer / CI / Portal request"]
    API["IDP Environment API"]
    POL["Identity + policy + quota"]
    RESOLVE["Resolve blueprint, modules, images, config, data recipe"]
    LOCK["Persist resolved inputs + provenance"]
    IAC["IaC / provisioner"]
    TARGET["Runtime, network, resources"]
    DEP["Deploy workload pinned digest"]
    VERIFY["Read observed state + contract tests"]
    REC["Environment registry + resource inventory"]
    CAT["Service catalog / status / evidence"]

    DEV --> API --> POL
    POL -->|"authorized"| RESOLVE
    POL -->|"denied"| STOP["Explain reason / allowed alternative"]
    RESOLVE --> LOCK --> IAC --> TARGET --> DEP --> VERIFY
    VERIFY -->|"pass"| REC --> CAT
    VERIFY -->|"fail / unknown"| FAIL["Failed / Reconciling + runbook"]
    FAIL -. "safe retry" .-> IAC
~~~

**The lock record must be persisted right at resolution time.** If the system saves only the blueprint name without saving resolved artifact/config versions, you cannot tell what a past run executed. When upstream sources change later, the lock record still explains the earlier run.

### Permission boundaries

Developers request via APIs authorized per team/environment; resolvers fetch metadata from authoritative sources; provisioners run with **separate, narrowly scoped machine identities**. Never run untrusted PR code under cloud administrator privileges merely to make environment creation convenient.

## 8. Versioning Software Templates and Golden Paths

Software templates generate service skeletons, CI/CD configs, IaC references, health checks, and metadata. Yet templates evolve over time: v2 adds observability, v3 tightens security defaults, v4 upgrades runtimes.

### Two distinct version layers to make visible

- **Template release:** e.g., `http-api-template/v7`, used when creating a service or environment.
- **Generated project/repository state:** code and configuration developers subsequently modify after scaffolding.

Never assume a service scaffolded from template v7 **still runs exact v7 contents**. Templates are starting points; once copied into a repository, code diverges. For reproduction, record **the actual repository revision** and **the version of active workflow/provisioning templates**.

### Template change governance

1. Release templates with versions and compatibility changelogs.
2. Check breaking changes against existing blueprints and services.
3. Provide migration guides for services created from older versions.
4. Pin template references for recreates requiring high fidelity.
5. Do not silently push `latest` changes onto all existing environments.
6. Track deprecations/security fixes; pinning an old version does not permit keeping known vulnerabilities indefinitely.

**Reproducibility and security patching are dual needs to reconcile**: old builds can be reproduced in isolated sandboxes for investigation, while production must follow supported-version policies.

## 9. IaC: Pinning Modules, Providers, and Execution Permissions

Infrastructure as Code (IaC) is key for describing topology and resource plans. Yet **“having Terraform files” does not ensure reproducibility** if modules point to mutable branches, provider versions float, or runs depend on unmanaged cloud account settings.

### Inputs to an IaC run

| Group | What to manage |
| --- | --- |
| **IaC source** | Repository/commit, protected module source/commit or fixed version. |
| **Provider selection** | Version constraints + provider lock selection. |
| **Toolchain** | CLI/engine version, runner/container tool images. |
| **Variables** | Non-secret input versions and resolution order. |
| **Backend/state** | State location, lineage/locking, permissions, encryption, and audit. |
| **Credentials** | Appropriately scoped workload identity/provider role; no plaintext commits. |
| **Policy** | Module/config validation, cost/quota, security checks, and approvals. |
| **Provider context** | Cloud account, region, quotas, available services, and API behavior. |

### Illustrative Terraform configuration example

~~~hcl
terraform {
  required_version = "~> 1.9.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

module "preview_network" {
  source = "git::https://git.example.org/platform/preview-network.git?ref=COMMIT_SHA_PINNED"
  environment_id = var.environment_id
}
~~~

**This is an illustrative snippet, not guidance to pick specific latest versions or providers for a live system.** The `ref` must be replaced with an existing, governed commit hash; tool/provider versions must fit the operating environment. With Terraform, **`.terraform.lock.hcl`** records selected provider dependencies and checksums within supported scope. It **does not lock remote Git module code if the module ref remains mutable**, nor does it freeze cloud APIs or external managed services.

### Why version constraints are not absolute pins

Constraints like `~> 5.0` permit multiple provider releases. To reproduce exact selections, use **lockfiles**, integrity-checked installs, and recorded provisioner versions—never rely on a developer's laptop having a different cached plugin.

### IaC state differs from desired manifests

State holds information about managed resources, IDs, and sometimes sensitive attributes. It is **operational state** needing protection, not a “public input file” or business backup. Losing state complicates ongoing management; conversely, **copying old state into a new environment** risks pointing at live resources. Recreates need **fresh state with fresh identity**, except during controlled, intentional import/restore workflows.

## 10. GitOps, Kubernetes, Helm, and Runtime Versions

GitOps manages desired manifests, yet reproducibility requires versioning both **rendered outputs** and the inputs generating them.

### What to record

- Git commit of manifests/values.
- Helm chart version or source revision and chart dependencies.
- Per-environment values files/config revisions and override rules.
- Immutable container image digests and appropriate pull policies.
- Relevant Kubernetes API/cluster/runtime capability versions.
- CRDs, admission controllers, operators, and policy bundle revisions.
- Network/storage/ingress classes and required environment features.

### Deployment manifest example pinning image by digest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-pr-217
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.org/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            initialDelaySeconds: 3
            periodSeconds: 5
~~~

This is an illustrative manifest; the digest placeholder must be replaced with a real SHA-256 digest from the registry, the readiness path must match the app, and security/resource settings must be configured appropriately. **Kubernetes does not turn a mutable image tag into an immutable one just because the manifest sits in Git.**

### Rendered output differs from source values

When Helm charts or Kustomize render manifests, output depends on template versions, values, plugins, tool versions, and potentially cluster capabilities. Store a **rendered manifests checksum** or render-step artifact to reproduce/diff during investigations. Never assume “same chart version” yields identical Kubernetes objects when values or rendering tools differ.

## 11. Container Artifacts and the Software Supply Chain

Many environment discrepancies originate during build rather than provisioning:

- A Dockerfile uses `FROM image:latest`.
- Package managers resolve dependencies without lockfiles.
- Builds read current timestamps or fetch scripts from mutable URLs.
- Runner toolchains change versions.
- Repository tags are repointed to newer artifacts.
- Artifacts are rebuilt post-testing instead of promoting verified builds.

### Build inputs to capture

| Item to identify | Example | Purpose |
| --- | --- | --- |
| Source commit | Git SHA | Pin source code. |
| Build definition | Pipeline revision, Dockerfile commit | Pin build recipe. |
| Toolchain | Builder image digest, compiler/runtime versions | Reduce tool-induced drift. |
| Dependency resolution | Lockfiles, module/package versions | Prevent unintended dependency upgrades. |
| Base image | OCI digest | Limit unexpected base-layer changes. |
| Artifact result | OCI digest and registry ref | Pin deployed content. |
| Build evidence | Tests, scan results, provenance/attestation when present | Support origin and integrity verification. |

Byte-identical **reproducible builds** are an advanced target: builds often embed timestamps, file ordering, or unstable metadata. In an IDP, prioritize guaranteeing **deployed artifacts match the exact tested digest**; byte-for-byte rebuilds require extra controls and real digest comparisons.

### Build once, promote the digest

A golden path builds, tests, and publishes an artifact digest, then promotes **the same digest** through test, preprod, and production per policy. This avoids “production rebuilt differently from preprod.” Yet **identical images do not guarantee identical behavior** if configs, data, secrets, and upstreams differ; those must still be versioned/verified.

## 12. Effective Configuration Must Be Version-Resolved

Environment configuration often combines **base defaults + environment profile + region/team/tenant overrides + service-specific values**. Define exact precedence and non-overridable keys.

~~~yaml
# Illustrative schema explaining config resolution.
serviceId: orders-api
configuration:
  schemaRevision: orders-config-schema-v3
  baseRevision: base-http-service-v5
  environmentProfileRevision: testing-v6
  teamOverrideRevision: checkout-overrides-v2
  allowedOverrides:
    - logLevel
    - requestTimeoutMs
    - featureFlags
  enforcedByPolicy:
    - paymentEndpointClass
    - dataClassification
    - workloadIdentityProfile
  effectiveConfigHash: sha256:illustrative-config-hash
~~~

Key names and hashes are hypothetical. **Effective config** is the precedence-resolved outcome; **config sources** are individual versioned inputs. Saving only the base profile version while ignoring team overrides can misbehave on recreate.

### Separate config and code

Distinguish:

- **Artifact digest:** code/binary contents.
- **Non-secret config revision:** how the program is configured.
- **Secret refs/version strategy:** access rights issued by an authoritative system.
- **Runtime policy revision:** identity/network/quota limits.

Feature flags may be dynamic config; for flags managed by external services, record **snapshots or change event references** when past behavior needs investigation. Without snapshots/versions, “reproducing a release” may pick up newer flag states.

## 13. Secrets: Do Not Pin by Copying Passwords

Secrets have independent lifecycles. Credentials must rotate/revoke as needed; **pinning plaintext secrets forever for reproducibility is a dangerous design**.

### Proper representation

Store:

- **Secret reference** in an authoritative secret manager.
- **Workload identity profile** and permitted IAM/network scope.
- **Version/alias strategy**: policy-permitted fixed version, current-approved, or dynamic credentials.
- **Rotation policy** and safe version metadata when traceability is needed.
- **Verification**: workload accesses intended resources without reading others.

Never store:

- Plaintext tokens, API keys, DB passwords, private keys.
- Secrets inside image layers, build logs, CI artifacts, catalog snapshots.
- Expired/revoked old secrets for “exact recreate” when retention forbids it.

### When secrets have rotated

A preview recreated from an old blueprint may receive fresh credentials. This **still satisfies functional reproducibility** if permissions, issuer/audience, resource scope, and behavior meet the contract. If investigating an incident tied to an old secret version, rely on policy-compliant metadata/audit logs rather than assuming revoked credentials can be restored.

**Build runner, provisioner, and workload identities must stay separate.** An untrusted PR request must never inherit cloud admin rights or prod secrets just because it can recreate an environment.

## 14. Test Data Is a Versioned Input, Not Arbitrary Data

Testing requires repeatable data conditions to isolate code bugs from fixture drift. A dataset recipe can include:

- Schema/migration target.
- Fixture generator source/version.
- Fixed random seed per PR/test run.
- Data shapes, edge cases, and relational constraints.
- External sandbox/mocks version.
- Reset strategy and retention.
- Output dataset checksum, where feasible without violating security.

### Example data recipe

~~~yaml
# Example IDP TestDataRecipe, not a standard prebuilt config.
apiVersion: platform.example.org/v1alpha1
kind: TestDataRecipe
metadata:
  name: orders-fixtures-v3
spec:
  generator:
    imageRef: registry.example.org/testdata/orders-generator
    digest: sha256:illustrative-placeholder
    seed: 217
  databaseSchema:
    requiredVersion: orders-schema-v18
  scenarios:
    - successful-checkout
    - payment-declined
    - inventory-timeout
    - duplicate-event
  safety:
    classification: synthetic
    externalSideEffects: sandbox-only
  reset:
    mode: recreate-from-seed
~~~

A **fixed seed** alone is insufficient if generator code, libraries, locale/timezone, or system clocks alter data generation. When high test repeatability is needed, pin **generator artifact, schema, config, and clock assumptions**.

### Never copy production data by default

Production-derived data should be used only when genuinely required, through classification, minimization, proper processing/de-identification, and re-identification risk assessment, with clear owner, permissions, retention, and cleanup. **Never treat a production database backup as a general-purpose fixture.**

## 15. Database Migrations Complicate Reproduction Boundaries

A clean recreate can run migrations 1 → 18 to produce schema v18. Yet a production database may have evolved over years alongside data and one-off migrations, so its result is not strictly equivalent to “running production at schema 18.”

### Two dimensions to examine

1. **Schema reproducibility:** can the final schema, indexes, constraints, extensions, and key attributes be built from migrations and engine versions?
2. **Data state reproducibility:** does test/recovery data come from an authorized source, version/backup, and meet consistency constraints?

| Case | Reproducibility | Conditions |
| --- | --- | --- |
| Empty test DB, versioned migrations | Usually good if scripts and runtime match. | Pin migration bundle, engine, and dependencies. |
| Synthetic fixtures | Good when generator/seed/schema are controlled. | Verify dataset checksum/behavior. |
| Production DB with transaction history | Cannot be rebuilt from schema and artifacts alone. | Backup/replication/recovery plan. |
| Destructive column/data migration | Recreating schema does not restore lost data. | Compatibility/migration design and recovery controls. |

### Expand-and-contract

When apps A and B must coexist during rolling updates, favor phased compatible migrations: add new structures, switch consumers, then drop old structures once safe. The IDP can supply workflows, policy gates, and migration evidence, while **application/data owners** own schema/domain logic.

## 16. External Dependencies and Inputs That Cannot Be Frozen

An environment does not live in isolation. It may depend on a payment sandbox, identity provider, email sandbox, upstream APIs, or auto-patched managed databases.

| Dependency | What can be pinned/recorded | What is hard to guarantee |
| --- | --- | --- |
| Internal API | API contract version, service ID, sandbox target. | Runtime state, data, traffic, and availability. |
| Managed PostgreSQL | Requested engine family/version, schema version. | Provider patch windows, storage topology, maintenance. |
| Payment sandbox | Account/mode and API contract version. | Sandbox data resets, rate limits, provider behavior. |
| Identity provider | Client/app registration config and identity profile. | Token expiry, key rotation, external availability. |
| Email/SMS sandbox | Provider account, test sink, allowlist. | Delivery timing and external service policies. |
| Network/DNS | Logical service endpoints and route policies. | Dynamic IPs, DNS propagation, and transient errors. |

A **reproduction contract** must state which dependencies can be **stubbed/mocked**, which require real instances, and acceptable divergence bounds. If a live external system must be used, govern side effects and permissions by policy rather than “reproducing” via real transactions.

### Time, randomness, and scheduling

Time-sensitive tests can use fake clocks, application-level time freezing, or relative timestamps. Concurrent tests may depend on scheduling order; instead of promising one exact trace, define **invariants** such as eventual convergence, at-least-once processing, and idempotency.

## 17. Reproducibility Profiles by Fidelity Level

An IDP can offer multiple tiers of reproducibility:

| Profile | Purpose | Required reproduction/verification |
| --- | --- | --- |
| **`Preview-functional`** | PR/UI review, basic integration. | Artifact/revision, config, synthetic fixtures, access, smoke tests. |
| **`Integration-contract`** | Verify API/message dependencies. | Contract versions, sandbox resource bindings, schema, integration tests. |
| **`Migration-validation`** | Validate schema migrations and backward compatibility. | DB engine range, schema versions, migration scripts/data recipes. |
| **`Release-candidate`** | Verify production candidate. | Same artifact digest, key runtime/policy/config semantics, rollout checks. |
| **`Performance-experiment`** | Evaluate load and performance. | Capacity assumptions, topology, load generator version, dataset scale. |
| **`Recovery-drill`** | Rehearse service/data recovery. | Infrastructure blueprint, backup references, restore steps, RPO/RTO checks. |

An environment can use **`preview-functional`** without production data. Never label a small staging setup “100% production parity” when it cannot validate capacity, real data, or all external services.

**Fidelity should be a set of verifiable criteria**, not a marketing badge.

## 18. Traceability and Evidence Recorded After Every Provision

An environment creation run should produce a **provenance record** usable for debugging and investigation:

| Field | Meaning |
| --- | --- |
| `requestId` / `environmentId` / `incarnationId` | Links request, logical environment, and specific provisioning run. |
| `actor` / `ownerTeamId` | Who requested and who is accountable. |
| Blueprint ID/revision | Desired topology and selected rules. |
| Resolver version | Logic and policy resolving profile/inputs. |
| Toolchain / providers / module locks | Tools and modules actually used. |
| Artifact digest / build provenance | Actual deployed workload build. |
| Config revision / secret refs | Configuration and credential contract (no plaintext). |
| Data recipe/seed/schema version | Data and migration conditions. |
| Policy decision ID/version | Guardrails evaluated at creation time. |
| Resource IDs / execution target | Real resources created with provider and scope. |
| Observed status/evidence | Verification results for Ready, network, DB, identity, and tests. |
| Timestamps / source freshness | When sources confirmed state. |

**Recording the lock manifest before provisioning** shows what the request intended to build; **recording observed inventory after provisioning** shows what was actually built. Both are essential for handling partial failures, drift, and recreating past runs.

## 19. Self-Service API Contract: Create and Recreate Differ

An IDP should distinguish **creating fresh from current profiles** from **recreating from locked inputs**:

- **`CreateFromBlueprint`:** select permitted blueprint, resolve input versions per current policy, record lock manifest, and provision.
- **`RecreateFromRun`:** read an old run's lock record, verify permissions, determine which components can be reused and which must be safely substituted.
- **`CloneForInvestigation`:** create a **new environment** for debugging from a valid recipe without touching production data/resources.
- **`ReconcileExisting`:** compare an existing environment's state to desired spec; does not mean delete and recreate.

### Example recreate request (hypothetical schema)

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentRecreateRequest
metadata:
  name: orders-pr-217-replay
spec:
  source:
    environmentId: orders-pr-217
    incarnationId: run-03
    resolvedInputsRef: manifest://environments/orders-pr-217/run-03
  target:
    environmentClass: testing
    profile: preview-functional
    region: sandbox-region-a
  reproduction:
    mode: equivalent-with-approved-substitutions
    preserveArtifactDigest: true
    preserveConfigRevision: true
    regenerateCredentials: true
    data:
      recipe: orders-fixtures-v3
      seed: 217
  lifecycle:
    ttlHours: 24
    cleanupOnExpiry: true
~~~

**`equivalent-with-approved-substitutions`** expresses explicit intent: an older policy bundle or provider version may no longer be permitted due to a vulnerability. The IDP must surface which substitutions occurred, compatibility evidence, and **differences from the original run**, never silently claiming “identical reproduction.”

### Asynchronous status response

~~~json
{
  "requestId": "recreate-req-904",
  "environmentId": "orders-pr-217-replay",
  "incarnationId": "run-01",
  "status": "accepted",
  "inputResolution": {
    "sourceRun": "orders-pr-217/run-03",
    "lockRef": "manifest://environments/orders-pr-217-replay/run-01",
    "substitutionsPendingApproval": 0
  },
  "statusUrl": "https://platform.example.org/environments/orders-pr-217-replay"
}
~~~

This example response carries no secrets and does not yet prove the environment is ready. The backend must verify **actor, owner, input integrity, policy, data classification, network, quota, TTL, target, and permissions** before provisioning resources.

## 20. State Machine: Lock Inputs First, Ready After Verification

Reproduction is a **stateful workflow**, not “run `init` and report green.”

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: invalid / unauthorized
    Validating --> Resolving: policy allows
    Resolving --> Blocked: missing or incompatible input
    Resolving --> Locked: version resolution complete
    Locked --> Provisioning: quota reserved
    Provisioning --> Verifying: resources created
    Provisioning --> Failed: partial error
    Verifying --> Ready: invariants verified
    Verifying --> Failed: assertion fails
    Failed --> Reconciling: safe retry
    Reconciling --> Verifying: resources aligned
    Ready --> Updating: authorized input change
    Updating --> Verifying: new generation deployed
    Ready --> Deleting: TTL / owner request
    Failed --> Deleting: cleanup requested
    Deleting --> Deleted: verified cleanup
    Deleting --> CleanupFailed: residual resource
    CleanupFailed --> Deleting: safe retry
    Deleted --> [*]
    Rejected --> [*]
    Blocked --> [*]
~~~

An implementation may separate Requested/Ready environment status from deployment run states. What matters is **never setting Ready merely because a provisioner exited with code 0**.

### Conditions to return Ready

- Valid blueprint/lock record with complete sources and version resolution.
- Required resources exist with accurate scope/owner.
- Network/identity guardrails actually enforce, not just policy object names.
- Artifact digest, config version, and workload placement match request.
- Data schemas, fixtures, and upstream contracts verified within profile scope.
- Runtime readiness, endpoints, and smoke/integration checks pass.
- Resource inventory, TTL, quotas, and support links updated.

If providers cannot verify state or dependency sources disconnect, return **Unknown/Reconciling/Failed** per contract rather than assuming pass.

## 21. Recreate from Zero or Mutate Existing Environment?

Two journeys serve different purposes:

| Strategy | How it works | When appropriate | Risks |
| --- | --- | --- | --- |
| **Clean recreate** | Create a new incarnation from lock/blueprint, provision new resources. | PR previews, sandboxes, test fixtures. | Provisioning cost; old data/state lost unless intentionally kept. |
| **In-place reconciliation** | Adjust running resources toward desired state. | Long-lived environments and non-destructive updates. | Drift, risk of replacing data-bearing resources. |
| **Immutable replacement** | Build new target, verify, then shift traffic/consumers. | Runtime slots, certain stateless services. | Needs proper migration, routing, and cleanup. |
| **Restore from backup** | Build infra then restore saved state. | Recovery drills or authorized data recovery. | RPO/RTO, consistency, post-snapshot transaction loss. |
| **Logical clone** | Duplicate structure and data recipe instead of real data. | Sandbox debugging/reproduction. | May not simulate every interaction with real data. |

**Clean recreate** is usually easier to verify when proving IaC/scripts rebuild from scratch. **In-place reconciliation** is necessary for stateful or production resources, yet can mask hidden bugs left by past manual tweaks.

### “Cattle vs. pets” is not license to wipe data

Stateless preview workloads can be treated as replaceable, yet databases with real data still require state, backup, and retention management. Never use reproducibility goals to justify wiping a production DB and “recreating” without a recovery plan.

## 22. Idempotency, Concurrency, and Generations

A developer clicks Recreate twice due to slow Wi-Fi. Two CI jobs create previews for the same PR concurrently. A stale webhook arrives after the blueprint updated. Without concurrency handling, the IDP can over-provision resources or reapply an old version.

### Key invariants

1. **Stable request identity:** same intent and idempotency key return the same request/run.
2. **Environment generation:** every desired-input change produces an explicit generation.
3. **Incarnation identity:** when deleted and recreated, never reuse reclaimed resource IDs.
4. **Compare-and-swap/fencing:** stale workers cannot update newer generation state.
5. **Atomic quota reservation:** concurrent requests cannot exceed team quota.
6. **Provider resource identity:** timeouts never trigger duplicate creates.
7. **Immutable lock record:** once a run begins, selected inputs are fixed; edits create a new record/version.

### Concurrency example

PR #217 has desired revision B. Build B runs slowly; the user pushes C, and build C finishes first. If the IDP takes the “most recently completed build” without checking **desired generation**, B can deploy after C even though it is no longer wanted.

Therefore, controllers must verify **source revision, run generation, and artifact digest** at apply time and confirm observed state before marking the catalog “Ready for C.”

## 23. Drift Detection: When a Live Environment Diverges from Its Blueprint

Even when created from versioned inputs, environments can change over their lifespan:

- Operators manually tweak IAM/networking.
- Cloud providers auto-apply DB engine patches.
- Deployment controllers run a digest differing from desired.
- Feature flags change without snapshots captured in the run.
- Cloud resources get replaced while bindings retain old provider IDs.
- Dependency APIs upgrade to incompatible contracts.

### Three-layer comparison

~~~mermaid
flowchart LR
    DES["Desired: blueprint + resolved inputs"]
    AP["Applied: IaC / GitOps / deployment history"]
    OBS["Observed: runtime + cloud + DB + IAM"]
    DIFF["Versioned compare + scope + timestamp"]
    DEC{"Drift / unknown / expected divergence?"}
    SAFE["Safe reconcile within policy"]
    REVIEW["Review data, security, destructive changes"]
    REPORT["Update evidence + catalog + alert"]
    DES --> DIFF
    AP --> DIFF
    OBS --> DIFF
    DIFF --> DEC
    DEC -->|"no drift"| REPORT
    DEC -->|"safe"| SAFE --> REPORT
    DEC -->|"high risk"| REVIEW --> REPORT
~~~

| Drift type | Example | Decision |
| --- | --- | --- |
| **Artifact drift** | Desired digest A, observed B. | Inspect rollout, source events/generations, and policy. |
| **Config drift** | Runtime hash differs from locked config revision. | Distinguish valid updates, manual edits, and incident mitigation. |
| **Security drift** | Test identity granted production permissions. | Prioritize isolation, investigate, and fix policies/permissions. |
| **Data/schema drift** | DB schema reached v19 while contract specifies v18. | Evaluate compatibility and data before any rollback. |
| **Infrastructure drift** | Storage plan/region differs from desired. | Evaluate capacity, blast radius, and replacement impact. |
| **Metadata drift** | Registry holds a `resourceRef` deleted at provider. | Reconcile IDs; never guess new resources. |
| **Approved divergence** | Provider bumped patch version within supported range. | Record observed version, compatibility evidence, and time-bound exception if needed. |

**Never blindly auto-reconcile destructive changes.** “Matching the blueprint” never outweighs preserving data, user safety, and recovery workflows.

## 24. Plan for Verifying Reproducibility

To claim an environment is reproducible, **test verified recreation** rather than merely reading YAML files.

### Multi-layer verification suite

| Layer | Verification | Example signals |
| --- | --- | --- |
| **Static validation** | Schemas, source refs, pinned versions, policies, and lock integrity. | No mutable `latest` or nonexistent commits. |
| **Provisioning** | IaC apply, resource IDs, owner labels, quotas, and targets. | Mandatory resources provisioned on right plans. |
| **Security** | IAM, network, data isolation, and secret ref access. | Testing lacks read access to production resources. |
| **Workload** | Observed digest, config hash, runtime readiness. | Artifact B and config `cfg-18` actually applied. |
| **Data** | Schema, fixture seed, checksums, and test invariants. | Migration 18, dataset holds required test scenarios. |
| **Integration** | API/message contracts, sandbox-only side effects. | Payment sandbox returns expected results; live blocked. |
| **Operational** | Logs/metrics/traces, cleanup/TTL, support links. | Developers can find failure reasons and runbooks. |
| **Equivalence** | Compare new run with source per published tolerances/invariants. | Different IPs yet identical network boundaries and contracts. |

### Positive and negative tests

**Positive:** test workloads read the test DB and call permitted mock payments.

**Negative:** test workloads **cannot** read prod DBs, prod secrets, or call live payment endpoints. Use canary/test-only targets to verify denials safely instead of testing dangerously against real customer data.

### Evidence should not be a single boolean

Record test ID, test suite version, data source, timestamp, target, result, and log links. A pass in yesterday's testing environment does not prove today's production environment satisfies the same policy.

## 25. When Should Recreate Tests Run?

Rebuilding every environment after every commit is unnecessary. Schedule based on **risk and verification value**.

| Trigger | Useful test |
| --- | --- |
| **Blueprint/template update** | Clean recreate in sandbox + policy/isolation checks. |
| **IaC provider/module upgrade** | Plan/diff review, integration environment, and resource lifecycle test. |
| **Runtime/cluster upgrade** | Recreate standard profile, CRD/admission compatibility. |
| **Application release candidate** | Artifact digest, config, schema, and smoke/contract tests. |
| **Data fixture generator update** | Deterministic replay and data assertions. |
| **Secrets/IAM policy change** | Positive/negative access tests, rotation/revocation checks. |
| **Before critical release** | Release candidate fidelity and recovery plan rehearsal per risk. |
| **Scheduled control assessment** | Drift, unsupported versions, stale resources, reproducibility failures. |
| **After incident** | Recreate relevant run in sandbox, verify root cause hypothesis. |

If clean recreates are expensive, use a **test matrix** across representative profiles plus static checks early; for data/production-critical cases, require stronger evidence. Never treat one green pipeline on a single sample as proof that all cloud/region/workload combinations work.

## 26. Updating Versioned Inputs Without Breaking Reproducibility

All inputs eventually need updates: security patches, provider versions, runtime upgrades, API contracts, policy rules. Pinning versions does not mean keeping old releases forever.

### An auditable version upgrade workflow

1. Propose new version and rationale (feature, fix, security, deprecation).
2. Classify impact on APIs/schemas, networking, IAM, resource replacement, cost, and data.
3. Create new blueprint/config/lock revisions without silently mutating old records.
4. Test in a sandbox via clean recreate to uncover discrepancies.
5. Run compatibility tests, negative security tests, and cleanup/restore as needed.
6. Document migration/rollback plans; for stateful data, require appropriate approvals.
7. Promote new profiles in waves/canaries or pilot groups.
8. Record observed versions and assess drift; handle old environments per deprecation policy.

### When an old pin is no longer safe

If an old image/provider version contains a severe vulnerability, the IDP can **refuse verbatim rebuilds** on shared infrastructure. Options include:

- Running in an isolated investigation sandbox if permitted.
- Applying an approved patch and recording a **substitution manifest**.
- Using artifact/config snapshots for offline diffing only.
- Restricting permissions and blocking connectivity to real-data systems.

The message must be transparent: **“Reproduced with approved substitutions”** differs from **“reproduced with exact original inputs.”**

## 27. Reproducibility Across dev, test, preprod, and production

An IDP should share a **common model**, without copying every attribute across environment tiers.

| Component | Often shareable | Must separate or verify per environment |
| --- | --- | --- |
| **Artifact digest** | Can promote same digest across test → preprod → prod. | Release policy and runtime readiness. |
| **IaC modules/templates** | Can use versioned modules. | Plans, tenant/account, regions, availability zones, and SLOs. |
| **Config schema** | Data types and validation rules. | Effective values, business flags, endpoints. |
| **Secret integration mechanism** | Secret manager patterns, workload identity mechanisms. | Secret values, version scopes, IAM permissions. |
| **Data schema** | Migration patterns and compatibility tests. | Real/synthetic data, retention, backups. |
| **API/message contracts** | Contract definitions and test tooling. | Sandbox/live providers and side effects. |
| **Observability** | Labels, tracing standards, dashboard templates. | SLI/SLO, alert routing, retention, data access. |
| **Lifecycle tooling** | Registry, status, auditing, reconciliation. | Preview TTLs; production decommission controls. |

**Production parity** should be interpreted as **similarity in properties crucial to verification goals**, not identical secrets, data, or replicas. A small preprod setup can reproduce deployment mechanics yet cannot prove performance under production load.

### Promotion fidelity

If an artifact passing preprod has digest B, production should deploy the same digest B when the golden path requires it. Simultaneously verify config revisions, secrets/access, dependency compatibility, and production policy gates. An identical artifact alone does not tell you the DB schema or payment API contract version.

## 28. Reproducibility and Disaster Recovery: Complementary, Not Substitutes

Environment reproducibility helps prepare for disaster recovery, yet **cannot replace data backups or failover testing**.

### A recovery plan needs two input groups

**Versioned infrastructure and apps:**

- Blueprint/module/provider versions, accounts/regions, identities.
- Runtime/container artifacts, configs, policies, and resource bindings.
- Network routing, DNS, observability, and deployment controls.

**State to recover:**

- Backup/snapshot/replication references and required decryption keys.
- Restore points, consistency metadata, encryption, and access controls.
- Procedures to restore databases, queues, object stores, and external integrations.
- RPO/RTO, dependency startup order, validation, and traffic cutover.

### Limits to publish

- **RPO** measures allowable data loss in time relative to recovery targets.
- **RTO** is the committed target duration to restore service levels.
- Successfully provisioning VPCs, clusters, and workloads does not prove data restored accurately.
- Backups may not automatically align with newer schemas/runtimes.
- Decryption keys or restore credentials must follow recovery policies, never embedded in Git blueprints.

A recovery drill must measure **environment rebuild + data restore + service validation + routing**, not just running `terraform apply`.

## 29. Using Lock Records to Safely Reproduce Production Bugs

Suppose `orders-api` production hits a bug on artifact B with config `cfg-42`, PostgreSQL schema 19, and payment API v3. A developer needs to reproduce the bug to fix it.

An appropriate journey:

1. Select the incident time window and deployment record for the exact region/target.
2. Fetch source commit, artifact digest, config revision, and dependency versions at that moment.
3. Fetch recorded blueprint/lock manifest, policy versions, and resource bindings.
4. Decide which data to simulate via synthetic fixtures or approved production-derived data.
5. Create a **new incarnation in a sandbox**, using separate workload identities and secret refs.
6. Replace the live payment provider with a contract-compatible sandbox/mock, explicitly recording the substitution.
7. Run reproduction tests, comparing observed behavior and evidence against the incident.
8. Do not claim “root cause proven” if remaining data/traffic differences could still matter.
9. Post-investigation, clean up per TTL, retain fitting test evidence, and revoke permissions.

### What can and cannot be reproduced

You can reproduce **artifacts, config structure, schemas, controlled fixtures, and policy behavior** within limits. It is hard or forbidden to reproduce **real customer transactions, revoked ephemeral credentials, simultaneous external provider outages, or random network events**. Clearly state conclusion confidence.

## 30. Cleanup, TTL, and Identity of Recreated Runs

An ephemeral environment may be recreated many times as a PR updates. Each provisioning must have its own **incarnation ID** and **resource inventory** so cleanup never deletes a newer environment.

~~~mermaid
sequenceDiagram
    actor Dev as Developer / CI
    participant API as IDP Environment API
    participant REG as Environment registry
    participant POL as IAM / Policy / Quota
    participant WF as Provisioning + Cleanup
    participant CLOUD as Cloud / Runtime

    Dev->>API: Recreate environment from locked run
    API->>REG: Resolve source inputs + new generation
    API->>POL: Authorize, quota, data, and policy
    POL-->>API: Approved + reservation
    API->>WF: Create incarnation run-04
    WF->>CLOUD: Provision scoped resources
    CLOUD-->>WF: Resource IDs + observed versions
    WF->>REG: Persist inventory + verification evidence
    REG-->>API: Ready / Failed + conditions
    API-->>Dev: Environment ID, incarnation, and status
    Dev->>API: Delete old incarnation / TTL expires
    API->>WF: Cleanup run-03 with generation fencing
    WF->>CLOUD: Delete only run-03 owned resources
    CLOUD-->>WF: Verified deletion or partial failure
    WF->>POL: Reconcile quota after confirmation
~~~

### Safeguards needed

- Same `environmentId`, yet **`run-03` and `run-04` never share implicit resource ownership**.
- Old cleanup workers cannot delete new resources just because names look similar.
- Shared resources with remaining consumers are not deleted alongside old previews.
- Secrets, IAM grants, DNS, volumes, managed DBs, and backups have clear lifecycles/retention.
- `Deleted` confirmation relies on provider/resource state, not just accepted delete calls.
- Quotas release only per actual resource state and published policies.

**Good reproducibility demands good reclamation.** If every recreate spawns another database/IP that is never cleaned up, reproducibility just makes orphaned resources faster.

## 31. Service Catalog: Tracing from Running Environments Back to Locked Inputs

Developers should be able to navigate in both directions:

**Current view:** service → environment → deployment → observed artifact/config → resource bindings.

**History/replay view:** deployment/run → resolved inputs → blueprint/template/IaC modules/provider versions → test/verification evidence.

| Displayed attribute | Appropriate authoritative source |
| --- | --- |
| Service ID/owner | Service metadata/team registry. |
| Environment class/instance/lease | Environment registry/control plane. |
| Blueprint/lock record | Versioned manifest repository/artifact store. |
| Artifact digest/provenance | CI/registry/build evidence. |
| Desired deployment/config | GitOps/config service. |
| Observed deployment/runtime | Runtime/deployment controller. |
| Resource existence/versions | Cloud/DB provider, IaC inventory. |
| Data recipe/schema | Dataset/migration registry and DB actual state. |
| Secret ref/version policy | Secret manager/IAM metadata within authorized scope. |
| Policy assessment | Policy engine and evidence providers. |
| Health/SLI/alerts | Monitoring systems with `observedAt`/freshness. |

The catalog can **aggregate snapshots and deep links**, yet must not become a competing source of truth. Never allow manually editing `observed artifact digest` if runtime is authoritative. When a source is unreachable, display **Unknown/Stale** with observation timestamp and remediation path.

### A useful summary card for developers

~~~text
Service: orders-api               Owner: team-checkout
Environment: orders-pr-217        Incarnation: run-04
Blueprint: orders-preview-small / commit-4a31
Toolchain: pinned provisioner + provider lock
Artifact digest: sha256:<verified-digest>
Config revision: orders-test-cfg-18
Dataset: orders-fixtures-v3 / seed=217
DB schema: orders-schema-v18
Policy: team-owned-preview/v3
Reproduction: Verified for preview-functional profile
Observed: runtime verified at 2026-12-01 10:00 UTC
Expires: policy-defined TTL
Links: resolved inputs | provisioning run | resources |
       tests | runtime | drift report | recreate | cleanup
~~~

This is a UI example, not real state. The IDP should let developers inspect **differences between runs** when substitutions or observed drift occur.

## 32. Measuring Reproducibility and Developer Experience

Do not measure this capability solely by the number of blueprints saved in Git. The destination is **developers rebuilding a fit-for-purpose environment with minimal toil, risk, and reasonable wait time**.

| Metric | Suggested definition | Accompanying breakdown |
| --- | --- | --- |
| **Locked input coverage** | Rate of environment runs recording all required inputs and provenance. | By profile, resource type, and criticality. |
| **Clean recreate success rate** | Rate of valid requests passing verification criteria from a clean state. | Exclude valid policy rejections as provisioning errors. |
| **Time to verified recreation** | From approved request to passing checks, p50/p90. | Separate resolving, queue, provisioning, data, deployment, and verify. |
| **Equivalence assertion pass rate** | Rate of reproduction contract invariants passing. | Ignore acceptable differences in IDs/IPs. |
| **Unpinned dependency rate** | Rate of critical inputs relying on mutable refs without recorded resolved versions. | By artifact, provider, module, chart, fixture. |
| **Unsupported pinned versions** | Runs/templates using versions outside support/security policy. | Pinning does not imply safe. |
| **Drift detection/recovery time** | Time to detect and resolve drift by risk tier. | Separate approved vs. unauthorized divergence. |
| **Recreate failure cause distribution** | Error shares from missing sources, version incompatibility, quota/capacity, provider, policy. | Helps prioritize golden path improvements. |
| **Cross-environment isolation violations** | Verified IAM/network/data boundary breaches. | Never trade safety to boost green rates. |
| **Recreation cost per useful run** | Resource cost per used/verified recreation. | Account for billing lag, storage, and cleanup. |
| **DX task completion** | Developers rebuild and debug without manual intervention. | Combine telemetry, surveys, and interviews. |
| **Cleanup completeness** | Rate of old run resources cleaned or validly retained. | Check cloud DBs, IAM, DNS, snapshots. |

### Example calculation of recreate success rate

In a pilot of **80 valid recreate requests** under the `preview-functional` profile, **72 requests** passed all checks within the target deadline.

\[
\text{Clean recreate success rate}
=\frac{72}{80}\times100\%=90\%
\]

These are hypothetical figures. Interpretation requires knowing why the eight failed: deleted source image, changed fixture generator, missing capacity, secret policy denial, provider outage, or failing tests. **Never “fix” by stripping verification checks** just to raise the rate.

### Time metrics must pair with quality

An environment provisioned in 90 seconds whose DB is unseeded and runtime unready **is not faster** than one taking 4 minutes that is immediately usable for review. Start and end measurements at the **published Ready contract**, not the Create button or `IaC apply` command.

## 33. Implementation Roadmap in an IDP

### Phase 1 — Pick a concrete journey

Pick a team needing to recreate preview/integration environments after PR updates or bug discoveries. Observe where inputs are currently stored and which discrepancies hinder repeatable tests.

### Phase 2 — Standardize identities and version contracts

Define environment ID, incarnation/run ID, blueprint revision, artifact digest, config schema/revision, dataset recipe, policy/version, and resource refs. Distinguish **pinnable**, **must-resolve**, and **constraint-verified** inputs.

### Phase 3 — Lock the most critical sources

Pin IaC source/modules, provider selections/lockfiles, builders/toolchains, image digests, config revisions, and fixture generators. Manage secret references via IAM/secret manager instead of plaintext.

### Phase 4 — Build APIs and per-run evidence

Create `CreateFromBlueprint` and `RecreateFromRun` for a small profile; record resolved lock manifests, observed resource inventory, run statuses, and verification results. Include idempotency, quotas, and cleanup.

### Phase 5 — Test failure modes

Test provider timeouts, partial resource creation, missing images, unsupported module versions, duplicate webhooks, rapid PR revisions, config drift, credential rotation, schema mismatches, and stuck cleanups.

### Phase 6 — Pilot with developers

Ask a second developer to recreate an environment without asking the original creator. Track time, manual interventions, errors, actual differences, and confusing UI attributes.

### Phase 7 — Expand with evidence

Add profiles for migration-validation, release candidates, and recovery drills. Integrate the service catalog, version lifecycle policies, security/deprecation rules, drift reports, and DX metrics. Never apply the exact same fidelity tier to every workload.

~~~mermaid
flowchart LR
    NEED["User journey + reproduction contract"]
    ID["Stable identities + owners"]
    LOCK["Versioned blueprint + resolved lock"]
    WF["Provision / deploy / verify"]
    QA["Recreate + negative tests + failure drills"]
    DX["Developer pilot + metrics"]
    EXP{"Fidelity, safety, and DX met?"}
    SCALE["Expand profiles / teams"]
    FIX["Fix contract, policy, or tooling"]
    NEED --> ID --> LOCK --> WF --> QA --> DX --> EXP
    EXP -->|"Yes"| SCALE
    EXP -->|"No"| FIX
    FIX -. "iterate" .-> LOCK
~~~

## 34. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| **“Same Terraform means reproducible.”** | Providers/modules/cloud state differ across runs. | Pin and record versions, context, lockfiles; verify observed state. |
| **Using `latest` image tag or mutable labels as identity.** | Workload contents change unexpectedly. | Pin artifact digests, provenance, and inspect observed images. |
| **Saving only blueprint name, omitting resolved versions.** | Cannot explain which dependencies an old run used. | Resolved lock manifests per run/incarnation. |
| **Saving all secret values for exact reproduction.** | Increases credential leak risk and breaks rotation/revocation. | Secret references, version policies, and identity checks. |
| **Using production data as default fixtures.** | Data leaks, compliance issues, side effects. | Synthetic data/versioned generators; dedicated workflow when source data is truly needed. |
| **Random fixtures without seeds/versions.** | Test failures hard to reproduce. | Seed + generator digest + schema/time assumptions. |
| **Treating IaC apply success as environment Ready.** | Workloads, DB, identity, or network not yet functional. | Readiness, policy, schema, and integration verification. |
| **Conflating environment ID with cloud resource ID.** | Recreating or moving regions breaks history/mapping. | Separate environment identity, incarnation, and resource inventory. |
| **Copying an old state file to spin up a new environment.** | State points to real resources, risking accidental edits/deletes. | Fresh state/ownership; import/restore only via controlled workflows. |
| **Keeping old versions forever for fidelity.** | Runtimes/providers carry vulnerabilities or go unsupported. | Version lifecycle, transparent substitutions, isolated sandboxes. |
| **Omitting config overrides and feature flags.** | Same image behaves differently. | Effective config hash/version, precedence, and flag snapshot refs. |
| **Reproducing production by wiping DB and reprovisioning.** | Data loss, fails DR. | Backups/restore, recovery workflows, and separate RPO/RTO checks. |
| **Not testing negative network/IAM paths.** | Test environments reach prod despite YAML saying sandbox. | Enforced IAM/egress + negative tests. |
| **Reconciling every drift by replacing resources.** | Deletes data or breaks shared dependencies. | Risk-aware plans, retention, approvals, and recovery constraints. |
| **Last-arriving event wins regardless of generation.** | Old run overwrites observed state of new run. | Fencing/version ordering and periodic reconciliation. |
| **Deleting namespace equals deleting environment.** | Databases, DNS, tokens, snapshots remain. | Cleanup inventory + provider verification + quota reconciliation. |
| **Counting manifests without testing recreates.** | Many files with no proof they actually work. | Clean recreation drills, fidelity assertions, and DX task success. |

## 35. Case Study: Rebuilding a Failing orders-api Environment

A company has **six backend teams** and an IDP using templates for preview/integration environments. On Dec 1, `orders-api` hit a bug on a PR. Developers want to rebuild the exact environment that surfaced the bug to verify a fix, yet hit issues:

- The **`preview-small`** blueprint always fetches the latest IaC module version.
- A provider uses a version range, yet the team did not commit the lockfile.
- Docker images use tag **`pr-217`**, overwritten when the PR force-pushed.
- The Helm chart pins a version, yet values come from the `main` branch at deploy time.
- The fixture generator uses current timestamps and random seeds.
- The payment sandbox just changed API behavior; its contract version was not recorded.
- Secret manager rotated a token; a developer wants to copy the old token into Git to “match the original environment.”
- Managed databases auto-upgraded a patch version, and recreated namespaces received new IPs.
- A test environment accidentally has network access to a production event topic.
- CI reported “deploy succeeded,” yet observed runtime still runs the old digest.
- When previews are deleted, managed databases and DNS records persist outside the cluster.

### Analysis tasks

1. **Define reproduction contract:** what must match, what can vary, and which differences must be documented?
2. **Identities:** propose `serviceId`, `environmentId`, `incarnation`/`runId`, `artifactDigest`, `resourceRefs`, and owner.
3. **IaC inputs:** define policies for pinning module commits, provider locks, and toolchain versions; distinguish lockfiles from cloud observed state.
4. **Artifacts:** fix mutable tag flows so build/test/deploy use immutable digests with provenance.
5. **Helm/GitOps:** record chart, values/config revisions, and rendered manifests checksums as needed.
6. **Test data:** establish a versioned/seeded/schema-bound fixture generator; distinguish determinism from real data.
7. **External APIs:** record payment sandbox contracts, evaluate if the bug still reproduces against the current provider; propose mocks/contract tests where needed.
8. **Secrets:** handle rotated credentials without copying old tokens into Git.
9. **Network/IAM:** write negative tests ensuring test workloads cannot reach the production topic.
10. **Desired/observed:** explain why CI success differs from runtime Ready and how to surface the running artifact.
11. **Version substitution:** if an old module/provider has a CVE or lost support, what can users do?
12. **State and recovery:** distinguish recreating a synthetic test DB from restoring a production DB from backup.
13. **Races:** handle late stale PR webhooks and concurrent recreate requests.
14. **Cleanup:** list resource inventory, shared/dedicated/retained items, and quota release conditions.
15. **KPIs:** select metrics for reproducibility success, version coverage, fidelity tests, build provenance, cost, and DX.

### A reference design

Build a **versioned `EnvironmentBlueprint`** and per-run **`ResolvedEnvironmentInputs`**. Attach artifact digest, IaC provider/module selections, chart/values revisions, config hash, data generator digest/seed, secret reference policies, and external contract references. When recreating, spin up a **new incarnation** with fresh identities and sandbox resources, never copying tokens or production data; record **substitutions** if provider patches or security policies mandate version changes. The backend returns a request ID, step-level status, and **verification evidence** covering observed runtime digest, schema, fixtures, network/IAM checks, and smoke tests. Cleanup uses the incarnation's resource inventory to avoid accidentally deleting shared resources.

**What cannot be concluded from YAML alone:** that cloud IPs must match, payment providers never changed behavior, old credentials still work, or the bug reproduces under every condition. Use assertions, timestamps, and evidence to accurately describe fidelity.

## 36. Implementation and Self-Assessment Checklist

### Inputs and identities

- [ ] Environment ID, incarnation ID, service ID, owner, and purpose defined.
- [ ] Blueprint/template/module sources have explicit versions or commits.
- [ ] Provider/toolchain versions and lockfiles stored with proper integrity.
- [ ] Deployed artifacts pinned by digest with source/build provenance.
- [ ] Config schemas, resolution precedence, and effective revisions recorded.
- [ ] Secret references/identity scopes carry version policies, zero plaintext values.
- [ ] Data recipes specify generator version/seed/schema and classification.
- [ ] External dependencies specify contracts, sandbox/live policies, and authoritative sources.

### Provisioning and verification

- [ ] API separates Create/Recreate/Reconcile with actor authorization.
- [ ] Lock record persisted pre-provisioning; observed inventory recorded post-provisioning.
- [ ] Idempotency, generations, quota reservations, and partial-failure recovery exist.
- [ ] Ready status relies on resource, runtime, data, IAM, and verification assertions.
- [ ] Negative tests cover cross-environment secret/network/data access.
- [ ] Source freshness, drift, and transparent substitutions evaluated.

### Lifecycle, data, and operations

- [ ] Recreate never arbitrarily corrupts production/shared state or uses revoked tokens.
- [ ] Data/backup recovery plans kept separate from infrastructure recreation.
- [ ] TTLs, cleanup, retained evidence, and resource ownership defined.
- [ ] Quotas and resource inventory reconciled post-cleanup.
- [ ] Catalog displays links, owners, locks/provenance, and observed states with timestamps.
- [ ] Runbooks exist for missing sources, version incompatibilities, provider errors, and drift.
- [ ] Measure clean recreate success, verified equivalence, lead time, security, and DX.

## 37. Takeaways

- **Environment reproducibility is a verifiable contract**, not just IaC plus a “Create” button.
- **Blueprints describe intent; resolved lock records capture exact chosen versions; observed inventory proves what resources were created.** All three are needed for traceability.
- **Pin critical inputs:** templates, modules, providers, builders, artifact digests, configs, fixture generators/schemas, and policy revisions; clearly note which external dependencies can only be constraint-verified.
- **Never store plaintext secrets to “reproduce identically.”** Manage secret references, workload identities, rotation, and per-environment access.
- **Artifact reproducibility, environment reproducibility, and data recovery are distinct.** Production state cannot be recovered solely by rebuilding empty clusters and databases.
- **Reproducibility means equivalence on critical properties**, accepting fresh IPs, resource IDs, or credentials when invariants pass.
- **Accepted/apply succeeded is not Ready.** Verify runtime digests, configs, data, dependency contracts, IAM/network, and relevant tests.
- **Even with versions, drift happens:** providers, data, dynamic configs, external APIs, and events change; maintain provenance, timestamps, reconciliation, and substitution records.
- **Design reproduction and reclamation together:** incarnation IDs, resource ownership, idempotency, TTLs, cleanup, and quotas prevent orphaned resources.
- **Measure developer outcomes:** ability to rebuild from scratch, environment accuracy, time to verified Ready, cost, safety, and ease of debugging.

**Self-review question:** If an `orders-api` preview was built from blueprint v3, artifact digest B, config `cfg-18`, and fixture generator v3, yet next week the cloud provider bumps a patch version, the payment sandbox alters behavior, and credentials have rotated, design a **recreate workflow** letting developers reproduce and verify the bug without production secrets/data. Which sources/versions must be stored, which differences are acceptable, what tests prove fidelity, and which status is returned when a dependency can no longer be reproduced?
