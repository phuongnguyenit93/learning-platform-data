# Image Signatures and Build Provenance Attestations

When deploying a Docker image, knowing that `docker pull` succeeded or a container started **does not prove the image was built from reviewed source code through a trusted build pipeline**. A tag like `team/web:1.4` can be repushed. A compromised registry account can swap an image. An altered CI workflow can produce an unwanted artifact under the same repository name.

Container supply-chain security must answer at least **three distinct questions**:

1. **Which exact artifact is being deployed?** → Use the OCI image/index **content digest** `sha256:...` rather than relying only on tags.
2. **Who or which system approved/signed that artifact?** → Use **digital signatures** with verifiable public keys or CI/OIDC identities.
3. **How was the artifact created, from what sources and materials?** → Use **build provenance attestations**, typically in in-toto/SLSA structure, along with an **SBOM** for software components.

These three questions cannot substitute for each other. A signed image can still contain vulnerabilities; an attestation claiming “built from commit X” is untrustworthy if anyone can self-assert it without identity/policy verification; an intact digest only proves content has not changed, not **who produced that content**.

This lesson belongs to the **Supply Chain Security** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Its content connects Dockerfiles, BuildKit, Buildx, OCI registries, multi-platform images, and CI/CD to form a verification chain: **source code → build with provenance/SBOM → digest → signature → independent verification → controlled deployment**.

## 1. Objectives and threat model

After this lesson, learners will be able to:

- Distinguish `tag`, `image ID`, **manifest digest**, **image index digest**, and signatures.
- Explain that digital signatures authenticate **a binding between an artifact and a signing identity/key**, not that the source code is “clean”.
- Read an in-toto attestation: `subject`, `predicateType`, and `predicate`.
- Understand what **SLSA provenance** records and the difference between BuildKit's `mode=min` and `mode=max`.
- Generate SBOM/provenance using `docker buildx build --sbom --provenance --push`.
- Inspect image attestations in a registry via `docker buildx imagetools inspect`.
- Sign **exact image digests** with Cosign using managed keys or keyless OIDC identities.
- Verify signatures against the **exact issuer and certificate identity**, not merely checking “any signature exists”.
- Distinguish **BuildKit attestations attached to an image index** from **separately signed in-toto attestations**.
- Design release gates from vulnerability/license/policy checks to verify-before-deploy and digest-based rollbacks.
- Recognize limitations of local image stores, registries, multi-platform artifacts, and risks of leaking build arguments in provenance.

### 1.1. Common attacks or mistakes

| Scenario | Consequence | Appropriate control |
| --- | --- | --- |
| `:stable` tag repointed to another manifest | Deployment pulls a different image than approved | Pin digests, verify release metadata |
| Registry account with push rights compromised | Fake artifact appears under a legitimate repo name | Signature verification and CI identity policy |
| CI workflow on an untrusted branch creates signature | Image is “signed” yet not from release pipeline | Check exact issuer + workflow identity/ref |
| Build pulls mutable dependency/base tags | Non-reproducible builds or unapproved packages introduced | Pin base digests, lockfiles, provenance materials |
| Dependency has a new CVE | Image stays signed yet no longer meets risk policy | SBOMs, continuous scanning, policy gates |
| Credentials passed via build arguments | May leak via image history or provenance `mode=max` | BuildKit secret mounts, remove secrets from ARG/ENV |
| Self-declared metadata forged or inaccurate | Users trust “provenance” lacking a trusted origin | Sign and bind builder identity, validate provenance predicates |
| Image verified yet deployed via a different tag | TOCTOU: verify A, run B | Verify and deploy **the exact same digest** |
| Registry/copy tool drops attestations or signatures | Verification at deployment fails | Verify OCI metadata after promotion/mirroring |
| Multi-platform image has an untested arm64 variant | Wrong image behavior for host CPU | Check index, per-platform manifests, matching provenance/SBOM |

**The goal is verifying artifacts before running them**, not merely storing extra metadata for reporting purposes.

## 2. Visualizing the evidence trail

~~~mermaid
flowchart LR
    SRC["Source commit + Dockerfile<br/>Dependencies / base images"] --> BUILDER["BuildKit / CI builder"]
    BUILDER --> IMG["Image / OCI index<br/>sha256 digest"]
    BUILDER --> PROV["SLSA provenance<br/>in-toto statement"]
    BUILDER --> SBOM["SBOM / SPDX"]
    PROV --> IMG
    SBOM --> IMG
    IMG --> SCAN["Policy + scan gate"]
    SCAN --> SIGN["Cosign signs exact digest<br/>CI OIDC or managed key"]
    SIGN --> REG["OCI registry<br/>artifact + signature"]
    REG --> VERIFY["Verify digest, signer identity,<br/>provenance, SBOM, policy"]
    VERIFY --> DEPLOY["Deploy image@sha256:..."]
~~~

**This diagram is a target architecture; Docker does not automatically perform every step.** BuildKit can generate SBOMs/provenance; Cosign signs; CI policy gates decide releases; registries store artifacts; deployers or admission controllers must **enforce verification rules**. Standalone `docker run` and `docker compose up` do not by default verify Cosign signatures for images.

### 2.1. Four types of evidence to keep distinct

| Type | Question | Evidentiary value | Limitations |
| --- | --- | --- | --- |
| **Digest** | “Which byte-level artifact?” | Content referenced by digest is content-addressed | Does not prove trustworthy origin |
| **Signature** | “Which key/identity signed the digest?” | Binds artifact to signer after verifying cryptography and trust | Signer could be compromised or sign a bad artifact |
| **Provenance attestation** | “Who built it, from where, using what process?” | Facts about the build process, if attestation origin is trusted | May be incomplete or forged if origin is unprotected |
| **SBOM attestation** | “Which packages/objects are in the image?” | Software inventory per scanner scope | Does not prove zero CVEs or no missed packages |

**Provenance/SBOM are structured claims**; signatures are the mechanism enabling recipients to verify that evidence/artifacts bind to the **right trusted entity** and have not changed within the signed scope.

## 3. Tags, digests, and frequently confused identifiers

Example:

~~~text
registry.example.com/team/web:1.4.2
registry.example.com/team/web@sha256:<64-hex-digest>
~~~

These two lines are **illustrative**—substitute a real registry and digest when running. They are not equivalent:

- `team/web:1.4.2` is a **tag**: a pointer name that can be reassigned to another artifact unless the registry enforces immutable tags/policies.
- `team/web@sha256:...` is a **digest reference**: points to manifest or index content identified by hash.
- `docker image inspect .Id` is typically the **image configuration digest/ID** in the local image store, **not automatically the registry manifest digest**.
- `RepoDigests` shows registry digest references known to local image metadata, yet it does not replace verifying the current registry artifact or signatures.

### 3.1. Image index and platform manifests

A multi-platform image can be represented as:

~~~mermaid
flowchart TD
    TAG["team/web:1.4.2"] --> IDX["OCI image index<br/>sha256:INDEX"]
    IDX --> AMD["linux/amd64 manifest<br/>sha256:AMD"]
    IDX --> ARM["linux/arm64 manifest<br/>sha256:ARM"]
    IDX --> ATT["BuildKit attestation manifests<br/>SBOM / provenance"]
    AMD --> ACFG["Config + layers amd64"]
    ARM --> RCFG["Config + layers arm64"]
~~~

Therefore:

