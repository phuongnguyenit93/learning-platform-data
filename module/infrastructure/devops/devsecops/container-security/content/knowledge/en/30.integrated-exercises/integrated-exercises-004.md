# Signing Images and Verifying Identity Alongside Build Provenance

> **Chapter:** Integrated Exercises  
> **Lesson:** Signing Images and Verifying Identity Alongside Build Provenance  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — protecting containers across build, distribution, and workload execution: image design, CVE/SBOM, provenance, registries, Linux privileges, Secrets, Kubernetes policies, runtime monitoring, and incident response.

## 1. Context: The Image Was Scanned, but Who Proves Where It Came From?

A team releases container images for the `orders-api` application. CI builds the image, pushes to a registry, and deploys to Kubernetes. The scanner reports zero Critical CVEs, yet any user with push access could overwrite the `stable` tag with a different image. The production manifest references only the tag, without a digest. An identically named image could be built from a fork, an unreviewed workflow, or an altered runner. When an incident occurs, operations has no idea which commit, workflow, or signer produced the running image.

**Vulnerability scanning does not prove publisher identity. A digest does not prove who built it. A signature alone does not prove the build source is safe. Provenance alone does not guarantee the workload deployed the right artifact.** Establishing a chain of trust requires linking independent pieces of evidence:

1. Reviewed source repository and commit.
2. Authorized build workflow and builder identity.
3. Image artifact with an immutable digest.
4. SBOM and vulnerability scan results bound to that exact digest.
5. Signature authenticating the publisher/workflow identity.
6. Build provenance confirming source, builder, invocation, and subject digest.
7. Registry retaining artifacts and attestations within proper scope.
8. Deployment referencing the exact verified digest.
9. Runtime status confirming actual `imageID` matches the approved artifact.

This lesson walks through an integrated lab using **GitHub Actions OIDC, Sigstore Cosign, GitHub artifact attestations, an OCI registry, Syft, and Trivy**. The goal is to learn how to sign images and verify **both identity and build origin** before allowing promotion/deployment.

### Learning Outcomes

After this exercise, learners can:

- Explain how tag, manifest digest, image index, config digest, and runtime `imageID` differ.
- Define certificate identity, OIDC issuer, and trust policy for keyless signing.
- Sign an image digest using CI workload identity without embedding private signing keys in the repository.
- Distinguish image signatures, SBOMs, vulnerability reports, and build provenance.
- Generate provenance attestations linking an image digest to its repository, commit, and workflow.
- Verify signatures against a **specific** identity, rather than merely checking that "a signature exists."
- Verify provenance subject/source/builder and detect attestations from the wrong origin.
- Block promotion when an image has the wrong digest, wrong signer, wrong source, or missing provenance.
- Deploy to Kubernetes by verified digest and reconcile actual `imageID`.
- Preserve evidence, handle verification errors, revoke trust when a signer/workflow is compromised, and clean up the lab within scope.

**Scope:** Use a single authorized lab repository, package/registry, and cluster; the sample app serves static content only. Never use production signing keys, production credentials, customer data, or unverified images. Never intentionally exploit images, run malware, or alter production policies.

## 2. Chain of Evidence: Each Artifact Answers a Different Question

| Component | Question Answered | What It Does Not Prove |
| --- | --- | --- |
| Git commit | Which source tree was selected? | That the commit was reviewed or built from |
| Protected branch/review | Who approved the source change? | That the builder actually used that commit |
| Build provenance | Which builder/workflow produced the subject from which materials/invocation? | That the source code has no bugs |
| OCI digest | Which artifact bytes/manifest are identified? | Who built or signed it |
| SBOM | Which components/packages are declared in the artifact? | That the SBOM is 100% complete or CVE-free |
| Vulnerability scan | What did the scanner/version/database detect at scan time? | That the artifact lacks unknown vulnerabilities |
| Image signature | Which signer identity signed which digest? | That the signer is trusted by the org or the image is safe |
| OIDC certificate | Which identity received a short-lived signing cert from the issuer? | That the workflow/ref was properly reviewed if trust policy is too broad |
| Registry audit | Which principal pushed/pulled/deleted the artifact? | That the principal is the business owner or signer |
| Admission verification | Does the artifact satisfy policy at deploy time? | That runtime hasn't drifted or the node isn't compromised |
| Runtime `imageID` | Which image reference/ID does the runtime report is running? | That the image has valid provenance unless attestation is verified |

### 2.1. Relationships to Preserve

```mermaid
flowchart LR
  A["Reviewed source commit"] --> B["Approved CI workflow + builder identity"]
  B --> C["OCI image build"]
  C --> D["Immutable image digest"]
  D --> E["SBOM + CVE scan"]
  D --> F["Cosign signature"]
  D --> G["Build provenance attestation"]
  F --> H["Verify signer identity + OIDC issuer"]
  G --> I["Verify source + builder + materials"]
  E --> J["Risk gate"]
  H --> K["Promotion/deployment gate"]
  I --> K
  J --> K
  K --> L["Deploy digest"]
  L --> M["Compare actual runtime imageID"]
```

**Digest is the central anchor.** If SBOMs, signatures, or provenance bind to a tag without specifying the exact subject digest, verifiers may validate a different artifact than the one running.

## 3. Tags, Digests, and Artifact Identity

Examples:

- `ghcr.io/acme-lab/orders-api:release-42` is a tagged reference; tags can be updated to point to different manifests.
- `ghcr.io/acme-lab/orders-api@sha256:...` specifies the manifest/index digest; this is the reference to use for verification and deployment.
- Multi-platform OCI images may have an image index digest pointing to platform-specific manifests. A Linux/amd64 runtime may report the platform manifest digest or a CRI-formatted `imageID`.
- Image config digests, layer digests, and manifest digests are distinct objects. Never substitute them for one another.
- Digests assure content integrity under the hash algorithm when inspected, yet **do not confirm publisher, source, or policy**.

**Rule:** After build/push, capture the digest from build output/registry; use that exact digest for scanning, SBOM, signing, provenance verification, and deployment. Tags are merely human-friendly labels, not trust anchors.

### 3.1. Why Not Sign a Tag?

If `:latest` is signed and then updated, that reference can point to new content. A signature bound to the old digest does not prove the new digest was signed. Cosign signs artifacts by digest; when verifying, pass the image reference with its digest.

### 3.2. Never Fabricate Digests in Manifests

Strings like `sha256:REPLACE_WITH_DIGEST` are placeholders only, not valid digests. Never fill in 64 random hex characters to make a manifest "look valid." Obtain digests from authenticated build/registry outputs.

## 4. How Image Signatures and Provenance Differ

**Signature** answers: *Which identity signed the content identified by this digest?* With Sigstore keyless signing, the workflow obtains an OIDC identity token from CI, Fulcio issues a short-lived certificate, Cosign creates the signature, and the Rekor transparency log records evidence per trust configuration.

**Build provenance** answers: *From which source/materials, by which builder/workflow, and via which invocation was this artifact built?* Attestations typically carry a subject digest and a predicate describing the build.

**SBOM** inventories software components. **Scan** evaluates those components against a vulnerability database at execution time. Both are supplemental evidence, never replacing signatures or provenance.

### 4.1. Trust Policies Must Be Specific

Do not verify with rules like:

- "Trust any certificate issued by GitHub OIDC."
- "Anyone in the organization may sign this image."
- "Having any signature is enough."
- "Provenance having a source repository field is enough."
- "A workflow on any branch can publish to production."

Instead, define upfront:

- Exact OIDC issuer, e.g., GitHub Actions: `https://token.actions.githubusercontent.com`.
- Allowed repository/organization.
- Exact workflow file identity, avoiding overly broad regexes.
- Allowed ref/branch/tag or protected release environment.
- Reusable builder/workflow identity if applicable.
- Reviewed source commit belonging to an approved repository.
- Provenance subject digest matching the verified image digest.
- Required materials/dependencies and policy version.
- Revocation conditions if the workflow, repository, or signer is compromised.

## 5. Two Signing Models: Keyless OIDC vs. Key-Based

