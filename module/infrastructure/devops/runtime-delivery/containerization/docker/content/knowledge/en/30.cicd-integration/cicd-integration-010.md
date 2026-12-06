# Retaining Artifacts and Evidence for Traceability and Rollback

An application is built in CI and deployed cleanly at 09:00. By 10:15, HTTP 500 error rates spike and operations wants to revert to this morning's version. However, the pipeline recorded only `image:latest`, `latest` has already been overwritten by a newer build, CI logs expired per retention policy, the Dockerfile changed, and the registry garbage-collected the old image. The team knows which Git commit ran earlier, yet has zero evidence that **rebuilding from that commit** produces the exact same bytes that served customers.

An even trickier scenario: the old image still sits in the registry, yet the deployment ran a non-backward-compatible database migration. Rolling back the old image restores the process only to crash against the new schema. Here you must separate **artifact rollback**, **configuration rollback**, and **data state recovery**.

This lesson belongs to the **CI/CD Integration** chapter of the Docker module. It establishes an auditable workflow linking commit, Dockerfile, BuildKit/Buildx, tests, SBOM/provenance, registry image digests, and release approvals all the way to runtime containers/Compose/Swarm and rollbacks. The goal is not storing "everything forever", but keeping **the right objects, right identifiers, right retention windows, and verifiable proof** of what was deployed and how to recover safely.

## Learning Objectives

After this lesson, you can:

1. Distinguish **build artifacts**, **deployment artifacts**, **test evidence**, **traceability metadata**, **data backups**, and **runtime state**.
2. Explain why Git commits, Docker image tags, image IDs, and registry digests cannot be used interchangeably.
3. Design a **build once → test/scan/verify → promote the same digest → deploy → record** flow.
4. Capture and retain Docker/Buildx metadata, image digests, platforms, SBOMs, provenance, signatures/attestations, and test verdicts per release.
5. Manage registry retention, immutability, delete permissions, garbage collection, replicas, storage backups, and policies protecting rollback-eligible releases.
6. Produce a **release manifest** and **deployment record** detailing who deployed what, when, where, and under which configuration.
7. Separate image/container/Compose/Swarm rollbacks from database migrations, secrets, queues, and persistent volume recovery.
8. Establish go/no-go criteria, rollback triggers, smoke tests, SLO monitoring, audits, and disaster recovery plans.
9. Complete a sandbox Docker lab: build two local images, inspect image IDs, save an archive/checksum, and re-select the prior version without pushing to a registry or modifying the daemon.
10. Resolve common failures: tag drift, registry-deleted digests, unlinked evidence, multi-platform mismatches, and expired CI logs.

## 1. Principle: Rollback Capability Must Be Designed Before an Incident

Rollback is not magic invented while production burns. You can revert to a known version only if all of the following remain intact:

- **Right artifact:** image/layers and matching platform remain retrievable.
- **Right configuration:** deployment spec, env/secret key references, networking, mounts, and resource limits are known.
- **Right data:** schema and persistent storage state remain compatible or have a recovery plan.
- **Right permissions and connectivity:** runners/registries/daemons can pull, verify, and deploy the artifact.
- **Right evidence:** release was approved/tested, matches the prior digest, and satisfies current policy.
- **Right playbook:** rollback steps are rehearsed with a clear owner.

A screenshot reading "pipeline green" does not satisfy those six conditions.

### RPO and RTO Determine What Must Be Retained

- **RTO (Recovery Time Objective):** acceptable downtime to restore service.
- **RPO (Recovery Point Objective):** acceptable window of data loss.
- Rolling back a stateless API to a prior digest can be fast; restoring a database to a pre-migration snapshot takes longer and **loses writes committed after the snapshot**.
- Define these targets **before an incident** so you know how many releases, backups, and logs to retain.

A pipeline need not keep every PR build forever, yet production-running releases and standby rollback candidates generally require longer retention.

## 2. Three Distinct Layers: Artifact, Evidence, and State

| Layer | Core Question | Examples |
| --- | --- | --- |
| **Immutable artifact** | "Can we re-run the exact approved software?" | OCI image manifest/digest, platform manifests, binaries/packages, release bundle |
| **Evidence / metadata** | "Who built, checked, approved, and deployed it?" | Commit SHA, CI run ID, test reports, SBOM, provenance, scan verdicts, signatures, deployment logs |
| **Runtime / persistent state** | "With what config and data did the app run?" | Compose/Swarm specs, env/secret versions, volumes/backups, DB schema, migration state, traffic routing |

Keeping the image without recording **its digest and where it ran** lacks traceability. Keeping CI logs after registry GC deleted the image breaks rollback. Keeping both image and digest after a breaking DB schema upgrade makes software rollback insufficient.

### Standard Traceability Chain

```mermaid
flowchart TD
  C["Git commit + lockfiles + Dockerfile"] --> B["CI BuildKit/Buildx"]
  B --> I["OCI image/index @ sha256:digest"]
  B --> E["Build metadata / provenance / SBOM"]
  T["Tests + policy scans"] --> A["Release approval"]
  I --> A
  E --> A
  A --> R["Locked release manifest"]
  R --> P["Promote same digest across environments"]
  P --> D["Deployment record: env, config, runtime IDs"]
  D --> O["SLO / health / logs / traces"]
  D --> Q["Rollback decision"]
  Q --> OLD["Prior image digest + compatible config"]
  Q --> DATA["DB migration/data restore plan if needed"]
```

**Build once, deploy many** means staging and production run the **exact same identified artifact**, rather than rebuilding the same Git commit hoping bytes match.

## 3. Inventory of Items to Retain

| Item | Purpose | Identifiers/Evidence to Keep | Suitable Store |
| --- | --- | --- | --- |
| Source revision | Trace built code | Git commit SHA, repo URI, branch/tag, submodules | Protected Git server |
| Dockerfile & context inputs | Reconstruct build inputs | Dockerfile path/hash, lockfiles, base digest, build params | Git/provenance/build metadata |
| Image/index | Deploy or roll back | Fully qualified repository + `@sha256:...`, platform | OCI-compatible registry |
| Multi-platform manifests | Run on matching CPU/OS | Index digest, per-platform manifest digests, OS/arch | Registry and release manifest |
| Test results | Prove gate passage | Run ID, suite/version, status, duration, artifact digest | CI artifacts + long-term store if needed |
| Security scan | Gate deploy eligibility | Scanner/DB version, findings, waivers/expiry, **subject digest** | Evidence store and policy engine |
| SBOM | Investigate deps/CVEs | SPDX/CycloneDX, subject digest, generator/version | OCI attestations and evidence store |
| Provenance/build attestation | Who/where/how built | Builder identity, source revision, materials, subject digest | OCI registry/trust backend |
| Signature/verification | Authenticate artifact | Signer identity/trust policy, subject digest, verify time | Registry/trust store and evidence |
| Release manifest | Freeze "the release" | Release ID, image ref/digest, checksums, config revision | Release repo/object store |
| Deployment record | Trace what ran where | Environment, host/context, rollout time, actor, image digest | CD system/audit log |
| Resolved runtime spec | Recover configuration | Compose/Swarm spec revision, resource/network/mount refs | Protected versioned config store |
| DB migration metadata | Inform data rollback | Schema version, migration ID, backward-compatibility note | DB migration tool/release record |
| Backup/restore evidence | Recover persistent state | Backup ID, restore point, checksum, tested restore time | Dedicated backup system |
| Logs/traces/metrics | Post-deploy incident triage | Incident window, release ID, trace ID, retention | ACL-protected observability store |

You do not need duplicate copies of every artifact **everywhere**, yet every release needs a reliable retrieval path, and evidence must link to the **exact subject digest**, not just a tag.

## 4. Tags, Image IDs, Manifest Digests, and Commit SHAs: Never Equate Them

A Docker image tag is an **updatable named pointer**, e.g.:

```text
registry.example.com/acme/api:2026.11.30
registry.example.com/acme/api:latest
```

A production image needs an immutable record shaped like:

```text
registry.example.com/acme/api@sha256:<64_VERIFIED_HEX_CHARS>
```

### Distinct Identifiers

| Identifier | Meaning | Safe for Repeatable Deployment? |
| --- | --- | --- |
| Git commit SHA | Source repo state | Does not itself identify build output |
| Docker image tag | Repository alias pointing to an artifact | Possible, yet **risks drift** if overwritten |
| `docker image inspect .Id` | Usually local image configuration digest | Useful locally; **not** the registry manifest digest |
| Registry manifest digest | Content hash of OCI/Docker manifest | Yes; pins artifact by content |
| OCI image index digest | Multi-platform top-level index digest | Yes; runtime selects matching platform manifest |
| Per-platform manifest digest | Artifact for specific OS/arch | Yes; suitable for per-platform verification |
| `.tar` archive checksum | Byte hash of `docker save` archive | Verifies archive file, **not** equal to registry digest |
| CI run ID | Pipeline execution | Useful for auditing, **not** artifact content identity |

