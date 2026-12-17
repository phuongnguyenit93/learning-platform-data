# Handling Compromised Keys, Untrusted Identities, and Revoked Images

> **Module Context:** This lesson belongs to the **Image Verification** chapter of **DEVSECOPS_CONTAINER_SECURITY**. The module builds container security across the entire build, distribution, and workload execution lifecycle: image design, vulnerability scanning, SBOMs, registry hardening, Linux privileges, secrets, Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on scenarios where **the basis for trusting an image is no longer valid**: compromised signing keys, hijacked signer or CI builder identities, flawed trust policies, or previously approved image digests that must now be halted.

**Core Principle:** A cryptographically valid signature **is not enough** to prove an image should run. Verifiers must know **who signed, which artifact digest was signed, via which process, why that identity is currently trusted, within which trusted time window the signature fell, and whether the image remains eligible for deployment today**.

An incident can leave an old signature mathematically verifying while the image **is no longer operationally trustworthy**. Conversely, an image signed by an expired or no-longer-trusted key does not automatically prove the image bytes were tampered with. Separate **cryptographic validity**, **identity/policy trust**, **artifact risk**, and **deployment state** to respond properly.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish signing keys, public verification keys, certificate/keyless identities, trust roots, transparency logs, registry artifacts, and admission policies.
2. Describe complete image verification criteria: **digest + signature/attestation + signer identity + issuer/build provenance + trust policy + revocation/approval state**.
3. Threat-model compromised signing keys, abused OIDC/workflow identities, hijacked CI runners, and tampered trust stores.
4. Explain differences among **revoking credentials**, **removing trust**, **quarantining images**, **blocking new deployments**, and **rolling back/replacing running workloads**.
5. Design a compromised-signing-key runbook without destroying forensic artifacts/logs; rotate keys and time-scoped trust policies.
6. Identify limits of short-lived certificates and transparency logs in keyless signing: certificate expiry does not automatically invalidate historical signatures; log inclusion does not guarantee a benign image.
7. Design allowlists/denylists by **OCI digest**, not tag alone; cover multi-platform indexes, platform manifests, and OCI referrers.
8. Implement verification rules across CI/release, registry, Kubernetes admission, and continuous operations; understand why admission does not automatically stop running Pods.
9. Use SBOMs, provenance, vulnerability data, registry audits, and runtime `imageID`s to scope blast radius, recover, and prove remediation completion.
10. Practice allow/deny testing, identity-based signature verification, incident tabletops, rotation, quarantine, and post-incident audits.

## 2. Three Incident Classes: Never Use One Verb "Revoke" for Everything

| Incident Type | What Lost Trust? | Investigation Questions | Initial Action |
|---|---|---|---|
| **Compromised signing key** | Ability to tell the owner's valid signatures apart from signatures created by someone else holding the key | Which key? Who could access it since when? Which artifacts were signed in that window? | Disable key/secret at issuance point, lock signing jobs, audit signatures and scope |
| **Compromised signer/builder identity** | Identity can still produce cryptographically valid certs/signatures while under attacker control | Which OIDC subject/issuer, workflow, runner, source ref, token exchange, or IAM was hijacked? | Cut identity/workflow trust, isolate runners, audit provenance and releases |
| **Revoked image** | Decision that a **specific digest** must not deploy further even if previously approved | Why: malware, secret leak, CVE, policy violation, build compromise? Where is it running? | Quarantine/deny digest for new deploys, locate workloads, replace and verify |

These incidents can intersect: a leaked signing key can result in bogus signed images; however, an image revoked due to a CVE **does not automatically** mean the signing key was compromised.

### 2.1. Events That Are Not Yet Proof of Compromise

- A public signing certificate expired on schedule.
- A CI job lost repository access after an employee switched teams.
- A signature object disappeared from the registry due to retention rules.
- An image was rejected because an SBOM attestation was absent.
- A scanner flagged a HIGH CVE after a fresh advisory DB update.
- A tag moved during a normal release while Deployments pinned the digest.

Evaluate each case against origin evidence and threat models; never lump all of them under `KEY_COMPROMISED`.

### 2.2. End-to-End Incident Model

~~~text
Signing key/identity compromised
       |
       v
Attacker signs image digest M (potentially malicious image)
       |
       v
Registry holds image + seemingly valid signature
       |
       v
Release/admission verifier checks only "signature exists"
       |
       v
Workload deployed, impacting production
       |
       v
Detection -> containment -> revoke signer -> quarantine M
              -> enumerate all digests/workloads -> trusted rebuild/release
              -> rollout, runtime verification, audit
~~~

This is an illustrative threat scenario, not a real incident report. The central failure is a verifier checking **that a signature exists** without verifying **trusted signer, workflow provenance, subject digest, and current artifact state**.

## 3. Layered Image Trust Model

~~~mermaid
flowchart TD
    A["Source revision / build materials"] --> B["Trusted build process"]
    B --> C["OCI image digest, index + platform manifests"]
    C --> D["Signature + provenance + SBOM attestations"]
    E["Key/KMS/HSM or OIDC + certificate"] --> D
    F["Trust roots, identity policy, revocations"] --> G["Verifier"]
    D --> G
    C --> G
    G --> H{"Allowed by policy at deploy time?"}
    H -->|"Yes"| I["Deployment by digest"]
    H -->|"No/Unknown"| J["Deny + investigation"]
    I --> K["Runtime inventory + continuous assessment"]
    K --> L["Revoke/quarantine when trust changes"]
~~~

### 3.1. Separate Five Questions

1. **Artifact:** Which exact bytes? Which registry/repository, OCI index digest, platform manifest digest?
2. **Integrity:** Does the signature/attestation actually cover the exact subject digest, unchanged?
3. **Identity:** Which key or certificate signed? Which issuer, subject, workflow/organization?
4. **Authority:** Was that identity **permitted to sign this image type for this environment**?
5. **Current eligibility:** Is the key/identity/artifact currently denied, quarantined, approval-expired, or under compromise investigation?

Issue `ALLOW` only when sufficient evidence satisfies policy across every layer. Never turn missing data into `ALLOW`.

### 3.2. Objects That Must Be Managed Separately

| Object | Example | Principle |
|---|---|---|
| Private signing key | `kms://.../versions/7`, private key file, HSM key | Prevent access by unapproved workloads/CI |
| Public verification key | Public key PEM, key ID | Can be public, yet **trust mapping** must be governed |
| Keyless identity | OIDC issuer + certificate identity/subject | Trust only vetted workflows/refs/environments |
| Trust root | CA, Fulcio root, Notation trust store, TUF root | Protect policy store like production policy |
| Signed artifact | Image digest, SBOM/provenance attestation | Never rely solely on tags |
| Signature bundle/log evidence | Signature, signing cert, inclusion/timestamp evidence | Verify accuracy and source of evidence |
| Registry promotion state | approved/quarantined/retired | Reflects operational decisions that shift over time |
| Runtime asset | Pod/container `imageID` | Track running bytes and rollout readiness |

## 4. A Valid Signature Does Not Mean a Safe Image

A verifier can prove:

- Signature matches the signed message/payload or digest.
- Verification key/certificate and trust chain match configured policy.
- Payload points to the exact image digest/attestation subject.
- In keyless mode, certificate identity and OIDC issuer satisfy policy.
- Under certain profiles, valid timestamp/transparency log proofs exist.

Yet a verifier **does not automatically prove**:

- That the image contains no CVEs, malware, secrets, or dangerous configs.
- That the build used the source/commit the project owners intended.
- That the signer wasn't compromised at signing time.
- That the image wasn't revoked after signing.
- That the signature truly came from a trusted release workflow if policy matched only a broad org name.
- That every image inside an OCI index was checked per platform.
- That running workloads were replaced once an incident occurred.

**Layered security:** Combine signature identity, builder/source provenance, SBOM/CVE scans, registry RBAC, immutable tags/digest pinning, admission policies, and runtime inventory.

### 4.1. Four Easily Confused Claims

| Claim | When Is It True? |
|---|---|
| "Signature cryptographically valid." | Signature matches payload/key; says nothing about whether the key remains trusted |
| "Signer identity trusted." | Trust policy accepts the key/cert/issuer/subject for that specific artifact/scope |
| "Image eligible for deployment." | Trust is valid, not denied/quarantined, and passes release/risk gates |
| "The system is safe again." | Workloads transitioned to verified digests and residual exposure was addressed |

## 5. OCI Digests and Revocation Scope: Do Not Revoke Only the Tag

### 5.1. Tags Can Change

~~~text
registry.example.invalid/team/orders-api:stable  -> sha256:<A>
registry.example.invalid/team/orders-api:2.4.0   -> sha256:<A>
registry.example.invalid/team/orders-api@sha256:<A>
~~~

After a promotion, `:stable` may point to digest B while image A lingers in registry caches, archives, rollback candidates, or running Pods. Blocking only `:stable` **fails to prevent** digest A from being pulled/deployed via another reference.

### 5.2. Index Digests and Platform Manifests

~~~text
OCI image index I
   |- linux/amd64 manifest M1
   |- linux/arm64 manifest M2
   \- optional artifact descriptors per OCI version/registry
~~~

A policy blocking only index I while still allowing direct pulls/runs of manifest M1 can be bypassed depending on how registry/runtime/admission handle references. Clarify:

- Does the policy block the **index digest**, **platform manifest digests**, or both?
- Can manifest M1 be referenced separately under another repository/tag?
- Does Kubernetes runtime `imageID` report the manifest digest or another form?
- Did an image copy/mirror alter manifest bytes and digest?
- Are SBOMs/signatures/attestations bound to the index or per platform?

**Action:** Normalize index→manifest and mirror/digest relationships when issuing quarantine/deny decisions. Never compare two unequal digest strings and claim tampering if they represent different OCI object types.

### 5.3. Artifact Subjects and Referrers

Signatures/SBOMs/provenance may be stored as OCI artifacts/referrers or via tool/registry-specific layouts. When revoking image digest A, do not simply delete a signature tag and assume A's bytes vanished: A may still be pullable, and a similar signature can be re-issued if an attacker retains the key.

### 5.4. Artifact States Need Rationale

~~~yaml
# Illustrative catalog model, not a direct registry API.
artifact:
  repository: registry.example.invalid/team/orders-api
  indexDigest: "sha256:<index-I>"
  platformManifests:
    linux/amd64: "sha256:<manifest-M1>"
    linux/arm64: "sha256:<manifest-M2>"
  state: quarantined
  reason: signing-identity-compromise
  incidentId: INC-EXAMPLE
  decidedBy: security-incident-commander
  decidedAt: "<RFC3339>"
  appliesTo:
    - production-deploy
    - promotion
  retainForEvidence: true
~~~

All `<...>` values and incident IDs above are fictional. Record policy source and effective time; never treat `quarantined` inside a YAML catalog as active enforcement unless admission/registry actually consumes it.

