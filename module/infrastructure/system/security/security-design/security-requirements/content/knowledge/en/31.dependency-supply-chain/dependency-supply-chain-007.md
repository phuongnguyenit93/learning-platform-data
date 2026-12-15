# Artifact signature

## 1. From anti-substitution goals to verifiable requirements

In the **Dependency and supply chain** chapter, an artifact signature is a digital signature used to help verify the integrity and signing origin of a distributed unit of software: JARs, archives, executables, packages, container images, or metadata attached to them.

A build can cross multiple boundaries before running: pipelines, artifact repositories, mirrors, promotion systems, caches, deployment hosts, and runtimes. Checking only filenames or tags risks consumers executing contents different from what was accepted.

Code signing supports authenticating the signing source and detecting modifications to protected content. Its value depends on receivers verifying the right signature, the right content, and the right trust model. [NIST: Security Considerations for Code Signing](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.01262018.pdf)

In security requirement specifications, the statement “artifacts must be signed” needs expansion into:

**Which artifact → what content signed → who may sign → where trust is anchored → where verification occurs → behavior on failure → what evidence is retained.**

After this lesson, learners can:

- Distinguish cryptographic checks, identity verification, and usage authorization decisions.
- Specify subjects, digests, signature scopes, and policy sources.
- Select key-management or identity-based signing models alongside trust boundaries.
- Write requirements for signing, distribution, promotion, deployment, revocation, and rollback.
- Turn substitution, replay, wrong-identity, and dependency failure scenarios into test criteria.

Identifiers, policies, deadlines, and digests in this lesson are design examples. They require confirmation against project threat models and architectures.

## 2. What do signatures prove and what is missing?

### 2.1. Concepts to separate

| Concept | Role | What must not be auto-inferred |
|---|---|---|
| Digest | Content fingerprint via deterministic algorithm | Digests fetched from the same compromised source do not prove the publisher |
| Digital signature | Binds signed content to corresponding verification key | Whether that key is authorized to release this product |
| Certificate or registered key identity | Helps bind a key to an identity under a trust model | That the identity is granted signing rights for all namespaces and environments |
| Trust policy | Defines accepted signing sources, evidence types, algorithms, and conditions | That the artifact lacks flaws or malware |
| Provenance | Describes artifact origin and creation process per evidence scope | That claims are true without checking creators and integrity |
| SBOM | Describes subject's components within declared scope | Having an SBOM means artifact signatures are verified |
| Release approval | Decision permitting artifact use within a scope | Actual content stays true if deploy paths re-fetch by mutable tag |
| TLS | Protects a connection and authenticates peers per configuration | All artifacts on that server were signed by authorized publishers |

Do not describe digital signatures as “encrypting with a private key”. Use signature mechanisms, libraries, and formats selected per the project's crypto profile, with exact verification rules.

### 2.2. Three separate questions in an acceptance decision

A verifier must answer independently:

1. **Does the content match?** Do the protected bytes or structures match the requested subject?
2. **Is the signing source verified?** Are the signature, key, certificate chain, and related evidence valid per profile?
3. **Is the signing source authorized here?** Is that identity permitted to sign this artifact type, product, and intended use under current policy?

Anyone holding a valid certificate is still not automatically permitted to sign production builds for the document service. Similarly, a valid signature from another product does not become release evidence merely because the artifact sits in the same registry.

“Valid signature” also does not mean “permitted to deploy today”. Old artifacts may have been blocked; signer privileges may have changed; release approvals may not apply to the requested environment.

### 2.3. Protection scope depends on format

Specifications must state whether using:

- Detached signatures over blobs or digests bound per selected format.
- Signatures over image manifests or artifact-describing structures.
- Embedded package signatures, such as JAR signing mechanisms.
- Signatures over statements containing subject digests alongside provenance or approvals.

Do not treat an SBOM signature as a direct signature on the JAR file. A verified statement can bind to a JAR via subject digest, yet that link must be checked.

For internally signed JARs, verify entry coverage, certificates, algorithms, and warnings per corresponding tools. `jarsigner` documentation notes unsigned entries and severe warnings; a tool returning success in default mode does not replace acceptance policies. [Oracle: The jarsigner Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jarsigner.html)

In the lesson's primary scenario, the application uses detached signatures bound to the **final JAR file** digest, after all byte-altering steps. That is an example choice, not a rule for every signing format.

## 3. Threat model and applicability scope