| Model | How It Works | Advantages | Responsibilities/Risks |
|---|---|---|---|
| **Keyless** | CI gets OIDC token, receives short-lived cert, signs digest | No long-lived private key in repo/runner | Must trust exact issuer/subject/workflow; protect OIDC permissions and CI |
| Key pair | Generate key, store private key in KMS/HSM/vault, sign digest | Works in environments lacking OIDC | Key lifecycle, access, rotation, backup, and compromise management |
| KMS-backed key | Cosign calls cloud KMS/HSM to sign | Private key never leaves KMS per service design | IAM/KMS permissions and auditing must be controlled |

The primary lab uses **keyless GitHub Actions OIDC**. Do not create private key files, store `COSIGN_PRIVATE_KEY` in GitHub Secrets, or print OIDC tokens. If organizational policy requires key-based signing, use an approved KMS/HSM with its own policy; never pass private keys into images or build arguments.

## 6. Certificate Identity and OIDC Issuer: Verifying the Right Signer

A keyless certificate carries issuer-verified claims/identity metadata. For GitHub Actions, identity usually contains repository path and workflow/ref. Illustrative example:

```text
OIDC issuer:
https://token.actions.githubusercontent.com

Certificate identity (example):
https://github.com/OWNER/REPOSITORY/.github/workflows/release.yml@refs/heads/main

Artifact subject:
ghcr.io/OWNER/REPOSITORY@sha256:<real-digest>
```

This is a template, **not your current repository's identity**. When configuring trust policies, determine the exact certificate identity issued to your real workflow. Never use a regex like `.*OWNER.*` or trust the entire GitHub domain broadly.

### 6.1. Identity Does Not Equal Commit Author

GitHub Actions OIDC identity describes the workflow execution context; the commit author may be another person, a bot, or dependency automation. Enforce protected branches, required reviewers, environment approvals, workflow file reviews, and source commits. A legitimate workflow running on an unprotected branch can still sign images if permissions are overly broad.

## 7. Which Fields Must Provenance Verify?

Strong build provenance/attestation links:

- **Subject:** Exact image digest built.
- **Source repository:** Organization-approved repository.
- **Source revision:** Commit SHA, not merely branch/tag.
- **Builder identity:** Trusted CI service/workflow.
- **Build invocation:** Workflow/run ID, parameters, trigger, and timestamp.
- **Materials/dependencies:** Base image digest, source inputs, relevant dependencies.
- **Build type/predicate:** Build workflow type and provenance schema.
- **Attestation signer/issuer:** Trusted identity signing the provenance.
- **Verification result:** Which policy applied, timestamp, and verifier version.

Provenance can be structurally valid even if the build process was misconfigured or the source had a backdoor. Protected source, builder isolation, dependency pinning, reviews, and tests remain mandatory; provenance tells you **what happened according to a signed statement**, without automatically proving every step was safe.

## 8. Overall Lab Architecture

```mermaid
flowchart TD
  A["Source repo: app + Dockerfile"] --> B["Protected GitHub branch"]
  B --> C["Ephemeral approved CI runner"]
  C --> D["Buildx build and push to GHCR"]
  D --> E["Capture immutable digest"]
  E --> F["Trivy vulnerability scan"]
  E --> G["Syft SBOM"]
  E --> H["Cosign keyless sign"]
  E --> I["GitHub build provenance attestation"]
  F --> J["Risk policy gate"]
  G --> K["SBOM artifact/evidence"]
  H --> L["Cosign verify: exact workflow identity"]
  I --> M["GH attestation verify: source/builder"]
  J --> N["Promotion approval"]
  L --> N
  M --> N
  N --> O["Kubernetes lab deploy by digest"]
  O --> P["Compare Pod imageID + runtime controls"]
```

**Separate candidate and production:** Push lab builds to a separate package/registry or a lab repository package holding zero production images. You may use the lab repository's GHCR package, provided write access is restricted to reviewed workflows. Never grant `packages: write` or `id-token: write` to pull requests from forks.

## 9. Prerequisites and Safety Boundaries

### 9.1. Accounts and Permissions

- Lab GitHub repository managed by the learner/team, with `main` branch protection/reviews enabled.
- Lab GitHub Container Registry (GHCR) package; repository Actions have `GITHUB_TOKEN` with `packages: write`.
- GitHub Actions OIDC enabled for the workflow; minimal per-job permissions.
- `attestations: write` and `id-token: write` granted solely to the reviewed release job.
- GitHub CLI logged in with read permissions for attestations/packages when verifying.
- Dedicated Kubernetes test cluster/namespace if deploying; never use a production context.

### 9.2. Tools

| Tool | Purpose | Check |
| --- | --- | --- |
| Docker Engine + Buildx | Build OCI images | `docker version`, `docker buildx version` |
| Git | Commit/source identity | `git status`, `git rev-parse HEAD` |
| Syft | Generate SBOM from image | `syft version` |
| Trivy | Scan OS/library vulnerabilities | `trivy --version` |
| Cosign | Sign/verify image digest | `cosign version` |
| GitHub CLI | Verify GitHub artifact attestations | `gh version`, `gh auth status` |
| kubectl | Deploy/inspect test workloads | `kubectl version --client`, current-context |

Tool versions must be pinned in the lab/CI image and recorded in the report. Never fetch binaries from unknown mirrors or use floating action versions in production; pin GitHub Actions to reviewed full commit SHAs per organizational supply-chain policy.

### 9.3. Runners and Registry

The sample lab workflow uses an illustrative runner label `[self-hosted, ephemeral, devsecops-lab]`. Real runners must be platform-managed, ephemeral/clean per job, hold zero production credentials, and carry verified Docker Buildx, Cosign, Syft, Trivy, and GH CLI versions.

If using GitHub-hosted or other runners, update labels per policy and ensure tool installations come from trusted sources. GHCR image names must follow organizational package naming conventions; examples below use lowercase repository paths.

### 9.4. Never Use Real Assets

- Never build/push images of production services in this exercise.
- Never use production signing keys, deploy keys, cloud tokens, or long-lived registry credentials.
- Never embed `.env`, kubeconfig, SSH keys, certificates, or customer data into build contexts.
- Never enable `pull_request_target` to build untrusted code with package/OIDC permissions.
- Never let fork workflows sign or push artifacts.
- Never deploy an image unless digest/signature/provenance verifications all PASS.
- If GitHub OIDC/attestation permissions are unavailable, mark those steps `NOT_RUN`; never weaken policies or create ad-hoc real keys to bypass them.

## 10. Creating Minimal Source Fixtures

Create a new lab repository or authorized lab folder. Source serves only a static page, calls no external APIs, and holds no credentials.

### 10.1. `index.html`

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>DevSecOps Image Signing Lab</title>
</head>
<body>
  <h1>GOVERNANCE_SIGNING_LAB_READY</h1>
  <p>Static synthetic content. No customer data or credentials.</p>
</body>
</html>
```

### 10.2. `Dockerfile`

```dockerfile
# BASE_IMAGE must be an approved immutable reference:
# python:<version>-slim@sha256:<verified-digest>
ARG BASE_IMAGE
FROM ${BASE_IMAGE}

WORKDIR /app
COPY --chown=10001:10001 index.html /app/index.html

USER 10001:10001
EXPOSE 8080

CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/app"]
```

Builds must supply a real `BASE_IMAGE` digest approved by platform/Security. If `ARG` is empty or tag-only, the build/release gate must fail. Never replace placeholders with fabricated digests.

### 10.3. `.dockerignore`

```text
.git
.github
.env
.env.*
*.pem
*.key
*.p12
*.pfx
kubeconfig
**/kubeconfig
secrets/
evidence/
*.tfstate
*.tfstate.*
```

Review the build context before building: ignore files reduce the risk of pulling credentials into the context yet **do not replace secret scanning**. Never store real keys inside the repository directory—even in ignored files—if there is any risk of committing or backing them up.

### 10.4. Reviewing Source Before Committing

```bash
git status --short
git diff --check
git diff
git rev-parse HEAD
```

If uncommitted, commit per lab repository workflow; record the real source revision. The commit SHA must appear in provenance and the report. Never commit fake/real secrets/credentials as examples.

## 11. Building and Pushing the Candidate Image by Digest

### 11.1. Selecting an Approved Base Image Digest

From an approved registry, obtain a base image reference shaped like `python:<version>-slim@sha256:<64-hex-digest>`. Placeholders must be replaced with a verified real digest; never use mutable tags as release base images. If using a multi-platform index, pin the index digest and record platform in the build invocation.

### 11.2. Local Build for Smoke Testing (Optional)

```bash
export BASE_IMAGE='python:<approved-version>-slim@sha256:<verified-digest>'
export LOCAL_IMAGE='orders-signing-lab:local-test'

