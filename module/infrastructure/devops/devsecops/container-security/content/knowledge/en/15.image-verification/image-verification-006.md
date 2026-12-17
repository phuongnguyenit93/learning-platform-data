# Attestations and Build Provenance Evidence

A container image can pass vulnerability scanning and still fail to be an artifact produced by an organization-trusted pipeline. For example, an attacker could push a different image to the same tag, alter a dependency right before the build, or forge a JSON file claiming the image was built from the `main` branch. Operators must be able to answer: **Which exact image was produced? Who or which system produced it? From which source code and inputs? By which process? Is that evidence verifiable and trustworthy?**

In the **DEVSECOPS_CONTAINER_SECURITY** module, container security is tracked across the entire build, distribution, and workload execution lifecycle: from image design, vulnerability scanning, SBOMs, registries, and secrets to Linux privilege controls, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson in the **Image Verification** chapter focuses on **attestations** (structured assertions) and **build provenance** (evidence of build origin), two foundations for verifying software supply-chain integrity.

**Core idea:** Provenance records assertions about how an artifact was created; signatures and trusted identities authenticate who made those assertions; policy decides **whether to accept the exact image by digest for deployment**. These three layers must be verified independently.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish image digests, signatures, attestations, provenance, SBOMs, and vulnerability scan reports.
2. Explain the in-toto Statement model, SLSA Provenance, DSSE envelopes, and builder identity.
3. Generate and inspect provenance/SBOMs with Docker Buildx, while recognizing limitations when storing to an image store or registry.
4. Verify attestation signatures and policy attributes: digest, builder identity, source commit, workflow, validity period, and trust root.
5. Establish an end-to-end flow from build → evidence issuance → verification → approval → admission, with rejection when evidence is missing.
6. Perform a lab inspecting an illustrative Statement, testing digest-tampering detection, and understanding why JSON inspection is not cryptographic verification.

## 1. Distinguishing Types of Evidence

| Concept | Question Answered | Scope and Limitations |
| --- | --- | --- |
| **OCI digest** | "Which exact manifest/image index bytes are being referenced?" | Content-pins by hash; reveals neither who built it nor whether the image is safe. |
| **Image signature** | "Which principal signed this digest reference?" | Requires verifying keys/certs, trust roots, and signer identity; valid signatures do not mean clean source code. |
| **Attestation** | "Who asserts what about a specific artifact?" | Statement carrying subject and predicate; can be signed, yet claims can be false if the issuer is untrusted. |
| **Build provenance** | "Where was the image created, by which builder, and from which inputs?" | A type of attestation describing the build process; does not replace testing and security scanning. |
| **SBOM** | "Which components/dependencies exist in the artifact?" | Useful for CVE/license triage; does not prove the build process was trustworthy. |
| **Vulnerability scan report** | "Which risks did the scanner find at scan time?" | Depends on scope, scanner version, and database; does not establish build origin. |
| **Approval/exception record** | "Under which policy, and who authorized releasing this digest?" | Requires ACLs, auditing, and expiry; must never rely on an easily altered self-declared file. |

For example, `registry.example.com/team/payments:1.4.2` is a mutable **tag**. `registry.example.com/team/payments@sha256:<64-hex-chars>` identifies the **digest** of a specific manifest or index. If signing/approval covered digest A yet a deployment pulls a tag moved to digest B, evidence for A does not protect B.

For multi-architecture images, distinguish the **OCI image index digest** from **per-platform manifest digests** such as `linux/amd64` or `linux/arm64`. Policy may require checking the index and/or individual manifests depending on what evidence the builder generates; never assume they share the same digest.

## 2. Model of Verifiable Build Provenance

An evidence-backed release workflow typically involves these actors:

```mermaid
flowchart LR
    A["Source repository + commit"] --> B["Trusted CI / builder"]
    C["Base image + dependencies"] --> B
    B --> D["Image and OCI digest"]
    B --> E["Provenance: subject + buildDefinition + runDetails"]
    B --> F["SBOM / scan result"]
    E --> G["Sign / attach attestation"]
    D --> G
    G --> H["Registry / evidence store"]
    D --> H
    H --> I["Verifier: crypto + identity + policy"]
    F --> I
    I --> J{"Meets criteria?"}
    J -- "Yes" --> K["Promote / Admission / Deploy by digest"]
    J -- "No / error" --> L["Block and investigate"]
```

