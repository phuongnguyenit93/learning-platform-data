# Artifact provenance: tracing origin and verifying software releases

## 1. Why does knowing where an artifact came from matter?

A team developing a Java learning platform finishes security testing for commit `a1b2c3` and approves releasing a container image for the grading service. Later, production deploys an image bearing the same name `learning/grade-service:1.4.0`. Can we conclude the running image is the exact software that was reviewed?

**Not yet.** An image tag is a label that can be changed or pointed to different contents. Even if the image name is right, we still need to know who built it, which source code was used, which pipeline executed the build, which artifact was produced, and whether the artifact was substituted before deployment.

Suppose an account with registry push permissions is compromised and pushes a malicious image under a familiar tag. If the deployment system checks only the name/tag, test results from the legitimate commit could be falsely attributed to the malicious image. **Artifact provenance** builds and verifies the chain linking source code, build process, output artifact, and deployed instance.

**Artifact provenance** is the set of verifiable facts about **which inputs produced an artifact, via which process/build system, at what time, and in what context**. Provenance is typically provided as metadata or an attestation bound to the artifact's digest, enabling consumers to make policy-based trust decisions.

In the **Supply chain security** chapter of the **SECURITY_SECURITY_ASSURANCE** module, provenance is not merely a metadata field. It is **evidence for security assurance**: spanning risk analysis, defining security controls for CI/CD and artifact stores, testing, auditing, finding remediation, and monitoring the origin of running releases.

### Learning objectives

After this lesson, you will be able to:

1. Explain artifact provenance and distinguish it from checksums, signatures, SBOMs, and vulnerability scan results.
2. Identify actors, trust boundaries, and risks that break the source → build → artifact → deployment trust chain.
3. Describe typical components of provenance/attestations and how they bind to artifacts.
4. Design workflows to generate, store, and verify provenance, along with release admission policies.
5. Propose assurance claims, evidence, and negative tests to verify artifact provenance.
6. Analyze scenarios involving Java/Maven, container registries, and multi-tenant production environments.

## 2. Which artifacts need provenance?

An **artifact** is an output created, packaged, stored, distributed, or consumed by a process. Not every artifact is a container image.

| Artifact type | Examples | Why trace provenance? |
|---|---|---|
| **Application binary** | JAR, WAR, native executable | Verify which source, dependencies, and build process created the binary |
| **Container image** | OCI image of a Spring Boot service | Block substituted, unapproved-pipeline, or off-catalog images |
| **Library/package** | Internally published Maven package | Prove the package came from a controlled release process |
| **Frontend bundle** | JavaScript/CSS bundle | Link downloaded bundles to frontend source, dependencies, and CI |
| **Infrastructure artifact** | Helm chart, Terraform module, Kubernetes manifest | Verify configuration changes and release origins |
| **Build tooling** | Maven plugin, compiler wrapper, CI action | Know where tools executing inside builds originate |
| **ML/model artifact** | Model file, preprocessing bundle | Trace datasets/recipes/model pipelines within recordable scope |
| **Deployment package** | Release bundle containing image digests and configs | Ensure environments receive exact approved components |

Each organization must define which artifacts fall within assurance scope. For a learning platform, priorities might include backends handling personal data, identity management systems, online exam services, shared libraries, and production containers.

### Build products and things not to confuse

- **Source revision:** the commit or source version used to build.
- **Build inputs/materials:** dependencies, base images, tools, and relevant inputs the build uses or depends on.
- **Build process:** workflow, builder, parameters, and steps creating the artifact.
- **Output artifact:** final JAR, image, package, or bundle.
- **Artifact identity:** content digest or other identifier sufficient for exact comparison.
- **Deployment:** which instance actually runs in which environment, authorized by which decision.

**JAR provenance and container image provenance are not automatically identical.** An image may take a JAR built in an earlier step and add a base image, runtime configuration, and OS packages. To verify the whole image, record each stage or appropriate input/output relationships.

## 3. Distinguishing provenance, digests, signatures, attestations, and SBOMs

| Concept | Question answered | What it does not prove on its own |
|---|---|---|
| **Digest/hash** | Do artifact contents match the identified bytes? | Who built the artifact, whether it is trustworthy, or malware-free |
| **Digital signature** | Was the content or message signed by a verified key/identity? | Whether the signer followed proper procedures or contents are safe |
| **Attestation** | What structured claim did a party make about a subject, and sign/affirm it? | Whether the claim is true if the attesting source is untrusted |
| **Provenance** | How was the artifact built, from which source/materials and builder? | Absence of vulnerabilities or malicious behavior in source |
| **SBOM** | Which components and dependency relationships are in the artifact within scope? | Whether the build process is trusted or dependencies are safe |
| **SCA report** | Which components match known vulnerability intelligence? | Absence of undisclosed flaws or authenticity of provenance |
| **Build/test report** | Which tests/scans ran on which revision/artifact, and with what results? | That the production artifact is necessarily the tested artifact |
| **Release approval** | Who or what mechanism approved the release per policy? | That the deployed instance matches the artifact and was not swapped |

Evidence types complement one another. A release policy might require:

1. Artifact digest matches the approved build.
2. Provenance is authentic and its subject targets the exact digest.
3. Builder, source repository, and workflow appear on the allowlist.
4. Test/scan gates bind to the exact commit and output.
5. Risk decisions and release approvals remain valid.

One valid piece of evidence does not permit inferring the rest are true.

### Example: two images sharing one tag

```text
registry.example/learning/grade-service:1.4.0
    |
    +-- Day 1: sha256:AAA...  <- tested and approved
    |
    +-- Day 2: sha256:BBB...  <- an actor with push access overwrote the tag
```

A system checking only the tag misses the swap. A system checking digests and provenance detects that the candidate deployment does not match the approved artifact; it must re-evaluate rather than trusting the label.