**A Git SHA is not an image digest.** Two builds from one commit can diverge when base tags change, builds pull unpinned timestamps/deps, or build environments/architectures differ.

### Inspecting Registry Artifacts

```bash
# Read-only; requires appropriate registry permissions:
docker buildx imagetools inspect \
  registry.example.com/acme/api:2026.11.30
```

This reveals the digest/index and platform manifests. Capture the digest **immediately at build/push and verification**, rather than waiting until the tag gets overwritten and querying it later.

## 5. Special Considerations for Multi-Platform Images

A multi-platform build produces an **OCI index/manifest list** pointing to per-platform manifests:

```text
acme/api@sha256:INDEX_DIGEST
  ├── linux/amd64  -> sha256:AMD64_MANIFEST
  └── linux/arm64  -> sha256:ARM64_MANIFEST
```

Deploying by **index digest** lets runtimes pick the matching platform variant. Recording only one per-platform manifest breaks rollbacks if workloads later shift to the other architecture.

With both x86_64 and ARM64 Docker Engines:

1. Record the **top-level index digest** for multi-platform builds.
2. Record tested platforms and per-platform digests when needed.
3. Record actual node OS/architecture at deployment time.
4. Confirm new nodes can pull from the registry.
5. Do not treat differing local image IDs across two architectures as a release mismatch if both belong to the same index digest.

An OCI image carrying attestations/referrers or annotations differs structurally from "one manifest pointing to layers"; use tooling that understands indexes, manifests, and referrers.

## 6. Release Principle: Build Once, Promote the Same Digest

Pipelines should build a candidate once and **promote that exact digest across environments**:

```text
Commit 8f4...d2a
    |
    +--> build image -> api@sha256:AAA...
    |
    +--> unit/integration/security tests on AAA...
    |
    +--> staging runs AAA...
    |
    +--> approval + release manifest
    |
    +--> production runs AAA... (NO REBUILD)
    |
    +--> deployment record + monitoring
```

Benefits:

- If staging passed `AAA`, production runs `AAA`, eliminating "staging tested one image, prod ran another".
- Rollback to `ZZZ` previously live in production works cleanly while artifacts, data, and configs remain compatible.
- Scan verdicts, SBOMs, signatures, and attestations bind accurately to one digest.
- Incidents correlate by release ID and config version rather than chasing where a tag currently points.

### Practices That Break This Principle

- Each environment re-running `docker build` from source.
- Deploying `:latest` without recording its resolved digest.
- Staging running `:staging` while prod builds a different `:production` image.
- Signing one digest while deploying an overwritable tag.
- Scanning a tag first and deploying it later after the registry mutated.
- Omitting platform digests in multi-platform heterogeneous environments.

## 7. Registry Immutability and Retention: Tags Are Not Backups

Registries offer **immutable tags**, retention policies, and garbage collection; behavior varies by vendor and admin setup.

Distinguish:

- **Tag immutability:** blocks reassigning a tag per policy (when supported and enabled).
- **Manifest/layer retention:** ensures bytes referenced by a digest remain stored and pullable.
- **Garbage collection:** deletes manifests/layers no longer anchored by refs or retention rules.
- **Authorization:** even if a digest persists, runners/production nodes may lose pull rights.
- **Backup/replication:** registry outages, account compromise, or bad retention rules can still lose artifacts.

**A digest is a content address, not a guarantee of eternal storage.** Even with the exact `sha256:AAA...`, if the registry purged the manifest, rollout fails with `manifest unknown`.

### Minimum Retention by Release State

| Release State | Example Retention Target | Notes |
| --- | --- | --- |
| Pull request/test image | Short, per CI retention | Never assume PR images are prod-rollbackable |
| Release candidate | Across test/approval window | Lock digest and evidence |
| Active production | While deployed anywhere | Never purge when tags move |
| Previous known-good | At least full rollback window | Protect from accidental GC/retention cleanup |
| LTS/regulated/audited release | Per policy and compliance obligations | Enforce RBAC, checksums, and restore tests |
| Recalled/compromised release | Per security/legal hold policy | **May be barred from re-running** even if retained |

Set retention windows from rollback windows, SLAs/RTOs, compliance, and storage budgets rather than picking one arbitrary number for every organization.

## 8. Both Registries and CI Artifacts Can Expire: Use Two Protection Paths

CI logs/artifacts typically have retention windows separate from container registries. A CI provider may purge logs after N days while the registry enforces independent GC rules.

Sound design:

1. Registry retains **OCI images/indexes and attestations** for needed releases.
2. Evidence store retains release manifests, scan/test results, approvals, and deployment records for the required window.
3. Git/release repo keeps source revisions, lockfiles, and desired deployment specs.
4. Independent backup system retains stateful data and restore test proofs.
5. Monitoring/audit store keeps incident logs per policy.
6. Maintain a **recovery path** if the primary registry goes offline: verified mirror/replica/backup with tested pull permissions.

**Never treat CI build cache as an artifact archive.** Cache can be evicted or dropped on builder replacement, namespace shifts, or cleanups; it exists for build speed, not rollback commitments.

## 9. Build Metadata: Turning a Build into an Addressable Artifact

Docker Buildx pushes directly to registries and emits machine-readable metadata:

```bash
# Illustrative pipeline snippet; requires authorized registry and credentials.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/acme/api:sha-8f4d2a1 \
  --label org.opencontainers.image.revision=8f4d2a1... \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file build-metadata.json \
  --push \
  .
```

`registry.example.com`, tags, commits, and Dockerfiles are **placeholders**. Never push to live registries or print `build-metadata.json` publicly before verifying permissions and contents.

### Role of `--metadata-file`

Buildx outputs JSON metadata for **that build** (depending on exporter/version). A key field is:

```text
containerimage.digest
```

Record the digest returned by build/push in the release manifest and pass it through tests, signing, and deployment. When metadata contains provenance/warnings, govern redaction and retention separately.

Bash example with `jq` if installed:

```bash
jq -r '."containerimage.digest"' build-metadata.json
```

Before using the output, validate it is a proper `sha256:...` digest matching the right registry repository/build target. Never replace it by parsing `latest` or commit SHAs.

### Why Push When Generating Attestations?

Per BuildKit/Buildx and classic Docker Engine image store behavior, provenance/SBOM attestations may **not persist fully via `--load` into legacy local image stores**. Pushing directly to an OCI registry or using an attestation-capable store preserves them alongside the artifact.

Never rely solely on `docker image ls` on a CI runner as proof that attestations were pushed, pullable, and verifiable from production.

## 10. Image Labels: Helpful for Tracing, Insufficient Against Spoofing

Common OCI labels:

```dockerfile
LABEL org.opencontainers.image.source="https://git.example.com/acme/api"
LABEL org.opencontainers.image.version="1.4.0"
LABEL org.opencontainers.image.revision="<FULL_GIT_SHA>"
```

In real builds, inject label values from trusted CI/release contexts. Still:

- Image labels sit **inside the image** and are neither signatures nor proof of builder identity.
- Anyone able to build a counterfeit image can set a false `org.opencontainers.image.revision`.
- Commit SHA labels mean something only when bound to a **signed/verified digest** and trusted CI pipeline identity.
- Never embed secrets, access tokens, or personal data in labels.

Use labels to help humans/tools locate releases; rely on **digests + verification policies + immutable evidence** to decide whether to trust and deploy.

## 11. Tests Must Bind to the Exact Released Artifact

A release may require multiple gates:

- Source-level lint/unit tests.
- Container build/runtime checks (entrypoint, permissions, ports, healthcheck, OS platform).
- Integration tests against matching database/queue versions and schemas.
- Dependency/CVE/license policy checks.
- Security baseline (non-root user, restricted capabilities, no secrets in layers).
- Post-push smoke tests after pulling by **digest**, not just running a local tag.
- Staging/canary validation under representative load, followed by approval.

### Avoid Testing Artifact A and Deploying Artifact B

Weak flow:

```text
CI test: registry.example.com/acme/api:main
Deploy:  registry.example.com/acme/api:main
```

Between those steps, `main` can be overwritten. Matching tag names do not guarantee identical artifacts.

Stronger flow:

```text
CI build output:   api@sha256:AAA...
CI tests subject:  api@sha256:AAA...
Staging subject:   api@sha256:AAA...
Prod subject:      api@sha256:AAA...
```

Each stage must **verify** the digest from the registry/runtime rather than blindly copying a printed string. Pre-build source tests still matter, yet never replace testing the **final release artifact**.

