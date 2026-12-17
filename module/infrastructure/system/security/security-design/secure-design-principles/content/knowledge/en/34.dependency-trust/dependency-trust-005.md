# Verifying Artifacts and Provenance

> **Chapter:** Dependency trust  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Context:** Applying least privilege, secure defaults, defense in depth, fail-secure error handling, identifying trust boundaries, and reducing attack surface in software supply chain design.

## 1. Purpose of Verifying Artifacts and Provenance

A system may deploy reviewed source code yet still run substituted software, because what gets deployed is usually an **artifact** produced after a build process: an OCI image, binary executable, library package, mobile app, firmware, Helm chart, configuration file, or installer. Between the source commit and the final artifact lie numerous steps dependent on runners, build tools, dependencies, caches, registries, storage repositories, and entities with publishing privileges.

**Artifact verification** confirms that the artifact actually used possesses the expected content identity and valid authenticity evidence. **Provenance verification** checks verifiable information about the **origin and creation process of an artifact** and evaluates it against organizational trust rules.

After this lesson, learners should be able to:

1. Distinguish hashes/digests, digital signatures, attestations, provenance, SBOMs, and an artifact's security posture.
2. Identify trust boundaries between source code, CI, signing services, registries, and deployment environments.
3. Author artifact acceptance policies based on **content, builder identity, source, workflow, and evidence** rather than filenames or tags.
4. Implement verification steps prior to release and prior to execution; fail securely when evidence falls short.
5. Design key rotation, revocation, incident response, exception handling, and observability without creating permanent bypasses.

One point to remember: **a valid signature does not mean software is secure**, and **valid provenance does not prove all dependencies are harmless**. Each form of evidence answers a different set of questions.

## 2. Core Terminology and the Value of Each Evidence Type

| Concept | Question Answered | Does Not By Itself Prove |
|---|---|---|
| **Artifact** | Which bytes will be downloaded, installed, or run? | Who created it or whether it is permitted to run |
| **Digest/hash** (e.g., SHA-256) | Are both parties referring to the exact same byte sequence? | Author identity or legitimacy of the source |
| **Digital signature** | Did a specific key sign the identified data? | Key holder is trustworthy or authorized to release |
| **Certificate/identity assertion** | Which identity is bound to the key per a certificate issuer? | That identity holds release rights for this artifact |
| **Attestation** | A party makes a structured claim about an object | Claim is true if the attestor is untrusted |
| **Build provenance** | Who or which system built it, using what sources and workflow? | Artifact lacks security flaws or malicious code |
| **SBOM** | Which components/dependencies are declared inside the software? | Components are vulnerability-free or SBOM is complete |
| **Security scan** | What did tooling detect within scan scope? | Absence of unknown or missed vulnerabilities |
| **Policy decision** | Do the artifact and evidence satisfy organizational rules? | Sufficient protection if policy is lax or verifier is compromised |

For example, a digest `sha256:abc...` is a content-based address, not a version name. A tag like `payments:stable` can point to a different image after a push or manifest update; an OCI manifest digest identifies the exact contents of a specific manifest.

**Provenance** differs from an **SBOM**. Provenance focuses on the *artifact creation process* and inputs declared by the builder; an SBOM focuses on *components contained inside the software*. Both may be signed and bound to the same artifact digest, yet neither should replace the other.

## 3. Supply Chain and Compromise Points

A deployment pipeline typically flows through:

```mermaid
flowchart LR
  D["Developer / code review"] --> S["Repository / commit"]
  S --> B["CI builder"]
  T["Toolchain + dependencies"] --> B
  B --> A["Artifact + digest"]
  B --> P["Provenance attestation"]
  K["Signing identity / trust service"] --> P
  A --> R["Registry / storage"]
  P --> R
  R --> V["Independent verifier / policy gate"]
  O["Trust roots + release policy"] --> V
  V -->|ALLOW| E["Production deployment"]
  V -->|DENY| X["Quarantine / review"]
```

Several points require distinct defenses:

- **Repository:** Are release branches protected? Who can alter workflows, dependency manifests, tags, or submodules?
- **CI runner:** Are untrusted runners used? Can unreviewed pull requests influence jobs? Could caches be poisoned?
- **Builder:** Can it sign arbitrary artifacts? Is provenance data captured from the real build execution?
- **Signer:** Could signing keys or OIDC identities be used by jobs outside the allowlist?
- **Registry:** Can tags be mutated? Can already-published builds be overwritten in the registry?
- **Verifier:** Does it check the exact artifact digest **being deployed** and release policy, or only an unrelated metadata file?
- **Runtime:** Is the image verified in CI actually the same image pulled and run by the target node?