- **Index digest** identifies the list of platform manifests and accompanying descriptors in the index.
- **Platform manifest digest** identifies the artifact for a specific platform.
- **Image config digest** is another object inside the manifest.
- When signing an index digest, the signature binds **that exact index**; if the index changes due to added/removed manifests, annotations, or BuildKit attestation manifests, the digest usually changes.
- A system that verifies only a platform manifest while ignoring index signatures must configure policy explicitly; do not assume index signatures and per-platform manifest signatures are identical.

### 3.2. Use digests to prevent verification/deployment mismatch

~~~bash
# Logical example for an existing digest provided by release metadata
IMAGE="registry.example.com/team/web"
DIGEST="sha256:REPLACE_WITH_REAL_64_HEX_DIGEST"
REF="$IMAGE@$DIGEST"

# Once authenticated and authorized to pull:
docker pull "$REF"
~~~

The values above are placeholders—**do not run before substituting a real digest**. To guarantee the deployed image matches the verified one, use `$REF` from verification through `pull`/`run`/`compose`, without switching back to `:stable`.

### 3.3. A hash is not automatically a signature

If an attacker controls a registry, they can **publish a different artifact under the same tag** and supply a completely valid new digest. SHA-256 itself does not prove the artifact was created by a trusted pipeline.

**A trusted signature must bind to the selected digest** and be verified using a key/identity **independently trusted by the consumer**—never trust an arbitrary public key served alongside the artifact without trust policy.

## 4. Image digital signatures: what is being signed?

Conceptual cryptography idea:

~~~text
Image digest ──> Sign(private key / ephemeral CI key)
                    │
                    ▼
               Signature + identity metadata
                    │
                    ▼
Verify(public key / certificate chain / OIDC identity)
                    │
                    ├── Does digest match artifact?
                    ├── Is signature valid?
                    ├── Is signer key/identity trusted?
                    └── Does trust/policy allow this release?
~~~

Signatures do not “encrypt Docker images” or make images secret. Signatures enable detecting artifact tampering and tying the signing action to an identity/key per policy.

### 4.1. Signing with managed keys

**Key-based** model:

- The organization owns a private signing key, ideally protected in a KMS/HSM or key management system.
- CI is granted permission to **sign artifacts that passed policy gates**.
- Consumers hold the corresponding public key/trust anchor to verify signatures.
- Workflows must include key rotation, revocation/incident response, and auditing.

Example **only when a real key and authorized image digest exist**:

~~~bash
cosign sign --key /secure/path/cosign.key \
  registry.example.com/team/web@sha256:REAL_DIGEST

cosign verify --key /secure/path/cosign.pub \
  registry.example.com/team/web@sha256:REAL_DIGEST
~~~

`REAL_DIGEST` is not a valid SHA-256 value; this is instructional syntax. **Never generate production private keys on shared laptops and never commit private keys to Git.** Private key files must be protected by organizational key management; `--key` also supports KMS URIs depending on Cosign version/provider.

### 4.2. Keyless signing with OIDC

In a typical **Cosign/Sigstore keyless** model:

1. The CI job receives an **OIDC identity token** from the platform scoped to workflow, repository, ref, and defined permissions.
2. Cosign generates an **ephemeral signing key** for the signing session.
3. Sigstore Fulcio verifies the OIDC identity and issues a **short-lived certificate** binding the public key to the signer identity.
4. Cosign signs the image digest, pushes signature/metadata to the registry, and can record an entry in the Rekor transparency log.
5. Recipients verify the signature, certificate chain, issuer, **expected identity**, and transparency/timestamp evidence per version and trust policy.

This avoids generating and storing long-lived private signing keys in GitHub Actions secrets. However, **keyless does not mean “no keys”**; it uses ephemeral keys and the trust infrastructure of CA/OIDC/transparency logs.

### 4.3. Keyless verification must not accept “just any identity”

In GitHub Actions, a release workflow at an illustrative path:

~~~text
https://github.com/example-org/example-app/.github/workflows/release.yml@refs/heads/main
~~~

typically has issuer:

~~~text
https://token.actions.githubusercontent.com
~~~

Verify a keyless signature with exact identity + issuer:

~~~bash
cosign verify \
  --certificate-identity \
    "https://github.com/example-org/example-app/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer \
    "https://token.actions.githubusercontent.com" \
  "ghcr.io/example-org/example-app@sha256:REAL_DIGEST"
~~~

**This is a template only**: requires a signed image, valid digest, installed Cosign, and appropriate network/registry credentials. Real identities may differ when releasing from tags, reusable workflows, other CI providers, or different signer configs.

A valid signature from a `feature-branch` or a fork **fails** a policy requiring “only the original repo's release workflow on `main`”, even when using the same Sigstore infrastructure.

### 4.4. Roles of Fulcio, Rekor, and trust roots

| Component | Role | What to verify |
| --- | --- | --- |
| **OIDC provider** | Attests CI/job workload identity | Issuer and appropriate claims |
| **Fulcio / certificate authority** | Issues short-lived signing certificates for identity | Certificate chain to trusted root |
| **Rekor / transparency log** | Records and supports verifying signing activity evidence | Inclusion/timestamp evidence per Cosign version |
| **Registry** | Stores images and signature-related artifacts | Whether signatures/referrers are stored/pulled properly |
| **Cosign verifier** | Validates cryptography, trust, signer claims | Exact identity/issuer or approved public key |
| **Deploy policy** | Accepts/rejects images per organizational rules | Not merely “any signature exists” |

Recording a signature in a transparency log enhances **auditability and detection** of signing activity; it **does not prove** source code or the build environment were uncompromised.

### 4.5. How registries store signatures

Cosign can use OCI artifacts/referrers or mechanisms compatible with registry/tool versions to store signatures **alongside the image**. Never assume signatures live inside the image's filesystem layers.

A mirror/promotion tool lacking support for OCI referrers or legacy signature tags can copy an image while **failing to copy all signing metadata**. After every promote or mirror operation, re-run `cosign verify` against the **new destination**, rather than comparing tags alone.

## 5. Provenance attestation: confirming the build process

**Build provenance** is evidence describing **how an artifact was created**, commonly following the SLSA provenance specification. Information may include:

- Source repository and Git commit revision.
- Dockerfile/build frontend or build definition.
- Builder identity, execution platform, and build timestamps.
- Build parameters and environment to the extent recorded.
- Input materials such as base images, source, or dependencies with their identifiers.
- Subject: the artifact digest the statement refers to.

**Not every generated provenance contains all of these fields.** Completeness depends on BuildKit version, source context, flags, SLSA schema version, and what data BuildKit can observe.

### 5.1. In-toto statement structure

A provenance attestation is typically represented as an **in-toto Statement** with fields:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/team/web",
      "digest": {
        "sha256": "PLACEHOLDER_REAL_DIGEST_VALUE"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.invalid/build-type",
      "externalParameters": {},
      "resolvedDependencies": []
    },
    "runDetails": {
      "builder": {
        "id": "https://example.invalid/ci-builder"
      }
    }
  }
}
~~~

**Illustrative structural template** following in-toto/SLSA v1 concepts—not real BuildKit output or a signed attestation. `PLACEHOLDER...` is not a valid digest, and `example.invalid` URLs intentionally do not exist.