### What to Retain from Test Gates

| Evidence | Minimum Fields |
| --- | --- |
| Unit/integration tests | Suite/version, test revision, run ID, pass/fail, timestamp |
| Container smoke test | Image digest, platform, runtime flags, probe/response, verdict |
| Load/performance gate | Workload profile, p95/p99, RPS, error rate, baseline, env limits |
| Policy gate | Policy version, scanner version, subject digest, decision, waivers |
| Approval | Release ID, approver/role, time, environment scope |
| Failure logs | Error message, artifact ID, redacted diagnostics, link to restricted full logs |

Retain **failing** results thoroughly enough to diagnose why a release was blocked; never save only green runs.

## 12. SBOM: Knowing What Lives Inside the Image

A **Software Bill of Materials (SBOM)** inventories components/dependencies inside an artifact, commonly in SPDX or CycloneDX format. SBOMs answer: "Does the image that ran production on that date contain the library/OS package hit by today's CVE?"

Buildx example:

```bash
docker buildx build \
  --tag registry.example.com/acme/api:sha-8f4d2a1 \
  --sbom=true \
  --push \
  .
```

BuildKit/Buildx generates SBOM attestations alongside the image on supporting registries. Verify **SBOM presence for the exact pushed digest**, as storage/inspection depends on Buildx builder, OCI registry, and image store.

### An SBOM Does Not Prove Absolute Image Safety

- SBOMs may miss dynamic dependencies or binaries downloaded at runtime.
- Scanning SBOMs depends on live CVE feeds; a clean scan today may turn red next month.
- Both false positives and false negatives occur.
- Not every supply-chain risk shows up in an SBOM.
- An unattached SBOM file can easily be mixed up across releases.

**Bind the SBOM to the exact image digest**, recording generator/version/time and check verdicts rather than overwriting a single `sbom.json` on every build.

## 13. Provenance: Who Built It, From Where, and How?

**Build provenance** documents origin and build process: source repository/revision, builder/workflow identity, build materials, and parameters per mode.

Buildx supports:

```bash
docker buildx build \
  --tag registry.example.com/acme/api:sha-8f4d2a1 \
  --provenance=mode=min \
  --push \
  .
```

Current BuildKit versions often generate **minimal provenance** by default on standard push paths, yet export/persistence varies by image store/runner. Always verify attestations in the registry against the release digest.

### `mode=min` vs. `mode=max`

| Mode | Typical Contents | Risk / Trade-Off |
| --- | --- | --- |
| `min` | Source, build platform, materials, minimal metadata | Fits most releases; lower sensitive disclosure risk |
| `max` | Detailed build info, **can include build argument values** | Great for deep forensics; high leak risk if secrets enter build args |
| Not recorded/exported | Incomplete evidence chain | Harder to verify origin/runner later |

**Never pass passwords/tokens via `--build-arg`.** Use BuildKit secrets/SSH mounts with scoped permissions. `mode=max` cannot make a secret safe if it was already put into build args.

### Provenance Is Not a Trust Policy

An attestation asserting `builder = X, source = Y` must be **validated for signer/issuer identity, subject digest, and trust rules**. Plain provenance JSON alone does not prove trusted CI produced it.

## 14. Signatures and Attestations: Store Evidence, Then Enforce Verification

An image digest can be signed via OCI/Sigstore/Cosign or an approved backend. A signature's meaning depends strictly on **which identity/key/issuer/repository/workflow** your policy trusts.

### Sound Policy Steps

1. Build/push image; capture the **registry-confirmed digest**.
2. Generate SBOM/provenance with chosen tooling.
3. Sign or attest the **subject digest**, never a floating tag.
4. Enforce identity/trust policy in the release gate.
5. Verify signatures/attestations **immediately before promotion/deployment**, not only at build time.
6. Store verification results, trust policy version, timestamp, and evidence location.
7. Maintain a plan to keep verifying older releases when keys rotate, signers revoke, or OIDC trust updates.

### Template Verification Logic

```text
verify-signature <image>@sha256:<digest>
  --expected-identity <CI_WORKFLOW_IDENTITY>
  --expected-issuer <TRUSTED_ISSUER>
  --policy <POLICY_VERSION>
```

This is **pseudocode**, not a specific product CLI. Real flags depend on your Cosign/verifier version and org policy. Never write CI checks that merely confirm "some signature object exists" and trust the artifact.

### Signatures Do Not Replace Vulnerability Scans

Signatures verify identity/origin/integrity per policy; **they do not prove an image is free of CVEs or logic bugs**. Conversely, a clean scan does not prove a trusted pipeline built the artifact.

## 15. Security Scans and Exceptions Need Independent Lifecycles

A scan from `docker scout`, Trivy, Grype, or an approved scanner is a **point-in-time snapshot** tied to that moment's vulnerability DB and policy version.

Retain:

- Subject image digest + platform.
- Tool version and vulnerability DB timestamp/version where available.
- Findings by severity, fix availability, and affected components.
- Pass/fail verdict, risk acceptance/waiver, owner, and expiry.
- Policy revision and any compensating controls.
- Linked remediation/follow-up tickets.
- Re-scan results when older builds are re-evaluated.

### Why Rescan Older Artifacts?

An image compliant on release day may acquire newly disclosed CVEs weeks later. Rolling back to that older build could **reintroduce known vulnerabilities** into production.

Evaluate two independent questions:

- **Functional rollback eligibility:** old version matches schema/config and ran stably before.
- **Security rollback eligibility:** old version still passes policy or holds an **approved emergency waiver**.

Never hardcode "rollback always overrides security" or "failed scan forces keeping broken code corrupting data". Authorized owners must weigh impact, exploitability, and recovery paths.

## 16. Release Manifest: A Machine-Readable, Secret-Free Index

A release manifest serves as an **index** linking artifacts and evidence, frozen at release time. Teams may store it in YAML/JSON, a release database, or a signed release bundle.

Below is an **illustrative schema** with placeholders, not a Docker-mandated contract:

```yaml
schema_version: "1"
release_id: "api-2026-11-30-001"
application: "acme-api"
repository: "https://git.example.com/acme/api"
source_revision: "<FULL_GIT_COMMIT_SHA>"
build:
  workflow: "ci-image-release"
  run_id: "<CI_RUN_ID>"
  builder: "<BUILDER_ID>"
  dockerfile_revision: "<DOCKERFILE_GIT_SHA>"
  platforms:
    - linux/amd64
    - linux/arm64
image:
  repository: "registry.example.com/acme/api"
  index_digest: "sha256:<INDEX_DIGEST>"
  immutable_ref: "registry.example.com/acme/api@sha256:<INDEX_DIGEST>"
evidence:
  test_report: "evidence://api-2026-11-30-001/tests"
  sbom: "oci://api-2026-11-30-001/sbom"
  provenance: "oci://api-2026-11-30-001/provenance"
  security_decision: "evidence://api-2026-11-30-001/policy"
  signature_policy: "trust-policy-v3"
deploy_compatibility:
  schema_min: "20261129_01"
  schema_max: "20261215_02"
  config_revision: "<DEPLOY_CONFIG_COMMIT>"
approval:
  decision: approved
  approver_ref: "<APPROVER_ID>"
  approved_at_utc: "<ISO8601_UTC>"
```

`evidence://` and `oci://` are **logical placeholder URIs**, not auto-generated by Docker or GitHub. In live systems, substitute concrete URIs/IDs with appropriate ACLs, retention, and verifying checksums.

### Keep Sensitive Data Out of Release Manifests

- Exclude plaintext tokens, passwords, private keys, kubeconfigs, and Docker registry credentials.
- Avoid dumping full `docker compose config` with interpolated secrets.
- Store only **secret names/versions/references**, never secret values.
- Sanitize/validate any untrusted metadata (branch/tag/PR names) before rendering into shells/logs.
- Store manifests in immutable/versioned storage or sign/checksum them.

### Binding Release Manifests to Images

`api-2026-11-30-001` only works if it resolves to a **verified digest**. If a manifest's digest fails verification, fail the pipeline instead of auto-patching it by re-resolving a fresh tag.

## 17. Deployment Record: Answering "What Ran in Prod at 10:07?"

A release manifest describes an artifact **authorized for deployment**. A deployment record logs an **actual deployment action**.

Record at minimum:

```text
deployment_id:
release_id:
environment: staging/production/...
region / cluster / node group:
started_at_utc:
completed_at_utc:
initiated_by: human/bot/workflow identity
change_ticket / approval reference:
previous_release_id + immutable image ref:
target_release_id + immutable image ref:
deploy_spec_revision + config/secret version refs:
runtime container IDs / service IDs / image IDs:
rollout strategy + canary percentage:
migration version before/after:
verification: health + smoke tests + SLO window
final_state: success / failed / rolled_back / partial
rollback_id/reason (if any):
```

