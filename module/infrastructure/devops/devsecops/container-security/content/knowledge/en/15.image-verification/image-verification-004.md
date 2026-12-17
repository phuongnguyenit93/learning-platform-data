# Keyless Signing Without Managing Long-Lived Keys with Sigstore

## 1. Why Sign Images Without Holding Long-Lived Signing Keys?

In a container pipeline, an image may be built, pushed to a registry, copied to another registry, and deployed to Kubernetes. Checking only the name **ghcr.io/team/api:release** or trusting that the image sits in an internal registry does not tell you **who** created the release or **which exact bytes** were approved. Tags can be reassigned; accounts with push permissions can be abused; an image with vulnerabilities can still be pulled successfully.

Image signing adds cryptographic proof bound to the image contents. Traditional signing relies on a long-lived private key stored in a CI secret, KMS, or HSM. That model remains practical in many settings, yet adds operational overhead: generating and storing keys, restricting access, granting pipeline permissions, rotating, handling key leaks, and tracking which key belongs to which publisher.

**Sigstore keyless signing** solves this differently: the signing step uses an **ephemeral key** and a short-lived certificate binding the public key to an **identity authenticated via OpenID Connect (OIDC)**. Operators do not have to generate, distribute, and safeguard a long-lived private signing key for every pipeline. Verifiers trust a Sigstore **trust root** and check the specific identity and issuer authorized by the organization to sign.

This lesson belongs to the **Image Verification** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. Across container security from build to registry and runtime, image signing generates origin evidence that CI/CD, registries, and admission policies can verify before running workloads. Signing **does not replace** CVE scanning, SBOM checks, secrets management, Linux capability restrictions, Pod policies, or runtime monitoring.

**Learning objectives:**

1. Explain how Cosign, OIDC, Fulcio, Rekor, and trust roots work together in keyless signing.
2. Distinguish signing identity, OIDC issuer, ephemeral keys, short-lived certificates, signatures, and transparency log evidence.
3. Sign an OCI container image **by digest**, then verify against the expected identity and issuer.
4. Integrate signing into GitHub Actions without placing a private signing key in repository secrets.
5. Build negative tests: wrong digest, wrong identity, wrong issuer, unsigned artifact, and untrusted workflow.
6. Propose fail-closed policies in CI/Kubernetes, investigation workflows, and remaining limitations of the keyless model.

## 2. Which Questions Must a Signature Answer?

When consuming an image, security teams should separate at least four questions:

| Question | Appropriate Evidence / Tool | Is a Keyless Signature Enough? |
| --- | --- | --- |
| **Do the contents match the signed image?** | Image digest and signature verification over the digest | Yes, when cryptography and exact artifact match |
| **Who or which workload signed it?** | Certificate identity, OIDC issuer, root CA/trust policy | Can confirm the authenticated identity; policy must be configured |
| **From which source/runner and process was the image built?** | Provenance/in-toto attestation, CI metadata, workflow policy | A bare signature alone does not prove the full build process |
| **Is the image safe to run?** | SBOM, vulnerability scan, configuration checks, and runtime policy | No; signatures do not detect malware/CVEs |

**Example:** An image containing a package with a critical CVE can still be validly signed by the company's CI. A passing signature check tells you the artifact was signed by an eligible identity, **not that the image is vulnerability-free**.

A common control flow is **build → scan + policy → sign → verify → promote → deploy**, all bound to the same image digest. Whenever the digest changes, re-evaluate policy accordingly.

## 3. Architecture of Sigstore Keyless Signing

### 3.1. Components

| Component | Role |
| --- | --- |
| **Cosign** | CLI to sign and verify images/OCI artifacts, with keyless support |
| **OIDC identity provider (IdP)** | Authenticates users or CI workloads, issuing tokens containing issuer and claims |
| **Fulcio** | Certificate Authority (CA) that verifies OIDC tokens and issues short-lived code-signing certificates binding an identity to an ephemeral public key |
| **Rekor** | Transparency log for publishing and auditing signing-event and timing evidence; aids anomaly detection |
| **OCI Registry** | Stores the image alongside linked signatures/certificates or artifacts/bundles per Cosign/OCI mechanisms |
| **Sigstore trust root** | Trusted root keys/certificates used to verify Fulcio, Rekor, and timing evidence; Sigstore distributes root metadata via TUF |