A provenance record should be able to link the following:

| Element | Meaning | What to Verify |
| --- | --- | --- |
| **Subject** | Artifact being described, usually name and digest | Matches exact image/manifest/index about to be used |
| **Source revision** | Repository and commit or input sources | Matches permitted origin/branch or commit; avoid shifting tags |
| **Builder identity** | Platform/system that executed the build | Belongs to the organization's trusted builders |
| **Build type & parameters** | Process type and parameters affecting output | Approved workflow; no policy-violating input options |
| **Resolved dependencies / materials** | Inputs recorded by the builder | Assess completeness, origin, and digests of dependencies |
| **Invocation / timestamps** | Build run ID and execution timestamps | Used for auditing and policy validity windows |
| **Signer/issuer or verification key** | Identity behind a signed attestation | Verify trust path and publishing authority for subject |

**Warning:** A commit inside a provenance file might simply be user-supplied input. Therefore ask **who generated the evidence, in what environment, and whether it is tamper-resistant**. A build script generating its own JSON and signing with an arbitrary key is not equivalent to provenance generated and signed by a controlled CI platform.

## 3. in-toto Statements, SLSA Provenance, and DSSE

### 3.1 A Statement Is the Container for an Assertion

An in-toto Statement v1 consists of core fields:

- `_type`: Statement type, typically `https://in-toto.io/Statement/v1`.
- `subject`: one or more artifacts identified by name/digest.
- `predicateType`: identifies the type of assertion, e.g., `https://slsa.dev/provenance/v1`.
- `predicate`: payload specific to the attestation type.

**Structural illustration only**, neither real nor signed evidence:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/team/payments",
      "digest": {
        "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://ci.example.com/buildtypes/container-v1",
      "externalParameters": {
        "source": "https://github.com/example-org/payments",
        "ref": "refs/heads/main"
      },
      "internalParameters": {},
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/example-org/payments",
          "digest": {
            "gitCommit": "1111111111111111111111111111111111111111"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.com/builders/protected"
      },
      "metadata": {
        "invocationId": "build-8241"
      }
    }
  }
}
```

In SLSA Provenance v1, `buildDefinition` describes build invocation and inputs, while `runDetails` describes the concrete execution and builder. The example above uses fictional URLs and deliberately minimal fields; provenance emitted by BuildKit or real CI platforms may differ in granularity and extended metadata.

### 3.2 What Do Signatures and DSSE Protect?

A Statement is **just raw data** if stored as unsigned JSON. To turn it into verifiable evidence, a common approach wraps and signs the attestation using **DSSE (Dead Simple Signing Envelope)**. The envelope carries payload type, encoded payload, and signatures. Signing via DSSE binds both the data type and signed payload, preventing certain message-type confusion attacks.

```mermaid
flowchart TD
    A["in-toto Statement (subject, predicate)"] --> B["DSSE: payloadType + payload"]
    B --> C["Signature via key or workload identity"]
    C --> D["Registry / OCI referrer or evidence store"]
    D --> E["Verify signature + key/certificate"]
    E --> F["Check subject + predicate + builder + policy"]