docker build --build-arg BASE_IMAGE="$BASE_IMAGE" --tag "$LOCAL_IMAGE" .
docker image inspect "$LOCAL_IMAGE" --format '{{.Id}} {{json .RepoDigests}}'
```

If no approved digest is available, record `NOT_RUN`. Never omit `ARG` and let Docker pull `latest`. Local image IDs do not substitute for registry artifact digests.

### 11.3. Low-Privilege Process Smoke Test

```bash
docker run --rm --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only --pids-limit 32 --memory 128m --cpus 0.5 \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  "$LOCAL_IMAGE" \
  python -c 'import os; print("UID", os.getuid())'
```

**Expected:** UID 10001 and exit code 0. This is a runtime smoke test and does not verify signature/provenance.

## 12. Configuring GitHub Actions OIDC with Least Privilege

Place the release workflow at `.github/workflows/sign-image.yml` in the lab repository. Protect the `main` branch, review workflow changes, and restrict events authorized to sign.

Required permissions in the release job:

- `contents: read` to check out source.
- `packages: write` to push image/signature/attestation to GHCR.
- `id-token: write` to obtain an OIDC token for Sigstore.
- `attestations: write` to generate GitHub build provenance.

Do not grant `contents: write`, `administration: write`, or production cluster permissions unnecessarily. Never use `pull_request_target` to build fork code with push/OIDC permissions. For PR checks, use an isolated read-only job that neither signs nor pushes.

### 12.1. Protected Release Conditions

1. Branch `main` enforces branch protection/ruleset and required reviews.
2. Workflow files are protected by CODEOWNERS/security reviewers.
3. Only commits passing CI checks are merged; never sign arbitrary branches.
4. GitHub Actions environments require reviewers/deployment branch restrictions where applicable.
5. Runners are ephemeral/clean between jobs, retaining no tokens/artifacts from prior runs.
6. Dedicated GHCR package for the lab; package write granted solely to reviewed workflows/repositories.
7. Untrusted workflows cannot edit permissions to self-grant OIDC.

## 13. Integrated Workflow: Build → Scan → SBOM → Sign → Attest

The template below uses a self-managed runner with Docker Buildx, Syft, Trivy, Cosign, and GH CLI pre-installed/pinned by the platform. Action tags are illustrative only; production must pin every action to a reviewed full commit SHA.

```yaml
name: sign-and-attest-lab-image

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  publish-candidate:
    runs-on: [self-hosted, ephemeral, devsecops-lab]
    permissions:
      contents: read
      packages: write
      id-token: write
      attestations: write
    env:
      IMAGE: ghcr.io/${{ github.repository }}
      EXPECTED_IDENTITY: https://github.com/${{ github.repository }}/.github/workflows/sign-image.yml@refs/heads/main
      OIDC_ISSUER: https://token.actions.githubusercontent.com

    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Check tools and pinned base
        shell: bash
        run: |
          set -euo pipefail
          docker buildx version
          syft version
          trivy --version
          cosign version
          gh version
          test -n "${{ vars.APPROVED_BASE_IMAGE }}"
          case "${{ vars.APPROVED_BASE_IMAGE }}" in
            *@sha256:*) ;;
            *) echo "BASE_IMAGE must be pinned by digest"; exit 1 ;;
          esac

      - uses: docker/setup-buildx-action@v3

      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push candidate
        id: build
        uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ${{ env.IMAGE }}:${{ github.sha }}
          build-args: |
            BASE_IMAGE=${{ vars.APPROVED_BASE_IMAGE }}
          provenance: mode=max
          sbom: true

      - name: Scan exact digest
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          test -n "$DIGEST"
          trivy image --scanners vuln --severity HIGH,CRITICAL \
            --exit-code 1 "$IMAGE@$DIGEST"

      - name: Generate SBOM for exact digest
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          syft "$IMAGE@$DIGEST" -o cyclonedx-json=sbom.cdx.json
          test -s sbom.cdx.json

      - uses: actions/upload-artifact@v4
        with:
          name: image-sbom-${{ github.sha }}
          path: sbom.cdx.json
          if-no-files-found: error
          retention-days: 14

      - uses: sigstore/cosign-installer@v3

      - name: Sign immutable digest with OIDC
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          cosign sign --yes "$IMAGE@$DIGEST"

      - uses: actions/attest-build-provenance@v2
        with:
          subject-name: ${{ env.IMAGE }}
          subject-digest: ${{ steps.build.outputs.digest }}
          push-to-registry: true

      - name: Verify signer identity and issuer
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          cosign verify \
            --certificate-identity "$EXPECTED_IDENTITY" \
            --certificate-oidc-issuer "$OIDC_ISSUER" \
            "$IMAGE@$DIGEST"

      - name: Verify build provenance
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        shell: bash
        run: |
          set -euo pipefail
          gh attestation verify "oci://$IMAGE@$DIGEST" \
            --repo "$GITHUB_REPOSITORY" \
            --predicate-type "https://slsa.dev/provenance/v1"
```

**Before using the template:**

- GitHub repository variable `APPROVED_BASE_IMAGE` must be a digest-pinned, approved base image reference pullable by the runner.
- `IMAGE` must be a valid GHCR package path per naming policy (typically lowercase); verify package permissions.
- The runner must carry approved Syft, Trivy, Cosign, GH CLI, and Docker Buildx versions. The Cosign installer step installs Cosign only.
- The workflow runs only on `push main`; review any additional triggers if added.
- Build pushes a candidate before scanning; the candidate is not yet production. Promotion occurs only after all gates pass.
- Trivy `--exit-code 1` fails the job when findings match the chosen severities; thresholds/exceptions are set by organizational policy.
- Buildx `provenance: mode=max`/`sbom: true` attaches BuildKit metadata/attestations; the GitHub attestation step produces provenance signed with GitHub Actions identity. These are distinct pieces of evidence; inspect each type's subject/schema.
- Cosign keyless signs the digest via OIDC. No private key is needed in the repository.
- Action tags in the example are not production pins; replace them with reviewed full commit SHAs.

## 14. Reading Build Outputs and Recording the Single Digest

The build action outputs `steps.build.outputs.digest`. The `DIGEST` variable must be non-empty and shaped `sha256:...`. Record image repository, digest, commit SHA/ref, workflow path/run ID, base image digest, non-sensitive platform/build args, SBOM hash, Trivy version/database timestamp, Cosign verification, and provenance verification.

Do not retrieve digests by looking at tags in the UI and retyping them. Use verified build outputs or registry inspection.

### 14.1. Why Scan After Pushing the Candidate?

You must scan the **exact bytes** that will be signed/promoted. Scanning locally and then rebuilding/pushing again can produce a different digest; that scan report would not apply to the released artifact. Even with deterministic builds, still reconcile the digest.

## 15. Generating Independent SBOM and Vulnerability Reports

Using the captured real digest, on a learner machine with read-only access to the lab package or an authenticated runner:

```bash
export IMAGE='ghcr.io/OWNER/REPOSITORY'
export DIGEST='sha256:<real-digest-from-build-output>'

syft "$IMAGE@$DIGEST" -o cyclonedx-json=sbom.cdx.json

trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  "$IMAGE@$DIGEST"
```

Replace the `DIGEST` placeholder with the real digest; never run commands with fake strings. If the package is private, use a short-lived read-only token through an approved login mechanism; never embed tokens in shell history/artifacts.

### 15.1. Expected Output and Interpretation

- Syft produces a non-empty CycloneDX JSON file containing package/component inventory and image metadata.
- Trivy displays scan target by digest, database/version, and findings by severity.
- Exit code 0 means no findings were detected under the current threshold/scanner/config; it **does not** prove zero vulnerabilities exist.
- Exit code 1 on HIGH/CRITICAL is a gate failure per lab policy; inspect the finding, fixed version, exploitability/context, and open remediation.
- An unavailable/stale scanner DB or image pull failure is **INCONCLUSIVE**—never convert it to PASS.
- The SBOM output must be hashed/stored alongside the digest and scanner version; never attach another tag's SBOM to the image under verification.

### 15.2. Never Silently Ignore Findings

A vulnerability exception requires an owner, CVE/advisory, affected package/version, exploitability assessment, compensating controls, approver, expiry, and retest. `--ignore-unfixed` or ignore files alter scan results; if used, document the policy/rationale—never quietly add exceptions just to make a pipeline green.

## 16. Signing the Image Digest with Keyless Cosign

The workflow in Section 13 runs:

```bash
cosign sign --yes "$IMAGE@$DIGEST"
```

With OIDC properly granted, Cosign executes the keyless flow:

1. CI retrieves an OIDC identity token from GitHub Actions.
2. Sigstore Fulcio validates the issuer/token claims and issues a short-lived certificate.
3. Cosign uses the ephemeral certificate/key to sign the image digest.
4. The signature bundle is stored via registry/referrers and the transparency log per Cosign/Sigstore config.
5. The ephemeral private key is never persisted as a long-lived repository secret.

**Expected:** The command exits 0, and logs confirm the signature was uploaded/recorded. Record the signed image digest and certificate identity. Never copy token/certificate private material into tickets.

### 16.1. What Can Cause Keyless Signing to Fail?

- The job lacks `id-token: write`.
- The workflow runs from an event/branch disallowed by OIDC trust policy.
- Fulcio/Rekor or the registry is unreachable from the runner.
- The registry token lacks permission to write signatures/referrers.
- Certificate identity mismatches the expected workflow/ref.
- Runner clock, proxy, or TLS trust is misconfigured.

**Do not fix this by granting `id-token: write` to every job.** Restrict permissions to the reviewed release job and isolate it from untrusted pull request builds.

## 17. Verifying Signatures: Identity and Issuer Must Both Match

On a verifier equipped with Cosign and registry read access:

```bash
export IMAGE='ghcr.io/OWNER/REPOSITORY'
export DIGEST='sha256:<real-digest-from-build-output>'
export EXPECTED_IDENTITY='https://github.com/OWNER/REPOSITORY/.github/workflows/sign-image.yml@refs/heads/main'
export OIDC_ISSUER='https://token.actions.githubusercontent.com'

cosign verify \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  "$IMAGE@$DIGEST"
```

Replace `OWNER/REPOSITORY`, workflow path/ref, and digest with real approved values. Identity must reflect the actual workflow that signed the image. Never copy a broad identity from outputs and accept any workflow across the entire organization.

### 17.1. Expected Result

When valid:

- Cosign locates the signature bound to the digest.
- The certificate chain/issuer verifies against Sigstore trust roots.
- Certificate identity matches the supplied identity policy exactly.
- The digest inside the signed payload matches the checked image reference.
- The command exits 0 and returns verified signature/certificate details.

When invalid:

- No signature or invalid signature: verification fails.
- Different digest: an old digest's signature does not verify a new artifact.
- Different issuer: the certificate does not belong to a trusted OIDC issuer.
- Different identity: the signer is not an authorized workflow/repository/ref.
- Registry unreachable or missing credentials: result is **INCONCLUSIVE**, not a conclusion that the signature is invalid.

### 17.2. Never Use Overly Broad Identity Regexes

If workflow identity changes due to reusable workflows, release tags, or environment subjects, inspect the real certificate and define an explicit allowlist. Never use `--certificate-identity-regexp '.*'`, omit `--certificate-oidc-issuer`, or verify by digest alone.

## 18. Verifying GitHub Build Provenance Attestations

Image signatures confirm who signed the digest. Attestations must be checked separately to verify **source repository, commit, builder/workflow, and subject**.

For GitHub artifact attestations created by `actions/attest-build-provenance`, use a GitHub CLI version supporting OCI artifacts:

```bash
gh auth status

gh attestation verify \
  "oci://$IMAGE@$DIGEST" \
  --repo "OWNER/REPOSITORY" \
  --predicate-type "https://slsa.dev/provenance/v1"
```

**Expected:** GH CLI locates the attestation for the OCI subject and verifies signature/issuer/trust against GitHub's attestation service. The result must point to the approved repository; if no attestation is found, or digest/repo scope is wrong, verification does not PASS.

### 18.1. Read the Predicate, Not Just the "Verified" Line

Cross-check at minimum:

| Field | Value to Verify |
| --- | --- |
| Subject name | Exact GHCR repository/package |
| Subject digest | Exact match to verified digest |
| Source repository | Authorized release repository |
| Source revision | Reviewed commit SHA |
| Builder/workflow | Trusted workflow file and builder identity |
| Ref/event | Branch/tag/environment matching release policy |
| Materials | Base image digest and appropriate inputs |
| Predicate type | Provenance schema accepted by policy |
| Attestation signer | Trusted issuer/identity, not merely any signature |

Depending on GitHub CLI version and attestation schema, summary displays may vary. If summary output cannot confirm source revision or workflow identity, download/read the attestation bundle using organization-approved tools and inspect exact predicate fields. **Never infer source commits from image tags.**

### 18.2. Distinguishing BuildKit Provenance from GitHub Attestations

Buildx `provenance: mode=max` can attach BuildKit provenance metadata to the image index/attestations. `actions/attest-build-provenance` creates a GitHub artifact attestation signed by the GitHub Actions identity. Both can complement each other, yet their schemas, signers, and storage differ; clearly specify which verifier checks which type. Never treat a single "provenance exists" line as proof for everything.

## 19. Trust Decision: Valid Signing Alone Is Insufficient for Promotion

A promotion gate must answer simultaneously:

- Does the digest match the built and scanned candidate artifact?
- Did the scan use current scanner/database, pass policy thresholds, and have approved exceptions?
- Is the SBOM bound to the exact digest and stored?
- Is the Cosign signature valid with identity/issuer matching the allowlist?
- Does the GitHub provenance subject digest match that digest?
- Do source repo/commit/ref/workflow/builder match trust policy?
- Are base images and materials pinned/approved?
- Were registry/package permissions unchanged and the artifact unreplaced?
- Does environment promotion have proper approval?
- Will deployment reference the digest rather than reverting to a mutable tag?

If any critical question is UNKNOWN, the status cannot be PASS. Per risk policy, use FAIL (confirmed violation) or INCONCLUSIVE/BLOCKED (missing data/permissions).

Having the workflow self-verify right after signing is a pipeline smoke test; it does not replace an independent verifier at the consumer/deployment gate. Deployment pipelines must independently re-verify digest, identity, issuer, and provenance against the target environment's trust policy so a compromised release workflow cannot self-certify its own artifacts as trustworthy.

## 20. Negative Test: Wrong Signer Identity Must Be Rejected

**Objective:** Prove the verifier rejects the same digest when the certificate identity mismatches the allowlist. Do not change the image, registry, or trust root.

```bash
export WRONG_IDENTITY='https://github.com/OTHER/UNTRUSTED/.github/workflows/release.yml@refs/heads/main'

if cosign verify \
  --certificate-identity "$WRONG_IDENTITY" \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  "$IMAGE@$DIGEST"; then
  echo "UNEXPECTED_ACCEPT_WRONG_IDENTITY"
  exit 1
else
  echo "EXPECTED_REJECTION_WRONG_IDENTITY"