**"Keyless" (no long-lived key management)** here means users/CI do not store a fixed **private signing key**. It does **not mean signing without keys**: Cosign still generates an ephemeral keypair and signs with the private key. That private key lives only for the duration of the signing operation, while the certificate binds the public key to an identity.

### 3.2. Signing Flow

~~~mermaid
sequenceDiagram
    participant CI as CI job / Signer
    participant IDP as OIDC Provider
    participant F as Fulcio CA
    participant R as Rekor log
    participant REG as OCI Registry
    participant V as Verifier
    CI->>REG: Build and push image by digest
    CI->>CI: Generate ephemeral keypair
    CI->>IDP: Authenticate user/workload
    IDP-->>CI: OIDC token with issuer and claims
    CI->>F: CSR/public key and OIDC token
    F->>IDP: Verify token information
    F-->>CI: Short-lived cert binding identity + public key
    CI->>CI: Sign image digest with ephemeral private key
    CI->>R: Record signing/transparency evidence
    R-->>CI: Timestamp and inclusion proof
    CI->>REG: Publish signature/certificate/evidence
    CI->>CI: Finish, discard ephemeral private key
    V->>REG: Fetch image digest and signature evidence
    V->>V: Check trust root, signature, log, issuer, identity
~~~

Implementation details can vary across Cosign versions and signature/bundle formats; the diagram shows the key trust boundaries. With the public Sigstore instance, identities and signing metadata may become publicly visible in the transparency log. **Never use public keyless logging for sensitive identifying data or internal metadata without a privacy review.**

### 3.3. Short-Lived Certificates Remain Verifiable Later

Fulcio certificates have short lifetimes. That does **not** mean an image signed yesterday becomes invalid once the certificate expires: the verifier evaluates trusted signing-time evidence showing the signing occurred within the certificate's validity window, along with CA chain, signature, log/bundle, and policy. Conversely, checking only that a certificate was once valid is not enough to accept an image.

### 3.4. What Must Be Trusted in the Keyless Model

Verifiers must trust the right **Fulcio CA**, **Rekor/TSA public keys**, and trust root configuration. Simultaneously, policy must specify the allowed **OIDC issuer** and **certificate identity**. Simply accepting "any valid Sigstore certificate" lets someone else sign an image and pass overly permissive checks.

~~~text
Trust root (Fulcio/Rekor/TUF)
        ↓
Fulcio certificate + log evidence
        ↓
Exact certificate identity + OIDC issuer
        ↓
Signature over exact OCI image digest
        ↓
Policy decision: allow or deny
~~~

## 4. Comparing Keyless, Fixed Keys, and KMS Signing

| Criterion | Private Key in CI Secret | KMS/HSM | Sigstore Keyless |
| --- | --- | --- | --- |
| Operator holds private key | Yes, must protect file/secret | Key resides in KMS/HSM; manage usage rights | No long-lived private signing key stored |
| Signer identity | Inferred from key access and organization-managed metadata | IAM principal + KMS/attestation config | OIDC identity bound into short-lived certificate |
| Key lifecycle | Manually generate/rotate/revoke | KMS lifecycle and IAM management | Ephemeral signing key; manage identity, CI, and trust roots |
| If CI is compromised | Attacker can steal key and sign later | Can abuse KMS permissions while session lasts | Can request OIDC token and sign while CI permissions hold |
| Verification | Pinned/allowed public key | Public key/KMS trust policy | Fulcio/Rekor trust root + identity + issuer policy |
| Audit trail | System-dependent | KMS audit and pipeline logs | Transparency log plus CI/registry audits |

Keyless reduces the risk of **long-term private key exfiltration and reuse**, yet does not eliminate the risk of **CI job or OIDC identity compromise**. A workflow holding **id-token: write** and **packages: write** must be protected like a production signer.

## 5. Environment Setup and Lab Conventions

The following examples illustrate **Cosign 3.x** and an OCI-compliant registry; some flags, bundle formats, and signature storage modes changed between Cosign 2.x and 3.x. In real environments, use an organization-approved, security-patched Cosign release. Check documentation for your version and run **cosign version** before copying examples.

**Prerequisites:**

- Docker/Buildx and push access to your own test registry repository (e.g., **ghcr.io/OWNER/keyless-lab**).
- Cosign installed and able to run **cosign version**.
- Registry authentication (Docker login or credential helper) and read access to published signatures/artifacts.
- Network reachability to the OIDC issuer, Fulcio, Rekor, and public Sigstore registry if using the public instance.
- A compatible OIDC account for interactive signing, or a GitHub Actions workflow for automated signing.

