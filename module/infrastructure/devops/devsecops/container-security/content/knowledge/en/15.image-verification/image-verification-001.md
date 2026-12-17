# Distinguishing Digests, Digital Signatures, and Publisher Trust

## Lesson Objectives and Context

In the **Image Verification** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson clarifies three concepts that are easily confused in the container supply chain:

1. **Digest:** a content identifier computed with a hash function, used to confirm that the bytes of **a specific object** have not changed compared with a known digest.
2. **Digital signature:** cryptographic proof that the holder of a signing key signed the corresponding data/subject; the verifier uses a public key or certificate to check the algorithm and the signed data.
3. **Publisher trust:** a decision governed by a **trust policy** that the verified identity/key/certificate is the entity authorized to publish **that image**, in the permitted **repository, environment, and time window**.

An image with a valid digest does not necessarily come from a trusted publisher; a signature that passes cryptographic verification does not mean the signer is accepted by the organization; an image signed by the right publisher can still contain **CVEs, secrets baked into layers, privileged runtime configurations, or malicious code introduced if CI was compromised before signing**. Image verification is **an integrity and provenance control gate**, not a scan that replaces every other security layer.

As defined in `DEVSECOPS_CONTAINER_SECURITY`, this lesson connects **Dockerfile/build design → vulnerability/SBOM scanning → image registry → pre-deployment image verification → Linux privileges, secrets, Pod/Kubernetes admission → runtime monitoring and incident response**. After completing it, you will be able to:

- Distinguish **tag, OCI index digest, manifest digest, config digest, layer digest, layer DiffID, and file checksum**, including for multi-architecture images.
- Explain hashes, signed content, public/private keys, certificate chains, identities, transparency logs, and trust roots; avoid confusing "correct hash" with "correct author".
- Design a **trust policy** that restricts repository, signer, OIDC issuer, CI workflow/ref, key/certificate validity, environment, and OCI subject digest.
- Use **Cosign/Sigstore** or **Notation/Notary Project** in an authorized lab to verify signatures, understand verification errors, and understand signature storage characteristics in a registry.
- Connect **image digest ↔ SBOM/provenance attestation ↔ CI build ↔ Deployment/Pod imageID**, without unconditionally applying amd64 image evidence to arm64.
- Build release/admission pipelines on a **fail-closed** principle when subject/identity/trust root cannot be verified, and separate signature verification from image quality policies.
- Perform **positive/negative** exercises, including wrong digest, missing signature, valid signature with wrong identity, platform mismatch, and signature loss after registry copy.
- Write runbooks for **key compromise, compromised CI, unauthorized signing, trust-root rotation, and already-deployed images**.

> **Core Principle:** *A digest answers "Which exact bytes?", a digital signature answers "Which key signed these bytes/this subject?", and a trust policy answers "Are we permitted to trust that signer for this artifact and context?"* Never treat these three answers as one.

## 1. Why Is Image Verification a Supply-Chain Decision?

### 1.1. An Image Crosses Multiple Trust Boundaries

A container release passes through the source repository, dependency manager, CI runner, build daemon, registry, and cluster. At each step, **content mutation, identity substitution, retagging, or excessive permissions** can occur. A registry may store both images pushed by legitimate CI and images pushed by another publisher account; the `stable` tag can move between digests; a Kubernetes worker only sees the manifest/layers it pulls. Without a **verify policy** at the deployment decision point, the cluster may run something that is **OCI-syntactically valid** but not part of an authorized release.

```mermaid
flowchart LR
    SRC[Source + lockfiles] --> BUILD[CI builder]
    BASE[Base image digest] --> BUILD
    BUILD --> IMG[OCI image digest]
    IMG --> SIGN[Sign image / create attestation]
    SIGN --> REG[Registry + signatures + SBOM]
    REG --> VERIFY[Verify cryptography + signer policy + subject]
    VERIFY --> ADMISSION[Admission / deployment approval]
    ADMISSION --> POD[Kubernetes Pods: resolved imageIDs]
    POD --> MON[Runtime inventory and monitoring]
    POLICY[Trusted root + allowed identities + risk gates] --> VERIFY
    SCA[SBOM + vulnerability and config scans] --> POLICY
```

Important: **a signature can be created by a compromised pipeline**. Therefore, you must add source build controls, CI isolation, protected release refs, minimum permissions, SBOM/vulnerability gating, provenance, and runtime least privilege; a signature only has value within a **defined trust model**.

### 1.2. Three Layers of Evidence That Do Not Replace Each Other

| Evidence | Question Answered | Characteristics | Not Yet Proven |
| --- | --- | --- | --- |
| **SHA-256 digest of OCI object** | Do the object contents match the received digest? | Content-addressed, computed from the bytes of a specific object | Who created it, whether it was approved, or whether it has CVEs |
| **Valid digital signature** | Did a private key corresponding to a public key/cert sign the exact payload/subject? | Cryptographic verification and integrity under the scheme | Whether the key owner is trusted and authorized to publish this image |
| **Certificate/OIDC identity** | Which identity did the CA/IdP confirm according to the cert content and chain? | Binds an identity to a public key, subject to time/issuer | That the identity is trusted by **our organization** in this repository/branch |
| **Trust policy ALLOW decision** | Are the signer/issuer/key/root and subject accepted for this environment? | Scopes repo, workflow/ref, key policy, time, evidence | That the code has no bugs/CVEs, secrets, or malicious runtime behavior |
| **SBOM, scan, provenance** | Which components, findings, and builder/source exist according to evidence? | Provides supply-chain and release context | That the signer/subject itself is accepted without separate verification |
| **Runtime imageID/Pod inventory** | Which image is the workload actually using? | Links execution to the artifact | Self-verifying publisher trust or absence of vulnerabilities |

### 1.3. Illustrative Scenario: Three Images Sharing the Same Display Name

Suppose the registry contains `registry.example.com/finance/invoice-api:1.4.2`. The team keeps manifest digest `D1` from a trusted release. Later, another account with push permissions repoints the tag to `D2`. Pulling by tag may retrieve `D2`, whereas pulling by `@sha256:D1` (if D1 still exists) requests the exact object D1.

- **If you only check the tag:** tag changes go undetected.
- **If you pin and check D1:** you avoid accidentally pulling D2, **but** you still do not know who built D1.
- **If D1 has a signature from an arbitrary key:** you have integrity + cryptographic signer proof, **not** automatically an authorized publisher.
- **If policy requires the exact release CI identity and D1 matches:** you get proof signed by the right identity, yet you still need scans/provenance/release approvals.
- **If the cluster is still running D2 from an earlier deployment:** verifying D1 in CI is not enough; you must confirm the **resolved imageID of the Pods**.

This is a hypothetical example; `D1`/`D2` are not real digests and are not used in commands. In operations, record **repository, tag at resolution time, digest, platform, CI run, signer identity, verification results, and deploy mapping**.

## 2. What Is a Digest? Hashing, Content Addressing, and the Hashed Object

### 2.1. SHA-256 Takes Bytes, Not Product Names