| Field | Meaning |
| --- | --- |
| `_type` | Schema of the in-toto Statement |
| `subject` | Artifact being attested, including digest |
| `predicateType` | Type of assertion, e.g., SLSA provenance |
| `predicate` | Type-specific payload of the assertion |
| `buildDefinition` | Describes build inputs/requirements per schema |
| `runDetails` | Describes execution and builder identity per schema |

SLSA provenance v0.2 and v1 have **significant structural differences**. Do not write a parser checking v1 fields and apply it blindly to v0.2 attestations.

### 5.2. Subject must not merely match the image name

If provenance refers to a different digest than the image being deployed, it must be rejected. Policy must match the **artifact subject digest** against the actual image/index digest.

Also compare **builder identity, source repository, commit/ref, and build parameters** against expectations, rather than merely checking for the string `predicateType: slsa...`.

### 5.3. “Has provenance” does not prove a trustworthy build process

An attacker can manually write JSON claiming “source from main” and attach it to an artifact. Without checking **that the attestation came from a trusted builder, integrity, and identity**, that content is merely self-declared.

To establish origin, you need:

- A builder or pipeline with permissions/isolation matching the threat model.
- Protected source inputs/refs (branch protection, reviews).
- Attestations generated inside or from a controlled build process.
- Evidence cryptographically bound to the artifact under the chosen verification scheme.
- Consumers enforcing policies, not merely reading metadata.

### 5.4. SLSA is not a label for “completely secure”

SLSA is a tiered set of requirements/practices for supply-chain integrity. A tool emitting `SLSA provenance` **does not automatically mean** the overall system achieves a given SLSA build level.

Assurance also depends on builder integrity, CI job isolation, source controls, tamper resistance of attestations, trust verification, and actual deployment policies.

## 6. BuildKit provenance: mode=min, mode=max, and schema version

Docker BuildKit/Buildx supports generating provenance via `--provenance` or `--attest=type=provenance,...`.

~~~bash
# Explicit minimal provenance
docker buildx build --provenance=mode=min .

# Record more build metadata
docker buildx build --provenance=mode=max .

# Select SLSA provenance v1 schema when supported by Buildx/BuildKit
docker buildx build --provenance=mode=max,version=v1 .
~~~

These commands only illustrate flags; for attestations to **be durably stored alongside the artifact**, choose a supporting exporter (especially **`--push` to a registry** or a compatible containerd image store). Do not conclude attestations were saved simply because the build command had the flag.

### 6.1. Comparing min and max

| Property | `mode=min` | `mode=max` |
| --- | --- | --- |
| Detail level | Less detail, focused on baseline info | More build details, aiding audits |
| Source/materials | May include repository/revision and conditional build materials | Adds build/LLB details and source mappings |
| Dockerfile details | Does not include all details like max | Can include the full Dockerfile base64-encoded |
| Build arg values | Does not include full build arg values | **Can explicitly record build argument values** |
| Metadata disclosure risk | Lower | **Requires reviewing sensitive data and registry visibility** |
| Suitability | Safe starting point for many systems | When deep trace/audit is needed and secret misuse is eliminated |

BuildKit typically generates **minimal provenance by default** for applicable builds, though attestations may not be preserved in legacy local image stores or with exporters lacking equivalent support.

### 6.2. Major warning: build arguments are not secrets

Do not do this:

~~~dockerfile
ARG API_TOKEN
RUN echo "Using token"
~~~

and pass secrets via:

~~~bash
# Example to AVOID: secret can leak via build metadata/provenance
docker buildx build --build-arg API_TOKEN=REAL_SECRET_VALUE .
~~~

Even when `RUN` does not print the token, **provenance mode=max can record build argument values**; furthermore, image history, build logs, and caches can also retain data depending on the Dockerfile.

Instead, use a **BuildKit secret mount** for steps needing credentials:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
~~~

The build can receive the secret from a managed source:

~~~bash
# Template: BUILD_TOKEN env var must come from a secret manager,
# never printed to logs or hardcoded in commands.
docker buildx build \
  --secret id=build_token,env=BUILD_TOKEN \
  --provenance=mode=max \
  .
~~~

In the example above, `RUN` checks only that the file is non-empty and does not write the secret into the image. **Secret mounts protect secrets far better than ARG**, yet build scripts/applications can still leak secrets if they `cat`, copy, log, or embed them into outputs. No flag prevents a script from intentionally exposing a secret.

### 6.3. When is version v1 needed?

Buildx/BuildKit supports `version=v1` on provenance attestations in compatible versions. If verifiers/policies require SLSA v1, specify it and inspect output:

~~~bash
docker buildx build \
  --provenance=mode=max,version=v1 \
  --sbom=true \
  --push \
  -t registry.example.com/team/web:release-candidate \
  .
~~~

**Do not run this command without a real registry repository and push permissions**, and without checking that the Dockerfile exposes no sensitive data through provenance mode=max. If your verifier only understands SLSA v0.2, select a compatible schema or update the policy/parser.

## 7. SBOM: knowing what the image contains, not a CVE-free certificate

A **Software Bill of Materials (SBOM)** is an inventory of software components, potentially including package names, versions, origins, licenses, dependency relationships, package identifiers, or file inventories.

Docker Buildx can generate an **SBOM attestation**:

~~~bash
docker buildx build --sbom=true .
~~~

Equivalent syntax in intent:

~~~bash
docker buildx build --attest=type=sbom .
~~~

BuildKit generates the SBOM as metadata; the common format is **SPDX JSON** inside an in-toto SBOM predicate. Actual contents depend on the scanner and scan scope.

### 7.1. Which decisions do SBOMs support?

| Need | How SBOM helps | Additional work required |
| --- | --- | --- |
| Look up library versions | Lists packages/versions when detected | Verify inventory completeness per platform |
| Evaluate CVEs | Serves as input for vulnerability matching | Scanners, advisory feeds, policies, triage |
| License compliance | Provides license metadata per scanner capabilities | Review licenses and legal obligations |
| Dependency incident | Locates affected images by package | Deployment tracking, trusted data sources |
| Compare two builds | Diffs package inventories | Determine why changes occurred and check provenance |

**An SBOM is not a CVE scan result.** Even a scan showing zero CVEs does not prove an image is permanently safe: new CVEs can be disclosed after the release date.

### 7.2. Multi-stage builds can create blind spots in SBOMs

Suppose a Dockerfile has a build stage containing a compiler while the final stage holds only a binary. Default final-image SBOM scans may **omit toolchains/build dependencies** from earlier stages.

BuildKit supports configuring SBOM scan scope via `BUILDKIT_SBOM_SCAN_STAGE` and `BUILDKIT_SBOM_SCAN_CONTEXT` per Dockerfile syntax:

~~~dockerfile
# syntax=docker/dockerfile:1
ARG BUILDKIT_SBOM_SCAN_CONTEXT=true

FROM alpine:3.21 AS build
ARG BUILDKIT_SBOM_SCAN_STAGE=true
RUN apk add --no-cache ca-certificates

FROM alpine:3.21
COPY --from=build /etc/ssl/certs/ca-certificates.crt \
  /etc/ssl/certs/ca-certificates.crt
CMD ["sh", "-c", "echo ready"]
~~~

This example illustrates scope only and does not claim all packages from the build stage belong in the runtime SBOM. Docker Docs note these special ARGs must be **declared inside the Dockerfile**; passing `--build-arg BUILDKIT_SBOM_SCAN_STAGE=...` when the Dockerfile omits the matching `ARG` may have no effect.

