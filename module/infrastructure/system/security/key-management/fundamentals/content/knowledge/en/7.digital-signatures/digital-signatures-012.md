# Artifact and release signing – Protecting software release chain integrity

**Artifact and release signing** is the creation of a **digital signature** over a software package or a set of information describing a release, enabling recipients to verify that released data was not unintentionally altered and that the signature was produced by a signing key accepted under trust policy. An artifact can be a **JAR/WAR**, library, executable, installer package, archive, update bundle, **container image**, or a manifest describing multiple files in a release.

In the **Digital signatures** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson connects digital signatures to the entire key lifecycle: **generation → provisioning → storage → usage → rotation → revocation → destruction**. A secure pipeline coordinates asymmetric cryptography, hash functions, KMS/HSM, symmetric encryption when storing secrets, envelope encryption when protecting data, CI/CD permissions, and audit logs.

> **Core principle:** A valid signature proves the artifact or manifest matches the data signed **by a key the verifier trusts**. It **does not prove the source code is vulnerability-free, that the build pipeline was uncompromised, that the signer had release authority, or that the version is the latest**. Those guarantees require additional policies, evidence, and checks.

## 1. Why is artifact and release signing needed?

An artifact typically passes through many steps: compilation, packaging, registry upload, CDN synchronization, download, deployment, or updates. Trusting only filenames or download channels exposes the system to risks:

1. **Artifact replacement:** attackers swap `app.jar`, images, or installers on repositories, in transit, or on distribution servers.
2. **Content modification:** malware is injected or configuration is altered in a release after the build.
3. **Forged releases:** an artifact is signed with an arbitrary key yet advertised as an official release.
4. **Build or environment mix-up:** a test build is pushed to production channels due to matching names/versions.
5. **Rollback/downgrade:** an older release that once held a valid signature is deployed even though policy permits only newer versions.
6. **Pipeline compromise:** a CI runner, dependency, workflow, or signing identity is hijacked to produce a malicious artifact that is **genuinely signed**.
7. **Private key leak:** attackers use the release key to sign forged artifacts without breaching the repository.

**Digital signatures directly address integrity and signature authenticity under a trusted key.** Defending against the remaining cases requires protecting source code, CI/CD, artifact repositories, signer identities, allowed version lists, and release history.

## 2. Components of a signed release

| Component | Purpose | Notes |
| --- | --- | --- |
| **Artifact** | Distributed software content: JAR, binary, image, archive... | Must specify exact protected **bytes** or **digest**. |
| **Digest / cryptographic checksum** | Hash value, usually SHA-256, representing exact artifact bytes. | Anyone can compute a checksum; a checksum alone **does not authenticate the publisher**. |
| **Signature** | Signature generated with a private key over specified data. | Can sign the artifact directly or sign a manifest holding digests and metadata. |
| **Public key / certificate** | Used to verify the signature. | Must authenticate identity/trusted source and usage conditions; never take arbitrarily from the untrusted package itself. |
| **Manifest** | Lists artifacts, digests, version, release channel, and context. | Must sign all critical fields or bind them via an equivalent mechanism. |
| **Attestation / provenance** | Structured evidence about source code, workflow, builder, or input materials per supported model. | Also verify **who** issued the attestation and **what** was actually attested. |
| **Release policy** | Specifies permitted algorithms, trusted keys, repos, workflows, tags/commits, channels, and versions. | Checking a valid signature is only one policy condition. |

**Checksum + HTTPS is not equivalent to a release signature.** HTTPS protects a single connection under the TLS trust model; an unkeyed checksum can be replaced if an attacker controls the host storing both the artifact and the checksum. A signature with a trusted public key lets recipients verify packages even when retrieved from an intermediary repository.

### 2.1. Sign the file, sign the digest, or sign the manifest?

Different implementation models exist:

- **Sign artifact bytes directly:** the signature algorithm processes bytes per its interface, potentially streaming data. The verifier reads the exact bytes and verifies the signature.
- **Sign a manifest containing the digest:** the pipeline computes SHA-256 over the artifact, builds a deterministically formatted manifest, and signs the **manifest bytes**. The recipient verifies the manifest signature, then computes SHA-256 of the artifact itself and matches it against the signed digest.
- **Package-format integrated signatures:** ecosystems like JAR/packages or code-signing tools embed signatures and metadata under a specific convention.
- **Registry artifact-reference signatures:** for OCI images, signatures can attach to the **image digest** and be stored as associated objects per supported tools/protocols.

**Important:** "Signing a checksum" requires explicit rules on signed bytes, hash algorithm, encoding (hex/base64/raw), filenames, versions, and application domain. Do not ad-hoc combine primitives and assume every party verifies the same data.

## 3. Release signing and verification flow

~~~mermaid
flowchart TD
    SRC["Controlled source code and dependencies"] --> BUILD["CI build and checks"]
    BUILD --> A["Immutable artifact"]
    A --> DIGEST["Compute SHA-256 over exact artifact"]
    DIGEST --> MANIFEST["Manifest: digest + version + channel + metadata"]
    MANIFEST --> SIGN["Sign manifest with release private key"]
    KMS["KMS/HSM + Sign permission policy"] --> SIGN
    SIGN --> PUBLISH["Publish artifact + manifest + signature"]
    A --> PUBLISH
    PUBLISH --> VERIFY["Recipient authenticates public key and Verifies signature"]
    TRUST["Trust policy: signer, repo, channel, version"] --> VERIFY
    VERIFY --> MATCH["Compute artifact digest independently and match manifest"]
    MATCH --> POLICY["Check provenance, release rights, anti-downgrade"]
    POLICY --> DEPLOY{"All conditions met?"}
    DEPLOY -->|Yes| ACCEPT["Allow deployment"]
    DEPLOY -->|No| REJECT["Reject and audit"]
~~~

In practice, the recipient should **verify signatures and policies before using untrusted metadata to make deployment decisions**. The system may read minimal fields to locate a key in a pre-configured list, yet must never treat artifact-declared `keyId`, certificate fetch URLs, or algorithm names as sources of trust.

### 3.1. What should a release manifest contain?

A manifest record may include the fields below. This is an **illustrative format**, not an off-the-shelf release standard:

~~~yaml
schema: release-manifest-v1
project: billing-service
artifact: billing-service-1.4.2.jar
version: 1.4.2
channel: production
artifactSha256: "<64 hex characters calculated from the exact artifact>"
sourceCommit: "<immutable commit identifier>"
buildWorkflow: "<trusted workflow identifier>"
createdAt: "<RFC3339 timestamp>"
~~~

If using structured formats like YAML or JSON, **specify canonical serialization** before signing; the same structure can produce different byte sequences due to field order, whitespace, Unicode, or numbers. A simpler approach is signing a manifest serialized under a fixed standard and verifying the **exact raw bytes** of the published manifest.

Fields like `sourceCommit`, `buildWorkflow`, and `createdAt` are signed to **detect tampering with the claims**. However, the signature only confirms who signed those claims; knowing whether a builder actually ran that commit/workflow requires **attestation/provenance from a trusted source** and matching verification policies.

### 3.2. Multi-file and multi-architecture artifacts

A release may contain a JAR, default config files, an SBOM, container images for multiple CPU architectures, and checksum manifests. In that case:

- List the **exact set of artifacts** in the release, each with its own name/category and digest.
- Bind **version, channel, architecture, platform, and purpose** to the signed digests.
- Establish an immutable **release identity**, preventing a package from being swapped into another release while keeping a valid signature.
- For container images, distinguish **tags** (which can be reassigned) from **digests** identifying content. Multi-architecture images can have an **index/manifest list digest** and per-platform manifest digests; verify the exact object required by policy.

A single signature on a top-level manifest can cover an entire release bundle **if** every related digest is thoroughly bound and consumers actually cross-check each artifact before use.

## 4. Signing options in the software ecosystem