fi
```

**Oracle:** The exact registry/digest and network remain healthy; Cosign rejects due to certificate identity mismatch. If it fails due to unreachable registry, timeout, issuer endpoint error, or missing credentials, the result is INCONCLUSIVE, not PASS. Never loosen the identity regex to turn a negative test green.

## 21. Negative Test: Provenance from Another Repository Must Be Rejected

Using the same lab digest, require an attestation belonging to a different repository:

```bash
gh attestation verify \
  "oci://$IMAGE@$DIGEST" \
  --repo "OTHER/UNTRUSTED-REPOSITORY" \
  --predicate-type "https://slsa.dev/provenance/v1"
```

**Expected:** Verification rejects attestations from repositories outside the allowlist. If GH CLI reports attestation not found or read permission error, classify the reason; count PASS only when evidence demonstrates the intended repository/signer/source policy mismatch.

### 21.1. Negative Test: Different Image Digest

Create a second candidate in the **lab repository**, edit one line of static content, build/push to receive a new digest, and **neither sign nor attest it**. When verifying the new digest against the signed digest's policy, verification must reject for lacking a valid signature/provenance. Do not overwrite the old release tag and never push to production packages.

If lacking permission to push a second candidate, do not fabricate an image or use random digests; mark this test `NOT_RUN` and preserve the trust boundary.

## 22. Distinguishing PASS, FAIL, and INCONCLUSIVE

| Situation | Verdict |
| --- | --- |
| Exact digest, valid signature, exact-match identity and issuer | PASS for signature identity |
| Valid signature, but identity differs from allowlist | FAIL for signer trust |
| Digest lacks signature | FAIL for signed-image requirement |
| Provenance subject digest matches and source/builder/ref match | PASS for provenance policy |
| Provenance source repository or workflow wrong | FAIL for provenance trust |
| Attestation missing or subject digest differs | FAIL if absence/mismatch confirmed |
| Registry/issuer unreachable | INCONCLUSIVE |
| GH CLI lacks read permission for attestation | INCONCLUSIVE |
| Green scan only, no signature | FAIL for signed-image requirement |
| Signed, yet missing policy-required scan/SBOM | Not eligible for promotion |
| Lacking OIDC/attestation capability | NOT_RUN/BLOCKED, do not fabricate trust |

**PASS is per control.** Signature may PASS while vulnerability gate FAILS; never merge into "image secure." Promotion PASSes only when all mandatory controls pass or hold valid, time-bound, properly authorized exceptions.

## 23. Deploying to Kubernetes by Verified Digest

**Proceed only when** scan/SBOM policy, Cosign identity verification, and provenance verification all PASS. If any step is NOT_RUN/INCONCLUSIVE, halt promotion. The lab cluster must be a dedicated test cluster or newly authorized namespace.

### 23.1. Cluster and Namespace Preflight

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl get nodes -L kubernetes.io/os
```

If the context is production or an unapproved shared cluster, **stop immediately**. Create a dedicated lab namespace:

```bash
kubectl create namespace signing-lab

kubectl label namespace signing-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace signing-lab --show-labels
```

If the namespace already exists, do not overwrite labels or resources; pick another namespace and update manifests. Production should pin PSS version to the cluster release rather than using `latest` arbitrarily.

### 23.2. Deployment Referencing Digest Only

Create `signed-image-deployment.yaml` on the learner machine, replacing `OWNER/REPOSITORY` and digest with real verified values:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: signed-image-lab
  namespace: signing-lab
  labels:
    app.kubernetes.io/name: signed-image-lab
    app.kubernetes.io/part-of: devsecops-integrated-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: signed-image-lab
  template:
    metadata:
      labels:
        app.kubernetes.io/name: signed-image-lab
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: ghcr.io/OWNER/REPOSITORY@sha256:REPLACE_WITH_VERIFIED_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /index.html
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Do not apply if the `REPLACE_WITH_VERIFIED_DIGEST` placeholder remains. Do not add Service/Ingress/NodePort/LoadBalancer for this lab; `port-forward` via `localhost` suffices. Private packages need an `imagePullSecret` or pull workload identity provisioned per registry workflow, without putting pull tokens into manifests or repositories.

### 23.3. Applying and Checking Rollout

```bash
kubectl apply --dry-run=server -f signed-image-deployment.yaml
kubectl apply -f signed-image-deployment.yaml

kubectl -n signing-lab rollout status \
  deployment/signed-image-lab --timeout=180s

kubectl -n signing-lab get deployment signed-image-lab -o wide
kubectl -n signing-lab get pods \
  -l app.kubernetes.io/name=signed-image-lab -o wide
```

**Expected:** API accepts the Restricted PodSpec, and Deployment creates one Ready Pod. If image pull/auth/architecture/quota/admission errors occur, check Events and record the cause; never disable PSS or drop the digest to force it to run.

### 23.4. HTTP Check via Loopback Only

```bash
kubectl -n signing-lab port-forward \
  --address 127.0.0.1 \
  deployment/signed-image-lab 8080:8080
```

In a second terminal on the learner machine:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:8080/index.html
```

**Expected:** Page returns the marker `GOVERNANCE_SIGNING_LAB_READY`. Stop `port-forward` with Ctrl+C after checking. Never bind `0.0.0.0` or expose a public service.

## 24. Reconciling Actual Runtime `imageID` with the Signed Digest

Retrieve the image reference from the Deployment and the `imageID` reported by CRI:

```bash
kubectl -n signing-lab get deployment signed-image-lab \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'

kubectl -n signing-lab get pods \
  -l app.kubernetes.io/name=signed-image-lab \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.status.containerStatuses[0].containerID}{"\t"}{.status.containerStatuses[0].imageID}{"\n"}{end}'