```

In Sigstore's keyless model, the signing principal can use a short-lived certificate bound to an OIDC identity, such as a GitHub Actions workflow. The verifier must match **certificate identity** and **OIDC issuer** against specific allowed values, use an appropriate trust root, and verify timestamp/transparency log evidence when required by policy. A "valid signature" without verifying the signer is **incomplete**.

**Not every attestation created by Buildx is signed.** BuildKit can attach provenance/SBOM metadata to OCI images, yet data stored in the registry does not inherently carry a signature from a trusted CI identity. To gain cryptographic assurance, add a signing step or verified provenance source, and validate with matching tools/policies.

### 3.3 Separating Authenticity from Accuracy

Three questions should be answered in sequence:

1. **Integrity/authenticity:** Were the evidence and subject altered? Is the signature valid under the trust root? Is the signer identified?
2. **Provenance semantics:** Which source/builder/workflow does the evidence claim produced the image? Which fields were observed by the builder vs. supplied by the caller?
3. **Policy compliance:** Do builder, commit, build path, timestamp, SBOM, scan results, and approvals satisfy deployment requirements?

A signed attestation **does not** prove the pipeline wasn't compromised and **does not** prove the code is safe. It strengthens traceability and control when the **builder, key management system, and verification policy** are genuinely trustworthy.

## 4. SLSA and Provenance Trust Levels

SLSA (Supply-chain Levels for Software Artifacts) provides a framework for describing and progressively raising supply-chain security assurances. In the **Build Track**, requirements escalate from producing provenance, to protecting/authenticating provenance via the build platform, to hardening the build platform against tampering during execution. Specific requirements must be verified against the applicable standard version.

| Assessment Mindset | Question |
| --- | --- |
| **Does evidence exist?** | Do the artifact and statement exist with a subject digest and valid schema? |
| **Can the evidence be trusted?** | Is the builder trustworthy? Are origin authentication and tamper resistance in place? |
| **Is the builder isolated/hardened?** | Are build callers prevented from spoofing provenance, accessing other jobs, or altering approved build steps? |
| **Are inputs controlled?** | Are source revisions and base images/dependencies pinned and/or recorded per policy? |
| **Does a verifier enforce policy?** | When digests differ, issuers are wrong, attestations are missing, or gates fail, is deployment blocked? |

Never label a build "SLSA L3 compliant" solely because `--provenance=mode=max` was passed or `cosign sign` ran. An SLSA level is a **set of process and platform requirements**, not a single CLI flag or file.

## 5. Generating Image Provenance with BuildKit/Buildx

Docker Buildx supports build attestations, including **provenance** and **SBOM**. In many modern Buildx configurations, minimal provenance (`mode=min`) is generated by default; explicitly specifying options makes intent clear to pipelines and reviewers.

### 5.1 Build and Push Example

Assuming CI has push access to a private registry repository, source was reviewed, and the runner uses Buildx:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
WORKDIR /app
RUN printf '%s\n' 'Attested image lab' > /app/message.txt
USER 65534:65534
CMD ["cat", "/app/message.txt"]
```

Illustrative build command:

```bash
# Replace with a repository you control and have logged into via docker login.
IMAGE_TAG="registry.example.com/team/attestation-demo:build-8241"

docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --tag "$IMAGE_TAG" \
  --push .
```

This builds a single platform to keep the lab simple. With `--platform linux/amd64,linux/arm64`, inspect both the image index and per-platform entries; never attach one manifest's provenance to another manifest.

**Why `--push`?** Buildx attaches attestations to images/indexes in registries using exporter-supported formats. `--load` into the **classic Docker image store** may drop attestations because the classic store does not support this index layout. Alternatively, use a containerd-backed image store or appropriate exporter. If provenance is missing from `docker image inspect` after `--load`, do not immediately assume the builder omitted provenance—check storage/export behavior.

### 5.2 Inspecting Provenance from a Registry

```bash
docker buildx imagetools inspect "$IMAGE_TAG"

# On Buildx versions supporting the .Provenance template:
docker buildx imagetools inspect "$IMAGE_TAG" \
  --format '{{json .Provenance.SLSA}}'

# Inspect SBOM if the builder exported that attestation.
docker buildx imagetools inspect "$IMAGE_TAG" \
  --format '{{json .SBOM}}'
```

Read output from the exact pushed image. If `null` appears or provenance fields are missing, check Buildx version, driver, image store, exporter, registry permissions, and whether the registry preserves image indexes/attestations. For multi-platform images, formatting may require selecting a specific platform. Never work around missing data by mocking JSON from a tag and calling provenance verified.

Resolve the digest from a registry using tools like `crane`:

