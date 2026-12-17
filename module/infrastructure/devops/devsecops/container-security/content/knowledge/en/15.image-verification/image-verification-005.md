# Verifying Signer Identity and Identity Providers

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Image Verification  
> **Focus:** Do not stop at a cryptographically valid signature; determine **who signed the image**, **which identity provider attested that identity**, **which exact object was signed**, and **whether that identity is authorized to publish images to the target environment**.

## 1. Learning Objectives and Opening Scenario

After this lesson, learners will be able to:

1. Distinguish **cryptographic signature verification**, **signer identity authentication**, **Identity Provider (IdP)**, and **release policy authorization decisions**.
2. Explain the relationship between image digest, OCI signature, public key, X.509 certificate, OIDC issuer, certificate identity, and signing time.
3. Read key-based and keyless verification requirements with Sigstore/Cosign without confusing "valid signature" with "trusted image".
4. Define explicit constraints for CI/CD workflows, repositories, branches/tags, signers, and issuers; recognize overly broad match rules.
5. Handle identity spoofing, key compromise, unapproved workflows, tag digest changes, expired certificates, and missing signing-time proofs.
6. Practice evaluating policies on synthetic data, signing/verifying with lab keys, preparing keyless image verification commands, and rehearsing Kubernetes admission decisions.

**Scenario:** The registry contains `registry.example.invalid/payments/api:stable` and a tool reports "signature verified". The team discovers the image was signed by an experimental workflow in a repository unrelated to the release project, even though the signature is valid and the certificate was issued by a verifiable digital CA. Checking only the signature without constraining **certificate identity** and **OIDC issuer** lets an organization accept images signed by **an entity lacking production release authority**.

Within `DEVSECOPS_CONTAINER_SECURITY`, image verification complements secure builds, CVE scanning, SBOMs, registry protection, secrets management, and Kubernetes admission policies. The ultimate goal is deploying only artifacts with **exact digests, provenance evidence, and signatures from identities satisfying workload policy**.

## 2. Four Questions to Answer Before Trusting an Image

When an image carries a signature, separate four questions:

| Question | Verification Mechanism | What Cannot Be Concluded From That Check Alone |
|---|---|---|
| **What exact content was signed?** | Image manifest/index digest, payload, and subject binding | That the current tag still points to the same content after signing |
| **Is the signature cryptographically valid?** | Public key/certificate and verification algorithm | That the key holder holds production release authority |
| **Who is the signer and which IdP authenticated them?** | Certificate, subject/SAN, OIDC issuer, trust chain, attestation | That the workflow was reviewed, code is clean, or runner wasn't compromised |
| **Is the signer authorized to sign this artifact?** | Policy over repo/workflow/ref, environment, role, digest, provenance, approval | That the image has no CVEs, secrets, or runtime issues |

**Comparison examples:**

- Image A is validly signed with a development team's public key, yet that key is not on the production publisher list: **fail**.
- Image B has a valid keyless certificate and trusted OIDC issuer, yet its identity belongs to a public repository managed by someone else: **fail**.
- Image C was signed by the right release workflow identity, yet tag `stable` was later repointed to unsigned digest D: **fail for digest D**.
- Image E has a matching signature and identity, yet originated from an untrusted PR or a release lacking approval: **check remaining origin conditions**, do not auto-accept.

An image is accepted only when **all required conditions pass together**, not upon finding a single "green" attribute.

## 3. Terminology: Signer, IdP, Certificate Authority, and Registry

| Term | Role | Example |
|---|---|---|
| **Signer** | Entity executing the signing operation and controlling a private key or receiving ephemeral signing capability | Release workflow, signer service, authorized robot account |
| **Public key** | Key used to verify signatures created by the corresponding private key | Verification key pinned in policy |
| **X.509 certificate** | Binds a public key to identity/attributes and a certificate issuance chain | Short-lived signing cert issued by Fulcio |
| **Certificate Authority (CA)** | Issuer/authenticator of certificates | Fulcio in the Sigstore model |
| **Identity Provider (IdP)** | Authenticates identities and issues assertions/tokens for subjects | GitHub Actions OIDC, GitLab CI, or configured IdP |
| **OIDC issuer** | Identifier of the token issuer; typically appears in the `iss` claim | `https://token.actions.githubusercontent.com` |
| **OIDC subject** | Identifier of the authenticated subject in the `sub` claim, provider- and config-dependent | Repository/ref/environment/workload identity |
| **Certificate identity** | Identity extracted from the signing certificate, commonly SAN URI/email in keyless mode | Release workflow URI |
| **Registry** | Stores and distributes OCI manifests, blobs, and signatures/attestations | Internal or managed container registry |
| **Verifier/policy engine** | Checks evidence and renders an allow/deny decision for the artifact | Cosign in CI, admission controller in Kubernetes |

**Two concepts named "issuer" must not be merged.** An X.509 certificate has a **certificate issuer** (the CA that issued the cert); an OIDC token has an **OIDC issuer** (the IdP that issued the token). In keyless Sigstore, evaluate **both the trusted CA chain and the allowed OIDC issuer**, plus the specific identity recorded in the certificate.

### 3.1. Example of a Trusted Identity in a Pipeline

Suppose a company specifies that production images may only be signed by the release workflow in the official repository:

