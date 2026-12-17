# Quarantine and Promotion Workflow for Approved Images

A newly built container image **should never be used immediately in operational environments**. The build process can introduce vulnerable libraries, dangerous configurations, sensitive data, unapproved source code, or substituted artifacts. A registry is not just a place to store image files: it is also the **control point governing which images are permitted to move from build outputs to deployable software**.

In the **DEVSECOPS_CONTAINER_SECURITY** module, learners develop container security thinking across the **build → distribution → workload execution** chain: image design, vulnerability scanning, SBOM generation, registry protection, Linux privilege control, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson belongs to the **Protecting the Registry** chapter and focuses on **quarantining new images, evaluating and approving them, and then promoting the exact approved image**.

Core message: **approved images must be identified by immutable digest, backed by verifiable evaluation evidence, and promoted under controlled permissions**. Attaching an `approved` label to a mutable tag is insufficient to protect the supply chain.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the quarantine area, the release registry, and the execution environment.
2. Explain why evaluation and approval must bind to an **OCI digest**, not merely a tag like `latest`, `1.0.0`, or `approved`.
3. Design states, control gates, and permissions for the build → quarantine → scan/SBOM/provenance → approve → promote workflow.
4. Copy approved images between two repositories/registries, verify post-copy digests, and manage signatures and attestations.
5. Enforce requirements that Kubernetes deploys only images from trusted release sources.
6. Practice simulating quarantine and promotion across two local registries, handling policy violations and revocations.

## 1. What Problems Do Quarantine and Promotion Solve?

**Quarantine** is a storage area holding images **not yet qualified for release**. Images enter here so automated tools and authorized reviewers can inspect them. Quarantine is usually a separate registry or a repository/namespace with distinct access policies. Physical registry separation strengthens isolation; namespace separation inside a single registry is only meaningful when ACLs, policies, tokens, and access paths are enforced properly.

**Promotion** is the controlled act of moving the **exact approved image content** into a repository/registry that deployment environments are allowed to pull from. Pipelines typically perform promotion by copying the OCI manifest and blobs; the goal is to avoid rebuilding from scratch after approval.

| Aspect | Quarantine Zone | Release Zone |
| --- | --- | --- |
| Purpose | Ingest and analyze candidate images | Store deployment-eligible images |
| Trust status | Untrusted; denied from deployment by default | Accepts only digests with valid approval decisions |
| Write access | Build pipelines push candidates within restricted scope | Only promotion accounts after passing control gates |
| Read access | Scanners, reviewers, promotion service | Runtimes/deployers and authorized roles |
| Policies | Scanning, SBOM generation, provenance checks, recording findings | Immutable tags per registry capability, digest checks, signatures, and audits |
| Lifecycle | Short retention and policy-driven cleanup | Retention aligned with releases, rollbacks, and revocation workflows |

An image may be **safe to store and statically scan** yet remain **untrusted to execute**. Quarantine does not mean "run untrusted images in test environments by default": if an untrusted image must execute, isolate the sandbox/test cluster via network policies, least privilege, resource limits, and zero production credentials.

### Mistakes This Workflow Must Prevent

- Pipelines pushing new images directly into the production-facing registry before scanning.
- Scanners scanning `repo:1.0` while the promotion job copies `repo:1.0` after the tag mutated.
- Rebuilding the same tag in staging or production, producing different bytes from the approved build.
- Users with push rights manually adding an `approved` tag to bypass reviews.
- Signatures or SBOM reports for **digest A** used as evidence for **digest B**.
- Images discovered to hold severe vulnerabilities still remaining deployable because the registry or cluster lacks revocation.

## 2. Identifying Images by OCI Digest

Image references take these forms:

```text
registry.example.com/quarantine/payments:build-8241
registry.example.com/quarantine/payments@sha256:<64-hex-characters>
```

In the first form, `build-8241` is a **tag**: a reference name that can be updated unless the registry enforces immutability. In the second form, `sha256:...` is the **content digest** of the manifest (or OCI image index), computed over its content bytes. Referencing by digest fixes the exact artifact the client requests.