**Check tools:**

~~~bash
docker buildx version
docker login ghcr.io
cosign version
~~~

**Never enter real credentials into documents or shared terminals.** With GHCR, prefer **docker login --password-stdin** using a least-privilege token or credential helper. Practice on a disposable image repository that can be deleted after the lab.

**Privacy warning:** Keyless signing with public Sigstore can publish certificate identity/metadata in Rekor. Do not test with sensitive emails or repositories unless organizational policy permits it.

## 6. Lab A — Signing a Container Image by Digest

### 6.1. Create a Safe Sample Image

In an isolated lab directory, create **Dockerfile**:

~~~dockerfile
FROM alpine:3.21
LABEL org.opencontainers.image.title="sigstore-keyless-lab"
USER 65532:65532
CMD ["/bin/sh", "-c", "printf '%s\n' 'keyless-lab-ok'"]
~~~

Use no secrets or internal source code for this lab. Depending on your host, **linux/amd64** may require another platform; this exercise uses a single platform to simplify digest verification.

### 6.2. Build and Push the Image

~~~bash
# Replace OWNER with your ghcr.io namespace.
IMAGE_REPO="ghcr.io/OWNER/keyless-lab"
TAG="lesson-004"

docker buildx build \
  --platform linux/amd64 \
  --tag "$IMAGE_REPO:$TAG" \
  --push \
  .
~~~

**The image must live in a registry:** **cosign sign** for container images works against registries/referrers, not merely images sitting only in the local Docker Engine.

Capture the digest returned by build or inspect:

~~~bash
docker buildx imagetools inspect "$IMAGE_REPO:$TAG"
~~~

This displays **Digest: sha256:...** for the artifact. Copy the real digest from the inspection output; the snippet below contains a placeholder to replace:

~~~bash
# REPLACE SHA256_64_HEX with the real 64-character hex string.
DIGEST="sha256:SHA256_64_HEX"
IMAGE_REF="$IMAGE_REPO@$DIGEST"

# Guard against leaving the placeholder unreplaced.
case "$IMAGE_REF" in
  *SHA256_64_HEX*) echo "Real image digest not substituted" >&2; exit 1;;
esac

docker buildx imagetools inspect "$IMAGE_REF"
~~~

Using **IMAGE_REF with `@sha256`** instead of only a tag binds signatures and verification checks to the exact identified manifest/index. For multi-arch images, capture both the index digest and per-platform digests; never confuse the index digest with an individual architecture's manifest digest.

### 6.3. Keyless Signing

~~~bash
cosign sign --yes "$IMAGE_REF"
~~~

In an interactive shell, Cosign may launch a browser/prompt for OIDC login to obtain a certificate from Fulcio. In GitHub Actions, Cosign can use the job's OIDC token when properly permitted. **--yes** confirms CLI interactive prompts/Sigstore terms; it does not skip identity verification or make the artifact trusted automatically.

Output typically details certificate/identity info, transparency log operations, and pushing the signature to the registry. **No static private signing key is saved to a secret manager**; the ephemeral key lives only for the signing session.

Confirm that the registry permits publishing signature artifacts per Cosign/OCI mechanics. Cosign 3.x uses OCI 1.1 referrers for signatures on compatible registries. For registries with limited referrer support, consult product compatibility/migration docs rather than guessing whether the signature was saved.

### 6.4. Verifying with a Specific Identity

**The verifier must know in advance who is authorized to sign.** Define the expected identity from an approved signer list (OIDC email or specific CI workflow) and the trusted issuer from IdP/Sigstore configuration. Never copy arbitrary values found inside a signature and assume they are sufficient.

Example when the signer uses **direct Google OIDC** and the certificate issuer is **https://accounts.google.com**:

~~~bash
EXPECTED_IDENTITY="signer@example.com"
EXPECTED_ISSUER="https://accounts.google.com"

cosign verify \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  "$IMAGE_REF"
~~~

Replace **signer@example.com** with the actual organization-approved identity; **the issuer in the example applies only if the login flow issuing the certificate is Google directly**. Some interactive flows use the Dex/Sigstore OIDC broker with a different issuer. On mismatch, check the signing method and certificate and update policy based on a trusted IdP—never widen to wildcards.

