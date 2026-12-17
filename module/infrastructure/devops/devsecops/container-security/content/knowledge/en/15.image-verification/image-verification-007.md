# Reading Provenance to Correlate Source Code, Builder, and Inputs

> **Chapter:** Image Verification  
> **Lesson:** Reading provenance to correlate source code, builder, and inputs  
> **Context:** `DEVSECOPS_CONTAINER_SECURITY` — protecting containers from image build and distribution, vulnerability scanning, SBOMs, and image signing/verification to Kubernetes policies and runtime monitoring. This lesson dives deep into **reading and evaluating image build origin evidence (build provenance)** to know which exact source code produced an image, by which builder, with which parameters and dependencies.

## 1. Problem: Is a Signed Image Guaranteed to Come from Approved Source?

Suppose a pipeline releases an image:

```text
registry.example.invalid/team/orders-api:v2.7.3
```

Operators already scanned for vulnerabilities and verified a signature. Yet critical questions remain:

- Which exact digest is the pulled image? Could tag `v2.7.3` have been repointed to another manifest?
- Was the image built from a **reviewed commit** on a protected release branch, or from a commit controlled by a pull request author?
- Who operates the builder? Is it an isolated, organization-permitted runner, or a machine self-declaring the name "trusted-builder"?
- Which Dockerfile, build target, build arguments, base image, toolchain, and dependency sources participated in the build?
- Is the evidence describing the build **signed/authenticated** and strictly bound to the exact deployed digest?

A signature tells you someone confirmed the signed data with an identity/key per policy. **A valid signature does not automatically prove clean source code, a trustworthy builder, or intended dependencies.** To verify origin, you need a *provenance attestation* and a policy that reads and validates its contents.

**Objectives after this lesson**

1. Distinguish image digests, signatures, provenance, SBOMs, vulnerability scans, and other attestations.
2. Read an **in-toto Statement / SLSA Build Provenance** covering `subject`, `predicateType`, `buildDefinition`, and `runDetails`.
3. Correlate **source commit**, repository, branch/ref, and workflow against an independent release record.
4. Correlate **builder identity**, `buildType`, build parameters, and `resolvedDependencies`; understand the limits of each field.
5. Separate **cryptographic and signer-identity verification** from **source/builder/input policy evaluation**.
6. Practice inspecting simulated provenance JSON, checking invariants, and testing failure cases; then apply online verification flows once real images and attestations are available.
7. Outline a verification gate prior to image promotion or Kubernetes deployment.

**Prerequisites:** familiarity with Git commits/refs, OCI images, tags/digests, CI pipelines, and basic CLI usage. Offline labs require Bash + `jq`; real-registry labs require an image with a provenance attestation, compatible verification tooling, and registry access. All `example.invalid` domains and hashes in JSON examples are **synthetic** data, not valid signed attestations.

## 2. Four Types of Evidence That Must Not Be Equated

| Element | Question Answered | Does Not Automatically Prove |
| --- | --- | --- |
| **OCI image digest** | Which exact manifest/index is referenced? | Who created it or how the build ran |
| **Image signature** | Is the content/digest signature valid under a trusted key or identity? | Which source commit or dependencies were used |
| **Build provenance attestation** | How does the builder assert this image was built, and from what sources and inputs? | That code has no flaws, or that all claims remain trustworthy if the builder was compromised |
| **SBOM** | Which packages/components are described as present in the artifact? | The build process, builder operator, or that no packages were missed |
| **Vulnerability/secret scan** | What did the scanner find per its DB version and rules? | Trustworthy origin or absence of undiscovered risks |

An image can carry valid provenance while using an outdated base image; another can pass CVE scans with "0 critical" while lacking provenance. Robust DevSecOps controls require **multiple layers**: digest and origin, builder authority, SBOMs, scanning, signature verification, and deployment policies.

## 3. Chain of Trust: From Source Code to Deployed Image

```mermaid
flowchart TD
    A["Git repository + approved commit"] --> B["Pipeline / Build definition"]
    E["Base image + toolchain + dependencies"] --> B
    B --> C["Permitted builder"]
    C --> D["Image manifest/index @sha256"]
    C --> F["SLSA provenance Statement"]
    F --> G["Sign / package attestation (DSSE, Sigstore...)"]
    G --> R["Registry / attestation store"]
    D --> R
    R --> V["Verifier: signature + signer + subject"]
    A --> P["Expected policy from release record"]
    E --> P
    C --> P
    V --> H["Read predicate and evaluate against policy"]
    P --> H
    H -->|"PASS"| K["Allow promote/deploy by digest"]
    H -->|"FAIL / UNKNOWN"| Q["Block or route to review queue"]
```

**Rule:** the release record, policy source, or builder allowlist **must be independent of the provenance JSON being checked**. If you read `expected_commit` from the provenance and compare provenance against it, the check always trivially matches without proving anything.

Three layers of every decision:

1. **Integrity/identity:** verify signature, certificate/key, trust root, signer identity, and binding to the artifact.
2. **Content/semantics:** parse SLSA provenance fields per exact version; check types, source commit, builder, inputs, and coverage limits.
3. **Authorization/policy:** decide which builders, workflows, branches, and dependencies may produce images for a given environment.

Never treat **successful JSON parsing** as **successful provenance verification**.

## 4. Common Data Layers: OCI, DSSE, in-toto, SLSA

An attestation does not necessarily sit as a bare `provenance.json` file:

```text
OCI registry
  └── image index/manifest + digest (artifact subject)
      └── attestation stored per registry/tool mechanism
          └── signature + identity evidence / bundle (if present)
              └── DSSE envelope (potentially base64-encoded payload)
                  └── in-toto Statement
                      ├── _type
                      ├── subject (image digest)
                      ├── predicateType (SLSA provenance version)
                      └── predicate
                          ├── buildDefinition
                          └── runDetails
```

**OCI:** stores and distributes manifests, image indexes, blobs, and linked artifacts. Tags can change; digests bind specific content. When asking "which image is attested?", compare against the **manifest/index digest** actually used by deployment.

**DSSE (Dead Simple Signing Envelope):** signing format pairing a typed payload (`payloadType`) with signatures. `payload` is typically base64-encoded. Decoding it to inspect contents **does not verify the signature**. Use a trusted verifier to validate the envelope/bundle first, then pass the verified Statement to the policy engine.

**in-toto Statement:** wrapper binding one or more attested subjects (`subject`) to an assertion type (`predicateType`) and body (`predicate`).

**SLSA Build Provenance:** a predicate type describing a build output's origin. This lesson uses SLSA provenance v1 with `predicateType: https://slsa.dev/provenance/v1`. Some legacy pipelines emit predicate v0.2 with different field names; **never misparse** the two versions together.

**Note:** not every tool stores attestations via identical registry mechanisms or outputs identical JSON to `stdout`. Record exact versions of `cosign`, `gh`, and actual schemas before writing automated filters.

## 5. Guide to Reading SLSA Provenance v1 Fields

Core structure:

```text
Statement
├─ _type                         https://in-toto.io/Statement/v1
├─ subject[]                     output artifacts, each with digest
├─ predicateType                 https://slsa.dev/provenance/v1
└─ predicate
   ├─ buildDefinition
   │  ├─ buildType               how to interpret build interface
   │  ├─ externalParameters      caller-supplied inputs (not implicitly trusted)
   │  ├─ internalParameters      builder-platform-set parameters
   │  └─ resolvedDependencies[]  resolved inputs, as recorded by builder
   └─ runDetails
      ├─ builder.id              identity/mode of the builder platform
      ├─ metadata                invocationId, startedOn, finishedOn, ...
      └─ byproducts              secondary outputs or extra proofs (if any)
```

| Field | Required Interpretation | Common Mistake |
| --- | --- | --- |
| `subject[].name` | Name of described output artifact | Checking name while skipping digest; mutable tags change |
| `subject[].digest` | Digest the attestation claims binds to the image | Confusing index digest with per-platform manifest digest |
| `predicateType` | Assertion type/version | Running a v0.2 parser on v1 data |
| `buildDefinition.buildType` | Build interface and parameter semantics | Treating a URL string as a security guarantee without builder docs |
| `externalParameters` | Repository/ref, target, Dockerfile path, build args... *per build type* | Trusting arbitrary caller-supplied values without policy checks |
| `internalParameters` | Platform-set parameters if present | Assuming reliable even when builder is untrusted |
| `resolvedDependencies[]` | Sources resolved to commits, base images, toolchains, other inputs *if known* | Treating an empty array as proof of zero dependencies |
| `runDetails.builder.id` | Identity/variant of the responsible build platform per spec | Confusing with Linux UID, self-set runner name, or cert signer |
| `runDetails.metadata` | Timestamps, invocation ID, and run metadata if present | Treating JSON timestamps as self-proving signing time |
| `runDetails.byproducts` | Secondary outputs like logs/reports if recorded | Confusing with SBOM or assuming always required |

### 5.1. What Does `builder.id` Mean?

Per SLSA, `builder.id` identifies a **trusted build platform at a specific mode/configuration**, encompassing its assurance scope and provenance completeness/accuracy. Platforms offering both "developer self-run" and "isolated release" modes should use distinct builder IDs when security boundaries differ.

A URI-shaped value does not automatically prove the platform exists or operates securely. Trust it only when:

- Provenance was **signed/verified** by an identity tied to an approved builder.
- Documentation covers the builder ID, owner, isolation guarantees, data collection, and source controls.
- The builder ID allowlist is reviewed; never accept arbitrary builder IDs injected by pipeline scripts or PR authors.
- The same builder ID is never shared across weak and strong modes if that invalidates assurances.

**Signer identity** verified via key/certificate and **`builder.id`** inside the payload are two signals that must be **bound together** by policy. If an attacker can self-sign a JSON file containing a "trusted" builder ID, string-matching `builder.id` is pointless.

### 5.2. How Do `externalParameters` and `resolvedDependencies` Differ?

Suppose a caller requests checking out `main`:

```text
externalParameters.ref = refs/heads/main
```

That is **intent/input**. A branch pointer can move between runs. A resolved dependency pinned to a specific Git commit reveals **the source revision observed by the builder**, e.g.:

```text
resolvedDependencies[].uri = git+https://github.com/acme/orders-api@refs/heads/main
resolvedDependencies[].digest.gitCommit = 1111111111111111111111111111111111111111
```

Verifiers must match this commit against the **approved commit in the release record**, not merely check `ref == main`. Also check the build type defining how source fields are encoded; no universal standard forces every vendor to use identical JSON keys in `externalParameters`.

A dependency can be a base image, compiler, SDK, Git submodule, script, package, or cache. **Absence of a dependency in provenance does not prove it was unused**; coverage depends on the builder and build type. When policy mandates digest-pinned base images, validate corresponding data, potentially combining SBOMs, Dockerfiles, and build metadata.

## 6. Sample JSON: An SLSA Provenance Statement for Learning to Read Fields