An attacker need not alter source code if they can swap artifacts in the registry, control signing keys, modify build workflows, or exploit bypassed verifiers.

## 4. Establishing Trust Boundaries and Threat Model

Before accepting artifacts, the team must document:

- **Assets:** source code, builds, signing keys, CI identities, provenance metadata, released artifacts, policies, and decision logs.
- **Actors:** developers, reviewers, CI bots, registry admins, signing services, deploy controllers, dependency publishers, external attackers, and compromised insiders.
- **Entry points:** pull requests, dependency downloads, runner images, CI actions/plugins, secret stores, artifact uploads, webhooks, registry tags, caches, and deploy APIs.
- **Impacts:** unintended code execution, production compromise, substituted dependencies, secret leakage, broken updates, and denial of service.
- **Assumptions:** who can generate and sign evidence; which events cannot be independently verified; how trust roots are governed.

| Boundary | Dangerous Assumption | Design Control |
|---|---|---|
| Source → build | Any commit tagged as release was built properly | Bind artifact digest to revision and build info; protect branches and workflows |
| Build → provenance | Job-submitted metadata is always truthful | Use a builder with clear trust boundaries; bind attestation to real runs; limit self-reported job claims |
| Signer → consumer | Anyone with a signature is allowed to release | Verify identity and **release authority** per repo/branch/workflow/tenant |
| Registry → deploy | Tags/versions cannot change | Deploy via immutable digest; verify prior to and at point of use |
| Policy → verifier | Active rules are always approved rules | Govern policy changes with reviews, versions, tests, and decision logs |
| Verifier → runtime | CI verified it, so every node pulls the right artifact | Admission control or equivalent at deployment; control image pulls and caches |
| Attestation → evaluator | Having provenance equals a secure build | Assess builder quality, dependencies, isolation, completeness, and supplementary evidence |

**Least privilege:** a job building test dependencies must not carry the identity or key used to sign production releases. Secondary repos must likewise be barred from releasing under the main workflow's identity.

## 5. Layers of Evidence: Integrity, Identity, Authority, Process

Evaluation should separate independent layers:

1. **Content integrity:** compute digest from received bytes and match expected digest.
2. **Evidence authenticity:** verify signatures/attestations using approved algorithms and trusted roots.
3. **Signer identity:** identify the signing key, certificate, issuer, workflow, or service principal.
4. **Release authority:** **is** that identity authorized to release artifacts for this product, environment, and version?
5. **Build binding:** attestation references the exact digest in use, expected source revision, builder, and workflow.
6. **Security policy:** dependencies, source review, build environment, vulnerabilities, licenses, expiration, and revocation status satisfy requirements.
7. **Enforcement point:** verification results bind to the exact artifact loaded/executed by the target environment.

A signature may be cryptographically valid yet rejected at step 4 because it came from an experimental branch workflow. An attestation may match the digest yet lack source revision info, requiring rejection under policies mandating origin details.

### Hashes Do Not Replace Signatures

If someone can replace both an artifact and an adjacent `checksums.txt`, the hash still matches. Hashes detect alterations relative to a **trusted expected digest**, not who published it.

### Signatures Do Not Grant Authority

An attacker can sign malware with their own key. Checking `signature_valid=true` provides security value only when paired with a trust policy and permitted identities.

### Attestations Do Not Guarantee Honesty

If a runner is compromised, an attacker can build a malicious artifact alongside provenance claiming a legitimate commit. Evaluate attestation trust origins, builder architecture, isolation, and producer privileges. Provenance is **evidence for decision-making**, not a silver bullet replacing the full threat model.

## 6. Identifying Artifacts Precisely by Digest

### Pinning by Content

Instead of deploying solely by mutable tag:

```yaml
# Insufficient as deployment identity:
image: registry.example.org/billing/api:stable

# Illustrative immutable digest pinning:
image: registry.example.org/billing/api@sha256:<64-hex-character-digest>
```