### Separate Desired State from Actual State

Suppose the deployment system logs:

```text
desired: registry.example.com/acme/api@sha256:AAA...
actual:  container image ID sha256:BBB...
```

This **is not automatically a mismatch**, because registry manifest digests and local image configuration IDs are distinct identifiers. Use proper tooling to map container/image IDs back to the pulled manifest/index, selected platform, and registry provenance.

Never mark a rollout "successful" solely because `docker compose up -d` exited 0; verify containers recreated as expected, health/readiness probes, user-facing smoke checks, and error/latency metrics.

## 18. Building a Timeline Across CI → Registry → Deployment → Runtime

An investigation timeline might look like (illustrative values):

```text
08:10:00Z  commit 8f4...d2a merged
08:11:10Z  CI #4102 begins
08:13:20Z  image api@sha256:AAA pushed
08:14:00Z  SBOM/provenance attached; signature verified
08:16:00Z  integration + policy gates passed for AAA
08:40:00Z  staging deploy AAA / data schema 42
09:30:00Z  approval production AAA
09:40:10Z  production rollout AAA (replacing ZZZ)
09:45:00Z  verification passed
10:15:00Z  error rate breached rollback threshold
10:16:00Z  rollback eligibility checked for ZZZ
10:18:00Z  production reselects ZZZ + compatible config
10:23:00Z  user-facing tests and data consistency verified
```

In an incident report, establish:

- Which release ID/image digest appears in logs and traces.
- Whether failures started **before or after** deployment, migration, or traffic shifts.
- Concurrent unrelated changes: certificates, DNS, network policies, DB jobs, node upgrades.
- Who approved rollback and under which risk/security/data policy.
- How many users, requests, or data writes were affected.

**Temporal correlation does not prove causation.** A release coinciding with a network outage may not be the root cause; traces, metrics, and deployment evidence separate them.

## 19. GitHub Actions Example: Build, Capture Digest, and Retain Evidence Pointer

The following workflow **illustrates** a project with a Dockerfile, `./ci/test.sh`, and GHCR. It **does not auto-deploy production**. Deployment requires separate gates/approvals consuming the exact produced digest.

```yaml
name: build-image-with-evidence

on:
  push:
    branches: [main]

permissions:
  contents: read
  packages: write

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v6

      - name: Project test gate
        run: ./ci/test.sh

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v4

      - name: Log in to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push immutable candidate
        id: build
        uses: docker/build-push-action@v7
        with:
          context: .
          push: true
          platforms: linux/amd64
          tags: ghcr.io/example-org/api:sha-${{ github.sha }}
          labels: |
            org.opencontainers.image.revision=${{ github.sha }}
            org.opencontainers.image.source=${{ github.server_url }}/${{ github.repository }}
          provenance: mode=min
          sbom: true

      - name: Capture image digest and CI identity
        env:
          IMAGE_DIGEST: ${{ steps.build.outputs.digest }}
          SOURCE_REVISION: ${{ github.sha }}
        run: |
          test -n "$IMAGE_DIGEST"
          printf 'source_revision=%s\n' "$SOURCE_REVISION" > release-pointer.txt
          printf 'image_ref=ghcr.io/example-org/api@%s\n' "$IMAGE_DIGEST" >> release-pointer.txt
          printf 'ci_run_id=%s\n' "$GITHUB_RUN_ID" >> release-pointer.txt

      - name: Upload short-lived evidence pointer
        uses: actions/upload-artifact@v7
        with:
          name: release-pointer-${{ github.run_id }}
          path: release-pointer.txt
          retention-days: 30
```

### Prerequisites Before Using This Workflow

- `example-org/api` is a **placeholder**: substitute a writable GHCR namespace/repo.
- `./ci/test.sh` must be **implemented by the project**; this sample adds no test coverage by itself.
- `main` needs branch protection/reviews and restricted workflow edit rights.
- The build job uses `packages: write` to push; never grant these credentials to untrusted PR runs.
- `@vN` tags illustrate supported major versions; production should **pin reviewed full-length commit SHAs** and verify runner compatibility.
- On GHES/self-hosted runners lacking these versions, select verified compatible versions.
- `actions/upload-artifact` retains only the **evidence pointer** per `retention-days` and org policy; **it stores no image bytes**.
- Signing/verification, scan policies, staging/prod approvals, and deployment records **are omitted here**. Never mistake this for a complete secure supply-chain pipeline.

### Why Not Deploy Immediately Using `sha-<GIT_SHA>`?

Even a commit-SHA tag can be overwritten unless registry immutability is locked. Deploy jobs should receive `ghcr.io/example-org/api@sha256:...` from verified build outputs without re-resolving tags.

Across split jobs/workflows, pass the digest and CI run identity via protected outputs/evidence stores. **Never rebuild inside the deploy job.**

### Buildx Git Context vs. Path Context

With `docker/build-push-action`'s **default Git context**, BuildKit snapshots the workflow's Git ref; file changes made by earlier steps are ignored. Setting `context: .` uses the **checked-out path context**, needed when earlier steps generate build inputs.

## 20. Coordinating CI, Registry, and Backup Retention Policies

CI logs/artifacts and registry images follow separate retention rules. Providers purge logs after configured days while registries enforce independent GC policies.

| Data | Illustrative Window | Owner | Periodic Check |
| --- | --- | --- | --- |
| PR build logs | 14–30 days | Platform/dev owner | Enough to debug PRs? |
| Release test evidence | Matches rollback/audit window | Release/compliance | CI runs/reports still accessible? |
| Production OCI image | Active + rollback window | Registry/release | Digest still pullable? |
| Known-good rollback images | At least full rollback window | SRE | Protected from registry GC? |
| SBOM, provenance, signatures | Matches image/compliance | Security | Subject/identity still verifiable? |
| Deployment records | Matches incident/audit SLA | SRE/compliance | Clear who deployed what, where? |
| DB backups | Matches RPO/legal policy | DBA/data owner | Restore tests passing? |

Numbers above are **design examples**, not universal defaults. `retention-days: 30` is also capped by repo/org/provider limits.

### Four Retention Drills to Run

1. Pick an older release still inside the rollback window and pull it **by digest** in a sandbox.
2. Verify its SBOM/provenance/signatures and open test reports under normal permissions.
3. Reconcile registry GC/retention rules against image digests currently running across **every environment**.
4. Test recovery with the primary registry offline: mirrors/backups must contain required manifests, layers, and attestations.

Never treat **CI build cache** as a release archive. Cache gets evicted/replaced and is never built to guarantee rollback.

## 21. Deploying Docker Compose by Digest and Recording Actual Runtime

Suppose a Compose service takes its image reference from the release manifest:

```yaml
services:
  api:
    image: ${API_IMAGE:?Set API_IMAGE to approved immutable image ref}
    restart: unless-stopped
    ports:
      - "127.0.0.1:18080:8080"
    environment:
      APP_ENV: production
    volumes:
      - api_data:/var/lib/app/data

volumes:
  api_data:
```

`API_IMAGE` must be an approved `registry.example.com/acme/api@sha256:<digest>` reference. `<digest>` is a placeholder, **not a valid digest**.

### Before Rollout

```bash
# Illustrative: REPLACE placeholder with real digest from release manifest.
export API_IMAGE='registry.example.com/acme/api@sha256:<APPROVED_DIGEST>'

docker compose -f compose.yaml -p catalog config --quiet
docker compose -f compose.yaml -p catalog config --images
docker compose -f compose.yaml -p catalog ps --all
```

Only after confirming the target Docker context/daemon host, validating schema/config/secrets/volumes, and obtaining change approval:

```bash
# MUTATING production command: run only during an approved change window.
docker compose -f compose.yaml -p catalog pull api
docker compose -f compose.yaml -p catalog up -d api

# Observe:
docker compose -f compose.yaml -p catalog ps --all
docker compose -f compose.yaml -p catalog ps -q api
```

With the resulting container ID:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} created={{.Created}} image_id={{.Image}} state={{.State.Status}}'

docker inspect CONTAINER_ID \
  --format 'image_ref={{.Config.Image}}'
