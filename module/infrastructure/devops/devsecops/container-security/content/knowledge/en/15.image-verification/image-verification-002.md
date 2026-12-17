# Signing Images with Cosign and Binding Signatures to Digests

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Image Verification  
> **Topic:** Signing images with Cosign and binding signatures to digests
>
> **Core Problem:** A team builds `registry.example.invalid/team/payments:release`, the scanner reports pass, and CI runs `cosign sign`. The next day, Kubernetes pulls a different image because the `:release` tag was repointed to a new manifest. Operators still see a valid repository and tag. **Which OCI object** must be signed and verified, and by **which signer identity**, to prevent image substitution between build–scan–sign–deploy?

## 1. Learning Objectives and Scope

Signing container images with **Cosign** is a way to attach cryptographic proof bound to **content with a specific digest** for an artifact in a container registry. Properly verifying that signature lets the consumer confirm that a trusted key or identity signed the **exact requested image subject**, supporting distribution and workload deployment policies.

After this lesson, learners will be able to:

1. Distinguish **image tag**, **OCI image/index manifest digest**, **child manifest digest**, **config digest/image ID**, **layer digest**, and file hash.
2. Explain why `repo:tag` is a mutable name, whereas `repo@sha256:<digest>` references immutable manifest content within the appropriate repository/context.
3. Describe how Cosign signs an **OCI subject** using a private key/KMS or keyless OIDC, and why verification requires both **digest + signer trust policy**.
4. Use `cosign sign --key ... IMAGE@sha256:...` and `cosign verify --key ... IMAGE@sha256:...` within proper scope in a **write-authorized lab registry**.
5. Understand the **keyless** mechanism with OIDC identities, short-lived certificates from Fulcio, the Rekor transparency log, and strict certificate identity/issuer verification.
6. Describe where Cosign stores signature artifacts via **OCI 1.1 referrers** in current versions/registry combinations, and understand differences from legacy digest-derived tags.
7. Distinguish signing a **multi-platform image index** from signing each runnable child manifest, and verify accordingly under policy.
8. Prevent **TOCTOU/tag races** by capturing the digest immediately after push, scanning/evaluating that exact digest, signing that exact digest, and deploying that exact digest.
9. Combine signatures with **SBOM, vulnerability scans, provenance/SLSA attestations, secrets management, registry security, and Kubernetes admission policy** without conflating those forms of evidence.
10. Design negative tests for unsigned images, untrusted keys, wrong OIDC issuers, wrong digests, wrong platforms, revoked signers, missing signatures, and registry artifact copies.
11. Troubleshoot common errors: signature not found, unsupported registry, changed signer, tag drift, index/child mismatch, missing registry read permissions, or expired OIDC tokens.
12. Safely execute 8 lab exercises based on **lab artifacts/synthetic data**, without writing to unauthorized registries, creating/running production workloads, or exposing private keys.

This lesson belongs to the **DEVSECOPS_CONTAINER_SECURITY** module, building container security from build through distribution and runtime. Cosign signatures provide one layer of supply-chain assurance; protecting real-world applications also requires vulnerability scanning, SBOM generation, registry hardening, limiting Linux privileges/secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.

**Note:** Syntax and signature storage methods may vary across Cosign v2/v3, OCI registries, and internal policies. Examples follow current Sigstore/Cosign guidance; when running in practice, record `cosign version`, check `--help`, and configure trusted roots, issuers, and registry capabilities. `<...>` values are placeholders, **not immediately usable digests/keys**.

## 2. What Does the Supply Chain Need to Verify?

### 2.1. Adversary Model

An attacker may:

- Have permission to update the `:prod` tag without possessing the private signing key.
- Compromise a build job or a registry token with push access.
- Swap an image tag after CI scanned it but before production pulls it.
- Build a malicious image and self-sign it with an **untrusted** key.
- Steal a signing key and sign arbitrary artifacts.
- Abuse a GitHub/GitLab workflow with OIDC credentials to issue a signature carrying an **out-of-policy identity**.
- Move signatures, strip referrers, or mirror images without metadata.
- Use a single top-level index signature to exploit assumptions that every child was reviewed.
- Push plugins/native binaries outside the image and exploit systems that only verify the app image.
- Downgrade verification policy via fail-open configurations or admission bypasses.

**Cosign can help detect digest substitution when signatures are verified**, but it does not automatically address all of the scenarios above.

### 2.2. Different Types of Assurance

| Control | Reasonable Claim | Not Automatically Guaranteed |
|---|---|---|
| Digest pinning | References exact manifest bytes by digest | That those bytes were built securely |
| Cosign signature verification | A trusted key/identity signed a valid subject/payload | That source code is free of malware or CVEs |
| Fulcio certificate + issuer/identity policy | Ephemeral key bound to verified OIDC identity | That the workflow was not compromised |
| Rekor/log evidence | Signing event recorded/included in log per verification model | That every signing event is benign |
| Signed provenance | Build steps/inputs/outputs attested by an issuer | That attestation contents are automatically truthful |
| SBOM | Components inventoried per tool/scope | That no packaged/static/dynamic code was missed |
| Vulnerability scan/VEX | Findings and impact analysis per source | That all risks are remediated |
| Kubernetes admission | Deployment bound by policy prior to admission | That processes cannot be exploited post-start |
| Runtime monitoring | Visibility into observed behavior | Complete coverage / zero blind spots |

### 2.3. Questions to Ask When Verification Succeeds

Instead of saying "the image is safe because it is signed", ask:

1. **Which artifact?** What is the exact digest—index or child?
2. **Who signed?** Which public key or certificate identity/issuer?
3. **What is the signer authorized to sign?** Which repository, workflow, environment, branch/tag?
4. **When?** Is there valid log/timestamp proof under verification policy?
5. **From where?** Are builder provenance and source commit separately verified?
6. **Was the right artifact deployed?** Do Pod/imageID/runtime refs match policy?
7. **Can it be bypassed?** What about paths via init containers, sidecars, mirrors, ephemeral workloads, plugins?
8. **Is trust still valid?** Has the key/issuer/workflow been revoked/compromised?

## 3. OCI Images Consist of Objects with Distinct Digests

### 3.1. Image Manifest

An OCI image manifest contains references to **config** and **layers**, along with format-specific media types/annotations. The digest is typically SHA-256 over the **exact bytes of the manifest JSON**, not a naive direct hash over all files.

```text
OCI image manifest (digest M)
    ├── config descriptor (digest C)
    ├── layer 0 descriptor (digest L0)
    ├── layer 1 descriptor (digest L1)
    └── ...
```

Changing config/layer descriptors, media types, or manifest bytes changes M. Never assume a hash computed over an unpacked filesystem equals the manifest digest.

### 3.2. Image Index / Docker Manifest List

A multi-architecture image typically uses an OCI **index** or Docker manifest list:

```mermaid
flowchart TD
    TAG["registry.example.invalid/app:v1\nmutable tag"] --> I["OCI index\nsha256:I"]
    I --> A["linux/amd64 manifest\nsha256:M1"]
    I --> B["linux/arm64 manifest\nsha256:M2"]
    I --> META["Optional attestation descriptors"]
    A --> C1["config sha256:C1"]
    A --> L1["layers"]
    B --> C2["config sha256:C2"]
    B --> L2["layers"]
```

The same tag can point to index I today and I2 tomorrow. Index I holds references to M1/M2; **M1 and M2 usually differ** because native libraries, base images, CPU architectures, or compiled binaries differ.

### 3.3. Four Easily Confused Digests

| Reference | What It Identifies | Primary Operation |
|---|---|---|
| `image@sha256:I` | OCI index / manifest list | Sign and verify **index subject** |
| `image@sha256:M1` | Child manifest `linux/amd64` | Sign and verify **child subject** |
| `sha256:C1` | Config object; local Docker image ID often displays this | Not automatically the index/manifest digest |
| `sha256:L1` | Compressed layer blob | Not automatically the image manifest digest |

`docker image inspect .Id` or a CRI `imageID` **does not always equal the index digest**; know which object each tool displays.

### 3.4. A Digest Is a Content Identifier, Not a Certificate of Virtue

Digests provide content addressing/integrity when real bytes are fetched and hashed. Yet a malicious image also has a valid digest. **A digest does not prove origin**; a signature by a trusted identity plus policy establishes assurance about *who approved/signed the subject*.

### 3.5. Manifest Media Types and Bytes Still Matter

When a registry mirror or copy tool converts an OCI manifest to Docker schema or reserializes JSON, the manifest digest can change even with identical layers. Signature evidence for the old digest **does not automatically** apply to the new digest; verify mapping/retag/copy with appropriate tooling.

## 4. Mutable Tags, Immutable Digests, and Races Between Steps

### 4.1. Tag-Swap Example

```text
10:00 Build v1 -> manifest digest D1
10:03 Scan registry/team/app:release (currently pointing to D1) -> PASS
10:04 Another job pushes D2 and updates :release -> D2
10:05 CI runs cosign sign registry/team/app:release -> signs D2
10:07 Pod pulls registry/team/app:release -> receives D2
```

The scanner evaluated D1 while the signature attached to D2. **Both operations can succeed** and the dashboard still shows "scan PASS, signed", yet they did not attest the same artifact.

### 4.2. The Right Chain: Pin the Digest

```text
Build + push -> RESOLVE D1 ONCE
    -> SBOM(subject D1)
    -> Vulnerability scan(target D1)
    -> Signature(subject D1, trusted signer)
    -> Provenance(output D1)
    -> Registry promotion/D1 retention
    -> Deploy image@sha256:D1
    -> Verify running artifact + admission policy
```

For multi-platform builds, capture index I and the **list of children M1/M2** at release time, verifying scope at every step.

### 4.3. "Sign Tag" and "Verify Tag" Are Not Syntactically Wrong, but Wrong as a Workflow

Cosign can accept a tag and resolve it to a digest at runtime. The risk lies in **resolution timing**. If CI scans a tag and signs the tag at two different instants, there is no invariant enforcing the same subject.

Therefore, prefer **`IMAGE@sha256:<DIGEST>` for sign/verify/deploy**; use tags solely for discovery or human-readable release labels.

### 4.4. A Signed Tag Does Not Make the Tag Immutable

Signing D1 does not stop anyone from moving `:prod` to D2. Combine:

- Registry permissions separating push/tag/sign/promote.
- Immutable tag policies where supported by the registry (as an added layer).
- Digest-only deployments/allowlists.
- Continuous observation of deployed digests.
- Admission checking exact signer/subject and registry namespace.
- Digest-based artifact retention and rollback.

## 5. How Are Cryptographic Signatures Bound to Digests?

### 5.1. Minimal Mental Model

Digital signing does not "stamp a tag string"; it signs a payload/statement **containing the content digest identifier** per the Cosign format in use. During verification, the tool:

1. Extracts the subject from the target reference.
2. Discovers matching signatures/bundles in the registry or provided source.
3. Verifies the signature against the public key/certificate chain and trust roots.
4. Verifies **claims/subject digest binding** against the requested manifest.
5. For keyless signing, checks certificate identity, OIDC issuer, and transparency/inclusion/timestamp per policy.
6. Returns pass only if a signature satisfies the required conditions.

**Important example:** a valid signature for D1 **does not verify D2**. Similarly, a signature by unknown public key `P-unknown` may be cryptographically valid yet **rejected by policy** because the key is unauthorized to sign this product.

### 5.2. Do Not Assume Every Cosign Version Uses the Same Payload Shape

In historical Cosign formats, outputs could carry `critical.image.docker-manifest-digest`; newer implementations can use **Sigstore bundles/in-toto statements** and OCI referrers. **Do not hardcode a single JSON path** as a mandatory check across all Cosign v2/v3 builds.

What remains invariant is that **the signature subject is bound to the exact digest and a trusted signer**. To inspect details, use a verifier/cosign version supporting the actual payload and output format.

### 5.3. Properly Scoped Diagram