```bash
# Requires crane from go-containerregistry and registry authentication.
IMAGE_DIGEST="$(crane digest "$IMAGE_TAG")"
printf 'Image digest: %s\n' "$IMAGE_DIGEST"

# From here onward use the digest, avoiding mutable tags.
IMAGE_REF="${IMAGE_TAG%:*}@$IMAGE_DIGEST"
printf 'Pinned image: %s\n' "$IMAGE_REF"
```

This example assumes the repo/tag contains no colon in the repository name or port; if the registry uses a port, separate `IMAGE_REPO` and `IMAGE_TAG` cleanly instead of string slicing. In production, capture identifiers **from trusted build/push outputs** and verify repo, tag, and digest before approval.

### 5.3 Choosing `mode=min` vs. `mode=max`

| Mode | Purpose | Risks / Considerations |
| --- | --- | --- |
| `mode=min` | Minimal metadata: frontend, timestamps, platform, source, and materials observable by the builder | May lack granularity required by complex policies |
| `mode=max` | Detailed build metadata, potentially including build args and Dockerfile contents | Risks exposing internal details or **`ARG` values** if misused; review carefully before publishing |
| `--provenance=false` | Disables provenance | Drops required evidence; never use to bypass policy |

**Never pass secrets via `ARG` or `ENV`.** With BuildKit, use `RUN --mount=type=secret` or `type=ssh`; choosing `mode=min` does not turn `ARG` into a safe secret channel. Treat provenance metadata as a classified artifact and restrict read access if it contains internal build details.

### 5.4 Build Metadata vs. Signed Attestations

Buildx supports `--metadata-file` to emit build output metadata, including `containerimage.digest`. This file helps pass the digest to subsequent CI steps:

```bash
docker buildx build \
  --provenance=mode=min \
  --tag "$IMAGE_TAG" \
  --metadata-file build-metadata.json \
  --push .

# If jq is available, extract digest under the Buildx key:
IMAGE_DIGEST="$(jq -r '."containerimage.digest"' build-metadata.json)"
test "$IMAGE_DIGEST" != "null" && test -n "$IMAGE_DIGEST"
```

**Note:** `build-metadata.json` is a local build step output that can be altered on an untrusted runner. It **is not a signed certificate**. Before deployment, resolve and verify provenance/attestations for that exact digest from a trusted source.

## 6. Verifying Attestations with Cosign

### 6.1 Prerequisites Before Verifying

Assume the organization has a pipeline that **actually signs in-toto attestations** for images using Cosign, stores evidence in a supported registry, and publishes trusted signer identities. Illustrative keyless verification command:

```bash
# IMAGE_REF formatted as registry.example.com/team/app@sha256:<real-digest>.
cosign verify-attestation \
  --type slsaprovenance1 \
  --certificate-identity \
    "https://github.com/example-org/app/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer \
    "https://token.actions.githubusercontent.com" \
  "$IMAGE_REF"
```

This command **only works when an attestation signed by a trusted signer already exists**, in a format/version supported by your Cosign release, and matching the real certificate identity. **BuildKit `--provenance=true` alone does not make this Cosign command succeed**, because metadata attachment is not Sigstore signing. Check CLI documentation for your organization's Cosign version; type names and flags can change across releases.

For signing with organization-managed public/private keys, illustrative syntax:

```bash
cosign verify-attestation \
  --key /secure/trust/cosign.pub \
  --type slsaprovenance1 \
  "$IMAGE_REF"
```

A public key **only helps if obtained from a trusted source and pinned/controlled**; pulling a public key from the same untrusted source as the artifact provides no meaningful assurance.

### 6.2 Do Not Stop at Signature Exit Code

After Cosign validates the signature and signer, **inspect the verified Statement contents**:

- `subject.digest.sha256` matches the image digest being released; for multi-platform images, evaluate manifest/index subjects properly.
- `predicateType` matches the `SLSA provenance` type accepted by policy.
- `predicate.runDetails.builder.id` is an allowlisted builder; signer identity does not replace builder ID.
- `buildDefinition.externalParameters` and `resolvedDependencies` (or equivalent fields) reflect policy-permitted source/commit/workflow.
- Provenance and approval records remain valid at **deployment decision time**; no expired exceptions.
- SBOM reports, scanner outputs, image signatures, and provenance all reference the **exact same subject**; never compare digest A's document against digest B.