## 6. Two Common Image Signing Models

### 6.1. Long-Lived Key Signing (Key-Based)

~~~text
Private key (KMS/HSM/key file)
   -> signs payload/digest
   -> OCI signature artifact or bundle
Public key/trust store
   -> verifies and checks key ID/scope
~~~

**Strengths:** works offline; clear key ID and trust root; aligns with enterprise controls. **Risks:** long-lived private keys can be leaked, copied, or abused, or KMS signing APIs accessed without authorization. One key shared across all applications increases blast radius.

### 6.2. Short-Lived Identity Certificate Signing (Keyless)

In the Sigstore ecosystem, a typical flow:

~~~text
Trusted workload identity/OIDC token
   -> CA/service verifies identity and issues short-lived certificate
   -> signs digest with ephemeral key
   -> stores bundle/transparency log evidence per profile
Verifier
   -> verifies signature + certificate chain + identity + OIDC issuer
   -> checks signing time/evidence per policy
~~~

**Strengths:** avoids traditional management of long-lived CI private signing keys. **Risks:** if an attacker compromises the runner/CI workflow, OIDC token minting, or job release permissions, they can still sign with an identity **that is cryptographically valid**. Keyless **does not remove the need for trust management**.

### 6.3. Changing Signing Schemes Does Not Erase History

An organization may migrate from static keys to OIDC/keyless, or from signer v1 to v2. Maintain:

- An inventory of digests signed by old keys/identities.
- Transition policies scoped strictly to verified artifacts and time windows.
- A distinction between "old key may not sign new releases" and "every historical image signed by old key must be rejected".
- Handling plans for rollbacks/archived releases and compliance audits.

Never blindly bulk-re-sign old images with a new identity before investigating if there is any suspicion the old key signed malicious artifacts.

## 7. Trust Policy: The Root of Trust Is Real Power

### 7.1. What Policy Must Constrain

~~~text
Allowed registry/repository
Allowed image digest or release channel
Allowed signer public key IDs OR certificate identities
Allowed OIDC issuer and workflow/source identity
Allowed builder/provenance rules
Required signatures/attestations/SBOM
Current deny/quarantine list
Evidence validity and time policy
Environment-specific policy version
~~~

**Never check only "signature created by an account in the org".** Attackers can abuse test workflows or fork/branch OIDC rights if policy matches an entire organization broadly. For production, bind trusted release workflows/refs/repos/environments and builder identities to actual certificate/provenance data.

### 7.2. Logical Policy Intent Example

~~~yaml
# Pseudocode, NOT directly runnable Cosign/Notation/Kyverno policy.
imageVerification:
  registry: registry.example.invalid
  repositories:
    - team/orders-api
  require:
    digestPinned: true
    signatureValid: true
    signerIdentity:
      oidcIssuer: https://token.actions.githubusercontent.com
      certificateIdentity: "https://github.com/example-org/orders-api/.github/workflows/release.yml@refs/heads/main"
    provenanceBoundToDigest: true
    sbomPresent: true
    notOnQuarantineList: true
  onMissingEvidence: DENY
  onVerifierUnavailable: DENY_NEW_PRODUCTION_ADMISSIONS
  policyOwner: platform-security
~~~

This policy illustrates logical conditions; issuer/workflow names are examples and real certificate identities depend on platform and signing profile. **Do not assume every admission controller supports every field above**; map to exact controller APIs and test in a sandbox.

### 7.3. Protecting Edit Access to the Trust Store

An attacker does not need to steal a signing key if they can **add their own public key to the trust store** or edit policy to accept a bogus identity. Safeguards:

- Separate permissions to edit policies/trust roots from build/push permissions.
- GitOps or versioned policy requiring multi-person review for high-risk edits.
- Signed policies/configs where supported by tooling.
- Audit who added/removed root/signer rules and when.
- Runtime validation confirming admission controllers loaded the updated policy version.
- Scoped, expiring break-glass rules—never permanent wildcards.

### 7.4. Trust Roots Also Have Lifecycles

Root/intermediate CAs, TUF metadata, keyless signing CAs, Notation trust stores, or public verification keys rotate per provider schedules. Verification failures can stem from delayed policy updates, mismatched certificate chains, or altered artifacts. **Never disable signature verification** to bypass rotation errors; distinguish legitimate trust-root updates from compromise incidents and follow version-specific provider documentation.

## 8. Investigating a Compromised Signing Key Incident

### 8.1. Notable Indicators

- PEM private keys or KMS signing API tokens appearing in public CI logs/artifacts.
- KMS/HSM audit logs showing `Sign` calls off-schedule or from unfamiliar principals/regions.
- Registry showing new image digests signed by the key without an approved release.
- CI builds executing on untrusted workflows/runners.
- Signatures pointing to digests lacking provenance or approved source commits.
- Signing-authorized tokens/service principals over-privileged after policy drift.

### 8.2. Distinguishing **Key Material Leak** from **Signing Authorization Compromise**

| Scenario | What Does the Attacker Have? | Impact |
|---|---|---|
| Copied private PEM key | Key material; can sign anywhere offline | Cannot trust new signatures under that key until scope is established |
| Access to KMS `Sign` API | Can sign without extracting the private key | Revoke IAM/sign permissions, audit KMS operations |
| Stolen signing bot token | Can drive signer/workflow | Revoke token, isolate job, audit signer access |
| Public verification key only | Cannot sign in principle while private key is safe | Do not treat public key publication as compromise |
| Altered trust store adding new key | Verifier may accept unauthorized signers | Policy compromise; roll back trust roots and audit |

### 8.3. Four Facts to Collect Immediately

1. **Key identity:** key ID/fingerprint/KMS URI or certificate identity, issuer, and trust policy.
2. **Exposure window:** earliest possible compromise timestamp through documented revocation/containment.
3. **Signing audit:** user/workflow invoking the key, timestamps, requested digests/payloads, KMS logs, and registry artifacts.
4. **Deployment blast radius:** signed artifact digests, tags, clusters, running Pods, rollback candidates, and customer distributions.

If the earliest exposure time is unknown, mark `UNKNOWN_START` and apply a conservative investigation window; never invent a convenient cutoff just to shrink impact.

## 9. Containment Workflow for Key-Based Signers

### 9.1. Coordinated Steps

1. **Declare incident:** assign owner/incident commander, severity, and source evidence.
2. **Freeze affected signing/promotion:** pause releases through the suspect signer; avoid blindly killing running workloads before assessing availability.
3. **Prevent further misuse:** disable/revoke private keys where supported, cut KMS `Sign` permissions, revoke tokens, and isolate runners.
4. **Preserve evidence:** capture audit/signing requests, registry manifests/signatures/SBOMs/provenance, before/after trust policies, and time snapshots.
5. **Scope inventory:** locate all image digests signed by the compromised key and linked releases.
6. **Assess trust:** examine pre/post-compromise windows; inspect independent provenance/attestations, sources, and approvals.
7. **Rotate & recover:** generate a new key/identity inside KMS/HSM or a protected process; roll out updated policy/verification roots cleanly.
8. **Revalidate releases:** rebuild/reissue from trusted sources where needed; never re-sign suspect images merely to turn signatures "green".
9. **Resume safely:** run allow/deny tests, canary admission, verify runtime workloads, and monitor signing anomalies.

### 9.2. Do Not Merely Delete the Private Key from Disk

If an attacker copied the private key, deleting the original file **does not destroy copies**. Stop trusting that key ID/identity in verifier policy where appropriate, or accept historical proofs only under independent time/source conditions and review.

### 9.3. Why Revoking KMS Permissions Alone Is Insufficient

Blocking a principal from invoking new `kms:Sign`/`Sign` calls stops new abuse **if the private key never left KMS**. However, signatures already written to the registry still verify under the public key. You must **update trust policies and/or quarantine digests** per incident findings.

### 9.4. Rules for Handling Historical Images

| Artifact Category | Evidence | Reference Action |
|---|---|---|
| Signed pre-window with valid independent provenance/approval | Trusted audit timestamps | Consider keeping for controlled rollback under exception |
| Signed inside window, lacking independent evidence | Unclear origin | Quarantine/deny promotion until verified |
| Signed between key leak and revocation | High risk of forgery | Prioritize investigation; deny new deploys absent proof |
| Digest confirmed malicious | Clear artifact and blast radius | Block and replace workloads; preserve forensics |
| New release from trusted signer post-incident | Verified fresh source/build/provenance | Allow under current release gates |

**Note:** File timestamps or attacker-editable metadata **are insufficient** to prove a signature predates compromise. Require independent timestamp/log sources and approved trust rules.

## 10. Rotation: New Keys, New Policies, and Old Evidence

### 10.1. Routine Rotation vs. Emergency Rotation

| Criterion | Scheduled Rotation | Compromise Rotation |
|---|---|---|
| Goal | Reduce key age, meet compliance | Block unauthorized signing and re-evaluate trust |
| Old key | May remain valid for historical verification per policy | May require immediate denial or conditional time-scoped evidence |
| Cutover timing | Pre-planned, controlled overlap possible | Rapid containment, unknown risk scope |
| New signer | Provisioned prior to cutover | Must be created in verified clean environment |
| Old artifacts | Rebuild unnecessary if still trusted | May require rebuild/re-release rather than re-signing |
| Admission | Staged rollout, compatibility testing | Emergency deny/trust update and runtime reconciliation |

### 10.2. Controlled Key-Based Rotation Procedure

1. Create a new keypair in KMS/HSM or an approved method. Grant `Sign` only to necessary principals/identities.
2. Record key ID, signer owner, scoped repositories, environment, and activation date.
3. Update trust policy to **allow the new key** for the target repository/release channel.
4. Test the new signer on a **sandbox digest** and confirm verifier acceptance.
5. Test that unsigned images or unapproved keys are rejected.
6. Switch trusted release CI to the new key, keeping build jobs isolated from signer identity.
7. Remove `Sign` permissions on the old key, revoke related credentials, and monitor anomalous signing requests.
8. Define verification rules for pre-cutover signed artifacts, retention, and rollback windows.
9. Remove the old key from lists used **for new signing**; during emergency compromises, **deny trust** sooner as warranted.
10. Audit and record policy version, timestamps, approvals, canary outcomes, and digest inventories.

### 10.3. Pitfall: "Rotating by Overwriting a Filename"

If CI reads `/keys/release.pem` and that path is silently overwritten with a new key:

- Verifiers may retain the old public key and abruptly reject new releases.
- Audits lose key version/fingerprint and cutover timestamps.
- Older artifacts lose mappings to their matching public keys.
- Scripts may still cache the old private key.

Always attach key IDs/versions and track public keys during transitions rather than relying solely on fixed filenames.

### 10.4. Do Not Blindly Purge Old Public Keys from Trust