```mermaid
flowchart LR
    I["OCI manifest bytes"] --> HASH["sha256 digest D1"]
    HASH --> PAYLOAD["Signature payload/subject D1"]
    K["Private key or ephemeral OIDC signing key"] --> SIGN["Digital signature"]
    PAYLOAD --> SIGN
    SIGN --> REG["Registry: signature artifact/referrer"]
    PAYLOAD --> REG
    REG --> VERIFY["Cosign verifier"]
    EXPECT["Expected image@sha256:D1"] --> VERIFY
    TRUST["Trusted public key or cert identity + issuer"] --> VERIFY
    VERIFY --> RESULT{"Cryptographic + subject + trust checks"}
    RESULT -->|"Pass"| ALLOW["Eligible for policy evaluation"]
    RESULT -->|"Fail"| DENY["Deny or manual review"]
```

**Eligible for policy evaluation** does not mean vulnerability scans, SBOMs, or business release approvals have passed.

## 6. Cosign and the Sigstore Ecosystem

### 6.1. Core Components

- **Cosign:** CLI/library to sign and verify container artifacts/blobs/attestations.
- **Fulcio:** Certificate Authority issuing short-lived signing certificates for OIDC-authenticated identities in keyless workflows.
- **Rekor:** Transparency log providing verifiable signing events and inclusion/timing evidence under the trust model.
- **OIDC identity provider:** Google/GitHub Actions/GitLab/... supplying authenticated identities suitable for the signing flow.
- **Sigstore trust roots/TUF:** distributes/establishes foundational keys/certificates as configured by the organization.
- **OCI registry:** stores image manifests/layers and signatures as OCI artifacts/referrers.
- **Policy engine/admission controller:** enforces **who may sign what**, blocking unsigned/untrusted images at deployment.

Cosign **is not a registry**, and does not replace Docker Buildx, Trivy/Grype, or the Kubernetes control plane.

### 6.2. Key-Based vs. Keyless: Same Goal, Different Root of Trust

| Property | Key-Based | Keyless |
|---|---|---|
| Private signing key | Owned by team/KMS | Ephemeral key during signing session |
| Signer verification | Trusted public key/KMS key identity | Fulcio cert subject + OIDC issuer/identity |
| Key lifecycle | Must protect, rotate/revoke | OIDC credentials/workflow identities and cert trust |
| Primary risks | Key theft, key leakage, signer overprivilege | OIDC/workflow compromise, overly broad identity matching |
| Best suited for | Enterprise PKI/KMS, offline/air-gapped workflows | CI with workload identity, interactive developer OIDC signing |
| Time evidence | Depends on signature/log/timestamp config | Short-lived certificate and transparency/timestamp evidence per policy |

Keyless **does not mean "no keys"**: an ephemeral signing key is still used; the difference is not having to manage a long-lived private key file to establish identity.

### 6.3. What Can Fulcio and Rekor Guarantee?

Fulcio issues certs binding a short-lived public key to an OIDC identity. Rekor supports transparency/inclusion evidence to verify a signing event was logged under the protocol. However:

- An authenticated identity **does not prove the build was clean**.
- "Present in Rekor" **does not prove the image is free of malware**.
- Timestamp/log proofs must be verified, not merely glancing at a log URL.
- Consumers must still configure a valid **issuer + identity + product scope**.

### 6.4. Common Mistake in Keyless Verification

Some demos pass `--certificate-identity-regexp=.*` and `--certificate-oidc-issuer-regexp=.*` for convenience. **Never use catch-all identity regexes in production.** That effectively permits "anyone with a valid cert can sign", failing to verify the intended team/release workflow.

## 7. Choosing the Unit of Signing: Image Index or Each Child Manifest?

### 7.1. Signing an Index Digest

If you sign `repo@sha256:I`, the signature proves a trusted signer signed **index I**, which points to child manifests M1/M2. This helps when policy approves the **entire multi-platform release**.

However, a policy that only checks child M1 **will not automatically** locate a signature on I unless it resolves child→index and reliably verifies the index structure as well. Conversely, signing M1 alone does not prove M2 was approved.

### 7.2. Recursive Signing When Required by Policy

Cosign versions provide `--recursive` for multi-architecture images:

```bash
# Run only against a multi-platform image in an authorized LAB registry.
cosign sign --key cosign.key --recursive \
  registry.example.invalid/lab/multi@sha256:<INDEX_DIGEST>
```

Per Cosign guidance, this can sign the index and referenced discrete images. **Do not assume every `unknown/unknown` descriptor is a runnable child**; check actual media types and options, and inspect signed artifacts using `cosign tree`/per-child verification.

### 7.3. Decision Table

| Deployment Need | What to Sign? | What to Verify? |
|---|---|---|
| Approve entire release index | Index I | Index I signature + policy |
| Allow admission by child image | Children M1/M2 per platform | Signature on the exact running child |
| Both release approval and child enforcement | I and M1/M2 (or policy-supported proof chain) | Exact index, exact child, and links |
| Single-arch `linux/amd64` build only | Manifest M1 | M1; do not assume ARM64 approval |
| SBOM/CVE for multi-arch | Each runnable child + index mapping | SBOM/scan exact subjects before signing |
| Non-runtime attestations in index | Separate attestation descriptors | Verify per attestation subject/trust |

### 7.4. Beware "One Tag, Two Manifests"

The same `:v1` can be rebuilt, changing index I→I2. Even if M1 and M2 are signed, **never assume I2 was approved**; index contents or platform mappings may have changed. Re-verify the release subject.

## 8. End-to-End Workflow: Build, Push, Capture Digest, Sign, and Verify

### 8.1. Separating Permissions Across Steps

An authorized release pipeline:

1. **Build** image from reviewed source commit/lockfile.
2. **Push** to a lab registry or release repo writable by CI.
3. **Capture digest** immediately after push; understand index/child semantics.
4. **Scan + SBOM** on the exact artifact digest without re-resolving mutable tags at each step.
5. **Approve** per policy covering CVEs, VEX, provenance, and tests.
6. **Sign** the exact approved digest with a trusted identity/key.
7. **Verify** via public key or certificate identity/issuer, checking subject digest.
8. **Promote** immutable reference to the next environment; preserve referrers/signatures.
9. **Deploy** by digest and enforce at admission/pod runtime.
10. **Monitor** tag drift, new CVEs, signature revocations/trust changes, and runtime component drift.

### 8.2. Command to Determine Digest Before Signing

In a lab environment with Docker Buildx and **read** access to the registry:

```bash
# Tag is solely for locating the artifact; never use as final signing subject.
docker buildx imagetools inspect \
  registry.example.invalid/lab/payments:release-candidate
```

Sample output:

```text
Name: registry.example.invalid/lab/payments:release-candidate
MediaType: application/vnd.oci.image.index.v1+json
Digest: sha256:<ACTUAL_INDEX_DIGEST>
Manifests:
  Name: ...@sha256:<ACTUAL_AMD64_DIGEST>
  Platform: linux/amd64
  Name: ...@sha256:<ACTUAL_ARM64_DIGEST>
  Platform: linux/arm64
```

This is **illustrative output**, not from an actual execution. If the registry returns a single manifest instead of an index, the signing subject is that **single manifest** digest.

### 8.3. Avoid Running `docker pull` Just to Grab a Tag for Signing

Cosign works directly against OCI registries. In remote workflows, resolve digests via Buildx, Crane, registry APIs, or the build-push step's output. There is no need to pull or run an untrusted container locally to sign it.

### 8.4. TOCTOU Control Sequence

```mermaid
sequenceDiagram
    participant CI as Trusted CI
    participant REG as Container registry
    participant SEC as SBOM/Scanner
    participant SIGN as Cosign signer
    participant DEP as Deployer
    CI->>REG: Push image release
    REG-->>CI: Immutable digest D1
    CI->>SEC: Evaluate image@D1
    SEC-->>CI: Report subject D1
    CI->>SIGN: Sign image@D1
    SIGN->>REG: Store signature for D1
    CI->>SIGN: Verify image@D1 with trust policy
    SIGN-->>CI: Valid signature/subject D1
    CI->>DEP: Deploy image@D1
    DEP->>DEP: Admission verifies actual image subject
```

If the scanner returns a report for D2, the pipeline must **fail** rather than copying D2's `PASS` status to D1.

## 9. Signing Images with Asymmetric Key Pairs

### 9.1. How It Works

The **private key** signs the payload; the **public key** verifies it. Anyone holding the public key **cannot** use it to forge a signature. With key-based signing, consumers must have a **trusted channel for distributing public keys** or key identities. If an attacker replaces the public key with their own, the trust model breaks even though verification reports "valid" under the new key.

### 9.2. Generating a Keypair in the Lab

**Strictly on the learner's lab machine**, in a dedicated authorized directory—never in a production workspace:

```bash
# Generates cosign.key (PRIVATE) and cosign.pub (PUBLIC).
cosign generate-key-pair
```

Cosign prompts for/supports a passphrase on the private key depending on version. Never use an empty passphrase in production. This produces **cosign.key** and **cosign.pub** in the current directory.

Ensure:

- Never commit `cosign.key` to Git.
- Never place `cosign.key` inside container image layers, build contexts, or registries.
- Never print private keys in logs, tickets, chats, or downloadable artifacts.
- Restrict ACLs/permissions and manage backups/rotation.
- For production CI, prefer KMS/HSM/workload identity.
- Once lab keys are no longer needed, clean them up per secure storage procedures.

### 9.3. Signing the Exact Digest in the Lab Registry

```bash
# Replace with the real repository/digest of an image you own.
cosign sign --key cosign.key \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

This command **writes a signature artifact to the registry**, requiring appropriate push/sign permissions and an existing image subject. Do not run literally with `example.invalid`/placeholders; **never sign production repositories for learning**.

### 9.4. Verifying with a Trusted Public Key

```bash
cosign verify --key cosign.pub \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

On success, it proves at least one signature satisfies the inputs and verification policy in use. **It does not prove every signature in the registry is valid**, nor does it prove the source commit unless provenance is checked separately.

### 9.5. A Different Digest Must Fail Without a Valid Signature

```text
Image D1: signed with trusted key K.
Image D2: distinct digest; no trusted signature.

verify(D1, K-public): PASS
verify(D2, K-public): FAIL
```

If D2 has its own valid signature from key K, verifying D2 can also PASS; that is a **separate signature for distinct content**, not D1's signature reused for D2.

### 9.6. Public Key Pinning Is Required, Not "Any `.pub` File"

An attacker can create `malicious.key/pub`, sign D2, and hand you `malicious.pub`. Cryptographic verification succeeds with the attacker's public key; **authorization policy** must verify that the public key belongs to the allowlist of trusted signing authorities.

## 10. Keyless Signing with OIDC

### 10.1. Keyless Flow

1. Cosign obtains/is issued an OIDC token in an eligible environment.
2. Sigstore Fulcio verifies identity and issues a short-lived certificate bound to an ephemeral public key.
3. Cosign creates a digital signature over the digest subject.
4. The signing/upload flow stores signature/certificate/log evidence/bundle per Cosign version.
5. The consumer verifies the Fulcio trust chain, **exact certificate identity and OIDC issuer**, signature/subject digest, and transparency/timestamp evidence per policy.

```mermaid
flowchart TD
    WF["CI workflow / developer identity"] --> OIDC["OIDC provider"]
    OIDC --> FULCIO["Fulcio short-lived cert"]
    WF --> COSIGN["Cosign ephemeral signing key"]
    FULCIO --> COSIGN
    COSIGN --> SIGN["Signature bound to image digest D1"]
    SIGN --> REKOR["Rekor transparency evidence"]
    SIGN --> REG["OCI registry signature/referrer"]
    REKOR --> VER["Verifier"]
    REG --> VER
    TRUST["Trusted Fulcio root + exact identity/issuer"] --> VER
    SUB["Expected image@sha256:D1"] --> VER
```

### 10.2. Keyless Signing Command

In an authorized environment (interactive OIDC or CI with valid workload identity):

```bash
cosign sign \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Omitting `--key` tells Cosign to attempt keyless/identity flow depending on version and environment. It may require browser login, an OIDC token, or configured Sigstore services; **do not assume** air-gapped environments can run public keyless signing out of the box.

### 10.3. Verification Command Enforcing Identity and Issuer

```bash
cosign verify \
  --certificate-identity="https://github.com/acme/release-repo/.github/workflows/publish.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

The identity above is a **GitHub Actions identity example**, not a real authorized domain or workflow. In production:

- Substitute the subject confirmed from a trusted release job's certificate.
- Verify the exact OIDC issuer; matching identity string alone is insufficient.
- Enforce branch/workflow/ref/environment trust per real CI policy.
- Never use `.*` wildcards matching arbitrary users/repositories.
- Ensure authorization restricts signing to specific jobs/releases for selected repos.