```

Record:

- Deployment desired image reference must include `@sha256:...`.
- Pod UID and `containerID` identify the observed instance.
- `status.containerStatuses[].imageID` is the runtime image identity/reference returned by CRI.
- A multi-platform image index can resolve to a platform-specific manifest digest per node platform; reconcile index→platform manifest mapping rather than claiming drift solely because two digest tiers differ.
- If Pod status lacks `imageID`, the Pod has not pulled/started yet or runtime reports a different format; check Events/status first.

**Never use Pod name or tag as sole evidence.** Connect desired digest, registry artifact, provenance/signature, and actual `imageID` at the same point in time.

## 25. Admission Verification in Production: Verify Before Pods Run

The manual lab verifies with Cosign/GH CLI prior to apply. Production needs automated enforcement at the admission/promotion layer so users cannot bypass verification commands.

Architectural options:

- Admission controller/policy engine capable of verifying OCI signatures/attestations, such as Kyverno `verifyImages` or Sigstore Policy Controller.
- Policy requires digest-pinned image references, rejecting tag-only refs.
- Attestor policy pins issuer, certificate identity/workflow, source repo, provenance predicate type, and subject digest.
- Policy checks SBOM/vulnerability gates per organizational standards, where integrated.
- Default-deny for unsigned/unknown-signer/untrusted-provenance artifacts; exceptions require scope, approver, and expiry.
- Audit/deny events routed to control owners and workload owners.
- Negative admission tests prove unsigned images, wrong signers, or wrong provenance are blocked for the right reason.

**Never deploy sample policies directly onto a production cluster.** Admission rules can impact every workload; use staging, policy dry-run/audit mode, exception inventories, owners, and rollback plans. An admission controller verifying signatures without checking source/workflow identity can still trust the wrong signer.

## 26. Layered Troubleshooting

| Symptom | Possible Cause | Inspection/Remediation |
| --- | --- | --- |
| Build cannot find `BASE_IMAGE` | GitHub variable empty/wrong | Check approved variable, require digest |
| Docker build rejects base digest | Wrong reference or registry access | Verify repository/digest and pull permission |
| Buildx returns no digest | Push failed or action output/config issue | Read action logs; never type digests manually |
| GHCR push denied | `GITHUB_TOKEN`/package permissions | Check `packages:write`, package visibility/link |
| Trivy fails to download DB | Runner network/proxy/mirror | Use approved DB mirror, record INCONCLUSIVE |
| Trivy exit 1 | Finding exceeded severity gate | Review CVE, patch/rebuild or exception |
| Syft cannot pull private image | Missing registry auth | Provide short-lived read-only token for scanner |
| Cosign has no OIDC token | Missing `id-token:write` or unsupported event | Fix job scope/event per policy |
| Fulcio/Rekor timeout | Network/TLS/proxy/availability | Check endpoints and runner clock; never bypass trust |
| Cosign finds no signature | Wrong digest/registry ref or push incomplete | Use exact build output digest |
| Cosign identity mismatch | Workflow path/ref/issuer differs from allowlist | Inspect certificate subject; update trust policy via review |
| GH attestation verify not found | Attestation not pushed, wrong OCI ref, or read permissions | Check `subject-name`/digest, registry/CLI auth |
| Provenance subject mismatch | Attestation bound to different digest | Fail promotion; rebuild/attest exact digest |
| Unexpected source commit | Workflow ran on different commit/ref | Check predicate source revision and trigger |
| K8s `ImagePullBackOff` | Private package/credentials/architecture | Events, pull identity, image platform |
| PSS denies valid Pod | Missing `securityContext`/OS policy mismatch | Read exact denied field; never disable Restricted |
| Pod Ready yet digest differs | Multi-platform manifest/runtime format or wrong image | Reconcile index/platform manifest and actual `imageID` |
| Port-forward returns no HTTP | Pod not Ready, wrong port/path | Pod logs/readiness and container port |
| Signed yet scan failed | Controls are independent | Do not promote; resolve vulnerability gate |

### 26.1. Classifying Results Before Fixing

- **FAIL:** Evidence shows a policy violation (wrong signer, wrong subject, CVE gate fail, missing signature).
- **INCONCLUSIVE:** Registry/issuer/tool unavailable, missing read-only credentials, or insufficient logs to attribute cause.
- **NOT_RUN:** Lacking compatible runner/cluster/permissions/tool version.
- **PASS:** Matches oracle with digest/identity/source/scope evidence.

Never turn INCONCLUSIVE into PASS by disabling checks. Never turn FAIL into PASS by altering expected identity to match an unfamiliar signer without trust policy approval.

## 27. Release Evidence Package

A reproducible report must store at least:

| Evidence | Fields to Record | Purpose |
| --- | --- | --- |
| Source | Repository, commit SHA, branch/ref, review/change ID | Trace code |
| Workflow | Path, workflow run ID, runner identity, trigger | Trace builder |
| Build | Buildx version, platform, base digest, materials | Reproduce build context |
| Image | Registry/repository, reference tag, manifest/index digest | Artifact identity |
| SBOM | File format/version, digest subject, SHA-256 | Package inventory |
| Scan | Trivy version, DB timestamp, severity policy, findings/exceptions | Risk gate |
| Signature | Cosign version, certificate identity, OIDC issuer, transparency evidence reference | Publisher trust |
| Provenance | Predicate type, subject digest, source repo/revision, builder/workflow | Build origin |
| Verification | Verifier version, command/policy version, exit status, UTC timestamp | Proof of checks |
| Deployment | Cluster ID, namespace, controller UID, Pod UID, containerID, actual `imageID` | Runtime mapping |
| Approval | Promotion approver, environment, exception IDs/expiry | Governance |
| Cleanup | Candidate retention, temporary runner/resources removed | Lab closure |

Never store OIDC tokens, registry passwords, private keys, or full environment dumps. Raw JSON/attestations can contain sensitive repository metadata; store in access-controlled storage and share only redacted copies.

### 27.1. Hashing the Evidence Package

```bash
umask 077
EVIDENCE_DIR="$HOME/signing-lab-evidence"
mkdir -p "$EVIDENCE_DIR"
chmod 700 "$EVIDENCE_DIR"

sha256sum sbom.cdx.json > "$EVIDENCE_DIR/sbom.sha256"
date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$EVIDENCE_DIR/collected-utc.txt"
```

Include redacted verification outputs, digest, and run ID in the report per process. Hashing proves bytes have not changed since checksum generation, not the file's origin or collector's authority.

## 28. Handling a Compromised Signing Identity or Build Workflow

If a workflow identity, runner, or signing path is found compromised:

1. Halt promotion and block the affected build workflow under incident authority.
2. Preserve digests, signature bundles, transparency log entries, provenance, workflow run logs, and registry audits.
3. Determine the affected timeframe/keyless identity/repository/ref/workflow; locate all digests signed within that window.
4. Revoke or remove the trust identity from allowlists/admission policies; never merely delete tags.
5. Verify source repository, branch protection, action dependencies, runner images, and reusable workflows.
6. Rebuild from reviewed source on a clean builder, publish a new digest, and sign with the restored identity.
7. Check all workloads running digests in the compromise scope; roll out the new digest per incident plan.
8. Monitor registry, CI, and runtime telemetry; watch for reuse attempts of old artifacts/identities.
9. Record exceptions and residual risks with approvers/expiries; never treat "key rotated" as complete while old artifacts remain deployed.
10. Add regression tests ensuring policy rejects the revoked signer/workflow identity.

**Keyless does not mean uncompromisable.** An attacker hijacking a workflow or branch can obtain valid OIDC tokens inside the job context. Protected source, minimal permissions, ephemeral runners, and exact identity policies are all essential parts of the trust chain.

## 29. Retention, Revocation, and Trust Policy Changes

- Retain signatures/provenance/SBOMs aligned with image lifecycle and audit retention.
- Never delete transparency evidence just because an image tag was deleted; the digest/attestation may still be referenced elsewhere.
- When changing workflow paths/refs, update trust policies via change review and verify negative tests.
- When changing GitHub organizations/repositories or CI providers, plan trust-root/identity transitions with a short controlled overlap.
- Never accept old and new identities concurrently indefinitely.
- When revoking a signer, define policy for previously signed images: re-sign, quarantine, or deny based on compromise severity.
- Coordinate registry retention with signature/attestation retention; garbage collection must not accidentally purge evidence needed for verification.
- Record trust policy versions and effective dates to explain why an artifact was once allowed but is no longer accepted.

## 30. End-to-End Matrix: Expected Output per Gate

| Gate | Input | Expectation | PASS Evidence |
| --- | --- | --- | --- |
| G0 Source | Reviewed commit | Commit on protected repo/branch | Commit SHA + approval |
| G1 Build | Pinned base digest | Build/push candidate succeeds | Build run + digest |
| G2 Scan | Exact image digest | Trivy passes threshold | Scan output/version/database |
| G3 SBOM | Exact image digest | Syft creates non-empty CycloneDX | SBOM file + hash |
| G4 Sign | Exact digest + OIDC | Cosign sign exits 0 | Signature reference |
| G5 Identity | Digest + expected identity/issuer | Cosign verify exits 0 | Certificate identity/issuer |
| G6 Provenance | OCI digest + repo scope | GH attestation verify exits 0 | Subject/source/builder fields |
| G7 Promotion | All prior gates | Approver authorizes promotion | Approval/change ID |
| G8 Deploy | Digest, PSS manifest | Pod Ready in lab cluster | Desired ref + Pod UID |
| G9 Runtime | Pod status | Actual `imageID` reconciles | `ContainerID`/`imageID` |
| G10 Cleanup | Lab inventory | Runner/temp resources removed | Cleanup report |

One PASS gate cannot "compensate" for another FAIL gate. For example, Trivy scan PASS cannot offset signature identity FAIL; provenance PASS cannot offset a Pod running a different image digest.

## 31. Negative Test Suite to Maintain in CI

| Test ID | Test Variation | Expected Outcome |
| --- | --- | --- |
| SIGN-N-01 | Verify digest with wrong certificate identity | Cosign denies |
| SIGN-N-02 | Verify with wrong OIDC issuer | Cosign denies |
| SIGN-N-03 | Verify unsigned candidate digest | No valid signature |
| PROV-N-01 | Verify provenance from another repository | GH attestation policy denies |
| PROV-N-02 | Subject digest differs from image digest | Reject subject mismatch |
| PROV-N-03 | Source revision outside approved ref | Reject per provenance policy |
| BUILD-N-01 | Base image uses mutable tag only | Build/release gate fails |
| BUILD-N-02 | Fork/untrusted PR workflow attempts push/sign | Permissions/policy denies |
| SCAN-N-01 | Finding exceeds severity threshold | Pipeline fails |
| DEPLOY-N-01 | Manifest uses tag instead of digest | Admission/CI policy denies |
| DEPLOY-N-02 | Image lacks signature/provenance | Admission denies where control deployed |
| DEPLOY-N-03 | Actual `imageID` mismatches expected mapping | Drift alert/reconciliation |

Negative tests must confirm the **right reason**. If testing a wrong signer while the registry is unreachable, the test does not prove signer policy works. If testing a wrong source while GH CLI lacks read permission for attestations, the result is INCONCLUSIVE.

## 32. Promotion Gate in Practice

Promotion criteria can be modeled as:

```text
PROMOTE =
  source_is_approved
  AND builder_identity_is_trusted
  AND base_image_is_pinned
  AND scan_policy_passed
  AND sbom_is_bound_to_digest
  AND signature_valid_for_digest
  AND signer_identity_and_issuer_match
  AND provenance_subject_matches_digest
  AND provenance_source_and_builder_match
  AND approval_is_valid