**PASS criteria:**

- Cosign exits with code **0**.
- Signature binds to the exact requested digest.
- Certificate chain terminates at a trusted root.
- Both OIDC identity **and** issuer match the allowlist.
- Timestamp/transparency evidence is valid under current verification rules.

**Note:** Exit code 0 proves only what the command and trust policy actually checked. If the identity policy is overly broad, the outcome may be cryptographically valid yet insufficient for deployment authorization.

## 7. Lab B — Negative Testing: When Must Verification Fail?

Negative tests are essential to prove the policy blocks unauthorized signers, wrong identity issuers, and unsigned artifacts. Use the **IMAGE_REF signed in Lab A** and vary only verification parameters; never modify or delete production artifacts.

### 7.1. Wrong Identity

~~~bash
cosign verify \
  --certificate-identity "attacker@example.invalid" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  "$IMAGE_REF"
~~~

**Expected:** Non-zero exit code, even though the image signature remains intact. If it succeeds, review how signer/identity and tooling are configured; the test is failing to discriminate.

### 7.2. Wrong OIDC Issuer

~~~bash
cosign verify \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "https://issuer.example.invalid" \
  "$IMAGE_REF"
~~~

**Expected:** Failure. Matching certificate identity **is insufficient** when the OIDC issuer differs.

### 7.3. Different Digest

A tag can be overwritten with a new digest lacking a valid signature for that new digest. To test safely, **build a separate test image** in the same registry with different contents, push it, and attempt to verify it under the exact policy before signing:

~~~bash
# Illustrative only: paste the REAL digest of the unsigned test image.
UNSIGNED_REF="ghcr.io/OWNER/keyless-lab@sha256:REPLACE_WITH_UNSIGNED_DIGEST"

cosign verify \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  "$UNSIGNED_REF"
~~~

**Expected:** Failure because no matching signature/evidence exists for the test digest. Ensure the test image is genuinely unsigned. Never assume a signature for **tag A** carries over when that tag is reassigned to a new image.

### 7.4. Interpreting Test Results

| Test | Expected Outcome | Meaning |
| --- | --- | --- |
| Right digest, right identity, right issuer | PASS | Signing and verification policy align |
| Identity outside allowlist | FAIL | Policy enforces exact signer rather than trusting any CA |
| Different OIDC issuer | FAIL | Distinguishes token issuing authority |
| Unsigned digest | FAIL | Rejects artifacts merely present in registry |
| Altered/invalid signature | FAIL | Rejects invalid cryptographic proof |
| Network/log/trust root unverifiable | FAIL or follow designed trusted offline mode | Never silently disable checks to "fix" errors |

**Never use `--certificate-identity-regexp='.*'` and `--certificate-oidc-issuer-regexp='.*'`** in production policies: they may be used for exploratory learning, yet fail to prove an artifact was signed by the right authorized workflow.

## 8. Automated Signing in GitHub Actions Without Private Signing Keys

GitHub Actions supports OIDC tokens for workflows. When a job has **id-token: write**, Cosign can request a Fulcio certificate for the workflow identity. The identity typically reflects the workflow path and branch ref; the GitHub Actions issuer is **https://token.actions.githubusercontent.com**.

### 8.1. Illustrative Workflow

Example **.github/workflows/sign-image.yml** in repository **OWNER/REPO**. Customize **OWNER/REPO**, **OWNER/IMAGE**, GHCR policy, and scan conditions for your organization. Action versions are illustrative; production should pin reviewed commit SHAs and audit workflow dependency updates.

~~~yaml
name: Build and sign container
on:
  push:
    branches: [main]

permissions:
  contents: read
  packages: write
  id-token: write

jobs:
  build-sign-verify:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest

    steps:
      - name: Checkout trusted commit
        uses: actions/checkout@v4

      - name: Enable Buildx
        uses: docker/setup-buildx-action@v3

      - name: Log in to GHCR
        uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Install Cosign
        uses: sigstore/cosign-installer@v4

      - name: Build and push
        id: build
        uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ghcr.io/OWNER/IMAGE:${{ github.sha }}

      # Insert real scan/SBOM/policy gate here.
      # Job MUST halt if policy fails, before signing.

      - name: Sign exact pushed digest
        env:
          IMAGE: ghcr.io/OWNER/IMAGE
          DIGEST: ${{ steps.build.outputs.digest }}
        run: |
          cosign sign --yes "$IMAGE@$DIGEST"

      - name: Verify release identity and digest
        env:
          IMAGE: ghcr.io/OWNER/IMAGE
          DIGEST: ${{ steps.build.outputs.digest }}
        run: |
          cosign verify \
            --certificate-identity \
              "https://github.com/OWNER/REPO/.github/workflows/sign-image.yml@refs/heads/main" \
            --certificate-oidc-issuer \
              "https://token.actions.githubusercontent.com" \
            "$IMAGE@$DIGEST"