### 10.4. Keyless Signatures Are Not "Anonymous"

On the contrary, signer identity is the core of the trust model. The Fulcio certificate binds an identity to the ephemeral key. Consumers must ask: **"Who has permission to execute this workflow/identity and publish this artifact?"**

An attacker compromising a trusted CI workflow can still generate cryptographically valid signatures. Therefore protect branches/environments, workflow permissions, dependencies/actions, and release approvals.

### 10.5. OIDC Tokens Are Sensitive Even Though They Are Not Private Keys

OIDC bearer tokens can be used to request signing certs during their validity window; never print tokens in logs. In GitHub Actions, grant `id-token: write` only to the signing job that needs it, not untrusted PR steps or arbitrary jobs.

## 11. KMS/HSM-Managed Keys and Lifecycle Governance

### 11.1. Why Use KMS?

In production, managed KMS or HSMs keep private keys from being exported as easily copied files. Cosign supports provider-specific key URIs, such as:

```bash
# Syntax illustration; requires a real key URI and authorized IAM permissions.
cosign sign \
  --key "gcpkms://projects/<PROJECT>/locations/global/keyRings/<RING>/cryptoKeys/<KEY>/versions/<KEY_VERSION>" \
  registry.example.invalid/team/payments@sha256:<ACTUAL_DIGEST>
```

Provider URIs (`awskms://`, `azurekms://`, `gcpkms://`, `hashivault://`, etc.) follow different rules by Cosign version and KMS system. Do not copy URI formats across providers.

### 11.2. Separating IAM Permissions

| Role | Permitted Actions | Disallowed Actions |
|---|---|---|
| Build job | Push artifact to staging repo; capture digest | Modify production policy |
| Signer job | KMS sign action for authorized key/repository | Export private key, KMS admin |
| Verifier/admission | Read public key/trusted root; read registry | KMS sign/push image |
| Registry promoter | Promote/copy artifact with trace | Bypass attestation/signature checks |
| Security admin | Configure trust roots/policies under review | Unilaterally approve unaudited releases |

### 11.3. Public Key Retrieval Alone Is Not Always Enough

Verification can use a public key exported through a trusted channel or a KMS URI when the verifier has corresponding access. When exporting a public key from KMS, protect the **authenticity of the public key file**, rather than distributing it anywhere without integrity checks.

### 11.4. Rotation/Revocation and Key Compromise

When a signing key is exposed:

1. Immediately suspend use of the key and associated signing workflows.
2. Revoke/disable the key in KMS/trust policy where feasible.
3. Identify signatures/images signed during the compromise window.
4. Do not assume "signature valid == trusted" post-compromise.
5. Create a new key/identity and re-attest/re-approve artifacts per policy.
6. Update verifier/admission trust roots/allowlists and event monitoring.
7. Retain audit history; never delete evidence to hide an incident.

**A signature created with a compromised key can remain cryptographically valid**, making revocation/allowlist policies and timing controls essential.

## 12. Storing Signatures in OCI Registries

### 12.1. OCI 1.1 Referrers and History

Current Sigstore documentation describes Cosign signatures as OCI 1.1 **referrer artifacts** linked to a subject digest. Older deployments/Cosign versions use **digest-derived tags** such as `sha256-<DIGEST>.sig` or `.cosign`; tools and registries exhibit varying compatibility/fallback behaviors.

**Never hardcode** an assumption that every registry carries a `sha256-D.cosign` tag or that every version uses OCI referrers. When verifying in practice, check:

- `cosign version` and `cosign sign --help`.
- Registry OCI artifact/referrers support.
- Signature storage location (same repository or configured `COSIGN_REPOSITORY`).
- Sign/verify output and `cosign tree`.
- Authentication/authorization for referrers.

### 12.2. Inspecting Signature Artifacts with Cosign

```bash
# Read-only against a lab registry containing signatures.
cosign tree \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Output depends on registry/cosign version. `cosign tree` is useful for seeing linked signatures/attestations, **not cryptographic verification**: trust decisions require running `cosign verify` and policy checks.

### 12.3. Signatures in the "Same Registry" Do Not Guarantee Safety

Registries may permit multiple users to upload signatures. An attacker could attach a signature using their own key. Always verify against **trusted keys/identities**, not mere existence.

Additionally, registries may enforce TTL/GC policies that purge signature artifacts or leave them missing after a copy. Define retention and copy strategies for subjects **together with linked signatures/attestations**.

### 12.4. Registry Compatibility

Some registries have inconsistent referrer support; common errors include:

- HTTP 404/405/415 or unsupported manifest/media types.
- Cross-repository permission denied.
- Artifact uploaded yet verify fails to discover it.
- Mirrors copying only image manifests/layers and dropping referrers.
- Registry retention deleting orphaned signatures.
- Legacy Cosign v2 and Cosign v3 looking in different places.
- Network proxies or custom CAs blocking TLS.

Never paper over these in production using `--allow-insecure-registry`/HTTP. Verify registry trust, versions, credentials, and OCI referrers compatibility.

### 12.5. Signature Storage and Source Registry Policy

By default Cosign stores signatures in the same repo as the image. With `COSIGN_REPOSITORY`, signature storage can be redirected to another repository depending on configuration; this affects permissions, discovery, and deletion.

Document the **subject repo → signature repo mapping**; verifiers must access the right location, and release gates must prevent cross-tenant signature abuse.

## 13. Verification Is More Than "Has a Signature"

### 13.1. Four Necessary Conditions

A production verifier should confirm:

1. **Exact bytes:** requested digest matches the signed subject.
2. **Valid signer:** public key or OIDC certificate identity+issuer is trusted.
3. **Proper authority:** signer is authorized for this repository/product/release branch.
4. **Valid trust state:** key/issuer is not revoked, evidence is not stale per policy.

Additional conditions may include provenance, SBOM/scans, release approval, minimum SLSA level, current CVE/VEX state, and workload configuration.

### 13.2. Signature Presence vs. Verified Signature

```text
Registry shows:
  image D1
  attached signature S1, issuer unknown
  attached signature S2, approved CI workflow

Policy:
  accept trusted CI issuer with exact workflow identity

Outcome:
  S1 cryptographically valid but not authorized
  S2 valid and authorized
  Image D1 may pass signature gate
```

Do not require every signature to be trusted if policy defines **at least one authorized signature** as sufficient; if policy requires quorum/multiple signers, verify **distinct authorized identities** and scope. Standard Cosign verification typically passes when **at least one signature** matches criteria, not a quorum by default.

### 13.3. Never Disable Subject Claim Checks

Some versions offer flags like `--check-claims=false` for legacy/custom payloads. **Never disable claim verification to turn a signature mismatch into PASS** in production pipelines. Subject digest binding is the core purpose of this lesson.

### 13.4. Be Careful with `--insecure-ignore-tlog` or Skip-Signature Semantics

Flags skipping transparency log or signature verification (if present in a tool/version) suit only carefully engineered special cases, such as offline enterprise trust with equivalent proof mechanisms. Never copy these flags from blogs into release gates to work around Rekor errors. When verification fails, triage root cause and fix trust/config instead of silently weakening policy.

## 14. Limits of Signatures: "Signed" Does Not Mean "Trusted Build"

### 14.1. Two Images Both Signed, Different Trust Levels

Suppose:

- D1 was built by an official protected release workflow from reviewed commit C1.
- D2 was built by a compromised CI action, yet the job still held the release signer OIDC identity.
- Both D1 and D2 were successfully keyless-signed.

Signature verification may PASS for both if the signer identity is trusted. Only **signed build provenance, isolation, pinned dependencies, and workflow hardening** add the ability to verify whether D2 actually came from approved source/inputs.

### 14.2. Build Provenance and Attestations

An **attestation** is a structured statement about an artifact, signed so consumers can verify the issuer and statement subject. For instance, in-toto/SLSA provenance records source repository, commit, builder, build type, and input/output digests.

Cosign provides `cosign attest` and `cosign verify-attestation`. A valid attestation still requires checking:

- Correct subject digest.
- Policy-approved predicate type/schema.
- Authorized attestor identity.
- Assertions consistent with a trusted build platform.
- Scans/SBOM/provenance within the same release chain.
- Timestamps and policy freshness.

### 14.3. Signature, SBOM, and VEX Are Independent Evidence

An SBOM can be inaccurate or omit components; a VEX document can falsely claim `not_affected` based on flawed reachability assumptions. Signing those documents only provides **integrity/issuer evidence**—it does not upgrade the quality of their contents.

Never let CI treat a signed empty SBOM as proof of zero dependencies or a signed VEX `not_affected` as a completed remediation ticket.

### 14.4. Defense in Depth

```mermaid
flowchart TD
    CODE["Reviewed source + dependency locks"] --> CI["Isolated trusted build"]
    CI --> D["OCI digest D"]
    D --> SIG["Cosign signed digest"]
    D --> SB["SBOM + vulnerability scan"]
    CI --> PROV["Signed provenance attestation"]
    SB --> VEX["CVE/VEX triage"]
    SIG --> GATE["Release trust policy"]
    PROV --> GATE
    VEX --> GATE
    GATE --> DEP["Digest-pinned Kubernetes deploy"]
    DEP --> OBS["Runtime drift + incident monitoring"]
```

## 15. Blob Signing vs. Registry Image Signing

### 15.1. Two Subject Types

| Command | Subject | Signature Source |
|---|---|---|
| `cosign sign` | Image/OCI artifact digest in registry | Registry referrer/signature artifact or bundle per flow |
| `cosign verify` | Image/OCI artifact reference | Registry/bundle and trust policy |
| `cosign sign-blob` | Raw bytes of a file blob | Output signature/bundle file |
| `cosign verify-blob` | Blob bytes + signature/bundle | Local/remote bundle + key/identity |

Never run `cosign sign-blob Dockerfile` and conclude the **final OCI image** is signed. Conversely, an image signature does not sign source tarballs, external binary plugins, or standalone SBOM files.

### 15.2. Keyless Blob Bundles

Sigstore docs demonstrate `cosign sign-blob --bundle ...` and `cosign verify-blob --bundle ...` with certificate identity+issuer. In Cosign v3, bundle formats are standard; track tool versions and **blob** metadata separately.

### 15.3. Runtime Plugins Loaded Outside the Image

If a Pod downloads `/plugins/foo.so` after pulling image D1, D1's signature **does not cover those future bytes**. Verify exact plugin digests/signatures in the plugin registry/loader, and correlate deployment/runtime inventory with image D1.

## 16. Registry, Network, and Credentials During Verification

### 16.1. Required Permissions

- Sign: read image subject and write signature artifact to configured storage.
- Verify: read subject and signatures/referrers (except offline bundle flows).
- Build/push: write artifacts, without default KMS signer permissions.
- Kubernetes admission: read registry metadata, trust roots/policies, and sometimes external verification services.

Use short-lived **least-privilege tokens** and scoped registry robot accounts; never put Docker registry passwords into shell history or logs.

### 16.2. TLS and Internal CAs

Private registries using custom CAs must have the trusted CA configured in the proper path/system trust store. An `x509 unknown authority` error must never be resolved by disabling TLS verification in production. Check:

1. CA chain/certificate SAN/hostname.
2. DNS, proxy, registry ingress, and system clock.
3. Cosign registry options and OS trust store.
4. Exact registry hostname in the image reference.
5. Auth scopes for blobs/manifests/referrers.

### 16.3. Authentication Can Be Confused with Integrity

A successful `docker login` only proves the account has registry access; it does not verify the image signer. Registry TLS protects transport and server identity, not that the image was built by a trusted release workflow.

### 16.4. Never Put Secrets in Annotations

Cosign signatures can store metadata/annotations. Never attach API tokens, private source links, personal information, or secrets to annotations: they may appear in the registry, transparency evidence, and consumer logs. Metadata such as release ID/commit generally belongs in signed provenance or validated non-sensitive annotations.

## 17. CI/CD: Binding All Evidence to the Same Digest

### 17.1. Sample Pipeline

Suppose release `payments 1.4.0` comes from commit C. CI must maintain the invariant:

```text
source C
  → build job J
    → OCI index digest I
      → child manifests M1 (amd64), M2 (arm64)
        → SBOM(M1), SBOM(M2)
        → scan(M1), scan(M2)
      → trusted sign(I[, M1, M2])
      → signed provenance(subject I + output details)
      → release approval(I)
      → deploy(I)