## 4. Threat model: what does provenance protect against?

To design assurance, distinguish points where an attacker can intervene in the software chain.

| Scenario | Impacted boundary | Role of provenance and other controls |
|---|---|---|
| **Artifact substitution** | Registry → deployment | Reconcile digest, attestation subject, and deploy policy |
| **Unapproved build** | Source/workflow → builder | Enforce approved builder identity, workflow, and source |
| **Compromised CI runner** | Build environment | Provenance is only trustworthy if builders/runners and signing are protected |
| **Source tampering** | Repository → build | Verify commit, repo, edit permissions, reviews, and branch protection |
| **Dependency substitution** | Registry/mirror → build | Record and verify resolved materials where feasible; dependency governance, pinning |
| **Malicious plugin/action** | Build tooling → CI execution | Review tools, pin versions, restrict secrets/permissions, harden runners |
| **Attestation forgery** | Producer → metadata store | Signatures, certs/identities, trust roots, and policy validation |
| **Replay of valid attestation** | Metadata reused for another artifact | Bind subject digest and context; never just check "signature present" |
| **Compromised signer** | Release keys/identities | Credential rotation, isolation, issuer verification, anomaly detection |
| **Unauthorized deployment** | Registry → production | Admission/release policies, deploy approved digests, verify running state |
| **Missing provenance** | Any segment lacking evidence | Identify unknown scope; require authorized review or exception |

**Provenance does not stop all supply chain attacks.** If source code already contains malware pre-build and an honest builder records that source, provenance can be completely accurate yet the artifact remains dangerous. Combine with code review, threat modeling, SCA, testing, and source controls.

### Key trust boundaries

```mermaid
flowchart LR
    DEV["Developer / Pull Request"] --> SC["Source repository"]
    SC --> CI["Trusted CI / Builder"]
    DEP["Dependency registry / Base image"] --> CI
    CI --> ART["JAR / OCI artifact"]
    CI --> AT["Provenance attestation"]
    ART --> REG["Artifact registry"]
    AT --> REG
    REG --> VER["Policy verifier"]
    VER --> DEPLOY["Deployment controller"]
    DEPLOY --> PROD["Production workload"]
    PROD --> MON["Runtime inventory / Monitoring"]
```

Each arrow raises a security question: **who handles the data, who can alter it, how is identity verified, and how are results reconciled?** Sensitive trust boundaries typically sit at the source repository, runner, dependency sources, signing system, registry, deployment controller, and runtime workload.

## 5. What information should provenance contain?

No single field set fits every artifact type, though typical facts of interest include:

| Group | Typical information | Purpose |
|---|---|---|
| **Subject** | Artifact name and content digest | Bind attestation to a specific output |
| **Source** | Repository URI, commit, tag/ref, and change info if appropriate | Trace input source code |
| **Build definition** | Build type, workflow/recipe, output-affecting parameters | Understand how the build was instructed to run |
| **Builder identity** | Build system ID, runner type, or authorized builder | Check whether builder is trusted |
| **Invocation/run** | Run ID, timestamps, execution metadata | Trace a specific build run |
| **Materials/resolved dependencies** | Dependencies, base images, toolchains, or recorded input artifacts | Inspect what inputs the build relied on |
| **Outputs** | JAR/image/package digests, potentially multiple subjects | Connect to distributed artifacts |
| **Attestation metadata** | Predicate type, schema, signer identity, verification evidence | Interpret and verify claim origin |
| **Limitations** | Recording scope, unobservable sources, self-managed runners | Prevent overclaiming beyond evidence |

**"Source commit" metadata must reflect what the build actually used**, not just a declared branch label. Branch `main` moves; a commit hash pins a specific revision. For sub-repositories, submodules, generated code, or dynamically fetched dependencies, check whether provenance records them.

### 5.1. Declared inputs differ from resolved inputs

A `pom.xml` may declare dependencies via BOMs and version ranges. At build time, Maven resolves concrete versions influenced by mirrors, profiles, and settings. Provenance is valuable when distinguishing:

- **Declared inputs:** build recipe, manifests, declared parameters.
- **Resolved inputs:** components/commits/digests actually selected, within recordable scope.

Recording only repository and workflow names without knowing which dependencies or base images were used limits build incident investigations. Still, never claim every provenance automatically captures all dependencies; examine the schema, builder, and generation method.

### 5.2. Metadata must have semantics and versioning

A JSON file containing `repository`, `commit`, and `builder` aids tracking, yet may fall short of a standard provenance attestation. Specify:

- Schema and version in use.
- Issuing entity and trust level.
- How metadata binds to the artifact.
- Signing/verification mechanism, trust roots, and identity policy.
- Which fields are asserted claims vs. independently measured/collected facts.

Only when these are explicit can provenance support automated decisions rather than serving merely as operational notes.

## 6. In-toto statements and SLSA provenance

Common ecosystems use **in-toto** to represent structured attestations. An in-toto Statement contains:

- `_type`: statement/schema type.
- `subject`: artifact(s) the claim concerns, typically with name and digest.
- `predicateType`: type of information asserted.
- `predicate`: claim contents per the corresponding schema.

**SLSA provenance** is a predicate describing how an artifact was built. In provenance schema v1, contents can include `buildDefinition` (build type, parameters, resolved dependencies) and `runDetails` (builder, execution run details).