~~~

**Key explanations:**

- **id-token: write** permits the job to request an OIDC token without supplying a private signing key. **packages: write** grants push access for images/signatures to GHCR under the authorized repo/namespace.
- The workflow runs only from **main** in this example. Branch protection, workflow edit permissions, reviews, and runner controls are part of the trust model.
- **docker/build-push-action** outputs the pushed image digest, letting Cosign sign **$IMAGE@$DIGEST** rather than a mutable tag.
- **cosign verify** checks against the **exact workflow path** and GitHub Actions issuer, with no wildcards.
- The example marks a policy gate placeholder. Production needs explicit scanners, SBOMs, provenance, and blocking thresholds; a placeholder comment is not an active security control.
- With reusable workflows, self-hosted runners, different triggers, or other release branches, identities/claims can change; verify actual identities and update policies deliberately.
- For private registries, confirm OCI signature/referrers support and that the job can push signatures.

### 8.2. Blocking Signing from Untrusted Sources

Never grant **id-token: write** and production push permissions to jobs executing code from unreviewed fork pull requests. Attackers can alter CI-executed scripts, grab OIDC tokens during the run, or instruct Cosign to sign arbitrary digests if permissions are overly broad.

Practical controls:

1. Restrict signing jobs to protected release/`main` branches with branch protection and `CODEOWNERS` reviews on workflows.
2. Sign only artifacts from built/tested commits; match digests across build outputs, scans, and signing steps.
3. Isolate untrusted-code build jobs from high-privilege signing/release jobs; pass artifacts/digests only across validated channels.
4. Pin actions by reviewed commit SHA, minimize `GITHUB_TOKEN` scopes, and restrict re-runs from untrusted actors.
5. Record repository, workflow ref, commit SHA, build ID, image digest, scan results, and signing identity.
6. Never convert OIDC tokens into long-lived secrets or print internal tokens/certificates in logs.

**Signing with the right workflow identity** proves that identity held signing permission at that instant, not that the workflow wasn't modified maliciously. Protect the release pipeline in Git and runners.

## 9. From Signatures to Kubernetes Image Policies

### 9.1. Separate Enforcement Points

Verification typically occurs at three points:

- **CI before promotion:** Verify signatures and provenance before promoting an image to the release registry.
- **Admission at Pod creation:** Verify the image holds a valid signature, permitted issuer/identity, policy-compliant digest, and other rules.
- **Periodic checks:** While images run, re-check against updated CVE/trust policies and replace workloads if digests fall out of compliance.

Kubernetes by default **does not automatically verify Cosign keyless signatures** merely because a manifest specifies an image digest. You need an explicitly integrated and configured admission policy/controller (e.g., Sigstore Policy Controller or Kyverno with version-compatible `verifyImages`).

### 9.2. Digest- and Identity-Based Policy

A minimal policy should require:

~~~yaml
# Logical condition example; NOT a directly runnable Kyverno/Gatekeeper manifest.
allowedImage:
  registry: ghcr.io
  repository: OWNER/IMAGE
  requireDigest: true
  signature:
    provider: sigstore-keyless
    certificateOIDCIssuer: https://token.actions.githubusercontent.com
    certificateIdentity: https://github.com/OWNER/REPO/.github/workflows/sign-image.yml@refs/heads/main
    requireValidFulcioChain: true
    requireTrustedTransparencyEvidence: true
  release:
    requirePassedVulnerabilityPolicy: true
    requireSBOM: true
~~~

This is a conceptual learning design; actual enforcement schemas and syntax depend on your policy engine, version, and registry signature lookup mechanism. Running **cosign verify** in CI also does not protect Kubernetes if Pods deploy a different digest than verified.