Scanning build stages/context increases visibility into build materials, yet it can increase metadata size and requires reviewing **whether sensitive files could appear in the inventory**.

## 8. Buildx exporters and where attestations live

Not all image export methods preserve attestations equally.

| Output | Example form | Attestation behavior to remember |
| --- | --- | --- |
| Registry | `--push` or `--output=type=registry` | Attestations attach to the OCI image/index and are stored in the registry when supported |
| Containerd image store | Buildx/Engine with containerd store | Can store OCI indices/attestations per config and driver |
| Classic Docker image store | `--load` or docker driver with classic store | Does not support modern image indices/attestations; may drop metadata or error |
| Local exporter | `--output=type=local,dest=...` | Exports filesystem and some attestation JSON files, **not a registry image** |
| Tar exporter | `--output=type=tar,...` | May export separate attestation files; not equivalent to a signed OCI index |
| Plain `docker save` / image tar | Saves image data as supported by tool | Do not assume Cosign signatures/OCI referrers are fully preserved |

Docker Docs emphasize: the **classic image store cannot hold image indices with attestations**. To store and inspect metadata alongside the image, **push directly to a registry** or use the containerd image store and a compatible builder/driver.

### 8.1. Inspect the builder before concluding

~~~bash
docker version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

These commands inspect builders and capabilities; they **do not enable the containerd image store**. If the `docker` driver on a classic Engine store reports attestations unsupported, review Docker Engine/Desktop settings and use the `docker-container` driver or containerd store per official instructions.

Never disable provenance/SBOM just to silence errors while still claiming the pipeline retains full supply-chain evidence.

### 8.2. Why local `--load` can mislead

A test workflow:

~~~bash
docker buildx build \
  -t example/web:local \
  --provenance=mode=max \
  --sbom=true \
  --load \
  .
~~~

may fail to retain attestations in the classic image store or produce unexpected output. When `docker image inspect example/web:local` subsequently shows no provenance, you cannot conclude BuildKit failed to generate metadata; the **exporter/store may simply not support retaining it**.

Conversely, building with `--push` preserves attestations in the registry, where `imagetools inspect` can verify them.

## 9. Practice A: generating and inspecting build metadata without signing

The first step uses only Docker and Buildx in a learning environment. **No registry login or signing identity is needed**, and no signing occurs yet. Create a separate example project:

~~~text
image-evidence-lab/
├── Dockerfile
├── app.py
└── .dockerignore
~~~

### 9.1. Create minimal `app.py`

~~~python
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"image-evidence-lab\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
~~~

The app uses only the standard library and contains no secrets. `HTTPServer` is for learning only, not a production WSGI/ASGI server.

### 9.2. `Dockerfile` and `.dockerignore`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine
WORKDIR /app
COPY --chown=10001:10001 app.py ./app.py
USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
~~~

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
secrets/
__pycache__/
*.pyc
.venv/
~~~

In production, base image tags should be pinned by digest and dependencies locked with lockfiles when applicable. In the lab, a simple tag keeps the focus on attestations.

### 9.3. Inspect the local build

~~~bash
docker buildx ls
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --output type=local,dest=./build-export \
  .
~~~

The local exporter does not produce a registry image; it exports the filesystem and corresponding metadata files into `build-export`. On supporting Buildx versions, JSON attestation files such as `sbom.spdx.json` may appear at the export root.

Inspect:

~~~bash
ls -la ./build-export
find ./build-export -maxdepth 1 -type f -name '*.json' -print
~~~

Do not assume all Buildx versions use identical metadata filenames; inspect actual output. **This is not yet a “signed image”**, and there is no independent mechanism proving the metadata came from a trusted builder.

### 9.4. Why not sign this local output by faking a digest?

A local export is not an image index pushed to a registry. Never substitute the hash of `app.py`, a tar file, or `docker image inspect .Id` for a **registry image/index digest** and call it an image signature.

The next section walks through a **conditional registry workflow** to observe an accurate digest.

## 10. Practice B: Buildx push with provenance and SBOM

Additional prerequisites:

- An OCI registry repository **owned by you or to which you hold write access**.
- Authenticated via `docker login` through your registry's mechanism; never put tokens into commands, Dockerfiles, or source.
- Registry supports OCI image indices and required metadata.
- Docker Buildx/BuildKit compatible with attestation flags.
- Do not use production/fixed release tags for experiments.

### 10.1. Set an image reference under your management

~~~bash
# Replace with an authorized writable registry namespace
IMAGE="registry.example.com/team/image-evidence-lab"
TAG="lab-candidate-004"
~~~

`registry.example.com` is a placeholder. **Do not push sample commands before substituting a real repository and verifying permissions.**

### 10.2. Build and push with attestations

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file build-metadata.json \
  --tag "$IMAGE:$TAG" \
  --push \
  .
~~~

In this example:

- `--platform linux/amd64`: builds a variant for amd64; adjust platform if your host/registry uses another architecture.
- `--provenance=mode=min`: requests minimal provenance.
- `--sbom=true`: requests an SBOM attestation.
- `--metadata-file`: writes build metadata so you can read the **newly pushed digest**.
- `--tag`: assigns a candidate tag; this tag **is not a trust anchor**.
- `--push`: stores the image/index and metadata in the registry if supported by exporter/registry.

If Buildx reports no suitable builder, check `docker buildx ls`/driver and store configuration; do not disable attestations just to bypass the exercise's requirements.

### 10.3. Extract the real digest after pushing

~~~bash
# Requires jq to extract the JSON field
jq -r '."containerimage.digest"' build-metadata.json
~~~

Output typically looks like:

~~~text
sha256:<64-hex-characters>
~~~

This is a **format template**, not a real digest value. You can also read the digest via `docker buildx imagetools inspect` or from build action/registry output.

In Bash with `jq` installed:

~~~bash
DIGEST="$(jq -r '."containerimage.digest"' build-metadata.json)"
test -n "$DIGEST"
test "$DIGEST" != "null"
REF="$IMAGE@$DIGEST"
printf 'Published reference: %s\n' "$REF"
~~~

**Do not proceed to sign if `DIGEST` is empty, null, or malformed.** In production scripts, validate with regex `^sha256:[0-9a-f]{64}$` and abort on mismatch.

### 10.4. Inspect the OCI index in the registry

~~~bash
docker buildx imagetools inspect "$REF"
~~~

Output may show:

~~~text
Name:      registry.example.com/team/image-evidence-lab@sha256:...
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:...
Manifests:
  ... linux/amd64
  ... unknown/unknown (attestation-manifest)
~~~

This block is illustrative output; some platforms/registries/BuildKit versions may use different formatting/annotations. The `unknown/unknown` entry annotated `vnd.docker.reference.type: attestation-manifest` **is not a runnable container image**, but a metadata descriptor associated with the platform image.

### 10.5. Read provenance and SBOM

~~~bash
docker buildx imagetools inspect "$REF" \
  --format '{{ json .Provenance.SLSA }}'

docker buildx imagetools inspect "$REF" \
  --format '{{ json .SBOM.SPDX }}'
~~~

These expressions are Go templates supported by Docker Buildx per available metadata. For multi-platform images, you may need to select a platform-specific entry with an expression such as:

~~~bash
docker buildx imagetools inspect "$REF" \
  --format '{{ json (index .SBOM "linux/amd64").SPDX }}'
~~~

Viewing the output **is not equivalent to cryptographic verification**. It lets you inspect the build/SBOM claims returned by the registry; signing and verification add an identity binding to the digest.