Never use `grep "main"` on JSON as a security policy. Decode and parse JSON strictly against schema, verify exact fields, enforce trust sources, and block on missing fields.

## 7. Lab A — Inspecting Provenance Content with Synthetic Data

This lab runs **locally** with no registry or credentials. Tools: Bash, `jq`. It helps teach `subject`, `predicate`, and a minimal policy. **This inspects JSON content only—it does not verify signatures, identities, or authenticity.**

### Step 1 — Prepare Data in a Dedicated Directory

```bash
mkdir -p provenance-lab
cd provenance-lab

cat > statement.json <<'EOF'
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [{
    "name": "registry.example.com/team/app",
    "digest": {
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    }
  }],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://ci.example.com/buildtypes/container-v1",
      "externalParameters": {
        "source": "https://github.com/example-org/app",
        "ref": "refs/heads/main"
      },
      "resolvedDependencies": [{
        "uri": "git+https://github.com/example-org/app",
        "digest": { "gitCommit": "1111111111111111111111111111111111111111" }
      }]
    },
    "runDetails": {
      "builder": { "id": "https://ci.example.com/builders/protected" },
      "metadata": { "invocationId": "run-001" }
    }
  }
}
EOF

jq empty statement.json
```

`jq empty` succeeding confirms valid JSON syntax; it says nothing about origin.

### Step 2 — Write a Minimal Policy Gate

```bash
EXPECTED_DIGEST="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
EXPECTED_BUILDER="https://ci.example.com/builders/protected"
EXPECTED_SOURCE="https://github.com/example-org/app"

check_statement() {
  jq -e \
    --arg digest "$EXPECTED_DIGEST" \
    --arg builder "$EXPECTED_BUILDER" \
    --arg source "$EXPECTED_SOURCE" \
    '
      ._type == "https://in-toto.io/Statement/v1"
      and .predicateType == "https://slsa.dev/provenance/v1"
      and any(.subject[]; .name == "registry.example.com/team/app"
          and .digest.sha256 == $digest)
      and .predicate.runDetails.builder.id == $builder
      and .predicate.buildDefinition.externalParameters.source == $source
      and .predicate.buildDefinition.externalParameters.ref == "refs/heads/main"
      and any(.predicate.buildDefinition.resolvedDependencies[];
          .digest.gitCommit == "1111111111111111111111111111111111111111")
    ' "$1" >/dev/null
}

if check_statement statement.json; then
  printf '%s\n' 'PASS: statement meets this demo content policy'
else
  printf '%s\n' 'FAIL: statement does not meet the demo policy' >&2
  exit 1
fi
```

This policy illustrates exact-field checks (without `grep`). It **does not verify full schemas, signatures, trust roots, whether the builder actually ran, or whether the digest exists in the registry**.

### Step 3 — Test a Wrong Digest

```bash
jq '.subject[0].digest.sha256 = ("b" * 64)' \
  statement.json > wrong-digest.json

if check_statement wrong-digest.json; then
  printf '%s\n' 'FAIL: changed digest was incorrectly accepted' >&2
  exit 1
else
  printf '%s\n' 'PASS: changed digest rejected'
fi
```

**Expected result:** original passes (`PASS`), altered digest is rejected. Replacing `.predicate.runDetails.builder.id` with another builder URL must also reject.

Test the builder condition further:

```bash
jq '.predicate.runDetails.builder.id = "https://ci.example.com/builders/untrusted"' \
  statement.json > wrong-builder.json

if check_statement wrong-builder.json; then
  printf '%s\n' 'FAIL: untrusted builder was incorrectly accepted' >&2
  exit 1
else
  printf '%s\n' 'PASS: untrusted builder rejected'
fi
```

### Step 4 — Evaluate the Limitation Yourself