**Use digests in deployment manifests:**

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: keyless-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: keyless-demo
  template:
    metadata:
      labels:
        app: keyless-demo
    spec:
      containers:
        - name: demo
          image: ghcr.io/OWNER/IMAGE@sha256:REPLACE_WITH_VERIFIED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            capabilities:
              drop: ["ALL"]
~~~

Replace the placeholder with a real digest before applying. Lab images must satisfy `securityContext`; here the test image sets **USER 65532:65532**. Depending on runtime, real apps still require seccomp, read-only root filesystem, NetworkPolicy, Pod Security, secrets, and resource limits.

**Never rely solely on `imagePullPolicy`:** **imagePullPolicy: Always** forces runtime registry checks yet does not replace signature or issuer/identity verification.

### 9.3. Fail-Closed and Exceptions

When policy requires a valid signature, unreachable signatures, stale trust roots, mismatched issuers, or invalid log evidence should block the image under fail-closed design. If the organization requires a break-glass path to restore services, require approval, time limits, auditing, and post-incident review; avoid permanent **allow unsigned** rules.

## 10. Timing Evidence, Transparency Logs, and Offline Verification

### 10.1. What Role Does Rekor Play?

Rekor provides a transparency log enabling discovery and auditing of signing events. Transparency logs help spot anomalous signatures and corroborate signing timestamps, yet:

- **An entry appearing in Rekor does not mean the artifact was approved.**
- Signing via a compromised identity can still be logged validly.
- Transparency logs do not replace monitoring and response for misbehaving signers.
- Deleting an image/tag from a registry does not necessarily erase evidence already published in the log.

Organizations should monitor authorized signing identities/repositories and investigate any artifact outside expected release pipelines.

### 10.2. Trust Roots and Verifier Versions

Cosign needs trusted roots for Fulcio and Rekor, distributed by Sigstore via TUF/trusted-root mechanisms. **Never disable log checks or swap trust roots for keys pulled from untrusted artifacts just to make verification succeed.**

Some Cosign 3.x builds prefer the **bundle** format; image signatures can reside as OCI 1.1 referrers in the registry. For blobs/files, **cosign sign-blob --bundle ...** and **cosign verify-blob --bundle ...** keep signature/certificate/proof packaged with the file. This flow differs from OCI image signing; never assume blob syntax applies verbatim to images.

~~~bash
# Example signing a standalone test file only, NOT an OCI container image signing command.
printf 'test artifact\n' > artifact.txt

cosign sign-blob --yes \
  --bundle artifact.sigstore.json \
  artifact.txt

cosign verify-blob artifact.txt \
  --bundle artifact.sigstore.json \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

When building **air-gapped** environments, stage complete signatures/bundles, certificates, timestamp proofs, trusted root metadata, and offline verification modes supported by your verifier version. **Never assume a bare `.sig` file alone suffices.** If log/trust evidence cannot be verified per policy, fail or invoke a documented exception process.

### 10.3. Time-Bounding and Policy Monitoring

A short-lived certificate valid at signing time does not guarantee the signer remains authorized to sign releases today. When an identity/workflow has privileges revoked, update allowlists/policies and decide explicitly on previously released artifacts; transparency records do not automatically revoke signatures.

## 11. Limitations and Risks to Recognize

| Risk | Why Keyless Does Not Solve It Alone | Compensating Controls |
| --- | --- | --- |
| Account or CI workflow compromised | Attacker can request OIDC tokens and sign while holding permissions | Branch protection, OIDC audience, runner isolation, least privilege |
| Compromised build workflow or injected malware | Signer still presents a valid identity | Source reviews, pin dependencies/actions, attestations, and policy gates |
| Image contains CVEs/malware | Signatures prove origin/cryptographic binding, not safety | SBOM, scanners, threat intel, runtime controls |
| Tag modified | Tags are names that can point to other digests | Sign/verify/deploy by digest |
| Registry lacks signature/referrer support | Cannot store/discover signature evidence | Verify compatibility, retention, and signature repo config |
| Overly broad trust policy | Any Sigstore signer passes | Exact identity and exact issuer, disallow wildcards |
| OIDC issuer/CA/log outage | Keyless relies on external issuance/verification parties | Update trust roots, monitor advisories, planned fail-closed handling |
| Signing leaks identifying metadata | Fulcio/Rekor publish metadata/certificate identities | Privacy review, authorized workload identities, private Sigstore if needed |
| Right image signed, wrong image deployed | Digest changed between checks and rollout | Pass immutable digests, admission verification, and audits |
| Signer revoked yet old signatures persist | Transparency logs retain historical entries | Trust/revocation policies, release tracking, and workload replacement |