### 6.1. Abbreviated statement structure example

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example/learning/grade-service",
      "digest": {
        "sha256": "1111111111111111111111111111111111111111111111111111111111111111"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://build.example.org/types/oci-image/v1",
      "externalParameters": {
        "source": "https://git.example.org/learning/grade-service",
        "ref": "refs/heads/main"
      },
      "internalParameters": {},
      "resolvedDependencies": [
        {
          "uri": "git+https://git.example.org/learning/grade-service@refs/heads/main",
          "digest": {
            "gitCommit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.org/builders/isolated-linux"
      },
      "metadata": {
        "invocationId": "build-demo-4821"
      }
    }
  }
}
```

**Note on the example:** all domains, identifiers, digests, and build IDs are hypothetical data. This **illustrates metadata shape**; it is not a signed attestation, proves no real build occurred, and is insufficient alone to verify builder identity. Implementations may represent sources and metadata differently by profile/schema; in deployment, follow the official schema supported by your tools.

### 6.2. Statements vs. envelopes and signatures

A Statement is the factual payload. A system may distribute it inside a **DSSE (Dead Simple Signing Envelope)** or an equivalent signed attestation format. To establish provenance, the verifier must:

1. Parse the format and statement/predicate types permitted by policy.
2. Verify the signature and signer's trust chain/identity using the actual mechanism.
3. Match the subject digest against the candidate artifact.
4. Verify builder identity, source repository, workflow, parameters, and policy constraints.
5. Check revocation status, trust roots, transparency log evidence, and validity windows where required.
6. Log verification outcomes, reasons, and evidence for audit.

**Reading JSON alone is not verifying an attestation.** An attacker can craft JSON naming a legitimate repository and builder; trust relies on protecting the assertion producer and performing proper verification.

### 6.3. How does SLSA express trust levels?

**SLSA (Supply-chain Levels for Software Artifacts)** is a framework of practices and requirements reducing tampering risks in build/distribution chains. When evaluating provenance, examine:

- How provenance is generated: manually, automatically, or controlled by the build system?
- Does the build use a managed, sufficiently isolated platform per requirements?
- Is a party prevented from altering inputs/outputs or forging evidence?
- Can independent consumers verify source and builder origins?
- Do processes and policies align with the artifact's assurance goals?

Never claim an artifact "meets SLSA" solely because a JSON file or signature exists. Assurance depends on exact profile/track requirements, how the build system operates, and evidence those conditions hold. When citing a level, state exact specification version, track, scope, and verification results.

## 7. Lifecycle of generating and consuming artifact provenance

An end-to-end lifecycle includes:

1. **Define policy:** which artifacts require provenance, which builders/sources are allowed, and where verification occurs.
2. **Prepare source:** clear repository, reviews, workflow edit permissions, and source revision info.
3. **Build in a controlled environment:** restrict permissions, secrets, network, and unintended inputs.
4. **Produce artifact:** identify outputs by digest; protect against post-build edits.
5. **Generate provenance:** trusted builder or process accurately records source/materials/build/run details within scope.
6. **Attest/sign:** bind the statement to an identity per the designed trust model.
7. **Publish:** store artifact and attestation in a registry or metadata store with lookup and retention.
8. **Verify:** consumers verify signature/identity, subject digest, and policy constraints.
9. **Authorize release/deploy:** release only when pipeline/release gate requirements are proven or an authorized exception exists.
10. **Monitor:** reconcile running digests, track source/builder/trust-root changes, and reassess on findings.

```mermaid
flowchart TD
    A["Reviewed source + build policy"] --> B["Permitted CI / Builder"]
    B --> C["Build artifact + compute digest"]
    B --> D["Generate provenance attestation"]
    C --> E["Registry: immutable artifact by digest"]
    D --> F["Attestation/signature store"]
    E --> G["Release / admission verifier"]
    F --> G
    G --> H{"Signature, subject, and policy valid?"}
    H -->|No| I["Deny / quarantine / escalate finding"]
    H -->|Yes| J["Release approval per policy"]
    J --> K["Deploy artifact by digest"]
    K --> L["Verify actual digest and monitor"]
    L --> M["Evidence for audit, incident, risk review"]
    M --> A