A cryptographic hash function such as SHA-256 maps a byte stream to a 256-bit value typically represented as **64 hexadecimal characters**. In OCI, the string `sha256:<hex-64>` is the digest of a specific blob/manifest/index. If any byte in the object changes, the hash **normally** changes (assuming the algorithm's collision resistance). However, **a hash does not prove who pushed the object to the registry**: anyone with the bytes can compute the hash themselves.

```text
bytes of a specific OCI object --SHA-256--> 256-bit value
                                             |
                                             +--> sha256:... (content identifier)

No private key is required to SHA-256 a file.
No certificate/issuer identity exists in pure hashing.
```

If an attacker replaces both the image **and** the digest value given to the consumer (for example via a mutable tag or compromised CI config), the consumer may still verify that the hash matches the new bytes. Therefore, a digest is strong evidence only when **the expected digest comes from a trusted channel/metadata** and is tied to release approval or a verified signature.

### 2.2. OCI Structure Has More Than One Hash

```mermaid
flowchart TD
    TAG[Mutable tag: invoice-api:1.4.2] --> IDX[OCI image index digest, if multi-platform]
    IDX --> AMD[linux/amd64 manifest digest]
    IDX --> ARM[linux/arm64 manifest digest]
    AMD --> CA[Config blob digest: amd64]
    AMD --> LA[Compressed layer blob digest 1]
    AMD --> LB[Compressed layer blob digest 2]
    ARM --> CB[Config blob digest: arm64]
    ARM --> LC[Compressed layer blob digest 1]
    CA --> DIFF[Uncompressed layer DiffIDs in config]
```

According to the OCI Image Specification, an image manifest is a JSON object containing descriptors for **config** and **layers**. A descriptor typically includes `mediaType`, `digest`, and `size`. An image index (manifest list in common terminology) points to manifests for multiple platforms; `linux/amd64` and `linux/arm64` may use different filesystem layers/compiled binaries. A tag in a registry is only a **mutable reference**, not a hash function of the contents.

| Value | Bytes/Object Identified | Must Not Be Equated With |
| --- | --- | --- |
| `repo:tag` | Named pointer to a manifest or index | Immutable release, signer trust |
| **OCI index digest** | Bytes of the index JSON listing manifests/platforms | Digest of a single-platform image |
| **OCI manifest digest** | Bytes of the manifest JSON describing config and layer descriptors | Config digest, tag, or SBOM digest |
| **Image config digest** | JSON config/image metadata bytes (history, env, rootfs DiffIDs...) | Registry manifest digest; local Docker image ID may be config digest |
| **Layer blob digest** | Bytes of the layer blob (typically compressed tar) referenced by manifest | Layer DiffID of uncompressed tar |
| **Layer DiffID** | Hash of **uncompressed** layer tar bytes, listed in config | Hash of compressed blob downloaded from registry |
| **File/package checksum** | Bytes of a specific file/package artifact | Manifest digest, image trust, or signer ID |
| **SBOM/attestation digest** | Bytes of a separate evidence document/artifact | Digest of the image it describes |

**Important warning:** `docker image inspect` field `.Id` typically represents the **local daemon image ID/config digest**, not automatically the **OCI registry manifest digest**. You must use **registry/OCI manifest** information (for example `docker buildx imagetools inspect`, `crane digest`, `skopeo inspect --raw`, or the Registry API) and record the exact object digest. For multi-platform images, one command retrieving the index digest while a scanner automatically picks a platform based on the host machine can produce different results.

### 2.3. Manifest Digest Depends on Exact JSON Bytes

Two JSON manifests with identical semantic layer descriptors but different serialization/key ordering/whitespace **can have different digests** because the hashed bytes differ. Similarly, recompressing a tar layer can change the layer **compressed digest** even if the extracted file contents are equivalent; the **DiffID** does not change in the same way if the uncompressed tar bytes remain unchanged. Do not compare the hash of a `docker save` tar against an OCI manifest digest: those are **different byte streams**.

When copying an image between registries, a tool may preserve blobs/manifests (keeping the digest) or **convert mediaType/compression/format**, producing a different manifest digest. A signature bound to the old digest **does not automatically apply** to the new object digest, even if the running application looks identical. You must **re-verify, sign according to policy, and record transformation provenance** if needed.

### 2.4. SHA-256 in the Shell: An Illustration, Not an OCI Manifest

In an **isolated lab**, you can test with a benign text file:

```bash
# POSIX shell demo: create a file containing NO secrets, on an authorized lab machine.
printf 'invoice-api lab release\n' > artifact.txt
sha256sum artifact.txt

# Change by a single byte: the hash changes as expected.
printf 'invoice-api lab release!\n' > artifact.txt
sha256sum artifact.txt
```

This is the hash of the **file `artifact.txt`**, not an OCI image digest. Do not run `sha256sum` on a tar export and attach it as `image@sha256:...`. To verify an OCI object, the client must retrieve the **exact bytes of the manifest/index/blob** per the protocol and compare descriptor digest/size.

### 2.5. Content-Addressed Does Not Prove Safe Content

An image containing a hardcoded secret, backdoor, or vulnerable package still has a completely valid SHA-256 digest. A digest detects **byte changes relative to a trusted value**, not malicious bytes chosen/signed from the start. Likewise, a registry may retain the same digest for an affected image for months; new vulnerability intelligence can increase the CVE count while **the digest does not change at all**.

## 3. Digital Signatures: Verifying with a Key, but Whose Key?

### 3.1. From Digest to Signature: Adding a Key Pair and a Specific Payload

Unlike a hash, an **asymmetric digital signature** uses a **private key** to sign a message, and the corresponding **public key** to verify. Signing may apply to the bytes of a manifest, a message containing digest/subject/metadata, or a DSSE/in-toto *statement*; **do not assume** every implementation directly signs the raw 64 hex characters of SHA-256. The scheme must define the **exact payload/canonicalization/hash algorithm** so the verifier operates on the same data.

```mermaid
sequenceDiagram
    participant B as Trusted CI builder
    participant S as Signer (protected private key or keyless identity)
    participant R as OCI Registry
    participant V as Verifier / admission
    B->>R: Push image; receive digest D
    B->>S: Request sign statement referring to subject D
    S-->>R: Signature + public-key reference/cert + metadata
    V->>R: Fetch image manifest by D
    V->>R: Discover signature/attestation for D
    V->>V: Verify payload, signature, certificate/keys, trusted root
    V->>V: Match signer identity, repository/ref and release policy
    V-->>V: ALLOW or DENY (with evidence)
```

**A cryptographically valid signature** over message P only proves that the corresponding private key signed P (assuming trusted algorithms/key system). It **does not by itself establish the real-world identity** of the key holder: you need **trusted key distribution, certificate chain, OIDC identity, or a trusted ownership mechanism**. If an attacker generates their own key pair and signs a malicious image, verification against the **attacker-supplied public key** may still return success; that is not a reason for production to accept it.

### 3.2. Verification Checks Must Follow Logical Order

| Step | Verification Question | If Skipped |
| --- | --- | --- |
| **1. Subject binding** | Does the signed payload describe the **exact required image manifest/index digest D** and repository/artifact? | Signature for D1 can be misbound to D2; replay/misbinding |
| **2. Signature cryptography** | Is the signature valid for the **exact payload bytes**, algorithm, and public key? | Allows tampered documents/signatures |
| **3. Key/certificate trust** | Does the public key originate from an independently established trust store/CA/root? | Attacker supplies a self-signed key and self-verifies |
| **4. Signer identity** | Do the cert/OIDC issuer + subject/workflow/key ID match an **authorized** identity? | Valid arbitrary identity, but wrong publisher |
| **5. Context policy** | Do repo, branch/tag protection, environment, workload, time, and release channel match? | A dev PR CI job can sign a production image |
| **6. Temporal/audit evidence** | Are signing time, cert validity, log evidence/rotation, and revocation valid under the trust model? | Accepts expired/revoked cert/key or anomalous signing events |
| **7. Release quality** | Do SBOM/vulnerability scan/provenance/approval corresponding to D pass requirements? | Signed image still contains bugs/backdoors/secrets |
| **8. Runtime binding** | Does the actual cluster Pod `imageID` correspond to approved D/platform? | CI verifies D, but workload runs E |

A single verifier may perform several checks together. However, **CLI exit code 0** only proves the checks **actually enabled** with those flags—it does not implicitly verify release approvals, branch protection, or CVEs. Inspect outputs, flags, trusted root config, and version.

### 3.3. A Signature Is Not Encryption, Not HMAC, and Not TLS

- **Digest/hash:** anyone can recompute it from bytes; requires no secret.
- **Digital signature:** signer uses private key, verifier uses public key/cert; supports broad verification distribution without sharing the private key.
- **HMAC:** uses a shared secret, providing message integrity/authentication among parties knowing the secret; **provides no public-key publisher proof** in the manner of asymmetric signatures.
- **TLS:** authenticates/encrypts the transport channel and communicating peers per certificate policy; having TLS to the registry **does not prove the image was signed by release CI**.
- **Encryption at rest:** protects stored data against certain unauthorized access, **does not prove** content was published by a trusted signer.

### 3.4. Compromised Signing Keys or Compromised Pipelines Still Produce Valid Signatures

A copied private key still produces crypto-valid signatures; a compromised CI account can sign via OIDC with the **exact workflow identity**. Distinguish:

1. **Key compromise:** attacker can sign outside the pipeline; requires revoking, rotating trusted keys, and reviewing all signatures since the suspected time.
2. **Authorized pipeline compromise:** build runs via a trusted workflow but with malicious source/build inputs; requires provenance/approvals, protected branches, isolated builders, and dependency verification.
3. **Registry write compromise:** attacker swaps tags/pushes images or deletes signatures; digest pinning and signer policy verification mitigate risk, but registry availability/retention must be checked.
4. **Verifier policy compromise:** attacker alters trusted key lists, issuer subject regexes, or admission webhooks; can accept wrong signers even while signatures are checked.

For this reason, trust policy and management of **keys/CA/CI identity/cluster admission** are just as critical as choosing a hash or signature algorithm.

### 3.5. Why You Must Never Trust a Public Key Downloaded from the Same Place as the Image

Suppose a registry is controlled by an actor and serves the image, signature, **and a self-generated public key**. Verification will succeed against the actor-crafted trio. For trustworthy provenance, **the public key or trust root must be obtained through a pre-established channel**: for example, an internal trust store verified out-of-band, a CA/TUF trusted root with appropriate policy, a KMS key identity locked in CI policy, or a governed certificate chain + expected OIDC issuer/identity. Never run `cosign verify --key <key downloaded from same untrusted release note>` and label it a trusted publisher.

### 3.6. A Valid Signature Does Not Mean It Was Signed Right Now

Keys/certificates can have expiration dates or be revoked; a signature created while the cert was valid may carry **trusted timestamp or transparency-log inclusion** evidence allowing historical verification under standard mechanisms. Understand the specific model: **an old signature does not automatically become invalid merely because current wall-clock time passes cert expiry**, if policy permits valid historical signing and the timestamp is attested; conversely, a signature created after key revocation may need to be rejected even if the math still passes. Never ignore certificate validity or revocation/trust-root updates just because `openssl verify` passes mathematically.

## 4. Publisher Trust: Identity, Authority, and Scope

### 4.1. "Signed by Someone" Differs from "Published by Authorized Release Identity"

**Publisher trust** is an organizational decision based on identity and authority: `finance/invoice-api` images are built and signed by a **protected release workflow**, not any developer fork, experimental build bot, or arbitrary public OIDC user. A certificate with a valid subject such as an email/workflow identity confirms what the **CA/IdP** issued; you **must configure** whether that subject is authorized to sign a given artifact.

For example, in a GitHub Actions keyless model, the expected identity might look like:

```text
Issuer: https://token.actions.githubusercontent.com
Subject/CI workflow identity:
  https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main

Organization-approved scope:
  registry.example.com/finance/invoice-api
  production releases only, approved protected branch/ref
```

`acme-lab`, the repo, and the registry are **hypothetical**. Workflow identities must be taken from an actual certificate issued by the **toolchain in use** and compared against a governed policy allowlist. `main` is not automatically a protected branch if repository settings/approval processes do not enforce protection; an attacker can alter workflows/source if CI permissions are overly broad.

### 4.2. Which Dimensions Must a Policy Bind?

| Policy Dimension | What Must Be Bound | Example Gap When Omitted |
| --- | --- | --- |
| **Repository/registry path** | Allowed `registry.example.com/finance/invoice-api` | Valid signature for app A is applied to B |
| **Subject digest/media type** | Manifest/index D, platform when needed | Unapproved arm64 image is used |
| **Signer identity** | Specific CI workflow certificate identity or key ID | Individual developer signs a production image |
| **OIDC issuer / CA root** | Trusted issuer/CA per environment | Self-signed cert or attacker issuer accepted as valid |
| **Source/ref** | Protected branch/tag, repository, workflow, commit/provenance | Unreviewed fork/PR signs a production release |
| **Environment** | Dev/staging/prod, namespace/service risk tier | Validly signed staging image deployed to prod |
| **Temporal/revocation** | Certificate validity, timestamp proof, key rotation | Unauthorized signing with a revoked key |
| **Required evidence** | Signature + SBOM/provenance + scan/approval per policy | Trust signer without knowing what the build contains |
| **Failure behavior** | DENY/ALERT when signature missing, registry/log unavailable | Admission allow-by-default during network error |

Not every signature verification tool directly enforces all these dimensions. For instance, Cosign verifies the signature and cert identity, while a policy engine/admission controller must verify **repo, ref approvals, vulnerability gates, and environment** from authoritative evidence. Design a **composable policy** and check subject consistency across artifacts.

### 4.3. The Risk of `.*` and Overly Broad Regexes

A verifier using `--certificate-identity-regexp=.*` or `--certificate-oidc-issuer-regexp=.*` can **accept nearly any identity** under the trust root if no extra constraints exist. Depending on the case, it still verifies the digital signature and certificate chain, but it fails to check the **authorized release** signer. Below is an illustrative command **unsuitable for production**:

```bash
# ANTI-PATTERN — DO NOT use as a production release gate.
# Some quickstarts use wildcards ONLY to demonstrate keyless mechanics.
cosign verify "$IMAGE_REF" \
  --certificate-identity-regexp='.*' \
  --certificate-oidc-issuer-regexp='.*'
```

Replace this with the **exact expected identity/issuer** for your tool version and bind repository/digest scope independently. If a regex is needed for a known set of workflows, **anchor `^...$`**, escape dots, restrict organization/repository/ref, and **test negative cases** (forks, PR workflows, other repos, other branches). Do not treat a shared organization alone as sufficient if an attacker can create a new repo/workflow in the organization or trigger unauthorized release jobs.

### 4.4. Trust Roots Must Be Installed and Rotated via Trusted Channels

Key-based signing requires managing public keys/certificates or KMS key IDs; keyless Sigstore requires trusted Fulcio roots, transparency log keys/material, and OIDC identity rules. TUF can help distribute/rotate root metadata in an authenticated way. If a trust root update fetches from a URL and **skips verification against the previous root**, an actor can swap the trust anchor. Governance:

- Ownership/approval for trust store changes; prevent untrusted PRs from modifying policies/keys.
- Root/issuer allowlists separating staging vs. production Sigstore/private deployments.
- Key/CA certificate rotation, expiry, revocation/compromise response, and historical validation backfill.
- Policy version/digest, scope, and audit logs for every verification and change.
- Never store **private signing keys** inside container images, Dockerfile `ARG/ENV`, plaintext CI logs, or Pods with untrusted workloads.

### 4.5. Publisher Trust Can Change After a Signature Was Created

A previously authorized workflow may be revoked due to key compromise or organizational ownership changes. A cryptographic signature on an old digest **may still be mathematically valid**, yet policy decides **DENY/QUARANTINE/REVIEW** because the signer is no longer accepted. Preserve **timestamps and trust-policy revisions** for historical releases and make explicit decisions when images are already running in a cluster. Do not wipe verification history just because the trust root changed; keep it to investigate release origins.

### 4.6. Do Not Blindly "Trust Everything You Just Built Yourself"

A runner can build an image, grab its digest, and immediately sign it; this proves **the runner holds signing authority**, not that the source repo is clean. Strengthen trust with protected release branches/tags, approvals, signed commits if required by policy, isolated builders, immutable build inputs, dependency pinning, least-privilege CI tokens, and build provenance. Policy may require **independent verification** from a system that does not share credentials with the release job.

## 5. Cosign and Sigstore: Signing with Keys or Short-Lived Identities

### 5.1. Components in the Sigstore Model

In the **Sigstore keyless** design, a CI job or user proves identity via **OpenID Connect (OIDC)**, obtains a **short-lived code-signing certificate** from **Fulcio**, uses an ephemeral keypair to sign, and produces transparency log evidence via **Rekor** per the deployment model. Trust roots for certificates, log keys, and metadata are governed/distributed (e.g., via **TUF** in public Sigstore). During verification, you must check the **signature, cert chain, expected identity/issuer, time/log evidence, and subject** per configuration; keyless **does not mean nothing needs a trust root**.

```mermaid
flowchart TD
    CI[Protected CI release workflow] --> IDP[OIDC issuer: short-lived token]
    IDP --> CA[Fulcio: short-lived signing certificate]
    CI --> KEY[Ephemeral keypair]
    CA --> CERT[Cert binds OIDC identity to public key]
    KEY --> SIGN[Cosign signature over image subject]
    CERT --> SIGN
    SIGN --> LOG[Rekor transparency evidence]
    LOG --> REG[OCI registry / signature bundle]
    SIGN --> REG
    TRUST[Sigstore trusted roots via authenticated distribution] --> VERIFIER[Cosign verifier]
    REG --> VERIFIER
    POLICY[Expected issuer + exact workflow identity + repo] --> VERIFIER
```

**Rekor is not a publisher authorization authority.** The log enables auditing history and detecting unexpected signing events, but a signature recorded in the log can still come from an identity **not approved by the company**. Fulcio authenticates via OIDC; it does not inherently know which repo is an enterprise finance product. The **consumer's** trust policy must decide for the right app, ref, and environment.

### 5.2. Key-Based Signing Uses a Trustedly Distributed Public Key

If a team has a **lab** keypair, they can sign/verify images with Cosign using syntax supported by Sigstore documentation:

```bash
# ONLY IN AN AUTHORIZED LAB where IMAGE_REF is a REAL image digest.
# Generating a lab keypair requires protecting the private key and passphrase.
cosign generate-key-pair

# Sign/push signature to a registry controlled by the lab team.
cosign sign --key cosign.key "$IMAGE_REF"

# Verify with a public key whose provenance was trusted OUT OF BAND.
cosign verify --key cosign.pub "$IMAGE_REF"
```

**Cautions:**

- `cosign generate-key-pair` creates **key files on the lab machine**, must not be run in unauthorized environments; **do not commit, upload/log, or paste `cosign.key` into learning materials**. Production should use KMS/HSM or policy-governed identity-based release signing.
- Signing to a registry requires write permissions for signature artifacts and normally requires the image to already be pushed. **Never sign a production image with test keys** just to finish a lab.
- `cosign verify --key cosign.pub` only proves the signature matches the **supplied public key**; if the public key came from an untrusted source, publisher trust is unresolved. The organization must define clear key fingerprints/trust stores/repository coverage.
- If `IMAGE_REF` points to a tag, the tool may resolve it at signing time; the signing subject must be the **actual digest**, and verify checks must use that same digest. Image tags can be repointed afterward.
- Cosign version affects signature storage mechanisms (OCI referrers/bundles/legacy tags), transparency evidence, and auxiliary flags; **pin versions** and check `cosign sign --help` / `cosign verify --help` on the actual toolchain.

### 5.3. Keyless Signing: CI Identity Is Not a Key File in the Repo

In trusted CI supporting OIDC, an image digest can be signed using an ephemeral identity:

```bash
# Use only in an approved release job with OIDC and registry write scope.
# Do not pass OIDC tokens via command line or logs.
cosign sign "$IMAGE_REF"

# Verifier requires matching the EXACT workflow identity and issuer permitted by the organization.
cosign verify "$IMAGE_REF" \
  --certificate-identity='https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com'
```

This is an **identity format example** for GitHub Actions per Sigstore docs; the domain `acme-lab` is fictional. Production must extract the **real identity from a verified certificate** and bind commit/ref/provenance/branch protections per security policy. A workflow invoked with the same path on another ref/tag can be an **unauthorized** publisher. When signing manually from another OIDC provider, issuer and certificate identity differ; do not reuse the GitHub sample across every platform.

**Never use `--certificate-identity-regexp=.* --certificate-oidc-issuer-regexp=.*` as a verification gate.** Some doc examples show wildcards only to illustrate syntax, whereas production requires a specific expected identity. When exact issuer/identity is unknown, mark **`INCONCLUSIVE` or `DENY`** rather than loosening regexes to make commands succeed.

### 5.4. Keyless Does Not Mean Zero Risk of Key Exposure or Identity Takeover

Keyless avoids keeping a **long-lived private signing key** in CI secrets, yet the signer still needs permission to mint OIDC tokens and uses an **ephemeral private key during the job**. If an untrusted PR runs in a context with `id-token: write` and registry push/sign permissions, an attacker can inject malicious artifacts into the signing step. Separate **untrusted builds** from **trusted promotion/signing**: only trusted workflows on protected branches/environments may sign releases; OIDC audience and issuer must match, token TTL must be short, registry push permissions must be scoped, and source/scan/provenance steps must be controlled.

### 5.5. Transparency Log: Seeing a Signing Event Is Not Enough to Trust It

In the public Sigstore model, Rekor supports checking inclusion proofs and monitoring anomalous signing events. A consumer must check against established policies and trust roots. Do not automatically conclude `signature in Rekor` means **trusted release**; an attacker with valid OIDC for **the attacker's own repo** can also create a valid log entry.

| Case | Cryptographic Result | Trust Policy Result |
| --- | --- | --- |
| Exact keyless cert, exact release workflow, exact D, valid proof | PASS | **Can ALLOW** if release quality/subject/scope pass |
| Valid cert from a fork repo or debug workflow | PASS | **DENY** if outside publisher allowlist |
| Signature from a newly self-generated test key | PASS against test public key | **DENY** in production if key is not in trust store |
| Overly broad OIDC subject `.*`, issuer matches any party | May PASS | **Insufficient policy**; must review/fail per risk gate |
| Expired cert but valid historical timestamp proof | Depends on verification scheme/evidence | Historical validity and revocation policy decide |
| Missing log evidence in a transparency-requiring model | Signature part alone may verify | **DENY** when policy requires log/verified timestamp |

### 5.6. Signed Image vs. Signed Attestation

An **image signature** protects the binding between a signer and an OCI subject digest. An **in-toto/DSSE attestation** contains a statement about a subject and predicate (e.g., SLSA provenance or SBOM). A valid signature on an attestation **does not by itself prove** the predicate is accurate/complete; the verifier must check:

- Does the subject digest in the statement match the **image being deployed**?
- Is the predicate type/schema what the consumer expects?
- Do builder/source/commit/materials/release path satisfy policy?
- Are signer/issuer and signing/timestamp evidence trustworthy?
- Do SBOM/vulnerability results have appropriate **coverage and freshness**?

Never label an image **"CVE checked"** simply because an arbitrary DSSE attestation exists: an experimental predicate, incomplete data, or a different subject does not prove a release gate passed.

### 5.7. Cosign Version and Deployment-Specific Details to Verify

Current documentation describes OCI referrer, legacy storage, and bundle signature modes depending on Cosign version/registry. With Cosign 3.x, signing blobs and certain integrations use **Sigstore bundles**; do not conflate blob verification (`cosign verify-blob` on bundle/file bytes) with OCI image verification (`cosign verify` on image digest and signature discovery). Always check the actual `cosign version`, `cosign tree`, verification output, `--help`, and registry support; demo commands are not guaranteed to copy-paste identically across every storage/version combination.

## 6. Notation / Notary Project: OCI Signatures with X.509 and Trust Policy

### 6.1. The Notation Verification Model

**Notation** is the **Notary Project** CLI for signing and verifying OCI artifacts. It uses X.509-based signatures under the Notary Project trust model, featuring **trust stores** (root CA/signing authority certificates), **trust policies** (registry scopes, trusted identities, verification level), and signature artifacts discovered from the registry. This is a **different signature/trust policy system from Cosign**; `cosign verify` cannot read every Notation signature and vice versa.

```mermaid
flowchart LR
    OCI[Image repo@sha256:D] --> REG[OCI Registry]
    KEY[Trusted publisher cert + protected signing key] --> SIGN[notation sign D]
    SIGN --> REG
    REG --> DISC[notation ls / fetch signature referrers]
    DISC --> VERIFY[notation verify D]
    STORE[Trust store: CA roots] --> VERIFY
    POLICY[Trust policy: repo + X.509 subject + strict] --> VERIFY
    VERIFY --> RESULT[PASS / DENY + evidence]
```

**Key distinction:** an X.509 certificate signed by a CA does not automatically authorize publishing to every repo/environment. You must verify **subject fields and trusted identity**, registry scope, chain, and timestamps/revocation according to the verification level. `strict`, `permissive`, `audit`, and `skip` levels are not equivalent; production should have a **clear policy and fail behavior** aligned with the threat model, avoiding `skip` or `audit` while calling it enforcement.

### 6.2. Notation Lab with Test Keys/Certificates

The Notary Project provides a quickstart with a **lab registry** and test cert generation commands:

```bash
# In a lab with Notation CLI, private registry, and IMG_REF as a real digest.
notation version

# Generate a test key/cert ONLY on an isolated lab machine, NEVER use for production trust.
notation cert generate-test --default 'lab-image-publisher'

# View signing keys and trusted certificate stores in the lab environment.
notation key ls
notation cert ls

# Sign an existing image in the lab registry.
notation sign "$IMAGE_REF"

# ONLY LISTS signatures: does not verify publisher trust yet.
notation ls "$IMAGE_REF"
```

`notation cert generate-test` can create a **self-signed** certificate added to the local CLI trust store, **strictly for learning**. Never put test certs into production trust stores. Use `notation ls` to inspect signature references; **do not treat listing a signature as a verification pass**. Production should use an organization-approved CA/KMS/signing authority, with private keys outside repositories/PR runners.

### 6.3. Trust Policy JSON with Registry Scope and X.509 Subject

An illustrative **learning policy** scoped to one repo and a fictional expected X.509 subject; adjust it to match the **actual certificate** in the lab if you want to run `notation verify`:

```json
{
  "version": "1.0",
  "trustPolicies": [
    {
      "name": "invoice-api-lab-publisher",
      "registryScopes": [
        "registry.example.com/security-lab/invoice-api"
      ],
      "signatureVerification": {
        "level": "strict"
      },
      "trustStores": [
        "ca:lab-image-publisher"
      ],
      "trustedIdentities": [
        "x509.subject: C=US, O=Example-Lab, OU=Release, CN=InvoiceBuilder"
      ]
    }
  ]
}
```

`registry.example.com` and the X.509 subject are **policy placeholders**, and an auto-generated test cert may not have matching `O/OU/CN` above. For lab verification to succeed, **inspect the test cert identity**, then adjust `trustedIdentities` per allowed policy; do not rush to `"*"` wildcards to "fix the error". The `x509.subject: ...` format and `ca:<name>` trust store type are defined in the **Notary Project Trust Store/Trust Policy Specification**. A Notation trust policy only takes effect on the verifier that imported/reads it; **placing JSON next to an image in a source repo does not configure the production verifier**.

### 6.4. Importing, Inspecting Policy, and Verifying

```bash
# Only on a LAB machine/runner with an approved policy file.
# Save JSON to a separate file in the exercise section if running.
notation policy import ./trustpolicy.json
notation policy show

# Verify image digest using configured policy + root store.
notation verify "$IMAGE_REF"
```

If verification **fails** due to a trusted identity mismatch, that is the expected security policy signal; **do not change to `registryScopes: ["*"]`, `trustedIdentities: ["*"]`, or `signatureVerification.level: "skip"` to force it through**. Official quickstarts show wildcard policies for tutorial convenience; those **must not be carried into production**. Determine trust store/identity from **outside the untrusted artifact**, with records of publisher owner and certificate chain.

### 6.5. Notation and Cosign Do Not Share a Default Common Trust Policy

| Dimension | Cosign/Sigstore | Notation/Notary Project |
| --- | --- | --- |
| **Signature** | Can use key-based or keyless OIDC cert, with distinct formats/storage | X.509-based signing with Notary Project signature formats/protocol |
| **Trust roots** | Public key/KMS or Fulcio/Rekor/TUF trusted material | Named trust stores for CA/signing authority and policy |
| **Identity** | Public key or OIDC issuer + certificate identity | X.509 signing certificate subject per `trustedIdentities` |
| **Verification policy** | `cosign verify` flags and policy engine/admission | Notation trustpolicy JSON (`registryScopes`, `strict`, `trustStores`, `trustedIdentities`) |
| **Discovery** | OCI referrers/bundles/legacy modes depending on Cosign and registry | OCI signature artifacts/referrers per Notary Project |
| **Not automatically proven** | SCA/CI source/security review and publisher authorization outside keyless identity | SCA/provenance/release approvals outside X.509 signature |

**Never write policy tooling assuming** that `notation verify` passing implies Cosign trust passes, or that having a Cosign signature means Notation will accept it. When an organization supports both, maintain **separate policy mapping/validation** and explicitly answer "which signer types/roots are accepted for which environments".

## 7. Registries Store More Than Images: Signatures, Referrers, and Trust Boundaries

### 7.1. OCI Referrers Are a Way to *Associate* Artifacts, Not Proof of Trust

Under the OCI Image/Distribution specifications, an **artifact manifest** can include a `subject` descriptor pointing to the digest of another manifest; a registry can support the **Referrers API** to list artifacts referencing that subject. These artifacts may be **signatures, SBOMs, attestations, vulnerability reports, or metadata** depending on media type, format, and toolchain. The presence of a referrer is **only linking metadata**—it does not mean the signer is authorized or the contents are trustworthy.

```mermaid
flowchart TD
    IDX[OCI index digest if multi-platform] --> M1[amd64 manifest digest]
    IDX --> M2[arm64 manifest digest]
    M1 --> L[Layers + config descriptors]
    S1[Cosign signature artifact] -. subject association .-> M1
    S2[Notation signature artifact] -. subject association .-> M1
    SBOM[SPDX/CycloneDX SBOM artifact] -. subject association .-> M1
    PROV[in-toto provenance attestation] -. subject association .-> M1
    V[Verifier] --> S1
    V --> S2
    V --> SBOM
    V --> PROV
    TRUST[Trust policy + roots] --> V
```

**Dashed lines indicate subject association, not automatically authenticated relationships.** A registry may allow an account with push access to attach a **bogus SBOM or an untrusted-key signature** to subject D. The consumer must verify **cryptographic binding + identity + predicate/schema**. The OCI `subject` descriptor is often described as a *weak association*; never turn a `subject` JSON field into proof of publisher.

### 7.2. Image Tags Stay Put While Signatures Can Appear or Disappear

An image object with digest D can remain unchanged in the registry while a signature is uploaded **after** the image push or deleted/garbage-collected per registry permissions. That does not alter digest D of the image: the image bytes did not change, **the release evidence set changed**. Hence verification must **fetch required artifacts and evaluate policy at decision time**; never infer "the image had a signature last week" means verification always passes today.

Example:

```text
T0: push image D, no signature yet                  -> digest D exists
T1: authorized CI signs D and uploads signature S1  -> digest D unchanged
T2: attacker/GC deletes S1                          -> digest D unchanged

Conclusion:
  digest D only proves content identity.
  verification at T2 may DENY because S1 is missing.
  do not assume D was tampered with or is malware solely because the signature is absent.
```

### 7.3. Signature Storage Differs by Tool, Registry, and Version

| Storage Model | Common Usage | Risks to Check |
| --- | --- | --- |
| **OCI 1.1 referrers/artifacts** | Discover signatures/attestations linked to digest | Registry/CLI listing support, auth, GC retention, and media types |
| **Legacy tag-based signature discovery** | Some tools or registries use digest-derived tags | Copy/mirror drops auxiliary tags, tag mutability, incompatible verifiers |
| **External Sigstore bundle** | Bundle holds signature, certificate, and verification material for artifact | Bundle detached or bound to wrong subject; offline trust roots/freshness |
| **External evidence repository** | SBOM/provenance stored in artifact store, DB mapping subject digest | Link/mapping table can be altered; requires verifying signature/attestation |

Never use `docker pull image` as a sufficient test to conclude that signatures, SBOMs, and attestations **were all downloaded/verified**. Many runtimes pull image layers per the OCI manifest, while signature discovery/verification is a separate step in a policy controller or CI tooling. Always check the **explicit verification result**.

### 7.4. How Copy/Mirror Mechanisms Affect Verification

Suppose an enterprise mirrors an image from `upstream.registry/repo@sha256:D` to `internal.registry/cache/repo@sha256:D`:

1. **If manifest bytes are preserved**, digest D may stay identical; however, **signature discovery** in the new registry may lack S1 because referrers/auxiliary tags were not copied.
2. **If metadata/media type/layers are converted**, the manifest digest can change to D2; a signature for D **does not prove** D2.
3. **If the signature payload binds the repository name**, changing the repository can cause signature verification/policy mismatch even if the digest did not change, depending on format/implementation.
4. **If the organization re-signs at the mirror**, ensure the mirror release pipeline identity has authority, and provenance linking source D to destination D2 is verifiable.
5. Never patch trust policy by **disabling subject/repository checks** just to make mirrors pass; instead design trusted promotion/attestation and verify exact transformation records.

Check `oras discover`, `notation ls`, `cosign tree`, or OCI registry APIs depending on toolchain; pin tool versions and supported modes. Finding a signature referrer does not mean the signature is verified; always run verification against trust policy.

### 7.5. TLS and Registry Login Do Not Prove the Publisher

TLS lets the client talk to a registry endpoint authenticated by configured certificate/CA, and login determines who may pull/push. However, **a registry operator may host artifacts from many publishers**, and push accounts themselves can be compromised. TLS to `registry.example.com` does not prove an image digest was built by the `finance/invoice-api` release workflow. Conversely, a trusted signature does not replace TLS/registry ACL requirements to prevent **DoS, metadata leaks, and tag/link tampering**. The two layers complement each other.

### 7.6. Repository Permissions and Garbage Collection Are Security Controls Too

Signer CI may need `push` permission for images and signature/referrer uploads; verifiers only need **read**. Separate release publishers, signing services, registry operators, and consumers; restrict mutable tag updates, artifact deletion, retention/GC, lifecycle rules, and auditing. Deleting a signature can turn a previously PASSing release into **unverifiable**; configure backups/retention and incident triggers. Never give untrusted PRs registry write credentials or permission to delete referrers of production images.

### 7.7. Kubernetes May Need Re-Verification When Cache or Policy Changes

Cluster admission can verify **before a Pod is created**, whereas a Pod already running before policy rollout is not automatically re-admitted. Additionally, an image may be cached on a node; admission/policy must verify the **exact allowed digest**. If a signer is revoked today, old Pods do not vanish automatically and image content does not change; you need **runtime inventory, a quarantine/rollout plan, and risk-based re-evaluation**, rather than treating admission results as absolute continuous control.

## 8. From Image Signature to Provenance: Trusting Who Built It and From What Source

### 8.1. A Release Is More Than a SHA-256 and a Certificate

Signing an image digest asserts that a signer signed a subject. To gain confidence in **release origin**, teams also want to know the **source commit, branch/tag, builder, build definition, base image digest, dependency inputs, scan/SBOM, test results, approval, and release environment**. That is the domain of **provenance attestations** and CI supply-chain security systems—it cannot be inferred from a metadata-free signature.

```mermaid
flowchart LR
    REPO[Protected source ref and commit] --> CI[Trusted release workflow]
    INPUT[Base image + deps pinned to digests] --> CI
    CI --> ART[Final image digest D]
    CI --> PROV[Build provenance attestation with subject D]
    ART --> SIG[Signature of subject D]
    ART --> SBOM[SBOM bound to D]
    ART --> SCAN[Vulnerability/config scan result for D]
    SIG --> GATE[Independent policy verifier]
    PROV --> GATE
    SBOM --> GATE
    SCAN --> GATE
    GATE --> ADMISSION[Approve deployment of D]
```

### 8.2. in-toto/SLSA Provenance Must Be Read as Conditional Evidence

**SLSA provenance** commonly uses a predicate structure describing builder/build definition/materials and a **subject digest** inside a statement; schemas/versions vary. The consumer must **verify attestation cryptography, signer identity, and subject** first, then apply semantic policy. A predicate stating `builder.id` equals a "trusted" string while signed by an attacker **is not trustworthy**. An attestation issued by the legitimate CI can still be compromised if the runner/source was compromised, hence the need for **CI hardening and a builder threat model**.

| Attribute | Example Requirement for `invoice-api` | Not Automatically Guaranteed |
| --- | --- | --- |
| Subject | Image digest D + platform/repository mapping | Do not rely solely on tag |
| Source | Exact repository/commit, approved protected ref | Not merely org name or unprotected branch text |
| Builder | Allowed CI/build service identity | Do not accept any arbitrary runner in the org |
| Materials | Base image digest, lockfile/deps, toolchain when recorded | Do not assume materials are complete if schema/predicate omits them |
| Invocation/workflow | Controlled release workflow and environment | PR preview build cannot self-publish to prod |
| Signed evidence | Signature/issuer/subject, transparency/roots per policy | Do not trust a self-asserted `verified=true` JSON field |
| Quality gates | Scan/SBOM, secrets, and policy checks for D | Signature does not generate a CVE-free claim |

### 8.3. A Signed SBOM Is Not Guaranteed Accurate or Complete

SPDX/CycloneDX BOMs can contain package names, versions, PURLs, and dependency graphs. When signed, the signature proves **the BOM document was not modified after signing** under the scheme, not that the scanner detected every vendored/native component. If a BOM belongs to image digest D1 while D2 is deployed, it **does not automatically apply to D2**. When assessing risk, tie **SBOM subject + scan engine/DB timestamp + advisory state** to the same digest.

A vulnerability scan for D might report 0 CVEs because the advisory DB did not yet know of a flaw, while the next day a new advisory appears. The signature/provenance may remain crypto-valid, yet the release risk assessment must **re-evaluate** against fresh threat intelligence. Never use a signature as an excuse to skip patching/rollback/IR.

### 8.4. Signing Authority Must Sit After Release Validation per Threat Model

A pipeline should not sign a production image inside a PR job before running policy checks. Recommended sequence:

1. **Untrusted build/test:** no production registry signing credentials, no protected release OIDC identity.
2. **Review/approval:** protected branch/tag, codeowner/security review where required, dependency/source policy.
3. **Build final artifact:** pinned base/dependencies, isolated runner, immutable output digest, generated SBOM/provenance.
4. **Scan/tests:** vulnerability policies, secret scanning, licensing, image config checks, functional/integration tests.
5. **Release signing:** job identity authorized to sign **exact D**, signature/attestation bound to the same subject.
6. **Independent verification:** consumer reads known roots/policies and verifies signature, provenance, and quality gates without relying on a producer-supplied `success` flag.
7. **Deployment admission/runtime verification:** admit image D, verify Pod imageIDs/nodes/platforms; monitor future advisories/compromises.

In practice some systems sign **before** or **in parallel with** scanning to form an audit chain; what matters is that **release promotion** does not treat a build signature as approval when quality gates have not passed. You may have a signature meaning "built by CI" distinct from a signature/attestation meaning "approved for release"—distinguish predicate/identity and prevent consumers from trusting the wrong one.

### 8.5. Registry Signing Does Not Prove the Source Branch Was Clean

Even when `--certificate-identity` matches `release.yml@refs/heads/main`, the workflow might have just built an **unreviewed commit** if branch protection was disabled, credentials were too broad, or the runner was compromised. Verification solves **identity/cryptographic binding**, whereas source integrity requires checking CI config, SCM audit, protected refs, approvals, and provenance. An organization may require **two independent parties**: a publisher signing the build and an independent policy verifier signing release approval, with genuinely separated keys/permissions.

### 8.6. Defining Unambiguous Verification States

| State | Meaning | Release Action |
| --- | --- | --- |
| `DIGEST_RESOLVED` | Image manifest/index digest is known | Insufficient to deploy a trusted image |
| `SIGNATURE_CRYPTO_VALID` | Signature matches a checked key/cert | Insufficient if key/identity is not on allowlist |
| `PUBLISHER_TRUST_VERIFIED` | Signer is permitted by policy for the exact subject/repo | Still must check provenance/quality gates separately |
| `PROVENANCE_VERIFIED` | Build evidence has valid signer/subject/schema and matching source | Still needs scan/SBOM/approval if required by policy |
| `RELEASE_APPROVED` | All required checks pass for the same D | Eligible for promotion/deployment per approval |
| `DEPLOYED_DIGEST_VERIFIED` | Runtime Pod actually uses approved D/platform | Monitor drift/advisories; do not treat trust as permanent |
| `VERIFICATION_INCONCLUSIVE` | Missing registry signature, root, timestamp, network, or verifier error | Fail closed/hold for review per policy; never record PASS |
| `DENIED` | Subject mismatch, unauthorized signer, revoked key, wrong policy/critical gate fail | Block and investigate; do not silently disable controls |

## 9. Threat Modeling: How Can Image Verification Be Bypassed?

### 9.1. Attacks Can Target Signer, Verifier, and Trust Distribution Alike

Image verification is often viewed as a single `cosign verify image` step before deploy. Yet the attack surface spans **key lifecycle, OIDC issuer, SCM refs, CI permissions, registry metadata, signer availability, verifier policy, admission controller, and node/kubelet execution path**. An actor can subvert the **allow decision** without breaking SHA-256 or signature algorithms.

| ID | Actor / Assumed T0 | Attack Vector | Possible Impact | Priority Controls |
| --- | --- | --- | --- | --- |
| `T-IMG-01` | Actor with registry tag write | Repoint `stable` from D1 to D2 | Pod pulls a different image than checked | Digest pin + verify signer/subject, registry audit |
| `T-IMG-02` | Actor with registry referrer write/delete | Attach bogus signature, delete valid signature, or swap SBOM link | False verification if trust is broad; verification unavailable | Verify signatures/identity, artifact ACLs, retention |
| `T-IMG-03` | Attacker with private signing key | Sign malicious image using stolen key | Crypto-valid signature from unauthorized activity | HSM/KMS, least privilege, rotation/revocation, log monitoring |
| `T-IMG-04` | Contributor running untrusted PR job | PR workflow obtains release OIDC token or registry write | PR artifact signed as production | Isolate untrusted jobs, protected env/ref, OIDC scopes |
| `T-IMG-05` | Attacker controlling CI/source build | Build malicious image then sign via trusted workflow | Signature and issuer both valid, but malicious content | Provenance, source approvals, runner isolation, SCA/secret gates |
| `T-IMG-06` | Config editor with policy write access | Change `identity-regexp=.*` or Notation `skip`/wildcard | Any trusted-CA signer or bogus signer accepted | Protected policy repo, codeowners, unit tests, policy attestations |
| `T-IMG-07` | Attacker able to swap trusted root files | Replace cert/public key in verifier | Verifies images signed by attacker's key | Authenticated root distribution, pin/rotation review |
| `T-IMG-08` | Registry mirror/operator | Convert manifest D to D2 while keeping trust result of D | Subject mismatch/replay, package differences | Verify destination digest, provenance mapping, re-sign if needed |
| `T-IMG-09` | Release approver confuses platforms | Sign index while consumer checks leaf/or vice versa | Unscanned arm64 image runs | Platform-aware signing/scan/policy and Pod mapping |
| `T-IMG-10` | Attacker alters deploy manifest | Drop digest, use mutable tag or alternate image mirror | Unapproved artifact runs | Admission/policy deny tags and verify resolved image |
| `T-IMG-11` | Registry/log service unavailable | Verifier timeout, pipeline `|| true` | Fail-open, runs unverified image | Fail closed, retry/backoff, cached trusted evidence with expiry |
| `T-IMG-12` | Keyless issuer/SCM ownership transfers | Repo/workflow identity changes owner | Cert still matches old identity format but is no longer authorized | Ownership governance, trusted identities review, expiration |
| `T-IMG-13` | Third party provides alternate key verify tool | Supplies self-generated public key and valid signature | "Green verified" yet publisher is unapproved | Independent trust store/identity rules |
| `T-IMG-14` | Actor able to alter artifact policy outcome | Injects `verified=true` JSON without real verification | Admission trusts a producer-supplied claim | Independent verifier, cryptographic policy result + audit |
| `T-IMG-15` | Operator equates signature with code quality | Skips scan/SBOM/secret checks and signs every build | Signed vulnerable/secret-containing image | Separate quality gates tied to the same subject D |

**Do not assume these scenarios have already occurred.** A missing signature may stem from registry GC or client version, not tampering; an image with a different SHA-256 may come from a legitimate rebuild. Record **conditions, evidence, and owner** before declaring a security incident.

### 9.2. Risk by Asset and Initial Privileges

| Asset | Principals Often Able to Affect It | Consequence if Compromised |
| --- | --- | --- |
| Private signing key/KMS signing permission | Release job, signing service, HSM/KMS admins | Unauthorized image signing, hard to distinguish from legitimate signer |
| OIDC token minting privilege | CI job/protected workflow identity | Steal/impersonate release identity within token TTL |
| OCI registry repository | Push/pull/delete/retag roles | Mutable tags, signature/SBOM removal, pull availability |
| Trust roots/public key store | Security/platform policy admins | Swap trust anchor, allow invalid keys/certs |
| Signer identity policy | Release/security governance | Widen allowed signers or branch/repo scope |
| CI source/workflow definitions | Repo maintainers, compromised accounts | Build and sign artifacts from malicious source |
| Admission controller/config | Cluster administrators, policy service | Fail-open or skip verifying new Pods |
| Kubernetes deployment | Release bot, app team with patch access | Pod uses a different image digest than approved |
| Image SBOM/provenance/scan results | Scanner/artifact publisher | Falsify quality status despite valid signature |

### 9.3. Two Frequently Underestimated Attack Chains

**Chain A — signed but not authorized:** attacker builds an image, signs it themselves, and pushes it to a registry the organization can pull from. The verifier accepts **any valid certificate chain from a public CA/OIDC issuer** and a wildcard identity → signature PASSES. Consumer does not check allowed workflow/repository → unapproved image gets deployed. **Root cause** is not weak SHA-256, but an overly permissive trust policy.

**Chain B — authorized signer, malicious build:** an account with permissions to edit protected workflows/source is compromised, runs the trusted release CI, obtains a certificate matching the expected identity, and signs malicious D. The verifier PASSES both the signature and signer allowlist. If policy does not require source approval/provenance/scanning, the malicious image gets deployed. **Remediation** requires CI/SCM governance and independent release gates, not merely adding a second signature from the same principal.

### 9.4. Assessing Residual Risk After Controls

For each scenario, document **likelihood/impact or risk tier per organizational policy**, conditions, enforced controls, test evidence, residual risk/confidence, and action owner. For example, keyless signing via a protected branch reduces the risk of **long-lived private key storage** but does not eliminate **OIDC identity misuse**; registry ACLs limit tampering but do not prevent a trusted CI-built image from containing CVEs. Never assign `LOW` solely because it says "signed".

### 9.5. Do Not Treat Supply-Chain Trust as a Runtime Guarantee

An image that is signed, digest-matched, from the right publisher, and passes SBOM scans can still run a Pod with `privileged: true`, `hostPath: /`, over-privileged secrets, `hostNetwork`, and no seccomp or network policy. Conversely, strong Kubernetes hardening **does not replace** image publisher verification: an attacker can execute RCE code within app privileges. Layers must be governed independently and tied back via the workload's **actual imageID**.

## 10. Lab A — Distinguishing File Hash, Image Config ID, and OCI Digest

### 10.1. Lab Scope and Expected Outputs

This lab uses **an authorized public/lab image**, Docker, and registry inspection tools (`docker buildx imagetools`, `crane`, or `skopeo` if installed). **No push permissions, signature creation, or root credentials are required.** `alpine:3.21` is used strictly to practice syntax with **no promise the tag always points to the same digest**. If release policy requires an immutable target, first resolve the tag in a controlled environment and record digest/architecture.

**Learners must answer:**

- Which digest type does `docker image inspect .Id` return?
- Does `docker buildx imagetools inspect` return an index digest or a manifest digest? If an index, which platforms exist?
- Why can digests differ after copying/converting formats even though runtime behavior looks similar?
- If the checksum of `artifact.txt` changes, does that prove the OCI image changed?

### 10.2. Checking Tag and Image ID in Local Docker

```bash
# READ/LOCAL LAB; do not run against a production Docker daemon unless authorized.
IMAGE_TAG='docker.io/library/alpine:3.21'
docker pull "$IMAGE_TAG"

docker image inspect "$IMAGE_TAG" \
  --format 'LocalImageID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'

# RepoDigests if recorded by the engine; do not blindly assume index [0].
docker image inspect "$IMAGE_TAG" \
  --format '{{json .RepoDigests}}'
```

`.Id` is typically the **image config digest**, whereas `.RepoDigests` may hold one or more registry references of the form `repo@sha256:...` depending on engine/tag/manifest resolution. **Do not assume `.RepoDigests[0]` is the leaf manifest for the right platform** in multi-arch images; verify media type and manifest records with a registry tool. These commands may require privileged Docker socket access; CI should prefer `crane`/OCI registry APIs when only read access is needed, avoiding granting rootful Docker daemon access to PR jobs.

### 10.3. Inspecting OCI Index/Platform Descriptors with a Registry Tool

```bash
# Needs only READ access to registry; docker buildx plugin must be available.
docker buildx imagetools inspect "$IMAGE_TAG"

# Print raw JSON to view mediaType and manifests[].platform when an index exists.
docker buildx imagetools inspect --raw "$IMAGE_TAG" \
  | jq '{mediaType, schemaVersion, manifests:
         [(.manifests // [])[] | {digest, mediaType, platform}]}'
```

If the root JSON is a **single image manifest**, it has `config` and `layers` instead of `manifests`; the expression above will yield an empty `manifests` array, **which does not mean the image has no layers**. Choose the parser by `mediaType` and `schemaVersion`. A multi-arch index can also hold **non-platform descriptors** such as attestations or `unknown/unknown` entries depending on the builder; do not treat every descriptor in an index as a runnable `linux/amd64` image.

### 10.4. Comparing Config and Layers of a Specific Manifest

With `crane` installed and a **real leaf manifest digest**, you can read the registry manifest JSON:

```bash
# LEAF_REF must be verified from the inspect step, e.g., repo@sha256:<leaf-digest>.
crane manifest "$LEAF_REF" \
  | jq '{mediaType, config: {mediaType: .config.mediaType,
                            digest: .config.digest, size: .config.size},
         layers: [(.layers // [])[] | {digest, mediaType, size}]}'
```

`crane manifest` returns the **JSON bytes** of the leaf manifest for inspection; the SHA-256 digest of the manifest bytes themselves can be computed from an **unmodified serialization**, whereas re-rendering JSON via `jq` can alter bytes. **Do not compute a digest over `jq`-pretty-printed output and compare it to the registry manifest digest.** To verify the actual hash, fetch unmodified raw manifest bytes, confirm content-type/media type, and run `sha256sum` on the **exact bytes**; the registry client can supply the digest from headers or descriptors. Note that `layers[].digest` values are typically compressed blob digests, distinct from config `rootfs.diff_ids` of uncompressed layers.

### 10.5. Negative Test with Mutable Tags

In a **team-owned test registry**, you can build two distinct valid images D1/D2 and point the same tag `:candidate` sequentially to each. Never do this on public/prod registries. Record:

| Step | Lab Operation | Expected |
| --- | --- | --- |
| `A1` | Resolve `:candidate` initially → D1 | Yield digest D1 and media type/platform |
| `A2` | Rebuild and retag `:candidate` to D2 | Tag now points to D2; D1 is not modified |
| `A3` | Pull by `@sha256:D1` | Matches D1 or errors if D1 was deleted, **never silently fetches D2** |
| `A4` | Pull by `:candidate` after retag | May fetch D2, even though tag name is unchanged |
| `A5` | Verify signature of D1 if present | Signature of D1 does not automatically apply to D2 |

Assessment: **a tag conveys release convention, not content identity**. Registries can enable tag immutability to reduce repointing risks, yet **digest pinning + signer verification** remain necessary because an "immutable" tag still does not establish an authorized publisher when first created.

### 10.6. Lab A Result Worksheet

```yaml
# LAB WORKSHEET, not a JSON/OCI schema.
image_tag: docker.io/library/alpine:3.21
observed_at: NOT_RUN
registry_media_type: NOT_VERIFIED
index_digest: NOT_VERIFIED
platforms: []
chosen_platform: linux/amd64
platform_manifest_digest: NOT_VERIFIED
local_image_id: NOT_VERIFIED
config_digest: NOT_VERIFIED
layer_digest_sample: NOT_VERIFIED
layer_diffid_sample: NOT_VERIFIED
tag_mutability_test: NOT_RUN
expected_vs_observed_digests: NOT_CHECKED
conclusion: INCONCLUSIVE
```

All `NOT_VERIFIED` fields must be populated from **real tool/version outputs**. If registry access is unavailable or the image was deleted, do not fabricate `sha256:000...` values to "fill out the form"; document the lab blocker clearly.

## 11. Lab B — Digital Signatures Differ from Checksums Even on the Same File

### 11.1. Objective, Assumptions, and Safe Scope

The exercise below **requires no registry**, using only OpenSSL and synthetic text files to demonstrate three distinct outcomes:

1. Hashes change whenever file bytes change.
2. Signatures are rejected if the payload is modified or the public key does not match.
3. A valid signature under a test key **does not prove** the test key is a production publisher.

All files/keys generated in an **isolated lab directory** are strictly educational examples; **do not run in product source repos, do not share private keys, and do not apply these keys to release images**. Commands use Bash/Linux and OpenSSL with RSA support. Learners must manage lab cleanup per policy; this document does not execute commands automatically.

### 11.2. Generating an Ephemeral Keypair and Signing Test Data

```bash
# RUN ONLY IN A FRESH LAB DIRECTORY WITH NO SECRETS.
# Restricts permissions on shell-created files.
umask 077

printf 'invoice-api release candidate, benign lab only\n' > lab-payload.txt

# Test RSA key (private key UNENCRYPTED for demo simplicity).
# Protect local private keys; NEVER use in production.
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out lab-private.pem

openssl pkey -in lab-private.pem -pubout -out lab-public.pem

# Hash computed from payload bytes; requires no key.
sha256sum lab-payload.txt

# Signature requires private key. Example uses RSA with SHA-256.
openssl dgst -sha256 -sign lab-private.pem \
  -out lab-payload.sig lab-payload.txt

# Verify with corresponding public key.
openssl dgst -sha256 -verify lab-public.pem \
  -signature lab-payload.sig lab-payload.txt
```

Expect `Verified OK` with the exact payload and public key. However, **anyone** can generate another keypair and create their own signature; verification against that public key will also PASS. If the production trust store **does not contain/authorize this lab key**, the lab signature must be **DENIED** when evaluating publisher authority.

### 11.3. Negative Test: Modifying the File After Signing

```bash
# Modify only lab-payload.txt; back up sample first if needed.
printf 'invoice-api release candidate, now changed\n' > lab-payload.txt

# Old signature must fail because message bytes changed.
openssl dgst -sha256 -verify lab-public.pem \
  -signature lab-payload.sig lab-payload.txt
```

Expect `Verification failure` / non-zero exit code. If the tool still PASSES, check whether **file and key paths** actually point to the objects under test or if cached/mocked output is involved. **A signature only protects the payload it signed**; if you accidentally signed a different file than the one released, cryptography succeeds while subject selection fails.

### 11.4. Negative Test: Another Signer's Public Key

```bash
# Still strictly in lab: generate an INDEPENDENT keypair.
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out other-private.pem
openssl pkey -in other-private.pem -pubout -out other-public.pem

# With the original payload restored, verification with the other key must FAIL.
# If payload is not restored, it also FAILS, but fails to isolate the cause.
openssl dgst -sha256 -verify other-public.pem \
  -signature lab-payload.sig lab-payload.txt
```

To isolate **wrong key** from **modified payload**, restore the exact original bytes from the earlier step (e.g., `printf 'invoice-api release candidate, benign lab only\n' > lab-payload.txt`); re-testing with `lab-public.pem` must PASS and then `other-public.pem` must FAIL. **This is a cryptographic negative test**, without PKI/CA/trust-policy yet. Do not mistake `other-public.pem` for a real production trust root with authority.

### 11.5. Takeaway from the Test: "Right Key" Is Still Not Enough

Suppose a pipeline signs with `lab-private.pem` and then **bundles** `lab-public.pem` from the same untrusted CI job for the verifier. The verifier might report `Verified OK`, yet an attacker could do the exact same thing. To establish **trusted publisher**, ensure the **public key fingerprint/CA root** was pre-installed via a trusted channel, the signer is authorized for the repository/subject, and the release process was not compromised. Lab key/signature checks teach mechanics; they do not grant release authority.

### 11.6. Lab B Worksheet

| Test | Expected | Observed |
| --- | --- | --- |
| Hash original payload | Syntactically valid SHA-256 value | `NOT_RUN` |
| Original signature + correct public key | `PASS` | `NOT_RUN` |
| Original signature + modified payload | `FAIL` | `NOT_RUN` |
| Original signature + unrelated public key | `FAIL` | `NOT_RUN` |
| Is test key in production trust store? | **NO**, lacks authority | `NOT_VERIFIED` |
| May release trust test key? | **DENY** except explicit lab policy | `NOT_EVALUATED` |

## 12. Lab C — Verifying a Cosign Image with Exact Issuer and Identity

### 12.1. Prerequisites for Real Lab Results

This lab requires **an image in a team-owned/signable registry**, a real digest, a version-pinned Cosign binary, an **approved** signing key/certificate or OIDC identity, and **OCI referrers read** permissions on the verifier side. Two variants are possible:

- **Lab keypair:** `cosign generate-key-pair`, sign the lab image with `cosign.key`, verifier trusts the **public key fingerprint exchanged out-of-band**.
- **Keyless trusted CI:** sign the image from an authorized release workflow with OIDC and registry write, verify exact certificate identity/issuer. **Do not trigger signing on a production registry as a personal exercise.**

If OIDC or signature write permissions are unavailable, perform **verification-only** on a legitimately signed image using the publisher's published expected identity/supplied trust policy; do not attach bogus signatures. The `registry.example.com` and `sha256:REPLACE...` values below are **placeholders**, not directly runnable targets.

### 12.2. Preflight with Digest and Toolchain Version

```bash
# Scaffold only; replace variables with a REAL OCI digest from CI/registry.
cosign version

# Prefer read-only OCI registry inspect before sign/verify.
docker buildx imagetools inspect "$IMAGE_REF"

# Query signatures/attestations associated with D per Cosign/registry capabilities.
cosign tree "$IMAGE_REF"
```

`cosign tree` **lists**, it does not replace `cosign verify`. If Cosign finds no signatures, the image may be unsigned, registry/referrers may be unsupported, or auth/CLI compatibility may differ; do not immediately assume tampering. Check `cosign version`, registry support/permissions, and the signature format produced. If digest resolution yields the wrong media type or platform, revisit Lab A.

### 12.3. Signing with a Test Key and Verifying with a Trusted Public Key

In a lab registry with signing write permission:

```bash
# Only in a lab with a TEST private key and IMAGE_REF pointing to exact image digest.
cosign sign --key cosign.key "$IMAGE_REF"

# Verifier receives cosign.pub from an approved channel, NOT an unknown actor.
cosign verify --key cosign.pub "$IMAGE_REF"
```

For another image D2 distinct from D1, **D1's signature does not verify D2**; inspect the subject digest in output when present. A signature from a lab key verified against `cosign.pub` **may be valid**, yet production policy still **DENIES** it unless that key is listed in the trusted publisher allowlist. **Never upload/log production private keys into repos or CI logs.**

### 12.4. Verifying Keyless Identity from a Release Workflow

For an image keyless-signed by trusted CI, verify with exact issuer and subject:

```bash
# Checks a hypothetical policy-approved identity only.
cosign verify "$IMAGE_REF" \
  --certificate-identity='https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com'
```

If this fails, possible causes include **no keyless signature, wrong signer identity, issuer, trust root/log proof, network, registry support, or subject digest**. Do not strip identity flags to force a PASS; instead check evidence from release CI/issuer and verifier logs. For source branch policy, supplement with provenance/approvals verification, not solely the certificate subject string.

### 12.5. Negative Tests: Different Issuer or Workflow

```bash
# Expected DENY when actual signer identity is only release.yml@main.
cosign verify "$IMAGE_REF" \
  --certificate-identity='https://github.com/acme-lab/invoice-api/.github/workflows/debug.yml@refs/heads/feature' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com'

# Expected DENY when issuer differs from expected.
cosign verify "$IMAGE_REF" \
  --certificate-identity='https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://issuer.example.invalid'
```

**Experimental condition:** if the image also carries a signature from `debug.yml` (deliberately signed in the lab), verification against that identity may PASS. That does not invalidate the security policy—**policy must exclude debug identities** in production; tests must use **known fixtures/known signing identities**. Mark a negative test `PASS` only after confirming the expected signer set and verifying that the verifier actually checks issuer/subject.

### 12.6. Negative Tests: Different Image Digest and Different Repo Scope

In the **lab registry**, build D1 and D2 with different bytes, signing only D1. Verifying D2 with the same public key/identity must be rejected unless another valid signature exists for D2. With identical bytes D mirrored to a new repo, the digest may remain D; **repository-path publisher policy** can still reject the destination repo even if cryptographic verification passes depending on signature format. Separate:

```text
Case 1: D1 signed, D2 unsigned  -> cryptographic/subject mismatch -> DENY
Case 2: D signed in repo A; copied to repo B -> check signature discoverability
        + repository identity policy + signed payload claims
Case 3: D signed by authorized key but repo outside allowed scope
        -> signature may be valid; publisher policy must DENY
```

**Do not turn a mismatch test into signing both D1 and D2 and expecting D2 to fail.** If D2 also holds a valid signature from the expected signer, the verifier **can legitimately PASS**, and trust policy/quality gates evaluate separately. Repository/environment constraints sometimes live in the policy engine rather than being enforced by `cosign --key` across all versions/formats.

### 12.7. Lab Results Must Store Sufficient Evidence to Distinguish Failures

| Test ID | Expected | Mandatory Evidence |
| --- | --- | --- |
| `COS-01` | Signed D + expected signer/key → PASS | Image digest, Cosign version, verified subject/issuer/key fingerprint |
| `COS-02` | Unsigned D2 → DENY | D2 manifest, no valid signature, verifier exit/log |
| `COS-03` | Wrong expected OIDC identity → DENY | Actual certificate identity, fake policy identity, verifier reason |
| `COS-04` | Wrong issuer → DENY | Actual issuer, fake issuer, trusted root and log material |
| `COS-05` | Valid signature but unauthorized repo → policy DENY | Independent repo-scope policy evaluation |
| `COS-06` | Missing registry/signature → INCONCLUSIVE/DENY | Registry status, retry/timeout, no fail-open |
| `COS-07` | Signed D but SBOM/provenance belongs to E → quality gate DENY | Attestation subject mismatch and release gate evidence |

Never mark `PASS` simply because a command exits 0 if the target image/tag is not digest-pinned, identity regexes are wildcards, or the job still deploys upon check failure. Each test needs **expected, observed, exact D, signer/issuer, verifier version, trust-policy revision, timestamp, and owner**.

## 13. Lab D — Notation: Difference Between `ls`, Valid Signature, and Trust Policy

### 13.1. Prerequisites, Objectives, and Avoiding Production Impact

This lab targets a **team-owned test registry/namespace**, with Notation installed and a real image digest. Use a **test** X.509 certificate to learn trust stores; never import a test CA into production systems. Objective: **on the same image, `notation ls` may show a signature while `notation verify` must deny if policy does not permit the signer/trust root/identity**.

Before starting, learners must know:

- `IMAGE_REF=registry.example.com/security-lab/invoice-api@sha256:<real-digest>` is an **image pushed to the lab registry**, not a placeholder.
- Notation uses a lab-authorized test signing key or KMS plugin; **do not borrow production KMS signing permissions**.
- The lab verifier's trust store and trust policy **are configured separately** and must not overwrite production configs.
- Notation signatures use a **distinct scheme**, not a Cosign signature automatically understood by `notation verify`.

### 13.2. Sign/ls and the Limits of Listing

```bash
# ONLY FOR LAB REGISTRY with an already-pushed test image.
notation version
notation cert generate-test --default 'lab-image-publisher'
notation key ls
notation cert ls

# Sign with lab key; writes signature artifact to LAB registry.
notation sign "$IMAGE_REF"

# List signature artifacts for the subject digest.
notation ls "$IMAGE_REF"
```

`notation ls` returns signatures/OCI referrers **if present**, without checking root CA or trusted identities against policy. If no signature is visible, it may be unsigned, wrong subject digest, registry lacking referrer support, missing read permission, or incompatible client version; **do not jump to assuming** the image was tampered with. If multiple signatures appear, the consumer should check whether policy requires **at least one trusted signer** or a **specific signer set/threshold**, per tool/policy-engine capabilities; never accept "any signature exists" without checking who signed.

### 13.3. Policy with Narrow Registry Scope and Defined Signer Identity

Notary Project Trust Policy uses fields `version`, `trustPolicies`, `registryScopes`, `signatureVerification.level`, `trustStores`, and `trustedIdentities`. Example **JSON schema** for a **lab** `trustpolicy.json` file:

```json
{
  "version": "1.0",
  "trustPolicies": [
    {
      "name": "invoice-parser-lab",
      "registryScopes": [
        "registry.example.com/security-lab/invoice-api"
      ],
      "signatureVerification": {
        "level": "strict"
      },
      "trustStores": [
        "ca:lab-image-publisher"
      ],
      "trustedIdentities": [
        "x509.subject: C=US, O=Example-Lab, OU=Release, CN=InvoiceBuilder"
      ]
    }
  ]
}
```

**Note:** This is a **fixture**; a certificate generated by `notation cert generate-test` will have a different X.509 subject unless configured to match. For a positive test, the lab must **determine the actual signer identity** and configure a matching trusted policy. **Never switch to wildcard `"*"` just to get a PASS**; if wildcards appear in a quickstart, use them only in isolation and explicitly document it as an intentionally weak policy. Production uses root stores from approved channels and reviewed identity allowlists.

### 13.4. Verifying Under Imported Policy

```bash
# Local policy operations strictly in lab, before verifying.
notation policy import ./trustpolicy.json
notation policy show

# Crypto + chain + trusted identity per configured policy.
notation verify "$IMAGE_REF"
```

If `notation verify` reports **no applicable trust policy** or identity mismatch, **that is the expected DENY** when repository/subject/signer falls outside the rule. The learner's task is to explain **why** and request an appropriate trusted policy, not flip `signatureVerification.level` from `strict` to `skip` or widen `registryScopes` to the entire registry. Troubleshooting must check `notation version`, imported policy, root certificate, signer certificate, and image digest.

### 13.5. Negative Tests Without Creating Real Vulnerabilities

| Test ID | Lab Preparation | Expected | If Unexpectedly PASS |
| --- | --- | --- | --- |
| `NOT-01` | Sign image D with test key, trust policy matches cert subject | `notation verify D` PASS | N/A; save clear evidence |
| `NOT-02` | Signature on D exists, but policy trusts only a different subject | Verify DENY | Wildcard/trust policy rules misconfigured |
| `NOT-03` | Signature on D exists, but trust store lacks root issuer | Verify DENY | Tool has another trust root in policy or test picked wrong profile |
| `NOT-04` | Repo E outside `registryScopes` | Policy DENY / no applicable trust policy | Another fallback policy permits broadly |
| `NOT-05` | Image D2 unsigned while D1 signed | Verify D2 DENY | D2 also has valid signer or target mapping confused |
| `NOT-06` | `notation ls` sees signature from untrusted key | Listing may PASS; verify DENY | Confused listing/discovery with verification |
| `NOT-07` | Trust policy `skip`/audit (negative fixture) | Security policy review **DENY config** | Accepted tool running without enforcement |
| `NOT-08` | Registry referrers not mirrored | Signature discovery fails or verify DENY/INCONCLUSIVE | Do not call image content tampered if digest is still D |

There is no need to install a bogus CA in production to run negative tests. Use **isolated verifier configs and a lab registry**, two distinct test issuers/keys, and clear evidence for subject D. If a test was not actually run, report `NOT_RUN`; never fabricate outputs/screenshots as evidence.

### 13.6. `strict`, `permissive`, `audit`, `skip` Are Security Decisions

Notation trust policies offer multiple verification levels for different use cases. A learning environment may try `audit` to observe issues; **never treat audit-only as enforcement**. `skip` means **not enforcing strict verification** for the corresponding scope and is dangerous if applied broadly in production. If an exception is needed for a legacy repo/artifact, require an **approver, narrow scope, expiration date, accepted data types, and compensating controls**; never use global `*` and indefinite `skip`.

### 13.7. Lab D Worksheet

```yaml
# Lab worksheet, not a Notation trustpolicy.
tool: notation
tool_version: NOT_VERIFIED
registry: registry.example.com
repository: security-lab/invoice-api
image_manifest_digest: NOT_VERIFIED
platform: linux/amd64
signed_by: LAB_TEST_CERT_ONLY
test_trust_store_name: lab-image-publisher
observed_certificate_subject: NOT_VERIFIED
registry_scope_match: NOT_TESTED
trust_policy_level: strict
signature_discovered: NOT_TESTED
signature_cryptographically_valid: NOT_TESTED
publisher_identity_allowed: NOT_TESTED
negative_subject_mismatch: NOT_RUN
negative_root_mismatch: NOT_RUN
negative_repo_scope: NOT_RUN
decision: INCONCLUSIVE
```

Never treat this worksheet as production evidence; self-signed lab keys/certificates **must never be implicitly trusted outside the lab**. A `notation verify PASS` result is valid only when policy is sound and verification actually ran against real artifact D.

## 14. CI/CD Release Gate: Enforcing **Identity + Subject + Policy**

### 14.1. Separating Producer Signing from Consumer Verification

A release pipeline may contain build, sign, and push steps. Yet the **deployment decision** requires an **independent verifier** reading signatures/attestations and **policy from a governed source**, rather than simply trusting a `SIGNED=true` status reported by the release job itself. The principle of **separation of duties** reduces the risk that a compromised job both produces an artifact and approves it.

```mermaid
sequenceDiagram
    participant SRC as Protected repo/ref
    participant CI as Trusted builder/signing job
    participant REG as Registry
    participant PV as Independent policy verifier
    participant K8S as Cluster admission
    SRC->>CI: Approved commit/ref
    CI->>CI: Build, scan, SBOM and tests
    CI->>REG: Push image D
    CI->>REG: Sign/attest D with authorized identity
    PV->>REG: Resolve and fetch D + signatures/evidence
    PV->>PV: Check crypto, issuer/key, repo, source, scan, policy
    PV-->>K8S: Auditable ALLOW(D) or DENY(D)
    K8S->>K8S: Deploy only approved digest/platform
```

### 14.2. Machine-Readable Policy Contract (Vendor-Agnostic)

```yaml
# Design example, NOT Kyverno/Gatekeeper/OPA policy YAML.
policy_id: image-publisher-prod-v1
subject:
  repository: registry.example.com/finance/invoice-api
  require_digest_pin: true
  allow_mutable_tag_without_digest: false
  require_manifest_platform_mapping: true
signature:
  required: true
  accepted_schemes:
    - cosign-keyless
  trust_root: COMPANY_APPROVED_SIGSTORE_ROOT_SET
  expected_oidc_issuer: https://token.actions.githubusercontent.com
  expected_certificate_identity: https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main
  require_transparency_evidence: true
provenance:
  required: true
  allowed_builder_identity: APPROVED_RELEASE_BUILDER
  source_repository: https://github.com/acme-lab/invoice-api
  protected_ref: refs/heads/main
quality:
  require_sbom_same_subject: true
  require_scan_result_same_subject: true
  scanner_db_freshness_policy: ORG_DEFINED
failure_behavior:
  signature_missing: DENY
  untrusted_signer: DENY
  subject_mismatch: DENY
  registry_timeout: INCONCLUSIVE_DENY
  provenance_incomplete: DENY_OR_MANUAL_REVIEW
  policy_invalid: DENY
```

This profile expresses **business requirements**—do not apply it directly with `kubectl` or claim it is a Kyverno/OPA schema. Real policy engines differ in CRD/expression structures; follow your infrastructure's tool version documentation. `ORG_DEFINED` cannot default to PASS; replace it with approved thresholds, DB source, and owner.

### 14.3. Fail-Closed Thresholds and Clear Error Classification

| Verification Outcome | Severity / Status | CI/Admission Action |
| --- | --- | --- |
| Policy-required signature not found | `UNSIGNED_OR_MISSING_EVIDENCE` | **DENY**/block promotion, investigate discovery |
| Signature bytes/signed payload invalid | `CRYPTO_INVALID` | **DENY** and investigate tampering/incompatible scheme |
| Crypto PASS but public key/cert not in trust root | `UNTRUSTED_ROOT` | **DENY**, never auto-import key from image publisher |
| Root PASS but OIDC subject/issuer wrong | `UNAUTHORIZED_SIGNER` | **DENY**, audit workflow/release actors |
| Signer valid but image digest mismatches payload/subject | `SUBJECT_MISMATCH` | **DENY**, never transfer signature from D1 to D2 |
| Signer and subject match but provenance/scan missing | `QUALITY_EVIDENCE_MISSING` | **DENY/HOLD** per release policy, never treat signer as quality proof |
| Network/registry/log/root fetch unavailable | `VERIFICATION_INCONCLUSIVE` | **Fail closed** per security-tier; bounded retries and telemetry |
| All required checks match D/platform | `APPROVED_FOR_DEPLOY` | Deploy/reference approved digest, monitor runtime |

An emergency service exception may bypass certain gates **only via a process with a risk approver and expiry**, and must be **recorded and narrowly scoped**. Never add `|| true` after `cosign verify` or `notation verify` in release CI just to avoid a red build. CI should persist **verification stdout/stderr/exit, root/policy version, image digest, and timestamp** in an access-controlled artifact store.

### 14.4. Pseudocode for an Independent Policy Gate

```text
function decide(image_input, intended_environment, policy):
    target = resolve_to_oci_digest(image_input)
    if target.failed: return DENY("unresolvable target")
    if not expected_repo_and_platform(target, policy):
        return DENY("unexpected image/repository/platform")

    evidence = fetch_signatures_and_attestations(target.digest)
    if evidence.unavailable: return DENY("missing/unavailable evidence")

    trusted_signature = verify_signature_and_subject(
        target.digest, evidence, policy.trusted_roots,
        policy.signer_allowlist, policy.time_revocation_requirements)
    if not trusted_signature: return DENY("untrusted publisher")

    if not verify_provenance_subject_and_source(evidence, target, policy):
        return DENY("build provenance policy failed")
    if not verify_sbom_scan_approval_for_same_digest(evidence, target, policy):
        return DENY("quality evidence incomplete")

    record_decision_with_digest_policy_revision_and_signer()
    return APPROVE_EXACT_DIGEST(target.digest)
```

**This is not runnable code or a plugin implementation.** Production code must use **typed schemas/versioned policies**, never treating missing JSON fields as success; it must also handle index vs. leaf digests, registry repository renames/mirrors, signature formats, and scheme-specific anti-replay. Unit test with known signer/subject/branch inputs and explicit outputs.

### 14.5. Preventing Untrusted PRs from Signing via OIDC

In GitHub Actions, a job requesting an OIDC token commonly uses `id-token: write`. Never grant this permission **or production registry signing/push authority** to untrusted fork PR jobs; GitHub/CI permission semantics and protected environments must be explicitly evaluated. Only trusted release jobs on protected refs sign artifact D after passing gates, and consumers **verify exact expected certificate identity**. A PR able to modify `release.yml` or reusable workflows could affect signer identity/inputs; branch protections and approvals must be genuinely enforced.

### 14.6. Registry/Verification Caches Must Not Mask Signer Revocation

To reduce latency, a policy engine may cache verification results keyed by **digest + policy revision + trust root version + evidence timestamp/validity**. Caching by **tag alone** or failing to invalidate on signer revocation can keep returning `ALLOW` too long. Implement cache TTLs, change-event invalidation, and time-bounded offline modes; if fresh root/revocation/evidence cannot be verified in high-risk contexts, **block or escalate explicitly** instead of silently serving cached PASS indefinitely.

### 14.7. Do Not Alter the Signed Subject During Promotion Without Handling Binding

If release CI signs D in registry A, and promotion to registry B changes manifest bytes (D2) or rebuilds the image, **D2 is a new artifact**, requiring verification/signing under the approved chain. Never store a `D_APPROVED` decision for an arbitrary `:prod` tag. Even if the digest stays unchanged while repo scope changes, **repository trust policy allowance** must still be re-evaluated. Never generate self-asserted `PROD_APPROVED=true` metadata from the same job that has permission to mutate both image and policy.

## 15. Kubernetes: From Verification Result to Running Image

### 15.1. Kubernetes Does Not Verify All OCI Signatures by Default

Kubernetes uses image references in PodSpec and container runtime/CRI to resolve/pull images. **Kubelet/content-addressed OCI verification is not publisher trust policy.** Image signature verification normally comes from an **admission webhook/policy controller**, registry proxy/cluster security layer, or integrated release gate (such as Sigstore Policy Controller or Kyverno `verifyImages` depending on version/config). **Pod Security Admission/PSS** governs certain Pod security configurations; it **does not read Cosign/Notation signatures** and does not ensure signing by the right workflow.

A cluster may run multiple admission controllers; know **which controller enforces signatures**, its policy version, trusted roots, namespace opt-in/out, webhook `failurePolicy`, and how it resolves image digests. Not seeing a Pod rejected does not prove the policy works: the test image may be out of scope or the webhook configured **audit-only/fail-open**.

### 15.2. Deployment Sample Showing Pinning/Verification Scope

```yaml
# Reference configuration example; DO NOT APPLY because digest is not yet replaced.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/finance/invoice-api@sha256:REPLACE_WITH_VALID_64_HEX_MANIFEST_DIGEST
          imagePullPolicy: Always
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
```

**Points to note:**

- The placeholder digest **is syntactically invalid**; substitute the real digest returned by registry/CI and approved by the verifier. A multi-arch index digest has its platform selected by runtime; policy must ensure the leaf manifest/platform was built/scanned/allowed as intended.
- `imagePullPolicy: Always` **does not verify signatures or expected OIDC issuers**. It only governs how kubelet checks/pulls images; already-running Pods do not automatically swap when a tag changes.
- Non-root/seccomp/caps/read-only filesystem fields are **defense in depth**—they prove neither image publisher nor absence of CVEs.
- `readOnlyRootFilesystem` requires volumes for app write paths; this manifest omits Service, readiness probes, app file permissions, or writable volumes. **Do not apply as-is to production.**
- A self-placed annotation `cosignVerified: "true"` in PodSpec **is not evidence**, because any principal with Deployment patch access can write it. Verification decisions must come from a **trusted policy service** with audit logging.

### 15.3. Reading Spec Image and Actual `imageID` Without Touching Secrets

In an **authorized lab namespace**, use read-only metadata queries:

```bash
# Read image reference in Deployment template (deployment intent).
kubectl -n security-lab get deployment invoice-api \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'

# Read Pod runtime status: imageID reported by CRI/runtime, not tag.
kubectl -n security-lab get pods -l app=invoice-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'

# If init containers exist, inspect their imageIDs separately.
kubectl -n security-lab get pods -l app=invoice-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.initContainerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
```

`status.containerStatuses[].imageID` may have prefixes/formats varying by CRI/container runtime and is not guaranteed to match the registry's manifest digest string directly; **normalize/correlate against registry evidence** before comparing. A Pod that has not started yet may lack an `imageID`, meaning **insufficient evidence**, not trusted. Check **main containers, init containers, sidecars, and ephemeral containers** where present/required by policy, because a Pod with a verified app image could still contain an unverified sidecar.

### 15.4. Two Independent Controls: Publisher Verification and Runtime Privilege Limits

| Control | Risk Detected/Reduced | Insufficient To |
| --- | --- | --- |
| **Signer/issuer trust policy** | Image D came from an authorized release identity | Stop a runtime RCE inside signed code |
| **Digest pinning** | Prevents mutable tags from silently selecting different bytes | Prove who signed or that code is clean |
| **Pod Security Restricted/privilege constraints** | Reduces privileges/host exposure | Prove the image was signed by release CI |
| **NetworkPolicy/RBAC** | Reduces lateral movement/API misuse post-compromise | Eliminate CVEs or verify supply chain |
| **SBOM/Trivy/Grype** | Visibility into packages and advisories | Confirm OIDC signer/cert chain if unverified |
| **Runtime monitor/audit** | Detects behavior/drift and supports investigation | Guarantee no incidents or that all images were verified |

### 15.5. Admission May Not Protect Already-Existing Pods

Suppose a new trust policy takes effect today to **DENY a compromised key**. Pods created before the policy was enforced may **keep running the previously allowed image**; admission controls requests passing through the admission path, not runtime re-verification/restarts of all existing Pods. You need an **imageID inventory scan**, compared against the new policy, to identify affected Pods and perform controlled rollback/rollout/isolation. Do not mass-delete stateful Pods without assessing consistency and availability.

### 15.6. Failure Policy and Verifier Availability

If the admission webhook cannot reach registry/referrers, CA roots, transparency evidence, or policy backend, **fail-open** risks running untrusted Pods, whereas fail-closed can impact availability during outages. Design around **verifier SLOs, registry/mirror availability, trusted offline bundles/caches with TTL and revocation awareness, and rollback runbooks**. For production/critical services, a risk owner must approve the failure mode: **never silently turn network errors into `PASS`**.

### 15.7. Testing Admission with Prepared Images, Not Unknown Registries

In a lab cluster, prepare at least **D1 signed by trusted publisher, D2 unsigned, and D3 signed by unauthorized publisher**. Deploy Pods/Deployments using these digests **inside an enforced namespace**. Expect admission to allow D1 and reject D2/D3 (barring documented exceptions); inspect **admission events/audit logs and Pod status**. Never deploy a Pod with an actual CVE exploit or privileged/host mounts to "prove an image is untrusted"; benign images with differing signatures/trust policies suffice.

## 16. Multi-Platform Images, Mirrors, Scans, and Signer Policy: Layered Verification Exercises

### 16.1. Index Digest, Leaf Manifests, and Signing Policy All Matter

In a multi-architecture image, an index digest `IDX` points to `MAN_AMD64` and `MAN_ARM64`. **The signature subject may be IDX or each leaf manifest** depending on producer/policy. If IDX is signed, changing any leaf descriptor changes the index bytes/digest, yet consumers must still verify **leaf contents and platform-specific scan coverage**. If each leaf is signed, bind cluster leaf selection back to the index and ensure full evidence for every target platform.

```text
repo@sha256:INDEX_DIGEST
  linux/amd64 -> sha256:AMD64_LEAF_DIGEST -> SBOM and scan amd64
  linux/arm64 -> sha256:ARM64_LEAF_DIGEST -> SBOM and scan arm64

Signing mode A: sign INDEX_DIGEST (and link platform inventory/scans)
Signing mode B: sign each LEAF_DIGEST (and verify selection policy)

No assumption that sign(A) automatically signs every unrelated leaf image
or that amd64 vulnerabilities prove arm64 vulnerabilities are absent.
```

These are **placeholder labels**. An index JSON may contain artifact descriptors that do not correspond to runnable platforms (such as builder attestations), so do not parse every entry as a platform leaf. Check `mediaType`, `platform.os`, `architecture`, variant, and `digest` before evaluating.

### 16.2. Recommended Test Flow for Two Architectures

| Step | Input | Required Verification |
| --- | --- | --- |
| `PLAT-01` | OCI index digest IDX | Registry returns valid index/mediaType and platform descriptors |
| `PLAT-02` | amd64 manifest digest A | Signature subject/publisher policy covers A or index policy links A |
| `PLAT-03` | arm64 manifest digest B | Signature and scan evidence correspond to B; do not substitute A |
| `PLAT-04` | SBOM for A/B | Native/distro package differences recorded, not blindly merged |
| `PLAT-05` | Kubernetes nodes amd64/arm64 | Pod imageIDs map accurately to manifest D/platform |
| `PLAT-06` | Retag index IDX or rebuild B into B2 | Policy rejects old image/payload under new tag if digest changed |
| `PLAT-07` | Alternate mirror registry | Signature/SBOM referrers discovered and re-verified for subject/repo scope |

### 16.3. Why Scanner PASS Cannot Replace Signature Verification

An image D might be scanned by Trivy/Grype with zero findings in the DB at that moment, yet an attacker signed/published D using an unauthorized identity. Conversely, an image signed by trusted CI may contain a newly disclosed HIGH CVE published after signing. Hence a **security gate** requires two distinct conditions:

```text
Publisher condition:
  Signature valid AND trusted signer/issuer AND exact subject/repository scope

Quality condition:
  SBOM/provenance/scan results for same subject D satisfy current policy

Deployment condition:
  Actual Pod platform/manifest corresponds to approved subject D
```

**Never use `APPROVED=true` in an unsigned JSON file** as proof a quality gate passed. The policy engine must ingest artifacts from trusted sources, parse schema/version, and verify exact subject; if a scan lacks its DB, conclude `INCONCLUSIVE`, not zero findings.

### 16.4. Auditing Risks During OCI Mirror/Copy

A promotion process might **pull/save/load/push** or use `skopeo copy`/`crane copy`/`oras copy`. Tools/versions/flags can alter media types, compression, manifest bytes, or omit signatures/referrers; check **diff evidence** rather than relying solely on copy exit code 0. Checklist:

- Which **object** are source/destination digests (index, platform manifest, config)?
- Did the tool preserve media type, compressed layer bytes, and manifest serialization?
- Were Cosign/Notation referrers and SBOM/provenance migrated/discoverable?
- Does the signature still match repository claims/trust scopes at the destination?
- If D2 differs from D1, is there **approved transformation provenance** and authorized re-signing?
- Have consumer/kubelet resolved destination D2 and quality scans targeted exact D2?
- Do source/destination registries have matching audit permissions, garbage collection, and revocation policies?

### 16.5. Checking Registry Referrers Is Not Running a Production Scan

In an authorized environment, `cosign tree "$IMAGE_REF"` or `notation ls "$IMAGE_REF"` is **read-only metadata discovery**. Learners do not need to push/sign production artifacts or use elevated credentials to practice verification; use a test registry. Do not enable wildcard signer trust to work around missing referrers in a mirror. If a registry lacks a policy-required feature, the decision is **HOLD/INCONCLUSIVE**, not "skip verify" and proceed with production rollout.

### 16.6. Retaining Sufficient Evidence for Rollback and Forensics

Store **source/target registry, index/leaf digests, tool versions, signer identities, certificate chains/root references, source commit, CI build run, SBOM/scan subject, policy revision, and deployment intervals**. If an image has been deleted from the registry, a digest string alone cannot restore the bytes; maintain **retention/backups** per legal and incident needs. An older signed release must still be re-evaluated for vulnerabilities against new advisories.

## 17. Incident Response: Unauthorizedly Signed Images or Lost Trust Roots

### 17.1. Why a "Valid Signature" Can Also Be an Incident Indicator

A system might detect a new image signed by the **right release key/identity**, yet with **no corresponding CI run/approval**, released outside a maintenance window, or from an unfamiliar ref. That can indicate **key compromise, CI account misuse, credential leak, or policy error**, even though the verifier returns cryptographic PASS. Always **verify the origin of the signing event** instead of dismissing it because key/certificate matched.

| Indicator | Hypothesis to Investigate | What Must NOT Be Assumed Immediately |
| --- | --- | --- |
| New signature from release identity without approved CI run | CI bypass, key misuse, audit visibility gap | That crypto-valid equals legitimate release |
| Image D1 had tag moved to D2 | Registry retag/promotion or unauthorized actor | That D1's bytes were altered |
| Signature not discoverable | Registry GC, auth/read failure, CLI version, or tampering | That the image definitely contains malware |
| Key reported compromised | Unauthorized signatures may exist from that key | That every old image was definitely exploited |
| OIDC workflow identity changed after CI refactor | Legitimate CI change or signer impersonation | Just add wildcard regex to make it PASS |
| Trust root rotation not picked up by client | Stale client/distribution failure or attack | Disable cert chain verification as a fix |
| Pod still runs old imageID after key revocation | Admission does not re-evaluate old Pods | That the new policy automatically isolated workloads |

### 17.2. Phased Playbook

| Phase | Action | Required Evidence |
| --- | --- | --- |
| **1. Detection** | Receive alert from signing transparency log, registry audit, CI/SCM audit, verify policy failure | Timestamp, image digests, signer cert/key ID, event references |
| **2. Scoping** | Identify affected images/indexes/platforms, repositories, deployments, and workloads | Registry manifest + signatures, SBOM/provenance, Pod imageIDs |
| **3. Evidence preservation** | Securely preserve images/manifests/signatures/bundles, CI logs, OIDC issuer/cert details, policy versions | Tamper-evident evidence store and access logs |
| **4. Containment** | Restrict signing/push/retag privileges, revoke compromised identities/keys, block suspect digests via admission | KMS/IAM/registry audit, updated trust/policy revision |
| **5. Root-cause triage** | Key compromise vs. CI source compromise vs. policy bypass vs. benign registry mirror issue | SCM approvals, CI run inputs, root distribution, repo owner |
| **6. Remediation** | Rotate signing keys/trusted roots, rebuild/re-sign from trusted pipeline, verify independent gate | New signer identity, provenance, scan/SBOM, approved digest |
| **7. Runtime recovery** | Plan rollout/isolation of affected Pods, check stateful services and secrets | Actual imageID, health/readiness, availability/IR decision |
| **8. Post-incident** | Monitor unauthorized signing events; update CI permissions/branch protection/fail-closed policy | Control owners, tests, remediation deadlines |

**Do not destroy evidence before collecting it** by running `cosign clean`/GC on suspect signatures; investigations need to know who signed which subject, when, and under what policy state. However, if an actor is actively using an unauthorized key to publish, containment/revocation may need to run immediately alongside forensic preservation per IR approval.

### 17.3. Key Compromise: Revoking/Rotating and Assessing All Related Signatures

When a long-lived private signing key is exposed:

1. **Stop further use:** revoke/disable KMS key grants, update CI permissions, restrict registry push/sign operations.
2. **Determine from suspected time** and collect signing events/digests produced by the key, cross-referencing CI run/approval records.
3. **Manage trust root:** if policy trusted the compromised key, distribute a **new trusted key/CA** via an authenticated channel and revoke the old key per policy; support valid historical signatures only with timestamp evidence and governed exceptions.
4. **Rebuild/re-sign** impacted images from trusted source/builder if contents are no longer trusted; do not simply add a new signature onto a suspect digest without investigating.
5. **Kubernetes:** identify Pods running affected digests and plan isolation/rollout by business impact; verify imageIDs and registry policy after transition.

A historical signature created prior to compromise may remain crypto-valid, yet the decision to keep running the image must rest on **timeline/evidence, business risk, and revocation policy**. Do not wipe out an entire fleet solely because a previously trusted key was revoked without evaluating availability impact, nor treat historical validity as a reason to skip investigation.

### 17.4. Keyless CI Compromise: Rotating a Key Is Not Enough

With keyless signing, the private key may be ephemeral; the core issue may be a **workflow/SCM account authorized to mint OIDC tokens and publish signatures**. You must:

- Disable/suspend compromised workflows or credentials; revoke repo/registry permissions and check branch protection/approvals.
- Investigate source commits, workflow definitions, reusable actions, runner integrity, dependency sources, and CI logs.
- Inspect certificates/OIDC identities/timestamps of suspect signatures and monitor anomalous events.
- Rebuild on a **trusted runner** from reviewed source, pinned lockfiles and base digests, scan, and sign with an authorized release identity.
- Audit trusted publisher policies so PR/fork/debug workflows cannot sign production; eliminate identity regex wildcards.

**Rotating a local keypair does not fix** a compromised CI workflow that can still obtain fresh short-lived certificates. You must remediate the **identity issuance path and release permissions**.

### 17.5. Trust-Root Compromise or Broken Distribution

If the CA root/trusted key distribution is suspected, scope can extend beyond one repository. Identify **which roots are installed in which verifiers**, policy versions, certificates/signatures validated by that root, how clients update trust metadata (e.g., TUF), and rollback/freeze protections. Never pull a new root from a file **supplied by the suspected compromised party** while skipping root-rotation validation. You may need to temporarily **hold deployments** or rely on organization-approved trusted offline evidence with an audit expiry—never switch the entire system to verify-skip.

### 17.6. Registry Compromise: Same Digest Does Not Guarantee Complete Release Data

A registry actor can retag, delete/withhold signature referrers, alter repository ACLs, or cause pull/signature discovery failures. If consumers **pin D and verify bytes**, bytes cannot be altered for the same digest (under hash assumptions), yet deployments can suffer **DoS** and verification evidence can be lost. If the registry serves D2 under the same tag, digest pinning detects/stops the mismatch; investigate **D2's origin** and retag permissions. If source image D was never trusted, keeping the digest intact does not make it safe.

### 17.7. Sample Incident Record Containing No Signing Secrets

```yaml
# INCIDENT WORKSHEET, not a Sigstore/Notation schema.
incident_id: IMAGE-TRUST-DEMO-001
trigger: UNEXPECTED_SIGNATURE_EVENT
image_repository: registry.example.com/finance/invoice-api
image_subject_digest: NOT_VERIFIED
platforms: []
signature_scheme: NOT_VERIFIED
signer_identity: NOT_VERIFIED
oidc_issuer_or_key_id: NOT_VERIFIED
trust_policy_revision: NOT_VERIFIED
signature_crypto_valid: NOT_TESTED
publisher_authorized_at_signing_time: UNKNOWN
release_ci_run: NOT_CORRELATED
provenance_subject_match: NOT_VERIFIED
registry_mutations: NOT_REVIEWED
pod_imageids: NOT_COLLECTED
signing_key_or_oidc_status: UNDER_INVESTIGATION
containment: NOT_DECIDED
data_or_secret_exposure: UNKNOWN
incident_commander: NOT_ASSIGNED
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
decision: INCONCLUSIVE
```

Never record raw private keys, OIDC tokens, registry passwords, full Kubernetes Secrets, or customer data in tickets. `UNKNOWN` is distinct from `NO_INCIDENT_CONFIRMED`. When the security team concludes a valid signature is an **unauthorized publication**, link it to the **release decision and runtime workloads** running that image, not just a deleted log entry.

### 17.8. Post-Incident Code and Infrastructure Security Still Matter

An unauthorizedly signed image may contain hardcoded secrets or malware, requiring SCA/SBOM/binary analysis, source review, runtime telemetry, and data integrity checks. If a publishing account was compromised, the actor may hold separate registry and CI/SCM privileges; **rotating the signing key alone** does not revoke other credentials. Evaluate blast radius across build runners, cloud IAM, package registries, Kubernetes service accounts, logs, and artifact storage.

## 18. Capstone Exercise: Allow or Deny `invoice-api`?

### 18.1. Hypothetical Platform Team Scenario

A team releases `registry.example.com/finance/invoice-api:1.4.2`. CI built a multi-arch image, ran Trivy/Grype scans, generated an SBOM, and signed using Cosign keyless from the release workflow. Before deploying to Kubernetes, the security team spots several **image, signature, or signer mismatches**. All digests, names, and findings below are **simulated**, not real scan/test outputs.

| ID | Hypothetical Event | Question to Answer |
| --- | --- | --- |
| `CASE-1` | `:1.4.2` previously pointed to D1, later pointed to D2 | Are we deploying the exact immutable release digest? |
| `CASE-2` | D1 was signed with a self-generated lab key | Does policy grant the lab key production authority? |
| `CASE-3` | D1 has a cert from repo `acme-lab/invoice-api`, but workflow is `preview.yml` | Are OIDC issuer and workflow identity on the allowlist? |
| `CASE-4` | D1 has a valid signature from `release.yml@main` | Do source/provenance/scan/approval share the exact subject D1? |
| `CASE-5` | Index D_IDX signed, SBOM scanned only amd64 | Has arm64 been assessed for its own packages/platform? |
| `CASE-6` | Registry mirror preserves manifest digest but drops referrers | Can verification at destination registry retrieve signature/evidence? |
| `CASE-7` | D1 signed/approved but Pod status still shows imageID D0 | Is the workload actually running the approved image? |
| `CASE-8` | Production signing key suspected compromised post-release | Is the key/cert still trusted by the organization for new/old runtime? |
| `CASE-9` | Trivy reports a new CVE after D1 was signed | Does a signature make new findings irrelevant? |
| `CASE-10` | Policy controller loses registry access | Does admission fail closed or flip to a false `ALLOW` on timeout? |

**Learner goal:** decide `ALLOW`, `DENY`, or `INCONCLUSIVE` for each case using **cryptographic evidence + publisher identity + subject digest + release context**, not merely signature presence.

### 18.2. Establishing the Verification Contract for the Case Study

```yaml
# Lesson contract template, not an executable CRD/admission policy.
case_id: IMAGE-TRUST-INVOICE-001
service: invoice-api
repository: registry.example.com/finance/invoice-api
source_repo: https://github.com/acme-lab/invoice-api
allowed_release_ref: refs/heads/main
allowed_workflow_identity: https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main
allowed_oidc_issuer: https://token.actions.githubusercontent.com
allowed_image_subject: REPLACE_WITH_ACTUAL_OCI_DIGEST
multi_platform:
  - linux/amd64
  - linux/arm64
require:
  - immutable_digest
  - valid_signature_and_subject
  - trusted_fulcio_rekor_root_material_according_to_scheme
  - exact_publisher_identity
  - signed_provenance_for_same_subject
  - sbom_and_vulnerability_gates_for_required_platforms
  - signed_release_approval_if_policy_requires
  - runtime_pod_digest_mapping
error_behavior: DENY_OR_MANUAL_REVIEW_IF_INCONCLUSIVE
evidence: NOT_COLLECTED
```

`REPLACE_WITH...` strings and names are placeholders; real repos/issuers require exact approval by the policy owner. Each release may have **one or more allowed signers**, scoped per environment; a wildcard issuer or `accept any signature` policy is insufficient.

### 18.3. Step 1 — Collect OCI Identity from Registry First

For an **authorized lab image**:

```bash
# IMAGE_TAG supplied by the team; do not pass private login tokens via argv.
docker buildx imagetools inspect "$IMAGE_TAG"

# If the image is an index, inspect the platform leaves list.
docker buildx imagetools inspect --raw "$IMAGE_TAG" \
  | jq '{mediaType, manifests:
       [(.manifests // [])[] | {digest, platform, mediaType}]}'
```

Required evidence: root media type, resolved digest D/index, platform descriptors, registry repository. If `IMAGE_TAG` does not exist or access is denied, report `INCONCLUSIVE`—do not fabricate a digest. **Record a snapshot of the tag resolution at check time**, because the tag can move afterward.

### 18.4. Step 2 — Verify Signature and Issuer/Identity

```bash
# Use EXACT expected identity and OIDC issuer for the signed lab image.
cosign verify "$IMAGE_REF" \
  --certificate-identity='https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com'

# Discovery to cross-check attached artifacts; DOES NOT replace verify.
cosign tree "$IMAGE_REF"
```

If the repo uses Notation rather than Cosign, verify Notation with trust store/cert identity + `notation verify "$IMAGE_REF"`; **do not arbitrarily swap outputs for Cosign policy**. If the tool cannot find signature referrers after mirroring, investigate discovery/mirror/protocol and block promotion if policy requires.

### 18.5. Step 3 — Verify Provenance/Scan/SBOM for the Exact Subject

Even when `cosign verify` PASSES, verify **attestation/trusted build source/scan**:

- **Build provenance** attestation has an approved predicate type/schema, valid builder/source/ref, and subject digest matching D/index/leaf scope.
- **SBOM** describes the exact final image and each needed platform; verify PURL/CPE/distro origins and package coverage.
- Vulnerability reports include scanner/DB timestamp and exact D/platform—do not substitute source-code scans for final-image scans.
- Release approval has an authorized actor/workflow, **not just an annotation** declared by the pusher.
- If a signed attestation targets **D0 different from D1**, policy must DENY or require reissuing for D1; do not manually edit JSON subjects and sign from an untrusted job.

`cosign verify-attestation` syntax and predicate type flags vary by Cosign version; in practice, consult **`cosign verify-attestation --help` for the pinned version** and inspect the matching policy structure, rather than relying on unverified `curl` or `jq` output.

### 18.6. Step 4 — Correlate Running Kubernetes Pods

```bash
# Read-only status inside security-lab; do not dump ServiceAccount tokens.
kubectl -n security-lab get pods -l app=invoice-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
```

Compare normalized `imageID` against the approved registry manifest/platform. If Pods still run **D0** while CI approved **D1**, conclude **`RELEASE_APPROVED_BUT_NOT_DEPLOYED`** rather than marking the deployment compliant. If a node platform is arm64 while only amd64 was scanned, record a **coverage gap** and require completion before production rollout.

### 18.7. Step 5 — Decide with Evidence and Remaining Risk

| Case | Sample Decision | Rationale |
| --- | --- | --- |
| Tag D2 differs from approved digest D1 | **DENY D2** unless D2 is separately approved | Tags can move; pin exact subject |
| D1 signed by lab test key | **DENY production** | Crypto-valid does not mean trusted key |
| CI preview signer matches issuer but wrong workflow | **DENY production** | Signer identity outside allowlist |
| Release identity D1 valid but provenance/scan unchecked | **INCONCLUSIVE/HOLD** | Publisher trust does not prove release quality |
| Signed index, arm64 lacks scan evidence | **HOLD arm64** or deny per policy | Platform-specific coverage missing |
| Mirror dropped signature referrer | **DENY/INCONCLUSIVE** | Cannot verify source trust at destination |
| D1 approved but Pods still on D0 | **NOT DEPLOYED VERIFIED** | Actual runtime content differs |
| Severe key compromise | **IR/REVIEW** and possibly quarantine | Verification history/trust policy must be re-evaluated |
| New CVE on already-signed D1 | **Re-triage/patch policy**, signature may stay valid | Signature does not make CVEs disappear |
| Verifier timeout | **Fail closed** per policy, retry/audit | Never treat timeout as PASS |

### 18.8. Gherkin: Acceptance Tests for the Case Study

```gherkin
Feature: Trustworthy OCI image verification before deployment

Scenario: Exact image and publisher identity are approved
  Given an immutable OCI image digest D built by an approved release workflow
  And the signature for D is cryptographically valid
  And the certificate issuer and workflow identity match trusted policy
  And provenance and required quality evidence refer to D
  When the independent verifier evaluates D for production
  Then the approved artifact is exactly D
  And the decision records signer, policy revision and subject digest

Scenario: Valid signature by an unauthorized publisher is denied
  Given an OCI image signed by a valid but unapproved CI identity
  And the signature is valid for the image digest
  When production publisher policy evaluates the image
  Then the image is denied despite valid cryptography

Scenario: Digest mismatch cannot reuse another image signature
  Given image digest D1 is signed by the approved publisher
  And image digest D2 has no matching approved signature
  When the verifier evaluates D2
  Then the D1 signature cannot satisfy verification of D2

Scenario: Registry timeout does not become an implicit approval
  Given signature or trust-root evidence is temporarily unavailable
  When admission policy cannot complete verification
  Then the decision is deny or inconclusive by documented fail-closed policy
  And a retry or escalation is recorded

Scenario: Cluster runtime state is checked after verification
  Given image digest D1 passed release verification
  And a Kubernetes Pod still runs old digest D0
  When the deployment verification checks resolved image IDs
  Then deployment is not marked fully updated
  And the remediation workflow remains open until D1 is actually running
```

This is an **expected specification**, not an executed test run. A test harness needs signed/unsigned/wrong-signer OCI fixtures in a lab registry, exact policy inputs, outcomes, and proofs; never exploit CVEs or push malicious images to production for testing.

### 18.9. Exercise Output Template

```yaml
# Evaluation worksheet, not cosign/notation output.
exercise_id: IMAGE-TRUST-INVOICE-001
repository: registry.example.com/finance/invoice-api
image_manifest_digest: NOT_VERIFIED
index_digest_if_any: NOT_VERIFIED
platforms_covered: []
signer_scheme: NOT_VERIFIED
trust_root_version: NOT_VERIFIED
signature_verification: NOT_RUN
signer_identity_verification: NOT_RUN
repository_scope_verification: NOT_RUN
source_provenance_subject_match: NOT_RUN
sbom_subject_match: NOT_RUN
vulnerability_gate: NOT_RUN
kubernetes_imageids: NOT_COLLECTED
wrong_issuer_negative_test: NOT_RUN
wrong_digest_negative_test: NOT_RUN
wrong_repo_policy_negative_test: NOT_RUN
verification_outage_test: NOT_RUN
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_CI_REPORT
owner: platform-supply-chain
```

Record `VERIFIED/ALLOW` only after running all required checks **on the exact digest**. `image_manifest_digest=NOT_VERIFIED` cannot be bypassed by arguing "same tag name so probably fine". Never store OIDC tokens/private signing keys, registry passwords, or secret env vars in evidence.

## 19. Common Misconceptions: When "Right Hash" Is Mistaken for "Trusted Publisher"

| Misconception | Why It Is Wrong or Insufficient | Correct Verification / Approach |
| --- | --- | --- |
| "The image has a SHA-256, so a trusted publisher signed it." | Hashing needs no private key and carries no identity | Verify signature + trusted root + signer allowlist |
| "Unchanged digest means safe software." | Bytes could contain malware, secrets, CVEs, and bad configs from the start | SBOM, vulnerability/secret scans, provenance, policy gates |
| "`repo:latest` has an accompanying hash, so it is immutable." | Tags resolve at query time and can switch targets | Pin exact `repo@sha256:D` and check media type |
| "`docker image inspect .Id` is surely the registry manifest digest." | Local image ID is usually the **config digest** | Inspect registry manifest/index and platform descriptors |
| "Compressed layer digest and uncompressed DiffID are identical." | Hashed over **different** bytes | Compare manifest `layers` and config `rootfs.diff_ids` separately |
| "Image index digest = amd64 image digest." | Index points to one or more leaf manifests | Select target platform and record parent/child digests |
| "Signed Linux AMD64 means any ARM64 image is trusted." | Subject/scope/platform policies and scan coverage differ | Map signed index/leaf D, verify per-platform artifacts |
| "Having a signature artifact means the signature is accepted." | Discovery checks neither cryptography nor publisher identity | Run `cosign verify`/`notation verify` with trusted roots/policy |
| "`cosign tree`/`notation ls` showing a signature means PASS." | Merely lists associated signature metadata | Execute verify and inspect subject/identity results |
| "Verifying with a public key downloaded from the same untrusted image is enough." | Attacker can supply their own keypair and self-sign | Distribute trusted keys/roots independently, fingerprint/identity policy |
| "A valid signature proves the real-world author." | Crypto proves keyholder; key ownership requires trust binding | Cert chain, OIDC identity, CA/root, and governance |
| "A trusted OIDC issuer authorizes every user/repo on that issuer to publish." | IdP authenticates many identities outside your publishers | Exact expected identity, repo, workflow/ref, environment |
| "Identity regex `.*` is safe because Fulcio certs are valid." | Can accept any valid identity under the trust root | Narrow/anchored allowlist and negative tests |
| "GitHub workflow having `main` in subject means main is protected." | Branch protection and CI permissions are separate configs | SCM audit/protected ref/source approvals/provenance |
| "Keyless means there is no private key to leak." | Still uses an ephemeral signing key and OIDC token minting rights | CI isolation, short TTL, id-token scope, monitoring |
| "Rekor having a log entry means the image is trusted." | Log records signing events, does not grant publishing authority | Verify cert/root/log + exact publisher policy |
| "Newly expired certificate invalidates all historical signatures." | Trusted timestamp/log proof can prove signing occurred while valid | Check time/revocation per scheme and policy |
| "Valid certificate today means no signature could be forged." | Private key/CI identity may be compromised | Key/CI audit, revocation, source/provenance controls |
| "Notation and Cosign signatures cross-verify interchangeably." | Signature formats, discovery, and trust policies differ | Use scheme-matching verifier and separate policies |
| "Notation `trustStores` with installed cert trusts every CA signer." | `trustedIdentities` and repository scope still matter | Strict trust policy and subject allowlist |
| "Notation `audit` or `skip` enforces just like `strict`." | Those modes have weaker policy enforcement behavior | Use `strict` for production or governed exceptions |
| "An OCI referrer with `subject=D` proves the artifact is trustworthy." | `subject` is association metadata any pusher might attach | Verify cryptographic payload, signer, schema, subject binding |
| "On `docker pull`, all signatures and SBOMs are verified automatically." | Runtimes normally pull image content; verification is a separate step/driver/policy | Integrate CI/admission verifier and log outcomes |
| "Registry TLS proves the image came from release CI." | TLS authenticates connection/registry, not publisher identity | Image signature + publisher policy + registry controls |
| "A private registry means every image inside is trusted." | Multiple push identities and operator/CI accounts can be compromised | Scoped ACLs, approved signers, digest pinning, audit |
| "Copying an image to another registry preserves signatures/trust." | Referrers can be lost, manifests converted, and repo scopes changed | Verify destination D/referrers, controlled re-sign/attest |
| "A signed SBOM proves all dependencies are listed." | Signature protects SBOM bytes, does not confirm completeness | Package detectors/evidence, completeness checks |
| "Signed image means zero CVEs." | Signatures do not track advisory DBs or vulnerability lifecycles | Re-scan/re-evaluate against fresh data |
| "Signed provenance JSON with `builder=trusted` must be trusted." | Self-asserted predicate can be forged if unverified | Verify attestation signature/subject/signer and source constraints |
| "Having `id-token: write` in CI protects the release identity." | PR/untrusted workflows may receive overly broad permissions depending on config | Protected env, trusted refs, separate publisher job |
| "Any signature suffices without release approval." | Signer could be a tester, fork author, or debug CI | Authorized publisher identity + release approval policy |
| "A `verified=true` Pod annotation proves the image is safe." | Deployment actors can set annotations themselves | Trusted admission decision and independent signed evidence |
| "Pod Security Admission Restricted checks Cosign/Notation automatically." | PSS/PSA is a securityContext policy, not default signature verification | Install/configure signature-aware admission/CI verifier per version |
| "`imagePullPolicy: Always` guarantees the image is signed." | Pull policy performs no signer trust check | Verify at admission/release, pin digest |
| "Approved digest D in CI means Pods are running D." | Pods may still run D0 or runtime may resolve a different platform | Check actual `containerStatuses.imageID` and registry mapping |
| "Admission pass yesterday means Pods stay trusted after key revocation." | Existing Pods/caches may not re-evaluate | Runtime inventory, trust change triggers, controlled rollout/isolation |
| "During a registry outage, skip verification to avoid downtime." | Creates a fail-open attack path | Retries, time-bounded cached trusted evidence, fail-closed governance |
| "Missing signature immediately proves the image was tampered with." | Could be GC, mirror, registry auth/client compatibility | Investigate discovery/retention, keep `INCONCLUSIVE`, do not jump to blame |
| "Revoked key means all old releases were compromised." | Revocation requires timeline/evidence; crypto/history are separate | Risk triage by signer/CI event timing, affected digest map |
| "Rotating the signing key is enough after a CI workflow compromise." | Actor can mint new OIDC certs from the still-compromised CI | Fix SCM permissions/runner/source workflow trust and rebuild |
| "A broad glob/regex policy improves compatibility." | Widens signer/repo/environment trust unintentionally | Scoped/anchored allowlists and policy regression tests |

### 19.1. Minimum Mandatory Tests for a New Signer Policy

Before enabling a verifier in production, test at least **authorized publisher + exact D** (expected ALLOW), **different key** (DENY), **different OIDC issuer** (DENY), **different workflow/ref** (DENY), **different repo** (DENY), **different manifest D** (DENY if unsigned/unapproved), **missing signature** (DENY), **registry timeout** (fail closed per rule), **old revoked key** (corresponding policy decision), and **signed image missing scan/provenance** (HOLD/DENY). If any negative test unexpectedly PASSES, **do not roll out that policy**; look for wildcards, fallbacks, or disabled verification rather than relaxing requirements.

### 19.2. "Crypto Pass but Policy Deny" Is a Safe Outcome

A valid certificate from `preview.yml` or a test key may verify mathematically—yet **production release must deny it**. That is not a bug in the cryptographic library or an overly strict failure; the policy is doing its job **distinguishing authority**. When onboarding a new signer, follow a process of **reviewed identity/key-store addition, ownership/provenance verification, deny/allow testing, and rotation planning**, rather than adding `.*` regex exceptions everywhere.

### 19.3. Every Assurance Must Carry Its Object and Timestamp

A claim of **"image verified"** must include at least **digest/media type/platform, repository, signer identity/key/cert issuer, verifier version, trusted root/policy revision, timestamp, and outcome**. For SBOM/provenance, include predicate type/schema/subject; for Kubernetes, include Pod `imageID`/runtime timestamp. You cannot conclude "still intact" without knowing **intact relative to which expected digest**; you cannot conclude "trusted publisher" without knowing **trusted under which policy**.

## 20. Pre-Release and Post-Deployment Image Verification Checklist

### 20.1. OCI Content Identity and Platform

- [ ] Distinguished **mutable tag**, OCI index digest, platform manifest digest, image config ID, compressed layer digests, DiffIDs, and file checksums.
- [ ] Registry/image source accurately identified, and **digest obtained from a trusted release record** rather than an arbitrarily resolved tag.
- [ ] Confirmed root object **mediaType**; if an index, captured platform list/leaf descriptors and did not treat every entry as a runnable image.
- [ ] Verified SHA-256 **over exact bytes** of the OCI object; did not substitute tar-export or pretty-printed JSON hashes for manifest digests.
- [ ] Mapped `linux/amd64`, `linux/arm64`, and variants to their respective scan/provenance subjects; did not apply one leaf's SBOM to all leaves.
- [ ] When mirrored/copied or converted in media type/compression, recorded and re-verified source/destination manifest digests.
- [ ] Registry URLs/tags/OCI digests free of **credentials in query strings, shell commands, or logs**.

### 20.2. Signature Verification, Keys, and Trust Roots

- [ ] Identified **signature scheme/version** (Cosign key-based/keyless, Notation, or other); did not use a mismatched-format verifier to guess results.
- [ ] Actually ran `cosign verify` or `notation verify`, rather than relying only on `cosign tree`, `notation ls`, or registry listings.
- [ ] Signature payload/subject matches **exact OCI digest D** and repository context per scheme/policy.
- [ ] Cryptographic signature/algorithm and certificate/public key verified, rather than trusting a `signed=true` JSON field.
- [ ] Public keys, CA roots, or TUF trust material distributed **independently and securely**, not pulled automatically from untrusted publishers.
- [ ] Signer identity/certificate subject/OIDC issuer compared against an **exact allowlist** approved by the security owner.
- [ ] Production disallows `--certificate-identity-regexp=.*`, issuer wildcards, Notation `trustedIdentities:["*"]`, or `registryScopes:["*"]` without appropriate policy scope/rationale.
- [ ] Verified certificate validity/trusted timestamp/log proof/revocation per verification scheme; did not disable TLS/root checks just to pass commands.
- [ ] Signer key/KMS permissions or CI OIDC identities have clear owners, rotation, revocation, and incident response procedures.
- [ ] Lab-generated keypairs never imported into production trust stores or used to sign production artifacts.

### 20.3. Publisher Authority and CI Supply Chain

- [ ] Expected publisher explicitly scopes **repository, workflow identity, source/ref, release channel, and environment**.
- [ ] Untrusted PR/fork workflows have no access to publish production OCI images, mint release OIDC tokens, or use signing keys.
- [ ] Source repo/branch/tag protections and approvals verified **in actual SCM config**, not assumed from the name `main`.
- [ ] Builders/runners are trusted, isolated, and use pinned base/dependencies per supply-chain policy; CI identities follow least privilege.
- [ ] Build provenance signed/verified separately with **exact subject D**, valid predicate/schema, and evidenced source/build materials.
- [ ] SPDX/CycloneDX SBOM and vulnerability/secret/config scans cover **exact final image D/platform** with recorded DB/tool versions.
- [ ] A signed image lacking required scans/provenance/approvals is never automatically marked `RELEASE_APPROVED`.
- [ ] If multiple signers/approvers are required, thresholds and independence/roles are enforced rather than treating any single signature as sufficient.
- [ ] CI release jobs cannot self-modify trust-root policies or suppress scans without review; policies/roots are versioned and audited.
- [ ] Negative tests exist for valid crypto combined with **unapproved issuer, workflow, repository, or source ref**.

### 20.4. Registry, Referrers, and Promotion

- [ ] Registry separates pull/push/delete/retag/attach-referrer permissions by role; production signers do not use registry-wide root credentials.
- [ ] Retention/GC/backup configured for signatures, SBOMs, provenance, and image manifests per risk/IR requirements.
- [ ] Actual registry/CLI support for OCI referrers or signature storage modes verified on deployed versions.
- [ ] After copy/mirror, signer/subject/referrer/SBOM/provenance discovered and re-verified in the **destination repository**; not just image pull exit 0.
- [ ] If manifest digest changes to D2, policy requires approved transformation provenance and re-signing/re-verification of D2 as needed.
- [ ] Monitoring configured for registry tag mutations, unexpected new signatures, and unauthorized deletions/retention changes.
- [ ] TLS/private registry credentials never treated as a substitute for publisher signatures.

### 20.5. CI Fail Behavior, Admission, and Kubernetes

- [ ] Quality gate distinguishes `DIGEST_RESOLVED`, `SIGNATURE_CRYPTO_VALID`, `PUBLISHER_TRUST_VERIFIED`, `RELEASE_APPROVED`, `DEPLOYED_DIGEST_VERIFIED`.
- [ ] Missing signatures, signer mismatches, revoked keys, digest mismatches, and unavailable roots/registries are never silently turned into PASS; bounded retries and approved **fail-closed policy** apply.
- [ ] Verification decisions log exact digest, media type/platform, repository, signer/key/issuer, trust policy revision, timestamp, and evidence links.
- [ ] Kubernetes admission controller genuinely enforces **image signature verification**, distinct from Pod Security Admission or self-asserted annotations.
- [ ] Policy mode (`enforce`/`audit`), namespace coverage, webhook `failurePolicy`, root/cache validity, and audit logging tested.
- [ ] Main/init/sidecar/ephemeral containers covered within appropriate verification scope; **never inspect only the first container**.
- [ ] Kubernetes deployments specify approved image digests; `imagePullPolicy: Always` is not misunderstood as signature verification.
- [ ] Read **actual Pod `imageID`** and correlated against registry manifest/platform, rather than relying only on PodSpec tags or CI deploy success.
- [ ] Trust policy/key revocation includes a runbook to **re-evaluate running Pods**, since existing workloads do not re-admit on policy changes.
- [ ] Runtime hardening/least privilege/secrets/network/monitoring verified separately; signed images are never assumed runtime-safe.

### 20.6. Validation, Negative Tests, and Incidents

- [ ] Lab confirmed **matching/mismatching file hashes** and established that file hashes are not manifest digests.
- [ ] Lab verified **valid signature with correct key**, FAIL on altered payload bytes or unrelated public key.
- [ ] Lab verified a crypto-valid signer **outside publisher allowlist** is properly DENIED by production policy.
- [ ] Lab tested wrong OIDC identity/issuer, wrong repository, wrong digest D2, missing signature, and verification unavailable with expected outcomes.
- [ ] Notation `ls`/`verify` test distinguishes discovered signature from trust-policy acceptance, without using `skip`/wildcards to force PASS.
- [ ] Multi-arch tests cover index/leaf identities, per-platform scan/SBOM, and actual Kubernetes node/Pod mapping.
- [ ] Regression tests scheduled after registry mirrors, key/cert/root rotations, CI workflow refactors, admission policy updates, and CNI/Kubernetes/runtime upgrades.
- [ ] Incident playbooks exist for signing key compromise, OIDC workflow misuse, registry mutation, root distribution compromise, and unauthorized image deployment.
- [ ] When policy DENIES an image, clear owner/evidence and remediation paths exist; **never delete forensic logs/signatures before collection**.
- [ ] Verified signatures/evidence never become permission to ignore CVE/secret/config risk: maintain separate triage and remediation.
- [ ] `NOT_RUN`, `UNKNOWN`, `UNTRUSTED`, `INCONCLUSIVE` statuses are never rendered green in dashboards or CI status checks.

## Technical References

The official resources below provide version-specific **specifications, command syntax, and trust models**. Examples in this lesson use **fictional domains, repositories, digests, certificate subjects, and CI workflows**; in real deployments, substitute authoritative organizational values and **never invent arbitrary trusted roots/identities**:

1. [OCI Image Specification — image/index/config/layers model](https://github.com/opencontainers/image-spec/blob/main/spec.md).
2. [OCI Image Manifest — config/layer/subject descriptors](https://github.com/opencontainers/image-spec/blob/main/manifest.md).
3. [OCI Image Index — platform manifests](https://github.com/opencontainers/image-spec/blob/main/image-index.md).
4. [OCI Content Descriptors — digest/mediaType/size](https://github.com/opencontainers/image-spec/blob/main/descriptor.md).
5. [OCI Image Config — rootfs DiffIDs/image configuration](https://github.com/opencontainers/image-spec/blob/main/config.md).
6. [OCI Distribution Specification — tags, referrers, registry API](https://github.com/opencontainers/distribution-spec/blob/main/spec.md).
7. [Sigstore — Cosign: Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/).
8. [Sigstore — Cosign: Signing Containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/).
9. [Sigstore — Cosign: Key Management](https://docs.sigstore.dev/cosign/key_management/overview/).
10. [Sigstore — Identity-based Signing, Fulcio and OIDC](https://docs.sigstore.dev/cosign/signing/overview/).
11. [Sigstore — Security Model and Trust Roots](https://docs.sigstore.dev/about/security/).
12. [Sigstore — Rekor transparency log](https://docs.sigstore.dev/logging/overview/).
13. [Sigstore — CI signing and verification quickstart](https://docs.sigstore.dev/quickstart/quickstart-ci/).
14. [Notary Project — Notation quickstart: sign/verify OCI image](https://github.com/notaryproject/notaryproject.dev/blob/main/content/en/docs/quickstart-guides/quickstart-sign-image-artifact.md).
15. [Notary Project — Trust Store and Trust Policy Specification](https://github.com/notaryproject/specifications/blob/main/specs/trust-store-trust-policy.md).
16. [Kubernetes — Images and image references](https://kubernetes.io/docs/concepts/containers/images/).
17. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).
18. [Sigstore — Policy Controller overview](https://docs.sigstore.dev/policy-controller/overview/).

## Conclusion

**Digests, digital signatures, and publisher trust are three distinct layers of image verification.** A SHA-256 digest confirms the **bytes of an OCI object** (and you must know whether it is an index, manifest, config, or layer); a digital signature proves **a key signed the exact payload/subject**; yet only a trust policy backed by trusted roots, **exact signer identity/issuer, repository, source workflow/ref, environment, time, and release conditions** determines whether an image is authorized for deployment. A signature from any self-generated key or unapproved workflow can be cryptographically valid while **never becoming a trusted publisher**.

Within `DEVSECOPS_CONTAINER_SECURITY`, the complete workflow is **pin image digest/platform → sign and verify signatures/attestations → check root/cert/issuer/identity/policy → check provenance, SBOM, vulnerability, and secret gates for the same subject → authorize deployment by digest → correlate Pod imageIDs and monitor trust/advisory changes**. Registry referrers and tag names are solely distribution/discovery mechanisms, not proof of trusted origin; admission and signature checks also never replace Linux privilege limits, secrets management, or runtime monitoring. **The goal is not running `cosign verify` or `notation verify` just to print PASS, but having proof that the exact artifact was signed by the right authorized party, approved under the right policy, and is actually running where the organization intended.**