In this document, `<64-hex-character-digest>` is a placeholder to replace with a real digest. Never use placeholders in releases. For multi-architecture images, a digest may point to an image index/manifest list; understand per-platform manifests and match the exact object consumed by the verifier/cluster.

### Tags vs. Digests

- A tag is a **mutable reference** subject to registry policy; never treat it as immutable proof.
- A digest binds to the bytes of a specific manifest or blob. Specify **which object** was hashed.
- An artifact may be repackaged, recompressed, or have its manifest changed when transferred across registries. Changing bytes changes the digest; maintain transformation evidence or re-verify.
- Strong digests only matter when computed from real bytes and compared against an **expected value from a trusted source**, not against a digest reported by the same untrusted endpoint.

If CI verifies `image@sha256:A` while CD deploys `image:latest`, CI verification no longer binds the running artifact.

### Do Not Apply the Same Digest Across Representations

A `.tar.gz` source archive and its extracted file tree do not share a digest. An OCI image manifest digest differs from individual layer digests; an SBOM/attestation also has its own digest. Policies must clarify that `subject digest` is the digest of the **accepted artifact**, not an accompanying file.

## 7. Digital Signatures and Trust Models

Two common deployment models exist:

- **Managed long-lived signing keys:** keys protected in HSM/KMS/secret managers with usage privileges separated from artifact publishing rights; verifiers maintain trusted keys or CAs and check expiration and revocation.
- **Short-lived identity-based signing (keyless):** build workflows authenticate via identities such as OIDC; short-lived certificates bind ephemeral public keys to the identity. Consumers verify issuer, identity, trust root, timestamp, and supporting evidence per the chosen signing model.

Popular ecosystem tools like **Sigstore/Cosign** can sign and verify OCI artifacts. Formats such as **in-toto attestations**, **DSSE envelopes**, and **SLSA provenance** supply structure, conventions, and metadata for verification. Tool choice depends on the system, while identity and artifact-binding principles remain consistent.

### Signer Identification Policy

A strict policy may specify:

| Component | Illustrative Policy |
|---|---|
| Artifact | `registry.example.org/billing/api@sha256:...` |
| Source repository | `https://github.com/example-org/billing-service` |
| Source revision | Specific approved commit, not an arbitrary branch |
| Release signing workflow | `.github/workflows/release.yml` from the canonical repo |
| Allowed refs | `refs/heads/main` or policy-protected release tags |
| OIDC issuer | Exact approved issuer |
| Builder identity | CI/builder identity permitted to execute releases |
| Environment | `production`, governed by policy and approvals |
| Trust root | Managed list of CAs/public keys with controlled rotation |

**Avoid overly broad wildcards** such as accepting any certificate identity containing the organization name. For OIDC identities, inspect exact claim fields and provider mapping semantics; a workflow of the same name in a fork must never be treated as equivalent to the protected main repository workflow.

### Illustrative Command to Verify a Signed Image

A Cosign keyless example (check specific flags and bundle handling against your installed tool version):

```bash
cosign verify \
  --certificate-identity='https://github.com/example-org/billing-service/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com' \
  'registry.example.org/billing/api@sha256:<actual-digest>'
```

This is an illustrative **signature and signer-identity verification step**; deployment pipelines must still validate provenance, source revision, builder, and release policies. Do not treat exit code 0 as complete production approval.

If using bundles for offline verification or long-term evidence retention, retain trust roots, required certificate/signature validation data, timestamp evidence, and matching evaluation policies. Verifying signing time for short-lived certificates relies on the evidence model and trust root, not simply comparing wall-clock time against certificate expiration.

## 8. Provenance: Must Bind to the Exact Artifact and Real Build

**Build provenance** is an attestation describing origin and build creation. For SLSA provenance, teams typically inspect these information groups (exact field names depend on predicate version):

- **Subject:** which artifact the attestation describes, typically identified by digest.
- **Builder:** the system, service, or builder identity responsible for the build data.
- **Build definition / build type:** process type, inputs, and parameters used.
- **Resolved dependencies/materials:** source commit, dependencies, or inputs resolved at build time.
- **Run details:** execution info, run identifiers, and data used to verify release origin.