Removing an old public key from verifiers immediately during routine rotation can break legitimate image rollbacks. Conversely, keeping a compromised key trusted indefinitely opens a path for bogus images. Separate two distinct decisions:

- `May sign new releases?` — normally **No** for the old key.
- `May verify historical releases?` — may be **Conditional** solely for cataloged digests with independent evidence, trusted timestamps, and approver sign-off.

If policy lacks time-scoped/granular trust support, **quarantine/rebuild/re-sign post-investigation** or maintain an allowlist of vetted historical digests instead of broadly re-trusting the old key.

## 11. Keyless: CI Identity and OIDC Issuer Incidents

### 11.1. Release Workflow Abuse Example

An organization uses keyless CI signing. Admission trusts certificate identity:

~~~text
https://github.com/example-org/orders-api/.github/workflows/release.yml@refs/heads/main
~~~

and issuer:

~~~text
https://token.actions.githubusercontent.com
~~~

If an attacker controls code/workflows running on `main` or gains the ability to mint tokens under the trusted identity, they can produce signatures carrying a valid certificate identity. **A valid certificate chain cannot distinguish a legitimate job from a hijacked job.**

### 11.2. Facts to Investigate

| Fact | Question |
|---|---|
| OIDC issuer | Which identity provider issued the token? |
| Certificate identity/SAN | Which workflow/service appears in the certificate? |
| Source repository/ref | Did the workflow run from an approved repository/branch/tag? |
| CI run ID & environment | Did the job pass protected-environment approvals/reusable workflow checks? |
| Builder identity | Trusted builder or out-of-scope runner? |
| Trigger/event | Trusted `push` or abused `pull_request_target`/untrusted code? |
| Permissions | Was the workflow authorized to write release registries and mint OIDC tokens? |
| Certificate/log evidence | Do trusted bundles/signatures/timestamps/inclusion proofs exist? |
| Target digest | Which exact image was signed/deployed per platform? |

Never assume all these fields appear inside the certificate; some exist only in CI provenance/audits. Policies must rely solely on **actually present and verified** claims, never text self-entered by image developers.

### 11.3. Containment for Signer Identities

1. Pause the compromised workflow/release pipeline and strip OIDC minting from untrusted jobs.
2. Isolate runners and revoke related CI tokens/registry credentials.
3. Temporarily deny the affected signer identity/workflow for **new production admissions** in policy.
4. Locate every signature/provenance issued by that identity during the compromise window.
5. Reconcile source commits, approvals, CI runs, and artifact digests against trusted records.
6. Restore workflows from vetted revisions; tighten workflow edit and PR permissions.
7. Update identity restrictions, run canary signing/verification, and roll out trust policy.
8. Quarantine suspect digests, replace deployed workloads, and maintain monitoring.

**You cannot "rotate an OIDC certificate" like swapping a shared private key** if an attacker can still execute the authorized workflow. Restore **control over identity issuance and token conditions**, not just one key.

### 11.4. Overly Broad Identity Policies

**Weak:** Trusting every certificate issued by a shared issuer, or every GitHub workflow across an organization.

**Stronger:** Pin exact issuer, repository, release workflow identity, protected ref/environment, approved builder, and source revision in provenance where supported.

If the certificate profile does not encode branch/environment, obtain independent enforcement from verified provenance or trusted CI access controls; never infer from image tag names.

## 12. Transparency Logs, Timestamps, and Historical Signature Validity

### 12.1. Transparency Logs Aid Detection, Not Automatic Blocking

In Sigstore, Rekor or equivalent transparency logs preserve evidence enabling others to spot unexpected signatures and verify log consistency. They support:

- Finding signatures created off-schedule.
- Linking identities/certificates to signed artifacts within published data limits.
- Auditing and detecting anomalous signing behavior.
- Verifying existence/inclusion evidence per tool profile and mechanism.

Yet **inclusion in a log does not prove an image is benign, the signer uncompromised, or the digest policy-accepted**.

### 12.2. Certificate Expiry and Signing Time

Short-lived certificates expire quickly after signing. Depending on the signing profile, verifiers can keep accepting historical signatures if **trusted timestamp/transparency evidence** proves signing occurred within the validity window and policy allows it. Never equate "certificate expired" automatically with compromise, and never accept client-supplied timestamps to bypass expiry.

### 12.3. What Makes Signing-Time Evidence Trustworthy?

| Evidence | Limitations to Note |
|---|---|
| Filesystem `mtime` of signature | Editable by anyone with write access |
| CI log timestamps | Depends on integrity and identity of log source |
| Signed timestamp from TSA/verification bundle per profile | Requires trusting TSA and verifying cryptographic proofs |
| Transparency log inclusion evidence | Requires verifying log proofs/checkpoints and profile semantics of integrated time |
| Registry push timestamp | Indicates arrival at registry, not necessarily signing time |

Concluding "signed before key leak" requires appropriately trusted timing sources and an **investigated compromise window**, never solely a signer-provided timestamp string.

### 12.4. Revocation Does Not Happen Automatically in Offline Verifiers

With public-key signing, existing signatures continue passing cryptographic verification even after the signing key is disabled. With keyless certificates, offline verifiers likewise do not automatically learn a workflow identity was suspended unless trust policies/denylists/updated roots are distributed.

**Maintain a distribution channel for trust state** and policy:

- Key/identity denylists or policy versions.
- Quarantine digest catalogs.
- Updated trust roots and certificate/revocation handling per supported profile.
- Maximum TTLs for policy caches in admission/verifiers.
- Fail-closed behavior for new production admissions when trust state is stale.

### 12.5. TUF and Trust-Root Rotations

Systems using TUF or similar trust-metadata frameworks protect root/target updates with signatures, thresholds, and expiries. **TUF does not decide which workload images should run**—it secures trust metadata distribution. Upon a trust-root compromise, follow the ecosystem's threshold/rotation recovery process rather than swapping a single CA file path.

## 13. Verification Tooling: Safe Cosign Examples

### 13.1. Public-Key Signature Verification

On an authorized lab machine/runner with approved Cosign, known image digest, and a public verification key **from a trusted external source**:

~~~bash
# Replace REPLACE... with the real digest of an image you are authorized to inspect.
IMAGE_REF='registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_REAL_DIGEST'

# Public key whose provenance was verified and bound to repository policy.
cosign version
cosign verify --key ./trusted-release-signing.pub "$IMAGE_REF"
~~~

`cosign verify` proves only what matches key-based verification and active policies/configs. If the key is suspected compromised, a passing cryptographic verify **is not release approval**.

**Prerequisites:** read access to image/signature artifacts and valid trust key config. Syntax/behavior across Cosign versions and OCI registries can vary, especially signature/referrer lookup; check `cosign verify --help` and production version docs.

### 13.2. Keyless Verification with Restricted Identity

~~~bash
IMAGE_REF='registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_REAL_DIGEST'

cosign verify \
  --certificate-identity 'https://github.com/example-org/orders-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  "$IMAGE_REF"
~~~

The identity example illustrates **full pinning**; inspect and match the workflow's real certificate record. Depending on version, trust roots/bundles/log checks require additional flags and verification mechanics.

### 13.3. Inspect Evidence, Not Just Exit Code

A CLI verification run should record:

~~~text
subject:      registry/repository@sha256:<digest>
platform:     <index or manifest, scope verified>
method:       key-based | keyless
signer:       <key ID or certificate identity>
issuer:       <verified OIDC issuer if keyless>
trustRoot:    <trusted root/key policy version>
evidence:     <signature/certificate/bundle/log reference>
toolVersion:  <cosign version>
policy:       <release policy version>
decisionAt:   <RFC3339>
decision:     ALLOW | DENY | INVESTIGATE
~~~

Never log private keys/tokens. If the tool verifies signatures without awareness of current quarantines, policy must **separately evaluate denylists and release eligibility**.

### 13.4. Mandatory Negative Tests

Verifying only allowed images is insufficient. Test:

- Unsigned image → deny.
- Image signed with unfamiliar key → deny.
- Matching issuer yet different subject/workflow → deny.
- Valid signature yet different subject digest → deny.
- Digest on quarantine list → deny.
- Trusted signer disabled in policy → deny even when cryptographic signature remains valid.
- Verifier unreachable from production policy trust state → never auto-allow.

Run all tests in a sandbox without altering production images or disrupting live workloads.

## 14. Notation, Notary, and Profile-Based Trust Policies

**Notation/Notary Project** is another ecosystem for signing and verifying OCI artifacts, featuring trust stores/trust policies and optional plugins/certificates. CLI commands and formats differ from Cosign:

~~~bash
# Read-only reference; requires Notation installed and exact trust policy configured.
notation version
notation verify registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

### 14.1. Trust Policies Must Be Tested Against Subject Signers

Policies can constrain trust stores/CAs, signer identities, registry scopes, and verification levels. Never copy Cosign flags into Notation; read docs for your installed version and build sandbox policies/trust stores.

### 14.2. When a CA or Signing Certificate Loses Trust

1. Identify certificate issuer, chain, key identity, and affected artifacts.
2. Check CRL/OCSP revocation mechanisms where supported by the active profile and deployed by the organization.
3. Update trust stores/policies and distribute across all verifiers.
4. Test behavior offline and when revocation endpoints are unreachable.
5. Evaluate old images against time/incident-window policy rather than merely checking whether the CA sits in the trust store.

**Caution:** Revocation checks, certificate processing order, trust level definitions, and signature storage depend on version/plugin/profile. Never assume every Notation deployment evaluates online revocation identically.

### 14.3. Comparing the Two Approaches

| Feature | Cosign/Sigstore | Notation/Notary Project |
|---|---|---|
| Typical identity model | Public keys or keyless OIDC/certificates | X.509 signatures and trust stores/policies/plugins |
| OCI signature storage | Per tool/registry and OCI artifacts/referrers | OCI signature artifacts/referrers where supported |
| Trust policy | Public key IDs, certificate identity, issuer, policy integration | Trust store/CA, signer identities, verification policy |
| On compromise | Update signer trust/identity policy, artifact denylists, and audit history | Update trust policy/CA/revocation controls, artifact denylists, and history |
| Deployment path | CI, registry, admission via integrations | CI, registry, admission via integrations |

Never claim one system is "absolutely safer" by tool name alone; trust configuration, key governance, signer isolation, verifier updates, and runtime enforcement determine actual protection.

## 15. When a Valid Identity Is Compromised: Investigate the Pipeline, Not Just the Signature

An attacker can alter `release.yml`, swap build dependencies, abuse repo permissions, or exploit runner secrets. Releases still get signed under existing policy because the signer identity matches.

### 15.1. Evidence Sources to Correlate