**Distinguishing digest types:**

| Value | What Does It Identify? | Approval Considerations |
| --- | --- | --- |
| Git commit SHA | Source code version | Does not prove the build output is safe or reproducible |
| SHA-256 of a binary file | Bytes of one file | Does not replace the OCI manifest digest |
| OCI manifest digest | Single-platform image manifest, config, and referenced layers | Use to pin single-platform images |
| OCI image index / manifest list digest | List of manifests across multiple architectures | Pin the exact index when releasing multi-platform images |
| Tag like `1.4.2`, `stable` | Pointer to a manifest/index | Must resolve to a digest and verify; tags can be altered |

Even with identical source code and Dockerfiles, rebuilding can produce a different image due to timestamps, drifting dependencies, differing architectures, or altered build environments. **Never rebuild during promotion** when the requirement is releasing the exact approved image: copy by digest and verify at the destination.

> **Practical rule:** Approval decisions must bind to a **specific digest + evidence set + policy version + timestamp/validity**, never to a context-free tag.

## 3. Designing Boundaries and Trust States

```mermaid
flowchart TD
    A["CI builds candidate image"] --> B["Push to quarantine"]
    B --> C["Resolve and lock digest"]
    C --> D["Vulnerability / config / secret scan"]
    D --> E["SBOM + provenance + signature check"]
    E --> F{"Policy gates pass?"}
    F -- "No" --> X["REJECTED: keep quarantined, open ticket"]
    F -- "Yes" --> G["Reviewer / approval workflow"]
    G --> H{"Approval still valid?"}
    H -- "No" --> X
    H -- "Yes" --> I["Copy EXACT digest to release"]
    I --> J{"Target digest and evidence valid?"}
    J -- "No" --> X
    J -- "Yes" --> K["Record audit + sign/attest target if needed"]
    K --> L["Admission policy permits deploy"]
```

Explicit states separate **images present in a registry** from **images cleared to run**:

| State | Meaning | Deployable to Production? |
| --- | --- | --- |
| `QUARANTINED` | Image stored and awaiting inspection | No |
| `SCANNING` | Actively being scanned/analyzed; no decision yet | No |
| `REJECTED` | Failed policy or incomplete data/evidence | No |
| `PENDING_APPROVAL` | Passed automated gates; awaiting authorized approval | No |
| `APPROVED` | Digest holds a valid, unexpired approval record | Only after promotion and passing admission policy |
| `PROMOTED` | Digest reached the release registry and passed target checks | Conditionally: verify signatures/attestations, permissions, and cluster policies |
| `REVOKED` | Revoked due to incident, new CVE, or operational decision | Block new deploys; handle running workloads separately |

**Fail closed:** If the scanner is unreachable, the SBOM fails to download, signatures are missing, the digest cannot be verified, the policy engine errors, or approval expired, **do not promote** by default. Missing data must never convert into "PASS".

### Risk Model Considerations

- **Tag mutation during scanning** (*time-of-check/time-of-use*): scanning a tag pointing to A, then promoting the tag after it points to B. Mitigation: resolve the tag once, scan/copy **by digest A**, and compare post-copy.
- **Evidence tampering or forged approvals:** someone able to edit an "approved" JSON file in a workspace could spoof status. Mitigation: keep decision records in a system with ACLs, audits, signatures, or independent provenance checks; build accounts must never self-approve.
- **Incomplete copying:** multi-platform images or OCI referrers (SBOMs, signatures, attestations) are omitted during copying. Mitigation: copy the image index and all required platforms; verify referenced artifacts with real tooling against the target backend.
- **Bypassing the registry via alternate paths:** workloads pull directly from public registries or quarantine namespaces. Mitigation: admission policies, pull permissions, egress rules, and registry allowlists.
- **Post-release degradation:** an image valid yesterday may be impacted by a newly published CVE today. Mitigation: continuous monitoring, approval revocation, and rollout controls.

## 4. Pre-Approval Evaluation Gates

