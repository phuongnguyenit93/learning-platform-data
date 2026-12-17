# Managing Signing Keys, Usage Permissions, and Key Protection

> **Chapter:** Image Verification  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Across the container security workflow—from build, vulnerability scanning, and SBOM generation through registry distribution to Kubernetes and runtime monitoring—**image signatures** authenticate a statement about a specific artifact. A signature's value depends directly on whether signing keys, authorized signing identities, and verification trust roots are properly protected.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **private signing keys**, **public verification keys**, **image digests**, **signer certificates/identities**, and **trust policies**; explain why a "mathematically valid signature" does not automatically mean an "authorized image to run".
2. Design the complete key lifecycle: request, generation, storage, permissioning, usage, monitoring, rotation, revocation, and destruction; enforce separation of duties across developers, CI, release bots, security, and registry admins.
3. Choose appropriately among **KMS/HSM-stored keys**, **Cosign-managed key files**, **keyless OIDC signing**, and hardware tokens; describe the specific threats of each approach.
4. Bind signing permissions to **workload identity, protected branches/workflow paths, release environments, image digests**, and scan/approval gates; deny permissions to untrusted PR code.
5. Practice signing and verifying synthetic messages with temporary key pairs, demonstrating that altered content or wrong keys fail verification; relate this to digest-pinned container image verification with Cosign.
6. Draft fail-closed verification policies, rotation/compromise runbooks, and evidence checklists before admitting an image to production.

> **Lab Safety:** Generate only **disposable synthetic keys** in an isolated lab directory; never place private keys, OIDC tokens, kubeconfigs, registry credentials, or real data into repositories, Dockerfiles, images, logs, or reports. Cloud key-registration/management examples are illustrative only; never execute them against production accounts without approval.

## 1. Why Is Signing Key Security Central to Image Verification?

A release pipeline may execute every step properly: build the image, scan for CVEs and secrets, generate an SBOM, record provenance, and sign the manifest digest. Yet if the signing key is stolen, an attacker can sign a different image with the **same trusted key**. If signing permissions are overly broad, an unreviewed job can generate a valid signature. If verifiers trust every key in a store, the system still runs unauthorized artifacts.

Three questions must be answered independently:

- **Integrity:** Do the image bytes match the digest/signature under verification?
- **Authenticity:** Which key/identity produced the signature, and is that key/identity trusted by us?
- **Publishing authority:** Was the signing principal **authorized to sign this image for this environment at this time**, after passing all required gates?

~~~mermaid
flowchart LR
  A["Reviewed commit"] --> B["Build & push image<br/>repo@sha256:D"]
  B --> C["Scan secrets/CVE<br/>SBOM & provenance"]
  C --> G{"Release policy<br/>PASSED?"}
  G -->|No| STOP["Do not sign, do not deploy"]
  G -->|Yes| S["Signing service<br/>KMS/HSM or keyless OIDC"]
  S --> SIG["Signature/attestation<br/>subject = digest D"]
  SIG --> V["Independent verifier<br/>trust root + signer scope"]
  B --> V
  V -->|PASS| K["Admission/deploy<br/>exact digest D"]
  V -->|FAIL| DENY["Deny workload"]
~~~

**Core Principle:** Never treat an arbitrary signature as proof of a safe release. Verify the **exact digest**, **exact signing identity**, **exact permission scope**, and **exact policy**.

## 2. Cryptographic Structure: Knowing What You Are Protecting

### 2.1. Core Objects

| Object | Role | Permissions / Protection Level |
| --- | --- | --- |
| **Private signing key** | Creates signatures over payloads | Strictly restricted access; preferably non-exportable from KMS/HSM |
| **Public verification key** | Verifies signatures created by the corresponding private key | Can be distributed, but the **trusted key list** must be integrity-managed |
| **Image manifest/index digest** | Identifies the exact artifact in an OCI registry | Pin as `repo@sha256:<digest>`; distinct from config digest and SBOM hash |
| **Signature payload / statement** | Binds subject digest to signed claims | Must validate schema, subject, algorithm, and required fields |
| **Certificate / OIDC identity** | Binds short-lived signing key to an authenticated identity | Check issuer, subject identity, validity window, chain, and trusted root |
| **Trust policy** | Specifies who may sign which artifacts for which environments | Changes require review/approval, auditing, and separated permissions |
| **Transparency log / timestamp** | Supports detection and signing-time proof under Sigstore architecture | Does not inherently make a signer trusted; verify proofs, not mere log presence |

**Public keys need not be secret**, yet **their integrity must be preserved**. If an attacker replaces `trusted-signers.pub` or updates policy to accept their key, the system can admit a bogus image even while the real release private key remains safe.

### 2.2. Signatures Bind to Digests, Not Drifting Tag Names

Example:

~~~text
registry.example.invalid/team/api:2.7.0
          │
          └──> sha256:ROOT_INDEX_DIGEST
                    ├── linux/amd64 sha256:AMD64_MANIFEST
                    └── linux/arm64 sha256:ARM64_MANIFEST

Signature / attestation: subject = sha256:ROOT_INDEX_DIGEST
Per-platform SBOM: subject = corresponding manifest digest
~~~

A tag can point to a different digest if the registry permits overwrites. A verified signature on **digest A** does not prove **digest B** is approved, even when both share a tag. For multi-architecture images, policies must specify whether signing covers the **root index**, **leaf manifests**, or both; per-platform scanning cannot be replaced by a single signature lacking coverage proof.