Below is a **synthetic, unsigned Statement**. Hashes are training values; `example.invalid` is not a real service. Use this structure to practice *correlating fields*, never as release evidence.

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/team/orders-api",
      "digest": {
        "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://build.example.invalid/buildtypes/oci-image-v1",
      "externalParameters": {
        "sourceRepository": "https://github.com/acme/orders-api",
        "sourceRef": "refs/heads/main",
        "dockerfile": "container/Dockerfile",
        "targetPlatform": "linux/amd64",
        "publishTo": "registry.example.invalid/team/orders-api"
      },
      "internalParameters": {
        "workerPool": "isolated-release"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/acme/orders-api@refs/heads/main",
          "digest": {
            "gitCommit": "1111111111111111111111111111111111111111"
          }
        },
        {
          "uri": "pkg:docker/alpine@3.21?arch=amd64",
          "digest": {
            "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
          }
        },
        {
          "uri": "https://build.example.invalid/toolchains/buildkit",
          "digest": {
            "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://build.example.invalid/builders/isolated-release-v1"
      },
      "metadata": {
        "invocationId": "orders-release-build-0042",
        "startedOn": "2026-12-14T03:00:00Z",
        "finishedOn": "2026-12-14T03:04:30Z"
      }
    }
  }
}
```

**Reading layer by layer:**

1. `subject[0].digest.sha256` identifies the asserted output image. In real checks, match against an **independent digest** from the registry and release/deployment—never take the expected digest from this JSON.
2. `externalParameters.sourceRepository` and `sourceRef` show which repo and branch the pipeline requested. They do not prove the commit itself.
3. The Git dependency records commit `1111111111111111111111111111111111111111`. Compare it with the approved release and confirm the tree at that commit contains reviewed Dockerfile/CI configs.
4. `buildType` defines how to interpret external parameters; here it is a **made-up illustrative URI**, not an official BuildKit attestation.
5. `builder.id` states `"isolated-release-v1"`; compare against allowlists and signer identity—**a label does not make a builder trustworthy**.
6. The base image dependency records a fixed digest. Know whether it is the **platform-specific manifest digest** or a multi-arch index digest before comparing.
7. `metadata` supplies IDs and timestamps for tracing logs/CI audits; timestamps are only as trustworthy as the builder's guarantees.

**What cannot yet be asserted:** who signed, whether the signature is valid, whether the builder was truly isolated, whether the Git commit exists, whether dependencies are complete, or whether the image is safe. The sample JSON **contains no DSSE envelope or Sigstore bundle**.

## 7. How to Correlate the Three Questions of This Lesson

### 7.1. Source Code: "Built from Which Exact Commit?"

Retrieve expected source from an independent release record or approval system: repository, full commit SHA, ref, and allowed workflow. Then:

1. Verify the provenance signature is valid and binds the exact subject digest.
2. Identify **how the build type encodes source** (in `externalParameters` and `resolvedDependencies`).
3. Locate the Git dependency with matching repo URI and `digest.gitCommit` matching the approved SHA.
4. Check ref/workflow per policy: release builds from `refs/heads/main` or protected tags, never untrusted PRs.
5. If submodules, checkout scripts, or generated code exist, assess additional dependencies/inputs used by the builder.
6. Correlate CI invocation ID with separately stored build logs; when needed, check the source tree at that commit for matching Dockerfile and pipeline definitions.

**Insufficient:** looking only at `sourceRepository`; looking only at a tag name; or matching `main` branch without pinning the commit. A branch is a mutable pointer.

### 7.2. Builder: "Who Built the Image and With What Guarantees?"

Check at least:

- Whether signer key/certificate identity and OIDC issuer (if keyless) match the approved workflow/build service identity.
- Whether `runDetails.builder.id` matches an **allowlisted builder ID** reflecting the secure build mode.
- Whether `buildDefinition.buildType` has a governed definition documenting external parameter semantics and which inputs the builder captures.
- Whether the build runner/service isolates untrusted sources from releases without exposing registry push tokens, Docker host sockets, or secrets.
- Whether invocation ID and timestamps correspond to a real run in CI logs/audits.
- Which provenance fields come from the **builder control plane** vs. caller-supplied pipeline scripts that could be manipulated.

**Insufficient:** seeing `builder.id` start with a familiar URL. If the signer is untrusted or compromised, self-declared contents can be spoofed.

### 7.3. Inputs: "Are Dockerfile, Base Image, and Dependencies Correct?"

Enumerate real inputs per build type:

| Group | What to Correlate | Independent Expected Source |
| --- | --- | --- |
| Source | Repo URI, commit digest, checkout/config ref | Release record, protected branch, Git server |
| Dockerfile/config | Path and content at commit; build context | Git tree at approved commit |
| Build target | Platform, target stage, build args affecting output | Release config, build matrix |
| Base image | Resolved digest; matching OS/arch | Approved base image catalog, lock/release metadata |
| Toolchain | Builder image, compiler, package manager, plugin versions | Builder documentation and allowlist |
| Dependencies | Resolved inputs, lockfiles, package digests if recorded | Lockfiles, SBOMs, package policies |
| Secrets/network | Permissions allowed during build | CI policy, secret broker, and network logs |
| Cache | Did the builder use cache affecting outputs? | Builder guarantees and cache policy |

For example, a build command passing `--build-arg BASE_TAG=latest` without recording its resolved digest or full dependency fails a "base image must be digest-pinned" policy. Likewise, discrepancies between SBOM packages and `resolvedDependencies` warrant checking **coverage of both sources** rather than assuming one is wrong.

**Secret warning:** SLSA provenance can expose external parameters and URIs. Never pass tokens, passwords, or secret values in parameters, URIs, or attestations; treat provenance as data that may be shared alongside the image.

## 8. Signature, Identity, and Content: Verification Order

Minimum order for a release gate:

```text
1. Resolve/pin image digest independently
          |