| Option | Example | Points to verify |
| --- | --- | --- |
| **Detached signature** | Separate `artifact.sig` file next to JAR/archive. | Must bind signature to exact bytes/digest and trusted public key. |
| **JAR signing** | Signing JARs with `jarsigner` or equivalent tool. | Verifier uses JAR format checks; evaluate signer/certificate, structure, and trust policy—not just a `"signed"` notice. |
| **Platform package/binary** | Code signing per OS, package manager, or repository rules. | Format, trust chain, timestamps, and platform policies. |
| **OCI image signing** | Signature referencing image digest, e.g., via OCI-compatible image signing tools. | Verify exact digest, signer identity, and policy; never rely on mutable tags. |
| **Signed release manifest** | Multi-artifact manifest signed with Ed25519/ECDSA/RSA-PSS. | Each signed digest must match actual bytes; check release/channel/version. |
| **Signed attestation** | Standardized build origin evidence, e.g., in-toto/DSSE in supporting ecosystems. | Authenticate attester identity, subject digest, and claims; attestation does not equal code quality. |
| **Keyless signing** | Workflow using OIDC workload identity to issue short-lived certificates for ephemeral signing keys. | Must verify **issuer, subject, workflow identity, certificate, transparency proof if applicable, and policy**; never check signature match alone. |

**Long-lived key signing** and **keyless signing** manage keys differently, yet both require trusted roots and explicit verifier policies. When tooling uses a transparency log, the log aids auditing and anomaly detection; **having a log entry does not prove the build content is safe**.

Formats and APIs also depend on the ecosystem. Do not swap detached signatures for JAR signatures or OCI signatures arbitrarily; each verifier must understand the exact artifact type it protects.

## 5. Which digital signature algorithm is suitable?

| Algorithm | Strengths | Considerations |
| --- | --- | --- |
| **Ed25519** | Compact signatures and public keys; simple sign/verify API when supported. | Needs protocol and KMS/HSM support; use Ed25519 properly, never confuse with X25519. |
| **ECDSA P-256** | Supported across many PKI systems and signing tools. | Per-signature nonce must be secure or standardized; DER/raw signature formats easily differ. |
| **RSA-PSS** | Useful when RSA compatibility is required in a supporting protocol. | Pin hash/MGF1/salt length, use policy-compliant key sizes; avoid raw RSA. |

Never choose an algorithm solely by the "strongest-sounding" name. Check **verification support across all target environments**, applicable standards, release longevity, KMS/HSM key support, and future algorithm migration paths.

**SHA-256 digest and signature algorithm are two separate choices.** A manifest can contain an artifact's SHA-256 and be signed with **Ed25519 over the full manifest bytes**. That does not mean the app used the Ed25519ph variant, nor that the manifest should be hashed again with SHA-256 before calling the Ed25519 API.

## 6. Java 17 example: signing a manifest with SHA-256 and verifying the artifact

The snippet below generates an Ed25519 key pair **in memory for learning**, computes SHA-256 of a simulated artifact, signs the **manifest bytes**, and verifies both the signature and the artifact digest. Recipients in real systems must hold a **pre-trusted public key/identity**, rather than generating a new key pair at verification time as in the demo.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.Signature;
import java.util.HexFormat;