### 10.6. Check whether source and material metadata are sufficient

Cross-check:

- Does `subject` point to the right artifact?
- Does `source`/revision exist and match the approved commit?
- Do base image materials have appropriate digests or identifiers?
- Was the builder identity established according to workflow rules?
- Are `predicateType` and SLSA schema compatible with policy parsers?
- Does the SBOM list runtime packages actually present in the image?
- Does any metadata appear that should not be public?

If the source is a local directory **without Git metadata** or lacks Git context, provenance may lack the expected repository/commit. Never fabricate a revision when metadata is missing: fix the build process so source is traceable.

## 11. Practice C: signing the image digest with Cosign

This step **creates or pushes signature metadata to the registry**; perform it only when authorized on the image repository and holding an organizationally approved signing identity.

### 11.1. Option A: keyless signing in CI

On a CI platform with OIDC properly configured (e.g., GitHub Actions with `id-token: write`), after the candidate image is pushed and passes release gates:

~~~bash
# REF must be registry/image@sha256:REAL_DIGEST,
# not a mutable tag.
cosign sign --yes "$REF"
~~~

Under supported Sigstore keyless workflows, Cosign obtains an OIDC identity, signs the digest, and stores signature/verification evidence. `--yes` confirms interactive prompts in automated environments—**it does not skip verification**.

This command may require interactive login when run on a user machine, and can fail if OIDC, Fulcio/Rekor, or the registry is unconfigured. **Do not assume keyless signing works on any offline machine.**

### 11.2. Option B: managed keys

If the organization uses KMS/HSM or generated public/private keys:

~~~bash
cosign sign \
  --key /secure/path/cosign.key \
  "$REF"

cosign verify \
  --key /secure/path/cosign.pub \
  "$REF"
~~~

Here `/secure/path/cosign.key` must be a **properly managed key**, never generated ad hoc on a shared server. When using KMS, replace `--key` with the provider's compatible URI and enforce IAM per policy.

### 11.3. Why must signing happen after pushing?

Cosign signs an **image digest existing in the registry**. At that point, the registry holds the artifact/index to reference. A local `:latest` image before push does not necessarily have the **same final manifest/index digest** after export.

Correct timeline:

~~~text
Build → attach provenance/SBOM → push → obtain index digest
  → scan/policy pass → cosign sign image@sha256:...
  → verify → release/allow deploy
~~~

If you **rebuild an image** and reassign a release tag, the digest can change; the old image's signature does not automatically apply to the new image. To retag the exact same artifact, use a copy/promote tool that preserves the digest and re-verify afterward.

### 11.4. Signature and image content do not mean “clean”

Someone holding signing rights can still intentionally sign an image containing malware, CVEs, or backdoors. A signature authenticates **who signed which image**, not every technical or ethical decision of the signer.

Therefore, enforce **release gates before signing**: code reviews, dependency policies, scanning, tests, provenance checks, source identity, and required approvals.

## 12. Verifying keyless signatures and non-negotiable conditions

After CI signs `$REF` via the `release.yml` GitHub Actions workflow in the sample repository:

~~~bash
EXPECTED_IDENTITY="https://github.com/example-org/example-app/.github/workflows/release.yml@refs/heads/main"
EXPECTED_ISSUER="https://token.actions.githubusercontent.com"

cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

A passing verification proves **under Cosign's trust model** that the signature is valid and matches the requested certificate issuer and workflow identity. If the image was never signed by that workflow, the command must fail.

### 12.1. What the verifier must check

1. **Exact digest**, not just tag.
2. Signature cryptographically valid for that digest.
3. Public key or certificate chain leads to an accepted **trust root**.
4. Certificate identity and OIDC issuer **match the approved release identity**.
5. Transparency log/inclusion/timestamp evidence per Cosign version and policy.
6. Artifact, source commit/ref, builder identity, and release gate satisfy any additional policies.
7. If separate signed attestations exist, verify the signed attestation and predicate.
8. Allow deploying **only the exact verified digest**.

**Never use a broad wildcard regex like `.*` as a production signer policy.** That easily turns “exact release workflow” into “anyone holding a valid certificate”.

### 12.2. Cases where verification must fail

| Scenario | Expected outcome |
| --- | --- |
| Tag moved to an unsigned digest | Reject new digest |
| Signature valid yet from `dev` branch workflow | Reject if policy requires `main` |
| Signature from a forked repository | Reject mismatched identity |
| Certificate issuer does not match provider | Reject |
| Only provenance JSON present without required signature | Reject if policy mandates signed artifacts |
| Valid signature yet CVE policy fails | Block release/deployment |
| Valid signature yet attestation `subject` is another artifact | Reject attestation for current image |
| Cannot verify trust roots/signatures due to service outage | Fail closed per security policy; do not silently skip verification |

### 12.3. When workflow name or ref changes

Keyless identity can change when:

- Renaming/moving `.github/workflows/release.yml`.
- Changing branch `main` to `release`.
- Releasing from a Git tag instead of a branch.
- Changing organization/repository.
- Switching to a reusable workflow.
- Migrating to another CI provider.

**Update the verification policy through review**, rather than temporarily switching to `--certificate-identity-regexp=.*` to bypass errors.

## 13. BuildKit index-attached attestations vs. signed attestations

This is the **most important technical distinction** in this lesson:

- **BuildKit provenance/SBOM attestation:** structured in-toto data generated by the builder and stored as OCI metadata on the image/index.
- **Cosign image signature:** a signature over the image/index digest, bound to a verifiable identity/key.
- **Cosign signed in-toto attestation:** a predicate wrapped in an in-toto statement, **signed separately** (typically via DSSE) and linked to the artifact subject.

### 13.1. Are BuildKit attestations protected by an image signature?

When BuildKit stores provenance/SBOM **inside the index** and Cosign signs **that exact final index digest**, the signature binds the index contents, including descriptors pointing to attestation manifests inside the index. If the index is modified, its digest changes and the old signature becomes invalid for the new digest.

However:

- Provenance blobs generated by BuildKit **do not necessarily carry independent DSSE signatures**.
- A specific policy engine may require **separate signed in-toto attestations**, not just an image index signature.
- Registry/copy tools must preserve the formats/objects used by the verifier.
- An independent attestation added after signing will not be part of the original index digest; clearly define **which objects are signed and verified**.

**Do not equate “image contains attestation” with “attestation was signed by a trusted builder”.**

### 13.2. Creating a separate signed SBOM attestation when required by policy

If BuildKit's SBOM is already in the registry, a CI pipeline can extract it:

~~~bash
docker buildx imagetools inspect "$REF" \
  --format '{{ json .SBOM.SPDX }}' > sbom.spdx.json
~~~

After verifying the file is non-empty, valid against schema/scope, and contains no data prohibited from disclosure:

~~~bash
cosign attest --yes \
  --type spdxjson \
  --predicate sbom.spdx.json \
  "$REF"
~~~

`cosign attest` requires **appropriate OIDC keyless auth or a signing key**, registry write permission, and a compatible Cosign version. It creates **a separately signed attestation**; it does not mean BuildKit provenance was separately signed in the same manner.

### 13.3. Verifying a separate signed attestation

An example when supported by Cosign and registry/policy:

~~~bash
cosign verify-attestation \
  --type spdxjson \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  "$REF"
~~~