```text
Registry repository:
  registry.example.invalid/payments/api

Trusted OIDC issuer:
  https://token.actions.githubusercontent.com

Expected certificate identity (illustrative GitHub Actions URI):
  https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0

Expected subject:
  registry.example.invalid/payments/api@sha256:<approved-digest>

Additional policy:
  workflow is protected, tag approval completed,
  attested source revision equals the approved release commit
```

Organization, workflow, and digest are hypothetical. Real identities must be read from certificates issued by the actual CI provider and matched against how that provider formats workflow identities; never guess an identity URI and deploy it to production.

## 4. Two Common Signing Models: Key-Based and Keyless

### 4.1. Long-Lived / Organizational Key Signing (Key-Based)

The release team generates/provisions a keypair. The private key lives in a KMS/HSM or secure vault; the public key is distributed to verifiers. Images are signed with the private key, and verifiers apply the public key and policy.

```mermaid
flowchart LR
  A["CI release job"] --> B["Signing service / KMS private key"]
  B --> C["Signature bound to image digest"]
  C --> D["Registry"]
  E["Verifier: trusted public key"] --> F{"Signature valid?"}
  D --> F
  F --> G{"Key permitted to sign this repo/env?"}
  G --> H["Allow or deny"]
```

**Strengths:** straightforward to model an enterprise trusted key set, works offline or in private networks, fits KMS/HSM workflows. **Limitations:** a signature under a key proves only that the signer could invoke that private key—it **does not inherently reveal which user or workflow ran**. If multiple pipelines share one key, attribution becomes harder.

Define separate policies for key ownership, provisioning, quotas, lifecycle, rotation, revocation, signing separation of duties, and auditing. Pinning a public key in policy **is insufficient** if any arbitrary pipeline can invoke the signing service.

### 4.2. Keyless Signing with OIDC and Short-Lived Certificates

In a typical Sigstore/Cosign flow:

1. The CI job authenticates to the IdP and receives a short-lived **OIDC token** carrying subject/issuer/audience.
2. Fulcio validates the assertion against trusted configuration and issues a short-lived X.509 certificate binding an ephemeral public key to that identity.
3. The job signs the digest with the corresponding ephemeral private key; signature and evidence are published/distributed.
4. The verifier checks the signature, certificate chain, identity in the certificate, **OIDC issuer**, and timing/transparency evidence per policy.
5. Policy decides whether that identity is authorized to publish this artifact.

```mermaid
sequenceDiagram
  participant CI as CI release workflow
  participant IDP as OIDC Identity Provider
  participant CA as Fulcio CA
  participant REG as OCI Registry
  participant LOG as Transparency log / Bundle
  participant VER as Verifier / Admission

  CI->>IDP: Request OIDC assertion for authorized workload
  IDP-->>CI: Short-lived token with iss, sub, aud
  CI->>CA: Request certificate for ephemeral public key
  CA-->>CI: Short-lived signing certificate
  CI->>REG: Publish signature bound to image digest
  CI->>LOG: Record / obtain transparency evidence if configured
  VER->>REG: Read image digest, signature, and certificate
  VER->>LOG: Verify bundle/inclusion/time per policy
  VER->>VER: Verify signature, issuer, certificate identity, subject
  VER-->>CI: Allow/deny via release/admission policy
```

**Do not misunderstand "keyless" as "no private key".** Keyless still uses a signing keypair, except the private key is **ephemeral** and identity is proven via OIDC and short-lived certificates rather than distributing a long-lived private key to CI jobs.

**Implementation note:** support for transparency logs, timestamps/bundles, roots of trust, and offline verification modes varies by Sigstore/Cosign version and deployment. In production, configure the trust root and require signing-time proofs per policy—never skip checks just to make commands pass.

### 4.3. Comparing the Evidence Sets

| Criterion | Key-Based | Keyless OIDC/Certificate |
|---|---|---|
| Primary anchor | Trusted public key/key ID | IdP-authenticated identity |
| Identity evidence | Key management processes, KMS audits, owner mappings | Certificate identity/SAN and OIDC issuer |
| Preventing private key reuse | Rotation, KMS policies, HSMs | Short-lived signing keys, yet runner/IdP still need protection |
| Workflow attribution | Relies on logs and signer invocation ACLs | Can embed exact workflow identity in certificate |
| Typical risks | Leaked private keys, overly broad key sharing | Overly broad issuer/subject rules, abused runners/OIDC tokens |
| Required policy checks | Which key signs which repo/environment? | Which issuer and exact identity/workflow/ref may sign? |
| Time validation | Signing timestamps/proofs per model | Especially important given short-lived certificates |

In both models, **trust policy** makes the authorization decision; pure cryptographic signature verification is only the baseline prerequisite.

## 5. OIDC Identities: Issuer, Subject, Audience, and Claims

### 5.1. Easily Confused Claims

An OIDC token (JWT) may contain claims such as:

| Claim | Meaning | How It Should Be Used |
|---|---|---|
| `iss` | Token issuer URL/identifier | Accept only permitted IdPs |
| `sub` | Authenticated subject, format depends on IdP | Constrain workflow/repository/ref or workload |
| `aud` | Intended token recipient | Reject tokens minted for other services |
| `exp`, `iat` | Expiration and issued-at timestamps | Enforce validity window, block stale tokens |
| `jti` | Token identifier if provided by IdP | Supports audit/replay defenses depending on service |
| Custom claims | Repo ID, workflow ref, environment, actor, commit | Additional policy checks if trusted and present |