public class ArtifactReleaseSigningDemo {
    private static String sha256Hex(byte[] bytes) throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(bytes);
        return HexFormat.of().formatHex(digest);
    }

    private static byte[] sign(byte[] bytes, KeyPair pair) throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(bytes);
        return signer.sign();
    }

    private static boolean verify(byte[] bytes, byte[] sig, KeyPair pair)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(bytes);
        return verifier.verify(sig);
    }

    // Demo has 5 fixed lines. Production should use a standardized canonical
    // format, size-bounded parser, and trust policy.
    private static String expectedSha256FromSignedManifest(byte[] manifest) {
        String value = new String(manifest, StandardCharsets.UTF_8);
        String prefix = "schema=release-v1\n" +
                "name=demo.jar\n" +
                "version=1.0.0\n" +
                "sha256=";
        String suffix = "\nchannel=production\n";

        if (!value.startsWith(prefix) || !value.endsWith(suffix)) {
            throw new IllegalArgumentException("Unexpected release metadata");
        }
        String hash = value.substring(
                prefix.length(), value.length() - suffix.length());
        if (!hash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid SHA-256 field");
        }
        return hash;
    }

    public static void main(String[] args) throws Exception {
        // Demo uses in-memory bytes, not a real JAR.
        byte[] artifact = "demo application binary v1"
                .getBytes(StandardCharsets.UTF_8);
        KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();

        String digest = sha256Hex(artifact);
        byte[] manifest = ("schema=release-v1\n" +
                "name=demo.jar\n" +
                "version=1.0.0\n" +
                "sha256=" + digest + "\n" +
                "channel=production\n")
                .getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(manifest, pair);

        // Recipient: public key must come from an independent trust store.
        boolean manifestSignatureValid = verify(manifest, signature, pair);

        // Use manifest metadata only after signature is valid.
        if (!manifestSignatureValid) {
            throw new SecurityException("Untrusted release manifest");
        }

        String claimedDigest = expectedSha256FromSignedManifest(manifest);
        boolean artifactDigestValid = claimedDigest.equals(sha256Hex(artifact));
        boolean accepted = manifestSignatureValid && artifactDigestValid;
        System.out.println("Release accepted: " + accepted); // true

        byte[] tamperedArtifact = "demo application binary modified"
                .getBytes(StandardCharsets.UTF_8);
        boolean alteredAccepted = manifestSignatureValid
                && claimedDigest.equals(sha256Hex(tamperedArtifact));
        System.out.println("Tampered artifact accepted: " + alteredAccepted);
        // false

        // Modifying manifest bytes while keeping old signature makes verify fail.
        byte[] tamperedManifest = manifest.clone();
        tamperedManifest[0] ^= 1;
        System.out.println("Tampered manifest verified: " +
                verify(tamperedManifest, signature, pair)); // false
    }
}
~~~

This pattern clarifies **two independent checks**:

1. **Verify manifest signature:** trust the manifest only if the signature matches the public key authorized to sign releases and the verifier-configured algorithm.
2. **Cross-check artifact digest:** recompute SHA-256 over the received bytes and compare against the value inside the signed manifest. If the artifact was swapped, SHA-256 mismatches and the release is rejected.

Additionally, the code pins `schema`, `name`, `version`, and `channel` to demonstrate context binding. **Demo code is not a complete CI/CD system**: it lacks persistent key management, certificates, streaming large artifacts, publisher identity verification, provenance, anti-rollback, and audit logging. In real deployments, never use a key pair generated in the same verification session; use an independently governed public key/certificate.

**For large artifacts:** stream files to compute digests, cap manifest sizes, and avoid loading entire binaries into RAM. When hashing during download, deploy only after bytes are saved as an immutable object and fully verified; avoid checking one file and deploying another due to path changes between steps (**time-of-check/time-of-use**).

## 7. Protecting release signing private keys in KMS/HSM

Release signing keys are extremely high-value: if the private key leaks, an attacker can ship a forged artifact **with a valid signature** under the public key consumers still trust.

**KMS (Key Management Service)** provides APIs for creating/using keys and access policies. **HSM (Hardware Security Module)** protects key material inside a hardware boundary, depending on device type and config. Many KMS platforms use HSMs underneath; never assume every product supports Ed25519, RSA-PSS, or every signature variant.

A typical architecture:

~~~mermaid
flowchart LR
    CI["Workload-authenticated CI runner"] --> GATE["Release policy / approval"]
    GATE --> SIGN["Call KMS Sign with key ID"]
    KMS["Release private key in KMS/HSM"] --> SIGN
    SIGN --> SIG["Detached signature / signed manifest"]
    ART["Immutable artifact and digest"] --> BUNDLE["Release bundle"]
    SIG --> BUNDLE
    BUNDLE --> CONSUMER["Consumer: trust policy + Verify"]
~~~

### 7.1. Signing permissions must be minimal