| Layer | Evidence |
|---|---|
| Source | Commit/revision, branch protection, CODEOWNERS/reviews, signed commits if required by policy |
| CI | Workflow definition revision, run ID, actor/trigger, approvals, runner identity |
| Materials | Base image digest, dependencies, build inputs, and SBOM |
| Builder | Provenance, builder ID, environment, runner image/version |
| Signing | Key ID/cert identity, timestamp/bundle, KMS/issuer audits |
| Registry | Push/retag events, index/manifest digests, signature/referrer writes |
| Runtime | Pod/container `imageID`, deployments, namespace, environment, owner |

**Do not inspect only source commits:** a compromised CI runner or registry credential can sign an artifact matching neither the approved commit nor lockfiles. Provenance must come from a trusted builder and be verified by policy rather than trusting artifact-supplied metadata.

### 15.2. Release Identity Recovery Workflow

1. Disable the compromised workflow.
2. Investigate and revoke workflow permissions, CI/OIDC configs, registry write identities, and KMS signing grants.
3. Restore source/workflow definitions from verified revisions.
4. Provision a fresh clean builder environment, rotate exposed access secrets, verify base image digests.
5. Rebuild image via trusted pipeline; issue fresh SBOM/provenance/signatures.
6. Verify artifact against updated policy; test both valid and blocked signers.
7. Promote and canary deploy; observe runtime and audits.
8. Audit artifacts signed by the old workflow during the compromise window.

**Never merely re-sign image A** if A was built on a compromised builder: a new signature only asserts a new identity signed A's bytes without fixing malicious provenance or embedded malware.

## 16. Revoking Images: Soft Deny, Quarantine, Hard Removal

### 16.1. "Revocation" Is a Multi-Layer Operational Decision

| Layer | Action | Limitation |
|---|---|---|
| Release catalog | Mark digest revoked/quarantined | Unenforced if deployments/admission bypass catalog |
| CI/promotion | Block promotion/re-tagging of artifact | Does not stop running Pods |
| Registry access | Block pulls or restrict repo per capability | Node caches / already-pulled bytes persist |
| Admission control | Deny new Pod creates/updates using digest | Does not retroactively kill existing Pods |
| Runtime response | Patch/redeploy/scale/isolate/delete Pods per incident plan | May impact availability; requires rollout safety |
| Retention/delete | Untag, delete manifests/blobs if approved | Can break rollbacks and destroy forensic evidence |
| Audit/customer notice | Notify affected digests and replacement guidance | Must be accurately scoped and tracked |

**"Image revoked" is not a universal OCI flag enforced automatically by all registries and kubelets.** Organizations must build deny/quarantine lists and wire them into every enforcement point.

### 16.2. State Model

~~~text
BUILT -> SCANNED -> SIGNED -> APPROVED -> DEPLOYED
                    |          |           |
                    +----------+-----------+-> QUARANTINED
                                                  |
                                                  v
                                            REMEDIATING
                                                  |
                                                  v
                                      REPLACED / RETIRED
~~~

States may vary by release channel. A digest may stay in the registry for forensic retention while blocked from deployment. Never confuse `stored` with `allowed`.

### 16.3. "Remove from Registry" Is a Conditional Final Step

During a malicious image incident, immediate byte deletion can destroy forensic evidence, break rollbacks, or disrupt operators inspecting the image. Normally:

1. Deny promotion/deployment by digest.
2. Preserve manifests/indexes/SBOMs/signatures/provenance/logs and evidence in an access-restricted store.
3. Locate running workloads and mirrors/distribution targets.
4. Release a verified replacement digest and roll out.
5. Decide retention, untagging, GC, and customer notifications per policy.

During active exploitation requiring urgent containment, the incident commander may prioritize isolating workloads first; never treat this sequence as rigid dogma for every incident.

## 17. Signed but Revoked: Denylists Must Override Signatures

Image A carries a signature from a trusted key, complete SBOM and provenance, and previously ran in production. Later, A is found to contain malware or a leaked credential. Its signature remains valid.

~~~text
image digest A:
  signature cryptographic verification = PASS
  signer identity policy = PASS
  provenance format = PASS
  security disposition = QUARANTINED
  deploy eligibility = DENY
~~~

**Mandatory:** **current eligibility** must be evaluated post-verification and pre-promotion/admission. Key/identity allowlists must never override digest denylists.

### 17.1. Digest-Based Denials Require Normalization

- Resolve tags to OCI digests before deciding.
- Identify index digests and platform manifests.
- Determine whether copies/mirrors changed manifest representations and digests.
- Track all aliases/tags pointing to the same digest and other repos storing equivalent bytes.
- Protect the denylist like security policy with owner, approval, versioning, expiry, and audits.

Never use tag `:stable` as the sole deny key; users could still pull the old digest via another tag.

### 17.2. Conditional Historical Allowlists

During key compromise incidents, teams may need to permit specific pre-compromise verified digests for rollback. In such cases:

~~~yaml
# Policy exception pseudocode, not an admission API.
allowHistorical:
  digest: "sha256:<known-verified-digest>"
  platform: linux/amd64
  environment: recovery-only
  justification: independently-verified-provenance
  approvedBy: incident-commander
  expiresAt: "<RFC3339>"
  requires:
    - validated-origin
    - no-quarantine
    - runtime-monitoring
~~~

**Never restore broad trust in a compromised signer** merely because a few historical images are clean; allow scoped digests after thorough vetting and residual-risk sign-off.

## 18. OCI Referrers, SBOMs, and Provenance During Revocation

### 18.1. One Digest Has Multiple Linked Artifacts

~~~text
registry.example.invalid/team/orders-api@sha256:<A>
    ├── Signature Sig1 (signer old-key)
    ├── Signature Sig2 (signer second-key)
    ├── SPDX/CycloneDX SBOM (subject A)
    ├── SLSA/in-toto provenance (subject A)
    └── Vulnerability assessment / release metadata
~~~

This represents a logical relationship—**do not assume all items exist as OCI referrers** across every registry or tool. Copying an image may or may not preserve attachments depending on tooling; verify in practice.

### 18.2. Actions When a Signer Is Revoked

1. Locate signatures/attestations tied to that signer ID/identity.
2. Evaluate each subject digest and timestamp.
3. Check whether independent attestations remain trustworthy.
4. Update verification policy so the old signer is rejected for new scopes.
5. Block unverified digests via quarantine lists.
6. Retain old signatures in evidence stores for investigation—no need to delete all immediately.
7. Issue fresh signatures/provenance **only after re-validating the artifact**.

### 18.3. SBOMs Do Not Prove a Signer Is Trusted

An SBOM lists components, yet if generated by a compromised pipeline, it may omit packages or misreport. Under signing/build compromises, verify provenance, run binary scans, or use an independent SBOM generator where warranted instead of trusting an old SBOM solely because it was signed.

### 18.4. Revoking an Attestation While Keeping the Image

Not every incident requires discarding the image. If only an SBOM attestation was flawed while image bytes are independently verified clean, the organization can issue a fresh SBOM for the **same digest**, revoke trust in the flawed attestation, and keep the image after review. This differs from compromised image bytes requiring a rebuild.

## 19. Kubernetes Admission: Blocking New Images and Identifying Running Ones

### 19.1. Admission Governs Create/Update Requests per Config

An admission controller or policy integration such as Sigstore `policy-controller`, Kyverno, or equivalents can check image signatures/attestations, digests, signer identities, or denylists before permitting Pod/workload creation/updates.

**However:** Kubernetes **does not automatically verify all Cosign/Notation signatures just because images carry signatures**. Deploy the version-matched controller/policy and configure trust roots, admission scope, exclusions, `failurePolicy`, and registry/evidence reachability.

### 19.2. Decision Timing Matrix

| Event | Does Admission Policy Evaluate? | What Must Supplement It |
|---|---|---|
| New Pod created with digest A | Yes, if policy/controller matches request | Verify signature/trust/digest/denylist |
| Deployment template updated | Possibly at Deployment admission; new Pods also hit Pod admission | Verify enforcement covers both |
| Existing Pod running when key is compromised | **Not automatically re-evaluated** on policy change | Runtime inventory, controller reconcile, incident action |
| Pod restarted/rescheduled post-policy update | New Pod can be evaluated | Ensure policy does not exclude namespace/controller |
| Image cached on node | Admission evaluates per policy design, though registry pull may skip | Never rely on registry pull auth logs as proof of verification |
| Registry/verifier temporarily unreachable | Depends on `failurePolicy` and cache | Fail closed for new prod admissions; outage runbook |

**Never treat a newly active admission denial as proof all old Pods were replaced.**

### 19.3. Logical Policy Example (Not a Manifest)

~~~yaml
# Pseudocode: translate to concrete policy engine and test thoroughly.
admission:
  target:
    namespaces: [production]
    workloadKinds: [Pod, Deployment, Job]
  imageRequirements:
    digestPinned: true
    signatureValid: true
    identityMatchesTrustedRelease: true
    provenanceMatchesImageDigest: true
    quarantineDigestCheck: true
  onUnknownTrustStatus: DENY
  onSignatureMissing: DENY
  onQuarantinedDigest: DENY
  onAdmissionServiceUnavailable: DENY_NEW_PROD_ADMISSIONS
  exceptions:
    requireOwner: true
    requireExpiry: true
    requireEvidence: true
~~~

This is not official Kyverno/Gatekeeper/`policy-controller` syntax. Verify how your admission chain handles image references, mutating webhooks, digest resolution, timeouts/`failurePolicy`, namespace exemptions, ephemeral containers, and controller-spawned workloads.

### 19.4. Race Conditions with Mutable Tags

If admission verifies `:stable` at time A while kubelet pulls `:stable` after the tag moved to B, policy checked one artifact while runtime runs another unless digests are pinned end-to-end. Safeguards:

1. Resolve tags to digests from trusted sources prior to admission/promotion.
2. Specify immutable digests in PodSpecs or validated mutating policies.
3. Verify signatures/provenance on the **deployed digest**.
4. Reconcile observed runtime `imageID`s against release records.

Never claim a webhook checking a tag name suffices against TOCTOU.

### 19.5. Denylist Updates Must Reach Every Cluster

Upon deciding to deny digest A:

- Publish an integrity-protected, owned policy version.
- Confirm every production cluster/admission controller ingested the policy.
- Mark un-updated clusters `NOT_PROTECTED/UNKNOWN`.
- Run a negative admission test using a disposable signed-but-quarantined artifact.
- Monitor stale policy caches/telemetry and trust-root fetch errors.

**Denylists enforce only where policy is deployed and verified active.**

## 20. Runtime Response: Revocation Does Not Stop Containers Automatically

### 20.1. Five Layers to Trace

~~~text
Revoked digest A
  -> Registry/release catalog
  -> OCI indexes / platform manifests / mirrors
  -> Deployment, StatefulSet, DaemonSet, Job, CronJob, Pod specs
  -> Actual running container status/imageID
  -> Service exposure, secrets, network/IAM impact
~~~