2. Fetch attestation for that exact digest
          |
3. Verify signature / bundle / trusted root / signing identity
          |
4. Check subject matches digest and predicate type/version matches
          |
5. Parse SLSA v1 per buildType
          |
6. Correlate source commit + builder.id + inputs against independent policy
          |
7. Check scan/SBOM/other signature rules and evaluate exceptions
          |
8. PASS → promote/deploy by digest; FAIL/UNKNOWN → block or review
```

With **keyless Sigstore**, verify certificate identity, OIDC issuer, trust chain/evidence, and transparency data appropriate to the verification mode. The certificate subject identifies who signed the attestation; it does not automatically equal a commit or builder ID. Offline verification requires governed trust roots and matching bundles—never infer trust just by decoding JSON.

With **key-based signing**, ensure public keys arrive via a trusted channel and check key scope. A public key fetched from the same repository an attacker can alter together with provenance **is not an independent trust anchor**.

**Rejection rule:** missing attestation, invalid signature, non-allowlisted signer, subject digest mismatch, unsupported predicate, commit/builder mismatch, or missing evidence for critical inputs must yield an explicit status. Never silently pass because "CVE scan passed".

## 9. Lab A — Reading Simulated Provenance with `jq`

**Objective:** learn how to extract and compare fields in SLSA provenance v1. This is a **JSON content-reading lab**, not a cryptographic verification lab. Runs on Linux/macOS or Bash with `jq 1.6+`; requires no registry access or cloud credentials.

### Step 1 — Create Sample File

Copy the JSON from Section 6 **verbatim** into `provenance-sample.json` in your lab environment. For this illustrative lesson, hash strings are already synthetic 64/40-hex values. Check syntax:

```bash
jq empty provenance-sample.json
jq -r '._type, .predicateType' provenance-sample.json
```

**Expected:** `jq empty` exits 0; the next two lines print in-toto Statement v1 and SLSA provenance v1.

### Step 2 — Summarize Subject, Source, Builder, and Inputs

```bash
jq '{
  subject: [.subject[] | {name, digest}],
  predicateType: .predicateType,
  buildType: .predicate.buildDefinition.buildType,
  externalParameters: .predicate.buildDefinition.externalParameters,
  sourceDependencies: [
    .predicate.buildDefinition.resolvedDependencies[]
    | select(.uri | startswith("git+"))
  ],
  otherDependencies: [
    .predicate.buildDefinition.resolvedDependencies[]
    | select(.uri | startswith("git+") | not)
  ],
  builderId: .predicate.runDetails.builder.id,
  invocationId: .predicate.runDetails.metadata.invocationId
}' provenance-sample.json
```

**Expected:** one subject image digest, one Git dependency, two other dependencies (base image, toolchain), one builder ID, and one invocation ID.

### Step 3 — Supply Expected Values from a Release Record

In this lab, values are set manually **strictly to simulate independent policy data**. In production, they must come from a protected release manifest/approval record, never read back from the provenance itself.

```bash
EXPECTED_IMAGE_SHA="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
EXPECTED_GIT_SHA="1111111111111111111111111111111111111111"
EXPECTED_SOURCE_URI="git+https://github.com/acme/orders-api@refs/heads/main"
EXPECTED_BUILDER="https://build.example.invalid/builders/isolated-release-v1"
EXPECTED_BUILD_TYPE="https://build.example.invalid/buildtypes/oci-image-v1"
```

Apply them as a minimal policy check:

```bash
jq -e \
  --arg image "$EXPECTED_IMAGE_SHA" \
  --arg commit "$EXPECTED_GIT_SHA" \
  --arg src "$EXPECTED_SOURCE_URI" \
  --arg builder "$EXPECTED_BUILDER" \
  --arg buildType "$EXPECTED_BUILD_TYPE" \
  '
  ._type == "https://in-toto.io/Statement/v1"
  and .predicateType == "https://slsa.dev/provenance/v1"
  and any(.subject[]; .digest.sha256 == $image)
  and .predicate.runDetails.builder.id == $builder
  and .predicate.buildDefinition.buildType == $buildType
  and .predicate.buildDefinition.externalParameters.sourceRef == "refs/heads/main"
  and any(.predicate.buildDefinition.resolvedDependencies[];
    .uri == $src and .digest.gitCommit == $commit)
  ' provenance-sample.json
```

**Expected:** prints `true` and exits 0. This checks *whether fields match the simulated policy*, not authentic origin.

### Step 4 — Verify Negative Cases and FAIL States

Create a copy deliberately altering `builder.id` inside the lab:

```bash
jq '.predicate.runDetails.builder.id =
    "https://build.example.invalid/builders/untrusted"' \
  provenance-sample.json > provenance-bad-builder.json

jq -e --arg expected "$EXPECTED_BUILDER" \
  '.predicate.runDetails.builder.id == $expected' \
  provenance-bad-builder.json
```

**Expected:** prints `false` and exits non-zero. Modifying a validly signed JSON file would also break **signature verification** because signed content changed; this lab simulates only the semantic check layer. Never feed altered JSON into real signature verification exercises.

Test a wrong commit:

```bash
jq '.predicate.buildDefinition.resolvedDependencies[0].digest.gitCommit =
    "0000000000000000000000000000000000000000"' \
  provenance-sample.json > provenance-bad-source.json