### 2.3. Signatures Do Not Prove Content Quality

An authorized signer can still publish an image containing CVEs, secrets, or wrong packages due to process failures. Signature verification must therefore pair with policy: scanning the exact image digest, SBOM/provenance, secret checks, source review, and Kubernetes controls. A signature is **proof of origin and claim integrity**, not a substitute security scanner.

## 3. Threat Model: Ways Signing Keys or Signing Permissions Are Abused

| Scenario | Attack Vector | Impact | Recommended Controls |
| --- | --- | --- | --- |
| Private key in Git or Docker image | `cosign.key` committed, `COPY . .`, CI artifact/log | Anyone obtaining the key can forge signatures | KMS/HSM, secret scanners, context allowlists, non-exportable private keys |
| Key in job environment variables | Job dumps env, debug `set -x`, untrusted plugin reads env | Key/passphrase leakage | KMS signing API or short-lived OIDC; restrict secrets and logging |
| Unreviewed PR runs signing step | Fork workflow triggers job with signing permissions | Signs unauthorized party's image | Deny signing identity/permissions to untrusted PRs; protected workflows/environments |
| Single key used across all environments | Dev key has permission to sign production | Breaks environment boundaries | Separate signer identities/keys and trust policies for dev/staging/prod |
| Signing bot can edit IAM/policy | Bot grants itself permissions or adds new signers | Bypasses separation of duties | Signing bot has `Sign` only; separate admin/key manager |
| Trust store editable from app repo | PR adds attacker's public key to policy | Bogus image still verifies PASS | Store policy in protected repo with separate review and independent admission trust anchor |
| Mathematical signature check only | Attacker signs with their own valid key | False sense of trust | Allowlist signer identity, issuer, repo/workflow/environment, and digest |
| Wrong keyless OIDC subject selected | CI uses branch/`pull_request` identity or overly broad regex | Signed by unintended workflow | Exact policy issuer/identity, token audience, ref/environment, branch protection |
| Key rotation omits verifier update | New signing key deployed before trust policy | New releases blocked or teams disable verification | Overlapping rotation window and allow/deny testing |
| Key compromised without trust revocation | Bogus artifacts continue passing verification | Prolonged supply-chain incident | Freeze signing, revoke/deny key, inspect provenance and audit, re-release |

**There is no "safe key storage" if key-usage permissions are misgranted.** A KMS keeping a private key non-exportable will still sign an attacker's payload if IAM grants that attacker `Sign`.

## 4. Key Usage Models: Which Option Should You Choose?

### 4.1. Cosign-Generated Key Files: Suitable for Labs, Limited in Production

Cosign can generate a `cosign.key` and `cosign.pub` pair. The private key file is encrypted with a passphrase, yet remains a **copyable file**. If both the file and passphrase leak, another party can sign.

Suitable for offline labs, low-risk environments, or controlled transitions. In production, you must govern file storage, passphrases, backups, rotation, runner permissions, and key exportability. **Never** store key and passphrase in the same Secret or repository merely for convenience.

### 4.2. KMS/HSM: Enforcing Signing Permission Boundaries

Cloud KMS, HSMs, or equivalent security services generate and hold private keys inside an isolated boundary; clients send signing requests for data/digests over an API and receive signatures, **never the raw private key**. Capabilities, algorithms, and exportability depend on the service and key type.

~~~mermaid
flowchart LR
  CI["CI release identity<br/>OIDC/workload identity"] --> IAM["IAM policy<br/>Sign: release key"]
  IAM --> KMS["KMS/HSM<br/>non-exportable private key"]
  KMS --> SIGN["Signature over<br/>digest/payload"]
  PUB["Public key/Trust policy<br/>separately reviewed"] --> VERIFY["Independent verifier"]
  SIGN --> VERIFY
  IMAGE["repo@sha256:D"] --> VERIFY
~~~

**Benefits:** Centralized permissioning, per-operation audit trails, ability to disable/rotate, and no private keys placed on container filesystems or CI disks.

**Limitations:** Misconfigured IAM still allows unauthorized signing; KMS does not verify whether release gates PASSED. If the `Sign` API accepts arbitrary payloads, the pipeline must guard what reaches KMS and verification policies must stay narrow.

### 4.3. Keyless Sigstore: No Long-Lived Private Keys in CI

In Sigstore's keyless model, tooling generates an **ephemeral** signing key, requests a certificate from Fulcio binding the public key to an authenticated OIDC identity, and stores signing evidence in bundles/registries; transparency logs (Rekor) assist verification.

Benefit: no need to distribute/back up long-lived private keys across every release bot. **However**, OIDC tokens, workflows holding signing permissions, issuer configs, trust roots, and release integrity remain critical assets to protect.

Example **expected identity** for a release GitHub Actions workflow:

~~~text
OIDC issuer:
  https://token.actions.githubusercontent.com

Expected signer identity (illustrative):
  https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main

Allowed repository/workflow:
  ORG/REPO + release.yml (protected) + main
~~~

This is strictly a **pattern**: actual identity depends on environment and tooling. Policy must match the exact certificate value rather than trusting a filename in the repo. The `main` branch must also be protected; if anyone can alter workflows on `main`, "exact identity" alone is insufficient.

### 4.4. Comparing the Options