- Use a **dedicated workload identity** for the release pipeline; avoid personal accounts or long-lived shared tokens when better options exist.
- Separate **dev/staging/prod**, projects/repositories, and purposes; never use one production signing private key across all pipelines.
- Scope **`Sign`** permissions by key ID and identity, release timing/conditions if KMS policies and workflows support it.
- Separate **key creation, permissioning, rotation, and destruction** from `Sign` call rights; apply approvals or multi-person checks for sensitive releases.
- Enable **audit logs** for `Sign` calls, ACL edits, and rotation/destruction ops; alert on out-of-band signing or unusual runners.
- Restrict private key export paths; prefer **non-exportable** keys where supported by the provider.

**Non-exportable does not prevent signing API abuse:** a compromised CI job can still ask KMS to sign a malicious artifact if permissions and business gates permit it. Therefore, enforce **pre-signing conditions**, not only private key byte protection.

### 7.2. Secrets, keys, and other material in pipelines

Pipelines may hold registry push tokens, credentials, MAC keys, short-lived certificates, or other secrets. Use a secret management system with encryption at rest, access control, and expiration; KMSs can combine **KEK/DEK via envelope encryption** to protect sensitive data. However, **AES/KEKs used to encrypt data do not replace release signing private keys**. Purposes and usage rights must remain separated.

## 8. Policy verification on the consumer or deployment gate

**`Verify(signature) == true`** is necessary, not sufficient. Consumers must verify **trusted origin**, **object**, **version**, and **deployment authorization**.

| Condition | Example check question | Risk if missing |
| --- | --- | --- |
| **Trusted signer** | Is the public key/certificate in the service's trust policy? | Accepts a forged signer's key. |
| **Signature & algorithm** | Is the signature valid over the exact manifest/artifact? Is the algorithm permitted? | Wrong algorithm, signature mismatch, or confusion. |
| **Artifact digest** | Does the digest recomputed from downloaded bytes match the signed value? | Artifact swapped after signing. |
| **Release identity** | Do project, repository, workflow, channel, and target OS/arch match? | Test build promoted into production. |
| **Version / anti-rollback** | Does the version meet minimum/monotonic rules? | Vulnerable older release deployed despite valid signature. |
| **Provenance** | Does build evidence come from an allowed builder, exact commit, and source? | Malicious artifact produced by an untrusted process. |
| **Key status** | Is the key/certificate revoked, distrusted, or superseded per policy? | Continues accepting forged artifacts signed with a leaked key. |
| **Immutable deployment** | Are you deploying the exact bytes/digest just verified? | TOCTOU bug swapping files between Verify and Deploy. |

**Key ID/`kid` does not prove identity.** A file self-declaring `keyId=production` does not make that key a real production key. With keyless signing, verifiers must pin **issuer and subject identity** plus related conditions, rather than merely seeing any valid short-lived certificate.

**Anti-rollback policy** is a separate function: old signatures can remain mathematically valid. For instance, consumers store the minimum allowed version or authenticated release sequence number and refuse downgrades outside an approved recovery workflow.

## 9. Release provenance, SBOM, and the software supply chain

**Provenance** answers questions such as: *which artifact was built, from which source/commit, by which workflow or builder, and under what conditions?* A **signed attestation** binds these claims to the artifact's digest.

**SBOM (Software Bill of Materials)** lists software components/dependencies. A **signed SBOM or one whose digest sits inside a signed release manifest** helps detect SBOM tampering; it does not prove the SBOM is complete or every component is safe. Likewise, signed provenance does not automatically prove every dependency was vetted.

These layers can be combined:

1. **Signed source/ref:** authenticate commits/tags or merge policies and source approvals.
2. **Trusted build process:** protect CI runners, workflows, dependencies, and credentials from unauthorized modification.
3. **Signed provenance:** record source, builder, workflow, and subject digest in the chosen format.
4. **Signed release manifest/artifact:** bind the distributed object to release identity and signer.
5. **Consumer policy:** verify independent evidence and allow deployment only for compliant artifacts.

Some ecosystems use **in-toto, SLSA, and DSSE** to describe or sign supply-chain evidence. Standard names do not grant trust automatically; outcomes also depend on builder isolation, identity verification, real CI controls, and verifier configuration.

## 10. Signing key lifecycle and impact on historical releases