```

**No step may re-fetch `:latest` to replace I.** If a step uses a tag for UI display, it must still assert the resolved digest equals I.

### 17.2. Fail-Closed Pseudocode

```text
release_index = push_image_and_get_digest()
assert release_index is an OCI index or expected single manifest

children = resolve_runnable_children(release_index)
assert children match expected_platform_matrix

for each child in children:
    sbom = generate_sbom(child.digest)
    scan = vulnerability_scan(child.digest)
    assert sbom.subject_digest == child.digest
    assert scan.target_digest == child.digest
    assert scan_meets_policy(scan)

assert build_provenance.output_subject == release_index.digest
assert build_provenance.builder_is_trusted
assert human_release_approval_subject == release_index.digest

sign_with_trusted_identity(release_index.digest)
if policy requires per_child_signatures:
    sign_each_child(children)

assert verify_signature(
  subject=release_index.digest,
  trusted_signer=release_signer_policy
)

promote_by_digest(release_index.digest)
deploy_by_digest(release_index.digest)
record_actual_runtime_digests()
```

This is **pseudocode**, not a real API program. Most critical is **exact digest equality** across reports; never "join by tag" and assume steps evaluated the same subject.

### 17.3. Release Record Structure

```yaml
release_record:
  service: payments
  source_commit: "<COMMIT_SHA>"
  build_job: "<CI_JOB_ID>"
  image_repository: "registry.example.invalid/team/payments"
  image_index_digest: "sha256:<INDEX_DIGEST>"
  children:
    linux/amd64: "sha256:<AMD64_MANIFEST_DIGEST>"
    linux/arm64: "sha256:<ARM64_MANIFEST_DIGEST>"
  sbom_subjects:
    - "sha256:<AMD64_MANIFEST_DIGEST>"
    - "sha256:<ARM64_MANIFEST_DIGEST>"
  scanner_report_subjects:
    - "sha256:<AMD64_MANIFEST_DIGEST>"
    - "sha256:<ARM64_MANIFEST_DIGEST>"
  signature:
    signer_identity: "<APPROVED_SIGNER_IDENTITY>"
    issuer: "<EXPECTED_OIDC_ISSUER>"
    verified_index_subject: "sha256:<INDEX_DIGEST>"
  deployment:
    image_reference: "registry.example.invalid/team/payments@sha256:<INDEX_DIGEST>"
  exceptions: []
```

This is an **illustrative internal schema**, not a mandatory OCI/Sigstore field set. Never log raw credentials or OIDC tokens.

### 17.4. When Build Output Is Single-Platform

Do not fabricate dummy M1/M2 indices. A standalone OCI manifest digest M is a sufficient subject. Distinguish the artifact type returned by the registry via `docker buildx imagetools inspect`.

## 18. Keyless in CI: Workflow Identity Is the Trust Boundary

### 18.1. Architectural GitHub Actions Example

A protected release job may need permissions such as:

```yaml
# PSEUDO WORKFLOW — do not deploy verbatim.
name: signed-release
on:
  push:
    tags:
      - "v*"
permissions:
  contents: read
  id-token: write
  packages: write

jobs:
  release:
    # Release environment must be protected by approvers/policy.
    runs-on: ubuntu-latest
    steps:
      - name: Build and push approved artifact
        run: |
          # Production: use pinned build tooling/actions and narrow-scoped registry tokens.
          # Capture IMAGE_DIGEST from build/push output, never from a mutable tag.
          echo "pseudocode: push image and capture digest"

      - name: Sign exact digest
        run: |
          cosign sign "$IMAGE_DIGEST"

      - name: Verify exact digest and signer
        run: |
          cosign verify \
            --certificate-identity="$APPROVED_WORKFLOW_IDENTITY" \
            --certificate-oidc-issuer="$APPROVED_OIDC_ISSUER" \
            "$IMAGE_DIGEST"
```

This template is an **architectural skeleton**, intentionally lacking real build/push steps or secret wiring and not yet a valid ready-to-run GitHub Action. Implementers must supply job outputs/permissions/signer trust/release approvals. `$IMAGE_DIGEST` must hold the **full `repo@sha256:...`**, never a tag.

### 18.2. Protecting Issuer/Identity

Trust policy should constrain:

- Allowed GitHub organization/repository.
- Workflow file path and protected branch/tag/ref.
- Environment/release approval requirements.
- Exact OIDC issuer.
- Job/workflow identity not originating from an untrusted fork PR.
- Branch protection and workflow edit permissions.
- Corresponding allowed image repository namespace.
- Trusted Fulcio/Rekor/trusted root system.

If trust policy accepts any identity issued by GitHub, an unrelated repository can sign its own image and pass the verifier unless subject/repository scope is checked.

### 18.3. Never Print ID Tokens to `stderr`/Logs

OIDC tokens carry short-lived authority; CI should never echo tokens or pass them to arbitrary third-party steps. Use Cosign's ambient identity integration where supported, and minimize permissions on non-signing jobs.

### 18.4. Blocking Builds from Untrusted Pull Requests from Signing Production

A common policy:

```text
pull_request from forks:
  build/test only
  no production registry write
  no signing identity for production

protected release tag:
  reviewed build
  image push and digest capture
  vulnerability/provenance gates
  keyless signing by protected workflow
  verify exact expected CI identity
  promote/deploy by digest
```

If a repo/workflow token leaks or branch protection is bypassed, signatures can still carry the "right" identity, making incident/monitoring of signer activities vital.

## 19. Kubernetes Admission: Enforcing Signatures Before Creating Workloads

### 19.1. Why CI Verification Alone Is Not Enough

CI may sign D1, yet an operator/deployment controller later deploys unapproved D2. Kubernetes does not verify Cosign signatures for every image by default. You need an explicit **admission policy** or runtime verification control.

A policy engine may be Sigstore Policy Controller, Kyverno, Ratify/Gatekeeper, or an equivalent product depending on environment and version. **No single universal CRD manifest** applies across every tool.

### 19.2. Illustrative Policy Logic

```text
on Pod create/update:
    for each image in:
        initContainers
        containers
        ephemeralContainers (where applicable)

        resolve image reference to immutable digest
        verify signature for the exact relevant subject
        require signer identity/issuer or approved public key
        enforce permitted repository/namespace
        verify image provenance and release policy if configured
        deny if missing, untrusted, wrong digest or policy error

    separately validate:
        privileged/capabilities/seccomp/non-root
        secrets/ServiceAccount exposure
        imagePullSecrets and allowed registries
        workload egress and runtime plugin restrictions
```

These steps must be implemented/tested on your actual engine, not treated as runnable admission webhook code.

### 19.3. Do Not Forget Init Containers and Sidecars

A Pod with signed app image D1 whose init container pulls code from unsigned image D2 still presents an attack vector. Inspect **all applicable image references**, including injected sidecars, and maintain policies for plugins/volumes loaded outside images.

### 19.4. Fail-Open or Fail-Closed?

| Condition | Recommended Production Security Gate |
|---|---|
| Missing signature | DENY or governed policy exception |
| Untrusted signer | DENY |
| Digest mismatch | DENY |
| Temporary registry outage | Fail-closed per risk policy or controlled emergency workflow |
| Trusted root unavailable | Never skip verification by default |
| Approved image but tag moved | Use approved digest, not tag |
| Developer lab namespace | Can use separate test policy without overriding prod |
| Break-glass deployment | Approval, TTL, audit, explicit compensating controls |

Uncontrolled exemptions turn "production signed-only" into a slogan without real enforcement.

### 19.5. Admission Checks Only at Admission; Runtime Can Drift

Even after a Pod passes admission for signed D1, a volume mount/sidecar/plugin can alter runtime code. Combine runtime monitoring, mutable tag drift checks, privilege controls, and re-evaluation of deployments when policies or trust roots change.

### 19.6. Pod YAML for Review Only

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-demo
  namespace: lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: payments-demo
  template:
    metadata:
      labels:
        app: payments-demo
    spec:
      containers:
        - name: app
          image: registry.example.invalid/lab/payments@sha256:<VERIFIED_INDEX_DIGEST>
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            readOnlyRootFilesystem: true
            seccompProfile:
              type: RuntimeDefault
```

This is an **illustration** missing resource limits/probes/UID configuration/ServiceAccount and application network policies; do not deploy verbatim. Replace the digest placeholder with a verified digest, and remember the admission controller—not merely YAML containing a digest—enforces **signer trust**.

## 20. Signing and Verifying Multi-Architecture Images Properly

### 20.1. One Index Contains Multiple Child Manifests

```text
release index I
  linux/amd64 -> manifest A -> layers/code/build flags A
  linux/arm64 -> manifest B -> layers/code/build flags B
```

Signing I confirms **index I** was approved. If runtime nodes actually execute child A/B, policy must understand the **I→A/B relationship** rather than blindly asserting node `imageID` equals I.

### 20.2. Verifying Signatures of Individual Children

```bash
# Subjects A and B are placeholder digests read from the index.
cosign verify --key cosign.pub \
  registry.example.invalid/lab/multi@sha256:<AMD64_CHILD_DIGEST>

cosign verify --key cosign.pub \
  registry.example.invalid/lab/multi@sha256:<ARM64_CHILD_DIGEST>
```

If only the index was signed and children were not, verifying a child directly may report no signature. **That does not mean the index signature is invalid**; it indicates child verification policy must align with signing strategy.

### 20.3. When Using `--recursive`

```bash
cosign sign --key cosign.key --recursive \
  registry.example.invalid/lab/multi@sha256:<INDEX_DIGEST>
```

Inspect `cosign tree` and verify the index plus each required child. Do not assume the flag signed every descriptor in the index under identical admission logic or scanned every platform. **Signing ≠ scanning.**

### 20.4. Multi-Arch Gates Must Correlate SBOM/CVEs Separately

An ARM64 binary may carry a vulnerable native dependency even when AMD64 is patched. Signing index I while scanning only AMD64 leaves a control gap. Policy requires:

- Target platform list from the release spec.
- Actual child digest map.
- Vulnerability/SBOM evidence per runnable child.
- Critical native/ABI tests per platform.
- Trusted signing approval after all children pass.

### 20.5. Index Metadata/Attestation Descriptors

Buildx can embed metadata or attestation descriptors with platforms like `unknown/unknown`. These are not necessarily runnable images. Use media types/annotations to distinguish them, and verify attestation subjects separately rather than treating every descriptor as an executable CPU platform.

## 21. Interactions with Mirrors, Replication, and Promotion

### 21.1. Artifact Copy Does Not Mean Signature Copy

```text
Source registry:
  image I
  signature SI attached to I
  provenance PI

Mirror registry:
  image I copied
  SI not copied due to tool/registry settings
  PI missing

Result:
  image digest may match
  signature discovery fails in mirror
```

Recent registries/tools support copying referrers, but never assume every copy/mirror preserves all signatures and attestations.

### 21.2. Three Questions After Copying

1. **Is the destination digest still identical?** Media-type normalization/rewrites can change manifest bytes.
2. **Were signatures copied and linked to the right subject?** Check `cosign tree`/referrers.
3. **Does the destination verifier trust the right key/identity and registry location?** Do not confuse missing discovery with a broken signature.

### 21.3. If Digest Changes After Manifest Conversion

A signature for I cannot verify subject I2 if a mirror reserialized the manifest. Decide appropriately:

- Avoid conversion via content-preserving copy where feasible.
- If transformation is mandatory, treat I2 as a new artifact and verify provenance/transformation records.
- Re-scan/re-approve/re-sign I2 by a trusted publisher per policy.
- Maintain traceability from I→I2.

### 21.4. Digest-Based Promotion and Signed Approval

Instead of manual pull/tag/push that risks mutating artifacts, a release service can copy digest-pinned OCI artifacts and signatures. Log job ID, source/destination refs, exact digests, trust checks, and timestamps.

### 21.5. Garbage Collection and Retention

A registry may garbage-collect signature artifacts if it treats them as unreferenced or applies separate retention rules from image blobs. Verify actual evidence and retention for rollback/incidents; never assume a PASSing verification yesterday guarantees the signature still exists today.

## 22. Common Cosign Errors and How to Diagnose Them

