# Scanning, Verifying, and Publishing the Exact Tested Artifact

A CI/CD pipeline often executes reasonable-sounding steps: build image, run tests, scan for vulnerabilities, then push the release. Yet execution order and **which exact object was inspected** determine whether the release can be trusted.

Example of a flawed pipeline:

~~~text
Build :candidate image           → tests PASS
                                 → scan PASS
Rebuild :production image again  → push :latest
Deploy :latest
~~~

Two builds from the **same commit** can yield **two different OCI artifacts**: the base image tag changed, package repositories updated, timestamps/metadata differed, unpinned dependencies changed, build arguments/caches varied, or the registry exporter produced a different manifest. Meanwhile `:latest` can be overwritten between checks and deployment.

**Problem to solve:** *How do you guarantee the image scanned, tested, signed/verified, and published is the exact same artifact that passed checks, rather than merely an image "built from the same source code"?*

Implementation principle:

> **Build once → push candidate → capture OCI digest → test and scan that exact digest → evaluate policy → sign and verify digest → publish release tag pointing solely to approved digest → deploy by that exact digest.**

This lesson belongs to the **CI/CD Integration** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, building on Docker Engine/images, Dockerfiles/BuildKit, registries, Compose, resource limits, and supply-chain security. The focus here is **not merely running one more scanner**, but establishing a **verifiable chain of evidence** linking the built artifact to what runs in production.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **source tests**, **image smoke/integration tests**, **image vulnerability scans**, **signature verification**, and **deployment verification**.
2. Explain why `git commit SHA`, image tags, local image IDs, and OCI manifest/index digests **are not the same identifier**.
3. Build a **single-artifact release pipeline**: one build, multiple checks on the same digest.
4. Push a candidate image with `docker buildx build --push` and capture `containerimage.digest` from `--metadata-file` or CI action outputs.
5. Scan **`registry://image@sha256:...`** with Docker Scout or a digest-capable scanner instead of accidentally scanning a same-tagged local image.
6. Enforce fail-closed policy gates for vulnerabilities, source/build provenance, SBOMs, tests, and signer identities.
7. Test the exact pushed digest via `docker pull` and `docker run` rather than rebuilding a similar test image.
8. Use Cosign to sign and verify image digests against exact OIDC issuers + signer identities or approved public keys.
9. Apply a release tag to the **verified artifact** without rebuilding, then verify the digest after promotion.
10. Recognize when promotion/copying can **change digests or drop signatures/attestations**.
11. Design a properly ordered GitHub Actions pipeline with least-privileged tokens, image metadata, and release auditing.
12. Deploy and roll back by digest with Docker Compose or an orchestrator, verifying actual runtime artifacts post-deploy.
13. Distinguish checking one platform from checking an entire **multi-platform OCI index**.
14. Handle failures in scanners, registries, signers, policies, or manifest digests safely.

**Scope:** Docker Engine and Buildx, OCI registries, Linux containers; illustrated with GitHub Actions/GHCR. The principles apply to GitLab CI, Jenkins, Azure Pipelines, and other CI systems, though syntax/identities/tokens differ.

## 2. Invariant Principle of a Verified Release

~~~mermaid
flowchart LR
    SRC["Source commit + lockfiles"] --> TESTSRC["Unit tests / lint / SAST"]
    TESTSRC --> BUILD["Buildx: build once<br/>SBOM + provenance"]
    BUILD --> CAND["Push candidate to registry<br/>record digest D"]
    CAND --> TESTIMG["Pull and smoke/integration test<br/>image@D"]
    CAND --> SCAN["Scan image@D<br/>vulnerability + policy"]
    CAND --> EVID["Inspect provenance / SBOM<br/>subject = D"]
    TESTIMG --> GATE{"All required gates PASS?"}
    SCAN --> GATE
    EVID --> GATE
    GATE -->|No| REJECT["Reject; do not sign release"]
    GATE -->|Yes| SIGN["Cosign sign image@D"]
    SIGN --> VERIFY["Verify digest D<br/>issuer + workflow identity"]
    VERIFY -->|Pass| TAG["Publish release tag → D<br/>no rebuild"]
    VERIFY -->|Fail| REJECT
    TAG --> CHECK["Verify tag resolves to D"]
    CHECK --> DEPLOY["Deploy image@D<br/>monitor + rollback"]
~~~

**One OCI digest `D` flows end to end.** If any step reads `:candidate`, `:latest`, or `:release` instead of `@sha256:D`, you must explain how it avoids **time-of-check/time-of-use (TOCTOU)**: the artifact checked at time A may no longer be the artifact consumed at time B.

### 2.1. Four Questions Answered with Evidence

| Question | Evidence | Common Mistake |
| --- | --- | --- |
| **Which artifact was built?** | Registry OCI digest `D`, image index/manifest metadata | Using Git SHA in place of artifact digest |
| **Which artifact was tested/scanned?** | Test/scan results bound to `image@D` and platform | Testing `:candidate` then signing a freshly rebuilt `:release` |
| **Who attested to it?** | Signature + trusted issuer/identity or key; builder/source provenance | Accepting any valid signature regardless of signer |
| **Which artifact is deployed?** | Deployment spec `image@D`, runtime image reference/digest | Deploying `:latest` after verifying `@D` |

**"Green CI" alone is insufficient.** Persist links connecting CI run, source commit, builder, digest, test reports, scanner/policy verdict, signature, and deployment record.

### 2.2. Defining "Same Artifact"

Distinguish three interpretations:

1. **Same name/tag**: `team/api:1.2` before and after tests. **Insufficient**, because tags can move.
2. **Same source revision**: same `git commit`. **Insufficient**, because builds are rarely bit-for-bit reproducible.
3. **Same content-addressed OCI artifact**: identical manifest/index digest `sha256:...` per OCI definition. This is the **released artifact's content identity**, paired with verification/signatures and policy.

A SHA-256 hash is not magic: a digest proves neither who built it nor CVE absence. It **pins every step to the exact same object**, while trust comes from cryptographic verification and pipeline policy.

## 3. Tags, Git SHAs, Image IDs, and Digests

Suppose a registry contains:

~~~text
ghcr.io/example-org/example-api:candidate-a17f...  # temporary tag
ghcr.io/example-org/example-api:release-42          # release tag
ghcr.io/example-org/example-api@sha256:...          # digest reference
~~~

`example-org`, tags, and digests are **illustrative**; you have no permission to push there.

### 3.1. Which Identifiers Can Change?

| Type | Meaning | Suitable as Check/Release Lock? |
| --- | --- | --- |
| Git commit SHA | Source code version | Useful for tracing, **does not identify built image** |
| Mutable tag `:latest` | Overwritable reference name | Never rely on as trust anchor |
| Commit-derived tag `:sha-<commit>` | Human-readable lookup tag | Still overwritable unless registry enforces immutable tags |
| Local `docker image inspect .Id` | Usually image configuration digest | Not automatically equal to registry manifest/index digest |
| OCI **manifest digest** | Digest of one platform manifest | Suitable when matching the exact tested/signed artifact |
| OCI **index digest** | Digest of multi-platform index (platform manifests and descriptors) | Usually the release digest for multi-platform/attested builds |
| Signature | Cryptographic assertion binding signer to digest | Trustworthy only after **verifying key/identity/issuer** |
| Attestation | Structured claims on build/SBOM/tests | Must verify source, subject digest, schema, and policy |

**Never truncate digests for verification.** Logs may abbreviate for display, but APIs/policies must enforce full `sha256:` plus 64 hex characters.

### 3.2. An OCI Index Can Contain Attestations

~~~mermaid
flowchart TD
    TAG["candidate-<git-sha>"] --> IDX["OCI index digest D"]
    IDX --> AMD["linux/amd64 manifest digest A"]
    IDX --> ARM["linux/arm64 manifest digest B"]
    IDX --> ATT["BuildKit provenance/SBOM<br/>attestation descriptors"]
    AMD --> AL["amd64 config + filesystem layers"]
    ARM --> RL["arm64 config + filesystem layers"]
~~~

Signing **index digest `D`** binds the index content at signing time, including descriptors for images and embedded attestations. **That does not mean every attestation is individually DSSE/in-toto signed**; an admission policy may require separately signed predicates.

If a promotion tool alters annotations, manifest order, platform filters, media types, or blob compression, **the index/manifest digest can change**. Never claim "identical artifact" merely because layers or app behavior look similar.

### 3.3. Enforcing a Mandatory Invariant

~~~text
BUILT_DIGEST     = sha256:abc...  (captured post-push)
TESTED_DIGEST    = BUILT_DIGEST
SCANNED_DIGEST   = BUILT_DIGEST
SIGNED_DIGEST    = BUILT_DIGEST
PUBLISHED_DIGEST = BUILT_DIGEST
DEPLOYED_DIGEST  = BUILT_DIGEST
~~~

This is an **invariant to verify**, not live output. If `PUBLISHED_DIGEST != BUILT_DIGEST`, **fail the release** and investigate exporter/promotion rather than fixing tags or automatically re-signing an unscanned object.

## 4. Source Checks vs. Built-Image Checks

Many pipelines run strong source tests yet lack artifact-level checks:

| Activity | Input | What Does It Catch? | Proves Pushed Image Runs? |
| --- | --- | --- | --- |
| Unit tests | Source code, dependencies | Function/unit logic | **No** |
| Lint/typecheck/SAST | Source code | Style/type issues and risky patterns | **No** |
| Source dependency audit | Lockfile/source SBOM | CVEs in declared dependencies | **Incomplete** |
| Dockerfile checks | Dockerfile/build config | Unsafe instructions, secret misuse | **No** |
| Build | Source + base images + toolchain | Whether artifact builds | **No** |
| **Container smoke test** | **Pushed `image@D`** | Startup, entrypoint, health endpoint | **Yes, within test env scope** |
| **Integration test** | **`image@D`** + test DB/broker | Connectivity, migrations, API flows | **Yes, within test scope** |
| **Registry image scan** | **`registry://image@D`** | Package CVEs per advisory DB/scanner | **Scans exact artifact**, does not prove runtime behavior |
| SBOM/provenance validation | OCI attestations and policy | Materials/builder/source/subjects | Only when **issuer/builder/provenance** are trusted |
| Signature verification | `image@D` | Signed by trusted signer | **Does not prove tests/scans passed** |
| Deployment verification | Release manifest + runtime state | Running container uses right digest/policy | **Verifies runtime subject only**; health/monitoring still needed |

**Run both source-level and artifact-level checks** as required. Rebuilding a test image with another command after pushing the candidate breaks "same artifact".

### 4.1. A Passing Smoke Test Is Not an Integration Test

For example, `/health` may return HTTP 200 while database credentials, CA certificates, or DB migrations were never exercised. A release gate may require:

- **Smoke:** container starts with proper non-root user and entrypoint.
- **Integration:** live API requests exercise test service dependencies.
- **Security:** vulnerability/license/secrets policy.
- **Operational:** resource limits, logs, healthchecks, graceful shutdown, rollout.

Never mark an image "tested" after `docker run image sh -c 'echo ok'`; that **overrides `ENTRYPOINT`** and never runs the released application.

### 4.2. Test Results Must Bind to Digest and Platform

A release evidence record might capture:

~~~json
{
  "source_revision": "REPLACE_WITH_FULL_GIT_SHA",
  "image": "ghcr.io/example-org/example-api",
  "digest": "sha256:REPLACE_WITH_64_HEX",
  "tested_platforms": ["linux/amd64"],
  "smoke": "passed",
  "integration": "passed",
  "vulnerability_policy": "passed",
  "provenance_check": "passed",
  "signer_identity_check": "passed",
  "ci_run": "REPLACE_WITH_CI_RUN_URL"
}
~~~

This is solely a **governance data template**, not self-generated or signed proof. If the release includes `linux/arm64` yet `tested_platforms` lists only `amd64`, never mark arm64 as tested.

## 5. Candidate Registry Before Release: Why Push Early?

To obtain a **real** release digest and then test and scan that exact artifact, you normally **export via registry exporter** and capture the post-push digest:

~~~text
Buildx --push
  → candidate tag in registry
  → OCI manifest/index digest D
  → all subsequent checks target registry://image@D
~~~

Pushing a candidate **does not mean publishing a production release**, provided permissions and consumption rules are designed properly:

- Candidate tags exist strictly for CI/quarantine, never in production deploy manifests.
- Registry ACLs can separate candidate repos/namespaces.
- Admission/deploy policies reject images lacking valid release signatures/approvals from the right signer.
- Release tags or release metadata are published only after tests/scans/policy pass.
- Separate candidate push rights from release-tag mutation rights where CI supports it.
- Never configure production to auto-deploy `:candidate-*` tags.

**Hazard:** if deployment pulls `:latest` without checking signatures/approvals, pushing a candidate into the same repo can expose it prematurely. Enforce release gates **at deployment**, not solely by naming conventions.

### 5.1. Build Output Is the Authoritative Digest Source

CLI:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file candidate-metadata.json \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  --push \
  .
~~~

Metadata file field:

~~~json
{
  "containerimage.digest": "sha256:REPLACE_WITH_64_HEX"
}
~~~

Illustrative JSON; Buildx may include additional fields. In GitHub Actions, `docker/build-push-action` exposes `steps.build.outputs.digest`.

**Never grab `docker image inspect .Id` and treat it as the registry index digest.** Nor re-resolve a tag hours later without verifying it matches the digest captured at build time.

### 5.2. Validate Digest Format

~~~bash
# Bash with jq: read digest from build metadata
DIGEST="$(jq -r '."containerimage.digest" // empty' candidate-metadata.json)"