Illustrative **structural example**, not a validly signed attestation:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.org/billing/api",
      "digest": {
        "sha256": "REPLACE_WITH_ACTUAL_MANIFEST_DIGEST"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.org/buildtypes/isolated-oci/v1",
      "externalParameters": {
        "repository": "https://github.com/example-org/billing-service",
        "revision": "REPLACE_WITH_PINNED_COMMIT"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/example-org/billing-service@REPLACE_WITH_PINNED_COMMIT",
          "digest": {
            "gitCommit": "REPLACE_WITH_PINNED_COMMIT"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.org/builders/release-v1"
      }
    }
  }
}
```

The `REPLACE_WITH_...` strings are placeholders for learning structure, not usable digests/commits. This JSON **lacks signature evidence**, so it must not be accepted merely because fields are populated.

### Verifying Provenance in Order

1. Verify the envelope/signature or attestation bundle using configured trusted roots.
2. Check the provenance signer/creator identity, predicate type, and allowed format version.
3. Verify `subject.digest` matches the actual artifact digest. Multiple subjects may exist; match the specific subject being deployed.
4. Compare builder identity against the organization's evaluated builder allowlist.
5. Verify source repository, revision, workflow path, build parameters, and environment match expectations.
6. Check pinned and explainable dependencies/materials; flag missing fields or unverifiable data.
7. Check additional constraints: branch protection, reviews, build region, runner isolation, SLSA policy, expiration, and revocation status.
8. Produce an **ALLOW/DENY** decision with rationale, bound to artifact digest and policy version.

A provenance document may declare the source commit while omitting base images, package locks, or previously built artifacts. If your threat model requires **all inputs recorded**, select builders and predicates meeting that bar; never assume any attestation is automatically complete.

### SLSA and Assurance Levels

SLSA frames how to reason about build properties and supply-chain provenance. Never claim "SLSA compliance" merely because a JSON file exists or CI self-signs metadata. Assurance relies on build platform properties, isolation, tamper resistance, and provenance trustworthiness, evaluated against the applicable framework version.

## 9. Coupling Provenance with Authorization Policy

Cryptographic verification and release approval should be separate operations. A verifier may cryptographically validate an attestation while policy rejects it because build metadata violates organizational rules.

Illustrative policy example:

```yaml
policyId: billing-prod-artifacts-v1
subject:
  registry: registry.example.org
  repository: billing/api
  requireImmutableDigest: true
signature:
  requireVerifiedSignature: true
  allowedIdentity:
    issuer: https://token.actions.githubusercontent.com
    repository: example-org/billing-service
    workflow: .github/workflows/release.yml
    ref: refs/heads/main
provenance:
  requiredPredicate: https://slsa.dev/provenance/v1
  allowedBuilderIds:
    - https://ci.example.org/builders/release-v1
  requireSubjectDigestMatch: true
  requirePinnedSourceRevision: true
release:
  requireApprovedCommit: true
  requireNoOutstandingRevocation: true
failure:
  decision: DENY
```

This is an **illustrative policy syntax**, not a config file directly loadable into a specific engine. Real systems must map verified attributes into policy properties covering tenant, environment, and approved branches/revisions.

### Deployment Gate Pseudocode

```text
function admit(candidate, deployment, trustedRoots, releasePolicy):
    resolved = resolveToImmutableArtifact(candidate)
    bytesOrManifest = fetchArtifact(resolved.digest)
    if sha256(bytesOrManifest) != resolved.expectedDigest:
        return DENY("DIGEST_MISMATCH")

    verifiedSignature = cryptoVerifySignatureAndIdentity(
        artifactDigest = resolved.expectedDigest,
        trustedRoots = trustedRoots,
        allowedAlgorithms = releasePolicy.algorithms
    )
    if not verifiedSignature.valid:
        return DENY("UNTRUSTED_SIGNATURE")

    provenance = cryptoVerifyAndParseAttestation(
        expectedSubject = resolved.expectedDigest,
        trustedRoots = trustedRoots
    )
    if not provenance.valid:
        return DENY("UNTRUSTED_PROVENANCE")

    if not policyAllows(
        verifiedSignature.identity,
        provenance.builder,
        provenance.sourceRevision,
        provenance.materials,
        deployment.environment,
        releasePolicy
    ):
        return DENY("RELEASE_POLICY_FAILED")

    if revoked(resolved.digest, verifiedSignature.identity, provenance):
        return DENY("REVOKED")

    return ALLOW_WITH_PINNED_DIGEST(resolved.expectedDigest)