Not every provider issues identical claims or uses the same `sub` structure. GitHub Actions may embed repository/event/environment in subject, whereas GitLab CI carries distinct pipeline/project/ref identifiers. Always rely on **provider documentation and real issued certificates** rather than guessing field names.

**Important:** Base64URL-decoding a JWT payload **does not verify the token**. Systems trusting an IdP must verify token signatures against trusted JWKS/keys, `iss`, `aud`, `exp`, and client/context bindings. When verifying image signatures, never accept an arbitrary claim JSON file sent by the signer; verify certificates and evidence anchored to an appropriate trust root.

### 5.2. Exact Issuer, Authorized Identity

Conceptual policy example:

```yaml
# POLICY PSEUDOCODE: not a ready-to-run Kyverno/Gatekeeper policy.
artifactPolicy:
  repository: registry.example.invalid/payments/api
  environment: production
  digestRequired: true
  allowedKeyless:
    oidcIssuer: https://token.actions.githubusercontent.com
    certificateIdentity:
      exact: https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0
  require:
    - trustedCertificateChain
    - validImageDigestSignature
    - validSigningTimeEvidence
    - approvedSourceRevision
    - provenanceMatchesBuild
  decision: deny-by-default
```

This example intentionally pins **one release**. Across multiple versions, use explicit conditional policies—such as protected tags, immutable project IDs, workflow allowlists, and independent release approvals. If regexes are used for identities, **anchor start/end** and escape special characters properly; avoid overly broad `.*`.

### 5.3. Do Not Look Only at Repository Name or Email

- An email identity may be valid yet lack production release authority; email ownership or scope can change.
- A repository with the same name under another organization is not a trusted source.
- A PR `build.yml` workflow must not implicitly sign releases; environment/branch/tag must be evaluated.
- A trusted OIDC issuer issues tokens for **vast numbers** of unrelated repositories/workloads; trusting every subject from an issuer is dangerously over-permissive.
- If the organization transfers repo ownership or refactors workflows, policies must be re-audited.
- Where environments require commit or runner binding, verify provenance/attestations separately; certificate identity alone may be insufficient.

### 5.4. Identity at Signing Time vs. Identity Today

A signature may have been created before a repository changed ownership, a workflow was deleted, or a role was revoked. During retrospective audits:

1. Verify certificate/identity and signing-time evidence.
2. Check trust policy for **signing time** or current policy depending on control goals.
3. Check whether issuer/signing infrastructure was compromised in that window.
4. Evaluate signer revocation or denylist status per organizational procedure.
5. Inspect provenance to confirm commit, workflow, approvals, and build run.

An expired keyless X.509 certificate **does not invalidate prior signatures** if trusted evidence proves signing occurred while the certificate was valid and policy allows it. Conversely, never skip time checks and blindly trust every signature under expired certificates.

## 6. Verifying with Sigstore/Cosign: What Is the Minimum Check?

### 6.1. Use Digests Instead of Mutable Tags

Digest-pinned reference:

```text
registry.example.invalid/payments/api@sha256:<verified-digest>
```

The `:stable` tag is a mutable alias. Signatures must be verified for the **exact artifact** the application actually pulls. For multi-arch images, know whether the verifier checks the **image index digest** or **platform manifest**; align signing/signature distribution with the signed subject level.

### 6.2. Keyless Verification Example with Explicit Identity and Issuer

Assuming the registry holds an image keyless-signed with Sigstore/Cosign, and the verifier host has configured trust roots and read access to signatures/evidence:

```bash
# Template only; replace all variables with verified values.
IMAGE='registry.example.invalid/payments/api@sha256:<real-approved-digest>'
EXPECTED_ISSUER='https://token.actions.githubusercontent.com'
EXPECTED_IDENTITY='https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0'

cosign verify \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  "$IMAGE"
```

**Never run literally with placeholders.** In real use:

- Confirm the image digest against trusted registry release metadata.
- Read the exact identity from the signing certificate or verified identity policy.
- Never omit `--certificate-identity` or `--certificate-oidc-issuer` "for convenience".
- Check `cosign version` and version-matched docs to verify how bundles, transparency, trust roots, and signing time are validated.
- Store verification results with timestamp, policy name, and digest—**never store registry access tokens**.

If the command fails due to missing signature, wrong issuer, wrong identity, untrusted CA/chain, insufficient timestamp proof, or network errors, classify the root cause. Never automatically turn failures into PASS.

### 6.3. Verification Example Using a Pinned Public Key

If the organization uses key-based signing:

```bash
IMAGE='registry.example.invalid/payments/api@sha256:<real-approved-digest>'
cosign verify \
  --key ./trusted-release.pub \
  "$IMAGE"
```

Here, you must have **a trusted method to authenticate `trusted-release.pub`** (governed via code review, policy, KMS mapping, or authenticated distribution). Fetching a public key from the same untrusted image repository and verifying with it creates a meaningless "self-trust loop".

**Key-based verification proves only that the signature matches the private key of the chosen public key.** To prove which workflow or actor signed, correlate the key ID with key-usage permissions, signing service logs, CI approvals, and provenance.

### 6.4. Mandatory Condition Matrix