```

The process needs defined responses when registries disconnect, attestations are not yet published, signing keys are revoked, or builders are suspected compromised. Never resolve these failure modes by unconditionally disabling verification.

## 8. Designing critical trust controls

### 8.1. Protecting the source repository

- Restrict who can push, edit branch protections, or modify CI workflows.
- Require appropriate reviews for source, dependency manifests, and pipeline definitions.
- Record immutable commits/revisions linked to builds.
- Control tokens, deploy keys, webhooks, and automation access.
- Audit builds triggered from forks, untrusted pull requests, or unapproved source branches.

Provenance may point to the exact commit yet that commit could have entered through an improper process. Source controls and approvals remain essential complements.

### 8.2. Protecting the build environment

Builds execute code from source, plugins, and dependencies. Reviewers should ask:

- Are runners shared or isolated? Does state persist across builds?
- Can untrusted builds read signing keys, registry tokens, secrets, or trusted build artifacts?
- How is builder identity verified and who issues it?
- Can the build recipe change after approval?
- Are toolchains, dependency sources, and base image digests pinned for critical components?
- Are network access, sandboxing, caches, and artifact outputs controlled?
- Is provenance metadata emitted by a **trusted builder** or arbitrarily written by a source script?

Attaching a signature to output from a runner hijackable by pull request code fails to achieve desired assurance. Provenance quality is bounded by the **trustworthiness of its producer**.

### 8.3. Protecting registries and distribution

- Use digests rather than tags alone to identify deployable artifacts.
- Control push, delete, overwrite permissions, and retention policies.
- Audit immutable-tag settings if used, while still relying on digests.
- Link attestations and artifacts by subject digest; support scoped lookup/revocation of metadata.
- Separate artifact publishing rights from rights to grant verification exceptions/overrides.
- Monitor unexpected pushes, tag moves, and deployments from unapproved origins.

Even with registry controls, **consumer-side verification** remains vital: consumers should not automatically trust anything appearing in the registry.

### 8.4. Protecting signing identities and trust roots

With traditional keys, manage the full lifecycle: generation, storage, access control, rotation, revocation, and audit. With workload-identity or short-lived certificate signing, verify:

- Which identities receive certificates or signing permissions?
- Is the issuer in the approved trust root?
- Is identity constrained strictly to the right repository/workflow/build context?
- Must signing timestamps and transparency evidence be checked per policy?
- If an issuer, certificate, or key loses trust, how do consumers react?

**Signature verification passing is only one condition.** A valid key issued to an unauthorized builder is insufficient to allow production deployment.

## 9. Consumer-side provenance verification policy

Most protective value materializes when **consumers actually verify** metadata before using an artifact. If the pipeline generates attestations yet the deployment controller skips checking them, you have post-hoc investigation capability rather than preventive control.

### 9.1. Minimum checks

| Check | Question to answer | Result on mismatch |
|---|---|---|
| **Subject digest** | Does the deploying artifact digest match the attestation subject? | Reject for mismatch |
| **Signature/trust chain** | Can the signature and trust root be verified? | Reject untrusted attestation |
| **Signer identity** | Is the signing/issuing entity on the allowlist? | Do not treat as valid provenance |
| **Builder identity** | Was the artifact built by an approved builder/pipeline? | Reject or route for review |
| **Source repository** | Is it the approved repository/owner? | Reject foreign-origin image |
| **Source revision/ref** | Do commit/ref satisfy release and branch protection rules? | Reject or require further review |
| **Build type/workflow** | Are build type and workflow within policy? | Block unauthorized manual builds |
| **Artifact scope** | Does the attestation cover JAR, image, or individual components? | Do not extrapolate to other artifacts |
| **Required evidence** | Are other test/scan gates and approvals complete and bound to the same output? | Hold unapproved release |
| **Failure behavior** | When metadata lookup or verifier fails, is behavior explicitly defined? | Never default to pass |

Policies must specify required fields, comparison rules, and exception handling. A rule requiring "at least one attestation" is too weak: an attacker can present a valid attestation belonging to another artifact or builder.

### 9.2. Sample policy in pseudocode

```text
function verifyRelease(candidate, attestations, releasePolicy):
    digest = calculateDigest(candidate.artifact)
    provenance = findMatchingProvenance(attestations, digest)

    if provenance is missing:
        return DENY("provenance_missing")

    if not verifySignatureAndTrustChain(provenance):
        return DENY("attestation_untrusted")

    if not provenance.subject.containsDigest(digest):
        return DENY("subject_mismatch")

    if not releasePolicy.allowsSigner(provenance.verifiedSignerIdentity):
        return DENY("signer_not_allowed")

    if not releasePolicy.allowsBuilder(provenance.builderIdentity):
        return DENY("builder_not_allowed")

    if not releasePolicy.allowsSource(provenance.sourceRepository,
                                      provenance.sourceRevision):
        return DENY("source_not_allowed")

    if not releasePolicy.allowsBuildType(provenance.buildType):
        return DENY("workflow_not_allowed")

    if not releasePolicy.requiredChecksPass(candidate, provenance):
        return DENY("release_evidence_incomplete")

    return ALLOW("artifact_verified_for_scope")
```

This is **illustrative pseudocode**, not a complete policy engine. Extracting source/builder identities must obey exact schemas and trust models; never take user-supplied arbitrary strings and treat them as verified identities.

### 9.3. Fail-closed, quarantine, and exceptions

On missing provenance, invalid signatures, or digest mismatches, systems should assign clear states like `NOT_VERIFIED`, `DENIED`, or `QUARANTINED` per policy. If emergency exceptions exist, require:

- Identifying the artifact digest and impacted system scope.
- Recording the reason evidence is missing, expiration, and risk level.
- Appropriate compensating controls and independent verification.
- Approval by an **authorized risk owner**, not any operator.
- Restricted override permissions, audit logging, and re-review triggers.

Never disable the verifier system-wide to bypass an error on one artifact. Minimize exception scope and duration.

## 10. Hands-on example: Java/Maven → JAR → container image

Suppose a learning platform releases `grade-service`, written in Java/Spring Boot. The service processes exam results and accesses multi-tenant data, so releases must be traceable and deploy only after passing security release gates.

### 10.1. Layers and inputs

```text
Source repository
  |
  +-- pom.xml / Maven BOM / source revision
  +-- Reviewed CI workflow
  |
  v
Java build
  |
  +-- JAR digest
  +-- Unit / integration / authorization test report
  +-- Dependency graph / SCA / JAR SBOM
  |
  v
OCI image build
  |
  +-- Base image digest
  +-- JAR from identified build
  +-- Image digest
  +-- Image SBOM / image scan
  +-- Provenance / attestation
  |
  v
Registry
  |
  v
Verifier + release policy
  |
  v
Deploy by image digest
  |
  v
Runtime inventory + audit log
```

If the JAR is built once and fed into a separate image build, image provenance should enable identifying which JAR was used. A passing image scan does not replace verifying the JAR and source revision when assurance requires this chain.

### 10.2. Maven build and artifact identity

The commands below illustrate identifying artifacts for learners, **not a complete release pipeline or evidence of a hardened build**:

```bash
# Build Java project and run project-configured tests.
mvn -B --no-transfer-progress clean verify

# Inspect dependency graph to reconcile resolved versions.
mvn -B --no-transfer-progress dependency:tree

# Compute hash of the JAR artifact post-build (Linux/macOS example).
sha256sum target/grade-service.jar
```

The JAR name above is hypothetical; Maven may generate different names and paths depending on configuration. Local hashes identify JAR bytes yet **provide no provenance** without trusted sources, builder identities, and verifiably generated metadata.

### 10.3. Container image: tag and digest

In an OCI/container registry, images can be referenced by tag or digest:

```text
# Human-assigned label, mutable depending on registry policy:
registry.example.org/learning/grade-service:release-1.4