No single CVE threshold fits every system. Security and service owners must define versioned policies; below is an **illustrative example**, not a universal standard:

| Gate | Example Criteria | Evidence to Retain |
| --- | --- | --- |
| Source identity | Built from allowed repository/branch/workflow, explicit commit | Digest-bound build provenance/attestation |
| Components | SBOM generated from the exact scanned image digest | CycloneDX or SPDX SBOM; subject digest |
| Vulnerabilities | Zero unresolved CRITICAL/HIGH unless covered by valid approved exception | Scanner results, DB timestamp, policy version |
| Secret scan | Zero unresolved tokens, private keys, credentials, or internal files | Summary scan result; never store raw secrets |
| Container configuration | No unnecessary privileges; proper entrypoint, user, and file permissions | Image policy report |
| Base image and licenses | Base image from approved sources; dependency/license risks reviewed | Dependency/license report where applicable |
| Integrity | Valid signature/provenance for exact digest and trusted builder identity | Signature verification result, issuer/identity, trust root |
| Result freshness | Scan results unexpired and scanner DB sufficiently fresh | Scan timestamp and database version |

Security exceptions require an **ID, owner, justification, digest/CVE scope, expiration, and approver**. Never handle exceptions by disabling `CRITICAL` rules across all images or stripping errors from logs.

### What Evaluation Gates Do Not Guarantee Alone

- An SBOM **lists components**; it does not prove the image is free of malware.
- Scanners detect issues only within their coverage/signatures; **zero findings** does not equal **zero risk**.
- Signatures prove a subject signed a **digest**; verify **who signed, which build provenance is trusted, and what policy allows**.
- CVE severity does not replace exploitability, exposure analysis, and justified exceptions.

## 5. Registry Permissions and Approval Systems

Permissions are granted by **technical account, repository, and action**, never lumped onto one universal CI token.

| Role | Quarantine | Release Registry | Approval Rights |
| --- | --- | --- | --- |
| CI Builder | Push candidates to service namespace, read needed inputs | No push access | No |
| Scanner | Pull quarantined images, write results to evidence store | No push | No |
| Reviewer / security owner | Read evidence, approve or reject | No direct push | Yes, per workflow |
| Promotion service | Pull **approved digests**, verify policies | Push/copy to exact target, minimal scope | Verifies decisions only; cannot create approvals |
| Deployer / Kubernetes | Needs no pull from quarantine | Pull permitted release digests | No |
| Registry admin | Administer ACLs/retention | Administer policies | Should not act as an everyday approval bypass |

Design constraints:

1. **Deny-by-default:** execution environment accounts hold pull credentials solely for the release registry; quarantine is excluded from deployment allowlists.
2. **No write shortcuts:** forbid normal users from pushing directly into the release namespace. Break-glass exceptions require auditing and separate incident handling.
3. **Short-lived credentials:** prefer scoped tokens/OIDC stored in CI secret stores; never place credentials in Dockerfiles/`ARG`/`ENV`, logs, or source repositories.
4. **Tag immutability and overwrite protection:** enable on the release registry if supported; still deploy by digest since immutable tags only mitigate one failure class.
5. **Auditing:** record approver, approved digest, policy version, exception justifications, source/destination repositories, post-copy digest, timestamp, and outcome.
6. **Separation of duties:** the image producer cannot approve that image when policy requires independent approval.

If separate namespaces share a registry where both builders and runtimes can read/write every repository, isolation is purely nominal and establishes no security boundary.

## 6. Step-by-Step Real-World Implementation Workflow

Assume an organization operates two zones:

```text
quarantine.registry.example.com/team/payments
registry.example.com/release/payments
```

Domains and paths below are **illustrative**; real systems require HTTPS, authentication, authorization, and trusted certificates.

### Step 1 — Build and Push Strictly to Quarantine

CI builds the image once from an identified commit:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --provenance=true \
  --sbom=true \
  --tag quarantine.registry.example.com/team/payments:build-8241 \
  --push .