| Phase | Core tasks | Risks if mismanaged |
| --- | --- | --- |
| **Generation** | Pick appropriate Ed25519/ECDSA/RSA-PSS; generate via trusted CSPRNG or KMS/HSM. | Weak key, wrong algorithm, or reused across environments. |
| **Provisioning** | Set owner, key ID, `SIGN` usage, release policy, trusted public key/certificate. | Pipeline or consumer uses wrong key. |
| **Storage** | Protect private key, restrict export, control backups and credentials permitted to call `Sign`. | Key leaks via runners, secrets, logs, images, or backups. |
| **Usage** | Sign only immutable artifacts past gates; audit `Sign` activity by release ID. | Signing unapproved artifacts or signing outside pipeline. |
| **Rotation** | Create new key, update trust store/verifiers first, switch signer, monitor old versions. | New releases rejected or attackers exploit old key trusted too broadly. |
| **Revocation/disabling** | Stop `Sign` access, update key/certificate recognition policy, investigate impact. | Forged artifacts still accepted by consumers. |
| **Destruction** | Destroy private key and copies per policy after handling dependencies and evidence. | Residual keys remain or inability to run needed signing workflows. |

### 10.1. Rotating release key S1 to S2

1. Generate **S2** and publish its public key/certificate via a **trusted channel** to consumers.
2. Update verifiers to accept **S2** for the exact project, channel, and algorithm; never grant unbounded trust to arbitrary new keys.
3. Switch pipelines to sign new artifacts with S2, putting key ID/identity into signed manifests.
4. Retain verification info for releases signed with **S1** for the required timeframe and policy. Some systems must keep certificates, time evidence, and revocation status.
5. Revoke new-signing rights on S1, investigate any stray `Sign` calls, and finally handle the old key per revocation/destruction schedules.

**Keeping private key S1 is not strictly required to check historical signatures**; cryptographically, the matching public key suffices for `Verify`. However, whether to **accept** a historical release still depends on expiration policies, revocation, anti-rollback, and signing-time evidence.

### 10.2. When a release signing private key is suspected of compromise

Prioritize **halting new signing** under the suspect key/identity, isolating the pipeline, revoking credentials, inspecting signing logs, and publishing the key-replacement procedure. Consumers must update trust policies to stop accepting potentially forged releases signed during the incident window.

Simply generating S2 **does not resolve** the incident if consumers trust S1 indefinitely. Conversely, blocking all S1 releases immediately can disrupt availability or verification of previously approved versions; incident policy must weigh signing time, trust evidence, and concrete risk. When needed, use an allowlist of approved release digests rather than checking `"signed by S1"` alone.

## 11. Scenario: releasing a Java application and container image

A team develops **Billing Service** in Java, releasing both `billing-service.jar` and an OCI image to production.

**CI/CD side:**

1. Source is merged per policy; CI runs required checks and builds the JAR and image in a controlled build environment.
2. The system computes **SHA-256 of the JAR** and retrieves the **OCI digest** of the published image. Records version, commit, build identity, and digests in the release manifest.
3. The controlled production release workflow requires matching permissions or approvals before calling **`Sign`** using key `release-prod-S2` in KMS/HSM.
4. The pipeline signs the manifest (and signs the image using the chosen OCI tool if needed), publishing signatures, provenance, and SBOM alongside the artifacts in the release repository.
5. Creates an audit record linking **release ID, digest, key ID, workflow run, commit, human/software approver, and timestamp**.

**Deployment side:**

1. The controller retrieves the release manifest and signature; accepts only the public key/identity bound to Billing Service production.
2. Verifies the signature, JAR and image digests, build source policy, and release channel.
3. Checks that version does not violate anti-rollback, environment matches, and the image is deployed by **verified digest**.
4. Deploys only if all conditions pass; otherwise rejects and logs an audit event.

**Scenario A – registry image tag altered:** tag `billing:1.4.2` is repointed to another digest. If deployment references only the tag and ignores digests, the system may run the wrong image. When pinning by verified digest, retagging does not change deployed content.