# Content-digest reference (illustrative value only):
registry.example.org/learning/grade-service@sha256:2222222222222222222222222222222222222222222222222222222222222222
```

In real systems, capture exact digests of pushed artifacts and deployment targets, especially with multi-platform manifests and per-platform images. Define whether policy applies to the **image index/manifest** digest or individual platform image digests to avoid matching at the wrong artifact level.

### 10.4. Illustrative pipeline

```yaml
# Pipeline YAML pseudocode, not meant to run verbatim.
pipeline: secure-grade-service-release
inputs:
  repository: "git.example.org/learning/grade-service"
  source_commit: "<verified-full-commit>"
  build_recipe_revision: "<reviewed-workflow-revision>"
steps:
  - checkout_verified_source
  - resolve_pinned_dependencies
  - run_unit_and_security_tests
  - build_maven_jar
  - calculate_jar_digest
  - build_oci_image_using_jar_and_pinned_base
  - calculate_image_digest
  - create_sbom_for_jar_and_image
  - scan_final_artifacts
  - generate_provenance_from_trusted_builder
  - sign_or_attest_with_approved_identity
  - publish_artifact_and_attestation
  - verify_subject_signature_builder_source_and_policy
  - approve_and_deploy_exact_digest
outputs:
  - jar_digest
  - image_digest
  - sbom
  - provenance_attestation
  - test_and_scan_reports
  - release_decision_record
```

In real implementations, each step requires proper configuration, least privilege, error handling, and outputs bound to the same release. Crucially: **provenance is issued by the trusted builder/path**, never allowing repository code to self-write a "provenance" file and sign it with a key available to every pull request.

### 10.5. Pre-deployment verification

A deploy controller or release verifier must:

1. Receive the candidate image digest for deployment.
2. Locate the attestation bound to that exact digest in the registry or metadata store.
3. Verify the signature, trust root, and permitted identity.
4. Verify the source commit belongs to an approved repository and valid workflow/build type.
5. Verify security reports and release decisions bind to the exact build/digest.
6. Log pass/fail and rationale; deploy only when policy passes or a valid exception exists.
7. Post-deployment, reconcile actual running image digests and detect drift.

Never claim "deployment verified" merely because a pipeline ran a verify command without checking exit codes or while allowing errors to be ignored.

## 11. Signing and attestation verification models

### 11.1. Signing with organization-managed keys

One approach uses keys or certificates controlled inside the organization's infrastructure. This gives direct control over trust anchors; in return, you must protect keys, govern signing permissions, rotate/revoke keys, and log usage.

A dangerous mistake is exposing private keys as environment variables across all CI jobs, including untrusted pull requests. Arbitrary code could extract the key or forge attestations. Control **who can invoke the signing service**, not just where keys live.

### 11.2. Signing via workload identity and short-lived certificates

Some ecosystems (e.g., Sigstore/Cosign) support signing or attestations using short-lived workload identities, typically via OIDC and corresponding certificates. When using this model:

- Verify the actual issuer and subject identity of the signing workload.
- Constrain identities to permitted repositories, workflows, and contexts.
- Check signing evidence, trust roots, and transparency information per policy.
- Ensure builds from forks/untrusted PRs cannot assume release signing contexts.
- Define verification behavior offline, during network disruptions, or during trust-root rotations.

**Never choose verify commands based solely on tool names**; specify versions, artifact types, attestation formats, identity constraints, and sufficiently strict policies. A command checking only "valid signature" without verifying *who actually signed* can accept artifacts from another builder.

### 11.3. Transparency logs and audit trails

Transparency logs can assist detection, reconciliation, and investigation of signing/publishing events depending on the mechanism. They do not turn a compromised signer into a trusted one, nor replace builder/source/subject policies. Define whether log proof verification is required, how entries are queried, and how to respond if logs are unavailable.

## 12. Provenance and reproducible builds

**Reproducible builds** aim for identical inputs and defined conditions to yield byte-identical outputs per a designed method. This supports independently verifying whether an artifact corresponds to its declared source.

However:

- Valid provenance **does not require** every build to be bit-for-bit reproducible unless policy mandates it.
- Reproducible builds do not prove source lacks malicious behavior.
- Matching build outputs remain insufficient if the verifier does not trust the sources and environment.
- Factors like timestamps, archive file ordering, compilers/toolchains, and shifting dependencies can cause outputs to differ.

Treat reproducibility as **supplemental evidence** strengthening discrepancy detection. When used as a control, define independent rebuilds, pinned inputs, comparison criteria, and handling of differences.

## 13. Artifact provenance and SBOMs: two different questions

A provenance statement answers *how the artifact was built*; an SBOM answers *which components the artifact contains* within inventory scope.

| Question | Provenance | SBOM |
|---|---|---|
| Which builder created the artifact? | Usually the central focus | Not primary purpose |
| Which source revision/recipe was used? | Can describe | Not guaranteed sufficient by default |
| Which libraries are inside the artifact? | May record partial inputs | Central focus |
| Which component has a new advisory? | Connects back to source and build | Helps locate affected components |
| Does the image match the signed/approved artifact? | Requires subject digest and verification | SBOM alone is insufficient |
| Was a dependency swapped during build? | Helps detect if materials are detailed | Can show component differences |
| Did the build run on a trusted pipeline? | Yes, if builder and source are verified | Does not prove |

For example, when an advisory hits a Java library, SBOMs locate relevant images/JARs. Provenance identifies the commits, builders, and pipelines that created those images, which are then reconciled with deployed versions to plan remediation.

Both datasets can attach to artifact digests in registries for inspection and investigation. Watch completeness of each document: a Maven-generated SBOM may omit base image packages; image provenance may omit full Java transitive dependencies.

## 14. Assurance objectives and claims to prove

Asserting "the supply chain is secure" is too broad to test. Break it into specific, scoped claims.

| Claim | Verification criteria | Evidence |
|---|---|---|
| **CLM-01: Artifact accurately identified** | Every release has a digest; deployment uses approved digest | Registry manifest, release record, deployed digest |
| **CLM-02: Provenance binds to exact artifact** | Subject digest matches verified output | Attestation, digest check, verification report |
| **CLM-03: Provenance issued by permitted identity** | Signature and trust chain valid; signer identity meets policy | Certificate/identity verification, verifier logs |
| **CLM-04: Build used valid source and workflow** | Source repo, commit, and builder/build type meet policy | Parsed provenance, source approval, CI run |
| **CLM-05: Key build inputs controlled** | Required inputs have versions/digests; anomalous sources rejected | Dependency graph, base image digest, resolved materials |
| **CLM-06: Artifact passed required security gates** | Scans/tests match exact commit/build/artifact; findings resolved | CI reports, SBOM, SCA, test results, release approval |
| **CLM-07: Consumers block unverified artifacts** | Policy verifier fails properly on missing/bad attestations | Admission/release negative tests, decision logs |
| **CLM-08: Runtime runs exact permitted artifact** | Deployed digest matches approved digest; drift detected | Runtime inventory, deployment audit, alerts |
| **CLM-09: Revocation and response capability exists** | If signer/builder loses trust, affected artifacts identified and handled | Incident drills, registry inventory, revocation records |

**Assurance design must not stop at counting signatures.** Prove the verifier genuinely rejects bad data and operators cannot bypass results without leaving an authorized decision.

### 14.1. Condensed assurance case

```text
GOAL: Production runs the exact artifact built and approved through a controlled build
  |
  +-- CLAIM A: Current artifact has an immutable identity
  |     +-- EVIDENCE: Deployed digest, registry digest
  |
  +-- CLAIM B: Provenance for this exact digest is verified
  |     +-- EVIDENCE: Signature/identity verification result
  |     +-- EVIDENCE: Attestation subject matches digest
  |
  +-- CLAIM C: Source and builder satisfy release policy
  |     +-- EVIDENCE: Provenance source/builder, CI run, approved workflow
  |
  +-- CLAIM D: Artifact underwent required security checks
  |     +-- EVIDENCE: Test/SCA/SBOM linked to commit/build/digest
  |
  +-- CLAIM E: Consumers deploy only permitted releases
  |     +-- EVIDENCE: Admission policy, negative tests, deployment logs
  |
  +-- ASSUMPTIONS: Trust roots and CI identity have not been compromised
  +-- LIMITATIONS: Certain dynamically loaded dependencies are not yet in materials