```

`--provenance` and `--sbom` exist in supporting Buildx versions; detail level and storage format depend on builder, exporter, and registry. Never assume enabling the flags satisfies provenance/SBOM policies: verify that **attestations actually exist and reference the exact digest**.

Post-push, resolve the digest from the **registry**. For example, using `crane` (from `go-containerregistry`, configured with credentials and trusted TLS):

```bash
crane digest quarantine.registry.example.com/team/payments:build-8241
```

Suppose it returns `sha256:<64 hex>`. The pipeline records the digest in a trusted state/output store, and every subsequent scan, verification, and promotion uses only:

```text
quarantine.registry.example.com/team/payments@sha256:<64 hex>
```

**Never scan by tag and then copy by tag**: both must reference the exact locked digest.

### Step 2 — Scan and Generate Evidence

Example tool commands executed on a trusted runner with quarantine read access:

```bash
# IMAGE_REF must be the resolved and verified name@sha256:... reference.
# Store in a protected location; never upload reports containing internal details carelessly.
syft "$IMAGE_REF" -o cyclonedx-json=sbom.cdx.json

trivy image \
  --format json --output trivy-report.json \
  --severity CRITICAL,HIGH --exit-code 1 \
  "$IMAGE_REF"
```

`IMAGE_REF` is injected from the digest-locking step. If `trivy` exits 1 due to rule violations, the gate must halt and block approval. If the scanner hits **connection or parsing errors**, halt as well—never treat tool errors as PASS. Complement with image misconfiguration, secret, privilege/user checks, and organization-selected policies.

Retain scan timestamp, scanner/DB versions, subject digest, policy version, outcome, and exceptions. Treat reports and SBOMs as sensitive artifacts with access controls, retention limits, and integrity protection.

### Step 3 — Verify Provenance and Signer

Example using keyless Cosign against a configured GitHub Actions workflow identity:

```bash
cosign verify \
  --certificate-identity "https://github.com/example-org/payments/.github/workflows/build.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$IMAGE_REF"
```

This is an **example identity check format**; match the exact identity issued by your signing system and trust policy. Never rely solely on exit code 0: verify the **signed digest, trust root, identity, issuer, and attestations/provenance**. Image signatures and attestations are separate evidence; having an image signature does not automatically validate SBOMs or scan reports.

If using organization-managed signing keys, verification/trust roots differ from keyless; never accept "any valid signature" without checking the signer.

### Step 4 — Approve the Digest Against Policy

**Illustrative** approval record:

```json
{
  "subject": "quarantine.registry.example.com/team/payments@sha256:<digest>",
  "decision": "APPROVED",
  "policyVersion": "registry-promotion-v3",
  "buildCommit": "<git-commit>",
  "scanEvidenceId": "<evidence-id>",
  "sbomEvidenceId": "<sbom-id>",
  "provenanceEvidenceId": "<attestation-id>",
  "reviewer": "<approved-reviewer-identity>",
  "approvedAt": "<RFC3339-timestamp>",
  "expiresAt": "<RFC3339-timestamp>",
  "exceptions": []
}
```

This record illustrates data structure only, **not** a secure control if stored in an arbitrarily editable file. Real systems authenticate reviewers, prevent tampering/forgery, log audits, and re-check approval status/expiration at promotion time. When independent approval is required, builders must never self-sign approval records.

### Step 5 — Copy by Digest and Verify at the Destination

Key rule: **copy the approved artifact; never rebuild**. Across two OCI-compliant registries, use `skopeo`:

```bash
# SRC_DIGEST must be the approved sha256:<64-hex> string.
# Never re-resolve the digest from a tag after approval time.
SRC_IMAGE="quarantine.registry.example.com/team/payments@$SRC_DIGEST"
DST_IMAGE="registry.example.com/release/payments:release-1.4.2"

skopeo copy \
  --all --preserve-digests \
  "docker://$SRC_IMAGE" \
  "docker://$DST_IMAGE"