jq -e --arg expected "$EXPECTED_GIT_SHA" \
  'any(.predicate.buildDefinition.resolvedDependencies[];
    .digest.gitCommit? == $expected)' \
  provenance-bad-source.json
```

**Expected:** `false`, non-zero exit code. In real systems, policy must also match the right repo URI and specific dependency entry; scanning an entire array for any matching SHA can be tricked by unrelated entries.

### Step 5 — Lab A Results

| Check | Expected Outcome | What Was Proven |
| --- | --- | --- |
| `jq empty` | PASS | JSON is syntactically valid |
| Subject SHA matches expected data | PASS | Payload asserts expected digest |
| Git repo + commit match | PASS | Payload asserts expected source |
| Builder ID + build type match | PASS | Payload asserts expected build mode |
| Modified builder ID | FAIL | Policy blocks alternate builders |
| Modified source commit | FAIL | Policy blocks alternate commits |
| Signature verification of sample | **Not performed / unavailable** | Sample **is unsigned**; cannot go to production |

**Completion criterion:** explain why passing Lab A is insufficient to accept an image. Safe decisions start from cryptographically verified attestations evaluated against an independent trust policy.

## 10. Lab B — Verifying Real OCI Image Provenance in GitHub Actions

**Objective:** illustrate verifying an image **carrying a GitHub-backed signed build attestation**; correlate signer workflow, source, and digest. Run **only on a project image you are authorized to inspect**, with no registry delete or push actions.

**Prerequisites:**

- `gh` version supporting `gh attestation verify`, authenticated with required read permissions.
- Registry image referenced **by digest** with an issued/registered SLSA v1 GitHub Artifact Attestation supported by `gh`.
- Exact approved repository, workflow, and release commit. All variables below must come from a **trusted release record**, never from the attestation under verification.
- If attestations reside solely in the OCI registry rather than GitHub's API, use options/bundles matching that storage mode; do not assume identical publishing mechanisms everywhere.

### 10.1. Pin the Target Under Verification

```bash
# REPLACE placeholders with data from a real test image.
EXPECTED_REPO="acme/orders-api"
EXPECTED_COMMIT="1111111111111111111111111111111111111111"
IMAGE="oci://ghcr.io/acme/orders-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
```

Note: digest and commit above are **synthetic placeholders**. In a real lab, substitute values from a release manifest/trusted registry inventory. Never compare today's mutable-tag digest against last week's release digest.

### 10.2. Verify Identity and Attestation Type

```bash
gh attestation verify "$IMAGE" \
  --repo "$EXPECTED_REPO" \
  --predicate-type https://slsa.dev/provenance/v1 \
  --source-digest "$EXPECTED_COMMIT" \
  --source-ref refs/heads/main \
  --signer-workflow acme/orders-api/.github/workflows/release.yml \
  --format json
```

**When a matching trusted attestation exists**, the command exits 0 and returns verification JSON. It checks trust root/signatures and supported signer/source attributes; you still need to inspect the predicate for builder ID and critical dependencies.

**If no attestation is found:** that proves neither good nor bad intent; under strict policy, treat as **UNKNOWN/BLOCK** until explained. If the organization's signer workflow lives in a reusable workflow repository, `--signer-workflow` must match the real signing workflow's identity.

**If attestations live in OCI rather than GitHub API**, some flows need `--bundle-from-oci`. Verify exact publishing mechanics and trust model before using this flag; never fetch arbitrary bundles from untrusted sources and treat them as trusted.

### 10.3. Inspect Verified Contents

`--format json` output shape varies by `gh` version; inspect the JSON structure on your installed CLI before automating filters:

```bash
gh attestation verify "$IMAGE" \
  --repo "$EXPECTED_REPO" \
  --format json > verified-results.json

jq 'length' verified-results.json
jq '.[0] | keys' verified-results.json
```

`verified-results.json` holds **tool-verified results**, yet scripts must still check **exit code** and refuse to process outputs if the verifier fails. Never use `|| true`, `--insecure-ignore-tlog`, or bypass flags just to pass pipelines.

Next inspect Statement/predicate fields per CLI version; record:

- Exact subject digest; whether image index or single-platform manifest.
- Source repository and Git commit SHA from dependency/metadata per build type.
- Signer identity, signer workflow, and issuer from verification results.
- `builder.id`, `buildType`, `externalParameters`, and `resolvedDependencies`.
- Missing fields or pipeline-caller-controlled fields lacking builder guarantees.

**Never read `expected_commit` out of the Statement and compare against itself.** For automation, normalize verified output into an internal schema and pass only verified results plus trust identity outcomes to the policy engine.

## 11. Lab C — Verifying SLSA Attestations with Cosign

Cosign verifies attestations attached to OCI images. Example for a GitHub Actions workflow using **keyless signing**, where certificate identity and issuer are policy-managed:

```bash
# All three values must come from separate release/policy records,
# never from the unverified attestation itself.
IMAGE_REF="ghcr.io/acme/orders-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
SIGNER_ID="https://github.com/acme/orders-api/.github/workflows/release.yml@refs/heads/main"
OIDC_ISSUER="https://token.actions.githubusercontent.com"

cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "$SIGNER_ID" \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  "$IMAGE_REF"
```

**Meaning:** asks Cosign to verify the SLSA provenance attestation and match signer identity/issuer against policy. If workflow, issuer, or predicate type differs, verification fails. Workflow names and certificate identities vary by CI platform, reusable workflows, or release config; consult **approved** real identities and version-specific CLI docs.

**Important:** `cosign verify` checks **image signatures**; `cosign verify-attestation` checks **attestations**. Both can use different mechanisms and policies, and having one does not imply the other exists. Even when the command above passes, inspect `subject`, `builder.id`, `externalParameters`, and `resolvedDependencies` against organizational policy.

**Never use `cosign download attestation` and decode payloads as a substitute for `verify-attestation`.** Downloading and reading unverified attestations helps inspect structure only—it is not an authorization gate.

### 11.1. When to Choose `gh` vs. `cosign`?

| Need | Approach | What Must Be Checked |
| --- | --- | --- |
| GitHub-backed Artifact Attestations | `gh attestation verify` | Repo/owner, signer workflow, source digest/ref, bundle via API vs. OCI |
| Sigstore/Cosign keyless attestations in registry | `cosign verify-attestation` | Certificate identity, OIDC issuer, trust root, predicate type, and subject |
| Attestations signed by private key/KMS | Verifier with managed public key/KMS trust | Key ID, authorization/rotation/revocation policies, signer ownership |
| Multi-CI / multi-builder deployments | Policy engine checking **verified** JSON/metadata | Schema normalization, signer–builder mapping, complete input proofs |

No single CLI command covers every registry, signing scheme, and schema version. **The security criterion is the set of checks**, not the tool name.

## 12. Example Release Policy: Correlating Source, Builder, and Inputs

Suppose production allows only `orders-api` images built in an isolated release CI. Authorization policy can be expressed as:

```yaml
# CONCEPTUAL POLICY TEMPLATE; not configuration YAML
# directly runnable in Kyverno, OPA, or cosign.
subject:
  repository: registry.example.invalid/team/orders-api
  digest: <digest approved by release record>
attestation:
  predicateType: https://slsa.dev/provenance/v1
  signerIdentity: <approved workflow signer>
  oidcIssuer: <trusted OIDC issuer>
provenance:
  sourceRepository: https://github.com/acme/orders-api
  sourceCommit: <full approved Git commit>
  sourceRef: refs/heads/main
  builderId: https://build.example.invalid/builders/isolated-release-v1
  buildType: https://build.example.invalid/buildtypes/oci-image-v1
  requiredInputs:
    dockerfile: container/Dockerfile
    platform: linux/amd64
    baseImageDigest: <approved base image digest>
decision:
  requireCryptographicVerification: true
  denyIfSourceBuilderOrInputUnknown: true
```

Angle-bracket placeholders **must be filled from approved records**; this illustrative schema is neither an SLSA standard nor a real admission API.

### 12.1. Pipeline-Aligned Verification

Automated post-verification flow:

```text
function authorize(verifiedAttestation, approvedRelease):
    assert verifiedAttestation.signatureValid
    assert verifiedAttestation.signerIdentity is allowlisted
    assert verifiedAttestation.issuer is allowlisted
    statement = verifiedAttestation.statement
    assert statement.predicateType == SLSA_PROVENANCE_V1
    assert containsSubject(statement, approvedRelease.imageDigest)
    assert sourceCommit(statement) == approvedRelease.commit
    assert sourceRepository(statement) == approvedRelease.repository
    assert allowedBuildType(statement.predicate.buildDefinition.buildType)
    assert builderMode(statement.predicate.runDetails.builder.id) is approved
    assert allowedInputs(statement.predicate.buildDefinition,
                         approvedRelease.inputPolicy)
    assert noUnresolvedRequiredInputs(statement, approvedRelease.inputPolicy)
    return ALLOW
```

This is pseudocode. `sourceCommit()` must understand the schema of the **allowlisted `buildType`**, rather than blindly scanning for any key named `sha`. `allowedInputs()` must know which fields the builder collects and at what assurance level.

### 12.2. Three Decision Outcomes

| Outcome | Example | Response |
| --- | --- | --- |
| **ALLOW** | Valid signature/identity, exact subject digest, approved commit and builder, inputs pass policy | Permit promote/deploy by digest |
| **DENY** | Wrong signer, different source commit, unpermitted builder, out-of-policy base image | Block; open investigation event if needed |
| **UNKNOWN** | Missing attestation, incomplete data, schema parse error, verifier timeout, OCI registry error | Default block on provenance-required promotions; report reason for retry/evaluation |

**Never turn UNKNOWN into ALLOW** when production requires provenance. If exceptions exist, require an approver, expiration, and audit trail scoped strictly to the exact digest.

## 13. Reading Provenance for Multi-Architecture and Promoted Images

### 13.1. OCI Image Index and Platform Manifests

Suppose a release tag points to an OCI index holding two image manifests:

```text
orders-api:v2.7.3
      |
      +--> sha256:INDEX (tag / release reference)
               |
               +--> sha256:AMD64 (manifest linux/amd64)
               +--> sha256:ARM64 (manifest linux/arm64)