| Check | If Failed | Risk if Skipped |
|---|---|---|
| Image digest matches subject | Deny | Tag swap or transferring signature to another artifact |
| Signature cryptographically valid | Deny | Tampered image or forged signature |
| Trusted root/certificate chain or pinned key | Deny | Attacker supplies self-signed cert/key to "self-sign, self-verify" |
| OIDC issuer on allowlist (keyless) | Deny | Token from another, untrusted IdP |
| Certificate identity matches policy (keyless) | Deny | Other workflows/repos accepted |
| Timing/certificate evidence per policy | Deny or investigate | Accepts signatures outside trusted validity window |
| Repo/workflow/ref/environment authorized | Deny | Valid identity lacking release authority |
| Provenance, build/commit, approval if required | Deny | Valid signature for an unapproved build |
| Vulnerability/SBOM policy | Decide per release gate | Properly signed image with component risks |
| Audit/decision record | Incomplete process | Unable to trace why allow/deny occurred |

`cosign verify` alone does not enforce every row in this table. Conditions like "approved source revision" require additional trusted data and a policy engine, such as verifying provenance attestations or matching CI release records.

## 7. Warnings on Transparency Logs, Bundles, and Short-Lived Certificates

**Transparency logs** like Rekor aid detection and auditing of published signing artifacts/proofs via verifiable append-only logging. However:

- A log entry does not prove the workflow was approved or the image is benign.
- Relying on an entry requires verifying inclusion/integrity against trust roots and policy, not merely checking a URL or entry ID.
- Not all signing modes and Cosign versions retrieve/check logs identically; offline deployments require suitable bundles/proofs.
- Short-lived certificates require proving the signature was created **within the certificate's validity window** via trusted timing proofs under supported mechanisms.
- When operating private instances, do not implicitly trust public Sigstore instances or roots outside your approved environment.

If using a private Sigstore or internal CA, verifiers must select the **exact trust root and issuer** for that system. If multiple trust roots exist, policy must specify which root is valid for which repository/environment; never expand allowlists indefinitely just to pass checks.

## 8. Threat Modeling Signer Identity

### 8.1. Scenarios and Defenses

| Scenario | How Risk Arises | Appropriate Controls |
|---|---|---|
| **Stranger using the same IdP** | Valid OIDC issuer, but signer belongs to another repo | Exact certificate identity, project/repo ID, workflow/ref allowlist |
| **Fork PR CI requests signing** | Unreviewed code runs a job able to obtain signing rights | Separate PR and release jobs; withhold OIDC/sign permissions from untrusted code |
| **Tag modified** | Tag repointed to unsigned digest | Verify/deploy by digest, immutable release tags |
| **OIDC token leaked** | Assertion reused within validity window | Short TTL, strict audience, job scoping, protect runners and logs |
| **Private key leaked** | Attacker signs malicious images in key-based flow | KMS/HSM, scoped permissions, auditing, revocation/rotation, artifact re-evaluation |
| **Signer service compromised** | Signature valid yet not an approved release | Provenance, approvals, separation of duties, signer monitoring |
| **CA/trust root compromised** | Fraudulent certificates issued | Root rotation, denylists, time-based re-evaluation of signatures |
| **Attestation mismatches image** | Build evidence belongs to another artifact | Verify subject digest, provenance, and release records |
| **Overly broad identity regex** | Unintended workflows accepted | Exact match or reviewed/tested anchored regex |
| **Verify in CI only, skip admission** | Artifact swapped after verification | Verify at release and admission/runtime by digest |

### 8.2. Flawed Policies and How to Fix Them

**Flawed:** `OIDC issuer == GitHub Actions` and `certificate identity contains "/payments"`. This can accept lookalike repos/paths, unauthorized workflows, or unrelated subjects containing that substring.

**Better:** exact issuer, exact identity of a verified release workflow, approved repository binding, protected branch/tag, specific digest, and policy-required attestations. If using version patterns, avoid unchecked substring matching and test both positive and negative cases.

**Flawed:** verifying with a public key fetched from metadata inside an untrusted image.

**Better:** public keys must be pinned/distributed from a protected trust store; signatures under that key pass only when key mapping and publishing authority satisfy policy.

**Flawed:** trusting every signature because "certificate chain valid".

**Better:** verify certificate chain **and** certificate identity/OIDC issuer/authorization policy, with required signing-time evidence.

## 9. Designing Policies for CI/CD and Kubernetes Environments

### 9.1. Policy by Privilege Tier

| Artifact / Environment | Permitted Signing Identity | Additional Conditions |
|---|---|---|
| **PR test image** | Project experimental CI workflow | Never deploy to production; no release credentials |
| **Development** | Approved dev-branch build workflow | Dev namespace; required digest and provenance baseline |
| **Staging** | Release-candidate workflow from protected ref | Image scan, SBOM, integration tests |
| **Production** | Official production release workflow/key | Approved commit/tag, exact signer identity, verified policy |
| **Critical/base image** | Dedicated signing service and approved publishers | Stricter policy; supply-chain provenance bindings |

Do not reuse one overly broad identity rule across all environments. An identity trusted for staging **is not eligible** to sign production.

### 9.2. Verification Checkpoints Across the Artifact Lifecycle