```

`.Config.Image` records the reference passed at container creation, while `.Image` is the local image ID. **Never compare the local image ID string directly against the registry index digest** and call it a mismatch—they are different hash types. Reconcile against registry manifest/platform/image config and signatures/provenance.

### `docker compose restart` Does Not Apply New Images or Configs

`docker compose restart api` normally restarts existing containers without updating image, environment, mounts, or limits. If `API_IMAGE` changed yet the pipeline runs only `restart`, runtime stays on the old image.

After `up -d`, verify both the new container ID/image ref **and** readiness/user-facing smoke checks, not merely Compose's exit code.

### Never Use `down -v` for Rollback

`docker compose down -v` deletes named/anonymous volumes and wipes data. `docker system prune` also has no place in a safe rollback path.

## 22. Docker Compose Rollback: Use the Prior Release, Never Rebuild

Prepare rollback from the **previous known-good release manifest**:

```text
CURRENT:  api@sha256:AAA...
PREVIOUS: api@sha256:ZZZ...
DB SCHEMA: v42
COMPATIBILITY: previous app supports v42
CONFIG: release config revision <...>
SECURITY ELIGIBILITY: approved / exception documented
```

Procedure:

1. Gather failure evidence and make the rollback decision per SLO/error policy.
2. Verify signature/trust/scan eligibility for digest `ZZZ`.
3. Confirm the registry **can still serve that exact artifact** on the target platform.
4. Confirm schema/config/secrets/network/volumes of the prior release remain compatible.
5. Select the old release's immutable ref in the source of truth/`API_IMAGE`.
6. Run `docker compose pull` + `up -d` per change plan.
7. Verify runtime identity/health, smoke tests, error/latency rates, and data integrity.
8. Record the rollback deployment linking the failed release and restored release.

Compose rollback creates or recreates containers with the **previous image**. It **does not rewind** named volumes, external DBs, queues, secrets, or downstream API state.

If the failed release wrote data in an incompatible format, reverting the old image **can make things worse**; follow your data/DB runbook.

## 23. Docker Swarm: Rolling Back to Previous Spec or Explicit Digest

Docker Swarm retains service specs, update/rollback policies, and task history. From an authorized manager:

```bash
docker service ls
docker service inspect catalog_api --pretty
docker service ps --no-trunc catalog_api
docker service inspect catalog_api \
  --format 'image={{.Spec.TaskTemplate.ContainerSpec.Image}}'
```

Once approved:

```bash
# MUTATES Swarm service (do not test blindly on production).
docker service rollback catalog_api
```

`docker service rollback` reverts to the configuration **prior to the latest service update** in Swarm history. It does not mean "automatically pick the safest build from the past three months". Always verify the previous spec holds the exact intended digest/config.

### Roll Back to an Explicit Digest from the Release Manifest

```bash
# Illustrative; replace placeholder with real approved digest.
docker service update \
  --image 'registry.example.com/acme/api@sha256:<PREVIOUS_DIGEST>' \
  --update-parallelism 1 \
  --update-delay 10s \
  catalog_api
```

Account for:

- Node availability, scheduler placement constraints, and resource reservations.
- Per-node replica caps and `start-first`/`stop-first` capacity.
- Published ports, ingress/host networks, and load balancers.
- Local volumes, bind mounts, plugins, and image architectures.
- Manager Raft quorum, registry access, secrets/configs.
- Update/rollback policies and service task health verification.

When using `docker stack deploy`, sync the source-of-truth Stack YAML with the **rolled-back digest**. Patching a service via CLI without updating the Stack repo causes configuration drift so the next deploy reintroduces the broken image.

### Limits of Swarm Rollback

- Does not revert DB schemas, volume contents, or queued messages.
- Cannot recover an artifact deleted by registry GC.
- Cannot restore quorum if managers lost majority.
- `docker service ls` showing `3/3` does not guarantee 100% of user requests succeed.

## 24. Database Migrations: Old Images May Fail on New Schemas

Example:

```text
App v1: reads customer.full_name
App v2: migration drops full_name, replaces with first_name + last_name
Rollback App v1: SELECT full_name fails
```

Even an intact, signed v1 image is **incompatible** with DB v2.

### Expand → Migrate → Contract

1. **Expand:** add new columns/tables in a way the old app still tolerates.
2. **Migrate/backfill:** migrate data and run consistency checks.
3. **Switch:** new app uses new schema while preserving old/new compatibility where designed.
4. **Contract:** drop old schema only after the rollback window closes and approval is granted.

Some migrations are irreversible; release manifests must explicitly flag **rollback unsafe**, requiring a forward-fix or dedicated data restore plan.

### "Down Migration" Is Not an Automatic Undo Button

Down migrations can delete newly written data, drop writes committed while the new app ran, or create inconsistencies with already-emitted events.

Before rolling back a schema:

- Determine acceptable backup points/RPO and transaction state.
- Assess new writes, outbox/queues/events, and external side effects.
- Check dual-writes/replication and bidirectional mappings if present.
- Secure DBA/data-team owner approval.
- Rehearse restoration in staging with representative data.
- Run a down migration only when proven safe.

## 25. Protect Named Volumes, Bind Mounts, and External State Separately

Application state may live in:

- Named volumes managed by Docker Engine/volume drivers.
- Bind mounts on the daemon host's filesystem.
- Container writable layers (lost when containers are removed/recreated).
- External databases, object storage, shared filesystems, or message queues.
- `tmpfs` (non-persistent).

`docker save` exports the **image**, not named volumes or database state, and may not preserve full OCI attestations like a registry. `docker export` has different semantics and is likewise **not** a proper backup for named volumes.

### Required Backup Evidence

| Property | Question |
| --- | --- |
| Backup ID + URI + checksum | Can the backup be located and verified? |
| Timestamp + consistency | Is the snapshot transactionally consistent? |
| DB schema/migration revision | Is it compatible with the target rollback release? |
| Storage driver/region | Can it restore onto standby hosts/zones? |
| Restore validation | Did the latest restore drill pass? |
| Encryption/key access | Will responders have decryption keys during an incident? |
| RPO/RTO | Do data-loss and restore-time bounds meet approval? |

Seeing a volume listed in `docker volume inspect` **does not prove** data is backed up or recoverable.

## 26. Secrets, Feature Flags, and Configs Also Need Version Tracking

Rolling back an image does not revert:

- Rotated/revoked secrets that the older app cannot authenticate with.
- Feature flags that changed data models or cache layouts.
- Upgraded config schemas lacking backward compatibility.
- Changed network policies, ports, proxies, DNS, or CA certificates.
- External APIs that retired older contracts.
- Logging drivers and healthchecks modified across deploys.

Record **secret references/version IDs** rather than plaintext secrets inside release manifests. Never restore credentials revoked due to exposure.

### Record Both Desired and Actual State

1. **Desired:** reviewed Git/IaC/Compose/Stack revision.
2. **Actual:** runtime container IDs/image IDs, mounts, networks, resource limits, and config fingerprints.

Keeping only desired state does not prove it rolled out; keeping only actual state lacks review/approval history.

### Selective Runtime Capture

```bash
docker context show
docker version
docker compose ps --all

docker inspect CONTAINER_ID \
  --format 'id={{.Id}} image_ref={{.Config.Image}} image_id={{.Image}} state={{.State.Status}}'

docker inspect CONTAINER_ID \
  --format 'mounts={{json .Mounts}} networks={{json .NetworkSettings.Networks}}'
```

**Never publish raw, unfiltered `docker inspect` or `docker compose config` outputs:** they can expose credentials via `Config.Env`, commands, filesystem paths, and topology.

## 27. Runbook: Deciding on Rollback When Deployment Breaks

When a rollout disrupts service, the goal is not "revert to the old tag as fast as possible", but **minimizing user impact while preserving data and trust boundaries**.

### Go/No-Go Decision Flow

```mermaid
flowchart TD
  A["SLO/error/data integrity alarm"] --> B["Contain blast radius and capture minimal evidence"]
  B --> C["Identify actual release digest/config/schema"]
  C --> D{"Containment needed first?"}
  D -->|"Yes"| E["Drain traffic / restrict writes per runbook"]
  D -->|"No"| F["Identify previous known-good release"]
  E --> F
  F --> G{"Artifact pullable and verifiable?"}
  G -->|"No"| H["Registry recovery/mirror or forward-fix"]
  G -->|"Yes"| I{"Schema/config/secrets compatible?"}
  I -->|"No"| J["Data migration/restore/forward-fix plan"]
  I -->|"Yes"| K{"Security policy allows?"}
  K -->|"No"| L["Risk owner decides waiver or alternative"]
  K -->|"Yes"| M["Approved rollback by digest"]
  M --> N["Verify container identity, health, data correctness"]
  N --> O{"SLOs met and zero data errors?"}
  O -->|"No"| P["Halt/collect more evidence/investigate"]
  O -->|"Yes"| Q["Save deployment record + postmortem"]