```

Attestations may attach to the **index** digest or to individual **child manifests**, depending on builder output and registry storage. **Never compare an index digest against a platform manifest digest and declare the signature/provenance fake**; know exactly which digest policy requires and how attestations map.

Illustrative criteria:

- If release manifests pin `sha256:INDEX`, attest that exact index or enforce per-child manifest policies with verified linkage to the index.
- When requiring the same source commit across platforms, verify provenance for all relevant outputs.
- If AMD64 uses base digest A and ARM64 uses base digest B, that can be a legitimate platform difference; both must still be on their respective allowlists.
- Check per-platform SBOM/scans when outputs differ; never assume one SBOM covers every architecture.

### 13.2. Promoting Images Across Registries or Environments

An artifact may be copied from a build registry to a production registry. Manifest content digests may remain identical if bytes/manifests are copied verbatim, or a tool converting manifest/media types may produce a new digest.

Therefore:

1. Determine pre- and post-promotion digests independently.
2. If the digest stays unchanged, ensure attestations/signatures copied along or remain retrievable for that subject.
3. If the digest changes, verify the relationship between original and destination artifacts and issue/promote records for the new contents per policy; **never blindly apply old attestations to a new digest**.
4. Deployment policy uses the image digest evaluated in the **destination registry**, not solely the tag verification result from the source registry.

## 14. Risks That Corrupt Verification Outcomes

### 14.1. Trusting Self-Reported Metadata

An attacker can write JSON containing:

```json
{
  "builder": "trusted",
  "sourceCommit": "approved",
  "inputIsSafe": true
}
```

Those strings are worthless unless inside an attestation **generated by an appropriate builder and signed by an appropriate signer**. Even if signed by a valid developer account, that role may lack production release authority.

### 14.2. TOCTOU with Mutable Tags

```text
T0: Verify tag prod → digest A
T1: Someone repoints tag prod → digest B
T2: Deploy tag prod → digest B
```

Verifying a tag at T0 does not protect a different digest at T2. Resolve/pin the digest, verify that digest, and deploy **that exact digest**. Admission controllers can rewrite tags to digests or block tags outright depending on policy.

### 14.3. Signed Provenance Built from an Unapproved Branch

A signer workflow may be legitimate yet accept `pull_request` inputs from a fork allowing a PR-controlled `sourceRef` parameter. Checking only signer identity while ignoring source commit/ref leaves an opening to issue validly signed provenance for unauthorized sources. Enforce **signer + builder + source + inputs**.

### 14.4. Missing Data or Inaccurate Reporting

A builder might record the Git source while omitting the Dockerfile, remote scripts, base image digest, or downloads inside `RUN`. SLSA provenance v1 does not automatically guarantee all dependencies appear; read build type and builder docs on coverage. If policy requires pinned inputs, **missing proof means UNKNOWN/DENY**, never "no risk".

### 14.5. Compromised Builder or Signer

Provenance can carry a valid signature while a compromised builder emitted false claims. Harden runners/daemons, prevent untrusted job code from altering provenance, govern keys/certificates, and monitor build services. **SLSA Build level** reflects platform requirements/guarantees when assessed and met; a JSON string claiming `"SLSA L3"` proves nothing by itself.

## 15. Kubernetes Integration: Verifying Before Running Workloads

When configuring an Admission Controller, Policy Engine, or CI promotion gate to verify images:

1. **Receive deploy request** and identify all image refs across `containers`, `initContainers`, and anywhere workloads spawn extra containers.
2. **Resolve and pin digest**; verify the exact digest Kubelet will pull. Account for retag rights and registry policies.
3. **Fetch signatures/attestations** using managed trust roots/identities with scoped network access and narrow credentials.
4. **Evaluate provenance:** subject digest, source commit/ref, builder ID, `buildType`, and dependencies; check scan/SBOM results if policy requires.
5. **Return decision** (allow/deny/audit) with rationale; never log bearer tokens, registry passwords, or secret payloads.
6. **Monitor post-admission:** previously created workloads may still run old digests; registry retention may delete digests—maintain inventory, runtime telemetry, and response lifecycles.

Distinguish **descriptive policy** from executable manifests. Kyverno, Gatekeeper/OPA, Sigstore Policy Controller, and other systems have distinct schemas and signature/attestation capabilities; never apply Section 12's pseudocode directly to clusters.

**Fail-closed mode:** when production policy mandates provenance, temporary registry or verifier errors should normally **block new images**, with retry/backoff and alerts. Depending on availability tiers, pre-approved emergency exceptions may exist, yet never auto-allow when the verifier loses connectivity.

## 16. Case Study: Four Images with Different Check Outcomes

Suppose the system receives four images:

| Image | Signature/Identity | Source Commit | Builder | Base Input | Decision |
| --- | --- | --- | --- | --- | --- |
| A | Valid | Approved commit | Release builder | Allowlisted digest | **ALLOW** if other policies pass |
| B | Valid | Unreviewed PR commit | Release builder | Allowlisted digest | **DENY:** invalid source |
| C | Valid | Approved commit | Developer-operated builder | Allowlisted digest | **DENY:** unauthorized builder |
| D | Valid | Approved commit | Release builder | Base digest unprovable | **UNKNOWN/DENY** per input requirement |

Exercise: "Image B has provenance validly signed by the organization's CI workflow. Why is it still blocked?" Because **release policy requires an approved source commit**; the right signer cannot substitute for source approval. "Image D passed the vulnerability scanner" still fails to fix the missing build-input evidence gap.

## 17. Handling Provenance Incidents

### 17.1. Missing Attestation

- Check whether the pipeline enabled provenance generation, holds write permissions for artifacts/attestations, and resolved tags to digests.
- Check whether attestations reside in GitHub API, OCI referrers, legacy tags, or another artifact store.
- Check whether registry GC/retention purged the subject or linked attestations.
- Never "backfill" self-declared developer provenance for past builds when policy requires builder-control-plane issuance.

### 17.2. Unverifiable Signature

- Check exact trust roots, keys/certificates, OIDC issuer, signer identity, and provenance type.
- Determine whether certificates/keys were revoked, transparency log connectivity failed, or offline bundles are incomplete.
- Verify you are checking the **exact image digest**; tags can drift.
- Never skip verification just to flip the result to PASS.

### 17.3. Commit or Input Mismatch

- Halt promotion/deployment; pull trusted release records, build logs, Git trees, dependency locks, and registry digests.
- Check for wrong source checkout, ref races, CI re-runs on mutable tags, `latest` base tag resolution changes, or build scripts altering args.
- When doubt remains, rebuild in an approved builder from pinned commits/inputs and issue fresh provenance; never edit old JSON to "make it match".
- If a wrong image was already deployed, correlate runtime `imageID`/digests, roll back to a verified artifact, and audit publishing privilege paths.

### 17.4. Right Builder ID, Unknown Signer

- Block the image: a self-reported field cannot override signer identity verification.
- Determine whether the unfamiliar signer represents an authorized workflow change (migrations, reusable workflows) with proper approvals.
- Govern allowlists and signer-to-builder bindings from a trusted policy source with change audits.

## 18. Pre-Release Provenance Verification Checklist

### Outputs and Cryptography

- [ ] Image identified by the **digest** actually used by release/deployment; mutable tags not treated as final proof.
- [ ] Attestation fetched from an allowed source and **cryptographically verified** with matching trust root/key/certificate.
- [ ] Certificate identity / signer workflow and issuer compared against an independent allowlist; no overly broad wildcards.
- [ ] `subject[].digest` matches the image digest; for multi-arch, policies cover index and child manifests.
- [ ] `predicateType` parsed at the right version; SLSA v0.2 and v1 never mixed.

### Source, Builder, Inputs

- [ ] Source repository and Git commit **correlated against an approved release record**.
- [ ] Branch/ref/event and release workflow comply with protected branch/tag and CI policies.
- [ ] `runDetails.builder.id` is allowlisted for the right build mode; signer identity bound to builder per policy.
- [ ] `buildDefinition.buildType` is allowlisted with documented schemas for `externalParameters` and `resolvedDependencies`.
- [ ] Dockerfile path, build context, target platform, and critical build args inspected.
- [ ] Critical base images/toolchains/dependencies have resolved digests/versions complying with policy.
- [ ] Awareness of inputs not covered by provenance; `resolvedDependencies` never assumed exhaustive.
- [ ] Zero secrets, tokens, or private keys accidentally embedded in attestation metadata.

### Operations and Policy

- [ ] Verifier handles ALLOW / DENY / UNKNOWN explicitly; production never auto-passes on missing proof.
- [ ] Verification outcomes saved with digest, timestamp, tool/version, policy version, and reason codes for audit.
- [ ] Changes to builder, workflow, and signer allowlists undergo review, with rollback and audit trails.
- [ ] Registry retains images/attestations/referrers long enough for rollback, auditing, and incident response.
- [ ] Plans exist for builder compromise, signer compromise, wrong-commit image release, and GC deletion of evidence.
- [ ] Provenance verification paired with SBOMs, CVE/secret scanning, and Pod/Kubernetes policies.

## 19. Self-Check Questions

1. Why is `cosign verify` passing on an image insufficient to prove it was built from the right commit?
2. What differs between `externalParameters.sourceRef` and `resolvedDependencies[].digest.gitCommit`?
3. Why compare against an independent release record rather than reading expectations back from the verified JSON?
4. What must guarantee that `builder.id` in provenance cannot be spoofed by a PR job?
5. Why doesn't a base image missing from `resolvedDependencies` prove no base image was used?
6. A release tag points to an OCI image index. Which digests matter when verifying provenance across two architectures?
7. An attestation has a valid signature yet its signer workflow belongs to another project. What is the right action?
8. If an OCI image moves from registry A to B and its digest changes, can the old attestation subject digest be reused verbatim for the new artifact?
9. Why is successful JSON parsing insufficient for a production gate?
10. When the verifier cannot reach the registry, should a provenance-mandatory policy return ALLOW or UNKNOWN/DENY?

**Suggested Answers:** (1) signatures and provenance are different layers; (2) ref is intent, commit is concrete resolved source; (3) avoid circular self-verification; (4) trusted builder control plane plus signer binding; (5) coverage depends on builder/`buildType`; (6) index and child manifests per policy; (7) block and check identity; (8) no, must authenticate relationship and new subject; (9) lacks signature/identity verification; (10) UNKNOWN and block promotion under fail-closed policy.

## 20. Standards and References

Consult official releases when deciding schemas, CLI versions, or policies:

- [SLSA Build Provenance v1](https://slsa.dev/spec/v1.0/provenance) — meaning of `subject`, `buildDefinition`, `runDetails`, and source/builder/input fields.
- [in-toto Attestation Framework](https://github.com/in-toto/attestation) — Statement and predicate structures.
- [Sigstore Cosign: verify-attestation](https://github.com/sigstore/cosign/blob/main/doc/cosign_verify-attestation.md) — key/certificate and OIDC issuer verification requirements.
- [GitHub CLI: gh attestation verify](https://cli.github.com/manual/gh_attestation_verify) — verifying artifacts/OCI images by repository, workflow, source digest, and predicate type.
- [Open Container Initiative: image-spec](https://github.com/opencontainers/image-spec) — OCI manifests, image indexes, and digests.

Links can change across versions. Before applying to production, verify CLI, schema, and builder documentation matching your deployed versions.

## 21. Takeaway

**Provenance is useful only when verified and correlated against what was approved.** First confirm the attestation genuinely binds to the **deployed image digest** and was signed by an authorized signer/issuer. Then inspect SLSA provenance per exact build type: **source commit** must match the release record, **`builder.id`** must belong to a permitted platform, and **`externalParameters` and `resolvedDependencies`** must show controlled inputs. If any layer is missing or mismatched, never turn a valid signature into proof of safety. Combine source/builder/input verification with SBOMs, vulnerability scans, registry hardening, and admission policies to protect the container supply chain from build to runtime.