If a compromised image is running, address **those bytes executing in workloads**, not just blocking future pulls.

### 20.2. Read-Only Kubernetes Inventory

On an authorized cluster/namespace:

~~~bash
# Inspect declared image references; restrict namespace scope appropriately.
kubectl -n demo get pods -o wide
kubectl -n demo get pods -o yaml

# Inspect runtime-reported imageIDs for application containers.
kubectl -n demo get pods \
  -o jsonpath='{range .items[*]}{.metadata.namespace}{"/"}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{": "}{.imageID}{"\n"}{end}{end}'
~~~

For init containers and ephemeral containers, query `status.initContainerStatuses` and `status.ephemeralContainerStatuses` where present. CRI-reported `imageID`s may vary in prefix/syntax; **match via index→manifest descriptors rather than blind string comparison**.

### 20.3. Do Not Inspect Only the Deployment Spec

A Deployment may already point to B while old Pods keep running A due to pending rollouts, node issues, `PodDisruptionBudget`s, or readiness failures. Check:

1. Controller observed generation/rollout status.
2. Ready/available replicas and Pod lifecycles.
3. Actual container `imageID`s.
4. Jobs/CronJobs/DaemonSets, sidecars, and Pods outside label selectors.
5. Mirror repositories and rollback histories still pointing to A.
6. Registry/CI pipelines still capable of re-emitting A.

Close remediation only when **the target risk scope is free of A** or covered by approved exceptions/containment.

### 20.4. Containment Priorities Vary by Incident

| Incident | Reference Action |
|---|---|
| Active malware exfiltrating data | Incident commander may rapidly isolate workload/network/IAM while preserving evidence |
| Key leaked with no bogus images found yet | Freeze signing/promotion, deny risky signer, audit affected digests, and monitor |
| Image has unexploited, unpatched CVE | Triage/mitigate by exposure, build new release, restrict new deployments |
| Revoked rollback image not currently running | Block rollback/promotion, identify replacement, retain evidence |
| Scheduled certificate expiry | Review timing evidence/trust roots; never auto-kill all running Pods |

No single "revoke image" command replaces threat assessment and rollout planning.

### 20.5. Registry Pull Denial Does Not Evict Cached Images

Blocking pulls in the registry stops fresh downloads, yet nodes with cached images may still start containers depending on pull policy/runtime. It also does not stop already-running containers. Reducing exposure requires **runtime/workload action** and `imageID` verification.

## 21. Restoring Trust Post-Compromise: Never "Just Re-Sign It"

### 21.1. Identify Exactly What Was Compromised

- If **only the signing key leaked** while build artifacts are independently verified, historical digests can be vetted under special audits and trust policies.
- If the **CI builder/source workflow was compromised**, suspect image byte and provenance integrity; normally rebuild from trusted sources/environments.
- If a **registry write token leaked**, attackers could swap tags/manifests or push new artifacts; audit before/after digests and signatures/attestations.
- If the **trust store was altered**, relaxed policies may have admitted bogus signatures; roll back policies and audit all releases in the window.
- If an **image was revoked for vulnerabilities** while the signer remains trusted, patch dependencies/base, ship image B, and deny A without necessarily rotating signer keys.

### 21.2. Recommended Recovery Flow

~~~mermaid
flowchart TD
    A["Incident detected"] --> B["Contain signer/identity/promotion"]
    B --> C["Preserve evidence, define exposure window"]
    C --> D["Inventory artifacts and running workloads"]
    D --> E{"Source/build integrity trusted?"}
    E -->|"No/Unknown"| F["Rebuild from reviewed sources in clean builder"]
    E -->|"Yes, independently verified"| G["Review historical digest and evidence"]
    F --> H["New artifact digest + SBOM/provenance"]
    G --> H
    H --> I["Sign with recovered trusted identity"]
    I --> J["Verify policy, scan, negative tests"]
    J --> K["Controlled promotion + canary rollout"]
    K --> L["Verify observed imageID / response"]
    L --> M["Retire/quarantine compromised artifacts"]
    M --> N["Postmortem and monitor"]
~~~

On the branch for vetted existing artifacts, rebuilding may be unnecessary if policy and risk permit; the diagram converges on producing fresh release evidence without implying every case requires **new bytes**. When retaining digest A, explicitly document the re-attestation/re-signing decision and supporting proof.

### 21.3. A Clean Builder Is More Than a Restarted Runner

A clean build environment requires checking:

1. Source revisions and branch protections reviewed.
2. CI workflow definitions, runner images, and plugins uncompromised.
3. Exposed secrets/tokens/KMS grants revoked.
4. Base image digests verified and vulnerabilities triaged.
5. Dependency lockfiles and package repositories trusted.
6. Provenance builder identity/inputs emitted from a trusted process.
7. New artifact signer accepts only approved build digests.

"We restarted the runner" **does not prove** root cause or persistence was eliminated.

### 21.4. Never Re-Sign a Malicious Image with a New Key

Re-signing A before verifying source/bytes causes verifiers to accept A as a valid release from the new signer. That **launders artifact identity** instead of fixing the incident. Sign only artifacts independently vetted under the active pipeline, documenting source/build/provenance.

## 22. Fail-Open vs. Fail-Closed During Verifier or Registry Outages

### 22.1. Choosing Behavior by Environment and Risk

| Condition | Production New Deployment | Dev/Test Sandbox |
|---|---|---|
| Signature missing | Deny (absent approved exception) | May warn per sandbox policy |
| Signer identity mismatch | Deny | Deny or isolated testing |
| Signer denied due to compromise | Deny | Never allow by default |
| Image digest quarantined | Deny | Forensic sandbox only, never normal runtime |
| Verification service timeout | Normally fail-closed per policy | May audit-only if environment is isolated |
| Registry/referrer unavailable | Never assert verified; block/retry | May evaluate trusted offline bundles |
| Trust policy cache stale past TTL | Deny/alert when exceeding policy TTL | Mark STALE; never report PASS |
| Expired cert with trusted historical signing-time proof | Apply approved signing profile and policy | Test separately; never bypass by dropping cert checks |

This is a **recommended framework**, not a universal mandate. Fail-closed policies can cause outages if signer services/trust stores fail; prepare **time-boxed break-glass** procedures for emergency recovery without leaving permanent production wildcards open.

### 22.2. Break-Glass Must Be Narrow and Audited

~~~yaml
# Pseudocode, not a controller manifest.
exception:
  environment: production
  subjectDigest: "sha256:<approved-emergency-digest>"
  scope:
    - namespace: emergency-recovery
  reason: recovery-while-trust-root-service-unavailable
  approvedBy: security-incident-commander
  expiresAt: "<UTC-expiry>"
  compensatingControls:
    - independent-digest-and-provenance-verification
    - restricted-network-egress
    - elevated-runtime-monitoring
  requirePostIncidentReview: true
~~~

Never turn `verify=false` or `imagePolicy=allowAll` into a default workaround. If the policy engine lacks digest/namespace/time-scoped exceptions, build an isolated mechanism and review residual risk rather than assuming YAML fields enforce themselves.

### 22.3. Offline Verification

In air-gapped environments, distribute integrity-checked bundles/public keys/certificates/trust roots, policy versions, and denylists over approved channels. An offline verifier can check cryptographic proofs yet **cannot know a signer or digest was just revoked** until fresh trust data arrives. Track `trustStateAge`, timestamps, and block deployments if staleness exceeds SLO.

### 22.4. Time Management and Clock Skew

Certificate validity, signing timestamps, and policy expirations depend on time. Clock skew causes false denials or false allows. Log RFC3339 UTC, use trusted time synchronization, never set clocks backward to accept expired certificates, and never treat client-supplied timestamps as signed timestamps.

## 23. Observability and Alerting After Trust Changes

### 23.1. Signals by Layer

| Source | Critical Signals |
|---|---|
| KMS/HSM | Anomalous signing requests, new principals, grant changes, key disable/rotation |
| OIDC/CI | Unexpected workflow identities, triggers/refs, runners, failed approvals, token minting |
| Transparency log | New signatures/certificates for unexpected identities |
| Registry | Push/retag/delete outside release windows, signature/SBOM artifact edits |
| Trust policy | Changes to roots/keys/issuers/allowlists/denylists, policy rollout drift |
| CI release | Unsigned artifact promotion, signature/provenance mismatch |
| Admission | Denials from new signers, missing signatures, quarantined digests, timeouts |
| Runtime inventory | Pods still running revoked digests, digests lacking release records |
| SBOM/CVE scan | Malware/advisories/secret leaks requiring revocation despite valid signer |

### 23.2. Alerts Must Route to an Owner

Example:

~~~text
ALERT: SIGNER_IDENTITY_UNEXPECTED
Signer: <certificate-identity>
Issuer: <verified-issuer>
Repository: registry.example.invalid/team/orders-api
Artifact digest: sha256:<digest>
Signing time evidence: <timestamp/bundle-reference>
Expected release workflow: <workflow-id>
Observed: mismatch
Owner: platform-security + release-team
Action: halt promotion, investigate CI run, quarantine if indicated
~~~

Never send bearer tokens, private keys, signing secrets, or sensitive artifact contents into wide-audience alert channels. Link to ACL-protected evidence stores.

### 23.3. Metrics to Measure Effectiveness

| SLI/SLO | What It Measures |
|---|---|
| Time to disable compromised signer | Detection → credential/signing grant disabled |
| Time to update verifier trust | Decision → clusters receive updated policy |
| Quarantine coverage | % of affected digest/index/platform aliases denied |
| Active affected workload count | Pods/Jobs/DaemonSets still running revoked digests |
| Time to trusted rebuild | Incident → new artifact with independent source/provenance |
| Time to verified rollout | Incident → entire workload scope running approved digests |
| Unknown verification rate | Requests lacking valid evidence/policy state |
| Historical exception exposure | Temporarily permitted old digests and expiry dates |
| Signer scope drift | Principals/keys/issuers trusted outside intended policy |

Avoid fixed arbitrary SLO numbers across organizations; tailor to threat models, cluster scale, build speed, availability needs, and incident severity.

## 24. Comprehensive Incident Runbook

### 24.1. Sample Scenario

A KMS signing role for `orders-api` was abused starting at an unknown time. The registry holds three digests A, B, and C signed by that key; A and B are running, while C has not deployed yet. A production tag was repointed and admission has not yet synced updated policy.

### 24.2. Priority-Ordered Checklist