Try changing `EXPECTED_DIGEST` while simultaneously editing the JSON file: the policy passes again. That proves a **self-declared, unsigned Statement unbound to a real artifact** is not trustworthy proof. In production, cryptographic signature verification, signer identity/trust root checks, and real registry digest matching must occur **before** content policy is accepted.

When done, delete the synthetic files `statement.json`, `wrong-digest.json`, and `wrong-builder.json` from the lab directory if no longer needed. Never use synthetic lab data to promote real images.

## 8. Lab B — Observing Provenance of a Real Pushed Image

This lab requires Docker/Buildx, push access to a **test registry repository**, and a registry supporting attestation storage—such as GitHub Container Registry, Harbor, or a compatible registry; use an isolated namespace and never production credentials.

### Step 1 — Prepare Lab Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
RUN printf 'hello provenance\n' > /message.txt
USER 65534
CMD ["cat", "/message.txt"]
```

Save this as `Dockerfile` in a test directory and pick a pushable tag:

```bash
# Example: export IMAGE_TAG='ghcr.io/your-org/attestation-lab:run-001'
# Set to your authorized test registry repository.
test -n "${IMAGE_TAG:-}"

docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --tag "$IMAGE_TAG" \
  --push .

docker buildx imagetools inspect "$IMAGE_TAG"
docker buildx imagetools inspect "$IMAGE_TAG" \
  --format '{{json .Provenance.SLSA}}'
```

**Expected result:** image pushes; inspect returns manifest/index and provenance if supported by builder/registry. Never embed literal registry credentials in `Dockerfile`, `ARG`, or displayed commands. Use a credential store or protected CI login.

### Step 2 — Pin Digest and Re-Verify

```bash
# Requires crane installed separately and image read permissions.
DIGEST="$(crane digest "$IMAGE_TAG")"
case "$DIGEST" in
  sha256:*) printf 'Pinned digest: %s\n' "$DIGEST" ;;
  *) printf '%s\n' 'Could not resolve image digest' >&2; exit 1 ;;
esac
```

Use repo and digest to form an immutable reference, e.g., `ghcr.io/your-org/attestation-lab@sha256:...`. If the tag later changes, **do not silently swap the digest under evaluation**. For multi-platform images, read index and per-platform provenance from real data.

### Step 3 — Practical Evaluation Questions

1. Does provenance appear after `--push`? Is it stored as an OCI attestation or another metadata form?
2. What do `builder.id`, source, and resolved dependencies record? Are they sufficient for the intended policy?
3. Switching `mode=min` to `mode=max`: what differences appear? Does any internal information require restriction?
4. If you only run `docker build --load` on the classic image store, is the evidence visible via `docker image inspect`? Why?
5. If `cosign verify-attestation` fails while `imagetools inspect` displays provenance, is that a contradiction?

**Suggested answer for question 5:** no contradiction; having provenance metadata in a registry and having a **cryptographically signed attestation from a trusted identity** are two different requirements. This lab mainly observes provenance **generation and storage**; verifying **real signatures** requires a signing/attestation pipeline and matching verification policy.

## 9. Designing a Pre-Promotion/Deployment Verification Gate

A verification gate should follow this sequence:

```mermaid
flowchart TD
    A["Candidate from quarantine"] --> B["Resolve tag to OCI digest"]
    B --> C["Fetch attestations and signatures by digest"]
    C --> D{"Present and cryptographically valid?"}
    D -- "No" --> X["DENY / record audit"]
    D -- "Yes" --> E{"Signer, issuer, builder trusted?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Subject, source, workflow, dependencies, policy match?"}
    F -- "No" --> X
    F -- "Yes" --> G["Correlate SBOM, scan, approval"]
    G --> H{"All gates pass?"}
    H -- "No" --> X
    H -- "Yes" --> I["Promote exact digest and verify at target"]
    I --> J["Admission policy allows deployment by exact digest"]