```

This example highlights evaluation order. Functions like `cryptoVerify...` must use vetted libraries/tools—never roll custom signature algorithms. In practice, digest checks must cover the **exact signed byte object**, and resolving digests, fetching content, and passing decisions to runtime must prevent swapping the object between check and use (**TOCTOU**).

### Why Decisions Should Pin to Digests

Suppose policy approves `api@sha256:A`. If the deploy API receives the string `api:latest`, another party could repoint the tag to digest `B` after `A` was checked. Store and pass the **approved digest**, and re-verify at deployment time whenever the environment could swap artifacts.

## 10. Separating Evidence Producers from Decision Makers

A trustworthy design clearly separates at least four roles:

| Role | Granted Privileges | Boundaries to Maintain |
|---|---|---|
| Build job | Read authorized source, produce artifacts in build environment | Cannot modify production admission policy |
| Attestation/signing service | Sign evidence for artifacts bound to real build identities | Cannot grant release signing rights to out-of-scope jobs |
| Registry | Store and serve artifacts/attestations | Cannot decide which artifacts run in production |
| Verification/admission service | Verify evidence and policy; issue deployment decisions | Cannot publish artifacts or edit trust roots without review |

If a build job can self-declare any repo/ref and sign itself, provenance becomes a self-attestation from an overly privileged component. Derive identities from controlled CI/builder platforms bound to challenge/run eligibility; prevent untrusted pull-request parameters from dictating release identities.

**Do not offload verification responsibilities to the registry.** Even with strong registry access controls, deployments must validate artifacts against policy. Registries or mirrors may be misconfigured or shared across projects with varying trust levels.

## 11. Layered Dependency Controls

The chapter title *Dependency trust* reminds us that our artifacts are routinely built from other people's artifacts.

### Dependency Layers

- **Source dependencies:** source libraries, package locks, Git submodules, vendored directories.
- **Build dependencies:** compilers, linkers, plugins, CI actions, runner images, network-downloaded scripts.
- **Runtime dependencies:** base images, dynamic libraries, sidecars, remote services, co-located agents.
- **Deployment dependencies:** Helm charts, Terraform modules, operators, admission webhooks.
- **Trust dependencies:** CAs, signing services, IdPs, transparency logs, registries, and trust-root updates.

At each layer, ask:

1. Are dependencies **pinned by version and content**?
2. Do publishers hold trusted identities and evidence per policy?
3. Could artifacts be altered via mirrors, repackaging, or proxies?
4. Where do dependency contents enter the build, and is anything dynamically downloaded at runtime?
5. When a dependency is revoked or found malicious, can the system identify all affected artifacts?

Good provenance traces build inputs; SBOMs reconcile components. Combining both aids vulnerability triage and dependency incident response.

### Do Not Let Unpinned Dependencies Invalidate Provenance

A build running `curl https://example.org/install.sh | sh` without content pinning can produce varying outputs even for the same source revision. Even if provenance records the exact app commit, the remote shell script remains an uncontrolled trusted input.

Remedies include digest pinning, verified internal mirrors, recording resolved dependency metadata, restricting runner network access, and enforcing build policies. Organizations must specify mandatory fields based on risk.

## 12. Standard Flow from Build to Production

### Step 1 — Protect Source and Workflows

- Protect release branches/tags; require reviews for build workflow and signing policy edits.
- Pin versions or digests of CI tools, actions, and runner images per platform capabilities.
- Restrict secrets and OIDC tokens to jobs that genuinely need them; untrusted PR builds must never sign production releases.
- Define which sources, workflows, refs, and builders are permitted to release.

### Step 2 — Build in a Controlled Environment

- Build from a specifically selected commit; record source revision.
- Use pinned dependencies and appropriate toolchains.
- Constrain runner privileges; avoid sharing sensitive workspaces/caches across trust domains.
- Record build invocations/resolved dependencies as supported by the builder.
- Collect the final artifact and compute the digest from the exact publishable object.

### Step 3 — Emit Evidence

- Generate a provenance attestation bound to the exact **subject digest**.
- Sign artifacts/evidence using the chosen trust system and authorized permissions.
- Store attestations and verification material; never embed private keys, OIDC tokens, or runtime secrets in metadata.
- Where SBOMs and scan reports exist, bind them to the same artifact digest or record signed relationships.

### Step 4 — Verify at the Release Gate