**Never write a policy of "any signature suffices".** Minimum safety requires a valid signature over the exact digest **and** an authorized identity/issuer. Organizational policy must also combine CVEs, SBOMs, provenance, platforms, and registry controls.

## 12. Troubleshooting

| Symptom | Common Causes | How to Investigate |
| --- | --- | --- |
| **No matching signatures** | Unsigned image, wrong digest, or signature stored in another registry | Check real digest, signature/referrers repo, and read permissions |
| **certificate identity mismatch** | Wrong email/workflow, different branch, different reusable workflow | Compare policy against Fulcio-issued identity and trusted workflow |
| **OIDC issuer mismatch** | Confused interactive issuer with GitHub Actions or Dex broker | Use exact issuer of the organization-trusted signer |
| Unable to obtain OIDC token in CI | Missing **id-token: write**, insufficient job permissions, or wrong issuer | Check permissions/event/runner and least-privilege scopes |
| Signing fails to push signature | Registry/repository forbids artifact writes, missing credentials | Check push permissions, tokens, OCI referrer compatibility |
| Verification fails on Fulcio/Rekor/TUF | Network issues, stale/broken trust root, or insufficient evidence | Check trust configuration, connectivity, and Cosign version; never disable verify |
| Blob signed with bundle yet image verify finds nothing | Confused `sign-blob` flow with OCI image signing | Verify artifact type and matching command |
| Verify PASSES in CI yet Pod runs another image | Deployed mutable tag or pipeline used a different digest | Compare image digests across CI, registry, and Pod `imageID` |
| Signature has right identity yet build origin is suspicious | CI altered/compromised, missing policy gate | Audit workflow SHA, branch protection, provenance, and logs |

**Note:** Debug logs can contain OIDC and registry metadata. Restrict log access, never print raw tokens, and avoid `set -x` during credential steps.

## 13. Incident Response When a Signer Is Abused

Suppose a release branch or GitHub workflow is modified without authorization, letting an attacker use the workflow's valid identity to sign a malicious digest.

1. **Scope:** identify signed digests, certificate identity, issuer, build ID, commit SHA, workflow ref, Rekor entry timestamps, and registries holding the artifact.
2. **Cut access:** disable the signing job or restrict OIDC/package permissions; lock affected branches/repositories/runners and quarantine the digest in the registry where possible.
3. **Update policy:** place affected digests and/or identities on a deny policy; never let valid signatures from a compromised workflow continue being accepted.
4. **Locate workloads:** find `imageID`/digests running in clusters; isolate or roll out back to verified images.
5. **Investigate:** inspect workflow definitions, commits, `GITHUB_TOKEN` scopes, OIDC claims, artifact digests, SBOMs, provenance, and runtime events.
6. **Remediate:** fix workflows/runners, update dependencies, rebuild/rescan from trusted sources, then sign and promote a new digest.
7. **Preserve evidence:** retain transparency records, audit logs, and decision chains. Rekor entries are not an instant revocation switch; enforce denials in policy and release systems.

**Academic point:** Keyless reduces the need to rotate long-lived private signing keys; when a signing workload is compromised, you still must **revoke identity permissions, fix CI, block digests, and audit all signed artifacts**.

## 14. Comprehensive Exercise with Acceptance Criteria

**Context:** A team builds an API application in GitHub Actions, pushes images to GHCR, and deploys to Kubernetes. Currently only image tags and vulnerability scans are checked; there is no proof of the signing workflow's identity.

**Tasks:**

1. Create a secret-free lab image, build, and push to a test repository.
2. Determine the real digest via **docker buildx imagetools inspect**; record the tag ↔ digest mapping.
3. Keyless-sign with Cosign using an authorized OIDC account (or GitHub Actions).
4. Verify using **exact certificate identity**, **exact certificate OIDC issuer**, and image reference with **@sha256:**.
5. Run at least three negative tests: wrong identity, wrong issuer, and unsigned digest.
6. Author a GitHub Actions pipeline granting OIDC and package push permissions solely to the signing job on a trusted branch, signing the exact build output digest.
7. Design an admission policy denying unsigned/untrusted identities, with no wildcards.
8. Explain how image scanning and SBOM/provenance evaluation occur before signing, plus a response plan if the signer is compromised.