### 22.1. Error Categories

| Symptom | Possible Cause | Safe Resolution |
|---|---|---|
| `no signatures found` | Subject unsigned, wrong digest, mirror dropped referrers, incompatible tool version | Check digest/source repo, `cosign tree`, registry capabilities |
| `signature verification failed` | Wrong public key, signed by different key, payload mismatch | Verify trusted key fingerprint/signer; never swap keys arbitrarily |
| `certificate identity mismatch` | Workflow/ref/email differs from expected | Check actual signer identity; never use `.*` regex to bypass |
| `issuer mismatch` | Different OIDC provider, wrong trust root | Check against approved issuer and cert chain |
| `unauthorized`/`denied` | Token lacks read/write repo/referrer permissions | Use properly scoped repo credentials; avoid blanket admin |
| `404/405/415` on referrers | Registry lacks media type/API support or proxy blocked | Check registry version, OCI 1.1 support, compatibility mode |
| `x509 unknown authority` | Private CA/cert chain untrusted | Install proper CA; never disable TLS verify in prod |
| Tlog/timestamp verification failure | Cosign/bundle version, Rekor outage, trust root/clock | Update compatible tool, check proof/trust; never skip default checks |
| Signature present yet Pod blocked | Admission policy requires different signer/subject/attestation | Read explicit deny reason, inspect policy |
| Sign succeeded yet verify failed post-mirror | Signature dropped/subject digest altered | Check referrers/copy behavior, digest transform |
| M1 verified PASS, M2 failed | Only M1 signed or different policy | Check index/child signing strategy |
| Pulled image has unexpected digest | Tag drift, platform resolution, or mirror | Inspect exact manifest/index/child & runtime imageID |

### 22.2. Debugging Procedure Without Weakening Policy

```text
1. Record cosign version and registry host/repo
2. Record exact repo@sha256:D subject
3. Inspect image index/manifest type and child digests
4. Locate signature artifacts (cosign tree/referrers)
5. Confirm verifier expected public key OR exact certificate identity+issuer
6. Validate registry auth/TLS and trust roots
7. Check signature/payload subject binding
8. Check transparency/timestamp evidence as policy requires
9. Re-run verification on same D (not a tag alias)
10. Only then investigate CI/admission policy differences
```

Never force a "green" run by trusting an arbitrary key from the registry, disabling claim checking, or accepting any identity.

### 22.3. Limits of CLI Output in Automation

Cosign JSON/text output varies across versions. Never simply grep for `"Verified"` and pass the release. Check **process exit status**, structured verified results/subjects, and a proper policy engine verifying at least one authorized signer per policy.

### 22.4. Do Not Confuse Timeout with Unsigned

A registry/CA/Rekor outage can prevent verification from completing. That is **verification unavailable**, not proof the artifact is unsigned; a fail-closed policy still blocks, yet alerts should distinguish it from "untrusted signature".

## 23. Organizational Trust Policies

### 23.1. A Signer Can Be Permitted Conditionally by Context

Example:

| Artifact/Repository | Trusted Signer | Condition |
|---|---|---|
| `team/api:dev` | Dev CI identity | Development environment only |
| `team/api:production` | Protected release workflow identity | Approved tag/ref and release record only |
| `thirdparty/base` | Vendor public key/identity | Vendor advisory/source trust, reviewed |
| `team/security-agent` | Security platform KMS key | Restricted signer namespace |
| `team/experimental` | Lab test key | Never allowlisted in production |

"Trusted" must be scoped to **namespace/product/release environment**. Never grant a test public key authority to approve all images.

### 23.2. A Minimal Policy

```yaml
# Illustrative internal policy, NOT a valid CRD.
subject:
  registry: registry.example.invalid
  repository_prefix: team/payments
  digest_required: true
signatures:
  min_authorized_signers: 1
  keyless:
    oidc_issuer: "https://token.actions.githubusercontent.com"
    identities:
      - "https://github.com/acme/release-repo/.github/workflows/publish.yml@refs/heads/main"
  local_dev_public_keys: []
provenance:
  builder_must_be_approved: true
  subject_digest_must_match: true
vulnerability_policy:
  sbom_for_each_runtime_platform: true
runtime:
  reject_unapproved_init_or_sidecar_images: true
failure_mode: deny
```

Do not apply this YAML via `kubectl apply`: it is an internal logical schema. Translate it into Policy Controller/Kyverno/Ratify/Gatekeeper syntax per engine version and constraints.

### 23.3. Define "One Signer" Carefully

An image can carry multiple signatures from the **same key**; a quorum policy requiring two independent team/security identities must not count two signatures from one key as two independent approvals. Likewise, a compromised identity can sign multiple times.

### 23.4. Trust Root Pinning and Updates

When Sigstore trusted roots/key material change or KMS keys rotate, verifiers need controlled updates. Updating a trust root without auditing risks accepting out-of-policy signers or rejecting every release. Use canary verification, staged rollouts, and rollback plans.

## 24. Observing and Measuring Signature Controls

### 24.1. Useful Metrics

- % of production registry image digests with an authorized signature.
- % of deployments pinned by digest (not solely tag).
- % of Pod containers/init/sidecars verified for signatures.
- Failed verifications broken down by cause: missing, untrusted, digest mismatch, registry outage.
- Number of multi-platform releases with complete per-child SBOM/scan/signatures.
- Median/max time from push to signed release, where SLAs apply.
- Count of revoked keys/workflow identities still remaining in allowlists.
- Count of mirrors/promotions that dropped referrers/attestations.
- Count of active exceptions/break-glass waivers and expiration dates.
- Response time upon detecting tag/digest drift or signing key incidents.

### 24.2. Never Use Signature Count as the Sole KPI

An image signed 20 times by the same compromised key is no safer than one properly signed by an authorized identity in a protected pipeline. Metrics must measure **authorization, subject mapping, coverage, and enforcement**, not raw counts.

### 24.3. Telemetry Helps Catch Bypasses

If a workload runs digest D absent from allowed release records, that is a critical signal even if `cosign verify` passed on a different digest. Monitor admission decisions, resolved image IDs, registry writes/tag movements, OIDC signing events, and unexpected runtime downloads.

## 25. When a Signer or Registry Is Compromised: Incident Response

### 25.1. Scenario

An attacker steals `packages: write` from a CI job and pushes image D2 onto the `release` tag. D2 may lack a valid signature—or the attacker compromised the release OIDC workflow and signed D2 using the trusted identity.

Responses **differ**:

- If D2 lacks a trusted signature, an enforced admission signature gate blocks it.
- If D2 was signed with an **apparently valid identity from a compromised job**, signature pass **does not prove trustworthy provenance**. Revoke issuer/workflow permissions, audit build inputs, and triage D2.

### 25.2. Runbook

```mermaid
flowchart TD
    ALERT["Unexpected digest D2 / suspicious signing event"] --> FREEZE["Freeze promotion and protected tags"]
    FREEZE --> EVID["Preserve registry logs, images, signatures, CI OIDC events"]
    EVID --> WHO{"Trusted signer/key compromised?"}
    WHO -->|"Yes"| REVOKE["Disable key/workflow; update verifier trust policy"]
    WHO -->|"Unclear"| REVIEW["Review signatures, source/build provenance and approvals"]
    REVOKE --> SCOPE["Identify all images signed under compromised authority"]
    REVIEW --> SCOPE
    SCOPE --> CONTAIN["Block suspicious digests, isolate affected workloads"]
    CONTAIN --> REBUILD["Rebuild from trusted inputs, re-scan, re-sign"]
    REBUILD --> DEPLOY["Deploy approved digest with admission checks"]
    DEPLOY --> MON["Monitor, notify consumers, retain audit evidence"]
```

### 25.3. Evidence to Preserve

- OCI index/child manifest digests, registry repo/tag history.
- Signature artifacts/digests and Cosign version.
- Signing key ID or keyless certificate identity/issuer.
- Fulcio/Rekor/timestamp evidence if present.
- CI job/workflow ID, run URL, source commit, and build inputs.
- SBOM, scan, provenance, and approval records.
- Registry access token **metadata/actors**—never copy raw tokens.
- Pod UID/namespace/node, running `imageID`, deployment specs.
- Runtime telemetry: plugins, egress, secrets access, suspicious processes.
- UTC timeline of tag movements, image pulls, and signer activity.

### 25.4. Block the Invalid Digest, Do Not Merely Delete the Tag

Removing `:release` from D2 does not ensure D2 is no longer running. Pods may already have pulled D2 or retain node caches; inspect actual running workloads and policies. Revoke access, deny the subject digest, roll out trusted D1, and rotate exposed credentials if IR confirms compromise.

### 25.5. Trust Revocation Does Not Fix Already-Running Workloads

Admission deny affects only new/updated requests depending on the engine. Pods currently running D2 can remain alive, and previously trusted signatures may still sit in logs. Apply appropriate lifecycle/runtime enforcement rather than updating verifier trust roots and declaring the incident closed.

## 26. Coordinating with Container Runtime and Registry Policies

### 26.1. Signing Is One Layer in Defense-in-Depth

| Stage | Related Controls |
|---|---|
| Source | Protected branches, code review, dependency lockfiles |
| Build | Trusted isolated builders, minimal toolchain, SLSA provenance |
| Image | Multi-stage Dockerfile, non-root runtime, no secrets in layers |
| Scan | SBOM/CVE/license triage, image digest correlation |
| Sign | Cosign trusted key/keyless, exact digest binding |
| Registry | RBAC, immutable tags/retention, signed artifact discovery |
| Deploy | Digest pinning, admission signature verification, Pod Security |
| Runtime | Seccomp, capabilities, LSMs, read-only rootfs, egress policies |
| Incident | Detect tag drift, compromised signing identity, revoke/rollback |

### 26.2. Signatures Do Not Restrict Linux Privileges

A signed image can still run `privileged: true`, mount the Docker socket, or use `CAP_SYS_ADMIN`, making exploitation far more severe. Enforce Pod Security Standards, SecurityContext, and admission policies independently of signatures.

### 26.3. Signatures Do Not Automatically Protect Secrets

Private keys/registry tokens/OIDC tokens can leak via logs, environment variables, or image layers. Use KMS/secret managers and least privilege. A signed image containing a real credential **is still an incident**.

### 26.4. Signed-Only Does Not Eliminate CVE Triage

An attacker can exploit a vulnerability inside a signed base image. Scan continuously, track new advisories, evaluate VEX with evidence, and rebuild/patch under new digests.

## 27. Exercise 1 — Identifying the Digest to Sign

### 27.1. Objective and Prerequisites

Learners distinguish `tag`, index digest, child manifest digest, config digest, and layer digest. Only **read access to the lab registry** is required—do not pull or run unknown-origin images. When a registry is unavailable, use instructor-provided sample output.

### 27.2. Inspecting an Index

```bash
docker buildx version

# Replace with a real lab image you have read access to.
docker buildx imagetools inspect \
  registry.example.invalid/lab/payments:demo
```

Simulated output:

```text
Name: registry.example.invalid/lab/payments:demo
MediaType: application/vnd.oci.image.index.v1+json
Digest: sha256:<INDEX_HASH>
Manifests:
  linux/amd64 -> sha256:<AMD64_HASH>
  linux/arm64 -> sha256:<ARM64_HASH>
```

Placeholders are not real SHA-256 values; in practice use the **exact 64 hex characters** following `sha256:`.

### 27.3. Tasks

1. Record the registry hostname and repository path.
2. Record the discovery tag `:demo` and explain why tags are mutable.
3. Record the top-level index digest I and manifest media type.
4. Record child manifests M1/M2 and architectures.
5. Choose the subject for an "approve entire release" policy and explain why.
6. Choose the subject for an "approve ARM64 child only" policy and explain why.
7. Explain why `docker image inspect .Id` must not be assumed to be the OCI index digest.
8. If `imagetools inspect` returns a single manifest, note that there are no children.

### 27.4. Deliverable

```text
Repository:
Discovery tag:
Top-level OCI object type:
Top-level digest:
Children:
  amd64:
  arm64:
Intended signing policy:
Exact signing subject(s):
Risk if tag moves:
```

**Passing criterion:** accurately distinguish index, manifest, config, and layer digests before invoking Cosign.

## 28. Exercise 2 — Signing/Verifying with a Keypair on a Lab Registry