```

If assumptions regarding CI identity or trusted builders are unsupported, lower conclusion confidence. Explain limitations explicitly rather than "compensating" by piling on more scan reports.

## 15. Negative tests for provenance verifiers

A verifier tested only on valid artifacts does not prove defensive capability. Deliberately craft invalid cases in a test environment and verify **fail behavior**.

| Test case | Action | Expected outcome |
|---|---|---|
| Missing attestation | Deploy artifact lacking required provenance per policy | Reject or quarantine; log reason |
| Wrong subject digest | Validly signed attestation whose subject is another artifact | Reject due to mismatch |
| Invalid signature | Tamper with statement post-signing or supply broken signature | Reject |
| Unauthorized signer | Attestation signed by identity outside allowlist | Reject despite cryptographic validity |
| Unauthorized builder | Provenance declares builder outside policy | Reject |
| Wrong source repository | Image built from repo not belonging to project | Reject |
| Unapproved workflow | Built via ad-hoc process bypassing release workflow | Reject or require approval |
| Unapproved commit | Source revision fails branch/review rules | Reject per policy |
| Artifact altered post-approval | Tag retargeted to a different digest | Do not deploy new digest without verification/approval |
| Malformed provenance schema | Missing `subject` or unsupported predicate | Reject or log unsupported |
| Verifier service timeout | Unable to verify trust chain/metadata | Fail-safe behavior per policy, never auto-pass |
| Admission bypass | Attempt direct deploy bypassing gate | Blocked or detected |
| Revoked identity | Use signer/builder marked untrusted | Reject per policy and effective timestamp |
| Metadata replay | Reuse old release's attestation for a new digest | Reject |

### 15.1. Verify both outcomes and side effects

If a verifier returns "DENY" yet deployment still creates the Pod and lets it run, the test failed. Check:

- Artifact is not admitted into restricted environments.
- No fallback to unverified mutable tags occurs.
- Deny decisions are traceable by request/release ID.
- No default override rights exist, nor is "audit only" mode mistaken for enforcement.
- Time-bound, approved exceptions are accurately recorded.

### 15.2. Verifying verification quality

A system might use the same library to **create** and **verify** attestations. If both share a logic flaw, happy-path tests may miss it. For high-risk artifacts, add appropriate independent checks: test forged/bad data, cross-check digests with a second tool, review policies, or audit signing/permission workflows.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Trusting image tags as immutable identities | Deployed version differs from tested version | Pin and verify digests |
| Storing `commit` in self-written JSON files | Metadata easily forged or misrecorded | Trusted producer provenance and verification |
| Checking "has signature" without checking identity | Any signer can be accepted | Verify issuer, signer/workflow, and trust policy |
| Signing with a key available to all PRs | Untrusted builds sign malicious outputs | Protect signing context, least privilege, isolate release jobs |
| Unprotected build runners | Outputs and provenance can be tampered with | Harden/isolate runners, control source, caches, secrets |
| JAR provenance used to justify full image | Ignores base image and packaging changes | Scope artifacts and link multi-stage builds |
| Skipping consumer-side verification | Metadata serves only post-hoc audits | Enforce verification at release/admission gates |
| Verifying signatures without checking subject digest | Attestations reused for different artifacts | Enforce digest matching |
| Not recording schema/policy versions | Hard to audit or re-verify | Version verifiers, policies, and provenance schemas |
| Ignoring build materials | Misses altered dependencies/base images | Record resolved inputs within scope, pair with SBOMs |
| Assuming provenance proves zero CVEs | Misunderstands assurance | Combine with SCA, security tests, and risk assessment |
| Lacking trust revocation mechanisms | Compromised builders/keys stay trusted | Incident plans, blocklists, revoke, rebuild, re-verify |
| Allowing unaudited bypasses | Untrusted artifacts enter production | Exceptions with owners, expiry, and separate controls |

## 17. Responding when provenance or trust roots are suspected compromised

Suppose you discover a release runner may have been attacker-controlled during a window. A response plan should:

1. Identify **builder identity, affected window, workflows, and artifact scope**.
2. Query registries, attestations, and release inventories for digests built by that builder.
3. Reconcile which artifacts run in production, staging, or shipped to customers.
4. Assess risk by assets, impact, and trustworthiness of remaining evidence.
5. Revoke/restrict affected identities, credentials, or permissions; preserve forensic evidence.
6. Block new deployments from affected sources per policy without needlessly breaking recovery capabilities.
7. Rebuild via clean builders and verify with independent sources where appropriate.
8. Re-run tests/scans and release new artifacts with valid provenance if needed.
9. Monitor impact, log decisions, and update threat models/controls.

Provenance **narrows the set of artifacts needing investigation**, yet if the metadata producer itself was compromised, re-evaluate provenance trustworthiness during that window. Never rely solely on evidence self-reported by a suspected compromised component.

### 17.1. Are previously valid signatures still trustworthy?

When a signing key/identity is compromised, the answer depends on timing, signing mechanism, verification method, logs, ability to bound compromise onset, and organizational policy. You can neither claim every signature is bad nor assume every signature before discovery is safe. Analyze the exposure window and independent evidence.

## 18. Provenance governance and choosing assurance levels

Not every package needs the same assurance depth. Tiering helps:

| Artifact tier | Attention needed | Example policy |
|---|---|---|
| **Low-risk, short-lived internal use** | Basic traceability and inventory | Commit + CI run + artifact digest; check usage scope |
| **Standard production services** | Approved builder/source and clear gates | Provenance + pre-deploy verify; tests/scans bound to artifact |
| **Services handling PII/exam grades** | High impact on artifact substitution | Harden builders, sign/attest, verify digest/identity, govern exceptions |
| **Org-wide shared libraries** | Large blast radius, many consumers | Release provenance, source/publisher criteria, track consumers |
| **Privileged images or tools** | High system privileges | Inspect sources/tools, strict policies, logging, revocation readiness |

This is an example of risk-based tiering, not a mandatory standard. Organizations must define **risk appetite**, owners, release policies, evidence retention, and independent review roles.

### 18.1. Defining responsibilities

| Role | Typical responsibilities |
|---|---|
| **Engineering/service owner** | Define artifact scope, sources, and releases; ensure compliant builds |
| **Platform/CI owner** | Harden builders, CI permissions, pipelines, signing mechanisms, artifact stores |
| **Security/AppSec** | Build policies, evaluate trust assumptions, threat models, test verifiers |
| **Release/deployment owner** | Verify digests/attestations/approvals pre-deploy and monitor drift |
| **Risk owner** | Evaluate residual risk, decide treatment/acceptance within authority |
| **Independent audit/assurance** | Sample evidence, verify re-verifiability, and check policy compliance |

Security teams are not automatically the owners of all artifact risks. Ownership must align with assets, services, and decision-making authority.

### 18.2. Exceptions and waivers

If a legacy artifact lacks policy-required provenance, avoid labeling it "trusted" without evidence. Exceptions should require:

- Artifact digest, origin if identifiable, and permitted environments.
- Reason provenance is missing, impact level, and unknowns.
- Compensating controls: scans, source reviews, sandboxing, restricted privileges, operational monitoring.
- Expiration date and migration plan to compliant provenance builds.
- Authorized approval, reassessment schedule, and override logging.

An exception is only a **conditional acceptance of residual risk**, never turning missing evidence into valid evidence.

## 19. Operational and assurance metrics

| Metric | Question answered | Interpretation limits |
|---|---|---|
| **Provenance coverage** | How many in-scope artifacts have retrievable attestations? | Having an attestation does not prove trust |
| **Verified provenance coverage** | How many artifacts passed signature, identity, and policy checks? | Must state policy version and scope |
| **Deploy-by-digest rate** | How many workloads deploy by immutable digest? | Right digest does not prove approved builder |
| **Subject mismatch count** | Were artifact-attestation mismatches detected? | One finding can be critical even if rare |
| **Unapproved builder/source attempts** | How many deploys from foreign sources were blocked? | Distinguish misconfigurations from malicious activity |
| **Admission gate bypass count** | Did operations bypass the verifier? | Audit those with override rights as well |
| **Attestation freshness/retrievability** | Is metadata retrievable and matching current artifacts? | Freshness does not replace input quality |
| **Builder hardening compliance** | Do critical build jobs use approved environments/conditions? | Checklists need config and runtime verification |
| **Trust-root incident response time** | How fast can an untrusted identity/builder be blocked? | Needs drills and consumer-side verification |
| **Runtime digest drift** | Do workloads run digests differing from release records? | Account for rollouts and multi-platform images |
| **Exception age/expiry** | Do overdue provenance waivers exist? | Verify compensating controls remain active |
| **Evidence traceability** | Can releases trace to source, builder, attestation, tests, and deploy? | Complete path alone does not prove claims hold |

Never reward teams merely for increasing signature counts. The objective is **exact artifacts built via trusted processes, verified pre-use, traceable, and recoverable when trust breaks**.

## 20. Checklist for auditing an artifact provenance program

### Scope and inputs

- [ ] Inventory exists for critical artifacts: JARs, images, packages, charts, build tooling?
- [ ] Release artifacts and digests defined at the right level (JAR, image index/manifest, platform image)?
- [ ] Source repositories, commits, and workflows protected by permissions/reviews?
- [ ] Critical dependencies, plugins, base images, and toolchains have origin/version controls?
- [ ] Out-of-scope items explicitly listed?

### Generating provenance and protecting builders

- [ ] Provenance generated by trusted systems/paths rather than unverified self-assertions?
- [ ] Metadata binds subject digest with explicit schema/version?
- [ ] Builder identity, build type, source revision, and run details meet policy?
- [ ] CI runners/secrets/signing contexts isolated with least privilege?
- [ ] Signing/attestation mechanisms govern trust roots, identities, revocation, and audits?
- [ ] JAR → image → release linked across multi-stage builds?

### Verification and release

- [ ] Verifier checks signature/trust chain and signer identity?
- [ ] Subject digest matched against candidate deployment artifact?
- [ ] Builder, source repository, workflow, and key parameters checked against policy?
- [ ] Negative tests run for missing/wrong attestation, signature, subject, builder, and source?
- [ ] Deployment gate cannot be bypassed on normal execution paths?
- [ ] Tests/scans/SBOM/release approvals bind to exact commit, build, and artifact?
- [ ] Production deploys approved digests with drift monitoring?

### Operations and assurance

- [ ] Evidence includes source, timestamp, policy version, and audit retrievability?
- [ ] Provenance exceptions have owners, risk decisions, expiries, and monitoring?
- [ ] Playbooks exist for compromised signing keys, CI runners, or repositories?
- [ ] Affected artifacts and workloads using a compromised identity/builder can be queried?
- [ ] Coverage, mismatches, bypasses, and trust incidents reviewed periodically?
- [ ] Build or source changes trigger re-verifying affected claims?

Checklists assist coverage reviews; security assurance conclusions must rely on **verifier enforcement, trust-chain quality, artifact-bound evidence, and controlled failure tests**.

## 21. Scenario exercise

A team releases a new `grade-service` version. The pipeline logs "build PASS" and emits `provenance.json` containing repository name, commit, and build ID. An engineer runs a manual build on a laptop, pushes the image under tag `release-2.0`, and requests deployment. On the cluster, admission policy checks only that the image tag starts with `release-` and that a signature was created by a private key shared between release jobs and pull request jobs.

**Tasks:**

1. Identify at least five risks or gaps across source → build → registry → production.
2. Explain why self-asserted `provenance.json` fails to prove the image came from a trusted builder.
3. Distinguish a cryptographically valid signature from a signature accepted under identity/build policy.
4. Propose a verification policy covering digest, signer identity, builder, source, and workflow.
5. Write three negative tests checking rejection of invalid images/tags/attestations.
6. Design a release evidence record linking JAR, image digest, build, SBOM, security scans, and approval.
7. If an image of unknown origin is already running in production, outline an evidence-based containment and investigation plan.

**Self-assessment hint:** A neat-looking provenance file can still be forged; signing output from an untrusted runner does not solve the trust problem. Consumers must verify exact artifact digests and permitted identities/processes, alongside source controls and related security gates.

## 22. Self-review questions

1. How do artifact provenance and SBOMs answer different questions?
2. Why are image tags not immutable identifiers? What can and cannot a digest prove?
3. How should an attestation with a valid signature whose subject digest differs from the deploying artifact be handled?
4. Why is builder identity important, and what risks arise from unprotected self-asserted builders?
5. With OIDC/workload-identity signing, what constraints besides the signature must be checked?
6. Under what circumstances can provenance be completely accurate yet the artifact still contain malware?
7. In Java → JAR → OCI image builds, how do you ensure provenance claims bind to the final artifact?
8. Why test missing attestations, wrong subjects, wrong signers, and wrong sources?
9. When a CI runner is suspected compromised, how do you identify impacted releases and workloads?
10. When provenance is missing for a legacy artifact, how should exceptions be decided without creating false confidence?

## 23. Takeaways

- **Artifact provenance** provides evidence of an artifact's origin and creation process, linking source, builder, inputs, outputs, and releases within a defined scope.
- **Digests** identify content; **signatures/attestations** help verify claims and identities; **SBOMs** describe components. They complement rather than replace one another.
- A valid signature is not enough: consumers must verify **subject digest, signer identity, builder, source repository, workflow, and release policy**.
- Provenance reliability depends on **producers/build environments and trust roots**. A compromised builder can emit untrustworthy facts even in valid attestation formats.
- Placing **verification at consumer/release/admission gates** creates the preventive barrier keeping unauthorized artifacts out of production.
- Assurance should trace **risk → control → claim → artifact identity → attestation verification → release decision → deployed digest**.
- Provenance is a key control for **continuous security assurance**, requiring coordination with source protection, testing, dependency reviews, SBOMs, audits, incident response, and residual risk management.

### Guiding references

- **SLSA (Supply-chain Levels for Software Artifacts):** requirement model and practices securing software build chains; consult provenance schemas matching your implementation version.
- **in-toto:** model for attestations and verifying software supply chain steps/metadata.
- **Sigstore / Cosign:** approach for signing and verifying artifacts/attestations with associated identities and trust mechanisms.
- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** secure software development practices, protecting artifacts, and release processes.
- **NIST SP 800-161 — Cybersecurity Supply Chain Risk Management Practices:** guidance on cybersecurity supply chain risk management.
- **CycloneDX / SPDX:** SBOM formats supporting component inventories and vulnerability management.
- **OCI Image Specification / OCI Distribution Specification:** models for container artifacts, manifests, and image distribution.

These references guide principles and integration capabilities; during implementation, verify standard versions, schemas, CLIs, issuers/trust roots, and organizational policies. **An assurance conclusion is valid only for the specific artifacts, scope, timeframe, and verified evidence.**
