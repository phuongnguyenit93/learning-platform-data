# Signature and Provenance Verification Policy

## 1. The Problem: A Runnable Image Is Not Necessarily a Trusted Image

A Pod may use an image with the right application name, hosted in a private registry, showing no critical vulnerabilities in a scan report—and still pose a severe risk if that image did not originate from an approved build workflow. An image name or tag like **v1.2.3** is a mutable label. If a CI account, registry push permission, or release pipeline is compromised, an attacker can swap the artifact while operators still see a familiar tag name.

A **signature and provenance verification policy** answers at least four questions before allowing a container to run:

1. **Which exact bytes are being deployed?** Is the artifact identified by the digest of the appropriate OCI image manifest/index or merely by a mutable tag?
2. **Who attested to the artifact?** Is the digital signature valid against a trusted public key or signer identity?
3. **How was the artifact built?** Does provenance evidence bind the exact digest, repository, commit, workflow, and approved builder?
4. **Who checked and enforced it?** Do the CI/CD gate and admission controller block cases lacking sufficient evidence rather than merely logging warnings?

This lesson belongs to the **Deployment Controls** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. It is one link in container security across build, distribution, and workload execution—alongside image hardening, CVE scanning, SBOMs, registry protection, secret management, Linux capabilities, Pod Security, Kubernetes RBAC, runtime monitoring, and incident response.

**Learning Objectives:**

- Distinguish image digests, signatures, attestations, SBOMs, and provenance.
- Design a trust policy verifying **exact artifact + right signer + right builder + right source/commit + right environment**.
- Understand traditional key-managed signing and **keyless** signing based on OIDC/Sigstore identities.
- Know the components **OCI registry**, **Sigstore Cosign**, **Fulcio**, **Rekor**, **in-toto Statement**, **SLSA provenance**, and related admission policies.
- Establish verification gates in CI, pre-deploy, and admission while avoiding **fail-open** behavior and uncontrolled exceptions.
- Complete an **offline** cryptography lab testing valid signatures, tampering, modified content, and provenance field validation.
- Complete a Kubernetes **dry-run** lab checking digest pinning and accurately interpreting the limits of manifest checks.
- Observe incidents, rotate keys, handle invalid attestations, and build a production rollout checklist.

**Safety Principles:** Practice commands use only mock files/code, test namespaces, and authorized systems. Never mount private signing keys inside application Pods, never overwrite production cluster policies, and never pass flags disabling signature or TLS verification just to make a lab "PASS".

## 2. Threat Model and Pre-Deployment Supply Chain

~~~mermaid
flowchart LR
    S["Source repository / commit"] --> B["Controlled builder / CI"]
    B --> I["OCI image identified by digest"]
    B --> P["Provenance attestation with subject digest"]
    I --> R["Registry + referrers/attestations"]
    P --> R
    K["Signing identity / key / trust root"] --> SIG["Signature and signer authentication"]
    SIG --> R
    R --> V["Verifier: digest, signature, provenance, policy"]
    V --> A["Admission / deployment gate"]
    A --> W["Kubernetes workload"]
    MON["Audit and runtime monitoring"] --> V
    MON --> W
~~~

| Attack Path | If Relying Only on Tags/Scanners | Required Defense |
| --- | --- | --- |
| **Tag mutated** | New image still carries familiar tag | Deploy by digest; verify exact digest |
| **Registry credential compromised** | Attacker pushes a different image into registry | Accept signatures only from trusted identities/keys; namespace/repository ACLs |
| **CI runner or workflow modified** | Image may still be signed by compromised job | Pin workflow/ref, branch protection, isolated builder, audit provenance |
| **Signing private key leaked** | Malicious artifacts can be signed with valid key | HSM/KMS, separation of duties, rotation/revocation, signer monitoring |
| **OIDC workflow impersonated** | Keyless signing issues cert to unintended identity | Verify issuer, subject/workflow identity, and policy trust root |
| **Attestation altered** | Provenance metadata can spoof commit/builder | Verify attestation signature, subject digest, and each claim |
| **Trusted builder, malicious source** | Signature and provenance remain valid | Review/branch protection, SAST, scanning, security testing, source policy |
| **Admission bypassed** | Pod created outside standard deploy path | Enforce on right resources/subresources; RBAC/admission/audit/runtime drift |
| **Registry/tlog/KMS unavailable** | Gate cannot fetch evidence | Fail closed for protected flows; controlled cache/bundles and runbooks |
| **Replay using old valid artifact** | Old signature remains cryptographically valid | Version/commit/release policy, acceptance windows, controlled revocation |

**A valid signature does not automatically prove an image is malware-free.** It proves a principal holding the corresponding private key (or an identity verified by the signing platform) signed a specific payload. If the signer is compromised, the build process is flawed, or malicious source code was mistakenly approved, the signature can still validate.

**Signed provenance also does not automatically prove the builder's claims are truthful.** Trust depends on whether the builder is isolated, workflow-controlled, protects credentials, and generates attestations from a trusted system rather than accepting self-asserted JSON from an untrusted step.

## 3. Distinguishing Digest, Signature, Attestation, Provenance, and SBOM

### 3.1. OCI Image Digest

An OCI image can be referenced by:

~~~text
registry.example.test/team/payments-api:v2.4.1
registry.example.test/team/payments-api@sha256:<64-hex-characters>
~~~

- **Tag** such as **v2.4.1** can move to another manifest if the registry does not lock tags.
- **Digest** is a hash of the referenced artifact's contents, usually **SHA-256 of the image manifest or image index**. It binds the reference to the exact hashed bytes.
- A multi-architecture image index and per-architecture manifests are objects with **different digests**. You must know precisely which subject is signed and which subject admission verifies.
- A digest does not prove who built the image, whether it is safe, or whether it complies with policy. **A digest only identifies content.**

A pipeline can resolve a tag to a digest right after build/push, sign the digest, and write that digest into GitOps/manifests. Never sign one digest while deploying a tag that could point to another digest.

### 3.2. Digital Signatures

A digital signature binds a **specific payload** to a private key. Verifiers validate it using a public key and trust-root/identity policy. For OCI images, tools like **Cosign** store signatures and related data as artifacts attached to the subject per registry and tool-version support.

A **signature valid** result raises further questions:

1. Which **digest** does the signature bind to? Does it match the actual deployed image?
2. Who issued the public key? Is it in the approved trust store?
3. If keyless, which **certificate identity** and **OIDC issuer** were verified?
4. If transparency log evidence is used, were inclusion/bundles and the trust root verified?
5. Does the artifact belong to a repository/environment that this identity is permitted to release?
6. Does policy require multiple independent signers or timing constraints?

Never treat seeing a signature in the registry as sufficient: a registry can hold **multiple signatures** from arbitrary principals.

### 3.3. Attestation

An **attestation** is a structured statement about an artifact or how it was produced, bound to an identity and cryptographically verified. It can express scan results, SBOMs, licenses, test outcomes, policy reviews, or provenance.

In the in-toto ecosystem, an attestation typically contains:

- **Statement**: statement format (**_type**), **subject**, and **predicateType**.
- **subject**: artifact name and digest being described.
- **predicateType**: content type, e.g., SLSA provenance.
- **predicate**: specific data such as builder, build invocation, inputs, and source.
- **DSSE envelope/signature**: signing and verification wrapper per tool model.

**Do not equate self-asserted JSON with a verified attestation.** For JSON to be trusted, it must be properly signed, bound to the subject, and checked by a verifier against trust policy.

### 3.4. Provenance

**Build provenance** describes **how an artifact was created**, rather than just what is inside it. In SLSA Provenance v1, key fields typically include:

| Field | Meaning | What to Verify |
| --- | --- | --- |
| **_type** | in-toto Statement format | Matches supported Statement type |
| **subject[].name** | Name of described artifact | Matches expected repository/object |
| **subject[].digest.sha256** | Subject digest | Matches target manifest/index digest exactly |
| **predicateType** | Predicate type | Matches allowed SLSA provenance version |
| **predicate.buildDefinition.buildType** | Build type/execution method | Belongs to approved build process |
| **predicate.buildDefinition.externalParameters** | External build parameters | Source repo, ref, commit, and policy-relevant inputs |
| **predicate.buildDefinition.resolvedDependencies** | Dependencies/source resolved by builder | Inspect source and digests/commits; distrust missing fields |
| **predicate.runDetails.builder.id** | Claimed builder identity | Matches trusted builder allowlist |
| **predicate.runDetails.metadata** | Build run metadata | Used for investigation/auditing; check required fields |