```

`--all` preserves all platforms in an image index where supported; `--preserve-digests` enforces zero digest mutation during copying and fails if the destination cannot preserve content verbatim. If the tool or registry **fails** to preserve the digest, stop and investigate—never automatically carry the old approval onto the new digest.

Verify the destination image:

```bash
crane digest "$DST_IMAGE"
# Returned value must equal SRC_DIGEST (matching the approved manifest/index).
```

Copying the image **does not guarantee** associated Cosign signatures, SBOMs, attestations, or OCI referrers were copied too. Depending on tools, signature formats, and registries, explicitly **copy/publish and verify evidence artifacts**. Once synced, verify signatures and attestations **on the destination reference** against the corresponding trust policy.

Not every registry accepts namespace moves untouched: if manifests/indexes change, follow a formal re-review or controlled transformation rule ensuring all evidence matches the final digest.

### Step 6 — Lock Down Deployment Paths with Admission Policies

Kubernetes should accept images solely from the release namespace with trusted evidence. Example Deployment using a **digest**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments
  template:
    metadata:
      labels:
        app: payments
    spec:
      containers:
        - name: payments
          image: registry.example.com/release/payments@sha256:<approved-digest>
          ports:
            - containerPort: 8080
```

Replace `<approved-digest>` with the real 64-hex-character digest. That YAML only **pins the image**, not an admission policy. Use Kyverno, Gatekeeper with signature verification, or another admission controller to enforce:

- Registry/repository matches an allowlist; block quarantine references and arbitrary sources.
- Images are referenced by digest; reject `latest` and mutable tags.
- Signatures, build provenance, and attestations satisfy policy, with unexpired approvals.
- When evidence is missing, controllers fail, or verification errors occur, enforce the designed fail-closed behavior while maintaining operational resilience so auxiliary outages don't halt all workloads.

Admission protects **at workload create/update** per configuration; subsequent CVE disclosures or approval revocations do not automatically remove running Pods. Re-evaluation workflows, alerting, rollouts, and incident response are needed.

## 7. Lab: Two Local Registries and Digest-Based Promotion

This lab uses **two localhost container registries**: one quarantine and one release. It is a training exercise **containing no real credentials and insufficient to replace production approvals, RBAC, TLS, scanning, or signing**.

### 7.1 Environment Setup

Requires Docker daemon/CLI, Bash (Linux/macOS or WSL), and `skopeo` in `PATH`. Network access is needed initially to pull `registry:2` and `alpine`. Run in an isolated lab folder and ensure ports 5001 and 5002 are free.

```bash
mkdir -p registry-promotion-lab
cd registry-promotion-lab

# Two HTTP registries bound strictly to loopback for lab use.
docker run -d --name lab-reg-quarantine \
  -p 127.0.0.1:5001:5000 registry:2

docker run -d --name lab-reg-release \
  -p 127.0.0.1:5002:5000 registry:2
```

Docker daemons usually permit HTTP registries on loopback; if your setup blocks them, configure your lab environment per Docker docs or stand up local HTTPS registries with trusted certs. **Never** disable TLS verification for production registries, and **never** expose lab registry ports on public networks.

### 7.2 Build and Push a Candidate to Quarantine

In the lab folder, create a minimal Dockerfile:

```bash
cat > Dockerfile <<'EOF'
FROM alpine:3.23
RUN printf '%s\n' 'promotion-lab-ok' > /result.txt
CMD ["cat", "/result.txt"]
EOF

docker build \
  -t localhost:5001/demo/promotion:candidate-001 \
  .

docker push localhost:5001/demo/promotion:candidate-001
```

At this stage **do not pull/run the image in the release environment**; it lives strictly in quarantine. Real systems run scans and provenance checks prior to approval.

### 7.3 Capture the Digest and Create a Simulated Approval Decision

`skopeo inspect --raw` outputs raw manifest/index bytes directly from the registry. The SHA-256 hash of those raw bytes represents the reference digest (when the registry returns the right media type without transformations):