```

### Pre-Intervention Checklist

```text
Incident ID / UTC:
User impact / error budget:
Context, daemon, environment:
Current release ID + immutable digest:
Previous known-good release + immutable digest:
Last schema/migration revision:
Config/secret version compatibility:
Registry reachability, signature + scan eligibility:
Current tasks/container IDs + logs/events window:
DB/volume backup/restore point:
Change owner/approver:
Rollback/forward-fix trigger:
Success/stop thresholds:
```

When urgent containment is needed (data corruption, credential leak, active attack traffic), prioritize stopping harm **while preserving feasible evidence**. Never sacrifice data integrity just to check every box first.

### Post-Intervention Verification

Prove:

- Running image digests/platforms/containers match the selected release.
- Service reachability, readiness/liveness probes, and user-facing smoke tests pass.
- Error rates, p95/p99 latency, and throughput recover during the observation window.
- Database schema, transactions, and persistent data remain consistent.
- No unintended changes occurred in volumes, secrets, configs, or networks.
- Rollback record logs executor, approver, timestamp, rationale, and evidence links.

A zero exit code from `docker compose up -d` or `3/3` in `docker service ls` **does not prove** users stopped seeing errors.

## 28. Access Control and Integrity of Evidence

Evidence may need multi-year retention, yet broad unrestricted access creates security risk.

**Hazards:**

- CI/BuildKit logs containing tokens, registry URLs, service endpoints, or command arguments.
- `mode=max` provenance leaking build args if secrets were put into args.
- `docker inspect` or `docker compose config` exposing env variables.
- SBOMs disclosing internal package inventories/software names.
- Backup/migration logs containing metadata and PII.
- Tampering with "release manifests" post-deploy, corrupting the audit trail.
- Compromised registry accounts deleting artifacts and signatures simultaneously.

### Protection Principles

1. **Least privilege:** build jobs push candidates, deploy jobs read only approved digests, admins delete only under approval.
2. **Separation of duties:** approvals and security policies cannot be bypassed by the same untrusted build actor.
3. **Immutable/versioned storage:** retain release manifests/evidence with version history, checksums/signatures, and access audits.
4. **Short-lived credentials:** use OIDC/workload identity where supported; minimize long-lived registry passwords.
5. **Redaction and secret scanning:** never publish full logs/build envs; rotate exposed credentials promptly.
6. **Retention/legal hold:** shield evidence needed for investigations from auto-deletion.
7. **Restore/verification drills:** periodically re-read evidence, verify signatures, and pull old images per policy.
8. **Audit deletions:** log who alters retention, deletes tags/referrers, drops backups, or revokes signatures.

An evidence file's integrity holds only when **subject digest, signer identity, and hash** are verified against a trusted source. Writing an unsigned hash inside the same editable file does not stop tampering.

## 29. When the Registry Is Unavailable: More Than "Image Not Found"

Rollback depends simultaneously on multiple components:

```text
deployment request
     |
     +--> registry endpoint/DNS/TLS
     +--> permission/token/robot account
     +--> manifest/index digest
     +--> per-platform manifest
     +--> layer blobs
     +--> signature/attestation/referrers
     +--> node filesystem capacity
     +--> runtime image platform support
```

Metadata for an index digest might exist while a layer blob is corrupted/missing in storage, causing pulls to fail. A registry mirror might replicate images yet **lack attestations/referrers** if sync isn't configured properly.

### Registry Recovery Drills Are Necessary

- Verify alternate registries/mirrors hold the **exact digest/image** and required platforms.
- Ensure emergency credentials and trust policies work.
- Re-verify signatures and attestations post-replication; never assume mirrors inherit trusted issuer identity automatically.
- If cross-registry copying alters manifest formats/digests, capture the **destination digest** and verify its subject rather than blindly reusing the source digest.
- Log every DNS/mirror/repository/registry endpoint change in the deployment record.
- Never disable TLS verification or expose insecure HTTP registries just to speed up a rollback.

### Why Registry Backups Differ from CI Cache

Build cache offers no guarantee of preserving complete release artifacts; registry backups/mirrors must retain manifests, layers, indexes, linked metadata, and recovery access. A `docker save` tarball can be a **conditional fallback** for a single platform, not a drop-in replacement for native OCI registry artifacts/attestations across multi-platform releases.

## 30. Safe Lab: Build Two Local Images and Switch Back to the Previous Version

This lab simulates **artifact identification and saving only**. No registry, no push, no Docker socket mount, no port publishing, no database, and no Docker daemon modifications.

### Prerequisites

- A sandbox Docker Engine permitted to build images and run short-lived containers.
- `alpine:3.23` pullable if uncached (first run may require network).
- Tags `local/ci-artifact-lab:v1`, `local/ci-artifact-lab:v2`, and `local/ci-artifact-lab:active` **must not already exist**. On collision, **change the lab namespace** rather than overwriting.
- Permission to write **one archive file and one checksum file** in an authorized practice directory; this is a learner exercise, not a module repo edit.
- Multi-line commands target Bash/WSL/Linux/macOS. On PowerShell adapt heredoc/quoting or use a temporary Dockerfile in the sandbox.
- Never run labs on production daemons prohibiting experiments.

### 30.1. Read-Only Preflight

```bash
docker context show
docker version

docker image inspect local/ci-artifact-lab:v1
docker image inspect local/ci-artifact-lab:v2
docker image inspect local/ci-artifact-lab:active
```

Inspect calls should fail with **No such image**: expected when confirming tags are unused. If any tag already exists, stop and pick another prefix. Never delete pre-existing images to claim the name.

### 30.2. Build v1 with Dockerfile from Stdin

```bash
docker build -t local/ci-artifact-lab:v1 - <<'DOCKERFILE'
FROM alpine:3.23
LABEL training.scope="ci-artifact-lab"
LABEL org.opencontainers.image.revision="lab-v1"
CMD ["sh", "-c", "echo version=v1"]
DOCKERFILE
```

No application build context files are needed since the Dockerfile uses only `FROM`, `LABEL`, and `CMD`. `alpine:3.23` is for lab convenience; real production releases must check/pin base digests.

```bash
docker image inspect local/ci-artifact-lab:v1 \
  --format 'id={{.Id}} revision={{index .Config.Labels "org.opencontainers.image.revision"}}'

docker run --rm --network none \
  local/ci-artifact-lab:v1
```

Expected:

```text
version=v1
```

### 30.3. Build v2 with a Small Change Producing a Distinct Identifier

```bash
docker build -t local/ci-artifact-lab:v2 - <<'DOCKERFILE'
FROM alpine:3.23
LABEL training.scope="ci-artifact-lab"
LABEL org.opencontainers.image.revision="lab-v2"
CMD ["sh", "-c", "echo version=v2"]
DOCKERFILE
```

```bash
docker image inspect local/ci-artifact-lab:v2 \
  --format 'id={{.Id}} revision={{index .Config.Labels "org.opencontainers.image.revision"}}'

docker run --rm --network none \
  local/ci-artifact-lab:v2
```

Expected:

```text
version=v2
```

Record both image IDs in your lab notes. Changing command/label alters the image config, yielding different local image IDs. This illustrates post-build image content immutability, **not** registry manifest digests or cryptographic provenance.

### 30.4. Save v1 and Checksum the Archive

```bash
docker save -o ci-artifact-lab-v1.tar local/ci-artifact-lab:v1
sha256sum ci-artifact-lab-v1.tar > ci-artifact-lab-v1.tar.sha256
sha256sum -c ci-artifact-lab-v1.tar.sha256
```

On Windows PowerShell, compute the hash with:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\ci-artifact-lab-v1.tar
```

**Never treat the `.tar` file checksum as a registry digest**: it hashes archive bytes, not an OCI manifest/index digest. Production multi-platform releases must store registry artifacts, digests, and attestations directly per policy.

Saving `.tar` demonstrates keeping **artifact file + checksum + metadata** together and verifying integrity before use.

### 30.5. Simulate Tag Aliasing and Reverting to v1

```bash
# Only with the three lab tags verified unused by anyone else.
docker tag local/ci-artifact-lab:v2 local/ci-artifact-lab:active

docker run --rm --network none \
  local/ci-artifact-lab:active
```

Expected:

```text
version=v2
```

Now repoint the alias back to v1 to simulate a local-sandbox "tag rollback":

```bash
docker tag local/ci-artifact-lab:v1 local/ci-artifact-lab:active

docker run --rm --network none \
  local/ci-artifact-lab:active
```

Expected:

```text
version=v1
```

**What this lab demonstrates:** a tag like `active` can move targets. If you had logged only "running `active`" without capturing image ID/digest, you would not know which build actually ran.

**What it does not prove:** local retagging **is not equivalent to** production rollback via immutable registry digest, does not revert persistent data, and proves neither source provenance nor multi-platform trust.

### 30.6. Restore from Archive on a Separate Sandbox (Optional)