Do not check only the command exit code: evaluate **predicate content**, subject digest, format, and policy. An SBOM signed by the release workflow can still **miss packages** or come from an outdated scanner.

**Note:** `cosign verify-attestation` verifies a Cosign-signed attestation under Cosign's mechanism; it does not by default verify BuildKit attestations inside an image index as independent DSSE signatures.

## 14. GitHub Actions example: build, attest, sign, verify

The workflow snippet below illustrates **the right sequence and trust boundaries**, not a copy-pasteable production template without review. Replace `example-org/example-app` with a real repository and GHCR package. Valid permissions, organizational policy gates, `main` branch protection, scanning, tests, and secrets management are required.

Placed at `.github/workflows/release.yml` in the application repository:

~~~yaml
name: build-sign-verify

on:
  push:
    branches: [main]

permissions:
  contents: read
  packages: write
  id-token: write

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Setup Buildx
        uses: docker/setup-buildx-action@v3

      - name: Login to GHCR
        uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push candidate with evidence
        id: build
        uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ghcr.io/example-org/example-app:sha-${{ github.sha }}
          provenance: mode=max
          sbom: true

      # IMPORTANT: Place tests, vulnerability/license/policy gates
      # here, failing the job if the artifact falls short. An example
      # skipping real gates is NOT yet qualified as a production release.

      - name: Install Cosign
        uses: sigstore/cosign-installer@v4

      - name: Sign the exact digest
        env:
          IMAGE: ghcr.io/example-org/example-app
          DIGEST: ${{ steps.build.outputs.digest }}
        run: |
          cosign sign --yes "$IMAGE@$DIGEST"

      - name: Verify signer identity and digest
        env:
          IMAGE: ghcr.io/example-org/example-app
          DIGEST: ${{ steps.build.outputs.digest }}
          SIGNER: https://github.com/example-org/example-app/.github/workflows/release.yml@refs/heads/main
          ISSUER: https://token.actions.githubusercontent.com
        run: |
          cosign verify "$IMAGE@$DIGEST" \
            --certificate-identity "$SIGNER" \
            --certificate-oidc-issuer "$ISSUER"
~~~

### 14.1. Why preserve the build output digest?

`steps.build.outputs.digest` is the artifact digest returned by `docker/build-push-action` after pushing. CI uses the **same digest** for signing and verifying rather than re-resolving tags in later steps and hoping the tag did not move.

### 14.2. Why is `id-token: write` important?

GitHub Actions requires `id-token: write` to provide an OIDC token for keyless signing. This permission is not a registry access token; GHCR pushing uses `packages: write` and appropriate repository/package permissions.

Keep job permissions minimal. Avoid putting long-lived Docker registry credentials or signing keys into workflows if OIDC/`GITHUB_TOKEN` suffices.

### 14.3. Why is this template not yet production-ready?

- **No real tests/scanners/policy gates**: comments do not replace checks.
- Action refs `@v4`, `@v3`, `@v6` are version tags; production should **pin verified full commit SHAs**.
- `provenance: mode=max` requires checking that no secrets are passed via build args and no sensitive Dockerfile/metadata leaks occur.
- Must consider `main` branch protection, approvals, provenance builder trust, artifact retention, and log secret exposure.
- If the release workflow runs from tags/reusable workflows, adjust the identity to match the certificate.
- Must verify before deploying, not only verify in CI and then let another system pull `:latest`.
- Production systems may need unsigned-candidate quarantine, separately signed SBOM attestations, continuous scanning, and retention policies.

### 14.4. Why not sign before policy gates?

If CI signs every image immediately after building and scans only afterward, a vulnerable image can receive a **release workflow signature** before being rejected. If a deploy policy checks only the signature without knowing gate status, it might still accept the image.

Better pattern: **build → collect evidence → evaluate policy → sign → publish release pointer**. A pushed yet unsigned candidate should have rules blocking deployment; only images signed by a trusted identity and passing policy have a release path.

## 15. Verify-before-deploy with Docker Compose

Compose example specifying an image by digest:

~~~yaml
services:
  web:
    image: ghcr.io/example-org/example-app@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST
    ports:
      - "127.0.0.1:18097:8080"
~~~

This **is not yet runnable** until the digest is replaced with a real value and the image contains an app listening on port 8080.

A deployment script could look like:

~~~bash
set -euo pipefail

IMAGE="ghcr.io/example-org/example-app"
DIGEST="sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
REF="$IMAGE@$DIGEST"

EXPECTED_IDENTITY="https://github.com/example-org/example-app/.github/workflows/release.yml@refs/heads/main"
EXPECTED_ISSUER="https://token.actions.githubusercontent.com"

# Fail closed if Cosign verification fails
cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  >/dev/null

# Pull only the exact verified digest
docker pull "$REF"
~~~

**Command illustrates the pattern in a lab without a real digest.** Production may use a policy engine/admission control to reject unsigned artifacts or wrong identities. With standalone Docker Compose, **running `cosign verify` in a script before `docker compose up` is an external mechanism**; Compose itself does not perform that verification by default.

### 15.1. Avoid checking A then running B

What **not** to do:

~~~bash
cosign verify ghcr.io/example-org/example-app:stable \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"

# Then pull again using a tag that may have moved!
docker compose up -d
~~~

If `compose.yaml` still uses `:stable`, the registry tag can switch to another digest between verification and deployment. To avoid **time-of-check/time-of-use (TOCTOU)** issues, resolve the digest, verify the digest, and inject **that exact digest reference** into the deployment artifact.

### 15.2. Digest pinning is not a complete supply-chain policy

A Compose file pinning a digest **without verifying the signer** can still pin an attacker-created image. Conversely, verifying a signature yet deploying a mutable tag risks pulling the wrong release.

You need **both**: immutable artifact references **and** trust/policy verification, plus source/CI controls.

## 16. Multi-platform builds and signatures

When building images for multiple architectures:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --provenance=mode=min \
  --sbom=true \
  --tag "$IMAGE:$TAG" \
  --push \
  .
~~~

The registry can hold an **OCI index** containing:

- Platform image manifest for `linux/amd64`.
- Platform image manifest for `linux/arm64`.
- BuildKit attestation manifests for the variants.

When pulling `image@sha256:INDEX_DIGEST`, the runtime picks the matching platform manifest per host/runtime. You must:

1. Verify the exact **index digest** before signing.
2. Define whether verification policy applies to the **index or each platform manifest**.
3. Ensure provenance/SBOM were generated and checked for all target platforms.
4. Run platform-specific smoke tests; signing the index does not prove `arm64` was tested.
5. Do not mistake an `unknown/unknown` attestation manifest for a runnable platform.

Some systems sign only the index; others may require recursive signing or per-platform manifest verification. Cosign supports recursive signing in compatible versions, yet **do not enable it arbitrarily** if policy expects only the root index or the registry handles signatures differently.

### 16.1. Base image digests and provenance materials

Multi-platform base images typically also have an index and platform-specific manifests. When recording materials/provenance, clarify whether you reference the **base index digest or base platform manifest digest**. That is why logging `FROM python:3.13-alpine` alone does not prove every platform uses byte-identical dependencies.

## 17. Trust policy: what must be checked before release?

A release gate can include:

| Policy area | Sample condition | Tool/evidence source |
| --- | --- | --- |
| Artifact identity | Deploy using approved OCI digest | Registry digest, release metadata |
| Image signature | Valid signature from trust root | Cosign verify |
| CI signer identity | Exact approved repository/workflow/ref or key | Fulcio/OIDC certificate claims, key policy |
| Provenance | Right build source, revision, builder ID | Cryptographically bound SLSA/in-toto attestation |
| Dependencies | SBOM has sufficient inventory coverage | SPDX/CycloneDX and appropriate scanner |
| Vulnerabilities | Within approved CVE severity/exploitability thresholds | Scan engine + advisories + policy |
| License/policy | Components satisfy organizational requirements | SBOM and compliance rules |
| Build reproducibility | Reproducible where required | Source pinning, lockfiles, hermetic builder checks |
| Runtime | Image permitted non-root, proper ports/mounts | Docker/Compose config, runtime validation |
| Promotion/rollback | Mirror preserves signatures/attestations and digest | Post-copy registry verification |

**A signature itself is just one policy predicate.** A strong policy answers clearly: *signed by whom, built where, from which source, after which checks, for which release environment*.

### 17.1. SLSA provenance does not replace source review

Even if an image is signed by the release workflow on `main`, anyone permitted to merge malicious code to `main` can create a “properly built” yet dangerous image. Git branch protection, code reviews, CI permissions, dependency pinning, and build isolation remain essential.

### 17.2. Transparency does not replace privacy

Public Sigstore transparency logs can reveal metadata such as repository name, workflow path, commit SHA, or signer identity. For private repositories, assess the threat model and choose private Sigstore, key-based signing, or suitable infrastructure if that metadata cannot be public.

### 17.3. Monitoring continues after signing

Signing an image does not make new CVEs vanish and does not fix runtime vulnerabilities. Re-scan deployed images when new advisories emerge, maintain SBOM tracking, alerting, image rebuilds, and controlled rollouts/rollbacks.

## 18. Misconceptions to avoid

| Misconception | Reality |
| --- | --- |
| “Tag `:v1` is immutable” | Tags can be repointed if registry/policy allows |
| “A digest is a signature” | Digests are content-addressing only; need trust/signer |
| “Signed image = safe image” | Signatures do not check CVEs/malware/code |
| “Docker buildx generating provenance means Cosign-signed” | BuildKit attestations are not necessarily signed DSSE attestations |
| “SBOM = scanned with zero CVEs” | SBOM is an inventory; scanning/policy are separate steps |
| “One `docker image inspect` shows all registry attestations” | Classic image store and registry metadata differ |
| “`--load` and `--push` preserve evidence identically” | Attestation support depends on exporter/image store |
| “`mode=max` is always better and risk-free” | Can expose build-arg values/Dockerfiles |
| “Passing tokens via `ARG` is safe if not echoed” | ARGs can appear in provenance/history and elsewhere |
| “`cosign verify` doesn't need to specify the signer” | Specific keyless identity/issuer is a critical part of policy |
| “Matching a character string in image ref is enough” | Must verify exact digest, not just name |
| “Verify first then deploy by tag is fine” | TOCTOU if the tag is mutable |
| “Copying an image to another registry preserves signatures” | Must verify referrers/signatures at the destination |
| “Having SLSA JSON achieves a SLSA level” | Also depends on builder trust and full system requirements |
| “Signing an index means all platforms were tested” | Multi-platform tests/metadata still must be verified |

## 19. Troubleshooting build attestations and signatures

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| `Attestation is not supported for the docker driver` | Classic Docker image store | Docker Engine/containerd store, Buildx driver, `--push` |
| After build, `docker image inspect` shows no provenance | Used `--load` with an unsupported store | Inspect image in the registry, check exporter |
| `imagetools inspect` shows no attestation manifest | Build flags, exporter, registry not retaining metadata | Buildx version, `--push`, registry index/referrers |
| Provenance lacks Git commit | Build context lacks VCS metadata or different source | Source context/revision, BuildKit settings |
| SBOM empty or missing build dependencies | Scanner scope defaults to final stage | Scan stage/context and scanner capabilities |
| `mode=max` leaks build arg values | Credentials passed via wrong channel | Stop publishing, rotate secret, switch to secret mount |
| Cosign reports `no signatures found` | Unsigned image, wrong digest, registry doesn't retain signature | Check sign/push and exact registry/ref |
| Identity verification fails | Workflow path/branch/fork differs from expected | Inspect certificate claims, update policy through review |
| Issuer verification fails | Different OIDC provider | Check actual issuer and trust policy |
| Certificate invalid in time | Cosign/CA/timestamp/log evidence or clock | Check versions and trusted timestamps |
| Verification fails after mirroring | Metadata/referrers were not copied | Check mirroring tooling and re-verify destination |
| `:stable` verified first, wrong code still deployed | Tag updated between the two steps | Resolve/pin exact digest in deployment |
| `cosign verify-attestation` finds no statement | Only BuildKit attestation present without separate DSSE signature | Check attestation type and policy |
| Dockerfile/base image changed yet tag looks identical | Mutable tag or build cache/pull behavior | Digest, build logs, provenance materials |
| Multi-platform image has only one SBOM | Exporter/inspector retrieved only one platform | Inspect per platform, Buildx attestation settings |
| Registry rejects `push` or `sign` | Missing repository/OCI referrers permissions | IAM/token scopes, registry compatibility |
| `id-token` unavailable | CI permissions/workload OIDC not granted | `id-token: write`, OIDC workflow setup |
| Signed artifact fails policy | CVE/identity/source requirements unmet | Inspect each gate; do not disable policy to deploy |
| Build reproducibility fails | Base tag, lockfiles, timestamps, toolchain unpinned | Pin inputs, record materials, test two builds |

### 19.1. Controlled diagnostic commands

~~~bash
# Versions and builder
docker context show
docker version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap

# Artifact pushed to registry
docker buildx imagetools inspect "$REF"

# Provenance/SBOM in registry
docker buildx imagetools inspect "$REF" \
  --format '{{ json .Provenance.SLSA }}'

docker buildx imagetools inspect "$REF" \
  --format '{{ json .SBOM.SPDX }}'

# Verify signature only after setting real EXPECTED_IDENTITY / ISSUER
cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

`REF`, `EXPECTED_IDENTITY`, and `EXPECTED_ISSUER` must hold **real values** from release metadata/policy; never run examples with placeholders and present the output as production evidence.

### 19.2. Ordered diagnostic workflow

~~~mermaid
flowchart TD
    START["Cannot verify release image"] --> D{"Digest matches build/push output?"}
    D -->|No| REF["Read release metadata, tag, and OCI index digest"]
    D -->|Yes| A{"Registry retains attestation/SBOM?"}
    A -->|No| STORE["Check exporter, builder, image store,<br/>registry OCI support"]
    A -->|Yes| S{"Signature matches digest?"}
    S -->|No| SIGN["CI signing step, key/OIDC permissions,<br/>Cosign, registry referrers"]
    S -->|Yes| I{"Identity/issuer/trust valid?"}
    I -->|No| ID["Check workflow ref, certificate,<br/>trust roots, and policy"]
    I -->|Yes| P{"Provenance/SBOM/policy pass?"}
    P -->|No| POLICY["Builder/source, schema, inventory,<br/>scan, license, CVE gates"]
    P -->|Yes| PASS["Allow deploying exact verified digest"]
~~~

Do not switch to `--insecure-ignore-tlog`, wildcard identities, skip signature checks, or disable scanning just to bypass errors without an approved exception. “Making the pipeline green” must never take priority over preserving the trust model.