### 28.1. Mandatory Prerequisites

Run only with a **write-authorized test registry**, a validly pushed test image, and an isolated lab directory. Never generate keys in production projects, push signatures to unauthorized corporate registries, or run sample commands on production hosts.

### 28.2. Checking Versions and Preparing Keys

```bash
cosign version
cosign sign --help
cosign verify --help

# Only inside a writable lab directory with proper ACLs.
cosign generate-key-pair
```

The final command generates `cosign.key` (private) and `cosign.pub` (public). Set an appropriate passphrase; never commit the private key or place it in container build contexts or CI logs.

### 28.3. Signing the Digest and Verifying

```bash
# SIGN: writes to a write-authorized lab registry.
cosign sign --key cosign.key \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>

# VERIFY: reads and verifies signature with known key.
cosign verify --key cosign.pub \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Record Cosign version, actual `repo@digest`, approved signer public key identity, and exit status. Never copy private keys or passphrases into reports.

### 28.4. Negative Tests

| Test | Expected | Why |
|---|---|---|
| D1 exact digest, right public key K | PASS | Signature bound to D1 |
| D1, unrelated public key K2 | FAIL | Untrusted signer |
| D2 different digest not signed by K | FAIL | D1 signature does not cover D2 |
| Unsigned U | FAIL | Missing signature |
| Tag moved D1→D2, verify `D1@digest` | Still verifies D1 | Prevents tag race |
| D1 holds extra signature from untrusted key | Do not treat that signature as authorized | Registry presence is insufficient |

If D2 is also separately signed by K, verifying D2 can PASS, **not because D1's signature was reused**.

### 28.5. Expected Result

A table containing `test input / actual exit status / trusted signer / subject digest / pass-fail rationale`. If the registry returns `denied` or unsupported referrers, record **NOT_RUN/ENVIRONMENT_BLOCKED** and diagnose—never skip TLS/claim checks just to get PASS.

**Passing criterion:** prove verification checks both **exact digest and trusted public key**.

## 29. Exercise 3 — Keyless OIDC and Certificate Identity

### 29.1. Prerequisites

A write-authorized lab registry, accessible Cosign/Sigstore services, and either the learner's own OIDC identity or a protected CI job. Never print OIDC bearer tokens; never sign from untrusted fork PRs.

### 29.2. Keyless Signing

```bash
# Writes to the lab registry; requires valid OIDC authentication.
cosign sign \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Cosign may open an interactive login or use ambient CI identity. Record the actual certificate identity/issuer from verified output; never guess identity from repository name.

### 29.3. Strict Verification

```bash
cosign verify \
  --certificate-identity="<EXACT_APPROVED_CERT_SUBJECT>" \
  --certificate-oidc-issuer="<EXACT_APPROVED_OIDC_ISSUER>" \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Example identity for a GitHub Actions protected workflow:

```text
Identity:
https://github.com/acme/release-repo/.github/workflows/publish.yml@refs/heads/main

OIDC issuer:
https://token.actions.githubusercontent.com
```

This is an **illustrative identity** only. Actual identity depends on certificate/workflow/OIDC flow; check against Sigstore docs and organizational policy.

### 29.4. Negative Tests

1. Correct signer/issuer/digest → PASS when trust evidence is complete.
2. Change `--certificate-identity` to another workflow → FAIL.
3. Change OIDC issuer from GitHub to Google → FAIL.
4. Verify a digest D2 not signed by the authorized signer → FAIL.
5. Use regex `.*` for both identity and issuer → **POLICY FAIL** (even if the CLI finds a valid signature).
6. Exposed OIDC token/compromised CI workflow → open incident review; do not treat signature as sufficient approval.

### 29.5. Required Explanation

Answer: "Does keyless mean no private key is used?" → **No**: signing still uses an ephemeral key, merely avoiding team management of long-lived private keys. Fulcio certificates and identity/issuer policies bind the ephemeral key to an authenticated identity.

**Passing criterion:** achieve not only cryptographic pass, but exact **issuer/identity authorization**.

## 30. Exercise 4 — OCI Referrers and Mirrors Dropping Signatures

### 30.1. Context

The lab registry contains image D1 already signed with key K or keyless identity; learners need only **read** access to observe.

### 30.2. Inspection and Verification

```bash
cosign tree \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>

cosign verify --key cosign.pub \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

`cosign tree` shows linked artifacts per tool/registry, **never replacing verify**. If signed keyless, replace `--key` with exact `--certificate-identity` and `--certificate-oidc-issuer`.

### 30.3. Mirror Scenario

```text
Source registry:
  image D1
  signed referrer S1
  SBOM/provenance attestation A1

Destination mirror:
  image D1 copied
  S1 missing
  A1 missing
```

D1 may mirror byte-for-byte, yet verification at the destination cannot locate S1. Inspect whether the copy tool transfers referrers/attestations, registry support, and signature repository mapping.

### 30.4. Diagnostic Matrix

| Symptom | Conclusion |
|---|---|
| Image exists yet `cosign tree` shows no signature | Insufficient evidence that the signed release was copied |
| Signature exists from unknown key | Not automatically trusted |
| Signature exists yet payload subject D2 differs from image D1 | Digest mismatch, DENY |
| Registry returns 404/405 for referrers | Possibly version/compatibility mismatch |
| Cert issuer does not match approved | DENY |
| Image D1 copied yet manifest reserialized to D2 | Treat D2 as a distinct artifact |
| Mirror preserves D1/S1 and verifier matches trusted K | Eligible to PASS signature gate |

### 30.5. Question

Should D1's signature be re-attached onto D2 by copying signature bytes? **No**: signature subject mismatch. If a transformation changes the digest, **re-approve/re-sign exact D2** per release policy.

**Passing criterion:** understand signatures as **artifacts with their own lifecycle** that must be preserved during replication; discovery is not cryptographic verification.

## 31. Exercise 5 — Multi-Platform Index and Child Signatures

### 31.1. Scenario

An image `registry.example.invalid/lab/multi` has:

```text
Index digest: I
  linux/amd64 -> child M1
  linux/arm64 -> child M2

Policy:
  - sign index I
  - sign each runnable child M1/M2
  - require matching SBOM/scans for M1 and M2
```

A release signer only runs `cosign sign IMAGE@I` and reports "both architectures signed".

### 31.2. Analysis

- Signing I creates a signature for **index subject** I.
- If policy requires signatures for M1/M2, they cannot be assumed from I's signature.
- Cosign supports `--recursive` to sign a multi-arch index and referenced discrete images in supported versions.
- Even with recursive signing, checking per-child SBOM/scans **remains a separate step**.

### 31.3. Illustrative Commands in a Write-Authorized Lab Registry

```bash
cosign sign --key cosign.key --recursive \
  registry.example.invalid/lab/multi@sha256:<ACTUAL_INDEX_DIGEST>
```

Verify with **read** commands:

```bash
cosign tree \
  registry.example.invalid/lab/multi@sha256:<ACTUAL_INDEX_DIGEST>

cosign verify --key cosign.pub \
  registry.example.invalid/lab/multi@sha256:<ACTUAL_INDEX_DIGEST>

cosign verify --key cosign.pub \
  registry.example.invalid/lab/multi@sha256:<ACTUAL_AMD64_DIGEST>

cosign verify --key cosign.pub \
  registry.example.invalid/lab/multi@sha256:<ACTUAL_ARM64_DIGEST>
```

Never run commands with literal placeholders. Verify Cosign version and actual per-child/OCI referrer results.

### 31.4. Table to Complete

| Subject | Signed by trusted key? | SBOM matches digest? | Scanner matches digest? | Gate |
|---|---|---|---|---|
| Index I | Verify | Index/children mapping | Check policy | PASS/HOLD |
| M1 amd64 | Verify | M1 | M1 | PASS/HOLD |
| M2 arm64 | Verify | M2 | M2 | PASS/HOLD |
| Non-runnable attestation descriptor | Check separately | Do not treat as CPU child | Do not run as image | N/A |

### 31.5. Negative Tests

- M1 PASS, M2 missing trusted signature → **BLOCK** if per-child is required.
- I has trusted signature yet M2 has an unpatched native library → **vulnerability gate still FAILS**.
- M1 and M2 signed yet new index I unapproved → **index approval missing**.
- Metadata descriptor `unknown/unknown` is not a runtime child → do not treat as a "third architecture".

**Passing criterion:** explain how index signing, child signing, and per-platform security assessments relate without substituting for one another.

## 32. Exercise 6 — Tag Race and Pipeline-Wide Invariants

### 32.1. Tabletop Problem

```text
10:00 Build pushes :candidate → D1
10:03 Scanner scans :candidate → target D1, reports PASS
10:04 Another pipeline updates :candidate → D2
10:05 Signer signs :candidate → subject D2
10:06 Deployer pulls :candidate → runs D2
```

### 32.2. Learner Answers

1. What did the scanner actually evaluate? **D1**.
2. What did Cosign sign at 10:05? **D2**, if the tag resolved to D2 at signing time.
3. Can D2's signature be valid? **Yes**.
4. Has the release guaranteed D2 was scanned? **No**.
5. Does merely adding `cosign verify :candidate` at 10:07 close the gap? **No**; it can verify D2 while only D1 was scanned.
6. What order and references must change? **Capture D1 after push; every step uses full `repo@sha256:D1` and asserts equality**.

### 32.3. Invariant Pseudocode

```text
assert sbom.subject == release.digest
assert vulnerability_scan.target == release.digest
assert signature.subject == release.digest
assert provenance.output_digest == release.digest
assert release_approval.subject == release.digest
assert deployment.resolved_reference == release.digest

for platform in allowed_platforms:
    child = release.index.child_for(platform)
    assert sbom[platform].subject == child.digest
    assert scan[platform].target == child.digest
```

Pseudocode for policy review, not production code.

### 32.4. Negative Test Suite

| Case | Expected |
|---|---|
| Scan D1, sign D2 | FAIL |
| Scan D1, sign D1, deploy D2 | FAIL |
| Sign D1, deploy mutable `:candidate` | FAIL under digest-pin policy |
| Sign I, scan M1, claim M2 covered | FAIL |
| Trusted signature D1 yet approval lists D2 | FAIL |
| Old tag signature D0 exists; current tag points to D1 | Do not apply D0 signature |
| Mirror reserialized D1→D2 | Re-review/re-sign if required |
| Registry auth succeeded, signature missing | FAIL; auth does not replace signature |

### 32.5. Deliverable

A digest timeline, an invariant-compliant release record, and an explanation of how the admission controller rejects unapproved digests.

**Passing criterion:** never use mutable tags as correlation keys across build, scan, sign, and deploy.

## 33. Exercise 7 — Writing a Pre-Admission Signature Policy for Kubernetes

### 33.1. Prompt

Namespace `payments-prod` may only deploy images from `registry.example.invalid/team/payments` and approved sidecar repos, signed by a protected CI keyless identity or KMS key. Every image must be digest-pinned, carry trusted provenance, and match a release record.

### 33.2. Policy Pseudocode

```text
for every image in:
    pod.spec.containers
    pod.spec.initContainers
    pod.spec.ephemeralContainers (if admitted/used):

    assert image is from approved registry/repo
    assert image reference is digest-pinned

    subject = resolve_expected_OCI_subject(image)
    signatures = discover(subject)

    assert exists approved_signature:
        verify_cryptographic_signature(approved_signature, subject)
        AND verify_signer_identity_or_approved_public_key()
        AND verify_oidc_issuer_and_workflow_scope_if_keyless()
        AND signer_not_revoked()
        AND allowed_product_repository()

    assert trusted_provenance_subject == subject
    assert release_record_subject == subject
    assert sbom_and_vulnerability_gates_met(subject)

assert pod_security_policy_is_satisfied(pod)
return ALLOW
```

This outline **is not a valid Kubernetes Policy Controller/Kyverno manifest**; translate into version-specific CRDs/policies before use. Handle index→child mapping per your actual admission engine.

### 33.3. Testing Blocked Cases