SLSA structure varies by **predicate version**; do not use a v0.2 parser to claim v1 verification without mapping schemas. **Commit SHA** is a stronger source anchor than branch name **main**, since branches move over time; verify the exact workflow and release evidence from that commit.

### 3.5. SBOMs and Scans Do Not Replace Provenance

| Evidence | Answers Question | Does Not Automatically Prove |
| --- | --- | --- |
| **SBOM** | Which packages/dependencies are inside the artifact (per tool/scope)? | Who built it, source commit, artifact origin |
| **Vulnerability scan** | Which known issues exist per scanner/database? | Zero remaining flaws, valid signature, or trusted builder |
| **Signature** | Was the payload signed by a valid identity/key? | Safe content or truthful provenance |
| **Provenance** | What builder/source/process/inputs were declared? | That the build wasn't compromised or source is malware-free |
| **Policy decision** | Does the evidence bundle meet defined requirements? | Complete absence of runtime risk |

A mature policy should **verify both the artifact signature and attestation signature**, then evaluate specific claims; SBOM/scan/quality gates can be integrated as separate conditions.

## 4. Writing a Trust Policy Before Selecting Tools

### 4.1. Questions a Complete Trust Policy Must Answer

| Control Axis | Illustrative Condition | If Omitted |
| --- | --- | --- |
| **Scope** | Only namespace **payments-prod**, container image **registry.example.test/payments/** | Policy might miss Pods needing protection |
| **Artifact** | Only images referenced by **@sha256:** matching verified digest | Mutable tags or TOCTOU |
| **Signer** | Public key issued by release team or approved OIDC workflow | Anyone could sign their own artifact |
| **Identity issuer** | Specific OIDC issuer with valid trust chain | Untrusted identity origin accepted |
| **Repository/workflow** | Protected release workflow in the official repo | Experimental workflows trusted mistakenly |
| **Provenance subject** | Subject name/digest matches deployed image | Attestation from image A reused for image B |
| **Builder** | Builder ID on trust list with credible identity proof | Self-asserted JSON builder ID accepted |
| **Source** | Exact repo, commit SHA, release tag/protected branch | Builds from forks or unapproved commits |
| **Freshness/approval** | Commit belongs to an approved, unrevoked release | Old image replay still allowed |
| **Verification error** | Missing signature/attestation, wrong identity, timeout → DENY per policy | Fail-open creates a backdoor on registry errors |
| **Exception** | Ticket, owner, namespace/image/digest, expiry, audit | Allow-all stays permanently |

**A repository-name check inside provenance cannot replace checking the signer identity.** An attacker with a signing key or signing permission could declare a fake repository; you need a trusted builder, explicit identity, and binding to a governed process.

### 4.2. Practical Control Ladder

1. **Level 0 – unverified:** Only image tag and allowed registry; virtually no supply-chain proof.
2. **Level 1 – content-addressed:** Pin **@sha256:**; identifies exact bytes, yet not the creator.
3. **Level 2 – signature verification:** Requires valid signature from trusted key/identity matching the exact digest.
4. **Level 3 – provenance verification:** Requires signed attestation with matching subject digest and compliant source/builder/workflow.
5. **Level 4 – multi-dimensional control:** Adds release approvals, SBOM/scans, tests, policy-as-code, admission enforcement, auditing, and runtime drift detection.

This is a **learning model**, not the official SLSA level specification. A pipeline claiming a high level must still be evaluated against actual specification requirements and trust boundaries.

### 4.3. Deployment Contract Example

~~~text
Application: payments-api
Environment: payments-prod
Image repository: registry.example.test/payments/api
Image reference: digest-only (@sha256:...)
Signature trust: release signing key v3 or standard keyless identity
OIDC issuer allowed: https://token.actions.githubusercontent.com
Workflow identity: release.yml in official repository (commit/ref checked)
Provenance type: SLSA Provenance v1
Subject: image manifest/index digest matching Deployment
Builder: builder ID in approved list
Source: protected and approved commit SHA
Attestation: signature verified before inspecting claims
Missing/invalid evidence: DENY + alert
Break-glass: owner/ticket/digest/expiresAt, audited and reviewed
Recheck: every image change / Pod creation / policy change / incident
~~~

Names above are illustrative. Production must enforce **concrete values** for trusted identity, builder ID, workflow, branch/ref, commit, and trust root—never wildcards like **any GitHub Actions** or **any keyless signer**.

## 5. Key-Managed vs. Keyless Signing: Two Trust Models

### 5.1. Key-Managed Signing

- Private key signs; corresponding public key/CA verifies.
- Organization issues and distributes public keys via **trusted channels** (reviewed GitOps, trust stores, KMS, admission config).
- Private keys should be protected in KMS/HSM with tight access, separating artifact builders from release approvers where needed.
- Never store private keys in Dockerfiles, container images, ConfigMaps, public repositories, CI logs, or workload-readable secrets.
- Govern rotation, revocation, key ID lists, acceptance windows for old keys, and KMS recovery plans.

If an attacker can **replace both the private signing key and the verifier's public key in policy**, signature checking becomes meaningless. The verifier's trust store must be isolated from untrusted build pipeline privileges.

### 5.2. Keyless Signing with Sigstore

Some Sigstore flows use a workflow/signer OIDC identity, short-lived certificates from **Fulcio**, and transparency log **Rekor** to bind signatures to an identity at signing time. The system's trust root comprises verifier-supported components/keys or bundles; keep it updated per Sigstore guidance and version.

**Components verified separately:**

1. Signature matches payload/digest.
2. Certificate chain leads to Fulcio or an approved CA/trust root.
3. Exact **OIDC issuer**, not just email or display name.
4. Exact **certificate identity** matching approved repo/workflow/ref or signing identity.
5. Transparency log proof, signing time, and trust root per workflow/version.
6. Subject digest/attestation claims match application policy.

**Rekor inclusion does not prove an image is benign.** It aids transparency/auditing of signing events and certain timestamp evidence, without confirming the commit was reviewed or the builder wasn't compromised. Likewise, short-lived certificate expiration after signing does not automatically invalidate artifacts signed during validity; apply your verifier's exact bundle/timestamp rules.

### 5.3. Operational Comparison

| Aspect | Key-Managed | Keyless |
| --- | --- | --- |
| Signer identity | Organization-issued public key | OIDC issuer + certificate identity + trust root |
| Prominent risk | Private key leak or misuse | Compromise of workflow/OIDC claims and signing environment |
| Lifecycle | Org-managed key rotation/revocation | Short-lived certs and trust root/log verification |
| Required policy | Allowed keys, key IDs, permitted environments | Allowed issuer, identity, workflow/ref, trust root |
| Offline capability | Depends on artifacts/bundles and trust setup | Needs proper bundles/proofs to verify per version |
| Common rule | Must match digest and provenance claims | Must match digest and provenance claims |

**Never conclude "keyless = no key governance needed".** Verifiers still trust CA/trust roots/attestations/logs and OIDC policy config. Keyless removes long-lived private key handling for signers in suitable workflows without eliminating trust governance.

## 6. OCI Signatures, Subject Digest, and Registries

### 6.1. Which Artifact Is Being Signed?

OCI registries can store image manifests/indexes alongside related artifacts such as signatures, SBOMs, and attestations. Registries may support **OCI referrers** or compatible storage schemes used by signing tools.

Different objects have different digests:

~~~text
registry.example.test/team/app@sha256:IMAGE_MANIFEST_DIGEST
registry.example.test/team/app@sha256:IMAGE_INDEX_DIGEST
signature/attestation attached to specific SUBJECT
SBOM describing identified artifact
~~~

**IMAGE_MANIFEST_DIGEST** and **IMAGE_INDEX_DIGEST** are placeholders, not real digests. If a multi-platform image is released under an image index, policy must clarify whether verification checks the index, per-platform manifests, or both depending on tooling and kubelet pulls. Never verify digest A in CI while letting Pods deploy digest B.

### 6.2. Divergence Between Tag/Digest and Pod Execution

A Deployment specifying a tag may resolve it to a digest at one moment. If the tag moves, subsequent pulls may fetch different content depending on `imagePullPolicy`/caches. Therefore:

- Build/push the image and obtain its **real digest** from the registry.
- Sign that exact digest and issue provenance for that subject.
- Write **@sha256:** in GitOps/Deployments or enable verified admission tag-to-digest mutation.
- Verify both the admitted PodSpec **and** running `imageID`/digest on nodes after rollout.
- Account for controller-created Pods, init/ephemeral containers, and mutations from other webhooks.

**Digest pinning mitigates tag replacement**, yet does not verify identity; cryptographic verification and trust policies remain essential.

### 6.3. Mirroring or Copying Images to Another Registry

Copying or re-tagging images can change references, registries, and/or manifest digests depending on tools and formats—especially with media-type conversions or image indexes. Verify:

- Whether the destination digest stayed identical;
- Whether signatures/attestations/referrers were copied and remain bound to the right subject;
- Whether verifiers inspect the origin registry or mirror;
- Whether identity/scope policies allow the destination repository;
- Whether mirror permissions and TLS are properly configured.

Never assume "same layers" means identical manifest digests or that old signatures validate after artifact transformation.

## 7. SLSA/in-toto Provenance: What to Check Beyond the Signature?

### 7.1. Statement and Predicate

A typical illustrative **in-toto Statement v1**:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.test/payments/api",
      "digest": {
        "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://builder.example.test/build/v1",
      "externalParameters": {
        "source": {
          "uri": "https://github.com/example/payments",
          "revision": "1111111111111111111111111111111111111111"
        }
      },
      "internalParameters": {},
      "resolvedDependencies": []
    },
    "runDetails": {
      "builder": {
        "id": "https://builder.example.test/trusted"
      },
      "metadata": {
        "invocationId": "release-123"
      }
    }
  }
}
~~~

**Warning:** This is **illustrative JSON**, not a signed attestation; digest **aaaaaaaa...**, builder/repo, and commit **111111...** are mock data. Fields inside **externalParameters** and **resolvedDependencies** depend on the provenance generator's **buildType**. A verifier must never assume every builder uses the exact same **externalParameters.source.revision** JSON path shown here.

### 7.2. Standard Verification Sequence

~~~mermaid
flowchart TD
    START["Pod/Deployment request"] --> D["Resolve & pin image digest"]
    D --> S["Fetch signature and signed provenance"]
    S --> X{"Crypto + trust root + identity PASS?"}
    X -- "No" --> DENY["DENY, audit & alert"]
    X -- "Yes" --> M{"subject digest = image digest?"}
    M -- "No" --> DENY
    M -- "Yes" --> B{"builder/buildType in approved list?"}
    B -- "No" --> DENY
    B -- "Yes" --> C{"repo + commit/ref + workflow pass policy?"}
    C -- "No" --> DENY
    C -- "Yes" --> EXTRA["Security tests, SBOM/scan, release approval"]
    EXTRA --> PASS{"All gates PASS?"}
    PASS -- "No" --> DENY
    PASS -- "Yes" --> ALLOW["ALLOW + log decision evidence"]
~~~

**Always verify cryptography before trusting JSON fields.** A policy that merely parses metadata and checks **builder.id** can be bypassed by anyone crafting JSON claiming that builder ID.

### 7.3. Do Not Equate Build Invocation with Source Code Safety

Provenance may prove a workflow used source repository/commit X, yet:

- Build scripts might fetch unpinned dependencies from the internet without digests;
- Runners might be compromised, use poisoned caches, or hold overly broad secret access;
- External parameters might be controllable by untrusted callers;
- Builders might misreport or omit certain inputs;
- Source commit X itself might contain malicious code merged by mistake.

To raise assurance, use trusted builders generating provenance tamper-resistant against untrusted build steps, pin dependencies/build environments, protect workflows/branches, and enforce scan/test results. A keyless certificate for a **workflow repo** cannot replace those controls.

### 7.4. Avoid Confusing Data Types

- A **tarball** digest is not an OCI image manifest digest.
- A Git **commit SHA** is not an image digest and usually lives in a different algorithm namespace.
- **predicateType** is not **buildType**: one names the claim format, the other describes the build process.
- **subject.name** provides naming context, yet cryptographic verification must bind both digest and trust root.
- A multi-subject attestation must not automatically approve every listed subject if policy targets one specific subject.
- Tools may output attestations as **envelopes**, **decoded payloads**, or differing JSON structures; always know which fields the verifier actually authenticated.

## 8. Signing and Verifying OCI Images with Cosign in a Pipeline

### 8.1. Prerequisites

Commands below illustrate a **reference workflow** for a test CI/registry environment with proper access:

- Cosign version pinned with compatible trust-root policy.
- Image already built/pushed to an authorized registry with a real digest.
- Pipeline and signing account authorized to push signatures/referrers to that repository.
- Verifier authorized to read the registry, signatures, attestations, and trusted public keys/trust roots.
- Signing private keys or identities provisioned via a dedicated process, never exposed to arbitrary build jobs.
- Registry/signing operations use trusted TLS, never disabling TLS checks.

**Never use mock registry addresses, fake digests, or public keys fetched from untrusted sources as production evidence.**

### 8.2. Example Signing with Separate Public/Private Keys

~~~bash
# Test-environment example: substitute a real digest returned by the registry.
IMAGE='registry.example.test/payments/api@sha256:REPLACE_WITH_REAL_DIGEST'

# Sign when CI holds a valid PRIVATE KEY managed by KMS/HSM/secret manager.
# Path ./secrets/release.key is a logical example, not a key supplied in this lesson.
cosign sign --key ./secrets/release.key "$IMAGE"

# Independent verifier needs only the TRUSTED PUBLIC KEY.
cosign verify --key ./trust/release.pub "$IMAGE"
~~~

**This snippet requires real setup and cannot run with placeholders.** Cosign CLI flags and storage layouts vary across major versions; pin the version, consult official help, and test registry support before deploying.

A passing **cosign verify** result proves only that the signature matched the passed key/identity options. Unless policy also checks **repository scope, provenance builder/source, and release approval**, another artifact signed by the same key could still slip in.

### 8.3. Example Keyless Verification with Tightly Bound Identity

~~~bash
IMAGE='registry.example.test/payments/api@sha256:REPLACE_WITH_REAL_DIGEST'

cosign verify \
  --certificate-identity='https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com' \
  "$IMAGE"
~~~

**ORG/REPO** is a placeholder; the actual certificate identity generated during signing must match exactly or via an approved constrained pattern. **Never** substitute overly broad regexes like "any repo on GitHub". If releases trigger from tags, the identity format differs from branches. Cross-check certificate identities against the actual release workflow and protected branch/tag policies.

Strong keyless policies also verify the trust root/Sigstore bundle/transparency log per tool version. **Never disable tlog or TLS verification just to get a PASS.**

### 8.4. Verifying Provenance Attestations

For provenance attestations produced and signed by a trusted builder pipeline, reference check:

~~~bash
IMAGE='registry.example.test/payments/api@sha256:REPLACE_WITH_REAL_DIGEST'

cosign verify-attestation \
  --key ./trust/provenance-signer.pub \
  --type slsaprovenance \
  "$IMAGE"
~~~

Depending on the Cosign/attestation version, **--type**, payload output format, and keyless options vary. Pin versions and verify exact syntax. **This command only verifies the cryptographic envelope/attestation type as supported by the tool; policy must still parse and check builder, buildType, source repo/commit, subject digest, and release approval.** If the attestation signer differs from the image signer, verify two trusted identities in separate steps.

Before allowing deployment:

1. Verify the image signature and digest.
2. Verify the attestation signature/bundle.
3. Confirm the decoded Statement's **subject** matches the image digest.
4. Confirm **predicateType** and schema version.
5. Confirm **builder.id** is approved and claims originate from a trusted builder.
6. Confirm source repository, commit, and workflow/ref per the corresponding `buildType`/producer.
7. Confirm test/scan/SBOM results and release approval per policy.
8. Log **image digest + decision + trust policy version + attestation digest/bundle ID** to audit logs.

**Never parse JSON output while ignoring the verification command's exit status.** An attacker can supply spotless JSON unsigned by any trusted signer.

## 9. Lab A — Offline Cryptography and Provenance Without a Registry

This lab uses **OpenSSL + jq + sha256sum** on Linux/WSL or a Unix test environment. The goal is understanding the link between content hashes, signatures, trust keys, and provenance claims without pushing/pulling container images.

**Simulation Boundary:** **artifact.txt** represents a mock artifact. Its SHA-256 is **not** an OCI image manifest digest. Signing JSON directly with OpenSSL is **not full Cosign/DSSE format** and does not produce production-grade SLSA attestations. The lab safely illustrates cryptographic checks and policy semantics.

### 9.1. Prepare an Isolated Directory and Mock Artifact

Run all commands in the **same shell**. Use a private temporary directory you own, never a repository or production secret directory:

~~~bash
set -eu

LAB="$(mktemp -d)"
chmod 700 "$LAB"
cd "$LAB"

printf '%s\n' 'FAKE_CONTAINER_ARTIFACT_LAB_005' > artifact.txt

DIGEST="$(sha256sum artifact.txt | awk '{print $1}')"
printf 'Demo SHA256: %s\n' "$DIGEST"

# Verify only that the digest is exactly 64 hex characters.
printf '%s\n' "$DIGEST" | grep -Eq '^[0-9a-f]{64}$'
~~~

**Expected:** A 64-hex SHA-256 digest and strictly mock data in the lab directory. Never place credentials or real application files inside the test directory.

### 9.2. Generate Ephemeral Lab Signing Keys

~~~bash
umask 077

openssl genpkey \
  -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out lab-private.pem

openssl pkey \
  -in lab-private.pem \
  -pubout \
  -out lab-public.pem

# Inspect only metadata and the public key.
ls -l lab-private.pem lab-public.pem
openssl pkey -pubin -in lab-public.pem -noout
~~~

**Expected:** Private key file restricted via **umask 077**; public key derived from private key and containing no secret. This key **has zero standing as a production trust root**. Never commit private keys to Git, registries, CI logs, or Pods, and never sign organizational images with lab keys.

### 9.3. Create an Illustrative Build Statement

Use `jq` to avoid JSON escaping bugs and embed the exact subject digest into the statement:

~~~bash
EXPECTED_SOURCE='https://github.com/example/payments'
EXPECTED_COMMIT='1111111111111111111111111111111111111111'
EXPECTED_BUILDER='https://builder.example.test/trusted'

jq -n \
  --arg sha "$DIGEST" \
  --arg repo "$EXPECTED_SOURCE" \
  --arg commit "$EXPECTED_COMMIT" \
  --arg builder "$EXPECTED_BUILDER" \
  '{
    "_type": "https://in-toto.io/Statement/v1",
    subject: [{
      name: "registry.example.test/payments/api",
      digest: { sha256: $sha }
    }],
    predicateType: "https://slsa.dev/provenance/v1",
    predicate: {
      buildDefinition: {
        buildType: "https://builder.example.test/build/v1",
        externalParameters: {
          source: { uri: $repo, revision: $commit }
        },
        internalParameters: {},
        resolvedDependencies: []
      },
      runDetails: {
        builder: { id: $builder },
        metadata: { invocationId: "lab-invocation-005" }
      }
    }
  }' > statement.json

jq -e '._type == "https://in-toto.io/Statement/v1"' statement.json
~~~

**Expected:** Statement holds the exact subject digest and mock builder/source/commit values. Because the lab runner supplied those fields directly, **this does not prove a real trusted builder**. In production, provenance must come from a trusted builder protected against modification by untrusted build steps.

### 9.4. Sign the Statement and Verify the Signature

~~~bash
openssl dgst -sha256 \
  -sign lab-private.pem \
  -out statement.sig \
  statement.json

openssl dgst -sha256 \
  -verify lab-public.pem \
  -signature statement.sig \
  statement.json
~~~

**Expected:** **Verified OK**. This proves the current Statement matches the signature generated by the private key paired with **lab-public.pem**.

**Key Insight:** If a verifier fetches the public key from the same untrusted location as the Statement with uncontrolled write access, an attacker can swap both key and signature. Production must distribute trusted public keys/trust roots via an independent, reviewed, audited channel.

### 9.5. Verify Statement Claims After Cryptographic Verification

Assuming signing PASSED, enforce **subject digest + builder + source repo/commit**:

~~~bash
jq -e \
  --arg expectedDigest "$DIGEST" \
  --arg expectedRepo "$EXPECTED_SOURCE" \
  --arg expectedCommit "$EXPECTED_COMMIT" \
  --arg expectedBuilder "$EXPECTED_BUILDER" \
  '
    ._type == "https://in-toto.io/Statement/v1"
    and .predicateType == "https://slsa.dev/provenance/v1"
    and (
      [.subject[]?
        | select(
            .name == "registry.example.test/payments/api"
            and .digest.sha256 == $expectedDigest
          )
      ] | length == 1
    )
    and .predicate.runDetails.builder.id == $expectedBuilder
    and .predicate.buildDefinition.externalParameters.source.uri == $expectedRepo
    and .predicate.buildDefinition.externalParameters.source.revision == $expectedCommit
  ' statement.json
~~~

**Expected:** **true**, exit code 0. This expresses policy specifically for the **lab schema/buildType**. With real SLSA provenance, parse per exact `buildType` and verify the issuing builder's trust rather than matching fields arbitrarily.

### 9.6. Negative Test 1 — Modify Content While Keeping the Old Signature

~~~bash
jq '.predicate.runDetails.builder.id = "https://attacker.example.test/builder"' \
  statement.json > tampered-statement.json

if openssl dgst -sha256 \
  -verify lab-public.pem \
  -signature statement.sig \
  tampered-statement.json; then
  echo "FAIL: tampered statement unexpectedly verified"
  exit 1
else
  echo "PASS: cryptographic integrity violation detected"
fi
~~~

**Expected:** Signature verification fails; script prints **PASS: cryptographic integrity violation detected**. Requires no cluster exploitation or external endpoints.

### 9.7. Negative Test 2 — Valid Signature, Disallowed Release

The original provenance keeps its valid signature; change the **policy requirement** to another commit to demonstrate **signature valid ≠ release approved**:

~~~bash
REQUIRED_RELEASE_COMMIT='2222222222222222222222222222222222222222'

# Signature on original statement remains valid.
openssl dgst -sha256 \
  -verify lab-public.pem \
  -signature statement.sig \
  statement.json

# Release policy demands a different commit -> must DENY.
if jq -e \
  --arg commit "$REQUIRED_RELEASE_COMMIT" \
  '.predicate.buildDefinition.externalParameters.source.revision == $commit' \
  statement.json > /dev/null; then
  echo "FAIL: unapproved commit passed release policy"
  exit 1
else
  echo "PASS: valid signature rejected by source/commit policy"
fi
~~~

**Expected:** OpenSSL outputs **Verified OK**, yet commit policy rejects it. This highlights the vital boundary between **cryptographic verification** and **deployment authorization**.

### 9.8. Negative Test 3 — Right JSON Fields, Untrusted Key

Generate an **attacker** keypair locally inside the lab directory and sign the Statement. Requires no network:

~~~bash
openssl genpkey \
  -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out untrusted-private.pem

openssl pkey \
  -in untrusted-private.pem \
  -pubout \
  -out untrusted-public.pem

openssl dgst -sha256 \
  -sign untrusted-private.pem \
  -out untrusted.sig \
  statement.json

# New signature must NOT pass against the trusted public key.
if openssl dgst -sha256 \
  -verify lab-public.pem \
  -signature untrusted.sig \
  statement.json; then
  echo "FAIL: untrusted signer unexpectedly accepted"
  exit 1
else
  echo "PASS: untrusted signing key rejected"
fi
~~~

**Expected:** Verification against **lab-public.pem** fails. Checking against **untrusted-public.pem** would verify mathematically, yet that **does not** put the attacker's key on the trusted signers list. **Mathematical validity and trust policy decisions are two separate steps.**

### 9.9. Positive Restoration Check and Cleanup

~~~bash
# Re-verify original artifact integrity.
sha256sum -c <(printf '%s  %s\n' "$DIGEST" artifact.txt)

# Original signature still verifies with the valid key.
openssl dgst -sha256 \
  -verify lab-public.pem \
  -signature statement.sig \
  statement.json

# Once results are recorded, delete only the lab directory you created
# after confirming its value and contents to avoid accidental deletion.
printf 'Lab directory: %s\n' "$LAB"
~~~

**Never execute a recursive delete on an unverified variable path.** After checking and no longer needing evidence, clean up the lab directory via your machine's approved file manager/shell steps.

### 9.10. Lab A Acceptance Table

| Test | Expected Outcome | Meaning |
| --- | --- | --- |
| Mock artifact SHA-256 | 64 hex chars | Sample content identifier established |
| Original sig + lab trusted key | PASS | Statement integrity and key match |
| Matching builder/source/digest/commit | PASS | Claims satisfy mock schema policy |
| Tampered statement with old signature | FAIL | Content tampering caught |
| Different commit policy despite valid sig | FAIL | Release fails policy |
| Signature from another key | FAIL | Signer untrusted |
| Self-asserted unsigned JSON | FAIL by production design | Cannot infer a trusted builder |

**Lab A does not prove Cosign, DSSE, Rekor, or SLSA trusted builders are deployed.** It intentionally isolates cryptography, signer trust, and claim inspection so learners never conflate them.

## 10. Lab B — Kubernetes: Digest-Pinned Manifests and Admission Dry-Run

### 10.1. Goal and Limitations

This lab illustrates **digest-pinned image declaration**, checking every container in a Pod, and how admission evaluates requests if the platform team has configured signature/provenance policies. The lab **does not** install admission controllers, alter cluster-scoped resources, or run a fake image digest.

**Prerequisites:**

- Lab machine with **kubectl** and **jq**, plus test-cluster API discovery read access for dry-runs.
- To test real server-side admission, the test Kubernetes cluster must already have Kyverno/Sigstore Policy Controller (or equivalent) installed and configured by the platform team.
- A dedicated **signature-lab-005** namespace owned by the learner when running server-side dry-runs; creating this namespace on the test cluster is optional.
- Image refs below are **mock**. Never create live Pods with them; use **client dry-run** or **server dry-run** solely to evaluate policy.
- Without an admission verifier, **never** conclude cryptographic policy PASSES merely because client-side syntax checks PASS.

### 10.2. Digest-Pinned Pod Example

Save as **pod-pinned-005.yaml** in your lab directory:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: test-pinned-image
  namespace: signature-lab-005
  labels:
    app: supplychain-test
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.test/training/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

The 64-character **aaaaaaaa...** string is only **syntactically valid** as an example digest and **does not point to a real image**. A proper signature/provenance verifier must reject it for lacking a real artifact/trusted evidence. Never start a live Pod from this manifest.

### 10.3. Mutable-Tag Pod Example for Negative Testing

Save as **pod-tagged-005.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: test-tag-only
  namespace: signature-lab-005
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.test/training/app:v1
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Tag **v1** can be moved to another manifest. Policies requiring digest-pinned deployments reject this manifest (unless an admission controller explicitly resolves/pins and verifies it beforehand).

### 10.4. Checking Digest Pinning Syntax Across All Containers

The command below uses **kubectl client dry-run** to convert YAML to JSON and **jq** to verify every declared image across **containers/initContainers/ephemeralContainers**:

~~~bash
kubectl create --dry-run=client -f pod-pinned-005.yaml -o json \
  | jq -e '
      ([.spec.containers[]?.image]
       + [.spec.initContainers[]?.image]
       + [.spec.ephemeralContainers[]?.image]) as $images
      | ($images | length > 0)
        and ($images | all(.[]; test("@sha256:[0-9a-f]{64}$")))
    '
~~~

**Expected:** **true**, exit status 0, because the image string follows digest syntax. **This is strictly a string linter**—it contacts no registry and verifies no signature, provenance, source, or builder.

Matching negative test command:

~~~bash
if kubectl create --dry-run=client -f pod-tagged-005.yaml -o json \
  | jq -e '
      ([.spec.containers[]?.image]
       + [.spec.initContainers[]?.image]
       + [.spec.ephemeralContainers[]?.image]) as $images
      | ($images | length > 0)
        and ($images | all(.[]; test("@sha256:[0-9a-f]{64}$")))
    ' > /dev/null; then
  echo "FAIL: mutable tag was accepted by digest-only linter"
  exit 1
else
  echo "PASS: mutable tag rejected by digest-only linter"
fi
~~~

**Expected:** **PASS: mutable tag rejected by digest-only linter**. In real CI, enable **pipefail** or use tools/parsers with strict failure semantics so **kubectl** failures are not masked by **jq** exit codes. In Bash, set **set -o pipefail** before both checks and separate YAML parse failures from policy violations.

### 10.5. Server-Side Admission Test Only When Policy Exists

If the platform team installed signature/provenance admission verification, you may create a **dedicated test namespace** per granted rights:

~~~bash
# ONLY in a test cluster after confirming no one else owns the namespace.
kubectl create namespace signature-lab-005
~~~

Then run **dry-run=server** without creating Pods:

~~~bash
kubectl apply --dry-run=server -f pod-pinned-005.yaml

kubectl apply --dry-run=server -f pod-tagged-005.yaml
~~~

**How to Interpret Results:**

| Manifest | Expected Check | What Must Be Noted |
| --- | --- | --- |
| **pod-pinned-005.yaml** fake digest | Verifier must DENY if policy demands trusted signature + provenance and artifact is missing | If PASS, policy may be missing, scope unmatched, or dry-run did not trigger desired enforcement |
| **pod-tagged-005.yaml** tag | Digest-only policy should DENY unless admission pins tag to digest and verifies | Never mistake image pull errors for admission proof |
| Real-digest manifest + trusted evidence | Can ALLOW if all cryptographic and provenance checks pass | Verify exit status, audit logs, and policy version |
| Signed manifest, wrong source/builder | Must DENY when provenance rules constrain builder/source | Checking signatures alone is insufficient |

**Not every admission webhook handles dry-run identically to live requests**, due to `sideEffects`/logic/mutations. If server dry-run is rejected because a webhook lacks dry-run support or behaves differently from live deployments, treat that as a **technical condition to investigate** rather than immediately concluding the signature failed or policy PASSED.

Afterward:

~~~bash
# Only if created by this lab and containing no one else's resources:
kubectl delete namespace signature-lab-005
~~~

### 10.6. Want to Verify Real Signatures in a Kubernetes Lab?

Prepare a **real** artifact in a test registry:

1. Build a minimal image from an allowed source and push to a TLS-enabled test registry.
2. Record the actual OCI manifest/index digest from the registry rather than typing 64 placeholder characters.
3. Sign the image with a test trust key/identity and publish an attestation with matching subject digest from a test builder.
4. Scope the admission policy strictly to the test namespace and test registry—**never** edit cluster-wide production.
5. Prepare test variants: **unsigned**, **signed by untrusted key**, **signed with wrong provenance builder/commit**, and **fully authorized**.
6. Run admission tests on the test cluster; capture decision logs, trust policy version, and DENY reasons.
7. Only after positive/negative tests pass accurately should staging/production expansion be considered.

This is a **conditional extension**; registry/KMS/Sigstore infrastructure is not assumed available. Never generate a self-signed key and inject it into production trust stores just to make an exercise pass.

## 11. Designing an Admission Policy That Verifies Signatures and Provenance

### 11.1. Common Implementation Mechanisms

- **Kyverno `verifyImages`:** Can verify image signatures/attestations according to the installed Kyverno version's schema; configure match/exclude rules, attestors, and attestation conditions to enforce.
- **Sigstore Policy Controller:** Configures signature/attestation policies against trust roots and image scopes; verify versioned API and bundle behavior.
- **Gatekeeper/OPA with external verification:** Gatekeeper/Rego/CEL does not natively pull referrers and verify cryptography; pair with a trusted external data/verification adapter and check claims afterward.
- **Kubernetes `ValidatingAdmissionPolicy` (CEL):** Can check manifest fields like digest pinning; **lacks network/cryptographic libraries to verify OCI signatures/provenance directly**.
- **Cloud binary authorization:** Provider-managed allowlisting of signers/attestations at admission; review service accounts, regions, key policies, and workload scopes.

**Choose tools for verified capabilities**, not merely because they "support admission". Support for provenance checks, multi-platform OCI indexes, fail-closed modes, transparency bundles, private registry credentials, and mutation ordering varies widely across tools and versions.

### 11.2. Policy-as-Code as a Control Specification

The example below is **pseudocode**, intentionally not a directly applyable Kyverno/Gatekeeper manifest:

~~~yaml
# POLICY PSEUDOCODE; DO NOT kubectl apply.
policy:
  id: payments-release-provenance
  scope:
    namespaces: [payments-prod]
    repositories: [registry.example.test/payments/*]
  artifact:
    requireDigestPin: true
    requireManifestDigestMatch: true
  signature:
    required: true
    allowedKeyIds: [release-key-v3]
    allowedOIDCIssuers:
      - https://token.actions.githubusercontent.com
    allowedWorkflowIdentities:
      - https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main
  attestation:
    required: true
    predicateType: https://slsa.dev/provenance/v1
    requireSignedPayload: true
    requireSubjectDigestMatch: true
    allowedBuilderIds:
      - https://builder.example.test/trusted
    requireApprovedRepoAndCommit: true
  release:
    requireApproval: true
    rejectRevokedDigest: true
  enforcement:
    mode: DENY
    missingEvidence: DENY
    invalidEvidence: DENY
    verifierUnavailable: DENY
  exception:
    requireTicket: true
    scopeByDigest: true
    requireExpiry: true
    audit: true
~~~

**You must translate this specification into the exact API/schema of your deployed admission engine.** Specifically, **allowedWorkflowIdentities**, **requireApprovedRepoAndCommit**, and **verifierUnavailable** represent desired logic, **not** literal fields on any single tool.

### 11.3. Targeting the Right Objects

A strong policy covers:

- Direct Pods and Pods created by **Deployments/StatefulSets/DaemonSets/Jobs/CronJobs** per controller/admission execution.
- **containers**, **initContainers**, and **ephemeralContainers** update paths where supported.
- Namespace/workload labels aligned with trust boundaries; prevent attackers from editing labels to escape scope.
- Manifest images after valid mutations (e.g., image rewrites/mirrors) and actual subjects pulled at runtime.
- Reviewed exceptions for Kubernetes system controllers and registry mirrors—never unconditional bypasses.
- Protecting permissions to modify/delete admission policies, webhook configurations, and ClusterRoleBindings.

**A policy checking only Deployment objects while skipping Pod admission paths misses directly created Pods.** Conversely, checking only Pod CREATE does not stop runtime tampering via node/container sockets or out-of-band image mutations.

### 11.4. Webhook/Mutation Ordering and TOCTOU

If admission resolves a tag to a digest and writes that digest back into PodSpec, ensure:

1. The resolved digest is the exact subject verified.
2. No subsequent webhook alters the image in a way that breaks binding.
3. The actual image pulled by kubelet matches the allowed digest.
4. Images are verified across every mutable container path.
5. On registry/tlog/KMS errors, decisions never fall back to default allow.

**TOCTOU** (time-of-check/time-of-use) arises when an object is checked in one state yet executed in another. Digest pinning, inspecting effective PodSpecs, and observing runtime `imageID`s narrow this gap, though cannot eliminate every risk if a node itself is compromised.

## 12. CI/CD Gate: Releasing Artifacts Before Deployment

### 12.1. Recommended Release Flow

~~~mermaid
flowchart TD
    C["Protected source commit"] --> T["Tests, SAST, dependency policy"]
    T --> B["Isolated/reproducible-enough trusted builder"]
    B --> O["Push OCI image; collect immutable digest"]
    O --> V["Vulnerability scan, SBOM, license checks"]
    V --> S["Trusted signing identity signs digest"]
    S --> A["Trusted builder creates signed provenance"]
    A --> G["Independent verification gate"]
    G --> Q{"Signer + subject + source + builder + approval PASS?"}
    Q -- "No" --> BLOCK["Reject release, alert & retain evidence"]
    Q -- "Yes" --> M["Update GitOps manifest by digest"]
    M --> AD["Kubernetes admission verify"]
    AD --> POD["Pod scheduled with pinned digest"]
~~~

**Where checks run:** CI verifies evidence before updating GitOps; admission re-verifies when new Pods appear. Both are distinct control lines. Admission must never trust a label like **verified=true** attached by the workload or untrusted CI unless backed by cryptographic evidence and admission policy.

### 12.2. Separating Build, Sign, Verify, and Deploy Privileges

| Identity | Permitted | Must Not Be Permitted |
| --- | --- | --- |
| **Untrusted PR CI** | Build/test pull-request code in sandbox | Use release signing keys, push to production registry, edit admission trust roots |
| **Trusted release builder** | Build from protected commits, emit provenance per policy | Bypass review to edit protected source/approvals |
| **Release signer** | Sign exact digest after gates | Sign arbitrary third-party artifacts, read arbitrary secrets |
| **Registry publisher** | Push images and attestations to assigned repositories | Delete artifact history or alter retention unrestricted |
| **Verifier/admission** | Read registry/trust stores, verify, return decisions | Hold private signing keys or self-issue new trust roots |
| **Deployment controller** | Update target Deployment namespace/digest | Hold `cluster-admin`, edit security policies/TrustPolicy |
| **Security auditor** | Read decision logs, evidence, and policy versions | Alter signing keys and unilaterally override policies |

Permission **to sign** must be separated from permission **to evaluate signatures**. Any party able both to sign arbitrary artifacts and edit trust policies/admission can self-authorize anything.

### 12.3. Never Let PR Code Sign Releases

For CI triggered from untrusted forks/pull requests:

- Keep production secrets/KMS credentials off runners.
- Never grant keyless OIDC identities equivalent to protected release workflows.
- Never run unreviewed scripts in jobs holding signing or production deployment rights.
- Never let untrusted build jobs emit self-asserted provenance trusted downstream as coming from a trusted builder.
- Protect workflow definitions, branch rules, reviewer approvals, and provenance generators.
- Consider ephemeral runners, network egress limits, pinned dependencies/actions, and isolated builders.

A signature produced by a workflow crossing the wrong trust boundary may be cryptographically valid yet worthless under release policy.

## 13. Why Scanning or "Signed Image" Alone Is Insufficient for Authorization

### 13.1. Release Rights Must Bind Source and Approval

Suppose CI holds a trusted release signing identity, yet a developer mistakenly signs an image built from `feature/debug-shell`. A policy checking only the **key** will ALLOW the artifact because the signature matches; a policy checking **source commit, protected ref, and release approval** will DENY it for production.

Similarly, an image built from protected `main` might use an unpinned base image, fetch unverified dependencies, or embed tokens. Provenance may expose resolved dependencies, yet judging them right or wrong requires dedicated security policy.

### 13.2. Signed SBOM != Signed Provenance

A signed SBOM proves who issued the package list, yet does not replace builder/source evidence. An incomplete SBOM missing a dependency can still carry a valid signature. Production workflows need:

1. Verify the image signer identity.
2. Verify the SBOM and provenance signers/producers.
3. Ensure both subjects bind to the exact digest being deployed.
4. Apply scan, license, and dependency-source policies.
5. Record the policy decision for auditability.

### 13.3. Multiple Signatures and Multiple Attestations

A registry can hold signatures from release signers, dev signers, scanners, customers, and untrusted parties. A policy requiring **at least one valid signer** or **two independent approvals** must define explicit trust sets, counts/thresholds, and role semantics.

Never count signatures without checking keys/identities: an attacker can attach multiple signatures from one attacker-controlled key. Likewise, matching a `builder.id` string inside provenance JSON means nothing until the signer and trusted builder identity are verified.

## 14. Error States, Fail-Closed Behavior, and Controlled Exceptions

### 14.1. Decision Matrix

| Scenario | Desired Production Decision | Notes |
| --- | --- | --- |
| Image lacks digest | DENY or verified resolve/pin | Never allow mutable tags straight to runtime |
| Missing signature | DENY | Never pass merely because registry returned 404 |
| Invalid signature | DENY | Log reason code; never print tokens/private keys |
| Signer identity outside allowlist | DENY | Valid crypto alone is insufficient |
| Image signature present, required provenance missing | DENY | Both evidence types checked separately |
| Provenance signed, yet subject digest differs | DENY | Prevents reusing attestations across artifacts |
| Unapproved builder/source/commit | DENY | Blocks releases from wrong sources |
| Registry verifier timeout | DENY on assurance-critical paths, or use trust-policy-approved bundles/caches | Never auto-flip to allow-all |
| Tlog unavailable | Per verifier/trusted bundle policy; never drop verification without authorization | Requires offline/DR drills |
| Valid signature, valid attestation, full policy met | ALLOW | Still depends on runtime controls and app auth |
| Emergency exception | Only via break-glass with owner/scope/expiry/audit | Avoid broad, open-ended exceptions |

### 14.2. Separating Policy Rejections from Infrastructure Failures

**Not the same root cause:**

- **DENY_INVALID_SIGNATURE:** Evidence exists, yet cryptographic check failed.
- **DENY_UNTRUSTED_SIGNER:** Signature valid, yet signer is untrusted.
- **DENY_MISSING_PROVENANCE:** Required attestation absent.
- **DENY_SUBJECT_MISMATCH:** Signed attestation describes a different digest.
- **DENY_SOURCE_POLICY:** Builder/source/commit violates policy.
- **VERIFIER_UNAVAILABLE:** Inconclusive due to registry/tlog/KMS/network error.
- **POLICY_SCOPE_GAP:** Workload bypassed or was excluded from the gate.

These failures require distinct telemetry and runbooks. **Verifier unavailable** does not prove an artifact is malicious, yet in high-assurance environments, **unverifiable** artifacts should still not run unchecked.

### 14.3. Proper Break-Glass

A sound exception must include:

- Ticket/incident ID, owner, and appropriately empowered approver.
- Scoped to **namespace/workload + exact image digest**, never registry-wide wildcards.
- Short **expiresAt** with automatic revocation/expiry alerts.
- Logged creator, reason, policy version, artifact, logs, and compensating controls (network isolation, monitoring, tighter RBAC).
- Post-incident review and plan to re-sign/re-attest through the standard pipeline.

Never rely on a workload-editable label like **skip-verify=true**. If policy uses bypass labels/annotations, independent admission/RBAC must restrict who can set them.

## 15. Observability and Auditing the Evidence Chain

### 15.1. Fields to Record

| Audit Field | Operational Value |
| --- | --- |
| **namespace / workload / container** | Identifies checked target |
| **original image reference** | Distinguishes input tag/digest |
| **resolved manifest/index digest** | Identifies exact evaluated bytes |
| **signature verification result** | Signature PASS/FAIL and reason |
| **signer identity / key ID / OIDC issuer** | Audits signer identity |
| **attestation predicateType / subject digest** | Tracks provenance type and bound subject |
| **builder.id / buildType / source repo / commit** | Validates build policy compliance |
| **policy ID / version / rule / decision** | Tracks rule applicability over time |
| **registry/trust root/bundle reference** | Traces exact verification inputs |
| **admission request UID / timestamp** | Correlates API requests and events |
| **exception ticket / expiry** | Governs break-glass usage |

Never log raw private keys, bearer tokens, or full Secrets. If provenance reveals sensitive repo/branch names, enforce read access controls and retention policies.

### 15.2. Priority Alerts

- New image digest in production lacking required signature or provenance.
- Any **DENY_UNTRUSTED_SIGNER** or **DENY_SUBJECT_MISMATCH** on sensitive workloads.
- Sudden appearance of a new signer key, OIDC identity, or modified workflow without a change record.
- Admission policy switched from **Enforce** to audit/disabled outside schedule.
- Registry/KMS/tlog outage driving spikes in **VERIFIER_UNAVAILABLE**.
- Namespace receiving labels/annotations that opt it out of policy.
- Modifications to **ClusterRoleBindings** for admission controllers or webhook configurations.
- Runtime `imageID` diverging from the approved release digest.
- Self-asserted provenance with anomalous builder/source or signing events from PR workflows.
- Break-glass exception remaining active after its incident closed.

Calibrate against baselines and live topology to cut false positives: image mirrors, multi-arch OCI indexes, key rotations, and canary rollouts legitimately alter signatures/bundles.

## 16. Common Troubleshooting

| Symptom | Likely Cause | Safe Investigation |
| --- | --- | --- |
| **cosign verify** reports missing signature | Registry referrers/tag layout, signature not pushed, wrong digest | Verify registry subject and access; never disable verification |
| Signature found, signer untrusted | Wrong public key or OIDC identity/issuer | Compare trust store and certificate claims; never accept arbitrary signers |
| Keyless verification fails | Wrong OIDC issuer/identity or bundle/tlog/trust root | Check Cosign version, exact identity string, trust setup |
| Provenance not found | Builder never emitted it or mirror copy omitted attestations | Inspect pipeline, registry media types/referrers, mirror sync |
| Subject mismatch | Attestation belongs to another digest, index vs. manifest, or rebuild | Compare digests at each level; never edit JSON to "match" |
| Builder ID matches, yet release still DENIED | Source commit/ref or approval fails | Read policy and `buildType`-specific claims |
| Tag shifted after verification | Signed tag yet deployed mutable tag; TOCTOU | Pin manifest digest; inspect Pod `imageID` |
| Pod rejected despite valid image | Policy scope, missing attestation, trust root, registry auth, or other error | Read admission reason, step-by-step verify, and logs |
| Pod created with unsigned image | Policy unmatched, fail-open, missing engine, or webhook down | Inspect scope, `failurePolicy` (unrelated to CNI) |
| Error loading trust store | RBAC, KMS access, bootstrap/rotation | Audit trust distribution per change process |
| Artifact sig valid, attestation schema error | Predicate version/`buildType` parser mismatch | Upgrade/test parsers and schema migrations |
| Scanner PASS, yet policy DENY | Scans and provenance are separate requirements | Never skip provenance gate |
| Server dry-run differs from live apply | Webhook `sideEffects`, mutations, policy behavior | Check admission docs and negative test in test cluster |
| Multi-platform image digest confusion | Image index vs. per-platform manifest | Identify exact signed subject and runtime pull digest |
| Mirror loses signatures on copy | OCI referrers omitted or artifact converted | Verify registry copy tool and subject attachments |

### 16.1. Sequential Diagnostics

1. Record manifest image reference, registry, namespace, and timestamp.
2. Resolve the real digest from the registry; distinguish index vs. manifest.
3. Verify signature with **trusted key/identity** using a version-pinned verifier.
4. Verify attestation cryptography and predicate format.
5. Verify subject digest matches the real artifact.
6. Verify builder/source/ref/commit per exact `buildType` and release approval.
7. Verify admission scope/exclusions, effective PodSpec, and mutation order.
8. Verify registry auth/network/tlog/KMS and unavailability failure semantics.
9. Verify Pod `imageID` and rollout post-admission if allowed.
10. Fix only the **specific root cause**; never disable `verifyImages`, switch to fail-open, or allow wildcard signers to hide errors.

## 17. Runbook for Suspicious Signatures/Provenance

**Scenario:** An image is produced by a modified workflow after a CI account was compromised. The signature remains valid under a release-authorized signing identity, yet provenance points to a commit outside protected branches or an unapproved builder.

### 17.1. When an Artifact Is Suspect

1. **Isolate rollouts:** Halt deployments of the suspect digest; locate Deployments/Pods currently running it.
2. **Preserve evidence:** Capture digest, signature/bundle ID, attestation, audit events, CI workflow source, builder identity, signer, and policy version. Never log plaintext secrets/tokens.
3. **Compare claims:** Verify signature, trust root, certificate identity, subject digest, builder, repo/commit, and release approval.
4. **Identify compromised boundary:** Registry push credential, signing key, OIDC workflow, CI runner, builder, trust store, or admission RBAC.
5. **Cut signing/publishing paths:** Revoke exposed signing/release rights, rotate credentials, restrict registry publishing, and fix protected branches/workflows.
6. **Assess running workloads:** Check runtime detection, `imageID`, ServiceAccount/RBAC, Secrets, node access, and network traffic; never assume a signed image is harmless.
7. **Recover from trusted sources:** Rebuild with a trusted builder from a protected commit, producing a fresh digest, valid signature, and clean provenance; verify independently before rollout.
8. **Re-test admission:** Confirm negative tests (unsigned/untrusted/wrong-builder) all DENY and trusted releases ALLOW; restore enforce policies and remove unneeded exceptions.
9. **Postmortem:** Tighten CI/registry/KMS privileges, upgrade logging/alerts, and enforce provenance checks in both CI and admission.

### 17.2. When a Private Signing Key Leaks

A leaked key lets attackers forge valid signatures. You must:

- Disable/revoke/rotate the key per KMS/HSM and trust governance.
- Determine the exposure window and every digest signed during it.
- Evaluate **older signatures** already admitted: never blindly assume all prior signatures are bad or all are good; require provenance/release evidence and revocation rules.
- Update trust stores/verifiers/admission via change control with cache invalidation, confirming no service still trusts the old key past its grace window.
- Re-sign or rebuild supported artifacts via the new trusted process.
- Retain audit evidence distinguishing the incident from routine key rotation.

### 17.3. When an OIDC Workflow Is Hijacked

Do not merely rotate one secret: audit the source repo, branch protection, workflow YAML, OIDC trust configuration, runner permissions, identity provider, and pull-request triggers. Inspect signing identity strings in issued signatures, investigate build inputs/dependencies, and distrust compromised claims. Tighten policy to protected refs/approved workflows rather than accepting every identity from the same OIDC issuer.

### 17.4. When the Verification System Is Unavailable

Never reflexively flip cluster-wide admission from **Enforce** to **Audit**. Activate registry/trust-root/bundle/cache DR if allowed by policy, check service health, roll back the latest verifier change, and run restore tests. If break-glass is unavoidable, restrict it to an exact approved digest, short TTL, and isolated environment per organizational policy.

## 18. Signature + Provenance Policy Implementation Checklist

### Trust Model and Identity

- [ ] Every sensitive-environment workload defines allowed repositories and digest pinning.
- [ ] Distinguished tags, OCI manifest digests, image index digests, and runtime `imageID`s.
- [ ] Signer policy pins trusted key IDs or exact keyless **issuer + identity**.
- [ ] Trust roots/public keys distributed through channels isolated from untrusted pipelines.
- [ ] Signing, provenance generation, registry publishing, verification, and admission duties separated.
- [ ] Key rotation/revocation, KMS/CA trust roots, and auditing have owners and runbooks.

### Provenance and Quality

- [ ] Attestation signatures verified before trusting claims.
- [ ] **subject digest** matches deployed image, covering multi-platform where needed.
- [ ] **predicateType** and schema version verified properly; never mix SLSA v0.2/v1.
- [ ] **builder.id/buildType** on trust list with proof of a genuinely trusted builder.
- [ ] **source repo + commit + workflow/ref** match protected releases.
- [ ] External inputs/dependencies pinned and assessed per risk profile.
- [ ] Separate SBOM/scan/quality gates enforced; signatures never replace scans.
- [ ] Release approvals and rollback/revocation policies bound to digests/commits.

### Admission and Deployment

- [ ] CI verifies image signatures and provenance before writing manifests to GitOps.
- [ ] Admission re-verifies every in-scope Pod creation/update path.
- [ ] Inspected **containers/initContainers/ephemeralContainers** per controller/version.
- [ ] Policy match/exclude, `failurePolicy`/deny semantics, and mutation ordering tested.
- [ ] Registry mirror/referrers/copy behavior tested; lost attestations not tolerated.
- [ ] Negative tests (unsigned, untrusted signer, wrong digest, wrong builder/source) all DENY.
- [ ] Positive test with valid release digest ALLOWS and runs exact `imageID`.
- [ ] Local digest regex linting never mistaken for cryptographic verification.
- [ ] Exceptions require ticket, owner, expiry, and namespace/digest scope.

### Monitoring and Operations

- [ ] Audit logs record digest, signer identity, provenance, policy version, and decision reason.
- [ ] Alerts exist for trust policy edits, new signers, disabled admission, and verifier unavailability.
- [ ] Dashboards track allow/deny by namespace, builder, repo, and time.
- [ ] Runbooks exist for signer key compromise, CI compromise, and registry/tlog/KMS outages.
- [ ] Periodic reviews cover build workflows, protected branches, keyless OIDC issuers, and trust roots.
- [ ] Verifier/registry recovery tested and signed artifacts re-checked after node/cluster replacement.
- [ ] Untrusted CI never holds permission to edit admission/webhooks/RBAC.

## 19. Case Study Exercise and Evaluation Rubric

**Context:** The payments team deploys **payments-api** to Kubernetes. The image is pushed to **registry.example.test/payments/api:v5**, scanned for CVEs, and outputs an SBOM. CI holds keyless OIDC signing, yet any workflow in the organization can assume that identity; admission currently checks only that images live in the private registry. An unsigned JSON provenance file claims **builder.id=trusted** without a subject digest. A feature branch can edit production Deployments and runs jobs holding a registry token able to push the same tag.

**Exercises:**

1. Identify at least **five** weak trust boundaries and their concrete risks.
2. Design a flow from protected commit → trusted builder → image manifest digest → signature → signed provenance → release approval → GitOps/admission.
3. Write a keyless identity policy permitting **only the exact repository/workflow/ref**; explain why a wildcard issuer is insufficient.
4. Explain how to verify **subject.digest.sha256**, **predicateType**, builder ID, source repo/commit, and provenance signature.
5. Explain why unsigned provenance JSON can be forged even when **builder.id** matches the expected value.
6. Build a CI role matrix for PR builds, release signers, registry publishers, verifiers, GitOps deployers, and admission policy admins.
7. Design tests: tag-only image, unsigned image, unknown signer, wrong provenance digest, missing provenance, wrong builder, valid release.
8. Compare CI gates and admission; explain how to inspect `imageID` after Pod rollouts, controllers, and init containers.
9. Design a break-glass mechanism when the verifier is offline without opening policy for the whole namespace.
10. Write a runbook when signing identities/registry credentials are compromised and you must revert to an approved digest.

### Grading Rubric

| Criterion | Evidence |
| --- | --- |
| Artifact identity | Deployment pins **@sha256**, independent of mutable tags |
| Cryptographic trust | Exact signer key/issuer/identity; signature verification PASSES |
| Provenance | Signed attestation with matching subject digest and verified builder/source |
| Build process | Protected commits and trusted workflows/builders proven |
| Policy enforcement | CI + admission + runtime `imageID` reconcilable |
| Least privilege | Build/sign/publish/verify/deploy/trust-admin duties separated |
| Negative tests | Unsigned and wrong signer/digest/builder/commit are DENIED |
| Operations | Auditing, alerts, key rotation, exception expiry, and IR runbook |

### Self-Check Questions

1. Why is tag **v1.0.0** insufficient as a trusted image identifier?
2. Must an image index digest and per-architecture manifest digests match?
3. Does a valid signature prove an image contains no vulnerabilities or malware?
4. Why must a verifier trust a separate public key/CA instead of fetching it arbitrarily from the artifact source?
5. With keyless signing, why must both **OIDC issuer** and **certificate identity** be tightly bound?
6. What role does Rekor inclusion play, and what does it **not** prove?
7. What are the differences among **SBOM**, **scan report**, **provenance**, and **signature**?
8. Why verify the attestation signature before inspecting **builder.id**?
9. Which artifact must **subject digest** inside an in-toto Statement match?
10. How do **buildType** and **predicateType** differ?
11. Why is provenance JSON self-asserting a trusted builder untrustworthy?
12. If an image signature is valid yet the source commit is on the wrong branch/unapproved, what should policy do?
13. Why is matching **@sha256:** via regex in a Kubernetes manifest not signature verification?
14. Why is a workload-settable **skip-verify** allow label a dangerous bypass?
15. Can a registry mirror lose signatures/attestations even when all layers remain intact?
16. When a signer key leaks, can you simply trust every artifact dated before the revocation date?
17. What happens when admission `failurePolicy` allows bypassing when the verifier is down?
18. Why check init/ephemeral containers and runtime `imageID` beyond the Deployment image?
19. Why must untrusted PR CI tests never hold production signing identities?
20. If a release is signed yet the builder was compromised, which controls beyond signatures are needed?

## 20. References and Key Takeaways

**Verify technical documentation against the exact tool/platform version deployed:**

- Sigstore/Cosign — Signing and verification: https://docs.sigstore.dev/cosign/signing/overview/
- Sigstore/Cosign — Verify signatures: https://docs.sigstore.dev/cosign/verifying/verify/
- Sigstore — Trust, Fulcio and Rekor: https://docs.sigstore.dev/
- SLSA — Provenance schema v1.0: https://slsa.dev/spec/v1.0/provenance
- in-toto — Attestation framework and Statement: https://in-toto.io/
- OCI Image Specification: https://github.com/opencontainers/image-spec
- OCI Distribution Specification and referrers: https://github.com/opencontainers/distribution-spec
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Dynamic Admission Control: https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/
- Kyverno — Verify Images: https://kyverno.io/docs/policy-types/cluster-policy/verify-images/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/

**Key Points to Remember:**

- **Digests identify bytes, signatures verify signers, provenance describes build paths; trust policies combine all three to authorize releases.**
- **Signatures must come from trusted identities/keys bound to the exact digest**, not just any signature sitting in the registry.
- **Provenance must carry a valid signature/attestation and matching subject digest** before inspecting builder, repository, commit, and workflow against the actual schema.
- **Keyless never means trust-root-free**, and Rekor does not replace source reviews, build isolation, or vulnerability scanning.
- **CI gates + admission enforcement + runtime `imageID` audits** are complementary layers; regex digest checks are linters, not cryptographic verification.
- **When evidence is missing or verifiers are inconclusive, never fail open automatically**; emergency exceptions need owners, digests, tickets, expirations, and audits.
- **Signed artifacts still require runtime protection**, RBAC, Secrets hygiene, volume restrictions, NetworkPolicy, Pod Security, runtime monitoring, and IR.