```mermaid
flowchart TD
  A["Source code + review + protected ref"] --> B["CI build image"]
  B --> C["Resolve immutable image digest"]
  C --> D["Generate SBOM / scan / provenance"]
  D --> E["IdP-authenticated or KMS-authorized signer"]
  E --> F["Sign/attest digest"]
  F --> G["Publish registry + signature/referrers"]
  G --> H["Release verification: identity, issuer, digest, provenance"]
  H --> I{"Policy pass?"}
  I -- "No" --> J["Block release + alert"]
  I -- "Yes" --> K["Pin approved digest in GitOps"]
  K --> L["Kubernetes admission verifyImages"]
  L --> M{"Runtime policy pass?"}
  M -- "No" --> N["Reject Pod / investigate"]
  M -- "Yes" --> O["Run workload + monitor imageID"]
```

**Admission policies** can use Kyverno, Sigstore Policy Controller, or enterprise solutions, though syntax and keyless capabilities vary by version. This lesson covers logic and CLI examples; production deployments must follow the chosen controller's schema, be tested in a lab cluster, and enforce fail-closed behavior.

### 9.3. Checklist When Using an Admission Controller

- Policy enforces on **bare Pods**, Deployments/Jobs/CronJobs, and init/ephemeral containers as supported by config.
- Pods cannot bypass policy via namespace exceptions or unrestrained privileged service accounts.
- Verifier uses the trust root, issuer, and identity configured for the **actual deployed version**.
- For multi-arch images, subject digests are verified appropriately.
- Network outages, missing registry referrers, signature lookup failures, or missing trust bundles have explicit behavior (fail-closed for production per policy tier).
- Audit logs capture allow/deny decisions, rule IDs, image digests, and evidence without logging credentials.
- Post-admission, monitor runtime `imageID` and policy changes; admission does not prevent post-start container compromise.

## 10. Exercise A — Testing Identity Policy with Synthetic Data (No Registry Access)

**Objective:** practice deciding based on issuer, identity, and evidence state; never mistake simulated JSON for a verified certificate.

**Prerequisites:** Bash and `jq`; no GitHub account, tokens, network access, or real private keys needed. Create files only in a temporary lab directory.

### 10.1. Prepare Five Synthetic Events

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"

cat > "$lab_dir/candidates.jsonl" <<'EOF'
{"id":"A","imageDigest":"sha256:IMAGE_A_FAKE","signatureValid":true,"chainTrusted":true,"oidcIssuer":"https://token.actions.githubusercontent.com","certificateIdentity":"https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0","approved":true}
{"id":"B","imageDigest":"sha256:IMAGE_B_FAKE","signatureValid":true,"chainTrusted":true,"oidcIssuer":"https://token.actions.githubusercontent.com","certificateIdentity":"https://github.com/untrusted/payments/.github/workflows/release.yml@refs/tags/v2.4.0","approved":true}
{"id":"C","imageDigest":"sha256:IMAGE_C_FAKE","signatureValid":true,"chainTrusted":true,"oidcIssuer":"https://untrusted.example.invalid","certificateIdentity":"https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0","approved":true}
{"id":"D","imageDigest":"sha256:IMAGE_D_FAKE","signatureValid":false,"chainTrusted":true,"oidcIssuer":"https://token.actions.githubusercontent.com","certificateIdentity":"https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0","approved":true}
{"id":"E","imageDigest":"sha256:IMAGE_E_FAKE","signatureValid":true,"chainTrusted":true,"oidcIssuer":"https://token.actions.githubusercontent.com","certificateIdentity":"https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0","approved":false}
EOF
```

`sha256:IMAGE_..._FAKE` strings are markers, **not valid SHA-256 digests**. `signatureValid` and `chainTrusted` are synthetic author-supplied booleans to practice logic; **no cryptography executes in Lab A**.

### 10.2. Run the Mock Policy Filter

```bash
EXPECTED_ISSUER='https://token.actions.githubusercontent.com'
EXPECTED_IDENTITY='https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0'

jq -r \
  --arg issuer "$EXPECTED_ISSUER" \
  --arg identity "$EXPECTED_IDENTITY" \
  '
  . as $record
  | (
      .signatureValid == true
      and .chainTrusted == true
      and .oidcIssuer == $issuer
      and .certificateIdentity == $identity
      and .approved == true
    ) as $allow
  | [ .id, (if $allow then "ALLOW" else "DENY" end) ]
  | @tsv
  ' "$lab_dir/candidates.jsonl"
```

**Expected:**

```text
A    ALLOW
B    DENY
C    DENY
D    DENY
E    DENY
```

A meets all conditions **in the synthetic dataset**; B has the wrong repository, C has the wrong issuer, D lacks a valid signature, and E lacks approval. This demonstrates that **matching only the issuer or only the signature is insufficient**.

### 10.3. Test an Overly Loose Policy

Change the identity equality check to `contains("/payments")` or check only the issuer. Observe that B passes despite belonging to an untrusted organization. Then restore the exact equality comparison.

**Question:** If `approved=false` is changed to `true` in JSON and the result flips to ALLOW, should a real system trust that field? **No.** In production, approvals must come from an authoritative evidence source (verified release system/attestation), never self-declared metadata inside the evaluated object.

### 10.4. Clean Up Lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

## 11. Exercise B — Signing and Verifying Data with Lab Keys

**Objective:** demonstrate that "valid signature under a public key" differs from "authorized signer". Uses OpenSSL to illustrate cryptography; **this is not an OCI/Cosign signature**, but builds foundations for image verification exercises.

**Prerequisites:** OpenSSL and Bash in an authorized lab environment. **Never use personal or production private keys.** All keys are freshly generated and deleted afterward.

### 11.1. Generate a Keypair and Sign a Simulated Digest File

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"

openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out "$lab_dir/lab-private.pem"

openssl pkey -in "$lab_dir/lab-private.pem" \
  -pubout -out "$lab_dir/lab-public.pem"

printf '%s\n' 'image=sha256:FAKE_APPROVED_DIGEST;env=lab' \
  > "$lab_dir/payload.txt"

openssl dgst -sha256 \
  -sign "$lab_dir/lab-private.pem" \
  -out "$lab_dir/payload.sig" \
  "$lab_dir/payload.txt"
```