| Criterion | Local Key File | KMS/HSM | Keyless OIDC |
| --- | --- | --- | --- |
| Long-lived private key | Yes | Held by KMS, usually non-exportable | No long-lived private key distribution required |
| What must be protected | Key file and passphrase | IAM, key policy, CI tokens, and `Sign` permissions | OIDC issuer/subject, workflows, tokens, Fulcio/trust roots |
| Auditability | Self-collected from runners | Centralized API audit trails | CI logs, transparency log, attestation bundles |
| Rotation | Distribute new public key, update signer | New key/version and verifier/allowlist | Rotate trust roots and update identity policy as needed; ephemeral certs expire automatically |
| Best fit | Labs/dev, small controlled workflows | Enterprise release signing needing strong access control | Modern CI/CD with trusted OIDC and strict issuer/subject policies |

No single model fits every organization. Choose based on key governance, existing infrastructure, offline needs, compliance policies, and Kubernetes/registry verification support.

## 5. Signing Key Lifecycle: From Creation to Destruction

### Phase 1 — Request and Approval

Explicitly document:

- **Purpose:** signing image releases, SBOMs/provenance, staging vs. production?
- **Scope:** repository/namespace, environment, workflow, branch, CI job, owner, reviewer.
- **Algorithms/standards:** key type and signing scheme compatible with Cosign, KMS, and policy; avoid inventing custom signature formats.
- **Lifetime:** activation date, rotation cadence, disablement rules, and replacement plan.
- **Separation of duties:** KMS administrators must not unilaterally decide all release contents.

### Phase 2 — Key Generation and Identity Registration

Prefer generating keys **inside a KMS/HSM** when supported and policy requires non-exportability. Record metadata: key ID/version/ARN, algorithm, status, owner, environment, and public key. For file keys, use reliable entropy, strong passphrases, and strict file permissions.

**Never** generate private keys by printing to `stdout`, taking screenshots, or storing in broadly readable artifact stores. Never share test keys with production.

### Phase 3 — Authorization and Signing Operations

- Release job tokens/identities receive only **`Sign`** on the designated key—never create/update key policy, disable auditing, schedule deletion, or grant `Sign` to others.
- Verify release preconditions before invoking signing: reviewed source, valid builder, CVE/secret scans, SBOM, provenance, and pinned image digest.
- Audit every request: **who, when, key ID/version, subject digest, workflow, release ID, outcome**. Never write private keys, OIDC tokens, or sensitive signing payloads to public logs.
- Prevent infinite retries or Signing API usage outside release jobs; monitor anomalous traffic, especially off-hours or from unexpected identities/networks.

### Phase 4 — Public Key / Trust Policy Distribution

Public keys can be shared publicly, yet **trust policy** must be protected by separate review and write permissions. Key/signing identity changes require approved updates in verifiers (admission controller, CI release gate, registry policy) plus negative tests against unauthorized signers.

### Phase 5 — Rotation, Retirement, and Recovery

Rotate cleanly by adding the new signer, verifying both new and old artifacts during an overlap window, then halting signing with the old key. Verification policy must distinguish **valid historical artifacts** from **unacceptable new signatures from retired keys** if time-scoped controls apply. Do not keep all old keys in trust stores indefinitely by default.

### Phase 6 — Revocation on Suspected Compromise

**Suspected compromise** differs from routine rotation. A suspected compromised key/identity must be disabled/revoked/frozen per playbook, artifacts signed during the exposure window audited, trust policy updated to reject untrusted signatures, and post-incident monitoring enabled. Preserve evidence of actions taken—never merely delete a key file.

## 6. Role-Based Permissions and "Nobody Holds Every Key"

| Role | Should Be Permitted | Should NOT Be Permitted |
| --- | --- | --- |
| Developer | Commit code, open PRs, run checks without high signing privileges | Read production private keys or edit trust roots |
| CI builder | Build candidates and push to quarantine; generate SBOM/scans | Use production keys to sign unreviewed PRs |
| Security gate | Evaluate scans/attestations, approve policies | Modify image post-approval while preserving digest/record |
| Release signer | Send `Sign` requests for the exact release key when gates PASS | `CreateKey`, `PutKeyPolicy`, disable audits, sign out-of-scope artifacts |
| KMS admin | Manage lifecycle and IAM under approval | Unilaterally approve an image and sign on behalf of release jobs |
| Registry admin | Manage push/delete/retention permissions | Use registry permissions to add a signer to trust policy |
| Verifier/admission | Read public keys/trust roots, check signatures and subjects | Sign, alter trust roots, disable validation |
| Incident responder | Collect audits, lock identities per procedure, coordinate recovery | Quietly add temporary keys to the production allowlist |

**Key policy insight:** An agent permitted to sign without permission to push images into the release registry has a harder time hiding substitutions; an agent permitted to push without permission to sign cannot produce verifier-accepted artifacts. Of course, **permissions to modify verifier policies** must still be protected separately.

### Conditions to Enforce on Identity

A CI signing request should carry inspectable, auditable conditions, such as:

~~~text
environment      = production
repository       = ORG/REPO
workflow         = .github/workflows/release.yml
git_ref          = refs/heads/main (protected)
approval         = release-environment approved
artifact_subject = registry.example.invalid/team/api@sha256:<DIGEST>
policy_result    = PASS for this exact digest
signing_identity = approved CI workload
~~~