**Scenario B – private key did not leak yet CI was hijacked:** attackers alter build steps and ask KMS to sign. The signature may be valid if policy permits. You must harden pipelines, validate provenance, and restrict `Sign` call permissions.

**Scenario C – releasing a validly signed older version:** an unmodified 1.3.0 artifact contains a vulnerability fixed in 1.4.2. If the consumer omits version/release policy checks, a valid signature does not prevent downgrade.

**Scenario D – mismatched mapping:** release manifest lists JAR 1.4.2 while an image was built from a different commit. Ensure each artifact's digest and provenance bind into the same release identity and corresponding source policy.

## 12. Common mistakes and mitigations

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Publishing SHA-256 alongside artifact and treating it as authenticated | Attackers alter both artifact and checksum. | Sign digests/manifests and use public keys from trusted sources. |
| Taking public key from the artifact itself without source verification | Forged signatures pass `Verify` under attacker-supplied keys. | Independent trust stores, PKI, or identity policies. |
| Signing artifacts without signing channel/version/purpose | Valid packages transplanted into unintended contexts. | Bind release identity in signed data and enforce policy. |
| Using image tags instead of digests at deploy time | Reassigned tags alter deployed content. | Pin verified image digests. |
| Checking only signature while skipping actual artifact checksum | Valid manifest yet swapped artifact received. | Recompute digest over exact bytes before use. |
| Sharing prod keys with dev/test | Lower-trust environments can forge prod releases. | Separate keys, identities, and policies by environment. |
| Non-exportable KMS yet every CI job has `Sign` permission | Compromised pipeline produces valid signatures. | Signing gates, least privilege, approvals, and auditing. |
| Ad-hoc JSON/YAML serialization without canonicalization | Verifier and signer handle different bytes or ambiguous formats. | Canonicalize serialization and run interoperability tests. |
| Verifying digest at download, then deploying via mutable path | TOCTOU allows swapping artifact between check and use. | Immutable storage, deploy by digest, protect verified scope. |
| Forgetting provenance/source identity checks | Malicious artifact built from fake workflow gets accepted. | Trust only authenticated builders/workflows/commits. |
| Skipping anti-rollback checks | Valid older artifacts redeployed. | Version policy and explicitly approved rollback handling. |
| Rotating keys before giving new public keys to consumers | New releases rejected en masse. | Distribute trust first, cut over signing later, monitor compatibility. |
| Private key suspected leaked yet consumer trust not updated | Forged releases signed with old key remain accepted. | Revocation workflow, investigation, and verifier updates. |
| Logging secrets/private keys for debugging | Loss of signing key control. | Log only key ID, actor, outcome, and non-sensitive metadata. |

## 13. Self-check questions

1. Why is an unsigned `SHA256SUMS` file insufficient to authenticate a release author?
2. What is the difference between signing an **entire artifact** and signing a **manifest containing the artifact's digest**?
3. If a manifest is validly signed yet downloaded JAR bytes do not match the digest, what must the consumer do?
4. Why do `image:tag` and `image@sha256:digest` provide different deployment guarantees?
5. Does an artifact signature prove the source code has no vulnerabilities or that the CI build was uncompromised?
6. Why can a `non-exportable` private key still be abused inside a CI/CD pipeline?
7. If release 1.3.0 has a valid signature, how do you prevent deploying it instead of release 1.4.2?
8. Does signing provenance or an SBOM mean every dependency was safely vetted?
9. When rotating release key S1 to S2, what must consumers update before the pipeline switches signing?
10. If private key S1 leaks, must historical releases and trust policies be re-evaluated?
11. Why are `keyId` in a manifest and an issued certificate insufficient if the verifier skips checking identity/issuer/policy?
12. In the Java example, why must both the **manifest signature** and the **artifact's SHA-256** be verified?

**Key takeaway:** Artifact/release signing is part of **securing the software supply chain**. A secure system needs **digest-based artifact identification, exact signed release data, authenticated public keys/identities, pinned build-source and version policies, protected `Sign` rights in KMS/HSM, auditing, and key lifecycle management**. Only when consumers verify all conditions before deployment do digital signatures genuinely prevent release substitution and reduce forged software distribution risks.