```

If a condition does not apply, it needs a documented rationale accepted by the policy owner; never bypass conditions via environment variables or uncontrolled workflow inputs. CI should fail closed for production promotion whenever identity/provenance cannot be verified.

## 33. Extension Exercises

1. **Reviewed source change:** Modify the HTML marker, make a new commit, build a new digest, and prove the old digest remains unchanged.
2. **Wrong signer:** Supply a wrong identity to `cosign verify`, save the error, and classify FAIL with the exact cause.
3. **Wrong source:** Check provenance of another repository and confirm policy blocks promotion.
4. **Wrong subject:** Build an unsigned candidate in the lab package and confirm verification rejects it.
5. **Base image drift:** Switch to another approved base digest, rebuild, and compare SBOM/findings/digest.
6. **Runtime mapping:** Deploy the verified digest, record Pod UID/`containerID`/`imageID`, then deploy a new release and observe the new UID.
7. **Trust policy review:** Describe the impact if the identity allowlist uses an overly broad regex; propose an exact policy.
8. **Incident drill:** Assume the signing workflow was hijacked; list digests/Pods requiring review and assign responsible owners.

Never run exploits or attempt to hijack runners/registries. Exercises use synthetic artifacts and safe negative policy cases.

## 34. End-to-End Runbook for a Single Release

Execute sequentially and store evidence after each gate. If a gate fails, halt promotion and open a remediation ticket; never skip ahead to deploy.

| Step | Action | Expected Output | Decision |
| --- | --- | --- | --- |
| 0. Preflight | Check repository, branch, runner, tool versions, base digest | Context/revision/tool versions identified | BLOCK if source/runner untrusted |
| 1. Source | Review Dockerfile, `.dockerignore`, source, and commit | Reviewed commit SHA | BLOCK if secrets or unreviewed changes exist |
| 2. Build | Buildx build/push candidate | Non-empty OCI digest | BLOCK if base unpinned or pushed to wrong package |
| 3. Scan | Trivy scan exact digest | Findings per threshold and DB timestamp | BLOCK on policy failure |
| 4. SBOM | Syft CycloneDX exact digest | Hashed SBOM file | BLOCK if SBOM missing/wrong subject |
| 5. Sign | Cosign keyless sign digest | Signature reference | BLOCK if OIDC/signing fails |
| 6. Verify identity | Exact certificate identity + issuer | Cosign verify exit 0 | BLOCK on identity/issuer mismatch |
| 7. Attest | GitHub build provenance for digest | Attestation with subject digest | BLOCK if attestation not created |
| 8. Verify provenance | GH CLI verify with repo/predicate scope | Valid signature/provenance | BLOCK if source/builder/subject wrong |
| 9. Approve | Release/risk authority approves candidate | Approval/change ID | BLOCK if approval missing |
| 10. Deploy | Digest-pinned manifest in lab cluster | Pod Ready | BLOCK if admission/pull/rollout fails |
| 11. Runtime compare | Compare desired ref with Pod `imageID` | Matching digest mapping | BLOCK on unexplained mismatch |
| 12. Close | Collect evidence, clean up lab | Report, hashes, resource inventory | CLOSE when retention/owner clear |

### 34.1. Example Release Status

```text
SOURCE_REVIEW: PASS
BUILD_DIGEST: sha256:<observed-digest>
TRIVY_SCAN: PASS
SBOM: PASS
COSIGN_SIGNATURE: PASS
COSIGN_IDENTITY: PASS
OIDC_ISSUER: PASS
GITHUB_PROVENANCE: PASS
PROVENANCE_SUBJECT: PASS
SOURCE_REVISION: PASS
PROMOTION_APPROVAL: PENDING
KUBERNETES_DEPLOYMENT: NOT_RUN
RUNTIME_IMAGEID_MATCH: NOT_RUN
FINAL_DECISION: BLOCKED_PENDING_APPROVAL_AND_RUNTIME_VALIDATION
```

This status is an illustrative example, not output from a real workflow run. Never mark PASS for steps only described in documentation.

## 35. Release Verification Report Template

Use the template below in tickets/release records. Replace placeholders with real results, **never recording tokens or private keys**:

```yaml
release_record:
  release_id: SIGNING-LAB-EXAMPLE
  repository: OWNER/REPOSITORY
  source_commit: REPLACE_WITH_REVIEWED_COMMIT_SHA
  source_ref: refs/heads/main
  workflow_path: .github/workflows/sign-image.yml
  workflow_run_id: REPLACE_WITH_RUN_ID

artifact:
  image: ghcr.io/OWNER/REPOSITORY
  digest: sha256:REPLACE_WITH_BUILD_DIGEST
  platform: linux/amd64
  base_image_digest: sha256:REPLACE_WITH_APPROVED_BASE_DIGEST

sbom:
  format: cyclonedx-json
  file: sbom.cdx.json
  sha256: REPLACE_WITH_FILE_HASH

vulnerability_scan:
  scanner: trivy
  scanner_version: REPLACE_WITH_VERSION
  database_timestamp: REPLACE_WITH_TIMESTAMP
  severity_gate: HIGH,CRITICAL
  result: NOT_RUN

signature:
  tool: cosign
  identity: https://github.com/OWNER/REPOSITORY/.github/workflows/sign-image.yml@refs/heads/main
  oidc_issuer: https://token.actions.githubusercontent.com
  digest_verified: false
  result: NOT_RUN

provenance:
  predicate_type: https://slsa.dev/provenance/v1
  subject_digest_matches: false
  source_repository_verified: false
  source_revision_verified: false
  builder_identity_verified: false
  result: NOT_RUN

deployment:
  cluster_id: LAB_CLUSTER_ID
  namespace: signing-lab
  deployment: signed-image-lab
  pod_uid: NOT_RUN
  container_id: NOT_RUN
  actual_image_id: NOT_RUN

approval:
  approver_role: RELEASE_RISK_AUTHORITY
  change_id: CHANGE_REFERENCE
  decision: PENDING
  approved_at_utc: NOT_SET

verification:
  verifier_version: REPLACE_WITH_VERSION
  policy_revision: REPLACE_WITH_POLICY_REVISION
  collected_at_utc: REPLACE_WITH_TIMESTAMP
  evidence_location: RESTRICTED_EVIDENCE_REFERENCE
  residual_risks: []
```

The template does not certify signatures or provenance. `digest_verified: false` and `NOT_RUN` are initial defaults; replace only with real outputs/evidence. Never place OIDC JWTs, GH tokens, registry passwords, private keys, or raw `.env` files into reports.

## 36. Cleanup and Retention After the Lab

### 36.1. Kubernetes

Delete only resources inside the lab namespace you created, after collecting evidence and confirming with the owner:

```bash
kubectl config current-context
kubectl -n signing-lab get deployments,pods -o wide

kubectl -n signing-lab delete deployment \
  signed-image-lab --ignore-not-found