These fields describe **desired policy**, not a ready-made IAM/YAML schema. Conditions can be enforced via workload identity, CI environment protection, release services, and admission policies. If any field is merely unverified self-declared metadata, attackers can forge it.

## 7. Verification Must Bind Identity and Authority, Not Just Valid Keys

### 7.1. With a Specific Public Key

Illustrative example in a configured sandbox registry:

~~~bash
# Reference to an already-pushed image; substitute the exact digest from registry.
IMAGE="registry.example.invalid/team/api@sha256:<64_HEX_DIGEST>"

# Signer (only in authorized environments):
# cosign sign --key cosign.key "$IMAGE"

# Verifier uses a public key trusted via a separate channel:
cosign verify --key release-trusted.pub "$IMAGE"
~~~

`cosign verify --key` validates the signature of the referenced image against the supplied public key. **However**, if you retrieve `release-trusted.pub` from the untrusted image itself or a publisher-supplied URL, the check provides no independent authenticity. Public keys must come from a governed trust store.

### 7.2. With Keyless Identity

~~~bash
# Placeholder digest and policy-approved fictional identity.
IMAGE="registry.example.invalid/team/api@sha256:<64_HEX_DIGEST>"
EXPECTED_IDENTITY="https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main"
EXPECTED_ISSUER="https://token.actions.githubusercontent.com"

cosign verify "$IMAGE" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

**Note:** `ORG/REPO` and digest strings are placeholders and do not represent identities across all providers. The verifier needs the proper trusted root and certificate/timestamp/transparency checks per Cosign version, alongside a reviewed identity policy. Using `.*` regexes or checking only issuer without subject destroys selectivity.

### 7.3. With a KMS URI

Cosign supports referencing KMS keys via provider-dependent URIs like `awskms://`, `gcpkms://`, `azurekms://`. Example **command structure—do not run against real keys**:

~~~bash
IMAGE="registry.example.invalid/team/api@sha256:<64_HEX_DIGEST>"
KEY_URI="awskms:///arn:aws:kms:REGION:ACCOUNT_ID:key/KEY_ID"

# Only a release job whose identity has Sign permission may run:
# cosign sign --key "$KEY_URI" "$IMAGE"

# Retrieve public key via an authorized channel and trust governance:
# cosign public-key --key "$KEY_URI" > release.pub
# cosign verify --key release.pub "$IMAGE"
~~~

Verifiers can use the **approved public key** without needing `Sign` permissions. Pay attention to provider-specific URI structures, algorithms, permissions, Cosign documentation, and your organization's CLI version.

## 8. Lab A — Signing a Synthetic Message and Testing Invalid-Content Rejection

**Objective:** Understand the essence of protecting private keys and distinguishing integrity from publishing authority. Uses **OpenSSL 3.x** with Ed25519 on Linux/macOS/WSL/Git Bash; no registry, cloud, or real tokens needed.

**Scope limit:** This is a **local cryptography lab**, not an OCI/Cosign signature. Lab PEM keys are generated for testing and **must never be used in production**. Commands create files in a fresh exercise directory, never inside an active source repo.

### Step 1. Create a Workspace and Temporary Keypair

~~~bash
# Create a new directory under HOME; pick another name if it already exists.
mkdir -m 700 "$HOME/signing-key-lab"
cd "$HOME/signing-key-lab"
umask 077

openssl version
openssl genpkey -algorithm ed25519 -out lab-private.pem
openssl pkey -in lab-private.pem -pubout -out lab-public.pem

# Print permissions/metadata ONLY; NEVER print private key contents.
ls -l lab-private.pem lab-public.pem

# Synthetic artifact representing a digest-bound statement.
printf '%s\n' 'release=example; subject=sha256:AAA; status=approved' \
  > approval.txt
~~~

**Expected result:** `lab-private.pem` and `lab-public.pem` exist. The private key is readable/writable only by the owning user per `umask` (depending on filesystem), and the public key is for verification. **Never** run these steps inside a Git directory or upload `lab-private.pem` to storage or chat.

### Step 2. Sign and Verify

~~~bash
# Ed25519 signs the raw message (-rawin); signature is a binary file.
openssl pkeyutl -sign -rawin \
  -inkey lab-private.pem \
  -in approval.txt \
  -out approval.sig

# Verify using the matching public key.
openssl pkeyutl -verify -rawin -pubin \
  -inkey lab-public.pem \
  -in approval.txt \
  -sigfile approval.sig
~~~

**Expected result:** `Signature Verified Successfully`, exit code `0`. The signature protects the **bytes of `approval.txt`**; it does not prove a release manager approved this statement. The verifier must still know which organization owns the public key.

### Step 3. Change One Byte—Verification Must Fail

~~~bash
printf '%s\n' 'release=example; subject=sha256:BBB; status=approved' \
  > tampered.txt

if openssl pkeyutl -verify -rawin -pubin \
  -inkey lab-public.pem \
  -in tampered.txt \
  -sigfile approval.sig >/dev/null 2>&1; then
  echo "FAIL: altered message was accepted" >&2
  exit 1
else
  echo "PASS: altered message rejected"
fi
~~~

**Expected:** `PASS: altered message rejected`. This is a vital negative test: testing only the "valid signature" path fails to catch systems that skip signature verification.

### Step 4. Valid Signature but Wrong Trust Root