```

### Illustrative Policy Matrix

| Requirement | Policy Example | On Failure |
| --- | --- | --- |
| Artifact | Exact `sha256` of evaluated index/manifest | Block; do not swap tags to bypass |
| Signer | Allow only fixed OIDC workflow identities or pinned keys | Block when signer untrusted |
| Builder | Allow only controlled allowlisted builder IDs | Block spoofed or unapproved self-hosted builders |
| Source | Organizational repository/commit, protected branch ref | Block unauthorized sources |
| Build recipe | Reviewed workflow/`buildType` version | Block unrecognized build steps |
| Materials | Base image/dependency metadata sufficient and from allowed sources | Block or require review |
| Time / validity | Fresh evidence, valid cert at signing time, unexpired approval | Block or require re-approval |
| Security gate | Scans/SBOM/secret checks on same digest, unexpired exceptions | Block on failure or missing evidence |
| Distribution | Signatures/attestations remain fetchable and valid post-promotion | Block deploy if evidence didn't follow image |

**Fail closed** is the rule: HTTP 404 fetching provenance, certificate mismatch, signature verification error, invalid schema, or unrecognized predicate type must all be distinguished and clearly reported, **never defaulted to pass**. Architect verifier availability so transient auxiliary errors don't halt deploys unnecessarily while preserving safety boundaries.

### Illustrative CI with Buildx

The GitHub Actions example below generates provenance/SBOM metadata and pushes a candidate image. It **does not yet include attestation signing, approvals, or production admission**:

```yaml
name: Publish candidate image with provenance
on:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - name: Build candidate and attach evidence
        uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
          provenance: mode=min
          sbom: true