kubectl -n signing-lab get deployments,pods
```

Only if you created the namespace and no other resources exist inside it:

```bash
# Chỉ thực hiện sau owner check và evidence retention:
# kubectl delete namespace signing-lab
```

Never run `kubectl delete pods --all`, delete shared namespaces, or delete other users' Secrets/volumes.

### 36.2. Docker and Runners

- Stop all local test containers you created.
- Never run `docker system prune` on shared Docker hosts.
- Ephemeral CI runners must be terminated/cleaned by the platform lifecycle; never leave workspaces/caches with tokens or artifacts outside policy.
- Delete temporary files containing raw outputs once evidence is transferred to restricted storage.
- Verify GitHub Actions artifacts/retention and registry package retention per policy; never purge signatures/provenance needed for audits.
- Candidate images may be retained per lab retention for negative tests; assign an owner and expiry.

### 36.3. What Must Be Retained?

Retain release records, digests, SBOMs, scan summaries, signature/provenance verification results, policy versions, approvals, and cleanup statuses per retention schedules. Signatures/provenance may need to outlive release tags; coordinate registry garbage collection with audit retention.

## 37. Lab Completion Checklist

### Source and Build

- [ ] Source commit belongs to a reviewed repository and ref.
- [ ] Workflow file has review/branch protection; triggers grant no permissions to untrusted forks.
- [ ] Base image pinned by verified digest.
- [ ] Build runner is managed, ephemeral/clean, and lacks production credentials.
- [ ] Image digest captured from build output/registry, not typed manually.

### SBOM and Vulnerabilities

- [ ] Trivy scan ran on exact digest; version/database timestamp saved.
- [ ] Severity gate/exceptions predefined with owners.
- [ ] Syft SBOM generated for exact digest, hashed, and retained.
- [ ] Exit code 0 not mistaken for "zero vulnerabilities."

### Signature and Provenance

- [ ] Cosign signs the **digest**, not just a tag.
- [ ] Workflow grants `id-token: write` only to the release job; no long-lived private keys stored.
- [ ] Certificate identity matches allowlisted workflow/repository/ref.
- [ ] OIDC issuer matches approved issuer.
- [ ] GitHub attestation subject digest matches image digest.
- [ ] Source repository, commit SHA, builder/workflow, and materials reviewed.
- [ ] Negative tests for wrong signer/provenance rejected for the right reason.
- [ ] Registry/issuer outage failures never bypassed by loosening trust policies.

### Deployment and Evidence

- [ ] Deployment uses `repository@sha256:...` image reference.
- [ ] Lab namespace enforces PSS Restricted and workload is non-root/least-privilege.
- [ ] Actual Pod UID/`containerID`/`imageID` recorded and reconciled.
- [ ] No public Service/Ingress/NodePort created for the lab.
- [ ] Release report contains no credentials/tokens/private keys.
- [ ] Approvals and exceptions include authority/scope/expiry.
- [ ] Cleanup covers only owned resources; evidence retained per policy.
- [ ] All NOT_RUN/INCONCLUSIVE entries preserved transparently, never changed to PASS.

## 38. Self-Check Questions

1. Why is an image tag insufficient as an artifact identifier in release policies?
2. What does a digest confirm and what does it not confirm?
3. Distinguish image signature, SBOM, vulnerability scan, and build provenance.
4. What does keyless signing use an OIDC token for? What roles do Fulcio and Rekor play?
5. Why must both OIDC issuer and certificate identity be pinned?
6. Is the commit author always the signer or builder identity?
7. If the provenance subject digest differs from the image digest, what is the decision?
8. Why can scanning locally and then rebuilding/pushing detach the scan report from the released artifact?
9. Are Buildx provenance and GitHub artifact attestations identical?
10. Why doesn't a valid signature prove an image has zero CVEs?
11. Why should `id-token: write` be granted only to the reviewed release job?
12. Should a workflow from a fork be allowed to sign images in the sample pipeline?
13. Why should deployments pin digests?
14. Does a Pod `imageID` always share the same format/digest as the image index?
15. Why does a verifier outside the CI environment need to re-verify provenance?
16. When the registry times out, should the verification test be marked PASS or INCONCLUSIVE?
17. If the certificate identity is wrong while the cryptographic signature is mathematically valid, can the image be promoted?
18. If the scan PASSes while provenance FAILS, can the release gate open?
19. When a signing workflow is compromised, why is deleting tags insufficient?
20. Which pieces of evidence must be retained to audit an image months later?

**Guiding Answers:** (1) tags are mutable; (2) identifies content, not publisher; (3) signature = signer/digest, SBOM = component inventory, scan = findings against database, provenance = source/builder/invocation; (4) token proves workflow identity for a short-lived certificate, Fulcio issues certificates, Rekor logs transparency; (5) blocks unauthorized issuers/subjects; (6) no; (7) reject; (8) digest may change; (9) no, schema/signer/storage differ; (10) signer can sign vulnerable code; (11) reduces OIDC abuse; (12) no; (13) eliminates tag ambiguity; (14) no, multi-platform resolution; (15) separates producer and consumer trust; (16) INCONCLUSIVE; (17) no; (18) no; (19) digests/Pods/attestations still exist; (20) digest, signature, identity, provenance, SBOM, scan, workflow/source, approval, and runtime mapping.

## 39. Official References

Consult documentation matching the actual tool/platform versions deployed:

- [Sigstore Cosign documentation](https://docs.sigstore.dev/cosign/) — signing and verifying container images, keyless signing.
- [Sigstore keyless signing overview](https://docs.sigstore.dev/cosign/signing/overview/) — certificate identity and OIDC flow.
- [Sigstore Fulcio](https://docs.sigstore.dev/certificate_authority/overview/) — certificate authority for keyless signing.
- [Sigstore Rekor](https://docs.sigstore.dev/logging/overview/) — transparency log.
- [GitHub: Using artifact attestations](https://docs.github.com/en/actions/security-for-github-actions/using-artifact-attestations) — generating/verifying attestations.
- [GitHub: Secure use reference](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) — permissions, OIDC, runners, and workflow hardening.
- [GitHub CLI attestation commands](https://cli.github.com/manual/gh_attestation_verify) — verifying GitHub artifact attestations.
- [Docker Buildx build reference](https://docs.docker.com/reference/cli/docker/buildx/build/) — provenance/SBOM/build outputs.
- [Syft documentation](https://oss.anchore.com/docs/) — generating SBOMs.
- [Trivy documentation](https://trivy.dev/latest/docs/) — image vulnerability scanning.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, image indexes, digests, and configs.
- [SLSA provenance specification](https://slsa.dev/spec/v1.0/provenance) — build provenance model.
- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) — image references and pull behavior.
- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted.
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollouts and desired state.
- [Kubernetes Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, seccomp, capabilities, and privilege escalation.
- [Kyverno verifyImages](https://kyverno.io/docs/policy-types/cluster-policy/verify-images/) — example admission verification for image signatures/attestations.

**Limitations:** Commands and workflows in this lesson are templates that must be checked against real versions/permissions/registries; action tags are illustrative, and production must pin full commit SHAs. GitHub OIDC identity and attestation outputs depend on triggers/workflows/reusable workflows. Kubernetes `imageID` may represent a platform manifest rather than the index digest. These labs **have not been executed** against live runners/registries/clusters; Content QA and live testing belong to the next stage.

## 40. Key Takeaways

**Image signing establishes trust only when the signature binds to the exact digest and the verifier validates the exact signer identity; provenance is meaningful only when subject digest, source commit, and builder/workflow all satisfy policy.** SBOMs and vulnerability scans provide visibility into components/risks, yet do not replace signatures or provenance. The verification chain must run from reviewed source, trusted builder, pinned base image, candidate digest, scan/SBOM, Cosign keyless identity, and GitHub build attestation through to deployment digest and actual runtime `imageID`. Whenever any piece of evidence is missing or wrong, stop promotion and clearly classify FAIL/INCONCLUSIVE/NOT_RUN. Permit deployment only after all mandatory control gates and approvals pass; afterward preserve evidence, monitor runtime, and maintain a trust revocation process if a workflow/signer is compromised.