| Scenario | Expected |
|---|---|
| D1 signed by protected release workflow, right repo | ALLOW if other gates pass |
| D2 unsigned | DENY |
| D2 signed by lab public key outside trust store | DENY |
| Keyless signature from another repo's workflow | DENY |
| Matching identity but different issuer | DENY |
| Signature for D1 but request specifies D2 | DENY |
| Mutable `:latest` without digest pin | DENY |
| App signed, init container unsigned | DENY |
| Sidecar injected from non-allowlisted registry | DENY |
| Registry verify timeout/TLS error | DENY per fail-closed policy |
| Signed image yet Pod sets `privileged: true` | DENY per Pod Security |
| Signed image missing required provenance | DENY |
| Break-glass with approval/expiry/audit | ALLOW only on defined exceptional path |

### 33.4. Required Real Evidence

- Admission logs recording **subject digest and signer identity** without exposing OIDC tokens.
- Deny reasons clear enough for troubleshooting without leaking private keys.
- Audits of policy exceptions and service accounts.
- Negative tests for tag-only refs and trust mismatches.
- Runtime observation to detect Pods created prior to policy activation or code loaded via volumes.

### 33.5. Challenge Question

"Is simply calling `cosign verify` and returning ALLOW on exit code 0 enough?" **No**. A verifier might find a cryptographically valid signature for a provided key without checking whether the signer is authorized to publish to that repository, or while skipping provenance/vulnerability gates/Pod privileges.

**Passing criterion:** enforce **trusted signer + exact digest + repository + release evidence** across every image, failing closed when mandatory conditions are unmet.

## 34. Exercise 8 — Responding When a CI Signer Is Compromised

### 34.1. Hypothetical Scenario

```text
09:00 D1 built, scanned, approved, and signed by workflow W.
09:10 Kubernetes production deploys D1 by digest.
10:00 Attacker gains edit access to protected workflow W.
10:10 Workflow W signs malicious image D2 using an apparently valid OIDC identity.
10:20 Tag :prod moved D1→D2.
10:25 Lab/weak-policy namespace pulls D2 by tag.
10:30 Security spots anomalous signing timestamp.
```

This is a tabletop exercise—**no real attacks or exploit commands**.

### 34.2. Investigation Questions

1. Could D2's signature pass verification against W's identity? **Yes**, even though the build was compromised.
2. Do D1-pinned Pods automatically run D2 because the tag moved? **No**, when properly pinned/resolved to D1.
3. Is deleting the `:prod` tag enough? **No**; Pods may already have pulled/run D2.
4. What must be revoked? **Signer workflow permissions/trust, related keys/tokens, and accepted digests** per IR scope.
5. Should rollback use a tag? **No**; use known-good digest D1 after re-verification.
6. Should workflow W remain a trusted signer if W was compromised? **No**; restore workflow/trust before approving releases.
7. Are SBOM/CVE/provenance needed to investigate D2? **Yes**; signing identity alone does not prove origin.
8. Should D2's signature be deleted to hide traces? **No**; preserve evidence per chain of custody.

### 34.3. Runbook

```mermaid
flowchart TD
    ALERT["Unusual signer event + digest D2"] --> STOP["Freeze promotion and disable compromised workflow"]
    STOP --> PRESERVE["Preserve registry, signatures, CI OIDC and Rekor evidence"]
    PRESERVE --> SCOPE["Enumerate suspect image digests, Pods, node pools"]
    SCOPE --> CONTAIN["Block D2 + contain exposed workloads"]
    CONTAIN --> TRUST["Update signer trust/revoke permissions"]
    TRUST --> RESTORE["Rebuild trusted image D3 or rollback verified D1"]
    RESTORE --> VERIFY["Verify scan/SBOM, provenance, signature, digest"]
    VERIFY --> DEPLOY["Deploy pinned digest and observe actual runtime"]
    DEPLOY --> LESSON["Audit, notify consumers, fix root causes"]
```

### 34.4. Evidence to Preserve

- Exact top-level/child digests of D1/D2, manifests, layers, timestamps.
- Signature artifacts, key IDs, certificates, issuers, and log inclusion evidence.
- CI workflow source history, runner logs, build materials, approvals.
- Registry access actors, tag movements, immutable artifact references.
- Running Pods, namespaces, nodes, and resolved image IDs.
- Suspicious workloads/egress/plugins and account/secret exposure.
- New trusted release digest, patch/test evidence, and notifications.
- Revocation/key rotation decisions, rollback timeline, and root-cause report.

Never paste raw registry passwords/OIDC tokens or private keys into incident tickets.

### 34.5. Deliverable Report

```text
Incident timeline (UTC):
Signed subjects and registry locations:
Expected signer(s):
Suspected compromised identity:
Known-good digest:
Untrusted digest(s):
Actual affected workloads:
Evidence references:
Containment and IAM revocation:
Signature/provenance checks for rollback:
Remediation actions and owner:
Remaining risks and follow-up date:
```

**Passing criterion:** never equate "signed by a trusted workflow" with "artifact built from trusted source"; maintain revocation, evidence preservation, and **digest-based** rollback.

## 35. Technical Checklist Before Releasing a Signed Image

### 35.1. Artifact and Digest Preparation

- [ ] Repository/registry hostname is on the allowlist.
- [ ] Image built from an approved source commit.
- [ ] Builder CI identity, build job, and base image digest are traceable.
- [ ] Final image output pushed successfully.
- [ ] **Exact OCI digest** captured; mutable tag is not treated as release identity.
- [ ] Top-level index digest and runnable child digests recorded if multi-platform.
- [ ] Index digest distinguished from config digest/local image ID.
- [ ] Artifact media type and platform selection checked.
- [ ] All SBOM/scan reports bound to the exact subject digest.
- [ ] OS/native dependency differences between AMD64/ARM64 accounted for.
- [ ] Provenance/attestation retained linking output binary/source/builder.
- [ ] Zero secrets in image layers/build artifacts/annotations.

### 35.2. Signer and Cosign

- [ ] Cosign version recorded and compliant with production support policy.
- [ ] Registry OCI artifacts/referrers/compatibility support verified.
- [ ] **Key-based, KMS, or keyless** selected per threat model.
- [ ] Key-based: private key absent from repo/containers/logs.
- [ ] Key-based: public key obtained via a trusted distribution channel.
- [ ] KMS: signer permissions scoped only to approved key/repository.
- [ ] Keyless: exact certificate identity and OIDC issuer approved.
- [ ] Keyless: workflow/ref/branch/tag/environment protected.
- [ ] No `.*` identity/issuer wildcards in production policy.
- [ ] No OIDC tokens or registry passwords printed.
- [ ] Signature generated **for `repo@sha256:D`**, not re-resolving a mutable tag.
- [ ] When signing an index, policy accounts for index/child mapping.
- [ ] Where per-child signing is required, every runnable child signed/verified.
- [ ] `cosign verify` checks cryptography, trusted signer, and claims/subject.
- [ ] Never use `--check-claims=false` to mask a digest mismatch.
- [ ] Transparency/timestamp/trusted roots verified per flow.
- [ ] Never treat `cosign tree` as sufficient verification proof.

### 35.3. Registry, Replication, and Retention

- [ ] Signer has exact read-subject/write-signature permissions; verifier is read-only.
- [ ] Registry TLS/CA chains verified.
- [ ] No HTTP/insecure-registry options enabled in production.
- [ ] Signature artifact location documented: same repo or mapping.
- [ ] OCI 1.1 referrers or compatibility mode verified for the toolchain.
- [ ] Mirror/copy pipeline preserves index/manifest bytes and signatures.
- [ ] If manifest digest changes after mirror, re-approval/re-signing performed.
- [ ] Verification tested on the **destination registry** post-promotion.
- [ ] Artifact retention/GC does not purge signatures/attestations required for rollback.
- [ ] Avoid granting arbitrary push actors permission to modify protected release tags/policies.
- [ ] Alerts configured for tag movements and unexpected signature uploads.

### 35.4. CI/Admission and Operations

- [ ] Scanner, SBOM, provenance, signature, and approval all reference the same release digest.
- [ ] Deployments use full digest-pinned references.
- [ ] Admission checks **containers, initContainers, injected sidecars**.
- [ ] Signature trust policy scopes repository/product/signer identity.
- [ ] Unsigned/untrusted/digest-mismatch/wrong-issuer cases rejected.
- [ ] Registry outage has fail-closed behavior or a documented emergency workflow.
- [ ] Never rely on Pod annotation `signed=true` as proof.
- [ ] Pod Security/privilege/secrets/egress controls enforced separately.
- [ ] Runtime deployment `imageID`/digest reconciled against release records.
- [ ] Policy covers plugins/binaries downloaded outside images post-startup.
- [ ] Runbooks exist for key/OIDC identity compromise and revocation.
- [ ] Audit retention maintained for VEX/SBOM/provenance/signing decisions.
- [ ] Negative tests executed prior to promoting policy to production.
- [ ] Exceptions include owner, approval, TTL, audit, and review.
- [ ] Vulnerability rescanning/risk drift monitoring continues post-signing.

## 36. Common Misconceptions and Corrections

| Misconception | Accurate Understanding |
|---|---|
| "An image tag is a content identity." | Tags are mutable; digests identify manifest/index content. |
| "Signing the `:prod` tag locks the tag." | Cosign signs the resolved subject digest; the tag can still move. |
| "Signing a tag after scanning the tag means the scanned build was signed." | Two tag resolutions can point to two different digests. |
| "An image digest hashes every file inside the container." | OCI manifest digest hashes exact manifest bytes referencing config/layers. |
| "Docker image ID always equals the registry digest." | Local image ID is typically the config digest, not automatically index/manifest digest. |
| "Index digest and child digest are identical." | Index points to child manifests with their own digests. |
| "An index signature automatically appears as a child signature." | Subjects differ; policy/verification must match intended scope. |
| "`--recursive` replaces per-platform CVE scanning." | Signing and SBOM/CVE assessment are separate steps. |
| "Only AMD64 has native CVEs." | ARM64 can carry different binaries/packages. |
| "Every `unknown/unknown` descriptor is a runnable CPU." | Could be attestation/metadata; inspect media type. |
| "Knowing the digest means the image is authorized." | Digest is identity/integrity only, not who approved it. |
| "Any private key signature is trustworthy." | Only keys/identities authorized by product policy are trusted. |
| "`cosign verify --key attacker.pub` PASS means the image is safe." | An attacker self-signing can pass crypto without authorization. |
| "A valid signature proves zero CVEs." | Signatures do not inspect code vulnerabilities. |
| "A signed SBOM is always complete." | Schemas/signatures do not eliminate cataloger blind spots. |
| "A signed VEX `not_affected` is always accurate." | VEX requires evidence/scope and re-evaluation. |
| "Keyless means no private key is generated." | An ephemeral private key is still used, bound by an OIDC cert. |
| "Keyless cert from any issuer is fine." | Both identity and issuer must match trusted policy. |
| "A `.*` regex is a safe verification rule." | Overly broad regexes can accept any signer. |
| "Fulcio/Rekor prove source code wasn't tampered with." | Fulcio/Rekor provide identity/log evidence; build provenance is a separate control. |
| "A Rekor record means benign." | Transparency does not evaluate content safety. |
| "Expired certificate means historical signatures are invalid by default." | Verification uses timestamp/log evidence and applicable trust rules; verify the exact flow. |
| "Signature present in registry means cryptographically valid." | Registries can hold signatures uploaded by any actor. |
| "`cosign tree` succeeding means verification passed." | Tree is for discovery; verify checks cryptography/trust/subject. |
| "Every Cosign version uses `sha256-...cosign` tags." | Storage formats/OCI 1.1 referrers vary by version. |
| "Mirrors automatically carry signatures along." | Tools/registries may drop referrers. |
| "Copying manifest bytes with another tool always preserves digests." | Reserialization/media type conversion can change digests. |
| "Same layers mean same OCI manifest digest." | Config/media types/manifest bytes can differ. |
| "To bypass registry errors, enable `--allow-insecure-registry`." | Fix CA/TLS/compatibility; never disable prod protections. |
| "Registry login success proves the image is signed." | Transport authentication is distinct from code signing. |
| "Any public key file pulled off a network is trustworthy." | Public key distribution/trust must be authenticated. |
| "KMS keys can never be abused." | IAM/signing workflows can be compromised; audit and rotate. |
| "A passphrase-protected private key can be committed to a repo." | No; it remains a secret requiring protection. |
| "No need to verify build source because the image is signed." | Trusted signers can be compromised; provenance is needed separately. |
| "`cosign sign-blob Dockerfile` equals signing the final image." | Blob bytes differ from the OCI image subject. |
| "Signing the image protects every runtime plugin." | External plugins need their own lifecycle/verification. |
| "Verifying only the main container is enough." | Init/sidecar images and injected agents carry separate risks. |
| "Admission checks Cosign by default." | Kubernetes requires an appropriate policy controller/external integration. |
| "Admission PASS prevents all runtime compromises." | Admission is one checkpoint; runtime still has attack paths. |
| "Signed-only justifies skipping seccomp/Pod Security." | Signatures do not enforce Linux privileges. |
| "More signatures mean higher security." | The same compromised signer signing repeatedly adds no independent trust. |
| "Missing signature = attacker definitely deleted it." | Image could be unsigned, mirror dropped referrer, or auth/network failed. |
| "Verify timeout = invalid signature." | Verification unavailable differs from cryptographically invalid; fail-closed may still block. |
| "Valid D2 signature means production D1 was updated." | Actually deploy and verify running digests. |
| "Deleting a malicious tag stops running images." | Pods/caches may already hold that digest; execute containment. |
| "Signer compromised yet old signature valid means no investigation needed." | Compromised trust authority requires scope review/revocation. |
| "Disable claim validation for debugging." | Maintain subject digest binding; diagnose errors instead of bypassing. |
| "A signed image can be pushed to a public registry and keep private data safe." | Signing does not encrypt images or block unauthorized registry reads. |