# Fail unless full SHA-256 digest
if [[ ! "$DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo "Build output has no valid OCI sha256 digest" >&2
  exit 1
fi

REF="$IMAGE@$DIGEST"
printf 'Validated candidate reference: %s\n' "$REF"
~~~

If `DIGEST` is empty, never fall back to `:latest`. Investigate the exporter, registry auth, Buildx version, and `--metadata-file`.

## 6. Scan the Exact Registry Digest, Never an Unintended Local Image

Scanners support multiple input modes: source directory, local image, registry image, OCI archive, or SBOM. Specify the source **explicitly**.

Docker Scout example:

~~~bash
# REF = registry/image@sha256:... obtained from build output
docker scout cves \
  --only-severity critical,high \
  --only-fixed \
  --exit-code \
  "registry://$REF"
~~~

Meaning:

- `registry://` forces reading the artifact from the registry, avoiding accidental local same-tag hits.
- `$REF` is **`image@digest`**, never a mutable tag.
- `--only-severity critical,high` filters results to those two severities.
- `--only-fixed` counts only findings with a scanner-identified fix, as a demo criterion.
- `--exit-code` fails the command when matching findings exist, stopping the CI gate.

**This is an example policy, not a universal security standard.** Organizations may also block unpatched CVEs already exploited, check EPSS/CISA KEV, licenses, base-image freshness, malware, secrets, or app-level risks. Never drop `--exit-code` just to turn CI green.

### 6.1. Scanning and Policy Evaluation Are Two Steps

~~~text
Scan/report:
  "Found 3 fixable high CVEs and 1 unfixed critical CVE."

Policy decision:
  "Release blocked due to exploitable critical and fixable high CVE,
   unless an active approved exception applies."
~~~

A scanner may emit a report and still **exit 0** on findings unless a failure flag or policy mode is enabled. CI gates must rely on **explicit exit codes or policy APIs**, never grepping logs for "0 vulnerabilities".

### 6.2. Never Ignore Scanner Errors

Three distinct states:

| Result | Meaning | Release Behavior |
| --- | --- | --- |
| Scan PASS, policy PASS | Artifact evaluated with no policy violations | Proceed to next gates |
| Scan succeeded, policy FAIL | Confirmed violation | **Block signing/release** |
| Scan ERROR/UNKNOWN | Registry unreachable, scanner failed, advisory DB unavailable | **Fail closed**; bounded retry or investigate |

Never set `continue-on-error: true`, `|| true`, or `exit 0` on a scanner step **acting as a release gate**. If a scanner/plugin only produces a report, add a dedicated policy-evaluation step that actually fails on violations.

### 6.3. Per-Platform Scanning and Package Scope

An OCI index can hold `linux/amd64`, `linux/arm64`, and attestations. Scanners may evaluate one variant or a set of platforms depending on version/flags.

**Never assume a clean scan on amd64 proves arm64 is clean.** For multi-platform releases:

1. List manifests with `docker buildx imagetools inspect "$REF"`.
2. Verify the scanner inspects every supported platform.
3. Record coverage `platform → manifest digest → scan results`.
4. Approve the index release only when **every required platform** passes policy.
5. Never mix build-stage findings with final runtime packages without clearly stating scope.

### 6.4. Advisory Databases Change Over Time

An **unchanged** digest can accumulate new CVE findings post-release. Therefore:

- Record scanner version, policy rules, timestamp, and advisory snapshot where available.
- Continuously rescan deployed images as advisories update.
- Link SBOMs to release digests to locate impacted deployments rapidly.
- Never treat a release-day passing scan as a permanent guarantee of safety.

## 7. Verifying Provenance and SBOM for the Same Digest

Buildx can generate **provenance** and **SBOMs** at build time:

~~~bash
docker buildx build \
  --provenance=mode=min \
  --sbom=true \
  --push \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  .
~~~

After pushing, inspect that **exact digest**:

~~~bash
docker buildx imagetools inspect "$REF"

docker buildx imagetools inspect "$REF" \
  --format '{{ json .Provenance.SLSA }}'

docker buildx imagetools inspect "$REF" \
  --format '{{ json .SBOM.SPDX }}'
~~~

Output structure varies by platform and Buildx/BuildKit version; inspect metadata per platform for multi-platform builds. `imagetools inspect` **reads data from the registry**, which is not by itself cryptographic origin verification.

### 7.1. Fields to Inspect

| Evidence | Verify | If Wrong |
| --- | --- | --- |
| SLSA/in-toto `subject` | Matches target release artifact digest? | Reject attestation |
| Source repository/revision | Matches approved commit, origin, and branch/ref? | Block or investigate builder |
| Builder identity/buildType | Matches authorized CI builder? | Do not trust self-claims |
| Materials | Base digest and lockfiles/dependencies traceable? | Require fuller provenance |
| SBOM | Package names/versions/platform match runtime? | Rescan or fix generation |
| Signature/attestation identity | Signed by expected issuer/workflow/key? | Fail verification |
| Build arguments | Any leaked tokens/passwords? | Revoke/rotate secret, fix build |

**Having provenance/SBOM JSON does not automatically mean an independent signature exists.** BuildKit commonly attaches attestations to the OCI index; signing the **final index digest** binds the embedded descriptors, yet an admission controller may require a **separately Cosign-signed in-toto attestation**.

### 7.2. `mode=min` vs. `mode=max`

- `mode=min`: less metadata; suits many pipelines aiming to limit build-detail exposure.
- `mode=max`: can include the Dockerfile, source mappings, and **build argument values**; helpful for investigations yet raises disclosure risk.
- **Never pass secrets via `ARG` or `--build-arg`**. Use BuildKit `RUN --mount=type=secret` and a proper CI secret manager.

Proper design example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=repo_token,required=true \
    test -s /run/secrets/repo_token
~~~

When a build stage needs a token:

~~~bash
# BUILD_TOKEN comes from secret manager; never put literals in source/console
docker buildx build \
  --secret id=repo_token,env=BUILD_TOKEN \
  --provenance=mode=max \
  .
~~~

Secret mounts limit leakage via BuildKit mechanics; faulty scripts inside `RUN` can still print or copy secrets. And **build-time** secrets do not automatically become container runtime secrets.

## 8. Signing and Verifying the Exact Policy-Passing Artifact

Only after **source checks, image tests, vulnerability/policy checks, and provenance gates PASS** does CI grant a release signature to `image@D`.

~~~text
Candidate D:
  ├─ source tests: PASS
  ├─ image smoke/integration tests: PASS
  ├─ vulnerability/license/security policy: PASS
  ├─ provenance/SBOM evidence: PASS
  └─ approved release workflow: PASS
             ↓
        cosign sign image@D
             ↓
        cosign verify image@D
             ↓
         publish release tag
~~~

**Why sign after the gates?** Signing every candidate right after build before scanning gives failing candidates a signature from the release workflow. If a deployment admission policy checks only the signature without verifying the policy verdict, an unapproved image can slip into production.

### 8.1. Keyless Cosign Using CI Identity

In GitHub Actions with OIDC (`id-token: write`), Cosign installed, and registry write access:

~~~bash
# REF must be a real registry/image@sha256:D
cosign sign --yes "$REF"
~~~

Keyless Cosign generates an ephemeral signing key, exchanges the job's OIDC identity for a Fulcio certificate, and records transparency evidence per Sigstore. `--yes` simply accepts interactive confirmation in CI; **it does not skip signature checks**.

Keyless signing requires network connectivity, registry access, and a valid OIDC identity. **Do not expect this command to succeed on a local laptop lacking OIDC.**

### 8.2. Verify **Exact Issuer + Exact Workflow Identity**

Suppose the release workflow is permitted only from:

~~~text
https://github.com/example-org/example-api/.github/workflows/release.yml@refs/heads/main
~~~

with OIDC issuer:

~~~text
https://token.actions.githubusercontent.com
~~~

Verify:

~~~bash
EXPECTED_IDENTITY="https://github.com/example-org/example-api/.github/workflows/release.yml@refs/heads/main"
EXPECTED_ISSUER="https://token.actions.githubusercontent.com"

cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

Values with `example-org/example-api` are **placeholders**. Replace with the real reviewed certificate identity matching your CI. If the workflow moves to a Git tag, reusable workflow, different branch, or another CI provider, the identity changes. Never use a wildcard `.*` to accept production signers.

### 8.3. Key-Based Signing as an Alternative

With an organization-approved managed signing key/KMS:

~~~bash
cosign sign --key KMS_OR_SECURE_KEY_REFERENCE "$REF"
cosign verify --key TRUSTED_PUBLIC_KEY_REFERENCE "$REF"
~~~

Placeholders are not valid paths. Never store private signing keys in repositories or embed them in Docker images. Proper IAM, key rotation, KMS/HSM protection, auditing, and signer authorization rules are mandatory for trustworthy key-based signing.

### 8.4. An Image Signature Does Not Sign Test Results by Itself

A Cosign signature on `image@D` proves a cryptographic binding to the verified signer; it **does not by itself prove** the scanner ran, tests passed, or change approvals exist.

A deploy gate needing test/policy proof can enforce:

- CI job attestation/provenance whose `subject` matches the digest.
- Signed in-toto attestations for test results or SBOMs where policy requires.
- A deployment controller/OPA/Kyverno or policy engine verifying issuer, predicate, and source.
- A tightly governed or signed release metadata store binding test runs ↔ digests.

**Never equate "valid signature" with "every release criterion passed"**, unless the signer identity and release workflow strictly enforce that invariant.

### 8.5. When Policy Requires a Separately Signed SBOM

BuildKit normally attaches provenance/SBOMs inside the OCI index. Some policy engines require a **separately Cosign-signed in-toto attestation**.

After verifying `imagetools inspect` extracts the right SBOM for the digest/platform:

~~~bash
docker buildx imagetools inspect "$REF" \
  --format '{{ json .SBOM.SPDX }}' > sbom.spdx.json

# Validate schema/non-empty/scope before signing
test -s sbom.spdx.json

cosign attest --yes \
  --type spdxjson \
  --predicate sbom.spdx.json \
  "$REF"
~~~

And on the verifying side:

~~~bash
cosign verify-attestation \
  --type spdxjson \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  "$REF"
~~~

This flow is **conditional**: it requires Cosign/OIDC or signing keys, registry permissions, valid SPDX, and a policy that inspects predicate content. `verify-attestation` must also verify the **subject digest and predicate content**, not merely the signature. A signed SBOM can still miss packages or come from an outdated scanner.

## 9. Publishing Without Rebuilding: Promote/Tag the Same Digest

Proper publishing **creates a named reference pointing to an already-approved artifact**, never rebuilding a new artifact from the same commit.

Suppose:

~~~bash
IMAGE="ghcr.io/example-org/example-api"
DIGEST="sha256:REPLACE_WITH_REAL_64_HEX_DIGEST"
REF="$IMAGE@$DIGEST"
RELEASE_TAG="release-42"
~~~

All values are illustrative; **do not run until replaced with a real writable repository and digest**.

### 9.1. Using `imagetools create` When Source Already Resides in the Same Registry

~~~bash
docker buildx imagetools create \
  --prefer-index=false \
  --metadata-file promoted-metadata.json \
  --tag "$IMAGE:$RELEASE_TAG" \
  "$REF"
~~~

Explanation:

- Source `$REF` is an image/index **already in the registry**; no Dockerfile is read or rebuilt.
- For a source **image index**, `imagetools create` can produce a **carbon copy**; the digest stays identical if bytes/index are unchanged.
- For a **single-platform manifest** source, `--prefer-index=false` avoids wrapping it into a new image index where supported.
- Do not add annotations, filter platforms, or alter media types when the goal is **preserving the exact artifact digest**.
- `--metadata-file` records the resulting digest after publishing. **Read and compare it** instead of blindly trusting "retagging always preserves digests".

Docker Buildx behavior can vary across versions/registries. If `imagetools create` constructs a new index or the registry converts the manifest, the digest changes—**halt the release** to investigate rather than silently re-signing an unscanned object.

### 9.2. Verify Digest After Promotion

~~~bash
PUBLISHED_DIGEST="$(
  jq -r '."containerimage.descriptor".digest // empty' promoted-metadata.json
)"

if [ "$PUBLISHED_DIGEST" != "$DIGEST" ]; then
  echo "Release digest changed during promotion; blocking release" >&2
  exit 1
fi

docker buildx imagetools inspect "$IMAGE:$RELEASE_TAG"
~~~

`jq` must be installed and the metadata file created above. In strict pipelines, also verify **the digest returned when resolving the tag from the registry** and fail if it differs from `D`. Local metadata files can be miswritten by scripts, so independent registry verification adds safety.

**Never run `docker build -t image:release .` at publish time.** That creates a new build and breaks the "same artifact" guarantee, even if it happens to yield the same digest occasionally.

### 9.3. Concurrency Risks and Colliding Release Tags

Two concurrent workflows may both pass and race to overwrite `:latest` or `:production`. One pipeline might verify `D1` while another updates the tag to `D2` before deploy.

Controls:

- Enable **immutable release tags** or non-overwrite policies in the registry.
- Use CI concurrency groups/locks per release environment.
- Enforce approvals/protected environments and restricted release-tag write rights.
- Deploy using the **digest** from the approved release record rather than pulling `:latest`.
- After publishing, resolve the tag and compare against the tested digest.

Tags aid human/automation discovery; **the digest is the deployment source of truth**.

## 10. Promoting Across Registries or Repositories: Re-Verify Integrity

Some organizations use:

~~~text
CI candidate registry/repo → staging registry/repo → production registry/repo
~~~

When copying across repositories/registries, copy tools can:

- Convert between Docker and OCI manifest media types.
- Recompress filesystem layers and update descriptors.
- Modify annotations/index layout or strip platforms.
- Drop OCI referrers, legacy Cosign signatures, or SBOM/provenance artifacts.
- Copy only one platform image, dropping the rest.
- Apply a new tag without preserving the original subject/digest.

**Thus "copy succeeded" is insufficient to claim the same artifact.**

### 10.1. Possible Outcomes

| Promotion Outcome | Same Byte-Identical Artifact? | Policy |
| --- | --- | --- |
| Destination manifest/index digest equals `D`, all blobs present | Yes for the hashed OCI object | Verify signatures/attestations at destination |
| Digest differs despite identical app layers | **No** for OCI manifest/index identity | Never reuse old test verdict as proof of same digest |
| Digest matches yet signatures were not mirrored | Same content, missing trust proof at destination | Copy/resolve signatures properly and re-verify |
| Only one platform appears in index post-copy | No longer the same multi-platform index | Halt if all platforms are required |
| Extracted via `docker save` → `docker load` → repush | Can change manifest/index metadata and drop attestations | Do not assume digest preservation; re-verify post-push |

### 10.2. Conditional Promotion Procedure

1. Record `source_ref=image@D` and image media type.
2. Pick a copy tool supporting **digest preservation, full platform indexes, and OCI referrers** per registry/protocol.
3. Copy the image along with all signature/attestation metadata.
4. Assert `destination_digest == D`; if not, an OCI content change occurred requiring evaluation.
5. Run `cosign verify` **against the destination reference** with trusted identity/key.
6. Confirm SBOM/provenance/policy still bind to the exact subject; for standalone attestations verify subject/name semantics.
7. Only after passing, update the release catalog/deploy manifest.

Some cryptographic signatures embed repository-specific claims or rely on differing signature storage. **Never auto-re-sign a converted image** claiming it is the "exact tested artifact" when digests differ. If conversion is unavoidable, treat it as **a new artifact needing fresh evaluation/approval**.

## 11. Verify-Before-Deploy: Never Check A and Run B

Suppose the release catalog lists:

~~~text
image: ghcr.io/example-org/example-api
digest: sha256:REPLACE_WITH_VERIFIED_REAL_64_HEX
signer: https://github.com/example-org/example-api/.github/workflows/release.yml@refs/heads/main
~~~

Deployment steps should:

1. Read the immutable reference `$IMAGE@$DIGEST` from a **controlled release record**.
2. Verify signatures/attestations/policies against the exact issuer/identity.
3. Pull and run **that exact digest reference**, never re-resolving a tag post-verification.
4. Confirm the runtime deployment spec/release record still points to the approved digest.
5. Monitor health, readiness, logs, latency, CPU/memory, 5xx errors, and roll back if needed.

### 11.1. Docker Compose File

Example `compose.release.yaml`:

~~~yaml
name: verified-api-release

services:
  web:
    image: ${RELEASE_IMAGE:?RELEASE_IMAGE_must_be_verified_digest_ref}
    ports:
      - "127.0.0.1:18083:8080"
    read_only: true
    tmpfs:
      - /tmp
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    restart: unless-stopped
~~~

`RELEASE_IMAGE` must look like `registry/image@sha256:D`. Compose does not verify Cosign signatures automatically; verification is a **release script/policy gate external to Compose**.

Before deploying:

~~~bash
# REF is identified and contains full digest
cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"

# Reference only the exact verified REF
RELEASE_IMAGE="$REF" docker compose -f compose.release.yaml config

# Only when authorized and deployment is approved:
RELEASE_IMAGE="$REF" docker compose -f compose.release.yaml up -d --no-build
~~~

These commands create/recreate containers; run only in environments you manage. Compose `config` validates the model, **not cryptographic trust or service readiness**. Production also requires healthchecks, resource limits, network policies, and incident rollback plans.

### 11.2. Confirm the Running Container's Image

~~~bash
CID="$(RELEASE_IMAGE="$REF" docker compose -f compose.release.yaml ps -q web)"

docker inspect "$CID" \
  --format 'ConfiguredImage={{.Config.Image}} LocalImageID={{.Image}}'

docker image inspect "$REF" \
  --format 'RepoDigests={{json .RepoDigests}}'
~~~

**Distinction:** `LocalImageID` is usually the config digest, not the registry index digest. Compare `.Config.Image` and the deployment manifest against the verified `REF`; check the registry image digest with `imagetools inspect` when needed. If Compose runs in a new shell lacking `RELEASE_IMAGE`, it may complain about the missing variable; supply the same release record to `ps`/config as needed.

### 11.3. Roll Back by Digest

Proper rollback:

~~~text
current D2 fails in production
→ fetch last-known-good D1 from release catalog
→ verify D1 signature/policy
→ deploy image@D1
→ verify health and data integrity
~~~

Never rely on a mutable `:previous` tag without resolving/verifying its digest. If a database schema underwent a non-backward-compatible migration, rolling back the old image **does not automatically roll back data**; a compatible DB migration/feature-flag strategy is required.

## 12. Minimal Lab App Exposing a Test Endpoint

This section defines a small source app so subsequent CI examples can run end to end. You can swap in your team's real application.

**Prerequisites:** Linux Docker Engine, Docker Buildx, permission to pull `golang:1.25-alpine`, a GitHub/OCI repository **you own**, and a Linux amd64 runner; avoid production daemons. Port 18083 is an example and must not collide with other services.

Project layout:

~~~text
same-artifact-demo/
├── Dockerfile
├── go.mod
├── main.go
├── main_test.go
├── .dockerignore
└── .github/
    └── workflows/
        └── release.yml
~~~

### 12.1. `go.mod`

~~~go
module example.com/same-artifact-demo

go 1.25
~~~

### 12.2. `main.go`

~~~go
package main

import (
    "fmt"
    "log"
    "net/http"
    "runtime"
)

func newHandler() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("ok\n"))
    })
    mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = fmt.Fprintf(w, "hello %s/%s\n", runtime.GOOS, runtime.GOARCH)
    })

    return mux
}