The lab payload is a synthetic string, not a real Cosign manifest/payload. It solely illustrates signature mechanics.

### 11.2. Verify the Signature

```bash
openssl dgst -sha256 \
  -verify "$lab_dir/lab-public.pem" \
  -signature "$lab_dir/payload.sig" \
  "$lab_dir/payload.txt"
```

Expect `Verified OK`. This proves the signature matches the public key—**not who owns the key or whether they hold production signing rights**.

### 11.3. Modify Payload and Attempt Re-Verification

```bash
printf '%s\n' 'image=sha256:FAKE_ATTACKER_DIGEST;env=lab' \
  > "$lab_dir/tampered.txt"

if openssl dgst -sha256 \
     -verify "$lab_dir/lab-public.pem" \
     -signature "$lab_dir/payload.sig" \
     "$lab_dir/tampered.txt"; then
  echo "FAIL: tampered payload unexpectedly verified"
else
  echo "PASS: tampering detected"
fi
```

Expect `PASS: tampering detected`. If an attacker generates a brand-new keypair, signs a fake payload, and supplies the new public key alongside it, signature verification **still succeeds** if the verifier accepts that public key. That is why public keys must come from a trusted store.

### 11.4. Check Public Key Fingerprint

```bash
openssl pkey -pubin \
  -in "$lab_dir/lab-public.pem" \
  -outform DER |
  openssl dgst -sha256
```

A fingerprint identifies a key in governance records. It **does not grant trust authority** if the public key's source was unverified.

### 11.5. Clean Up Lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

In production, private keys must be protected in KMS/HSM or an appropriate secret manager with rotation, auditing, and RBAC; never copy the lab's local private key file storage pattern.

## 12. Exercise C — Cosign Keyless Verification on a Test Image

**Objective:** move from simulated logic to inspecting a real image. This is a **conditional exercise**—it cannot run verbatim without a registry and an image signed by a trusted workflow.

**Prerequisites:** read-only account on a lab registry containing OCI signatures, supported Cosign version, configured trust root, a known digest, and verified identity/issuer from the signing pipeline. Never use production credentials; no registry push/delete is needed here.

### 12.1. Prepare Variables from the Release Record

```bash
cosign version

IMAGE='registry.example.invalid/payments/api@sha256:<digest-from-lab-release-record>'
OIDC_ISSUER='https://token.actions.githubusercontent.com'
CERT_IDENTITY='https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0'
```

**Replace placeholders with real lab environment data.** For keyless images from GitLab, other IdPs, or private Fulcio instances, use **that system's** issuer/identity—never blindly apply GitHub examples to every image.

### 12.2. Positive Test

```bash
cosign verify \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  --certificate-identity "$CERT_IDENTITY" \
  "$IMAGE"
```

When the command PASSES, record image digest, identity, issuer, Cosign version, evidence verification results, and policy ID. It **does not** mean release approval/SBOM/vulnerability gates passed unless those policies were verified separately.

### 12.3. Negative Test — Substitute an Unauthorized Identity

```bash
BAD_IDENTITY='https://github.com/untrusted/payments/.github/workflows/release.yml@refs/tags/v2.4.0'

if cosign verify \
     --certificate-oidc-issuer "$OIDC_ISSUER" \
     --certificate-identity "$BAD_IDENTITY" \
     "$IMAGE"; then
  echo "FAIL: verification unexpectedly matched an untrusted signer"
else
  echo "PASS: wrong certificate identity rejected"
fi
```

Expected result is `PASS` **if the signature genuinely carries a different identity** and all lab preconditions are properly configured. If the image or signature is missing, both positive and negative tests fail; that **cannot be treated as proving the policy is secure**. Confirm preconditions with a passing positive test before interpreting negative tests.

### 12.4. Negative Test — Substitute the OIDC Issuer

```bash
BAD_ISSUER='https://untrusted.example.invalid'

if cosign verify \
     --certificate-oidc-issuer "$BAD_ISSUER" \
     --certificate-identity "$CERT_IDENTITY" \
     "$IMAGE"; then
  echo "FAIL: verification accepted an untrusted issuer"
else
  echo "PASS: wrong OIDC issuer rejected"
fi
```

Inspect the exact error message. Failures caused by network outages, missing pull permissions, missing signatures, or broken trust bundles **are not independent proof that issuer restrictions were enforced**. Confirm preconditions via a passing positive test before interpreting negative results.

### 12.5. Correlate Kubernetes Runtime

On a lab cluster holding a deployment with the verified image:

```bash
namespace='payments'
deployment='api'

kubectl -n "$namespace" get deployment "$deployment" \
  -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'

kubectl -n "$namespace" get pods \
  -l app=api \
  -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[*].image,IMAGE_ID:.status.containerStatuses[*].imageID'
```

Correlate runtime `IMAGE_ID` with the verified manifest/index and platform; never assume `IMAGE_ID` always shares the exact string format of the image index digest. For multi-arch images, runtime may report the platform's manifest digest; resolve the index and verify the exact signed subject.

**Completion criteria:** a complete report covers signature check results, identity, issuer, manifest/digest, trust root, and Pod `imageID`. Read-only Kubernetes queries alone do not prove an admission policy was enforced; inspect policy events/audits where needed.

## 13. Drill D — When the IdP or Signer Is Compromised

**Scenario:** at 09:00 a legitimate release workflow signs digest A. At 11:00 an OIDC token is discovered leaked in runner logs; simultaneously digest B appears with a valid signature and certificate identity identical to the official workflow. In the registry, tag `stable` moved to B; a Pod is running B.

### 13.1. Questions to Resolve

1. Can B be accepted merely because `cosign verify` returns PASS?
2. Should trust in all signatures prior to 11:00 be revoked?
3. If the certificate identity matches yet the workflow ran on a different source revision, what evidence is required?
4. Is repointing `:stable` back to A enough to recover?
5. Which systems besides the registry must be inspected?

### 13.2. Response Workflow

| Phase | Action | Completion Criteria |
|---|---|---|
| Detection | Build timeline; determine when token/runner could have been exposed | Incident ID, CI/IdP/registry audits |
| Containment | Revoke revocable credentials/sessions, lock risky workflows, block digest B | Principal/runner has no remaining unauthorized signing path |
| Triage | Cross-check certificates, issuers, signing times, subjects, provenance, commits, and approvals | Evidence-backed status for A and B |
| Recovery | Select verified trusted digest A or rebuild C from clean source | Target image passes signature/provenance/policy |
| Rollout | Update GitOps/deployments by digest; inspect Pod `imageID` | Zero Pods running B outside approved exception |
| Post-incident | Audit pull/push logs, mirrors, secondary tokens, IdP config, trust roots | Documented residual risk and preventive plan |

**Never conclude "all signatures before 11:00 are safe" or "all are compromised" before establishing the compromise window.** Determine affected identity/key scope, timing, and trust revocation policy. Re-evaluate images signed in that window even when cryptographic signatures remain valid.

**Critical point:** an OIDC token is short-lived, yet if the runner was compromised, an attacker may repeatedly mint new tokens or modify workflows. Remediate the **execution permissions and CI configuration**, rather than merely waiting for a token to expire.

## 14. Evidence Recording and Policy Governance

### 14.1. Sample Verification Record

```text
Release ID: PAYMENTS-2.4.0
Image repository: registry.example.invalid/payments/api
Resolved immutable digest: sha256:<full-digest>
Platform/index scope: <linux/amd64 | OCI index>
Signature verification tool/version: <cosign version>
Signature type: <keyless OIDC | pinned-key | KMS>
Signature result: <PASS/FAIL>
Signing certificate identity (SAN): <exact identity if keyless>
Trusted OIDC issuer: <exact issuer if keyless>
Trusted CA/root or public key ID: <reference>
Certificate time / trusted timestamp evidence: <reference/result>
Transparency/bundle result: <required/pass/not-applicable/fail>
Provenance builder/source revision: <verified value>
Protected ref/environment/release approval: <verified result>
SBOM and vulnerability gate: <pass/fail and evidence>
Admission policy ID/version: <policy reference>
Kubernetes running imageID: <verified artifact>
Reviewer / verified at: <actor + UTC timestamp>
Decision and reason: <ALLOW/DENY/EXCEPTION with expiry>
```

Never place private keys, OIDC tokens, or registry credentials in verification records. Evidence may contain internal metadata, so store it with restricted access, retention controls, and auditing.

### 14.2. Change Management Rules

- Require two-person review or separation of duties for edits to trust roots, allowed issuers/identities, and production rules.
- Define the signer lifecycle: creation, approval, rotation, permission updates, revocation, and retirement.
- Run both **positive and negative** tests when updating policies: authorized workflow passes; alternate workflows/repos/issuers are blocked.
- Monitor newly appearing identities and key/signing failures; alert if policies are disabled or widened excessively.
- Store policies as code (policy-as-code), tied to cluster/CI releases with code review and controlled rollback.
- For exceptions, specify rationale, image digest, environment, owner, expiration, and compensating controls; never grant indefinite blanket exceptions across all images.

## 15. Common Errors and How to Fix Them