~~~bash
# Generate an independent simulated attacker keypair, strictly in lab.
openssl genpkey -algorithm ed25519 -out lab-unknown-private.pem
openssl pkey -in lab-unknown-private.pem \
  -pubout -out lab-unknown-public.pem

# Unknown signer can validly sign the exact same content with their key.
openssl pkeyutl -sign -rawin \
  -inkey lab-unknown-private.pem \
  -in approval.txt -out approval-unknown.sig

# Reject if attempting to verify the new signature against the original trusted public key.
if openssl pkeyutl -verify -rawin -pubin \
  -inkey lab-public.pem \
  -in approval.txt \
  -sigfile approval-unknown.sig >/dev/null 2>&1; then
  echo "FAIL: untrusted signer accepted" >&2
  exit 1
else
  echo "PASS: untrusted signer rejected by lab trust root"
fi

# Unknown signer can self-verify with their own key,
# yet that NEVER makes them a production-trusted signer.
openssl pkeyutl -verify -rawin -pubin \
  -inkey lab-unknown-public.pem \
  -in approval.txt -sigfile approval-unknown.sig
~~~

**Expected:** The unknown key's signature validates under `lab-unknown-public.pem` yet **is rejected** when the trust store holds only `lab-public.pem`. This accurately models: *valid cryptography + out-of-policy signer = must FAIL*.

### Step 5. Close Lab and Clean Up Keys Safely

When finished, verify you are inside `$HOME/signing-key-lab` and not using the keys anywhere else. Clean up your test directory per system guidelines. Normal file deletion does not guarantee secure erasure from SSDs or snapshots/backups; therefore **never test with real private keys** in a lab.

**Check question:** If someone copied `lab-private.pem` before it was deleted, can new signatures they create still verify with `lab-public.pem`? **Yes**—as long as the trust store accepts the old public key; that is why deleting/rotating a private key alone is insufficient upon suspected exposure.

## 9. Lab B — Cosign Verification of a Digest-Pinned Image

**Objective:** Carry Lab A's principles over to container images. Lab B consists of **read-only** verification operations (if a signed image exists in a sandbox registry), alongside an illustrative release flow for authorized signers. Never sign production images yourself.

**Prerequisites:** Cosign installed and `cosign version` checked; valid image digest, trusted public key **from a trusted governance channel**, or keyless identity/issuer provided. Registry must support artifact/signature queries.

### Step 1. Pin Image by Digest Before Verifying

~~~bash
cosign version

# Administrator supplies the real manifest/index digest of a released image.
IMAGE="registry.example.invalid/team/api@sha256:<64_HEX_DIGEST>"

# If image is unsigned or unreachable, EXPECT FAIL; never skip.
cosign verify --key ./approved-release.pub "$IMAGE"
~~~

**PASS conditions:** (1) tool exits 0; (2) public key is governed and properly scoped; (3) payload subject digest matches the image; (4) repository/workflow/environment align with policy; (5) if policy requires attestations or platform coverage, those are verified separately.

**Warning:** `cosign verify --key` takes a public key file. If the tool reports "no signatures found", "signature invalid", or registry pull is denied, triage the cause—never switch to `--insecure-ignore-*` or bypass verification to finish a job.

### Step 2. Keyless: Verify Exact OIDC Identity

~~~bash
IMAGE="registry.example.invalid/team/api@sha256:<64_HEX_DIGEST>"

cosign verify "$IMAGE" \
  --certificate-identity \
    "https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer \
    "https://token.actions.githubusercontent.com"
~~~

**Expected:** PASSES only when the artifact carries a signature/cert matching policy and trusted root. If your organization's real certificate identity differs from the template, use the verified value from an official source. A valid issuer paired with an identity from another fork/branch **must FAIL** if absent from the allowlist.

### Step 3. Illustrating Signing in a Sandbox Registry (Optional)

If you have a **sandbox registry**, valid push token, and **your team's own test key**, authorized users may run:

~~~bash
# Reference the EXACT scanned/approved image by digest.
# IMAGE="sandbox-registry.example.invalid/team/demo@sha256:<digest>"

# Generate a test keypair in a secure sandbox environment;
# Cosign prompts for a passphrase for the private key:
# cosign generate-key-pair

# Only release jobs authorized to push signatures may sign:
# cosign sign --key cosign.key "$IMAGE"

# Verifier in another job obtains the public key from an approved trust store:
# cosign verify --key cosign.pub "$IMAGE"
~~~

**Do not uncomment and run this in production.** With key-based Cosign, `cosign.key` is an encrypted yet copyable private key. Testing requires controlling the file, passphrase, push permissions, log output, and registry signature storage. Signing from an unpinned tag is a common mistake; always pin the exact digest prior to signing.

## 10. Lab C — Building a Signing Permission Matrix and Negative Tests

**Objective:** Turn least-privilege requirements into observable test cases. Use **synthetic** data; never alter real IAM.

### Step 1. Build the Policy Table

| Principal | Dev Key | Staging Key | Prod Key | Edit Trust Policy | Conclusion |
| --- | --- | --- | --- | --- | --- |
| Individual developer | No (or isolated sandbox key) | No | No | No | PRs cannot sign releases |
| CI build job | May sign candidates with separate key | No | No | No | Build/scan only, never self-publish |
| CI staging release | No | **Sign** | No | No | Environment separation |
| CI production release | No | No | **Sign** when gate PASSES | No | Identity-scoped signing privilege |
| KMS admin | Manage key per approval | Manage | Manage | Not by default | Cannot unilaterally decide releases |
| Policy admin/security | No `Sign` privilege | No | No | **Under review** | Independent trust root |
| Admission verifier | Public verify | Public verify | Public verify | No | Read/verify only |