func main() {
    log.Printf("listening on 0.0.0.0:8080")
    log.Fatal(http.ListenAndServe(":8080", newHandler()))
}
~~~

This is an unauthenticated HTTP test app, **not a production-grade API**: no TLS termination, rate limiting, or auth. `/health` returns `ok` to smoke-test the exact artifact.

### 12.3. `main_test.go`

~~~go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestHealth(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/health", nil)
    rec := httptest.NewRecorder()
    newHandler().ServeHTTP(rec, req)

    if rec.Code != http.StatusOK {
        t.Fatalf("unexpected status: got %d, want 200", rec.Code)
    }
    if got := rec.Body.String(); got != "ok\n" {
        t.Fatalf("unexpected health body: %q", got)
    }
}
~~~

`go test ./...` provides a real check on the HTTP health handler. Still, it is a **source unit test**, not a substitute for smoke-testing the published `image@D` container.

### 12.4. Multi-Stage Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod main.go ./

RUN mkdir -p /out \
    && CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
       go build -trimpath -ldflags="-s -w" -o /out/server .

FROM scratch
COPY --from=build /out/server /server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/server"]
~~~

With pure-Go standard library and `CGO_ENABLED=0`, the binary usually needs no glibc/musl dynamic loader. `scratch` has no shell, CA certificates, timezone data, or package manager; the sample app needs none of them. If adding HTTPS calls or OS-level features, re-evaluate runtime files.

In production, pin the base image digest, control the Go toolchain, enable SBOM/provenance, and scan every target platform. **Never build the application twice at the release stage.**

### 12.5. `.dockerignore`

~~~dockerignore
.git
.github
.env
.env.*
*.pem
*.key
secrets/
tmp/
coverage/
**/.DS_Store
~~~

`.github` is excluded from the build context because the runtime app needs no workflow files; this **does not block CI from reading workflows**. Never copy tokens or SSH private keys into the image. With BuildKit provenance `mode=max`, keep secrets out of `--build-arg`.

### 12.6. Local Source Tests

Inside the project before building:

~~~bash
# Requires matching Go toolchain locally
go test ./...
go vet ./...
~~~

Source checks verify code; **they do not prove the candidate image runs**. Next we build **one candidate** and pull its exact digest for smoke testing.

## 13. Manual Lab: One Digest Across Build, Test, Scan, and Promote

This lab requires an OCI registry repository **you own or have write access to**, active `docker login`, `docker buildx`, `docker scout`, and `cosign` if completing the signing step. Commands assume Bash, Linux `amd64`, `jq`, `curl`, and `git`. Never use another organization's live registry/tags; **never run signing/publishing commands without authorization**.

### 13.1. Prepare Candidate Identifiers

~~~bash
set -euo pipefail

# Replace with an actual repository you are authorized to push to
IMAGE="ghcr.io/example-org/same-artifact-demo"
SOURCE_SHA="$(git rev-parse HEAD)"
CANDIDATE_TAG="candidate-$SOURCE_SHA"
RELEASE_TAG="release-lab-$SOURCE_SHA"

printf 'Source commit: %s\n' "$SOURCE_SHA"
printf 'Candidate ref: %s\n' "$IMAGE:$CANDIDATE_TAG"
~~~

A Git-SHA tag aids tracing, yet **remains a mutable reference** if the registry allows overwrites. Never use a Git SHA in place of an image digest.

### 13.2. Build One Candidate and Push

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file candidate-metadata.json \
  --tag "$IMAGE:$CANDIDATE_TAG" \
  --push \
  .
~~~

Run only on runners/hosts with registry write rights and reviewed impact. If registry auth/OCI support is missing or the build fails, **stop**; never fall back to creating a release tag from an old locally cached image.

### 13.3. Capture the Digest

~~~bash
DIGEST="$(jq -r '."containerimage.digest" // empty' candidate-metadata.json)"