```

In real projects, assign proper permissions/tokens, protect branches/workflows, restrict `Dockerfile` edit rights, and withhold credentials from untrusted PR code. Major-tag action versions shown are for readability; strict supply-chain environments should pin actions by vetted commit SHA. Add a step to **sign provenance via a trusted mechanism**, store evidence appropriately, and have a separate job/verifier check the exact digest prior to promotion.

### Kubernetes Deployment Constraints

Kubernetes Deployments should reference images by digest:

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

This manifest contains a placeholder—replace with a real 64-hex digest before applying. Digest pinning **does not verify attestations**. You need an admission controller such as Kyverno/Gatekeeper paired with signature/provenance verification, enforcing allowlisted registries, signers, sources, and builders. Admission evaluates Pod creation/update; if provenance is later revoked, running Pods require separate monitoring, alerting, and rollout procedures.

## 10. Failure Modes and Diagnostics

| Symptom | Likely Cause | Diagnostic Steps |
| --- | --- | --- |
| Buildx push succeeded yet no provenance visible | Driver, exporter, or registry/image store dropped attestation; wrong tag | Check `--push`, Buildx/BuildKit version, image index, and `imagetools inspect` |
| Provenance JSON exists yet `cosign verify-attestation` fails | Data was not Cosign-signed or wrong type/identity used | Confirm signing pipeline, signer, attestation format, and command flags |
| Valid signature yet policy DENIES | Signer/builder/source/workflow not in allowlist; subject differs | Compare trust root, issuer, subject digest, and predicate fields |
| Image changed after scanning | Tag repointed/overwritten between scan and deploy | Pin digest end-to-end and correlate at destination |
| Multi-platform has inconsistent provenance | Builder emitted per-platform evidence or registry altered index | Distinguish index digest from child manifests; verify per-subject evidence |
| Cannot verify provenance after registry copy | OCI referrers/signatures omitted from copy or digest mutated | Sync evidence, verify at target; never copy old approval to new digest |
| `mode=max` leaks internal details | Build args or Dockerfile reflected in metadata | Review provenance before publishing; use secret mounts, restrict registry |
| CI spoofs builder ID inside JSON | Self-declared evidence generated by untrusted script | Use provenance generated/signed by controlled builder; verify signer/trust |
| Token exposed in logs or attestation | Secrets placed in `ARG`/`ENV`, debug flags, or metadata | Revoke/rotate credentials, isolate logs/artifacts, fix pipeline, audit copies |

## 11. Responding When Evidence Loses Trust

An image with valid provenance yesterday can be revoked today—for example, if a builder signing key leaks or a release workflow is compromised:

1. **Scope:** locate affected image digests, build invocations, signer identities, workflows, and registries; preserve audit logs securely.
2. **Block new releases:** remove keys/identities from trust policies or flip approval state to `REVOKED`; block promotion/deployment by digest.
3. **Reassess historical evidence:** provenance on affected images may still verify cryptographically, yet the signer is **no longer trusted** for the incident window.
4. **Analyze deployed workloads:** identify Pods and runtimes running affected digests, evaluate impact, and prioritize remediation.
5. **Restore trust chain:** re-secure builders, rotate credentials/keys, rebuild from vetted sources, generate and sign fresh provenance, and re-scan/re-approve/re-promote.
6. **Post-incident:** review audits, add monitoring and regression tests for missing/invalid evidence, and set remediation SLAs and internal notifications.

**Deleting a tag or JSON file is insufficient**: blobs may persist in caches, mirrors, artifact stores, or backups. And new admission blocks **new workload creations** without automatically terminating running containers.

## 12. Checklist for Adopting into DevSecOps Pipelines

- [ ] Images pinned by OCI digest; image index distinguished from architecture manifests.
- [ ] Pipeline emits provenance from a controlled builder; untrusted self-declared JSON rejected.
- [ ] Provenance binds exact subject, builder, source revision, `buildType`, and materials per policy scope.
- [ ] `mode=min`/`mode=max` chosen intentionally; zero secrets in `ARG`/`ENV`, logs, or attestations.
- [ ] Attestation storage (registry/evidence store) supports retrieval, retention, and proper ACLs.
- [ ] Mechanism exists to sign/attest evidence under organization-allowed trust roots/identities; unsigned vs. signed attestations distinguished.
- [ ] Verifier checks signature and subject, signer/issuer, builder identity, workflow, commit, and policy version.
- [ ] SBOMs and scan results match subject digest; never treated as substitutes for provenance.
- [ ] Fail-closed checks when evidence is missing, unverifiable, digest-mismatched, or expired.
- [ ] Quarantine/promotion copies the exact approved digest; re-verify signatures/attestations and digest post-copy.
- [ ] Kubernetes admission controller restricts registries, image digests, and identities/evidence per policy.
- [ ] Audit, trust/approval revocation, running workload remediation, and incident response processes exist if builders or keys are compromised.

## 13. Self-Check Questions

1. How do an image signature and build provenance differ? Can either replace the other?
2. Why is an in-toto Statement without a signature or trusted issuer merely "self-declared"?
3. What are the roles of `subject.digest`, `buildDefinition`, and `runDetails.builder.id` in SLSA Provenance v1?
4. What differs between BuildKit provenance `mode=min` and `mode=max`? Why avoid passing secrets via `ARG`?
5. Why can `docker buildx imagetools inspect` show provenance while `cosign verify-attestation` still fails?
6. Is a passing `cosign verify-attestation` sufficient to approve production deployment? What else must be checked?
7. Why verify the exact same digest across signing, scanning, approval, promotion, and admission?
8. If a builder's trust root is revoked, what must happen to images deployed earlier?

## References

- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance mechanics, attachment modes, and image store limitations.
- [Docker Docs — SLSA provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): `mode=min`/`mode=max` and inspecting provenance.
- [Docker Docs — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): reading OCI manifests, SBOMs, and provenance from registries.
- [SLSA — Provenance specification](https://slsa.dev/spec/v1.1/provenance): `buildDefinition`, `runDetails`, builders, and materials structure.
- [SLSA — Tracks](https://slsa.dev/spec/v1.2/tracks): escalating assurance levels for builders and provenance.
- [Sigstore — Verify attestations](https://docs.sigstore.dev/cosign/verifying/attestation/): signing and verifying in-toto attestations with Cosign.
- [Sigstore — Verify signatures](https://docs.sigstore.dev/cosign/verifying/verify/): verifying signatures, keyless identities, and OIDC issuers.

**Takeaway:** Attestations carry security value only when **evidence binds to the exact artifact, the issuer is authenticated, and policy actually enforces organizational expectations**. Provenance answers "Where did this image come from and how was it built?", while signatures, digests, builder identities, SBOMs/scanners, and admission policies together decide "May this image be deployed?"