### Step 2. Verify Denied Requests

~~~text
TEST-01: Untrusted PR tries to use prod key
  expected: DENY
  evidence: IAM/workflow condition fails; no successful KMS Sign event

TEST-02: Staging release identity tries to sign prod image
  expected: DENY
  evidence: wrong environment/key scope

TEST-03: Prod release tries to sign digest never passed scan gate
  expected: DENY
  evidence: approval record absent or subject mismatch

TEST-04: Correct signature, wrong OIDC workflow/branch
  expected: DENY
  evidence: certificate identity fails allowlist

TEST-05: Signature valid for digest A, deploy digest B
  expected: DENY
  evidence: subject digest differs

TEST-06: KMS key disabled after compromise
  expected: DENY new signing; verification of old signatures follows
            an explicitly reviewed historic trust/revocation policy

TEST-07: Identity has Sign but also policy-admin permissions
  expected: POLICY FAIL
  evidence: separation-of-duties check
~~~

**Distinction to keep clear:** Denying at KMS because IAM forbids signing is one layer; denying at admission because signer/subject falls outside trust policy is another layer. Both need negative tests. A simulated workflow passing on plain text data **does not replace** testing real principals in a sandbox.

### Step 3. Periodic Audit Items

- Compare principals holding actual `Sign` permissions against the approved list.
- Audit who can modify key policies, disable logging, schedule deletion, and edit verifier configurations.
- Detect `Sign` API calls outside release schedules, outside expected runners/networks, or exceeding rate thresholds.
- Enumerate all image digests signed by any changed key/identity, including release indices and leaf manifests.
- Confirm fork PR jobs cannot obtain OIDC/tokens with production signing permissions.
- Test that keyless signers from unauthorized workflows/branches **are rejected**.

## 11. Safe Rotation: Never Blocking Production, Never Granting Infinite Trust

### 11.1. Routine Procedure

~~~mermaid
flowchart TB
    K1["Key V1 actively signing<br/>Verifier trusts V1"] --> NEW["Create key V2<br/>in KMS/HSM"]
    NEW --> RV["Review public key V2<br/>and signer policy"]
    RV --> BOTH["Verifier permits V1/V2<br/>during overlap window"]
    BOTH --> SWITCH["Release bot signs new builds<br/>only with V2"]
    SWITCH --> TEST["Test new image PASS<br/>wrong signer image FAIL"]
    TEST --> RETIRE["Stop Signing with V1"]
    RETIRE --> ARCHIVE["Archive historical evidence,<br/>set expiry/retirement policy"]
~~~

Every rotation needs a **rollback plan**, yet rollback must never automatically re-enable a compromised key. For planned rotation, historical verification for artifacts signed by V1 may remain allowed within valid timeframes. For **compromise**, rigorously evaluate release timing, signer origin, artifacts signed during the suspect window, and trust revocation/removal policies.

### 11.2. Common Mistakes

- Switching signing keys before updating verifiers: new releases break, tempting teams to disable verification "temporarily".
- Adding a new key to the production trust store without binding repository/CI identity/environment.
- Keeping every old key forever: any leaked legacy private key remains accepted for new signatures.
- Rotating only the private key file without checking backups, CI artifacts, logs, and exposed tokens.
- Using a key alias without recording exact key ID/version at signing time: audits cannot tell which version was used.
- Assuming keyless needs no rotation: trust roots, identities, workflows, OIDC policies, and certificates all have lifecycles.

### 11.3. When a Signer Is Disabled

When a KMS key is disabled, **no new signatures can be created** with that key under policy APIs. However, previously created signatures remain mathematically verifiable against the corresponding public key. **Deciding whether to keep trusting old signatures is a trust/revocation policy function**, not an automatic consequence of disabling the key.

## 12. Playbook When a Private Signing Key or OIDC Signing Identity Is Suspected Compromised

**Indicators:** image signatures from unfamiliar workflows, anomalous `Sign` API spikes, unapproved commits using signing credentials, public images containing `cosign.key`, unexpected trust policy edits, or release bots running on untrusted PR branches.

1. **Activate incident response:** open an incident ID, notify owners, preserve restricted audits and artifacts; never paste private keys or sensitive samples into public chats.
2. **Stop further signing:** disable/revoke the suspected key or identity/token per provider capability; freeze insufficiently verified releases. Never merely delete a key from one developer's laptop.
3. **Scope the incident:** record key ID/version, OIDC subject/issuer, suspected exposure window, CI runs, registry repos, digests, and signatures/attestations created in that window.
4. **Identify potentially affected artifacts:** list signed digests, cross-check release approvals, SBOM/CVE scans, provenance, trust roots, and deployed versions; include multi-platform images and cached copies.
5. **Protect verifiers:** update key/identity allowlists/denylists, harden policies, and check whether an actor altered public keys/trust roots. Verify jobs reject non-compliant artifacts.
6. **Replace signing authority:** create a new key/identity under tighter permissions, review trust policy, run negative tests, and re-sign/re-release verified images, pinning new digests if rebuilt.
7. **Post-incident monitoring:** inspect container runtime logs, registry pull audits, signs of exploitation, Pod image changes, IAM roles, and potentially exposed secrets. Rotate other credentials if evidence warrants.
8. **Close with verification:** record root cause, decisions on historical signatures, key rotation milestones, approvers, and deny-test results against the old signer.