To practice real restoration, run on a **different sandbox Docker Engine lacking these tags**, after transferring the archive/checksum over a controlled channel:

```bash
sha256sum -c ci-artifact-lab-v1.tar.sha256
docker load -i ci-artifact-lab-v1.tar
docker image inspect local/ci-artifact-lab:v1
docker run --rm --network none local/ci-artifact-lab:v1
```

**Never load an archive onto a daemon already holding unverified tags of the same name**, as `docker load` can create/overwrite tags from the archive. Never load untrusted tar archives onto hosts holding sensitive data.

### 30.7. Clean Up Only Lab Images When No Longer Needed

Before deleting local tags, verify labels:

```bash
docker image inspect local/ci-artifact-lab:v1 \
  --format '{{index .Config.Labels "training.scope"}}'
docker image inspect local/ci-artifact-lab:v2 \
  --format '{{index .Config.Labels "training.scope"}}'
docker image inspect local/ci-artifact-lab:active \
  --format '{{index .Config.Labels "training.scope"}}'
```

All three must print `ci-artifact-lab`; remove only tags you created with zero remaining consumers. When in doubt, **leave them alone** and ask the sandbox administrator.

```bash
# Only when all three tags belong to the lab and no other project uses them:
docker image rm \
  local/ci-artifact-lab:active \
  local/ci-artifact-lab:v2 \
  local/ci-artifact-lab:v1
```

Never run `docker image prune -a`, `docker system prune`, or remove the Alpine base image since other workloads may share it. Keep the archive/checksum for tracing practice, or delete strictly those two files inside your verified lab folder.

## 31. Lessons from the Lab: Gaps Remaining vs. Production CI/CD

| What the Lab Demonstrated | Still Required for Production Traceability |
| --- | --- |
| v1 and v2 have distinct local image IDs | Registry manifest/index digests and platforms |
| Image can be saved as a tar | OCI registry retention/replicas and attestations |
| Archive checksum verifies file bytes | Release manifest binding source/CI/tests to artifact |
| `active` tag switches targets | Digest-pinned deployment, tag immutability/approvals |
| v1 can be re-executed | Health/readiness, security gates, data/schema compatibility |
| Image labels can be inspected | Verified signer/workflow identity and provenance |
| Container runs swapped image | Pre/post deployment records and rollback windows |

A lab is a starting point: it **never needs fake registry digests or forged signatures**. A sound curriculum separates real experimental data from architectural CI/CD controls still required in production.

## 32. Incident Scenarios in Traceability and Rollback

### Scenario A — `latest` Tag Drifts Post-Deploy

**Symptom:** old pipeline logged deploying `api:latest`, yet registry `latest` now points to a different build. Operations cannot tell which exact digest ran when errors started.

**Investigation:** inspect container IDs/image refs/creation times, deployment records, registry tag history/logs if available, CI build outputs, and logs. Match **exact image/config IDs** against release or registry manifests. Document uncertainty if metadata is missing.

**Prevention:** CI records digest on push; deployments always use immutable refs; enforce registry tag immutability/retention and deployment audits. Never query `latest` **at investigation time** and claim it proves what ran earlier.

### Scenario B — Right Digest Yet Registry Returns "manifest unknown"

**Symptom:** rollback requests `api@sha256:OLD`, yet registry returns `manifest unknown` or fails blob download.

**Investigation:** check registry retention/GC, namespace/repository, mirror sync, manifest/index platform, auth rights, TLS, and networking. Confirm whether the digest was ever pushed to the **current repository** rather than inferring from a Git tag.

**Recovery:** try verified mirrors/backups, or controlled forward-fix; never rebuild old source and **manually assign** the old digest—digests must reflect real content.

### Scenario C — Green CI Tests Yet Production Image Differs

**Symptom:** tests ran on an image built from commit X, then the release job rebuilt commit X after base tags or dependencies shifted.

**Investigation:** compare push digests, build metadata, base image materials, Dockerfile/lockfiles, and Buildx platforms. If digests differ, tests never verified the production artifact.

**Prevention:** build once; test, scan, sign, and promote the **same subject digest** rather than rebuilding per environment.

### Scenario D — App Rollback Succeeds Yet DB Errors Persist

**Symptom:** old API process starts yet queries fail because the new release's migration dropped/altered schema columns.

**Investigation:** check current schema/migration ID, app compatibility matrix, DB logs/data consistency, backups, and post-migration writes.

**Handling:** halt pure image rollback when incompatible; use forward-fix, backward-compatible schemas, or an approved data restore plan. Never run `down migration` blindly.

### Scenario E — SBOM and Scan Report Exist Without Clear Subject Binding

**Symptom:** evidence folder holds `sbom.json` and `scan.txt`, overwritten on every pipeline run without recording subject digests.

**Investigation:** check CI run IDs, artifact names, creation times, OCI subjects, and file hashes if kept. Never assign evidence to a digest solely by approximate timestamps without solid proof.

**Prevention:** include release IDs in artifact paths, bind manifests to digests, verify attestation signers/subjects, and version/retain evidence storage.

### Scenario F — Prior Release Violates Current Security Policy

**Symptom:** previous known-good app now flags a newly disclosed critical CVE while the current live release is severely broken.

**Handling:** security + SRE + business owners assess blast radius, exploitability, mitigations, and options (hotfix/forward-fix/temporary restricted rollback). Any approved exception must document actor, expiry, compensating controls, and follow-up.

**Never** let rollbacks bypass security gates automatically merely because an old release passed months ago.

## 33. Symptom → Priority Evidence Table

| Symptom | Evidence to Inspect First | Action to Avoid |
| --- | --- | --- |
| Unknown which build runs in prod | Container/service inspect, release/deploy records, CI outputs | Guessing from current Git branch or tag |
| `docker pull @sha256` fails | Repository/digest, manifest, registry GC, auth, platform | Dropping digest and falling back to `latest` |
| CI logs expired | Protected evidence store, release manifests, audit logs | Claiming no proof needed since build was green |
| SBOM mismatch | Subject digest, platform, generator/version | Reading SBOM from a floating tag |
| Signature verification fails | Identity/issuer/key, subject digest, trust policy | Disabling verification in production |
| Post-release CVE scan fails | Scanner DB/time, advisories, waiver policy | Deleting scan reports to "clean" gate |
| `compose up -d` leaves old container | `Config.Image`, container ID/Created, Compose model | Repeatedly running `restart` |
| Swarm rollback stuck `Pending` | Node availability/constraints/capacity, image pull | Stripping all placement constraints |
| API rollback breaks DB | Migration version/compatibility, backups/restores | Running schema down migrations blindly |
| Docker image present yet DB empty | Volume/path/daemon context, data lifecycle | Running `down -v` or `prune` |
| Image ID differs from registry digest | Image config hash vs. manifest/index digest | Comparing two strings and crying tampering |
| One platform fails to run | OCI index/per-platform manifests, node arch | Retaining only amd64's manifest |
| Registry mirror has image without attestations | Referrers/signatures/replication policy | Blindly trusting mirror equivalence |
| Evidence contains credentials | Log access audit, secret rotation, redaction | Pasting full logs into public chat |
| Rollback "complete" yet 5xx persists | Health, user-facing tests, metrics, DB deps | Closing incident just because CLI exited 0 |

## 34. Checklist for a Rollback-Ready Pipeline

### 34.1. Before Release

- [ ] Source commit, Dockerfile, lockfiles, and base digest are traceable.
- [ ] Buildx builder/platforms and CI run identity are recorded.
- [ ] Test gates evaluate the **final image digest**, not merely a tag.
- [ ] Pushed image has exact registry manifest/index digest captured.
- [ ] Multi-platform targets and per-platform artifacts verified.
- [ ] SBOM/provenance/scans/attestations bound to the exact subject.
- [ ] Signatures and trust policies verified by deployment gate.
- [ ] Immutable release manifest contains evidence links and zero secrets.
- [ ] Registry retention protects current and previous known-good digests.
- [ ] Pull access verified across nodes, regions, and backup registries.
- [ ] Deployment configs, secret refs, and schema versions version-controlled.
- [ ] Database migrations ensure backward compatibility or have a recovery plan.
- [ ] RPO/RTO, backups, restore tests, and rollback windows established.
- [ ] Valid release approval/owner and change window recorded.

### 34.2. During Deployment

- [ ] Correct Docker context, Compose project, and Swarm manager selected.
- [ ] Deployment references **approved immutable image ref**.
- [ ] Actual container/service image verified post-rollout.
- [ ] Volumes, mounts, networks, limits, and secrets match release spec.
- [ ] User-facing smoke tests, readiness, error rates, and latency pass.
- [ ] Deployment record captures previous/current releases and runtime IDs.
- [ ] Monitoring tags metrics/logs/traces with release ID for time correlation.
- [ ] Canary/rollback thresholds and responder owners clearly defined.