1. **Confirm incident and assign roles:** Incident commander, Platform Security, IAM/KMS owner, CI owner, Registry owner, SRE, Service owner.
2. **Block new release paths:** pause suspect signers, promotion jobs, and related registry write privileges as warranted.
3. **Disable further signing:** disable compromised KMS `Sign` grants/credentials and isolate runners; log exact timestamps.
4. **Preserve evidence:** KMS audits, CI run logs, registry manifests/signatures, trust policy versions, time proofs, and source revisions.
5. **Determine exposure window:** classify confirmed, probable, and unknown bounds; never guess start times.
6. **Find affected digests:** include aliases/tags, OCI indexes/manifests, mirrored repos, rollback candidates, and OCI referrers.
7. **Update trust state:** deny keys/identities where appropriate, quarantine suspect digests, roll out policy across all clusters.
8. **Test enforcement:** confirm valid signatures from the compromised signer are rejected by policy while new trusted images pass.
9. **Inventory running workloads:** Pod/status `imageID`, init/sidecars, Jobs/CronJobs/DaemonSets, nodes/container runtimes.
10. **Contain runtime:** triage exposure; isolate/scale down/roll out per incident decision—avoid mass-deleting without availability/evidence plans.
11. **Recover CI/builders:** trusted revisions, workflow identities, base images, KMS grants, signing policies, artifact repositories.
12. **Publish replacement:** rebuild/re-verify, SBOM, scan, provenance, new signature, admission canary, and digest rollout.
13. **Verify:** zero workloads running revoked digests in scope outside time-boxed exceptions; verify registry/rollback paths.
14. **Post-incident:** root cause, time-to-detect, blast radius, policy drift, alert gaps, trust-root distribution, and training.

### 24.3. Sample Decision Log

~~~text
Incident:            INC-EXAMPLE
Date/time:           <RFC3339>
Affected identity:   <KMS-key-ID-or-OIDC-identity>
Trust policy version:<version>
Compromise window:   <from> .. <to>, confidence: <level>
Affected digests:    <index/manifest IDs, mirrored locations>
Known running:       <cluster/namespace/workload/imageID>
Current decision:    ALLOW | QUARANTINE | DENY | INVESTIGATE
Evidence:            <restricted evidence references>
Owner/approver:      <role/team>
Mitigation:          <completed and pending steps>
Expiration/review:   <timestamp>
Outcome verification:<imageID, admission test, signatures>
~~~

Never put private keys/tokens into decision logs. Include timezones on all timestamps. Append **why** decisions changed rather than overwriting prior entries.

## 25. Distinct Recovery Scenarios Requiring Different Decisions

### 25.1. Scenario A — Key Leaked While Image Bytes Remain Unaltered

A release key is copied from a CI secret store. Images A/B were built beforehand with independently verified provenance, yet the exact leak time is uncertain. Recovery is not simply "re-sign A and run it":

- Halt signing/CI paths and place A/B under `under investigation`.
- Cross-check trustworthy CI audits, source/revisions, registry events, and scanners/SBOMs.
- Decide which digests may remain in rollback pools with expiry and approval.
- Rebuild/release fresh digests for suspect items or anything lacking independent proof.
- Never provision the new KMS key and policy onto the old shared runner/secret store.

### 25.2. Scenario B — Signer Uncompromised, Yet Image Contains a Secret

Image A has a valid signature and provenance, yet a scanner discovers a real secret baked into a layer. Required steps:

- Treat the secret as **exposed** to everyone with pull access; rotate/revoke it.
- Quarantine digest A/aliases, block new deployments, and restrict pull access where reasonable.
- Rebuild cleanly so the secret never enters any layer; never merely delete the file in a later layer.
- Publish digest B using the existing signing identity **if that identity remains trustworthy**.
- Confirm runtime workloads migrated to B; retain A's evidence under restricted access.

**No need to rotate the entire signing key** absent signs of key compromise. However, the **secret inside the image** must be rotated and exfiltration scope evaluated.

### 25.3. Scenario C — Trust Store Tampered With

An admin account is compromised and adds attacker public key KX to production verifiers. Signatures on malicious images pass. Restore trust policy from a verified source, revoke the admin/session, and audit all changes and admitted artifacts within the window. Rotating the legitimate signer alone accomplishes nothing if the attacker can still edit the trust store.

## 26. Troubleshooting and Avoiding Dangerous "Quick Fixes"

| Symptom | Hypothesis | How to Check | What NOT to Do |
|---|---|---|---|
| `cosign verify` fails despite valid key | Wrong public key, different digest, unreachable signature storage | Check key ID, subject digest, registry auth, tool version | Disable verification pipeline-wide |
| Keyless verify fails issuer/identity | Policy too specific or certificate actually differs | Inspect verified certificate identity, workflow/OIDC claims | Accept all issuers/subjects |
| Crypto signature PASSES yet release denied | Digest quarantined or signer revoked | Review policy version, denylist, audits | Delete denylist without approval |
| Certificate expired | Needs signing-time evidence or signed post-expiry | Check bundle/time proofs/profile | Alter system clock or skip cert checks |
| Rekor/inclusion unavailable | Network/trust root/bundle/log service issue | Check evidence mode, offline bundle, freshness policy | Bypass log requirement without proof |
| Registry shows no signature | OCI referrer/legacy tag/copy/permissions issue | Inspect artifacts with matching tool, subject digest | Blindly re-sign before verifying origin |
| Tag `stable` passes CI yet Pod runs another digest | Mutable tag/TOCTOU/pull policy | Resolve digest, kubelet `imageID`, OCI index manifests | Trust tag strings as proof |
| Key disabled yet old image still passes | Public-key verification is independent of KMS signing | Check current trust policy state, key denylist | Assume disabling key revoked signatures |
| Kube admission denies yet old Pods keep running | Admission is not retroactive | Query running Pod `imageID`s, reconcile workloads | Update admission and close incident |
| Pod `imageID` differs from index digest | CRI displays platform manifest or different format | Compare index→manifest descriptors | Flag drift before analyzing |
| KMS rotation breaks old rollbacks | Trust policy lacks transition/historical rules | Check key IDs, signing dates, policy deployment | Enable allow-all in production |
| Trust policy update missing on one cluster | Cache/sync/controller outage | Check policy version health per cluster | Assume Git commit synced everywhere |
| Notation verify fails revocation status | Trust profile/certificate/revocation sources | Read Notation version/docs/logs and store | Disable all certificate validation |
| Scanner flags malware yet signature PASSES | Image genuinely compromised or finding needs triage | Check SBOM, binary proof, signer provenance, runtime exposure | Dismiss alerts because signed |
| Image quarantined yet rollback picks A | Catalog/admission/registry enforcement disconnected | Check rollback allowlists, tags/digests, release tooling | Delete A from registry without a plan |

### 26.1. Proper Debugging Order

1. **Artifact identity:** image ref, index/manifest digest, platform, registry/mirror.
2. **Signature format:** are signatures/payloads/subjects/bundles retrievable?
3. **Crypto:** do public key/chain and signature verify?
4. **Signer:** do issuer/subject/key ID match trust policy?
5. **Release evidence:** do provenance, SBOM, and CI/source approvals match?
6. **Current eligibility:** is key/identity/digest denied/quarantined/exempted?
7. **Enforcement:** which policy version runs at cluster/registry/release?
8. **Runtime:** do actual running `imageID`s still hold a compromised digest?

Never force a pipeline "green" by dropping verification at any layer without a risk owner, evidence, and expiration.

## 27. Guided Lab Exercises

> **Lab safety rules:** Use synthetic images/signatures/identities or authorized sandboxes. `registry.example.invalid`, `sha256:<A>`, and `INC-EXAMPLE` are placeholders, not real credentials/digests. Never intentionally leak real keys, disable production KMS, alter user-facing cluster trust stores/admission, or delete registry artifacts to test. Execute incident drills via tabletops or isolated labs.

### Lab A — Distinguishing Four Conclusion Layers

Given four images:

| Image | Signature | Signer Identity | Release Status | Runtime |
|---|---|---|---|---|
| A | Verify PASS | Trusted | Approved | Running |
| B | Verify PASS | **Revoked post-compromise** | Under investigation | Running |
| C | Verify PASS | Trusted | **Quarantined** for malware | Not running |
| D | No signature found | Unknown | Candidate | Not deployed |

**Tasks:**

1. Which image is eligible for new deployment under a policy requiring signed + trusted + not quarantined?
2. How do B and C differ?
3. Why is image B still running even though the new verifier policy denies it?
4. Can D be concluded malicious?

**Suggested answers:** A can pass these gates (still requiring scan/provenance gates). B is denied due to compromised signer trust; investigate digests and running workloads. C is denied due to artifact disposition despite a valid signature. D lacks evidence and needs investigation rather than assuming malware. Admission does not retroactively stop B.

### Lab B — Key-Based Signature Verification by Digest

In a sandbox with Cosign and a trusted public verification key:

~~~bash
IMAGE_REF='registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_REAL_DIGEST'

cosign version
cosign verify --key ./trusted-release-signing.pub "$IMAGE_REF"
~~~

**Tasks:**

1. Record image ref, resolved digest, Cosign version, and public key fingerprint/key ID.
2. Verify against the right public key and signed lab artifact.
3. Verify against another public key **not in trust policy**; observe denial/failure.
4. Repeat against another image/digest lacking a signature from the valid key.
5. Discuss why PASS does not prove the key was never leaked.

**Deliverable:** Expected/observed PASS/FAIL table, subject digest, key ID, policy decision, and redacted evidence. Never include private keys, bearer tokens, or KMS credentials in reports.

### Lab C — Routine Key Rotation vs. Emergency Compromise

The organization uses K1 to sign releases. Planned rotation replaces K1 with K2. In the lab, three digests exist:

~~~text
A signed by K1, day D-20, approved historical release.
B signed by K1, day D-1, rollback candidate.
C unsigned, new release.
~~~

**Tasks:**

1. Design a policy overlap accepting K1/K2 so valid rollbacks do not break during routine rotation.
2. Explain why C must only be signed by K2 post-cutover.
3. If K1 leaked on day D-3 instead of a scheduled rotation, how must policy change?
4. Which independent evidence evaluates whether B remains safe or must be quarantined?

**Hint:** Routine rotation can allow historical verification of K1; emergency compromise requires scoping windows, signer audits, provenance, and trust evidence. B's signature inside the window is untrusted despite cryptographic PASS. Never re-sign B with K2 prior to vetting.

### Lab D — Compromised KMS Signing Grant

Simulation:

~~~text
Signing key K1: private material never exported from KMS.
09:00 KMS log shows principal ci-release calling Sign from unfamiliar IP/runner.
09:10 Signature SigX appears on digest X with no approved CI run.
09:20 Security disables Sign permissions for that principal.
09:30 Cosign verify X with public key K1 still PASSES.
~~~

**Questions:**

1. Why does the 09:30 verify still PASS?
2. What did disabling `Sign` prevent? What did it fail to stop?
3. Which sources check whether image X is currently running?
4. When should trust in K1 be denied vs. using digest-specific quarantine?
5. Should SigX be deleted from the registry immediately?