if [[ ! "$DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo "Cannot obtain the exact pushed digest" >&2
  exit 1
fi

REF="$IMAGE@$DIGEST"
printf 'Candidate digest ref = %s\n' "$REF"

docker buildx imagetools inspect "$REF"
~~~

On many BuildKit setups with attestations, the top-level manifest is an image index even for a single platform. That index's digest is the identifier to carry end to end.

### 13.4. Pull by Digest and Smoke-Test the Exact Artifact

~~~bash
docker pull "$REF"

# Run the exact pulled image—never run docker build again
docker run -d \
  --name same-artifact-lab-008 \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --publish 127.0.0.1:18083:8080 \
  "$REF"

# Poll briefly; no secret-printing commands
for n in 1 2 3 4 5 6 7 8 9 10; do
  if curl -fsS --max-time 2 http://127.0.0.1:18083/health; then
    echo "Image smoke test PASS for $DIGEST"
    break
  fi
  sleep 1
done
~~~

**Important:** the `for` loop above is only for manual observation. A real CI gate **must fail if the timeout expires without success**. The full workflow in Section 14 uses `PASS` and an explicit exit code so unready services never release.

Inspect container config:

~~~bash
docker inspect same-artifact-lab-008 \
  --format 'ConfiguredImage={{.Config.Image}} LocalImageID={{.Image}}'

docker logs --tail 30 same-artifact-lab-008
~~~

`ConfiguredImage` shows the image reference passed at creation; `LocalImageID` is usually the config digest, **different from** the registry index digest. Never compare those two hashes for string equality.

Clean up only the lab container:

~~~bash
docker rm -f same-artifact-lab-008
~~~

**Never run `docker system prune`**, delete someone else's repository/volumes, or assume examples work without the app built.

### 13.5. Scan the Exact Registry Digest

~~~bash
docker scout cves \
  --only-severity critical,high \
  --only-fixed \
  --exit-code \
  "registry://$REF"
~~~

If the scan fails or reports policy-violating CVEs: **halt the flow**, fix source/dependencies, build a **new candidate with a new digest**, and retest/rescan. Never swap artifact `D` in the registry while reusing an old scan report.

### 13.6. Sign, Verify, and Publish Only After All Gates Pass

~~~bash
# Only inside CI / an authorized signing identity
cosign sign --yes "$REF"

cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"

docker buildx imagetools create \
  --prefer-index=false \
  --metadata-file promoted-metadata.json \
  --tag "$IMAGE:$RELEASE_TAG" \
  "$REF"

NEW_DIGEST="$(jq -r '."containerimage.descriptor".digest // empty' promoted-metadata.json)"
test "$NEW_DIGEST" = "$DIGEST"

# Independent registry check, not just local metadata file
REMOTE_DIGEST="$(
  docker buildx imagetools inspect "$IMAGE:$RELEASE_TAG" \
    --format '{{ json .Manifest }}' | jq -r '.digest'
)"
test "$REMOTE_DIGEST" = "$DIGEST"

cosign verify "$IMAGE@$REMOTE_DIGEST" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

All commands above are **conditional**: they require exact signer identity/issuer, Sigstore reachability, push/signature-attach rights, and real approval criteria. A failing `test` exits non-zero; in pipelines, **keep `set -euo pipefail` and never ignore errors**.

**Do not run keyless signing/promotion in a laptop shell lacking OIDC and conclude keyless signing is broken.** Keyless signing belongs in CI environments with trusted workload identities; use organization secrets/KMS or runner OIDC as designed.

## 14. GitHub Actions: One Workflow to Build, Test, Scan, Sign, and Publish the Same Digest

This illustrative workflow:

- Triggers on `main` protected by code review.
- Builds **one** `linux/amd64` image and pushes a candidate tag (**not yet a release**).
- Captures the digest from `docker/build-push-action`; passes that exact digest to smoke testing and Docker Scout scanning.
- Verifies provenance/SBOM metadata were created; stops before signing if tests/scanners fail.
- Uses keyless Cosign with OIDC to sign and verify the exact workflow identity.
- Uses `imagetools create` to apply the release tag **without rebuilding**, checking both metadata digest and registry-resolved digest.
- Writes `image@sha256:D` to the CI job summary for controlled deployment.

### 14.1. Prerequisites Before Using

**Must replace:**

- Sample repo `example-org/same-artifact-demo` with your real GitHub repository name.
- `IMAGE` with `ghcr.io/<owner>/<image>` writable by the workflow.
- `EXPECTED_IDENTITY` with the **exact path** to the workflow in the real repository.
- `packages: write`/GHCR permissions; verify `GITHUB_TOKEN` can push packages.
- Scanner/org policies may require Docker Scout activation/auth/plan setup.
- Tag naming, release approvals, and branch protections per organization policy.

**Example limitations:** the scan gate below blocks **fixable critical/high CVEs** via Docker Scout. Production usually demands stricter rules (KEV/EPSS, licenses, secrets, compliance, builder trust, provenance validation, per-platform matrices). Pin all `uses: ...@vN` GitHub Actions to **reviewed full commit SHAs** before production; version tags can move.

### 14.2. Workflow `.github/workflows/release.yml`

~~~yaml
name: single-artifact-release

on:
  push:
    branches: [main]
  workflow_dispatch:

# Single job for readability, with explicitly bounded permissions.
# Production may split jobs to further isolate id-token/push rights.
permissions:
  contents: read
  packages: write
  id-token: write

concurrency:
  group: container-release-${{ github.ref }}
  cancel-in-progress: false

env:
  IMAGE: ghcr.io/example-org/same-artifact-demo

jobs:
  release:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest

    steps:
      - name: Checkout exact source revision
        uses: actions/checkout@v6

      - name: Setup Go for source checks
        uses: actions/setup-go@v6
        with:
          go-version-file: go.mod

      - name: Source unit/static checks
        shell: bash
        run: |
          set -euo pipefail
          go test ./...
          go vet ./...

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v4

      - name: Authenticate to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      # ONLY ONE build/push of the release candidate.
      # Not yet release-tagged or signed.
      - name: Build candidate once, attach SBOM and provenance
        id: build
        uses: docker/build-push-action@v7
        with:
          context: .
          platforms: linux/amd64
          push: true
          tags: ghcr.io/example-org/same-artifact-demo:candidate-${{ github.sha }}
          sbom: true
          provenance: mode=min

      - name: Validate and freeze exact candidate digest
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          if [[ ! "$DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]; then
            echo "Invalid pushed digest" >&2
            exit 1
          fi
          echo "DIGEST=$DIGEST" >> "$GITHUB_ENV"
          echo "REF=$IMAGE@$DIGEST" >> "$GITHUB_ENV"

      # Runtime-test the exact pushed OCI digest.
      - name: Smoke test the pushed image (not a rebuild)
        shell: bash
        run: |
          set -euo pipefail
          docker pull "$REF"
          trap 'docker rm -f candidate-smoke >/dev/null 2>&1 || true' EXIT
          docker run -d \
            --name candidate-smoke \
            --read-only \
            --user 10001:10001 \
            --cap-drop=ALL \
            --security-opt no-new-privileges:true \
            -p 127.0.0.1:18083:8080 \
            "$REF"

          PASS=false
          for attempt in $(seq 1 20); do
            if curl -fsS --max-time 2 \
              http://127.0.0.1:18083/health 2>/dev/null \
              | grep -qx 'ok'; then
              PASS=true
              break
            fi
            sleep 1
          done

          if [ "$PASS" != true ]; then
            docker logs candidate-smoke
            echo "Smoke test FAILED for $REF" >&2
            exit 1
          fi

      - name: Inspect registry image and attestations
        shell: bash
        run: |
          set -euo pipefail
          docker buildx imagetools inspect "$REF"
          docker buildx imagetools inspect "$REF" \
            --format '{{ json .Provenance.SLSA }}' > provenance.json
          docker buildx imagetools inspect "$REF" \
            --format '{{ json .SBOM.SPDX }}' > sbom.spdx.json
          jq -e 'type == "object" and length > 0' \
            provenance.json > /dev/null
          jq -e 'type == "object" and length > 0' \
            sbom.spdx.json > /dev/null

      # Scanner reads exact registry digest, never local:latest.
      # Docker Scout policy may require additional account/org setup.
      - name: Security gate - fixable critical/high CVEs
        uses: docker/scout-action@v1.26.0
        with:
          command: cves
          image: registry://${{ env.IMAGE }}@${{ steps.build.outputs.digest }}
          only-severities: critical,high
          only-fixed: true
          exit-code: true

      # Additional org gates: integration tests,
      # license/policy/VEX/provenance/trusted builder, approvals...
      # Must be genuinely implemented if required; comments are not gates.

      - name: Install Cosign
        uses: sigstore/cosign-installer@v4.1.2
        with:
          cosign-release: v3.1.3

      - name: Sign approved digest with CI OIDC
        shell: bash
        run: |
          set -euo pipefail
          cosign sign --yes "$REF"

      - name: Verify exact expected signer identity
        shell: bash
        env:
          EXPECTED_IDENTITY: https://github.com/example-org/same-artifact-demo/.github/workflows/release.yml@refs/heads/main
          EXPECTED_ISSUER: https://token.actions.githubusercontent.com
        run: |
          set -euo pipefail
          cosign verify "$REF" \
            --certificate-identity "$EXPECTED_IDENTITY" \
            --certificate-oidc-issuer "$EXPECTED_ISSUER"

      - name: Publish release tag without rebuilding
        shell: bash
        env:
          RELEASE_TAG: release-${{ github.run_id }}
          EXPECTED_IDENTITY: https://github.com/example-org/same-artifact-demo/.github/workflows/release.yml@refs/heads/main
          EXPECTED_ISSUER: https://token.actions.githubusercontent.com
        run: |
          set -euo pipefail

          docker buildx imagetools create \
            --prefer-index=false \
            --metadata-file promoted-metadata.json \
            --tag "$IMAGE:$RELEASE_TAG" \
            "$REF"

          # Digest from publish operation
          PROMOTED="$(
            jq -r '."containerimage.descriptor".digest // empty' \
              promoted-metadata.json
          )"
          test "$PROMOTED" = "$DIGEST"

          # Actual digest returned by registry when resolving release tag
          RESOLVED="$(
            docker buildx imagetools inspect "$IMAGE:$RELEASE_TAG" \
              --format '{{ json .Manifest }}' | jq -r '.digest'
          )"
          test "$RESOLVED" = "$DIGEST"

          # Verified signature remains bound to exact released artifact
          cosign verify "$IMAGE@$RESOLVED" \
            --certificate-identity "$EXPECTED_IDENTITY" \
            --certificate-oidc-issuer "$EXPECTED_ISSUER" > /dev/null

          {
            echo "## Verified container release"
            echo ""
            echo "Candidate and release digest: `$DIGEST`"
            echo "Deploy using: `$IMAGE@$DIGEST`"
            echo "Release tag: `$IMAGE:$RELEASE_TAG`"
          } >> "$GITHUB_STEP_SUMMARY"
~~~

### 14.3. Why This Exact Gate Ordering Matters

| Step | Gate Point | On Failure |
| --- | --- | --- |
| Source test/vet | Pre-build | No candidate created |
| Build + push | Produces digest D | No valid artifact |
| Validate digest | Identifies artifact | No `REF` to inspect |
| Smoke test `image@D` | Tests **pushed** image | Never sign or publish release |
| Build evidence inspect | SBOM/provenance exist | Do not proceed to signing |
| Docker Scout gate | Fixable critical/high CVEs | Fail job, keep candidate for triage |
| Sign `image@D` | Grants cryptographic release identity | Do not publish |
| Verify exact CI identity | Guards against signing from wrong workflow/ref | Do not publish |
| Promote without rebuild | Release tag points to D | If digest changed, fail release |
| Registry resolve + signature verify | Confirms published outcome | Never deploy that tag |
| Runtime deploy `image@D` | Running workload matches exact artifact | Health monitoring, digest rollback |

**The workflow's attestation check verifies only JSON presence and object structure, not a full SLSA builder trust policy.** For compliance, add **real policy validation** checking source commit, builder ID, SLSA predicate/subject, SBOM completeness, and signed attestations where required. Never advertise the sample workflow as a fully audited production supply chain.

### 14.4. Why `--push` Instead of `--load`

`--push` stores the OCI manifest/index and attestations in the registry, yielding a digest downstream steps can read on the exact same artifact. A local image loaded via `--load` into a classic image store may not preserve multi-platform indexes and attestations. `docker image inspect .Id` on a runner does not substitute for the registry digest.

### 14.5. Adding Real Integration Tests

With a database and broker:

- Start dependencies inside an **ephemeral test network/project**.
- Use **`$REF` captured from build output**—never rebuild inside Compose.
- Supply test credentials from the CI secret manager; never use production secrets.
- Run migrations/test suites and check exit codes.
- Clean up containers/volumes strictly within the test namespace; never run host-wide `docker system prune`.
- Ensure artifact `D` passes integration tests before signing and publishing.

Compose integration files should declare `image: ${CANDIDATE_IMAGE:?}` instead of `build:`; CI passes `CANDIDATE_IMAGE="$REF"`. `docker compose up --no-build` prevents Compose from silently rebuilding the service image, though other services and runtime config must still be checked.

### 14.6. Adding Multi-Platform Builds

Changing:

~~~yaml
platforms: linux/amd64,linux/arm64
~~~

**is not enough to call the whole image tested** if smoke tests ran only on amd64. You must:

- Run a **per-platform** test matrix on native runners or capable environments.
- Pass **the same index digest D** to every test job, pulling/running the specific platform.
- Record platform manifest digests `A`/`B` and test verdicts per `linux/amd64`/`linux/arm64`.
- Scan every required platform and inspect index attestations.
- Run signing/publishing **only after all matrix jobs pass**.
- If using distributed per-platform builds, merge the index first to get the **final index digest D**, then verify test coverage of every manifest inside that index.

A green QEMU build does not replace real ARM64 hardware smoke/integration testing for critical workloads.

## 15. Troubleshooting: Why Did Scanning PASS Yet the Released Artifact Differ?

| Symptom | Possible Cause | Proof and Fix |
| --- | --- | --- |
| Scanner PASSes yet production has different packages | Tested/scanned A, deployed B via mutable tag | Compare build/test/scan digests against deployment |
| CI tested right app yet release image fails | Pipeline rebuilt image in publish stage | Remove rebuild; promote original digest |
| Two builds from same commit have different digests | Base tag/deps/time/BuildKit settings/exporter changed | Pin inputs, keep provenance; do not assume reproducibility |
| `docker image inspect .Id` mismatches metadata digest | Config digest differs from OCI manifest/index digest | Use build output / registry `imagetools inspect` |
| Candidate tag overwritten | Mutable registry tags + concurrent workflows | Capture digest right after build; use immutable commit/release refs |
| Scanner checked only local cache | Did not enforce registry or used `:latest` | Use `registry://image@D` and log exact subject |
| Scanner reported findings yet job stayed green | Step was report-only without exit-code enforcement | Enable real security gate and check exit code |
| Scanner timed out yet job still signed | `continue-on-error`, `|| true`, or fallback | Fail closed on ERROR/UNKNOWN |
| Candidate scan PASSed yet license policy FAILED | Missing license gate or expired waiver | Separate report, vulnerability, and license policy with approvals |
| SBOM exists yet misses real packages | Scanner missed native deps/stage/platform scope | Check SBOM completeness and runtime inventory |
| `imagetools inspect` shows no provenance | Store/exporter/attestation support or build flags | Use `--push`, check Buildx version and OCI index/registry |
| `provenance mode=max` leaks token | Secret passed in build args | Revoke/rotate; switch to BuildKit secret mounts |
| `cosign verify` reports no signatures | Unsigned, wrong digest, or registry dropped referrers | Check signing step and exact digest |
| Valid signature yet wrong workflow identity | Different CI path/ref/fork than approved release | Verify certificate identity/issuer; ban wildcards |
| Valid signature yet scan gate skipped | Signing ran before gate or wrong conditional | Move signing downstream of all mandatory checks |
| Release tag points to different digest | `imagetools create` altered index or race | Compare metadata + registry-resolved digest; block |
| Single-platform manifest turned into index on retag | `imagetools create` prefers index by default | Use `--prefer-index=false` where appropriate; verify digest |
| Mirroring image dropped Cosign signature | Copy tool ignored OCI referrers/legacy signatures | Mirror signature metadata and re-verify at destination |
| Mirrored image has different digest | Media type/recompression/index conversion | Treat as new artifact or fix copy tool |
| One platform never tested | CI smoke-tested only amd64 | Run per-platform matrix gating final index digest |
| `docker pull image@D` reports manifest unknown | Digest missing/GC'd in registry or wrong IAM | Check registry retention, reference, IAM |
| Release tag created despite security policy failure | `always()`, broken job condition, or manual tagging | Lock promotion permissions, branch/env approvals |
| CI signed image yet unsigned images deploy | Kubernetes/Compose does not enforce signatures by default | Add admission/pre-deploy digest + signature verification |
| Compose still runs old version | `image:` used tag or env/recreate skipped | Inspect model and runtime `.Config.Image` |
| Buildx `--load` lacks SBOM/provenance | Classic Docker image store does not store indexes like registries | Push OCI artifacts to registry and inspect there |
| amd64 runner passes while ARM64 deploy fails | CPU/ABI mismatch; ARM variant untested | Run native ARM64 smoke/integration tests; inspect ELF/platform |
| Release CVE appears weeks later | Advisory database updated | Rescan deployed image digests; triage/patch/rebuild |

### 15.1. Investigating with Three Exact Digests

During an incident, collect:

~~~text
D_build     = digest output by Buildx push
D_release   = digest returned by registry when resolving the release tag
D_deployed  = digest recorded in deployment release record
~~~

Normal invariant:

~~~text
D_build == D_release == D_deployed
~~~

If violated, narrow down:

- `D_build != D_release`: promotion/manifest rewrite/concurrency/mutable tag.
- `D_release != D_deployed`: deployment points to another tag, stale release record, or runtime failed to update.
- All digests match yet app fails: inspect config, secrets, database, resources, platform, runtime health; **the right artifact does not guarantee a healthy environment**.

**Never alter production release tags mid-investigation** without approvals and a rollback plan. Preserve immutable references and registry audit logs first.

### 15.2. Layered Diagnosis Flowchart

~~~mermaid
flowchart TD
    F["Release verification FAILED"] --> D{"Build/push digest valid?"}
    D -->|No| B["Check Buildx metadata/exporter/registry auth"]
    D -->|Yes| TEST{"Exact image@D smoke/integration tested?"}
    TEST -->|No| T["Replace tag/local build with digest D"]
    TEST -->|Yes| S{"Scanned exact registry://image@D?"}
    S -->|No| SC["Fix scan subject/error handling/policy"]
    S -->|Yes| E{"SBOM/provenance and policy passed?"}
    E -->|No| P["Check builder identity/schema/coverage"]
    E -->|Yes| SIGN{"Signature verified exact identity?"}
    SIGN -->|No| SIG["Check sign/trust roots/issuer/referrers"]
    SIGN -->|Yes| TAG{"Promoted digest still = D?"}
    TAG -->|No| COPY["Check manifest conversion/race/copy metadata"]
    TAG -->|Yes| RUN{"Deployed image@D and health OK?"}
    RUN -->|No| RT["Check runtime configs/platform/resources/rollback"]
    RUN -->|Yes| OK["Release PASS; save audit evidence"]
~~~

**Never relax policy to work around a technical failure.** If a registry is temporarily unreachable, the scanner cannot reach the advisory DB, or Cosign cannot verify a signer, never treat "skip" as a pass.

## 16. Three Common TOCTOU Scenarios

### 16.1. Tag Swapped Between Scan and Deploy

~~~text
09:00  scanner reads example/api:stable → digest A → PASS
09:03  another pipeline pushes stable → digest B
09:05  deploy pulls example/api:stable → digest B
~~~

No scan ever ran on `B` inside the pipeline that allowed deployment. Mitigation: **resolve and freeze `A` at the start of release**, using `@A` for scan/sign/deploy; use tags solely as post-verification aliases.

### 16.2. Same Commit Yet Different Base Image Pulled

~~~text
Test job:     FROM runtime:stable  → base digest X → image digest A
Publish job:  FROM runtime:stable  → base digest Y → image digest B
Git SHA:      unchanged
~~~

This effectively shipped a different artifact. Mitigation: **never rebuild at publish**; pin base digests/lockfiles to improve reproducibility of **new builds**, while promoting one immutable artifact per release.

### 16.3. Release Tag Matches Digest Yet Scanner Lacks a Policy Gate

~~~text
Build image D → scanner reports 3 critical CVEs (exit 0)
              → sign D
              → release D
~~~

Every digest matches, yet the flow **violated security criteria**. Mitigation: enforce scanner exit codes/policy verdicts and fail closed; artifact consistency alone does not make an image releasable.

## 17. CI Authorization and Securing the Pipeline's Own Supply Chain

### 17.1. Protect Git Source and Workflows

- Protect `main` with required code reviews, status checks, and restricted direct pushes.
- Restrict who can edit `.github/workflows/release.yml` and policies.
- Pin third-party Actions by **full commit SHA**, not just version tags.
- Never allow untrusted fork PRs to push to release registries or sign production images.
- Use protected environments/approvals when publishing production releases.
- Scope token permissions per job; the demo combines `contents: read`, `packages: write`, and `id-token: write` in one job for readability, whereas production can split build/quarantine from sign/publish.

### 17.2. Signing Authority Is Not Build Authority

A CI runner may **build candidates** without holding permission to **sign releases**. Role separation limits the risk of failed or unapproved builds ever receiving a production signature.

| CI Role | Needed Permissions | Should Never Hold |
| --- | --- | --- |
| Source test job | Read source, test dependencies | Registry release push, signing OIDC |
| Candidate build job | Push candidate namespace, read base registry | Release tag writes, production deployment |
| Scan/policy job | Read candidate by digest, access scanner/policy | Private signing keys |
| Signing job | OIDC/signing identity and signature write, **post-gates only** | Arbitrary untrusted input execution |
| Promotion job | Set immutable release tag only after approval | Rebuild or mutate arbitrary images |
| Deployment job | Pull approved `image@digest`, deploy permission | Registry push/overwrite rights |

**Note:** this permission split is an architectural guide. GitHub Actions/GHCR scoping has platform specifics; not every system configures per-package permissions identically. Verify actual IAM/platform behavior.

### 17.3. Signer Identity Must Match the Release Workflow

With keyless Sigstore, certificate identity includes repo, workflow path, and ref:

~~~text
https://github.com/example-org/same-artifact-demo/.github/workflows/release.yml@refs/heads/main
~~~

If the release workflow is renamed, moved across branches, or moved to another repository, update verification policies through review. Never set `--certificate-identity-regexp=.*` to bypass errors, as that accepts signers outside approved release workflows.

### 17.4. Build Arguments, Secrets, and Published Metadata

- Never pass tokens/passwords via Dockerfile `ARG`/`ENV` or CLI flags.
- Use BuildKit secrets and CI secret management controls.
- With provenance `mode=max`, **audit published metadata carefully** since build arg values may appear.
- SBOMs/provenance can expose source paths, revisions, or private package inventories; align registry visibility with policy.
- Never expose credentials in test failure screenshots, logs, exception messages, or pipeline summaries.

### 17.5. Policy Exceptions Also Need a Lifecycle

A CVE waiver needs: owner, rationale, artifact/version scope, risk rating, expiration date, compensating controls, and approver. Never add repo-wide permanent ignore rules just to turn a scanner green.

When CVE severity, advisories, or exploitability shift, re-evaluate exceptions. Automatically granting waivers inside CI upon scanner failure subverts the security gate.

## 18. Controlling Dependencies, Cache, and Reproducibility

**Build once** prevents "test A, publish B" within a single release run. It **does not replace reproducible builds** and does not guarantee clean source.

### 18.1. Inputs That Can Vary Between Builds

| Input | Risk When Unpinned | Control |
| --- | --- | --- |
| `FROM image:latest` | Base image drifts across builds | Pin base image `@sha256:` per platform policy |
| OS package installation | Package repo serves newer versions | Package pinning / snapshot repositories |
| Go/npm/pip/Maven deps | Dependency resolution shifts | Lockfiles, checksum verification |
| BuildKit/frontend version | Produces different output | Record toolchain/Buildx/BuildKit versions |
| Compiler/linker flags | Alters binary/CPU compatibility | Controlled build parameters |
| `SOURCE_DATE_EPOCH`/timestamps | Non-deterministic metadata | Intentional reproducibility settings |
| Build cache | Stale or differing steps | Verify cache provenance; never treat cache as trust proof |
| Architecture | amd64 and arm64 differ in ELF/layers | Per-platform testing and SBOM |
| Secrets/CI env | Can alter build behavior | Secret mounts; avoid embedding in artifact |

Distinguish **digest reproducibility** from **release artifact identity**. Even a non-reproducible build can still be consistently tested, signed, and deployed **by its exact digest**; conversely, a reproducible build deployed via mutable tag still suffers TOCTOU.

### 18.2. Cache Is Not a Release Artifact

`docker buildx` caches steps for speed. Cache can be shared across CI jobs per policy, yet:

- Scan/test verdicts apply to an **image digest**, never a "cache key".
- BuildKit cache layers may be reused even when new workflow inputs change; verify build correctness.
- Never run `docker buildx prune` to solve a release digest mismatch.
- A local `:candidate` image lingering on a runner does not prove registry `:candidate` still points to it.

## 19. Post-Release Runtime Verification and Monitoring

Pipelines prove an image **passed tests** in CI, yet production monitoring remains vital to catch runtime faults:

- Application startup probes and readiness checks.
- HTTP 5xx rates, latency, throughput, and worker queue lag.
- CPU throttling, memory/OOMs, disk pressure, and image pull failures.
- TLS/certificates and secret/config readiness.
- Database migration state and connection pools.
- Image drift: detecting workloads running an unallowlisted image digest.
- Autoscaling, replica placement, and rollout failures.
- Anomalies in signatures, registry objects, or overwritten tags.

### 19.1. Release Ledger: Minimum Record

~~~yaml
release_id: "rel-42"
source_revision: "FULL_GIT_SHA"
image: "ghcr.io/example-org/same-artifact-demo"
image_digest: "sha256:REAL_64_HEX_REQUIRED"
platforms_tested:
  - linux/amd64
ci_run_id: "GITHUB_RUN_ID"
source_tests: PASS
image_smoke: PASS
vulnerability_gate: PASS
signature_identity: "github.com/example-org/same-artifact-demo/.github/workflows/release.yml@refs/heads/main"
promotion_digest_matches: true
deployed_digest: "sha256:REAL_64_HEX_REQUIRED"
~~~

This is **illustrative data, not self-authenticating evidence**. Real release ledgers need tamper-evident storage or signed attestations, strict verdict edit controls, preserved logs/artifacts, and protected deployment manifests.

### 19.2. A Passing Scan Is Not Permanent

Digest D stays immutable while advisory databases evolve. Operations should **rescan currently deployed digests**, open incident/remediation tracking per risk level, and rebuild cleanly when needed. Never mutate a signed image D; produce D2 and send it through the same test/scan/sign/publish pipeline.

## 20. Thought Exercises and Intentional Failure Cases

### 20.1. Scenario A: Scanner and Signer Use Two Different Tags

~~~text
scan ghcr.io/team/api:candidate-123
sign ghcr.io/team/api:stable
~~~

**Flaw:** zero proof both tags point to the same digest at check time. **Fix:** capture digest D from build output, then scan and sign `image@D` directly.

### 20.2. Scenario B: Source CI Green Yet Binary Fails on Target CPU

~~~text
go test ./... on amd64 PASSes
multi-platform image includes linux/amd64 + linux/arm64
arm64 fails with exec format error
~~~

**Flaw:** source tests do not validate the ARM64 image artifact. **Fix:** per-platform smoke/integration tests on `image@D` and inspect ELF/manifest metadata.

### 20.3. Scenario C: Scanner Unavailable with `continue-on-error` Set

~~~yaml
- name: Security gate
  continue-on-error: true
  run: docker scout cves --exit-code "registry://$REF"
~~~

**Flaw:** scanner errors or failing verdicts still let the pipeline sign and publish. **Fix:** remove `continue-on-error`, classify ERROR/UNKNOWN, and fail closed.

### 20.4. Scenario D: Digest Changes on Promotion While Signature Still Verifies Source

~~~text
Source digest D1: cosign verify PASS
Destination digest D2: differs from D1
Destination release tag: points to D2
~~~

**Flaw:** a signature on D1 proves nothing about D2 being signed/tested. **Fix:** copy using tools preserving manifest/index bytes and sign/verify destination metadata; if D2 genuinely differs, treat it as a new artifact needing fresh evaluation.

### 20.5. Scenario E: Candidate Signed Before Vulnerability Gate Fails

Signing before scanning lets policies checking only signatures accept a failing candidate. **Fix:** run production signing strictly downstream of all mandatory gates, and enforce identity/workflow/claim checks in deploy policy.

### 20.6. Scenario F: Static Release Tag with Concurrent Workflows

Two passing builds D1/D2 both push `:production`, making the active release depend on push timing. **Fix:** immutable versioned release tags, concurrency guards, release approvals, deploy `@D`; never make a mutable tag the sole deployment source.

## 21. Pre-, Mid-, and Post-Release Checklists

### 21.1. Pre-Build

- [ ] Git branch/source commit reviewed and protected.
- [ ] Workflow/third-party action versions pinned and managed.
- [ ] Untrusted branches never run with production push or signing rights.
- [ ] Base image/dependencies pinned and lockfiles controlled.
- [ ] Policies defined for CI source tests, Dockerfile checks, and secret exposure checks.
- [ ] Candidate and release registry IAM separated where feasible.
- [ ] Target OS/arch/platform coverage defined.
- [ ] Build secrets come from a secret manager, never `ARG`/`ENV`.
- [ ] SBOM/provenance detail level aligned with privacy policy.

### 21.2. Post-Candidate Build

- [ ] **One** build output pushed as candidate with full digest D.
- [ ] CI captures D from Buildx metadata/action output rather than inferring from tags/Git SHAs.
- [ ] Registry contains expected OCI platform manifest/index.
- [ ] Container smoke test runs against **pushed** `image@D` without rebuilding.
- [ ] Integration tests (if needed) also run `image@D`.
- [ ] Scanner reads `registry://image@D`.
- [ ] Scanner errors and policy violations **block release**.
- [ ] SBOM/provenance match the exact artifact, and builder/source metadata are evaluated.
- [ ] Per-platform tests/scans pass policy for all supported platforms.
- [ ] License/secret/compliance gates not omitted just because a demo checks CVEs.
- [ ] CI records test results, scanner version/policy, and digest.

### 21.3. Signing and Publishing

- [ ] Sign image D only after all mandatory gates PASS.
- [ ] Signer uses OIDC/managed keys per policy; no private keys in Git.
- [ ] `cosign verify` confirms exact issuer, identity/key, and digest D.
- [ ] Separate signed attestations created if admission policy demands them.
- [ ] Release tag created solely from **artifact D**, without rebuilding.
- [ ] Promotion metadata digest and registry-resolved tag digest **both equal D**.
- [ ] OCI signatures/referrers synced during mirror/copy and re-verified at destination.
- [ ] Mutable `:latest` never used as the sole release reference.
- [ ] Protected environments/approvals and audit trails exist for publishing.

### 21.4. Deployment and Operations

- [ ] Deployment manifest specifies verified `image@sha256:D`.
- [ ] Admission/pre-deploy policy fails closed on unsigned or wrong-identity images.
- [ ] Runtime image reference reconciled against release ledger.
- [ ] Health, readiness, latency, logs, and metrics monitored.
- [ ] Rollback uses last-known-good digest alongside a DB/data migration plan.
- [ ] Deployed digests rescanned when new advisories drop.
- [ ] Artifacts, reports, signatures, SBOMs, and provenance retained per policy.

## 22. Self-Check Questions

1. **Why might the same commit produce different images?** Base images, packages, metadata, compilers, build args, and timing can change.
2. **Why push a candidate before scanning?** To obtain the artifact's real OCI digest in the registry.
3. **What is the trustworthy source for capturing a digest after Buildx push?** Build metadata `containerimage.digest` or action output.
4. **How do digests and tags differ?** A digest is content-addressed identity; a tag is a mutable named pointer.
5. **Is a Git SHA an OCI digest?** No.
6. **Does a local image ID always equal the registry image digest?** No; it is usually the config digest.
7. **Why carry `image@sha256:D` end to end?** To bind every test, scan, signature, and deploy to the exact same artifact.
8. **Do source unit tests prove the pushed image runs?** No.
9. **Does `docker run image@D` test the final image?** Yes within test/runtime scope, if D is the pushed artifact.
10. **Where should you check the test container's entrypoint?** Image config and runtime container; avoid overrides that test something other than the app.
11. **What does `registry://` do in the scanner?** Reads the artifact from the registry instead of preferring a local copy.
12. **How does a scanner report differ from a release gate?** A gate must fail the pipeline per policy rather than merely printing a CVE list.
13. **What does `--only-fixed` mean in Scout?** Filters strictly to CVEs with a scanner-identified fix.
14. **Is a scan showing zero high CVEs sufficient to release?** No; tests, trust, licenses, secrets, compliance, and environment checks also apply.
15. **Can a scanner timeout error count as PASS?** No; fail closed.
16. **With a two-platform image, is scanning/testing amd64 alone enough?** Not if arm64 is also a release target.
17. **What does a BuildKit SBOM provide?** Software component inventory within scan scope.
18. **What does provenance describe?** Source, materials, builder, and build process per schema.
19. **Is provenance JSON automatically signed by a trusted signer?** Not necessarily.
20. **What risk does provenance `mode=max` carry?** It can expose build-arg values and Dockerfile details in metadata.
21. **How should credentials be passed in a build stage?** BuildKit secret mounts, never `ARG`.
22. **Why sign after scanner/policy gates?** Avoid issuing release signatures to unapproved candidates.
23. **What must keyless `cosign verify` validate?** Exact digest, certificate identity, OIDC issuer, and trust chain.
24. **Does a valid signature prove an image has no CVEs?** No.
25. **How does a signed SBOM attestation differ from an image signature?** It signs a separate predicate/statement beyond the image signature.
26. **What does `docker buildx imagetools create` do?** Creates tags/manifests from existing registry artifacts without running a Dockerfile rebuild.
27. **Why can `--prefer-index=false` matter?** Prevents wrapping a single-platform manifest into a new index with a different digest.
28. **Should promotion be assumed to preserve digests?** No; verify both metadata and registry-resolved digests.
29. **When can mirroring change a digest?** When converting media types/indexes/annotations or recompressing layers.
30. **Do signatures automatically follow an image copied to another registry?** Do not assume so; copy and re-verify referrers explicitly.
31. **If destination digest differs from source digest, what should happen?** Block and evaluate the new artifact or fix the copy mechanism.
32. **What do immutable release tags help prevent?** Overwrites/package mix-ups; deployments should still pin digests.
33. **What is TOCTOU in this pipeline?** Checking A then running B because a tag moved between the two steps.
34. **Does Compose verify Cosign signatures by default?** No; enforce via an external gate/admission check.
35. **Is a container's `docker inspect .Image` the registry index digest?** Usually no; it is the local image config ID.
36. **What should rollbacks use?** Last-known-good immutable digest along with release evidence.
37. **Can source tests and image tests be split into separate jobs?** Yes, provided artifact tests consume the exact built digest.
38. **Why does GitHub Actions need `id-token: write`?** To request an OIDC identity token for keyless signing.
39. **Why prohibit signing from forks or unapproved branches?** It weakens signer identity/trust policy boundaries.
40. **Is a GitHub Action version tag sufficient dependency pinning?** Production should pin reviewed full commit SHAs.
41. **Why place the scanner upstream of signing/publishing in the DAG?** So gate failures stop unapproved artifacts from being signed or released.
42. **Does today's clean scan stay valid after new CVEs emerge?** No; rescan deployed artifacts regularly.
43. **Does a signed multi-platform index mean every platform was tested?** No.
44. **Why must provenance `subject` match the digest?** Prevents applying another artifact's claims.
45. **What pattern should you remember?** Build once, freeze digest, test/scan/verify same digest, sign, promote without rebuild, deploy by digest.

## 23. Official References

- [Docker Docs – Docker Build GitHub Actions](https://docs.docker.com/build/ci/github-actions/): overview of build, push, tags, actions, and CI workflows.
- [Docker Learn – Build a trusted container delivery pipeline](https://docs.docker.com/learn/content/build-a-trusted-delivery-pipeline/): candidate → policy → Cosign sign/verify → release tag by digest (2026 doc).
- [Docker Docs – Build with multiple platforms](https://docs.docker.com/build/building/multi-platform/): image indexes, QEMU/native/cross-compilation.
- [Docker Docs – Multi-platform GitHub Actions](https://docs.docker.com/build/ci/github-actions/multi-platform/): matrices/platform builds and manifest merging.
- [Docker Docs – Test before push](https://docs.docker.com/build/ci/github-actions/test-before-push/): source/build test workflows vs. post-push image smoke tests.
- [Docker Docs – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--push`, `--metadata-file`, provenance/SBOM flags.
- [Docker Docs – docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): manifest/index digests and provenance/SBOM templating.
- [Docker Docs – docker buildx imagetools create](https://docs.docker.com/reference/cli/docker/buildx/imagetools/create/): index carbon copies, `--prefer-index`, metadata output.
- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): SLSA provenance, SBOM, image store/exporters.
- [Docker Docs – Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): `mode=min/max`, schemas, and metadata exposure.
- [Docker Docs – SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): SPDX and scan scope.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts instead of `ARG`/`ENV`.
- [Docker Docs – Docker Scout CVEs CLI](https://docs.docker.com/reference/cli/docker/scout/cves/): `registry://`, `--only-severity`, `--only-fixed`, `--exit-code`.
- [Docker Docs – Docker Scout policy](https://docs.docker.com/reference/cli/docker/scout/policy/): policy evaluation and exit codes.
- [Docker Docs – Vulnerability analysis](https://docs.docker.com/scout/explore/analysis/): SBOM, CVE matching, and advisory updates.
- [Sigstore – Cosign signing quickstart](https://docs.sigstore.dev/quickstart/quickstart-cosign/): signing container images by digest.
- [Sigstore – Verify signatures](https://docs.sigstore.dev/cosign/verifying/verify/): issuer, certificate identity, payload digest.
- [Sigstore – Verify attestations](https://docs.sigstore.dev/cosign/verifying/attestation/): signed predicates/in-toto.
- [OCI – Image specification](https://github.com/opencontainers/image-spec): manifests/indexes/digests/content addressing.
- [OCI – Distribution specification](https://github.com/opencontainers/distribution-spec): registry API, manifests, and referrers.

**Model to remember:** **Never release "the same commit"—release "the same OCI artifact digest".** Standard pipeline: **build once → push candidate → freeze digest D → test `image@D` → scan `registry://image@D` → verify SBOM/provenance and security policy → sign and verify `image@D` → attach release tag without rebuilding → verify promoted digest still equals D → deploy and roll back by `image@D`.** Tags are merely names; passing scans have limits and age out; signatures alone do not prove tests passed; the digest is the bridge tying all evidence to **the exact final package verified**.