- Validate signatures and signer identities against trust roots controlled by security/policy governance.
- Verify provenance, subject, builder, source revision, and mandatory attributes.
- Perform additional checks for reviews, approvals, test outcomes, dependency policies, and scans as appropriate.
- Log decisions, reasons, policy versions, and digests without logging secrets.

### Step 5 — Verify at Deployment

- Deployment manifests specify approved image/artifact digests.
- Admission controllers or equivalent gates re-verify the same digest and environment policy.
- Prevent operations accounts from bypassing admission via unmonitored workload edits.
- Periodically audit running artifacts and revocation lists, especially on new incident notices.

### Step 6 — Operations and Revocation

- Manage lifecycles of trust roots and signing identities.
- Provide mechanisms to mark digests, signers, keys, builders, or releases as revoked as required.
- Monitor rejected artifacts, policy modifications, and exception requests.
- Retain evidence for appropriate windows to support auditing, investigation, and re-verification after signing-system changes.

## 13. Failure Cases and Fail-Secure Behavior

| Scenario | Default Action | Rationale |
|---|---|---|
| Downloaded artifact digest differs from approved digest | **DENY**, quarantine artifact | Content modification or wrong object |
| Valid signature, yet signer outside allowlist | **DENY** | Cryptographic validity does not equal authority |
| Attestation binds to a different digest | **DENY** | Provenance does not attest to the artifact under review |
| Provenance lacks mandatory builder/source fields | **DENY** or require formal exception approval | Insufficient policy evidence |
| Signature bundle lacks evidence required by verification mode | **DENY** in strict verification flows | Never guess trust when data is missing |
| Registry returns a new tag after verification | Deploy approved digest; re-verify at deploy | Prevent TOCTOU |
| Verifier fails to parse new format | Halt rollout; upgrade verifier with testing | Do not silently toggle signature bypass |
| Transparency service or CA temporarily unreachable | Apply pre-defined offline/cached-evidence policy or halt | Prevent infrastructure outages from creating bypasses |
| Builder or signer suspected compromised | Freeze appropriate trust, revoke, and investigate | Subsequent signatures may be untrustworthy |
| Emergency deploy during production outage | Use pre-approved, bounded, monitored break-glass process | Avoid opening permanent verification-exempt paths |

**Fail securely** does not mean shutting down all running workloads whenever a verification service hiccups. Distinguish **continuing to run already-approved artifacts** from **admitting unverified new artifacts**. Policies must define cache TTLs, offline evidence, revocation status, and environment risk tiers.

## 14. Governing Trust Roots, Time, and Revocation

Trust roots are the starting point of verification trust: CAs, public keys, or key-update metadata. If a trust root is forged or configured too broadly, all downstream checks can lose value.

### Governance Principles

1. Assign owners, approval workflows, and auditing for adding, rotating, or revoking trust roots.
2. Scope trust roots by **product, organization, and environment**; never trust every key in a registry by default.
3. Separate signing authority from policy/trust-root administration.
4. Periodically drill key rotation, CI issuer changes, workflow updates, and key-loss scenarios.
5. For long-lived verification, retain bundles and timestamp evidence required by the chosen signing model.
6. Maintain policies to detect and handle expired certificates, revoked keys, banned digests, and untrusted builders.
7. Secure the trust-root update distribution path itself; that distribution channel is also a security dependency.

### Timing Issues

An expired short-lived certificate **does not automatically** prove a signature was created while valid, nor does it automatically prove the signature invalid retroactively. Conclusions depend on trusted timestamp evidence, certificate policy, revocation status, and verification model. Never rely on unauthenticated self-reported timestamps inside artifacts.

### How Far Does Revocation Reach?

Revoking a signing key, artifact digest, or builder identity does not delete already-running workloads. Maintain processes to locate active deployments, alert owners, contain, and replace versions when necessary; revocation lists must reach and be enforced by verifiers. Convergence latency depends on caches and architecture and must be measured and tested.

## 15. Mirrors, Caches, Multi-Architecture, and Edge Cases

### Artifacts Copied Between Registries

Two safe approaches exist depending on artifact form:

- If signed object bytes and structure **remain unchanged**, verify digests and signatures still bind to the same content; determine how the registry stores attestations.
- If transformations occur—manifest rewrites, recompression, metadata edits, or rebuilds—digests may change. Verify origin, transformation, republishing workflow, and fresh evidence rather than slapping old signatures onto new artifacts.