Consider a document service with a managed build pipeline, artifact repository, promotion system, and production environments. Post-packaging artifacts are identified by immutable digests.

Assets to protect include executed code, signing rights, trust policies, verification evidence, and data accessible to workloads.

| Risk ID | Scenario | Conditions to specify |
|---|---|---|
| R-SIG-01 | Artifact altered in repo, cache, or distribution path | Verify content against signed subject |
| R-SIG-02 | Valid signature yet from unauthorized signer | Map identities to products, namespaces, and purposes |
| R-SIG-03 | Taking signature/evidence from artifact A to use for B | Bind subjects and verify actual digests |
| R-SIG-04 | Tag swaps post-verification or file modified before execution | Maintain immutable IDs and control gaps between check and use |
| R-SIG-05 | Key, CI identity, or signing service compromised | Scope signing privileges, isolate, and handle revocation |
| R-SIG-06 | Old artifact retaining valid signature replayed | Policies against blocked builds and current approval checks |
| R-SIG-07 | Verifier failure or auxiliary service loss bypasses checks | Behavior withholding new grants without sufficient evidence |
| R-SIG-08 | Policies or trust roots modified unauthorizedly | Authoritative sources, versioning, audits, and anti-rollback for stale policies |
| R-SIG-09 | Storing only “PASS” outcomes, losing evidence | Data supporting investigation and re-verification |
| R-SIG-10 | Time or cache state misused | Time sources, validity windows, and freshness of permission decisions |

Threat actors are not limited to someone editing registries. An untrusted build step may request signing arbitrary content; an operator may pick the wrong signer; a compromised pipeline can build malicious artifacts and sign them properly.

Therefore, state limits clearly: signatures bind content to signing sources per policy, yet do not evaluate code safety. Source, build, dependency, and testing controls carry separate responsibilities.

## 4. Choosing signing models and trust boundaries

### 4.1. Organization-managed keys

One model uses long-lived signing keys managed inside KMS, HSMs, or suitable key protection systems. Verifiers obtain public keys or chains through trusted management channels.

Requirements must clarify:

- Which keys hold signing rights for which namespaces; key version IDs preserved across rotation.
- Which workloads may invoke signing operations and workload authentication evidence.
- Which contents signing services may accept, grounded in confirmed build outcomes.
- Privilege to use keys differs from privilege to edit trust policies or authorize signers.
- Private keys never enter repositories, logs, images, or ungranted build environments.
- Storage, rotation, retirement, and suspected key compromise response plans.

Keeping keys inside HSMs does not stop an actor authorized to call the signing service from signing a malicious artifact. Services must gate signing requests, not merely protect key material.

Public keys downloaded next to artifacts from sources lacking independent authentication do not establish trust roots. Actors swapping artifacts can swap public keys too if both are trusted merely for sharing a URL.

### 4.2. Identity-based signing with short-lived keys

In Sigstore's keyless model, ephemeral keys bind to identities via short-lived certificates; the system also includes components supplying transparency evidence and trust root distribution. “Keyless” still uses cryptographic keys while shifting management focus to identities and trust infrastructure. [Sigstore: Signing overview](https://docs.sigstore.dev/cosign/signing/overview/)

Receiver specifications must define:

- Accepted certificate authorities and trust roots.
- Identity issuers alongside exact identity values to match.
- Which claims are authenticated versus merely sender-supplied metadata.
- Identity signing scopes across products and release types.
- Time and transparency evidence required per profile.
- Handling when CI identities, issuers, or trust components are suspected compromised.

Do not check only for valid certificate chains. For example, Sigstore verifiers enforce distinct conditions for certificate identity and OIDC issuer; projects must configure expected values properly rather than accepting any identity under a broad issuer. [Sigstore: Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/)

If an identity represents a workflow, understand exactly which attributes the identity provider verified. Do not trust repository, branch, or workflow names simply because they appear in unsigned or unverified JSON.

### 4.3. Choosing authoritative policies, not taking expectations from artifacts

Senders may provide signatures and certificates for verifiers to inspect, yet must not dictate “trust this certificate” or “ignore identity checks”.

Policies can be managed by platform teams and product owners, distributed via protected channels with revisions and expirations. Identities issued for test releases must not auto-elevate to production signers via pipeline-written annotations.

If requiring two independent approving roles, define two distinct roles and identities counting toward each. Two signatures from the same source do not become two independent parties.

## 5. Writing measurable security requirements