| Misconception | Why It Is Wrong | Fix |
|---|---|---|
| "Valid signature means production-safe." | Cryptography does not decide signing authority or vulnerabilities | Bind identity/issuer, provenance, SBOM/security gates |
| "Trusting an OIDC issuer means trusting all subjects." | An IdP authenticates thousands of distinct workflows | Exact identity, repository/ref/workflow constraints |
| "Keyless has no keys, so CI needs no protection." | Ephemeral private keys and OIDC tokens/job identities still exist | Runner isolation, short TTL, audience, tight workflow permissions |
| "Fulcio-issued certificate suffices for acceptance." | A trusted CA does not mean the subject may sign for your project | Verify certificate identity and policy |
| "Expired certificate means all old signatures are invalid." | Signing-time evidence may prove signing occurred while valid | Check trusted time, policy, and compromise status |
| "Tag `stable` was signed last week." | Tags can point to different digests | Resolve and verify the exact current digest |
| "Matching a team email signer is enough." | Email is not always release authority | Bind identity to release workflows/approvals |
| "Fetching the public key beside the image to verify is enough." | Can receive the attacker's public key | Pin keys from a protected trust store |
| "CLI verify done, so Kubernetes blocks unknown images." | CI verifier and admission are distinct checkpoints | Install/test a policy controller and monitor runtime |
| "A transparency log entry means approved." | Logs record events; they do not evaluate release authority | Combine trusted bundles, signer policy, and provenance |
| "Decoded JWT JSON shows the right issuer, so token is valid." | Decoding JWTs verifies neither signature nor `exp`/`aud` | Use trusted verifiers/libraries and certificate chains |

## 16. Release and Kubernetes Verification Checklist

- [ ] Release image identified by **digest**, not solely tag.
- [ ] Image index and relevant platforms identified for multi-arch images.
- [ ] Signature verified with Cosign or a verifier configured with approved trust roots/pinned public keys.
- [ ] For keyless: verified exact certificate identity, OIDC issuer, chain, signing time, and bundle/transparency per policy.
- [ ] For key-based: trusted public key/key ID present along with proof that the user/workflow was authorized to use the signer.
- [ ] Identity matches the right organization/project/workflow/ref/environment; no overly broad wildcards.
- [ ] Release approval, commit, build provenance, and attestations match the deployed digest.
- [ ] Untrusted PR CI jobs lack production signing or release permissions.
- [ ] OIDC tokens use proper audience, short TTL, avoid logs, and run on scoped runners.
- [ ] Signatures/SBOMs/attestations are available in mirror registries or wherever verifiers fetch them.
- [ ] Incident response plan covers trust root, signer key, OIDC IdP, or runner compromise.
- [ ] Admission policy checks images by digest and rejects non-compliant artifacts with audit logs.
- [ ] Kubernetes Pod `imageID` correlated against verified digests/manifests.
- [ ] Negative tests prove wrong issuer, wrong identity, wrong signature, and wrong source approval are rejected.
- [ ] Decision record stores policy version, verification timestamp, owner, and exception handling.

## 17. Self-Check Questions

1. What does "Signature valid" prove, and what does it fail to prove?
2. What is the difference between a certificate issuer (CA) and an OIDC issuer?
3. Why is allowlisting `https://token.actions.githubusercontent.com` alone insufficient?
4. How does a keyless signing certificate bind an identity to a public key?
5. When tag `stable` moves from digest A to B, what must be re-verified?
6. Why must a PR workflow never receive production signing permissions?
7. When a certificate expires, what conditions allow evaluating a pre-existing signature?
8. Why must the verification public key come from a trusted source independent of the image?
9. How should a wrong-identity negative test be interpreted if the positive test also fails?
10. How should an image with a valid signature yet wrong source-commit provenance be handled?
11. What else must be checked in Kubernetes after CI has verified an image?
12. Does transparency log evidence replace release approval?

**Suggested Answers:** (1) Signature matches verification material and payload; does not establish authority, valid origin, or safety; (2) CA issues certs whereas IdP issues identity assertions/tokens; (3) IdP serves many subjects; (4) CA issues a cert binding the key to an authenticated identity per workflow; (5) digest B and B's signature/identity/provenance; (6) unreviewed PR code could abuse the signer; (7) trusted signing-time evidence, chain, and policy; (8) otherwise attackers can self-sign and supply their own key; (9) does not prove identity enforcement—fix preconditions first; (10) deny and investigate; (11) admission, runtime `imageID`, and manifest/platform; (12) no.

## 18. References

- [Sigstore — Overview](https://docs.sigstore.dev/) — Trust model, signer identity, and Sigstore components.
- [Sigstore — Cosign](https://docs.sigstore.dev/cosign/overview/) — Image signing/verification and key modes.
- [Sigstore — Keyless signing](https://docs.sigstore.dev/cosign/signing/signing_with_containers/) — Image signing and certificate considerations.
- [Sigstore — Fulcio](https://docs.sigstore.dev/fulcio/overview/) — Short-lived CA binding OIDC identities.
- [Sigstore — Rekor](https://docs.sigstore.dev/logging/overview/) — Transparency logs and inclusion proofs.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) — Identity tokens, issuer, subject, audience.
- [GitHub Actions — OIDC in cloud providers](https://docs.github.com/en/actions/concepts/security/openid-connect) — How GitHub Actions authenticates workloads and OIDC claims.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image manifests, indexes, digests.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Image and artifact distribution.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Tags, digests, and image pull behavior.
- [SLSA Framework](https://slsa.dev/spec/) — Provenance and software supply-chain assurance.

**Takeaway:** The question is not merely **"Is there a signature?"**, but **"Which exact digest is the signature bound to, under which trust root was it verified, which IdP attested the signer identity, is that identity authorized to publish this workload, and do origin/approval records match?"** Only by answering all of these does image verification genuinely prevent unauthorized artifacts from entering registries and Kubernetes.