### Multi-Architecture OCI Images

One tag can point to an image index containing distinct manifests for `linux/amd64` and `linux/arm64`. Policies must clarify whether they verify the index digest or each corresponding image manifest, and which platform runtime actually pulls. Never assume signing one layer covers the entire image index.

### Verifier Caches

If `ALLOW` decisions are cached, cache keys must at minimum bind artifact digest, policy version, and relevant trust/deployment context. Caches need expiration or invalidation rules on revocations, trust-root changes, policy edits, or incidents. Never reuse a `dev` approval in `prod` solely because digests match.

### Offline Verification

Air-gapped environments can rely on pre-distributed signature bundles, certificate chains, trust roots, and timestamp metadata. Offline does not mean skipping verification: validate evidence currency and rules for updating revocation lists and trust roots when connectivity is absent.

### Build Reproducibility

Reproducible builds are an additional control: an independent party rebuilds an equivalent artifact from identical inputs and compares digests per convention. This helps detect tampered build pipelines yet does not replace signatures, provenance, or source/dependency evaluations. Not every product easily achieves reproducible builds due to timestamps, metadata, toolchains, or nondeterminism.

## 16. Logging, Metrics, and Compliance Checks

### What to Log

- Verified artifact digest and object type.
- **Verified** signing identity, issuer, or key ID—never secrets.
- Attestation predicate, builder identity, source revision, and required provenance IDs.
- Policy outcome `ALLOW`/`DENY`, reason code, policy version, timestamp, and environment.
- Deployment ID, node/cluster where needed for traceability, and authorized audit reference IDs.
- Trust-root changes, policy updates, signer revocations, and exception requests.

Never log private keys, OIDC tokens, registry credentials, full authorization headers, CI secrets, API keys, or data usable to re-sign artifacts. Audit events must enforce integrity and appropriate access controls.

### Operational Metrics

| Metric | Meaning |
|---|---|
| Percentage of published artifacts with valid provenance | Coverage of evidence generation and storage |
| Percentage of deployments using pinned digests | Risk of deploying wrong artifact via mutable tags |
| Rejection counts by reason | Tracks signing errors, wrong identities, missing provenance, policy mismatches |
| Verification latency and trust-service errors | Predicts deployment impact of verification gates |
| Overdue or unowned exceptions | Detects temporary bypasses turning permanent |
| Time to detect and revoke compromised digests/signers | Incident response capability |
| Drift between approved and running artifacts | Detects runtime drift |
| Out-of-process policy/trust-root changes | Alerts on governance control abuse |

Metrics matter only when reflecting actual deployment paths. A dashboard showing "100% valid signatures" can mask a policy accepting any signer or failing to check running workloads.

## 17. Deliberate Testing

### Minimum Test Suite

| Case | Test Data | Expected Result |
|---|---|---|
| Valid artifact | Correct digest, trusted signature, policy-compliant provenance | ALLOW |
| Modified byte | Single byte differs from accepted digest | DENY |
| Cross-project signer | Valid signature but identity outside policy | DENY |
| Right signer, wrong workflow | Test workflow or fork signs artifact | DENY |
| Subject mismatch | Valid attestation for digest B, deploying digest A | DENY |
| Wrong revision | Provenance points to unapproved commit | DENY |
| Missing metadata | Provenance lacks mandatory builder/source fields | DENY |
| Revoked | Key, digest, or builder marked untrusted | DENY within policy window |
| Tag repointed | Tag points to new digest between verify and deploy | Unapproved digest not deployed |
| Verification dependency failure | Unable to fetch trust root/attestation | Halt new artifact intake or apply approved offline fallback |
| Cross-environment cache | `ALLOW` decision from test reused in production | DENY or re-verify |
| Multi-arch | Index valid, yet executed platform fails policy | DENY |

### Adversarial Testing

- Alter `checksums.txt` alongside the artifact to demonstrate hashes without trust roots are insufficient.
- Sign malware with another key so mathematical signature passes; verify system rejects due to lack of authority.
- Repoint a registry tag after CI approval to catch deployment flows still pulling by tag.
- Attach an attestation from another artifact sharing the current artifact's name; verify `subject digest` matching rather than name-only matching.
- Have a fork workflow or untrusted PR job carry a release-like OIDC identity; verify scope binding blocks it.
- Attempt to edit policy to skip verification using build-job credentials; verify privilege separation.
- Inject network failures, delete bundles, or corrupt certificate chains; confirm fail-secure behavior.
- Drill signing-key revocation and replay old provenance; measure how long caches remain trusting.
- Test repacked mirrored artifacts and cross-architecture pulls; ensure signing covers the right layer.