## 20. Thought exercises and self-check questions

### 20.1. Scenario analysis exercises

**Scenario A:** CI builds image `api:latest` and scans for CVEs, yet production pulls `api:latest` hours later.

- Problem: mutable tag, no guarantee of identical artifact.
- Proposal: record build output digest, verify signer/attestation, and deploy the exact digest.

**Scenario B:** Image has provenance JSON claiming “source repo on main” without trust proof.

- Problem: self-declared metadata can be forged; builder/source unverified.
- Proposal: enforce trusted builder identity policy and cryptographic binding of evidence, rather than just reading JSON.

**Scenario C:** BuildKit `--provenance=mode=max` exposes a build argument containing an access token.

- Problem: secret exposure even though the build never echoed it.
- Proposal: revoke/rotate token, remove from ARG/ENV, use BuildKit secret mounts, audit registry/CI logs.

**Scenario D:** An image index has provenance/SBOM and is Cosign-signed; admission policy requires a **separate signed SPDX attestation**.

- Problem: BuildKit attestations do not necessarily satisfy an independent signed in-toto DSSE requirement.
- Proposal: confirm the evidence type required by admission policy, add `cosign attest --type spdxjson` when needed, then verify.

**Scenario E:** A multi-platform index is signed, yet linux/arm64 has not passed integration tests.

- Problem: signatures do not replace platform-specific testing.
- Proposal: check per-platform SBOM/provenance, build/test matrix, and policy before release.

### 20.2. Self-check questions

1. **How do tags and digests differ?** Tags are names that can be repointed; digests identify content-addressed artifacts.
2. **Does a SHA-256 digest prove who built the image?** No.
3. **What does a Cosign image signature sign?** It binds the signature to the selected artifact's digest.
4. **Is a signed image guaranteed CVE-free?** No.
5. **What does provenance describe?** Source, materials, builder, and artifact creation process per schema/scope.
6. **What does an SBOM describe?** Software/image components per scanner scope.
7. **Does an SBOM mean a vulnerability scan passed?** No.
8. **What are the three prominent info fields in an in-toto statement?** Subject, predicate type, and predicate.
9. **What must the subject digest be compared against?** The actual artifact digest being verified/deployed.
10. **What provenance level does BuildKit typically emit by default?** Minimal provenance for eligible builds.
11. **What extra info does `mode=max` add?** Build details, Dockerfile/LLB/source maps, and potentially build argument values.
12. **Why not pass secrets via `ARG PASSWORD`?** It can leak via provenance/history/logs/cache.
13. **What is the right way to supply secrets when a build `RUN` needs a token?** BuildKit `RUN --mount=type=secret`.
14. **Do `--sbom=true` and `--provenance=...` automatically Cosign-sign the image?** No.
15. **Why is `--push` needed when storing registry attestations?** The registry exporter preserves metadata alongside the OCI artifact/index.
16. **Does `--load` into the classic store preserve attestations?** Not in the modern way supporting image indices.
17. **Why distinguish image ID from manifest/index digest?** They reference different objects.
18. **Does keyless signing still use keys?** Yes; it uses ephemeral keys and certificates bound to OIDC identities.
19. **What is Fulcio used for?** Issuing certificates binding signing keys to verified identities.
20. **What is Rekor used for?** Transparency log for signing activity and verification evidence.
21. **What rules does keyless `cosign verify` need?** Exact trusted signer identity and issuer, plus artifact digest.
22. **Is a signature from a different GitHub workflow automatically accepted?** No, if policy restricts workflow/ref.
23. **Is a signed image index automatically a separate signed in-toto attestation?** No.
24. **When is `cosign attest` used?** When a predicate needs to be wrapped and signed separately for the artifact.
25. **Why must deployment use the same digest that was verified?** Prevents TOCTOU and mutated tags.
26. **Does a signature guarantee Docker Compose automatically enforces trust?** No; a separate verify gate/admission policy is required.
27. **Why must multi-platform builds check each platform?** Manifests and dependencies differ.
28. **What is needed after copying an image to another registry?** Verify digest, attestations, and signatures at the destination.
29. **Does SLSA JSON prove a specific SLSA level was achieved?** No; builder trust and full requirements must also be evaluated.
30. **Does a signed pipeline still need re-scanning when new CVEs emerge?** Yes.
31. **Why protect release branches and CI actions?** Anyone able to alter workflows/source can alter the signed artifact.
32. **What permission does a GitHub Actions job need for OIDC?** `id-token: write` when requesting identity tokens.
33. **Why avoid wildcard identity verification?** It may accept signers outside policy.
34. **Which parts of a BuildKit attestation must match the artifact?** Subject/platform/materials per schema and policy.
35. **What are the completion criteria for a verifiable release?** Immutable digest, valid signature/identity, matching provenance/SBOM, passing policy gates, and matching deployed vs. verified artifact.

## 21. Official references

- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): roles, storage format, drivers/exporters, and default attestations.
- [Docker Docs – Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): `mode=min`/`max`, SLSA versions, metadata disclosure, `imagetools inspect`.
- [Docker Docs – SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): SPDX SBOMs and stage/context scanning.
- [Docker Docs – Image attestation storage](https://docs.docker.com/build/metadata/attestations/attestation-storage/): OCI index, attestation manifests, OCI artifact format.
- [Docker Docs – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--sbom`, `--provenance`, `--attest`, `--push`, `--metadata-file`.
- [Docker Docs – docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): OCI index/manifest inspection.
- [Docker Docs – Build variables](https://docs.docker.com/build/building/variables/): build args, environment, and provenance-related settings.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): using secret mounts at the proper build stage.
- [Docker Learn – Build a trusted container delivery pipeline](https://docs.docker.com/learn/content/build-a-trusted-delivery-pipeline/): OIDC keyless, CI gates, signing, and digest verification example.
- [Docker Learn – Only run trusted images in production](https://docs.docker.com/learn/content/only-run-trusted-images-in-production/): admission policy and signed SBOM attestations.
- [Sigstore – Cosign quickstart](https://docs.sigstore.dev/quickstart/quickstart-cosign/): signing/verifying images and keyless flow.
- [Sigstore – Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/): certificate identities, OIDC issuers, and public-key verification.
- [Sigstore – In-toto attestations](https://docs.sigstore.dev/cosign/verifying/attestation/): signed in-toto predicates and policy verification.
- [SLSA – Provenance](https://slsa.dev/spec/v1.0/provenance): fields and meanings for build origin.
- [in-toto – Attestation framework](https://github.com/in-toto/attestation): `subject` and `predicate` model.
- [OCI – Image specification](https://github.com/opencontainers/image-spec): manifests/indices and digests.
- [OCI – Distribution specification](https://github.com/opencontainers/distribution-spec): registry API and OCI artifacts/referrers.

**Mental model:** **Digests answer “which exact artifact”**; **signatures answer “who/which key signed that artifact”**; **provenance answers “how/from what source was the artifact built”**; **SBOMs answer “which components does the artifact contain”**. BuildKit can generate provenance/SBOMs and attach them to an OCI index, **yet that is not synonymous with having a Cosign-signed attestation**. Always **build → scan/evaluate policy → sign exact digest → verify exact signer identity/issuer → deploy exact digest**. Do not trust mutable tags, do not put secrets in build args, do not confuse attestations with signatures, and do not assume a signed image is free of all security risks.