## 37. Review Questions and Reference Answers

1. **What is Cosign used for in the container supply chain?** Signing/verifying OCI artifacts via keys or keyless identities.
2. **How do tags and digests differ?** Tags are mutable; digests are content-addressed immutable references.
3. **What does an OCI image manifest digest hash?** Exact manifest bytes.
4. **What is an image index used for?** Referencing multiple child manifests/platforms.
5. **Is a config digest the same as an index digest?** No.
6. **What is the local Docker image ID usually?** Config digest.
7. **Why does scanning a tag and then signing the tag create a race?** The tag can move between the two resolutions.
8. **What is the primary defense against tag races?** Capture the digest once and use full `repo@sha256` at every step.
9. **What does a signature primarily prove?** That a trusted signer signed the exact subject under policy.
10. **Does a signature guarantee an image contains no malware/CVEs?** No.
11. **What does `cosign sign --key` use to sign?** A private key or KMS key reference.
12. **What does `cosign verify --key` use?** A trusted public key or provider key reference.
13. **May a private key file be committed to Git?** No.
14. **Who determines which public key is trusted?** Organizational trust policy via an authenticated channel.
15. **Does keyless mean no keys are used?** No; it uses an ephemeral key with an OIDC certificate.
16. **What does Fulcio do?** Issues short-lived signing certificates for OIDC identities.
17. **What does Rekor do?** Transparency log/evidence supporting auditing/inclusion.
18. **Must the OIDC issuer match too?** Yes, alongside certificate identity.
19. **Is setting only `--certificate-identity-regexp=.*` safe?** Not for production.
20. **Should a keyless signature from an unfamiliar repo be approved?** No, if outside trust policy.
21. **How does `cosign tree` differ from verify?** Tree lists associated artifacts; verify checks signatures/trust/subject.
22. **Where are Cosign signatures stored?** OCI registry artifacts/referrers or bundles per flow/version.
23. **Do all versions use legacy signature tags?** No.
24. **Why not assume mirrors preserve signatures?** Copy tool/registry support can differ.
25. **What if a manifest changes format and the digest changes?** New artifact subject; requires re-verification/re-signing per policy.
26. **Does signing index I automatically sign child M1?** Not by default.
27. **When is `--recursive` helpful?** Signing a multi-platform index and referenced discrete images where supported by Cosign.
28. **Does signing all children replace SBOM checks?** No.
29. **Does signing AMD64 approve ARM64?** No.
30. **Why doesn't an image digest prove the source commit?** A digest is content identity; provenance is required.
31. **How does an attestation differ from a bare signature?** An attestation contains a statement/predicate about the artifact with issuer verification.
32. **Does signed provenance automatically prove its facts are true?** No; you must trust the builder and verify contents.
33. **Which CI job needs an OIDC token?** The signing job using identity-based flow, granted only minimal required permissions.
34. **Should an untrusted PR have production signing permission?** No.
35. **Where should CI obtain the image digest?** Trusted push/build output or registry digest inspection.
36. **What must the scan report subject match?** The signed and deployed release/child digest.
37. **Why pin `image@sha256:D` at deployment?** To prevent tag drift from swapping the artifact.
38. **Does Kubernetes reject unsigned images by default?** No; admission verification control is required.
39. **What should happen if a Pod has an unsigned init image?** Deny if policy requires all images signed.
40. **What if a signature is valid yet the signer key was revoked?** Trust policy must enforce revocation/risk decisions.
41. **What if a signature is valid yet the workflow was compromised?** Incident; inspect provenance/source/build.
42. **Should `--check-claims` be disabled to make verify pass?** No; subject binding is essential.
43. **How should registry TLS errors be resolved?** Fix CA/chain/network; never disable TLS verification in production.
44. **Is registry authentication equivalent to signing?** No.
45. **Why keep secrets out of signature annotations?** Registries/transparency/logs can expose metadata.
46. **Can a signed image run privileged?** Yes if runtime permits; separate Pod Security is required.
47. **If one signer signs multiple times, is that a quorum?** No.
48. **Can an unsigned image still be pulled if admission fails open?** Possibly; fail-closed policy is required.
49. **What must happen when a key/KMS is compromised?** Disable/revoke signer, trace signed artifacts, update trust, rebuild/re-approve.
50. **Does deleting tag D2 stop Pods already running D2?** No.
51. **Can image digest D1 differ from D2 despite identical layers?** Yes, if manifest/config/media type bytes differ.
52. **When runtime downloads a plugin from a URL, does the image signature cover it?** No.
53. **Can a signed SBOM miss bundled libraries?** Yes.
54. **What is needed to verify offline?** Trusted roots/keys, bundle/signature/cert/timestamp evidence compatible with flow/version, and exact subject.
55. **What metric is better than "% artifacts signed"?** % of deployments with signatures matching **exact issuer/subject** and enforced by admission.
56. **What can cause a registry signature not to be found by a verifier?** Referrers/registry copy/auth/version mismatch.
57. **If a keyless signer issuer changes, can it be approved automatically?** No; review the trusted issuer.
58. **How should policy apply to mirrors?** Verify the destination subject digest and associated trusted signatures/attestations.
59. **What is the primary reference when learning commands?** Official Cosign sign/verify docs and version-specific `--help`.
60. **What is the most memorable takeaway?** **Sign and verify a specific digest with an authorized signer, then deploy that exact digest.**

## 38. Official References and Practical Links

The list below serves to verify **currently deployed versions**; CLI and registry behavior can change. Documentation showing v2 syntax should not be copied verbatim to v3 without checking `cosign version`/`--help`:

### 38.1. Sigstore/Cosign

- [Sigstore — Cosign Signing Containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/) — `cosign sign`, key/keyless, attestations, recursive signing, and signature storage.
- [Sigstore — Cosign Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/) — `cosign verify`, public keys, certificate identity/issuer, and digest claims.
- [Sigstore — Key Management](https://docs.sigstore.dev/cosign/key_management/overview/) — keys/KMS, signing, and verification.
- [Sigstore — Registry Support](https://docs.sigstore.dev/cosign/system_config/registry_support/) — OCI registry compatibility, referrers, and signature repositories.
- [Sigstore — Quickstart with Cosign](https://docs.sigstore.dev/quickstart/quickstart-cosign/) — Fulcio, Rekor, OIDC, container signing.
- [Sigstore — Cosign Installation and verification](https://docs.sigstore.dev/cosign/system_config/installation/) — binary verification, version differences.
- [Sigstore — Custom Components](https://docs.sigstore.dev/cosign/system_config/custom_components/) — custom Fulcio/Rekor/signing config/trusted roots for private environments.
- [Cosign CLI — cosign sign reference](https://github.com/sigstore/cosign/blob/main/doc/cosign_sign.md) — digest first, recursive options, and CLI flags.
- [Cosign CLI — cosign verify reference](https://github.com/sigstore/cosign/blob/main/doc/cosign_verify.md) — image verification options.
- [Sigstore Cosign repository](https://github.com/sigstore/cosign) — releases, compatibility notes, and source.
- [Sigstore Policy Controller](https://docs.sigstore.dev/policy-controller/overview/) — Kubernetes admission control for image signature/attestation policies.

### 38.2. OCI, Docker, and Kubernetes

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — index, manifest, config, descriptors, and digest.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry distribution APIs and content addressability.
- [OCI Artifacts](https://github.com/opencontainers/artifacts) — artifact/referrer ecosystem specifications.
- [Docker — Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests) — tags/digests and multi-platform manifests.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — image indices and platform-specific children.
- [Docker — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — inspecting index/manifest digests.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — provenance/SBOM attachments.
- [Docker — Validating image inputs](https://docs.docker.com/build/policies/validate-images/) — digest pinning policy patterns.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, digest-based pulls, and runtime behavior.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — container privileges and admission hardening.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, caps, seccomp, read-only rootfs.

### 38.3. Supply-Chain Assurance and Vulnerability Management

- [SLSA Framework](https://slsa.dev/) — trustworthy build provenance and software supply-chain levels.
- [in-toto](https://in-toto.io/) — signed attestations and software supply-chain metadata.
- [Syft](https://github.com/anchore/syft) — inventory and SBOMs.
- [Grype](https://github.com/anchore/grype) — vulnerability scans based on image/SBOM.
- [Trivy](https://trivy.dev/latest/docs/) — image/security scanning.
- [CycloneDX](https://cyclonedx.org/) — BOM and vulnerability analysis.
- [OpenVEX](https://github.com/openvex/spec) — impact statements by product/version.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — application container security throughout lifecycle.

## 39. Summary and Decision Model

### 39.1. End-to-End Diagram

```mermaid
flowchart TD
    SRC["Approved source + protected CI"] --> BUILD["Build/push artifact"]
    BUILD --> DIGEST["Capture exact OCI index/manifest digest D"]
    DIGEST --> SBOM["SBOM/scan with matching subjects"]
    DIGEST --> PROV["Trusted build provenance subject D"]
    DIGEST --> SIGN["Cosign sign subject D"]
    KEY["Approved KMS key OR exact OIDC signer"] --> SIGN
    SIGN --> REG["OCI registry referrer / signature"]
    REG --> VERIFY["cosign verify subject D + trusted signer"]
    SBOM --> GATE["Release policy"]
    PROV --> GATE
    VERIFY --> GATE
    GATE -->|"Pass"| DEPLOY["Deploy repo@sha256:D"]
    GATE -->|"Missing/mismatch"| DENY["Block / reviewed exception"]
    DEPLOY --> ADM["Kubernetes admission verifies actual subject"]
    ADM --> RUN["Runtime image digest + security monitoring"]
```

### 39.2. Four Key Takeaways

**One — Sign the digest, do not rely on tag names.** Tags can change at any moment; digests lock specific manifest/index content. Build, SBOM, scan, sign, approval, and deploy must be linked **by exact digest**.

**Two — Verify the signer, not merely that a signature exists.** Signatures from any key can be cryptographically valid. Verify a trusted public key or exact keyless certificate identity and OIDC issuer, along with authority to sign for that repository/release.

**Three — Distinguish index and child images.** An OCI index signature is not automatically a signature on each child manifest. When policy requires per-platform approval, sign/verify and scan the exact children rather than collapsing into one `signed=true` column.

**Four — Signatures are an entry condition, not the end of DevSecOps.** Signing does not replace code review, provenance, SBOM/CVE, registry RBAC, secrets, Linux privileges, Pod security, network controls, runtime monitoring, and incident response.

**Conclusion:** **Cosign binds cryptographic proof to an OCI artifact with a specific digest, yet release trustworthiness only forms when the verifier enforces exact subject, signer authority, and policy.** The mental pattern to retain is: **build → push → capture digest → scan/SBOM exact digest → sign with approved identity → verify signer + digest → deploy that exact digest → continuous admission/runtime checks**. If any link relies on mutable tags, skips index/child mapping, or accepts untrusted signers, the signature check may show "green" while supply-chain security remains broken.