### Testing Without Real Secrets

Use test artifacts and keys, environment-scoped test trust roots, mock commits, and sandbox registries. Never test by publishing real malware or exposing production private keys. Test suites must include both positive and negative paths to catch verifiers hardcoded to always `ALLOW` or always `DENY`.

## 18. Practice Scenario: Payment Service Deploying CI-Built Images

**Context:** Application `payment-api` uses a GitHub Actions pipeline to build OCI images. Artifacts are pushed to a registry under the `stable` tag. An operations team deploys images from that tag; developers emit an unsigned provenance JSON file from the CI job and report that the "has provenance" requirement is met. Security wants a policy accepting only builds from the main repository, release workflow, reviewed commits, and trusted builders.

### Analysis Questions

1. List at least five points where the artifact or provenance could be swapped between source and running pod.
2. Is an unsigned JSON provenance file sufficient release evidence? Why or why not?
3. If an attacker signs an image with their own key, why is mathematical signature verification insufficient?
4. Design a policy binding specific repo, workflow, ref, builder, source revision, and digest.
5. If `stable` changes after pipeline verification, how do you ensure the cluster still deploys the approved artifact?
6. If the CI runner or signing identity is compromised, what independent controls help detect or reduce impact?
7. When a hotfix is needed while the verification service is offline, how would you authorize deployment?
8. Build a negative test list proving the system rejects wrong signers, wrong builders, wrong digests, and incomplete provenance.

### Solution Hints

- Switch from tags to digests for approved artifacts; verifiers compare digests against bytes/manifests used at deploy time.
- Use signed attestations or equivalent authentic evidence binding the subject digest and approved builder identity.
- Separate signing identities from admission policy; block out-of-band release workflows even if they hold signing capability.
- Enforce source review, builder isolation, and workflow protection, since well-formed provenance can still come from a compromised builder.
- Store verification outcomes bound to digest and policy version; enforce admission control at the deployment target.
- Handle outages using pre-defined trusted caches/bundles and documented short-lived break-glass procedures, never defaulting to disabled checks.
- Analyze dependencies and SBOMs for vulnerability assessments; never treat provenance as proof that code is bug-free.

## 19. Pre-Production Design Checklist

- [ ] Exact runnable artifact and the digest of that specific object are identified.
- [ ] Tags/filenames are never treated as sole proof of content identity.
- [ ] Sources of truth and trust roots exist for digests, signer identities, builders, and release policies.
- [ ] Signatures are verified using standard libraries/tools, never custom cryptography.
- [ ] Signer authorization to release artifacts for the requested repo and environment is verified.
- [ ] Provenance carries valid signatures/evidence and `subject digest` matches the artifact.
- [ ] Source repository, revision, workflow, builder, and critical dependencies are verified.
- [ ] Limitations of attestations, SBOMs, scans, and builder assurance levels are understood.
- [ ] Build jobs lack permissions to modify trust roots, admission policies, or self-grant production rights.
- [ ] Verifiers and deploy controllers address TOCTOU, caching, and revocation latency.
- [ ] Multi-arch OCI, mirrors, offline bundles, and repacked artifacts are handled where applicable.
- [ ] Decision logs, rejection reasons, alerts, and sensitive-data protections exist.
- [ ] Procedures exist for key rotation, digest/signer revocation, incident response, and time-bound exceptions.
- [ ] `DENY` cases are tested for bad signatures, wrong identities, wrong sources/builders, and missing provenance.
- [ ] Verification system outages have been drilled to ensure no bypass paths emerge.

## 20. Key Takeaways

**Verifying artifacts and provenance** forms a chain of trust decisions: identify the exact bytes, verify cryptographic evidence, authenticate **who built and signed**, verify **whether they hold release authority**, reconcile **source and build method**, and bind the outcome to the exact running artifact. Secure design does not stop at a "signed" or "provenance present" checkbox. It requires clear trust boundaries, verifiable policies, least privilege, fail-secure handling, and the ability to revoke trust when a source is compromised.