### Sample Audit Record Template (No Secrets)

~~~yaml
incident: "SEC-SIGN-EXAMPLE"
environment: "production"
signing_model: "kms"
key_id: "REDACTED-APPROVED-ID"
key_version: "v1"
suspected_window: "YYYY-MM-DDTHH:MM:SSZ .. YYYY-MM-DDTHH:MM:SSZ"
affected_subjects:
  - "registry.example.invalid/team/api@sha256:<DIGEST>"
observed_identity: "approved-ci-release-principal"
evidence:
  - "restricted-audit-event-id"
  - "release-approval-id"
actions:
  - "disabled affected signing authority"
  - "updated verifier trust policy"
  - "reviewed signed image digest inventory"
  - "rotated and validated replacement authority"
owner: "security-incident-commander"
status: "under-investigation"
~~~

## 13. Implementing Signature Verification at Admission and Runtime

### 13.1. What Policy Must Block

Pod-creation admission policy can enforce:

1. Image references **by digest**, not just `latest` or arbitrary mutable tags.
2. Registry/repository on the allowlist.
3. Valid signature over the **exact subject digest** and organizational artifact type.
4. Signer identity/key ID/trusted root on the production list; exact OIDC issuer/workflow/ref/environment if keyless.
5. Attestations/SBOM/provenance and other checks passing policy (e.g., signed SBOM for exact digest/architecture and scan within thresholds).
6. When registry, verifier, or trusted root is unreachable: **fail closed** per environment policy rather than silently skipping verification.

**Never** place private keys inside a Pod just to make verification work. Admission requires public trust roots or an appropriate verification mechanism, plus read access to OCI signatures/referrers. Private keys belong exclusively in isolated signing services/CI.

### 13.2. Distinguishing Admission from Runtime

Admission typically checks objects at creation/update per policy rules, without automatically re-evaluating every running container whenever a key is revoked or tag moves. Organizations need **continuous auditing**: scanning running Pods by digest/platform against updated signatures/trust policies, triggering rollouts/evictions or incidents when needed.

An image referenced by mutable tag can change digest between pulls; even if admission saw a valid tag, contents may change later. Combine **immutable tags** in the registry with **digest pinning** and exact subject verification, alongside node-level runtime checks.

### 13.3. Avoiding "Shortcuts" That Turn Checks into Theater

- `cosign verify ...` using a public key pulled directly from an untrusted registry/image: attackers can supply their own key.
- `cosign verify --check-claims=false` or disabling a validation step just to clear an error: bypasses subject/payload binding.
- Checking only certificate issuer while ignoring signer identity.
- Accepting every workflow in an organization without scoping repository/branch/release environment.
- Enabling admission policy in audit mode while reporting it as "enforced"; verify the actual mode.
- Skipping verification on slow networks or signature-fetch errors.
- Letting CI admins or release bots edit the signing-identity allowlist themselves.

## 14. Pre-Release Signing Key Protection Checklist

| Check Group | Mandatory Question | PASS Evidence |
| --- | --- | --- |
| Creation & ownership | Where was the key generated, who are owner/backup, and what algorithm? | Inventory, key ID/version, approval |
| Environment separation | Do production and staging have distinct authorities? | KMS/IAM/trust policy |
| Non-exportability | Is the private key absent from images/Git/CI artifacts/logs? | Secret scan, KMS key policy, and review |
| Usage permissions | Which principals hold `Sign`? Is policy admin separated? | IAM diff, role matrix, denial tests |
| CI identity | Can unreviewed PRs or unknown workflows sign? | Branch/environment protection, untrusted PR tests |
| Release gate | Does signing happen only after scan/SBOM/review for **exact digest**? | Release record & attestation subject |
| Trust roots | Do public keys/issuers come from an independent trusted source? | Policy review, protected config |
| Keyless | Are issuer, subject, timestamp, and log proofs verified properly? | Redacted verification logs |
| Registry | Are digest-bound signatures/attestations retrievable and retained? | OCI artifact/referrers check, retention |
| Multi-platform | Do root/leaf manifests match signatures and SBOMs? | OCI index mapping, coverage report |
| Rotation | Is there a time-boxed overlap testing both new/old signers and retirement? | Runbook, tests, time-boxed records |
| Compromise | Are signer disable/deny, affected digest enumeration, and playbooks ready? | Incident drill, audit evidence |
| Runtime | Are Pods/Deployments running signed digests matching trust policy? | Admission logs, workload inventory |

**Completion criteria for the three labs:** Lab A includes valid verification and failure on modified content and unknown signers; Lab B distinguishes image digest/subject from signer policy without weakening security flags; Lab C documents signing permission lists/deny cases with owners, evidence, and review schedules.

## 15. Discussion Scenarios

### Scenario A — Encrypted Private Key Stored Inside the Repository

A team commits passphrase-encrypted `cosign.key` to Git thinking it is not a secret. The pipeline keeps the passphrase in a secret store and automatically signs every branch. Risks: private key copies are widely distributed; a runner or log flaw exposes the passphrase; signing is not separated by branch and can sign unapproved images. Mitigation: revoke/rotate authority, move to KMS or keyless, scope `Sign` to release workflows, review/scan history, and audit generated signatures.