### 34.3. Post-Release and Periodic Drills

- [ ] Evidence retained at least as long as audit/rollback windows require.
- [ ] CI artifact auto-expiry cannot wipe production's sole record.
- [ ] Older OCI image digests remain genuinely pullable.
- [ ] SBOMs/provenance/signatures still verify after GC/replication.
- [ ] Secret/key rotations do not break verification/pulling of rollback releases.
- [ ] DB backups restore cleanly within committed RPO/RTO.
- [ ] Rollback rehearsed in staging/sandbox with compatible schemas/data.
- [ ] Zero sensitive data in public logs or release manifests.
- [ ] When rollback windows expire, deletions happen with approval and audit trails.

## 35. Self-Check Questions and Exercises

**Exercise 1 — Tag vs. Digest.** CI built image A as `api:latest`, then another pipeline overwrote the tag. Why can `latest` alone not identify which production artifact ran? Which two items should be captured on push?

**Exercise 2 — Git SHA.** Two `docker build` runs from the same commit produce different image digests. Name at least four possible causes and how to reduce variance.

**Exercise 3 — Image ID.** `docker image inspect .Id` prints one hash, while `docker buildx imagetools inspect` returns a different index digest. Is this necessarily the wrong artifact? Explain.

**Exercise 4 — Multi-Platform.** A service runs on amd64 and arm64 nodes. The release manifest saved only the amd64 per-platform digest. What is the risk when rolling back on arm64?

**Exercise 5 — Evidence.** A pipeline saves a passing test report without linking it to the image digest. Why does that fail to prove the production image was tested?

**Exercise 6 — Build Once.** Staging builds an image from commit X, and prod rebuilds X. Is building the same commit equivalent to promoting the same digest?

**Exercise 7 — SBOM.** A new vulnerability is disclosed three weeks after release. Why are SBOMs/scans needed and why might older images need rescanning?

**Exercise 8 — Provenance.** Why can `--provenance=mode=max` expose sensitive info if a pipeline uses `--build-arg TOKEN=...`? What is the right fix?

**Exercise 9 — Signatures.** If a signature object exists, is that enough to conclude the image is trustworthy? List required verification checks.

**Exercise 10 — Registry Retention.** An old release digest sits in the manifest yet the registry returns `manifest unknown`. How do you prevent this and recover if it occurs?

**Exercise 11 — CI Retention.** CI artifacts auto-delete after a short period while the app requires six-month rollback capability. What storage architecture is needed?

**Exercise 12 — Compose.** You revert `API_IMAGE` to an old digest and run `docker compose restart`. Why might the container keep running the newer image?

**Exercise 13 — Swarm.** Which state does `docker service rollback` revert to? Why is that not guaranteed to be the safest production release?

**Exercise 14 — Database.** A new release dropped an old schema column. Is reverting the old image enough? When is forward-fix preferable?

**Exercise 15 — Volumes.** An operator suggests running `docker compose down -v` before rolling back to "clear bad state". Why is that dangerous?

**Exercise 16 — Secret Rotation.** An old image is approved yet its old release secret was revoked due to a leak. Can that secret simply be restored? What is safer?

**Exercise 17 — Evidence Security.** Full raw `docker inspect` output is pasted into a public issue. What kinds of sensitive data might leak?

**Exercise 18 — Lab Archive.** In the lab, `sha256sum ci-artifact-lab-v1.tar` differs from the local image ID. Does that prove the archive is corrupted? Explain.

**Exercise 19 — Rollback Decision.** The prior release passed functional tests yet now flags a critical CVE. Who must participate in the decision and with what evidence?

**Exercise 20 — Incident Report.** Design at least 12 fields for a deployment/rollback record so subsequent responders can verify the exact artifact, environment, impact, and data state.

### Reference Answers

1. Tags are movable aliases. Store the full registry repository + digest/index and link to the CI run/release manifest (plus platforms as needed).
2. Base tag drift, unpinned dependencies, timestamps/locales, different architectures/toolchains, network inputs, BuildKit options; pin inputs, control toolchains, and record final digests.
3. No. Image ID is usually the config hash; registry digest is the manifest/index hash. Verify the valid relationship across manifest, platform, and image config.
4. No proof arm64 matches that release; the image may fail to run or fall back to unintended emulation. Record index digests and platform manifests.
5. Tests might have run on a different artifact, pre-build source, or drifted tag. Bind test subject digests and verify before promotion.
6. No. Same commit never guarantees byte-identical artifacts. Build once and promote the same digest.
7. CVE knowledge evolves; digest-bound SBOMs pinpoint impact and allow rescanning against updated advisory DBs.
8. Max provenance can capture build-arg values. Use BuildKit secret/SSH mounts, omit credentials from args, and choose provenance modes per policy.
9. No. Verify subject digest, signer identity, issuer/key, workflow/repo, and trust policy/revocation state.
10. Enforce registry retention/immutability and run periodic pull checks; on loss, use verified backups/mirrors or forward-fix rather than forging digests.
11. Store long-term release manifests/CI evidence in protected versioned stores and preserve OCI digests in registries/mirrors independent of ephemeral CI retention.
12. `restart` does not recreate containers with new images/configs; use `pull`/`up` per change plan and verify runtime.
13. Previous service spec from the most recent update history, which might not be known-good; drive from release manifests and verify.
14. No if schemas are incompatible. Use expand/contract patterns or forward-fix/data restore plans per RPO, migrations, and new writes.
15. `down -v` deletes named/anonymous volumes; image rollbacks must protect persistent state.
16. Never restore revoked credentials; issue new auth/secrets or apply an adapter/forward-fix with security approval.
17. Environment secrets, command args, mount/host paths, network topology, image metadata, and endpoints/hostnames.
18. No. Tar checksums, local image config IDs, and registry manifest digests hash different objects; use the checksum to verify matching archive bytes.
19. Security/SRE/incident/business owners; evaluate exploitability, user impact, scan findings, compensating controls, and alternatives.
20. Release ID, image repository/index/platform digest, source SHA, CI run, test/scan/attestation verification, environment, actor/approver, timestamp, desired/actual config, previous release, DB schema/backup, user impact, smoke/SLO verdict, and rollback rationale.

## References

- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance and SBOM attachment mechanics.
- [Docker Docs – SLSA provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): build info, `mode=min`/`max`, and build-arg risks.
- [Docker Docs – SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): generating and inspecting SBOMs.
- [Docker CLI – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--metadata-file`, `--push`, `--provenance`, `--sbom`.
- [Docker CLI – docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting indexes/manifests and digests.
- [Docker Docs – Docker image digests](https://docs.docker.com/reference/cli/docker/image/ls/): image references and `--digests`.
- [Docker Docs – Build with GitHub Actions](https://docs.docker.com/build/ci/github-actions/): Buildx, Git context vs. path context, and Docker actions.
- [GitHub – docker/build-push-action](https://github.com/docker/build-push-action): inputs/outputs and build/push workflows.
- [GitHub – actions/upload-artifact](https://github.com/actions/upload-artifact): CI artifact retention and upload semantics.
- [GitHub Docs – Manage Actions retention](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization): organization-level retention policies.
- [GitHub Docs – Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations): provenance, identity, and artifact verification.
- [Docker CLI – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): reconciling/recreating service containers.
- [Docker CLI – docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): restoring previous service specs in Swarm.
- [Docker CLI – docker service update](https://docs.docker.com/reference/cli/docker/service/update/): changing images and update/rollback policies.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): persistent data distinct from image artifacts.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifests, indexes, and image configs.
- [SLSA](https://slsa.dev/): provenance framework and software supply-chain security.

## Conclusion

**Docker traceability and rollback capability are decided when CI builds the artifact, not when production breaks.** A trustworthy pipeline tracks **which source, which builder, which image digest, which platforms, which tests/scans/SBOMs/provenance/signatures, who approved, and what production actually ran**. Tags are convenient labels, yet **registry digests** provide the verifiable content identity needed for promotion and rollback.

Keeping the artifact alone is not enough: the registry must retain images/manifests/layers, CI evidence must outlive auto-expiry for supported releases, attestations must remain verifiable, and deployment configs and migration states must be recorded. Neither `docker save` nor CI cache replaces a complete registry + evidence + backup system.

During incidents, preserve evidence, evaluate **functional and security rollback eligibility**, confirm data/schema compatibility, redeploy the **exact approved digest**, and measure user-facing health, SLOs, and data consistency. Always maintain a forward-fix or backup-restore plan when image rollback cannot undo a stateful change. Designed this way, rollback moves from guesswork to an accountable, measurable, and auditable release practice.