```bash
set -euo pipefail

SRC_TAG="localhost:5001/demo/promotion:candidate-001"
SRC_DIGEST_HASH="$(
  skopeo inspect --tls-verify=false --raw "docker://$SRC_TAG" |
    sha256sum | awk '{print $1}'
)"

printf '%s\n' "Quarantine manifest digest: sha256:$SRC_DIGEST_HASH"
[[ "$SRC_DIGEST_HASH" =~ ^[0-9a-f]{64}$ ]]
```

**Note:** `--tls-verify=false` applies strictly to these two **loopback HTTP lab registries**. Production requires TLS verification and secure credentials.

Simulate review by recording the approved **digest**:

```bash
printf 'sha256:%s\n' "$SRC_DIGEST_HASH" > approved-digest.txt
cat approved-digest.txt
```

`approved-digest.txt` only **illustrates holding the decision value**, not a secure approval store: anyone able to edit that file could alter the outcome. Real pipelines need tamper-resistant records linking policies, scan/SBOM/provenance evidence, and pre-promotion verification.

### 7.4 Copy the Exact Approved Digest

Construct the source reference from the recorded digest, never copying the candidate tag:

```bash
set -euo pipefail
APPROVED_DIGEST="$(cat approved-digest.txt)"
if [[ ! "$APPROVED_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  printf '%s\n' 'Invalid digest format' >&2
  exit 1
fi

SRC="docker://localhost:5001/demo/promotion@$APPROVED_DIGEST"
DST="docker://localhost:5002/demo/promotion:release-001"

skopeo copy --all --preserve-digests \
  --src-tls-verify=false \
  --dest-tls-verify=false \
  "$SRC" "$DST"
```

**Expected:** `skopeo copy` succeeds. If it fails because the digest cannot be preserved, halt and investigate—never drop `--preserve-digests` and claim the destination image is approved.

### 7.5 Confirm Target Digest Matches the Approved Digest

```bash
set -euo pipefail

DST_DIGEST_HASH="$(
  skopeo inspect --tls-verify=false --raw \
    docker://localhost:5002/demo/promotion:release-001 |
    sha256sum | awk '{print $1}'
)"

test "sha256:$DST_DIGEST_HASH" = "$(cat approved-digest.txt)"
printf '%s\n' 'PASS: promoted manifest digest matches approved digest'
```

Only now pull/run the release artifact in the lab:

```bash
docker pull localhost:5002/demo/promotion:release-001
docker run --rm localhost:5002/demo/promotion:release-001
```

**Expected output:** the container prints `promotion-lab-ok`. What matters is that the **destination manifest matches the approved digest**; running cleanly proves only this demo works, not vulnerability freedom or security compliance.

### 7.6 Negative Check: If the Tag Mutated, Never Approve by Tag

Suppose another build overwrote `candidate-001` with different content after approval was recorded:

```bash
CURRENT_TAG_HASH="$(
  skopeo inspect --tls-verify=false --raw \
    docker://localhost:5001/demo/promotion:candidate-001 |
    sha256sum | awk '{print $1}'
)"

if [ "sha256:$CURRENT_TAG_HASH" != "$(cat approved-digest.txt)" ]; then
  printf '%s\n' 'BLOCK: candidate tag changed since approval'
else
  printf '%s\n' 'Tag still points to approved digest'
fi
```

This lab doesn't need to actively overwrite the tag to illustrate the concept. In reality, any mismatch between the **current tag** and the **approved digest** must either stick strictly to the approved digest or halt—never auto-update approval to the new tag. This check detects drift; step 7.4's `skopeo copy` **always uses the saved digest**.

### 7.7 Cleaning Up Lab Resources

After finishing, remove only the two registry containers **created by this lab** (if running and unused elsewhere):

```bash
docker rm -f lab-reg-quarantine lab-reg-release
```

Remove `Dockerfile` and `approved-digest.txt` inside the lab folder when done; manage pulled images and Docker caches per local machine rules. **Never** wipe entire registries/caches in shared or production environments.

## 8. CI Example with Approval Controls