### Scenario B — Signed Image, Altered Public Key

The verifier pulls `cosign.pub` from an app-team-managed repo lacking separate security review. An attacker opens a PR swapping the public key and signs an image with their private key. If merged, the bogus image PASSES. Solution: isolate trust roots from release pipelines, enforce independent security review, and test negative signers.

### Scenario C — Keyless Permissions Granted to PR Jobs

A workflow allows obtaining OIDC tokens even when triggered by untrusted code; the release job can be manipulated into signing fork artifacts. You do not need a long-lived private key to suffer compromise. Remediation: restrict identity by repository/workflow/ref, enforce protected environments/approvals, separate PR CI from release CI, verify exact identity/issuer, and audit existing signatures.

### Scenario D — Compromised Key Disabled in KMS

A team assumes `DisableKey` invalidated all old signatures. That is a misconception: the public key can still verify historical signatures. Verifiers need revocation/allow policies scoped by time windows and release evidence; where necessary, block all affected artifacts and rebuild/re-sign rather than merely halting new signings.

### Scenario E — Adding a New Key Blocks Every Pod at Admission

The release bot switches to key V2 before production verifiers are updated. New images are rejected; ops disables the policy to unblock deploys. Instead, rotation must follow sequence: review V2 → update trust in proper scope → test unknown signer denial → switch signer → observe → retire V1, with an approved rollback plan.

## 16. Self-Assessment Questions and Answers

**Q1.** Why is keeping a private key non-exportable inside KMS still insufficient to ensure valid released images?

**Q2.** A signature verifies with public key X. Can the artifact be considered production-approved simply because the command returned exit 0?

**Q3.** When is `cosign verify --key` with a key downloaded alongside the image unsafe?

**Q4.** With keyless Sigstore, what must be protected if CI stores no long-lived private key?

**Q5.** Does disabling a key in KMS render all prior signatures mathematically unverifiable?

**Q6.** Should a fork PR be permitted to use production signing authority merely because the build succeeded?

**Q7.** When an image index includes AMD64 and ARM64, does signing the AMD64 leaf prove the entire release was approved?

**Q8.** Why must `Sign` permissions be separated from permissions to edit trust policy?

**Q9.** If verification fails because the registry cannot return signatures, should Pods be allowed automatically to preserve availability?

**Q10.** During a normal rotation from V1 to V2, which step must happen first so new releases are not blocked?

### Suggested Answers

1. Because a principal with `Sign` permission can still sign the wrong artifact or be tricked into signing before gates pass. Protect IAM, workflows, and subject policies.
2. **No.** You must prove X belongs to governed trust roots, the signer holds authority for that repository/environment, and the image digest matches the approved build.
3. Whenever the public key has not been independently authenticated: an attacker can replace both the image and the public key so their signature always verifies.
4. OIDC tokens, issuer/subject, workflows/branches/environments, trust roots, CA/log proofs, and release gate enforcement.
5. **No.** Disabling blocks new authorized signings, yet existing signatures remain mathematically valid; revocation policy governs trust.
6. **No.** Untrusted PRs must be isolated from production signing authority; build success does not grant release authority.
7. **No.** Explicit policy is needed for the root index and every runnable leaf platform, including matching SBOMs/attestations.
8. So a single account cannot both create a signature and insert its own key into the allowlist, bypassing independent checks.
9. Default to **fail closed** per security policy; special availability overrides must follow a documented, approved playbook with evidence and expiry.
10. Review, distribute, and test trust for V2 in verifiers before switching signing authority; then retire V1 cleanly.

## 17. References

- [Sigstore — Cosign key management overview](https://docs.sigstore.dev/cosign/key_management/overview/): KMS keys, `--key` usage, public keys, and provider URIs.
- [Sigstore — Cosign verify](https://docs.sigstore.dev/cosign/verifying/verify/): verifying containers, key-based vs. keyless, signer identity, and issuer.
- [Sigstore — Signing containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/): signing images and storing signatures in registries.
- [Sigstore — Signing blobs](https://docs.sigstore.dev/cosign/signing/signing_with_blobs/): keyless signing, bundles, and verification evidence.
- [Sigstore — Cosign quickstart](https://docs.sigstore.dev/quickstart/quickstart-cosign/): sign/verify flow, Fulcio, Rekor, OIDC.
- [Sigstore — Hardware tokens](https://docs.sigstore.dev/cosign/key_management/hardware-based-tokens/): hardware signing token support.
- [OCI Image Specification — Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md): root index, leaf manifests, and platforms.
- [SLSA Framework](https://slsa.dev/spec/v1.0/): provenance and software supply-chain requirements.
- [OpenSSL — pkeyutl](https://docs.openssl.org/3.0/man1/openssl-pkeyutl/): signing/verifying with Ed25519 and `-rawin`.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): digest-based image references in workloads.

**Key Takeaway:** An image signature is trustworthy only when **private keys are uncompromised, key-usage permissions are tightly scoped, signer identities are controlled, trust roots are protected from unauthorized edits, and signatures bind to the exact image digest**. In the container supply chain, treat signing keys and `Sign` permissions as tier-one production assets: enforce least privilege, monitor audits, rotate on schedule, rehearse compromise response, and verify signatures under independent policy before workloads run.