**Answers:** Public-key verification never calls the KMS signing API. Cutting the grant stops new signature minting without invalidating existing signatures. Inspect KMS logs, registry audits, image indexes/manifests, admission releases, and runtime Pod `imageID`s. Quarantine X and investigate K1/trust scope; retain SigX in forensic storage before deciding retention/deletion.

### Lab E — Overly Broad Keyless Certificate Identity Match

Simulated production policy:

~~~text
Accepted issuer: https://token.actions.githubusercontent.com
Accepted identity: any certificate issued for example-org/*
Release repository: example-org/orders-api
Trusted workflow: example-org/orders-api/.github/workflows/release.yml@refs/heads/main
~~~

**Tasks:**

1. Analyze why "same organization" is insufficient.
2. Specify required conditions on release workflow/ref/environment.
3. Write two negative tests: alternate PR/test workflow and fork/untrusted job.
4. List provenance/CI audit evidence needed if the release job is compromised.

**Suggested answers:** Pin exact issuer + certificate identity in profile, verify approved workflow/ref, and validate provenance/builder/subject digest. Never trust arbitrary claims missing from the certificate; combine CI trust boundaries and policy approvals.

### Lab F — Expired Certificate and Signing-Time Evidence

Suppose a keyless certificate is valid from 10:00 to 10:10. Image A is signed and transparency evidence supports signing time 10:05. Next day the verifier sees the certificate is expired. Image B carries timestamp 10:05 written **only in a client-created file**.

**Questions:**

1. Can A be accepted, and under what verification conditions?
2. Why is B's timestamp insufficient?
3. Does certificate expiry imply identity compromise?
4. If the issuer identity later loses trust, can the verifier trust A forever?

**Answers:** A can verify under profiles permitting historical signatures when signing time is proven by trusted evidence, chain/bundle/log integrity passes, and identity/policy remain valid. Unsigned timestamps are untrusted; scheduled expiry is not compromise. Current trust/quarantine remains a separate decision capable of denying A even when historical signatures verify.

### Lab G — Revocation Across OCI Indexes and Platforms

~~~text
Index I (multiarch)
  linux/amd64 -> M1
  linux/arm64 -> M2

Release tag :stable -> I
Archive tag :old    -> I
Node A imageID      -> M1
Node B imageID      -> M2
~~~

**Tasks:**

1. Design a quarantine record denying I, M1, and M2 appropriately.
2. Explain why blocking only `:stable` is insufficient.
3. When mirrored with altered manifest representations, what must happen?
4. Design sandbox denial tests via index ref, direct platform manifest ref, and alternate tag.

**Hint:** Store index↔manifest mappings, mirror mappings, exact digest subjects, and policy versions. Runtime `imageID`s may report manifests rather than indexes. Never rely on naive string matching or unrestricted wildcards.

### Lab H — Admission Denials Do Not Remediate Existing Pods

A cluster runs:

~~~text
Admission policy version 4: key K1 trusted.
10:00 Image A deployed to 6 Pods.
11:00 Key K1 revoked after incident.
11:05 Admission policy version 5 denies K1 and digest A.
11:10 New Pod with A denied.
11:15 Existing 6 Pods still running A.
~~~

**Questions:**

1. At 11:10, is admission working properly or broken?
2. Why weren't the six Pods stopped automatically?
3. How do you find exact running digests in a multi-platform cluster?
4. What canary/rolling replacement and evidence are needed before closing the incident?

**Answers:** Admission denying new Pods is expected; it does not retroactively kill running containers. Query runtime `imageID`s, identify indexes/manifests, assess exposure, build/release B, canary, roll out, and verify all related Pods/Jobs/sidecars.

### Lab I — Fail-Open Trust Policy

Suppose the production admission verifier times out fetching trust state. An accidental config edit switches `failurePolicy`/controller behavior to allow-through.

**Tasks:**

1. Describe the impact when a signer was revoked yet the cluster cannot load the denylist.
2. Propose rules when policy caches expire.
3. Design break-glass scoped by digest, namespace, TTL, owner, and independent evidence.
4. Write three negative tests: verifier timeout, quarantined digest, and unknown signer.

**Hint:** New production admissions should fail closed per approved policy, with time-boxed recovery paths. Never leave `allowAll` permanently enabled. Monitor policy version rollouts and controller health across every cluster.

### Lab J — Image Contains a Secret Without Signer Compromise

Image A was validly signed/verified, yet a cloud service secret was baked into a Docker image layer during build. The developer removed the file in a later layer and wants to re-sign A with a new key.

**Tasks:**

1. Explain why deleting the file in a later layer does not remove bytes from earlier layers.
2. Identify which tokens/secrets must rotate and exposure scope once others pulled A.
3. Must the signing key rotate? Based on which indicators?
4. Propose rebuilding image B cleanly without secrets in any layer and verifying it.
5. Specify quarantine, retention/forensic evidence, and runtime rollout requirements.

**Answers:** Rotate/revoke the **embedded secret** and investigate exfiltration; rebuild B via secret-safe workflows with SBOM/provenance/signature/scans and roll out. Do not rotate signer keys solely over an image secret absent signs of signer compromise; re-signing A does not remove the secret.

### Lab K — Unauthorized Trust-Store Modification

An admin account adds attacker public key KX to the trust store. Two clusters load the updated policy while a third has not synced yet.

**Tasks:**

1. Identify which trust roots, policy versions, and timestamps must be collected.
2. Design policy rollback from a signed/reviewed version.
3. List digests signed by KX during the window and affected runtime workloads.
4. Explain why rotating the legitimate signer's K1 does not fix this issue.
5. Describe negative tests against KX across all three clusters and when offline caches are stale.

**Answers:** The flaw sits in the verifier trust control plane, not solely the primary signer. Revoke the admin/session, restore policy from a trusted source, re-evaluate releases admitted under KX, quarantine artifacts, and verify fleet-wide policy rollout.

### Lab L — End-to-End Tabletop Incident

Simulated 12-hour timeline:

~~~text
00:00 CI signing principal leaked in build logs.
01:30 Registry shows digest X signed by that principal.
02:00 Release job repoints production tag to X without approval.
02:30 A cluster creates two Pods running X.
04:00 Security receives signer anomaly alert.
05:00 KMS signing grant disabled, yet admission still trusts old key.
06:30 Policy denying key + digest X reaches only one of three clusters.
09:00 Trusted CI produces digest Y from vetted source.
12:00 One Pod still runs X; rollback pool still includes X.
~~~

**Role-based exercise:** Incident commander, IAM/KMS owner, CI/Supply Chain owner, Registry admin, AppSec, SRE, and Service owner.

1. Build a timeline with confidence levels for each milestone.
2. Specify containment and evidence-preservation actions before any artifact deletion.
3. Define how to check X's origin/attestations and which Pods are running it.
4. Update policies without causing unintended production-wide downtime.
5. Test denial of signer/key X and digest X across all three clusters.
6. Explain why disabling the KMS key at 05:00 was insufficient.
7. Roll out Y and verify manifest/platform `imageID`s.
8. Audit rollback candidates, registry mirrors, and tag aliases.
9. Define incident closure criteria and residual risks.
10. Summarize root causes and SLIs needing improvement.

**Deliverables:** Incident timeline, signing/trust audit inventory, digest/workload impact table, containment decision log, negative verification tests, new release evidence, and open action items. Never include real secrets or tokens.

## 28. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "A valid signature means the image is safe." | Signatures do not replace SBOMs, CVE scans, provenance, and runtime threat models. |
| "Signature verify PASS means the signer is still trusted." | Cryptographic validity and current trust policy are two separate checks. |
| "Disabling private key/KMS invalidates all old signatures right away." | Public-key verifiers still verify old signatures; update trust/eligibility policies. |
| "Deleting a private key file revokes it." | Copied private keys may still be in attacker hands. |
| "Exposing the public verification key compromises the signing key." | Public keys are meant for verification and cannot sign while private keys stay safe. |
| "Always rotate the signing key when an image has a CVE." | An image vulnerability does not imply signer compromise; patch/rebuild the artifact. |
| "Keyless leaves no identity to steal." | Attackers can hijack OIDC/workflow/runner signing permissions. |
| "A trusted certificate issuer is enough." | Bind signer subject/workflow/ref and artifact/release scope. |
| "Any certificate identity from the organization is production-trusted." | Org-wide matchers admit unapproved workflows. |
| "Expired certificate means historical signatures are invalid." | Profiles can validate pre-expiry signatures using trusted signing-time proofs. |
| "Valid unexpired certificate means identity is uncompromised." | Runners/workflows can be hijacked while certificates remain valid. |
| "Timestamps inside signature files are trustworthy proof." | Require integrity-protected, trusted timestamp/inclusion proofs per signing profile. |
| "Transparency log entry means code is safe." | Logs aid detection/auditing; they prove neither zero CVEs nor trusted builds. |
| "Rekor inclusion automatically blocks compromised signers." | Logs do not replace deny/revocation policies and runtime responses. |
| "Offline verifiers know when a signer was just revoked." | Trust updates/denylists must be distributed; offline caches go stale. |
| "TUF decides which production images are safe." | TUF secures metadata updates, not release/admission risk policies. |
| "Root CA rotation only requires replacing a PEM file in one cluster." | Roll out policies, versions, caches, trust-root validation, and fleet-wide tests. |
| "Protecting signing private keys suffices; trust stores need less protection." | Attackers altering verifier trust can accept bogus signatures. |
| "Re-signing an old image with a new key fixes a compromise." | Re-signing neither fixes malicious bytes nor cleans compromised builders. |
| "A signed SBOM cannot miss packages." | SBOMs can lack coverage or come from compromised pipelines. |
| "Blocking tag `:stable` blocks every alias of the old image." | Tags are mutable; inventory digests/indexes/manifests/mirrors. |
| "An OCI index digest represents all manifests in policy without mapping." | Account for platform manifests and direct digest references. |
| "Removing an OCI signature revokes the image." | Image bytes may still pull/run; release eligibility requires deny policies. |
| "Quarantine means deleting the image immediately." | Evidence, rollbacks, and operations may require retention; deletion is separate. |
| "Blocking registry pulls stops running Pods." | Node caches and running containers are unaffected. |
| "Updating admission deny revokes old Pods." | Admission evaluates new requests; runtime reconciliation/response is required. |
| "Deployment spec pointing to digest B proves all Pods are patched." | Check observed `imageID`s, init/sidecars/Jobs/DaemonSets, and rollout state. |
| "`imageID` differing from index digest means the Pod runs a swapped image." | CRI may report platform manifest digests or different formats. |
| "Policy updated in Git means every cluster enforces it." | Confirm controllers synced the policy version without staleness. |
| "Verifier timeouts should allow-through to avoid downtime." | New production admissions need approved behavior; fail-open admits revoked images. |
| "Break-glass can grant indefinite allow-all." | Exceptions require digest/namespace/environment scope, owner, expiry, evidence, and audit. |
| "Revoking KMS tokens means no need to audit prior signatures." | Signatures/attestations issued pre-revocation still require auditing and blast-radius review. |
| "One passing signature skips checking builder provenance." | Hijacked workflows/runners can still issue valid-identity signatures. |
| "Deleting image A from registry proves A is gone from production." | Workloads/mirrors/caches/rollbacks may retain A. |
| "One signing key for all teams makes leak recovery easier." | Shared keys widen blast radius and weaken attribution. |
| "Notary/Notation and Cosign have identical revocation semantics." | Tools/profiles/trust stores and revocation support differ; check actual docs. |
| "Missing signature guarantees a forged artifact." | May be permissions, OCI referrer/legacy storage, mirror copy, or tool mismatch; still DENY if required by policy. |
| "Pushing image B to the registry ends the incident." | Verify B, roll out, and prove workloads stopped running A. |

## 29. Acceptance Checklist for Loss-of-Trust Procedures

### 29.1. Trust, Keys, and Identities

- [ ] Inventory of signing keys/identities with owners, repo/environment scope, key IDs, and lifetimes.
- [ ] KMS/HSM/private keys protected under least privilege; builder and signer permissions separated.
- [ ] No production private signing keys in source, Dockerfiles, image layers, or shared CI caches.
- [ ] Signing credentials rotated/revoked at issuer/KMS rather than solely deleting files or logging out.
- [ ] Signing requests/KMS audits record principal, timestamp, and request correlation; private keys never logged.
- [ ] Keyless policies pin trusted issuers and certificate identities/workflows, avoiding unchecked org wildcards.
- [ ] OIDC minting/CI release identities enforce branch/environment/workflow protections and trusted runners.
- [ ] Trust roots, public keys, CA bundles, and verification policies have owners, versioning, and change approvals.
- [ ] Policy/trust store updates tested and rolled out to **all verifiers/clusters** in scope.
- [ ] Compromised trust roots or untrusted signer identities handled per playbook.
- [ ] Historical verification and new-release signing rights kept as separate decisions.
- [ ] Both routine and emergency rotation plans exist, testing release/rollback transitions.

### 29.2. Artifacts, Signatures, and Evidence Data

- [ ] Images evaluated by immutable digest, not solely tag.
- [ ] Mappings maintained for OCI index→platform manifests and mirrored artifact identities.
- [ ] Signature/payload/attestation subjects verified against exact digests/platforms.
- [ ] Key-based signatures verified with trusted public key IDs; keyless verified with issuer/certificate identities.
- [ ] For short-lived certificates, signing-time proofs/bundles verified per active profile.
- [ ] Transparency log evidence used for auditing, never mistaken for proof an image is clean.
- [ ] SBOM/provenance/vulnerability scans bound to digests and trusted origins; known coverage gaps recorded.
- [ ] OCI referrers or signature artifacts retrievable via deployed tooling/registries.
- [ ] Denied artifacts track catalog state, reason, incident ID, owner, timestamp, and scope.
- [ ] Deny/quarantine lists integrity-protected, versioned, and actively enforced.
- [ ] Revoked images blocked from re-promotion via alternate tags, mirrors, or out-of-scope platform manifests.
- [ ] Forensic evidence of images/signers/signatures preserved in a restricted-access store with proper retention.

### 29.3. Incident Containment and Recovery

- [ ] Procedures distinguish physical key leaks, KMS authorization abuse, and OIDC identity compromises.
- [ ] Incidents assign incident commander, IAM/KMS, CI, registry, AppSec, SRE, and service owners.
- [ ] Compromise windows grounded in timestamped evidence and confidence levels, never guesses from file timestamps.
- [ ] Steps pause signers/promotions, rotate/revoke credentials, and isolate CI runners as decided.
- [ ] Capability exists to find all signatures/digests signed during incident windows and all affected release candidates.
- [ ] Capability exists to detect unscheduled keys/identities added to trust stores/policies.
- [ ] Suspect artifacts never re-signed prior to vetting source/build/bytes.
- [ ] Clean-builder recovery verifies sources, dependencies, base digests, workflows, and secrets.
- [ ] Replacement releases carry fresh SBOM/provenance/signatures/scans and undergo canary admission.
- [ ] Quarantine/retire/delete actions undergo approval weighing availability, rollbacks, and evidence.
- [ ] Break-glass scoped by digest/environment/time with owners and post-incident review.
- [ ] Incident reports preserve old/new policy versions, signer evidence, registry logs, and runtime `imageID`s.

### 29.4. Kubernetes Admission and Runtime

- [ ] Admission controller/policy genuinely configured; Kubernetes does not verify signatures by default.
- [ ] Both CI/promotion and admission verify **signer identity + current artifact eligibility**.
- [ ] New production admissions from unknown/compromised signers or quarantined digests rejected.
- [ ] Tested against unsigned images, wrong keys/issuers/subjects, subject mismatches, and revoked digests.
- [ ] `failurePolicy`/timeouts/cached trust state designed for production and tested.
- [ ] Runtime inventory covers application, init, sidecar, ephemeral containers, Jobs/CronJobs/DaemonSets per scope.
- [ ] Observed `imageID`s reconciled against OCI index/platform manifests via accurate mapping.
- [ ] Zero Pods running revoked digests before closing remediation, absent time-boxed exceptions.
- [ ] Registry pull denial never treated as a substitute for runtime replacement/containment.
- [ ] Policy rollouts confirmed across all clusters; alerts fire if controllers miss trust updates.
- [ ] Rollback pools/archived releases audited whenever keys/identities/images lose trust.
- [ ] Monitoring active for unexpected signings, admitted revoked digests, and lingering affected workloads.

### 29.5. Drills and Effectiveness Metrics

- [ ] Rehearsed compromised KMS signing key where old signatures still verify with the public key.
- [ ] Rehearsed hijacked OIDC workflow identity despite valid-looking keyless certificates.
- [ ] Rehearsed validly signed image quarantined over malware/secret leak/CVE.
- [ ] Tested sandbox denials by index, platform manifests, and alternate tags.
- [ ] Tested verifier timeouts/offline policy states and emergency exception TTLs.
- [ ] Tested rotation without uncontrollably breaking the entire rollback pool.
- [ ] Measured detection→key disable, policy rollout latency, quarantine coverage, and runtime remediation time.
- [ ] Completed postmortems with root causes, control gaps, follow-up owners, and deadlines.

## 30. Summary

**Signing keys, signer identities, and image digests each carry independent trust lifecycles.** A key can leak while image bytes remain untouched; a keyless workflow can be hijacked while certificates still issue validly; a trusted signed image from yesterday can be revoked today over a vulnerability or secret leak.

To handle this accurately:

1. **Classify the incident:** key material leak, KMS authorization compromise, OIDC/workflow identity compromise, trust-store tampering, or artifact risk.
2. **Block bogus issuance:** disable related signers/credentials/workflows and protect trust stores/policies without assuming disabling a key invalidates old signatures right away.
3. **Preserve evidence:** signing audits, registry manifests, digests, timing proofs, transparency/log records, CI provenance, and SBOMs.
4. **Decide by digest:** separate cryptographic signature PASS, signer trust PASS, and deployment eligibility PASS; block quarantined/revoked digests even when signatures check out.
5. **Enforce on new admissions:** ensure CI/promotion, registry policy, and Kubernetes admission hold fresh trust/quarantine updates; test both allowed and denied cases.
6. **Remediate live workloads:** admission does not swap old Pods, and registry pull blocks do not clear caches. Query `imageID`s and roll out verified replacements.
7. **Rebuild real trust:** rebuild from clean sources/builders as needed, provision scoped new signer identities, reissue SBOMs/provenance/signatures, and verify in production.
8. **Close with proof:** zero affected workloads remaining outside time-boxed exceptions; trust roots, policies, keys, and release/rollback paths all verified.

In **DEVSECOPS_CONTAINER_SECURITY**, "image verification" never ends at a passing signature check: **which artifact, who signed it, why is that identity trusted today, has it been revoked, and which exact bytes are running right now?** That is what binds build, registry, admission, Kubernetes, and incident response together.

## Official References

1. [Sigstore Documentation](https://docs.sigstore.dev/): keyless signing model, certificates, transparency, trust, and artifact verification.
2. [Sigstore Cosign — Overview](https://docs.sigstore.dev/cosign/overview/): signing and verifying container images/OCI artifacts.
3. [Sigstore Cosign — Verify](https://docs.sigstore.dev/cosign/verifying/verify/): verifying key-based and keyless identities, CLI flags, and bundles.
4. [Sigstore Fulcio](https://docs.sigstore.dev/fulcio/overview/): short-lived signing certificates from OIDC identities.
5. [Sigstore Rekor](https://docs.sigstore.dev/logging/overview/): transparency logs and audit evidence.
6. [Sigstore Policy Controller](https://docs.sigstore.dev/policy-controller/overview/): image signature policy enforcement in Kubernetes.
7. [Notary Project — Notation](https://notaryproject.dev/docs/): OCI signing, verification, and trust policies/trust stores.
8. [Notary Project — Specifications](https://notaryproject.dev/specs/): signature envelopes/OCI artifacts and verification models.
9. [The Update Framework (TUF)](https://theupdateframework.io/): managing trust metadata and securing key/role updates.
10. [in-toto](https://in-toto.io/): metadata and integrity verification across supply-chain steps.
11. [SLSA](https://slsa.dev/): build provenance and software supply-chain security levels.
12. [OCI Image Specification](https://github.com/opencontainers/image-spec): digests, manifests, indexes, and artifact structures.
13. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry distribution, artifacts/referrers, and content addressing.
14. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission lifecycle and behavior.
15. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): webhooks, `failurePolicy`, and handling service unavailability.
16. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tags, digest pinning, image pulls, and runtime behavior.
17. [Kubernetes — Pod API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/pod-v1/): `containerStatuses[].imageID` and runtime status fields.
18. [Kyverno Documentation](https://kyverno.io/docs/): verifying signed images and enforcing admission policies by version.
19. [SPDX](https://spdx.dev/): software bill of materials and package inventories.
20. [CycloneDX](https://cyclonedx.org/): BOMs, dependency graphs, and security metadata.
21. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image/registry/runtime security.
22. [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycles, governance, and protecting key material.

> **Application note:** Cosign/Notation commands, certificate identity formats, OCI referrer layouts, trust-root updates, transparency evidence, KMS/HSM semantics, and Kubernetes admission/CRI `imageID`s vary by product and version. Key names, hostnames, digests, and timelines above are illustrative only. Prior to production operations, verify docs for your active tool versions, test in sandboxes, safeguard private keys/CI credentials, evaluate availability impact, and involve an incident commander when modifying policies, disabling signers, or quarantining images. **Never use revocation activities or security tests to destroy evidence or disrupt workloads without authorization.**