A sound pipeline separates **build/quarantine**, **review**, and **promote** permissions. The GitHub Actions sketch below expresses control structure; `ci/...` scripts are **organization-implemented hooks**, not built-in Docker commands:

```yaml
name: Review and promote container
on:
  workflow_dispatch:
    inputs:
      candidate_digest:
        description: "Candidate digest (sha256:...)"
        required: true
        type: string

permissions:
  contents: read

jobs:
  review:
    runs-on: ubuntu-latest
    outputs:
      approved_digest: ${{ steps.gate.outputs.approved_digest }}
    steps:
      - uses: actions/checkout@v4
      - name: Check scans, provenance and approval record
        id: gate
        env:
          CANDIDATE_DIGEST: ${{ inputs.candidate_digest }}
        run: |
          set -euo pipefail
          # Script must verify digest, evidence, identity, policy, and expiration.
          ./ci/verify-and-record-approval.sh "$CANDIDATE_DIGEST"

  promote:
    needs: review
    runs-on: ubuntu-latest
    environment: release-approval
    steps:
      - uses: actions/checkout@v4
      - name: Reverify decision and promote by digest
        env:
          APPROVED_DIGEST: ${{ needs.review.outputs.approved_digest }}
        run: |
          set -euo pipefail
          # Script must re-verify approval right before promotion,
          # use dedicated registry credentials, copy by digest,
          # verify target digest, signatures/attestations, and log audit.
          ./ci/promote-verified-digest.sh "$APPROVED_DIGEST"
```

Conditions required for this example to function as a genuine security control:

- **Required reviewers** must be configured on GitHub Actions Environment `release-approval` if manual approval is needed. Simply putting `environment: ...` in YAML does not create an approval gate.
- Upon successful validation, `verify-and-record-approval.sh` must write `approved_digest=sha256:...` to the file referenced by `GITHUB_OUTPUT`. Without that, `steps.gate.outputs.approved_digest` stays empty and `promote` must fail.
- The `review` job holds no release push rights; release push tokens/rights are granted conditionally only to `promote`. Scripts must **validate inputs and fail closed on invalid state**, never printing credentials.
- User-supplied `candidate_digest` inputs must be **validated for format, permitted repositories, and authorization**. Never let inputs manipulate registry names, shell commands, or release targets.
- Reviewers/approval records must reside beyond the reach of untrusted build jobs; audit permissions across PRs, forks, workflows, and third-party actions.
- Pin GitHub Actions by vetted commit SHA and use OIDC/short-lived tokens per organizational policy.
- Promotion must re-check digest/approval validity to prevent gaps between review and publication.

In production, replace illustrative hooks with tested scripts/services, real policy engines, registry ACLs, and auditing. Never copy the sketch verbatim and assume an active security gate exists.

## 9. Handling Promoted Images Later Discovered to Carry Risk

Promotion never grants permanent deployment rights. When a new critical CVE, secret leak, or investigation reveals an untrusted image:

1. **Identify the exact affected digest**, all tags pointing to it, related image indexes/platforms, and replication targets.
2. **Switch approval status to `REVOKED`** (or equivalent) in the trust decision system; update deny lists/admission policies to block new deployments.
3. **Identify running workloads:** query Kubernetes deployments/Pods by image digest; admission policies do not fix already-running Pods.
4. **Assess incident scope:** check pull audits, rollouts, registry permissions, artifact logs, and scan evidence; revoke and rotate any exposed credentials.
5. **Prepare a replacement image:** rebuild from patched sources/dependencies, re-enter quarantine, and run scanning/approval/promotion properly.
6. **Controlled rollout or rollback:** deploy a verified safe digest commensurate with urgency; verify workloads and runtime alerts.
7. **Handle stored copies:** restrict access to the revoked image, consider forensic retention needs, and execute deletion/garbage collection per policy. Removing a tag may not purge blobs or mirror copies.
8. **Post-incident review:** document root cause, timeline, exception decisions, policy improvements, and alerting updates.