### 5.1. A complete requirement

**SIG-01 — Verify before promoting or deploying**

- **Risks:** R-SIG-01, R-SIG-02, R-SIG-03, and R-SIG-04.
- **Scope:** all application JARs entering production via managed deployment paths.
- **Condition:** after fetching candidate artifact, before promoting or allowing new workload versions to use it.
- **Requirement:** verify contents, signature evidence, authorized signing origin, and active policy against that exact artifact's digest.
- **On failure:** do not promote or launch candidate version; log stable reason codes, do not treat missing evidence as ignorable warnings.
- **Outcome:** decision bound to subject digest, verified signer, policy revision, and usage scope.
- **Acceptance criteria:** altering one byte of the JAR, using another file's signature, or using an out-of-scope signer all get rejected.
- **Limitation:** a valid signature must still accompany other release gates defined by the project.

A verify command succeeding on a developer laptop does not prove SIG-01 is enforced on actual deployment paths.

### 5.2. Additional requirements and evidence

| ID | Mandatory behavior in illustrative baseline | Primary acceptance evidence |
|---|---|---|
| SIG-02 | Every signing request carries an authenticated identity granted the exact artifact scope; do not sign arbitrary digests from over-privileged callers. | Out-of-scope test builds cannot obtain production signatures; decisions audited |
| SIG-03 | Signed subject and content format are clearly defined; decision-critical security data sits inside protected sections or authoritative evidence linked to subject. | Cannot swap product names, digests, statements, or metadata to alter decision meaning |
| SIG-04 | Verifiers accept only algorithms, evidence types, and trust roots belonging to managed crypto/trust profiles. | Prohibited algorithms, unsupported formats, or self-issued roots rejected |
| SIG-05 | Verified identities must match policy for namespace, purpose, and environment; valid issuer alone is insufficient. | Same issuer yet wrong identity or test-only signer does not pass to production |
| SIG-06 | Verified content and used content must be the exact same immutable subject. | Tag swaps or post-verify artifact edits do not run unaccepted bytes in workloads |
| SIG-07 | Time, certificate, and transparency evidence verified per profile, not sender self-declared timestamps. | Altered timestamps, broken chains, or invalid proofs fail verification |
| SIG-08 | Acceptance decisions evaluate current policy, artifact/signer blocklists, and release approval scopes. | Old artifacts with valid signatures yet blocked status cannot redeploy |
| SIG-09 | Caches do not skip current authorization checks; stale data creates no new deployment rights. | Valid crypto cache paired with expired authorization lease grants no deployment |
| SIG-10 | Verifier loss or missing mandatory evidence does not fail open to allow; running workloads follow separate operational policies. | Auxiliary service loss blocks new candidates without auto-stopping or swapping existing workloads |
| SIG-11 | Changes to trust roots, signer rights, and policies require access controls, audits, versions, and unauthorized-rollback protections. | Unauthorized edits or loading old revoked policies do not alter acceptance states |
| SIG-12 | Rotation, suspected compromise, and revocation have enforceable workflows with agreed deadlines. | Halts new signing via blocked sources, locates related artifacts, and re-checks usage points |
| SIG-13 | Signing/verification results and evidence retained for investigation, recovery, and re-evaluation. | Deployments trace back to digest, signer, policy revision, timestamp, and evidence ID |

SIG codes are lesson identifiers, not clauses of a standard. Each project requirement needs an owner, version, enforcing component, and links to test cases.

## 6. Policy contract and verification workflow

### 6.1. Sample policy for production JARs

The example below is a custom schema for an illustrative system, not a config file usable directly in Cosign or an admission controller.

```yaml
schemaVersion: 1
revision: "artifact-trust-042"
targetEnvironment: production

artifact:
  namespace: documents-service
  subjectMode: final-blob-digest
  digestAlgorithm: SHA-256

verification:
  evidenceProfile: approved-keyless-bundle
  cryptoProfileRef: production-code-signing-v3
  trustRootSetRef: managed-signing-roots-07
  requireDigestMatch: true
  requireAuthorizedRelease: true
  requireProvenancePolicyMatch: true
  allowUnverifiedFallback: false

authorizedSigners:
  - issuer: "https://issuer.example.invalid"
    identity: "https://ci.example.invalid/org/documents/release"
    role: application-release
    artifactNamespace: documents-service

freshness:
  cryptoResultCacheMaxSeconds: 300
  authorizationLeaseMaxSeconds: 30
  withdrawalDeadlineSeconds: 60

audit:
  durableDecisionRequiredBeforeNewDeployment: true
```