### Acceptance Checklist

| Criterion | Evidence |
| --- | --- |
| Approved Cosign version installed | **cosign version** and verified install source |
| Image exists in registry | Image reference and actual digest |
| Keyless signing succeeded | Signing command exit code 0; signature/certificate published |
| Verified against right signer | Verify command exit code 0 with policy identity + issuer |
| Wrong signers blocked | Negative tests for identity and issuer return non-zero |
| Unsigned artifacts blocked | Negative test with different/unsigned digest fails |
| CI holds no long-lived signing key | Workflow OIDC permissions, no private signing key secret |
| No runtime bypass | Digest-pinned manifests, admission/policy, and staging test results |
| Signature not confused with safety | Scans/SBOM/provenance and policy gate results present |
| Incident plan defined | Runbook to revoke signer privileges, deny digests, and roll out |

### Self-Check Questions

1. Does "keyless" mean no asymmetric cryptography occurs, or no long-lived signing key management is needed?
2. Why can a short-lived Fulcio certificate still verify a signature created earlier?
3. If **cosign verify** checks only signature validity without pinning issuer/identity, what risk remains?
4. Why sign images by digest rather than solely by tag?
5. What capability does **id-token: write** grant in GitHub Actions, and which workflows should receive it?
6. Why can't a transparency log replace scanners or serve as an allowed-image list?
7. If a trusted signer is compromised and signs a malicious image, how must policy and workloads change?
8. Why distinguish an image index digest from architecture-specific manifest digests?

## 15. Enterprise Operational Checklist

### Before Signing

- [ ] Approved, up-to-date Sigstore trust root/Cosign version configured.
- [ ] Every image referenced by **digest**; specific platform or multi-arch index identified.
- [ ] OIDC signer restricted by repo, workflow, branch, event, and registry permissions.
- [ ] Pipeline signs only after build/test and policy gates (scan, SBOM, provenance where required).
- [ ] Registry verified to support signatures and store corresponding artifacts.

### During Signing and Verification

- [ ] Signed with keyless **cosign sign**, storing no long-lived private signing keys in secrets.
- [ ] Audited identity, issuer, commit, workflow ref, image digest, and signing outcome.
- [ ] Verified exact digest, **exact certificate identity**, and **exact OIDC issuer**.
- [ ] Never used `.*` regexes or skipped log/trust-root checks to bypass errors.
- [ ] Tested wrong identity, wrong issuer, unsigned digest, and corrupted signature scenarios.

### During Deployment and Response

- [ ] Admission/policy controller enforces denying unsigned/untrusted images.
- [ ] Pod image references point to exact verified digests; allowed registries controlled.
- [ ] Image scanning, SBOMs, and runtime policies remain enforced.
- [ ] Monitoring active on transparency logs and out-of-band/unexpected signing activity.
- [ ] Procedures ready to revoke signer rights, block digests, investigate provenance, and roll out patched images.
- [ ] Privacy of certificate identities and offline verification requirements (if air-gapped) evaluated.

## 16. Reference Links and Takeaways

**Official technical sources for version-specific syntax checks:**

- Sigstore — Keyless signing overview: https://docs.sigstore.dev/cosign/signing/overview/
- Sigstore — Signing containers: https://docs.sigstore.dev/cosign/signing/signing_with_containers/
- Sigstore — Verifying signatures: https://docs.sigstore.dev/cosign/verifying/verify/
- Sigstore — OIDC usage in Fulcio: https://docs.sigstore.dev/certificate_authority/oidc-in-fulcio/
- Sigstore — Registry support: https://docs.sigstore.dev/cosign/system_config/registry_support/
- Sigstore — Cosign releases: https://github.com/sigstore/cosign/releases

**Key Takeaways:**

- **Keyless** does not mean zero private keys; Cosign uses ephemeral keys and Fulcio authenticates OIDC identities.
- **Rekor** provides transparency evidence; **Fulcio** issues short-lived certificates; **trust roots** anchor verification.
- **Signatures must be verified against exact digest, identity, and issuer**, not merely confirmed "signed".
- Signatures prove the relationship between signer and artifact, not that the image lacks CVEs or followed clean build policies.
- Protect OIDC workflows, registries, SBOMs, scanners, admission policies, and runtimes to complete container security.