**Never rely solely on deleting the image from the registry as incident response:** Pods can continue running from local node caches, clusters may pull from mirrors, and backups/replicas may still hold copies.

## 10. Common Implementation Failures

| Symptom | Common Root Cause | Fix |
| --- | --- | --- |
| Scanner PASS yet prod runs another image | Scanned by tag; tag changed before copy | Record and use exact digest end-to-end across scan → approve → copy → deploy |
| Approval exists yet promotion blocked | Record expired, unverified identity, missing evidence | Verify policy/version and subject digest; regenerate evidence if needed |
| Multi-arch copy missing a platform | Copied single-platform manifest, omitted index | Use tooling supporting `--all`/indexes and verify all platforms |
| Image copy succeeds yet Cosign verify fails | Signatures/attestations not copied to target, or wrong identity/trust root | Sync/publish matching evidence; verify signatures at destination |
| Target digest differs from source digest | Registry/tool converted manifests or recompressed layers | Halt promotion; investigate transformation; never auto-transfer approvals |
| Pipelines still push straight to release | Overly broad ACLs or shared CI tokens | Separate accounts, revoke builder push rights, enable auditing |
| Pods still pull quarantine images | Missing allowlists/admission policies or overly broad credentials | Block quarantine sources at cluster level and narrow pull rights |
| New CVE disclosed yet old release still selectable | Missing re-evaluation or revocation process | Re-scan on schedule/events; revoke digests and update rollout policies |
| Tag deleted yet storage usage unchanged | Manifests/blobs still referenced, distinct retention/GC | Track references and run registry GC per supported procedure |

## 11. Project Adoption Checklist

- [ ] Quarantine/release boundary exists with enforced ACLs; runtimes cannot pull directly from quarantine.
- [ ] Builders hold push access only for candidates in designated namespaces, zero release push rights.
- [ ] Scanners always receive resolved `name@sha256:...` refs; results and policies bind to the **exact digest**.
- [ ] SBOMs, vulnerability/secret/config scan results, provenance, and required evidence exist.
- [ ] Scan failures or missing evidence block progress; exceptions include reviewer, justification, expiration, and scope.
- [ ] Approval records are tamper-protected with policy version, reviewer identity, and auditing.
- [ ] Promotion **copies by digest** without rebuilding; multi-platform images copy all platforms.
- [ ] Release digest matches approved digest; halt/re-evaluate if digests aren't preserved.
- [ ] Destination signatures, attestations, and SBOMs are verified explicitly rather than assumed to travel with the image.
- [ ] Release tags enforce immutability where supported; deployments remain digest-pinned.
- [ ] Kubernetes enforces admission policies/allowlists validating registries, digests, provenance, signatures, and approvals.
- [ ] Workflows exist for revocation/rescanning, handling running Pods, rollbacks, and policy-driven deletion/GC.
- [ ] Registry credentials are least-privileged and short-lived; absent from Dockerfiles, logs, and public artifacts.
- [ ] Automated tests cover tag mutation, scanner failures, expired approvals, and digest mismatches during copying.

## 12. Review Questions

1. Why doesn't the same tag `payments:1.4.2` prove the deployed image is the one scanned?
2. Can quarantine share the same registry as release? Which boundaries must be enforced?
3. If an image has a valid SBOM and signature, yet the signer is outside trust policy, can it be approved?
4. Why doesn't copying an image by digest guarantee signatures/SBOMs/attestations came along?
5. With multi-platform images, at which level must digests be approved and verified?
6. If a registry copy transforms manifests and changes the digest, how must the workflow handle it?
7. Why doesn't marking an image `REVOKED` automatically stop running Pods from using it?
8. In the lab, which step represents real approval mechanics vs. simulation? What must be added for production?

**Remember:** To promote images safely, **quarantine candidates, verify evidence, approve by digest, copy approved content intact, verify at the destination registry, and allow deployment solely from trusted release sources**. Registry policies, signatures/SBOMs/provenance, Kubernetes admission policies, and revocation workflows must operate as one continuous control chain; any unverified link can let unapproved images slip into runtime environments.