Meaning of the contract:

- `final-blob-digest` mandates the subject is the fully packaged JAR after all byte-altering steps.
- `cryptoProfileRef` points to managed sets of algorithms, formats, and verification rules. Do not let artifacts select weaker profiles.
- `trustRootSetRef` references controlled trust sources; a reference name alone does not replace verifying trust data.
- `issuer` and `identity` are illustrative pairs required to match against authenticated identities.
- `requireAuthorizedRelease` mandates valid release approval bound to the exact digest; artifact signatures alone do not create approvals.
- `requireProvenancePolicyMatch` is an example condition: provenance must bind to the exact subject, be verified, and match approved build expectations.
- Crypto cache bounds are not usage permission lifetimes. Current permission is also checked via separate shorter-lived leases.
- Whether a deployment is truly production must be cross-checked from authoritative deployment context; do not trust fields inside candidate files.

Provenance verification needs to inspect evidence and expectations meaningful to the product such as builder, source, and build parameters. SLSA describes these steps separately from envelope signature checks. [SLSA: Verifying artifacts](https://slsa.dev/spec/v1.2/verifying-artifacts)

Schemas must define mandatory fields, value domains, duplicate-key handling, type mismatches, and unknown fields. Missing trust configs must never default to “trust all signers”.

### 6.2. Verifier responsibility ordering

A conceptual workflow:

```text
evaluateCandidate(request):
    context = authenticateAndAuthorizeDeploymentRequest(request)
    policy = loadCurrentTrustedPolicy(context)

    subject = resolveImmutableSubject(request.artifactReference)
    artifact = fetchAndCheckContentDigest(subject)

    evidence = loadRequiredEvidence(subject, policy)
    profile = selectApprovedEvidenceProfile(policy, evidence)
    cryptoResult = verifyCryptographicEvidence(artifact, evidence, profile)

    signer = extractVerifiedSignerIdentity(cryptoResult)
    requireSignerAuthorized(signer, subject, context, policy)
    requireSubjectBindingsMatch(cryptoResult, subject)
    requireTimeAndTransparencyRules(cryptoResult, policy)
    requireReleaseAndProvenanceRules(subject, evidence, context, policy)
    requireCurrentPermissionAndNoApplicableBlock(subject, signer, policy)

    persistDurableDecision(subject, signer, policy.revision, context)
    return permitBoundTo(subject, context, policy)
```

This pseudocode describes responsibilities, not instructions to roll custom crypto algorithms. Chosen tools/libraries must properly handle signature formats and envelope contents.

Do not parse a statement and arbitrarily re-serialize it to replace the bytes the signing mechanism expects to check. Encoding, canonicalization, or envelope rules depend on the chosen format and must be enforced consistently.

If multiple signatures exist, evaluate the evidence set per policy, including independent roles and identities if required. Do not arbitrarily pick the first signature or equate record counts with independent approvers.

### 6.3. Results must have clear meanings

Results can be classified as:

| Result | Example causes | Behavior for new candidates |
|---|---|---|
| ACCEPT | Sufficient evidence satisfying current policy | Grant permission solely for exact evaluated subject and scope |
| REJECT | Bad digest, bad signer, blocked artifact | Do not promote/deploy; audit with reason codes |
| INDETERMINATE | Cannot fetch evidence, trust insufficiently fresh, verifier error | Withhold new permissions; retry or follow designed handling |

Do not turn INDETERMINATE into ACCEPT to avoid pipeline disruptions. Also distinguish causes so operations teams know whether they are dealing with policy violations or infrastructure failures.

## 7. Placing control points from signing to execution

### 7.1. Signing after locking down protected content

Example workflow:

```text
Build and check per policy
    -> Package final JAR
    -> Lock digest and build evidence
    -> Signing service checks identity, scope, and subject
    -> Generate signature/bundle per profile
    -> Stage artifact and evidence into distributable state
    -> Verifier checks policy prior to promote/deploy
    -> Deploy exact accepted digest
```

If JAR content must change after signing, that becomes a new subject needing re-processing through the workflow. Do not retain old signatures and swap labels to treat it as the same artifact.

For package-embedded signature formats, ordering and subject definitions must follow format mechanics. Do not mechanically apply blob-signing workflows to files that mutate themselves upon signature embedding.

### 7.2. Publishing artifacts and evidence as a release unit

Repositories may store artifacts, signatures, certificates, bundles, and provenance as separate objects. Release contracts must define when the dataset is considered ready.

In the baseline, a release lacking mandatory evidence cannot be promoted even if artifact bytes uploaded cleanly. Consumers must not use “signature hasn't appeared yet” as grounds to skip verification.

Lost signatures can disrupt distribution, yet must not prompt exposing private keys for quick regeneration. Protect and back up public evidence to meet recovery targets.

### 7.3. Preserving the same subject from check to use

Suppose `documents:release` points to digest A at verification, then the tag moves to B before deployment. The check ran accurately, yet workloads still receive B if systems re-fetch by tag.

Specifications must require passing forward immutable identifier A, or re-verifying actual executed contents via equivalent mechanisms. Deployment audits must log actual digests, not tags alone.

For JAR files, prevent unauthorized actors from altering files between verification and launch. Architectural choices include content-addressed objects, restricted write permissions, or protected file handoffs; whichever is chosen must carry test evidence.

Signing an image manifest or index does not automatically verify independent signatures of every child component. If policy accepts content bindings via digests inside manifests, verify that content-link chain and corresponding platform limits.

Post-launch protection also has its own scope. If processes can freely load arbitrary code or application directories permit edits, initial package signatures do not prove all executing code still matches the baseline.

## 8. Time, certificates, transparency, and caching

### 8.1. Do not use self-declared clocks as signing evidence

A `signedAt` field written by a sender can be merely an assertion. To determine whether a signature was made within a certificate's validity window, use trusted time mechanisms per profile and verify bindings to the signature/evidence.

Sigstore describes verifying short-lived certificates using appropriate time evidence, including timestamps from accepted sources. Currently expired certificates do not automatically fail all old signatures; verifiers must apply signing-model time rules accurately. [Sigstore: Timestamps](https://docs.sigstore.dev/cosign/verifying/timestamps/)

Conversely, a verified timestamp does not create current deployment rights. It supports conclusions at signing time; blocklists, signer rights, and usage approvals still require separate evaluation.

Do not assume certificate revocation is handled identically across all tools. Policies must specify status sources, time-validity rules, and behavior when required information cannot be verified.

### 8.2. Transparency is not release approval

Transparency supplies evidence and auditability of events per deployment models. It does not prove an artifact is benign, product-approved, or that the signer is uncompromised.

If profiles require log inclusion, checkpoints, or timestamps, verify the corresponding evidence types against trusted keys/roots. Do not check only for the existence of a log URL or entry ID.

An inclusion promise and verified inclusion proof are two different evidence types; do not swap them automatically without policy allowance. Clearly select tool-supported profiles and desired assurance levels.

Metadata published in logs can expose signer identities or artifact info. Design teams must decide which data may be public instead of pushing secrets or unneeded internal details into evidence.

### 8.3. Offline verification still needs trust and policy

Bundles can hold signatures, certificates, and evidence to verify without calling every service upon each use. Yet a format's offline capability does not dictate project acceptance policies.

Trust roots provisioned over trusted channels, matching tool/profile versions, and sufficient evidence are still needed. Do not take roots attached by the artifact itself as trusted roots solely because the bundle parses cleanly.

Successful offline crypto verification may still be insufficient for new deployments if revocation states are unknown or authorization leases expired. That is the difference between “signature verifiable from local data” and “eligible for current usage authorization”.

### 8.4. Caches may reuse only accurate conclusions

In the example, the 300-second cache applies strictly to crypto outcomes with immutable inputs and is keyed on at least:

- Subject digest.
- Evidence bundle identifier/digest.
- Influential profile and verifier version.
- Relevant trust bundle and verification rule versions.

A crypto outcome is not an unconditional deploy ticket. Current permission decisions need leases of at most 30 seconds, bounded by subject, signer, environment, and policy revision.

A 60-second revocation commitment requires bounding the sum of leases, clock skew, execution delays, and points still serving old policies. Setting a 60-second polling interval alone does not prove compliance.

Restarts must not reset lease expirations. When losing confirmation sources and leases expire, grant no new deployments. These durations are illustrative choices requiring architectural and testing proof.

## 9. Rotation, revocation, and post-compromise recovery

### 9.1. Distinguishing normal rotation from incidents

Normal rotation replaces keys or trust material on schedule. Incidents require assessing the timeframe within which keys or identities may have been abused.

| Situation | Decisions needed |
|---|---|
| Scheduled key rotation | Transition window, new key recipients, and retention of old evidence |
| Suspected private key exposure | Halt signing rights, isolate sources, audit related signatures and artifacts |
| CI identity compromised | Revoke release rights, handle sessions/tokens, and investigate workflow usage |
| Specific artifact found malicious | Block that subject, locate related deployments, and trigger handling plans |
| Trust root no longer accepted | Distribute new authoritative policies, limit usage, and verify convergence |
| Key lost without exposure evidence | Restore signing capability via authorized workflow; do not silently swap artifacts or old evidence |

Retaining historical public keys or verification material may be necessary to investigate old signatures. Retaining them does not mean continuing to grant deploy rights for signatures from that source.

Do not assume “all signatures before detection time are safe”. Base assessments on possible compromise windows and forensic evidence. Timestamps help only within the limits of their time sources and trust models.

### 9.2. Revocations must reach decision points

A blocked-signer list in documentation has no effect at verifiers. Distribute it to every supported promote, deploy, or install point.

With the example's 60-second deadline, the clock starts when the policy management service commits the revocation order. Every new deployment request past T0 + 60 seconds must enforce active policies or block.

Isolated nodes cannot magically learn of new revocations. Leases, isolation, or refusing grants when freshness lapses must guarantee committed bounds.

For already-running workloads, make separate response decisions: monitor closely, restrict connectivity, isolate, or replace. Do not equate verification service outages with proof that existing code is compromised.

### 9.3. Rollback is also a usage authorization event

Old artifacts with valid signatures must still be evaluated against current policies when redeploying. Rollbacks must not restore blocked artifacts or signers merely because they were “the previous version”.

If emergency release paths are needed, pre-design identities, privileges, scopes, deadlines, and audits for them. There are no exceptions permitting skipping digest checks or treating bad signatures as valid.

Post-incident, test the full chain again: new signing rights, trust distribution, verification, promotion, deployment, and evidence queries. Creating new keys alone does not prove the system stopped trusting compromised sources.

## 10. Audits and architectural links

### 10.1. Which events need logging?

Events can include signing requests, signing outcomes, evidence publications, verifications, rejections, promotions, deployments, policy changes, rotations, and revocations.

A deployment decision record should include:

| Conceptual field | Purpose |
|---|---|
| Subject digest and artifact type | Identify evaluated content |
| Product, environment, and caller | Define request scope |
| Verified signer | Check against policy-accepted identities |
| Evidence ID/digest | Locate exact evidence used |
| Policy/trust revision | Reconstruct rules and trust sources at decision time |
| Timestamp and result code | Separate content, permission, time, or infra errors |
| Deployment/build ID | Link decision to actual usage |

Do not log private keys, identity tokens, KMS credentials, or deployment secrets. Artifact-derived data such as names, paths, and annotations must be length/format checked before logging.

The baseline requires durable decision logging before allowing new deployments to use artifacts. If central sinks fail, pre-designed durable mechanisms may be used; do not silently drop audits.

An “allowed” result does not prove the workload launched. Link actual deployment events and observed digests additionally.

### 10.2. Which components enforce requirements?

| Architectural component | Responsibility |
|---|---|
| Build platform | Lock outputs and evidence per scope; control signing-request sources |
| Signing service | Authenticate callers, check scopes, and protect signing capability |
| Artifact store | Distribute contents and evidence, maintain published immutable IDs |
| Policy/trust service | Issue and revoke signer rights, manage versioned trust material |
| Verifier/deployment gate | Check evidence and policies prior to granting usage |
| Deploy/runtime mechanism | Use exact subjects, prevent out-of-contract edits or swaps |
| Audit and inventory store | Link signer → artifact → release → deployment for investigations |

If manual deployment paths or plugin loading bypass verifiers, block those paths or bring them under the same contract. Checks on primary paths do not automatically cover secondary paths.

## 11. Threat-driven test plan

Not every case needs end-to-end testing. Broken-signature cases fit verifier unit tests; tag swaps, signing rights, revocations, and deployments need integration or representative-environment tests.

| Case | Input or action | Acceptance result |
|---|---|---|
| T01 | Valid artifact and evidence bundle, in-scope signer, active current permissions | Accepted for exact digest/environment; audit links to deployment |
| T02 | Modify one byte of final JAR | Rejected, not promoted or launched |
| T03 | Use signature or statement from artifact A for B | Fails content/subject binding check |
| T04 | Cryptographically valid signature yet unauthorized signer | Rejected per policy rather than reporting crypto success |
| T05 | Same issuer yet wrong identity, wrong namespace, or test-only rights | Blocked from production |
| T06 | Sender-supplied ungranted root/public key | Not used as authoritative trust source |
| T07 | Unsupported/unapproved algorithm or evidence profile | Rejected; no downgrade to weaker checks |
| T08 | Altered timestamp or invalid proof per profile | Fails mandatory time/transparency evidence |
| T09 | Currently expired certificate yet valid time evidence within signing window | Evaluated accurately per profile; still requires current usage rights and other conditions |
| T10 | Tag swaps A to B between verify and deploy | Only accepted A is used, or B undergoes fresh verification |
| T11 | Verified file altered prior to launch | Unaccepted replacement bytes do not execute |
| T12 | Out-of-scope caller requests signing service for arbitrary digest | No production signature created; denial audited |
| T13 | Evidence/trust fetch service lost or verifier times out | No new candidate permissions granted on insufficient data; no check-skipping fallback |
| T14 | Valid crypto cache yet permission lease expired or subject/signer blocked | Cache not used to authorize deployment |
| T15 | Revoke then isolate a verifier point, test restart with old cache | No new requests authorized past committed deadline; restart does not reset leases |
| T16 | Rollback to blocked artifact retaining valid signature | Rejected per current policy |
| T17 | Unauthorized policy edit or replay of revoked revision | Accepted decision set unaltered |
| T18 | Lost artifact evidence or audit store prior to promote/deploy | Does not report eligible; recovers per contract without exposing signing material |
| T19 | Policy mandates two independent roles yet receives two signatures from same source | Fails independence condition |
| T20 | For embedded JAR signing profile, add unsigned entry or trigger policy-prohibited warnings | Does not accept solely on default exit code or success message line |

T09 does not set a rule that every past signature is accepted. It checks that the system interprets time evidence correctly, while deployment outcomes depend on current policy.

T15 must be measured from when the revocation command is committed and cover all paths capable of granting access. Testing only one healthy verifier does not prove system-wide compliance.

### 11.1. Given–When–Then example

```gherkin
Given production accepts only artifacts from namespace documents-service
And an authorized release identity signed artifact A
And A's signature and digest are valid
And subject digest A is blocked in current policy
When an operator requests rolling back production to A
Then the deployment gate rejects the request
And does not reuse old crypto verification results to authorize
And does not launch candidate workloads from A
And audit records digest, policy revision, caller, and code ARTIFACT_BLOCKED
```

A corresponding positive case must prove an unblocked artifact with full evidence and appropriate rights actually passes the gate. A system rejecting everything fails safe-release needs.

## 12. Exercise: fixing the “signed means deployable” requirement

A team describes their workflow:

> CI signs files after builds. Deployment machines download the public key next to the file, run verify, then deploy the image by release tag. If the verifier cannot connect, skip checks to restore service.

Identify gaps and rewrite into verifiable requirements:

1. Who may sign and which sources establish trust?
2. Precisely which JAR, image, manifest, or statement does the signature protect?
3. Does verification evidence apply to the exact subject that will actually run?
4. How does policy evaluate signer, namespace, environment, and approvals?
5. Under which profile are time, certificates, and proofs evaluated?
6. How are auxiliary service outages, stale caches, revocations, and rollbacks handled?
7. What data suffices to locate all deployments using artifacts from a compromised signing source?

One specification direction is granting signing rights per authenticated workloads; distributing trust via managed channels; checking evidence for immutable subjects; deploying only accepted digests; keeping current authorization checks separate from crypto caches; and withholding new candidates when mandatory conditions are missing.

Sample traceability chain:

| Link | Content |
|---|---|
| Risk | R-SIG-04: used content differs from verified content |
| Requirement | SIG-01, SIG-03, and SIG-06 |
| Architecture | Subject resolver, verifier, and immutable-ID deployment mechanism |
| Testing | T02, T03, T10, and T11 |
| Operational evidence | Digest in acceptance decision matches digest of actual deployment |

The deliverable to achieve is a contract over signing rights and usage rights: what contents to verify, which sources to trust, within what scopes to allow, and how to prove decisions remain sound under substitution, disconnection, or revocation.
