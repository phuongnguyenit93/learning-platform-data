# Build provenance

## 1. Objectives and scope

Build provenance is structured evidence describing the origin of a produced artifact: which build ran, which source code and inputs it used, by which process, on which builder, and what content identifier the output carries.

In the Dependency and supply chain chapter, provenance helps turn the question “is this artifact truly the product of an authorized process?” into verifiable conditions. For an order-processing service, the requirement might be:

> Every artifact deployed to production must have verified provenance, bound to the exact artifact digest, exact source repository, permitted revision, and a builder within trusted scope.

To test and accept that requirement, clearly specify:

- Which artifact types fall in scope: JARs, images, frontend bundles, or other deployment packages.
- Mandatory provenance contents and how each field is collected.
- Which component issues the evidence and why it is trusted.
- How to verify integrity, issuer identity, and declared contents.
- Rules permitting release, deployment, rollback, and exception handling.
- Observable evidence showing that the running artifact is the verified artifact.

Service names, identifiers, digests, and deadlines below are design examples. They do not represent an active attestation in a real system.

## 2. Distinguishing evidence types that are often conflated

| Concept | Supported question | Limits to keep clear |
| --- | --- | --- |
| Artifact digest | Does the checked content match the content under review? | Requires an expected digest from a trusted source |
| Artifact signature | Which content did the subject controlling the corresponding key sign? | Does not yet fully describe source code, process, or build inputs |
| Build provenance | Where, from what, and by what process is the artifact claimed to be built? | Reliability depends on collection sources and the issuing actor |
| Attestation | An actor makes a verifiable statement about an object | Must verify statement type, object, issuer, and trust basis |
| SBOM | Which components does the product contain within inventory scope? | Does not by itself fully describe build steps or prove lack of vulnerabilities |
| Reproducible build | Can identical results be recreated from defined inputs and conditions? | Recreating identical bytes does not prove source code lacks security bugs |
| Release decision | Which artifact is allowed into which environment, under which policy? | Needs additional risk context, testing, and deployment permissions |

Provenance can be packaged as a signed attestation. A JSON file containing build info does not become trustworthy evidence simply because it has a builder name field.

A valid signature indicates the signed content was unaltered under the chosen verification mechanism and is bound to the corresponding signing identity. To trust the statement, verifiers must also trust how that actor collected the information and the limits on its issuing rights.

An artifact with valid provenance can still contain vulnerable dependencies or unintended behavior written directly in source. Requirements for testing, dependency analysis, and change approvals must link separately to release decisions.

## 3. From threat model to build origin requirements

| Scenario | Risk | Invariant to specify |
| --- | --- | --- |
| Swapping artifact in repository while keeping same version name | Deploying content different from what was reviewed | Verify via digest of final content |
| Forging provenance naming a trusted builder | Spoofing the build process | Issuing identity must be verified outside self-declared fields |
| Building from fork or unapproved revision | Introducing out-of-stream code into production | Verify source repo and revision per release authority |
| Untrusted pull request pipeline granted release signing rights | Input code controls evidence issuance | Separate privileges of test builds and release builds |
| Altering build script or workflow while keeping same job name | Actual process differs from approved process | Bind recipe/workflow to controlled versions |
| Dependencies fetched by mutable names | Unable to determine actual inputs | Record resolved inputs using appropriate content identifiers |
| Checking a tag then redeploying by that tag | Tag may change after checks | Deploy the exact verified digest |
| Reusing old provenance for an unauthorized release | Bypassing approval workflows or anti-rollback | Separate build evidence from current deployment rights |
| Builder or signing service compromised | Attacker can issue cryptographically valid evidence | Protect trust boundaries, restrict rights, and maintain revocation plans |

Security requirements must state both what provenance can detect and remaining trust assumptions. If a builder inside the trust domain is completely compromised, attackers can falsify information the builder attests to. That builder's own signature cannot eliminate that risk.

## 4. Evidence flow model and trust boundaries

A reference architecture:

```mermaid
flowchart LR
    S[Permitted source repo] --> B[Release builder]
    M[Controlled inputs] --> B
    B --> A[Final artifact]
    B --> P[Protected provenance generator]
    P --> K[Attestation issuing mechanism]
    K --> E[Evidence store]
    A --> R[Artifact store]
    E --> V[Verifier and policy]
    R --> V
    V --> D[Deploy per approved digest]
```

Separate at least four privilege domains:

1. **Source and recipe editors:** can propose changes to build behavior.
2. **Builder and collectors:** observe what actually occurs during builds.
3. **Attestation issuing mechanism:** controls the identity used to vouch for evidence.
4. **Verifier and deployment decision maker:** enforces target environment policy.

If a script controlled by the change submitter can arbitrarily craft all provenance fields and request signing, the signature only protects a self-declaration. Identify which fields are collected by the control plane or protected components, which are user-supplied parameters, and which lack independent guarantees.

For instance, source commit can be captured from the checkout event managed by the build system. Do not merely read an environment variable that candidate scripts can overwrite. Builder identity must also be checked against the issuer's verified identity rather than blindly trusting payload strings.

Signing privileges must be scoped by source, workflow, event type, and purpose. A job testing external code may need to run builds, yet must not thereby issue evidence eligible for production deployment.

## 5. Minimum provenance contents

### 5.1. Attested subject

Provenance must clearly identify the build output:

- Artifact type and linking name.
- Permitted digest algorithm.
- Digest of final contents.
- Related objects if the build produces multiple outputs.

Filenames, paths, and tags aid discovery; digests aid identifying exact contents.

If an attestation lists multiple subjects, verifiers must locate the exact target requested for deployment and match its digest. Seeing another digest match inside the same document does not suffice to accept the artifact under review.

For multi-architecture images, clarify whether evidence binds to the index digest, per-platform manifests, or both. Deployment policies must know which object is verified and how it links to contents running on target platforms.

### 5.2. Code source

Source information typically includes:

- Repository identifier normalized per policy.
- Full revision, not merely movable branches or tags.
- Subdirectory or source component in monorepo setups.
- State and origin of any changes outside the revision, if any.
- Submodules or extra sources affecting outputs.

An identical commit appearing in two repositories does not make both sources equally authoritative. Policies must check both repository identifier and revision.

A branch name like `release` in a self-declared statement does not prove the commit was approved. Link to source protection workflows and decisions authorizing that revision for release.

### 5.3. Builder, recipe, and invocation

Record:

- Which trust domain the builder or build service belongs to.
- Workflow/recipe and corresponding version or digest.
- Run identifier, retry attempt, and link to triggering event.
- Parameters affecting output.
- Build completion timestamp and status per chosen evidence model.

Job name alone is insufficient when workflow contents can change. Control how recipes are selected, recipe sources, and permissions to modify them.

An invocation ID aids traceability yet does not by itself provide anti-replay protection. Deployers must still check that the artifact is permitted for release in the current context.

### 5.4. Actual inputs

Inputs can include:

- Source code and supplemental sources.
- Toolchains, runtimes, and images used for building.
- Direct, transitive dependencies, and downloaded tools.
- Base images, generators, and packaging resources.
- Configurations or parameters able to alter outputs.

Record inputs actually resolved or used within assurance scope. Listing only declared dependencies does not reveal which versions the build downloaded.

If unrecorded network access or undeterminable dynamic inputs occur, reflect that limitation. Do not mark “complete” when collectors have not observed the entire required scope.

### 5.5. Sensitive information and collection limits

Do not place tokens, passwords, private keys, or secret values into provenance. Recording version identifiers of secret sources or their impact type may be necessary, while assessing sensitivity of that metadata.

Do not hash a secret and assume its digest is public data. A secret from a small value space can still be guessed via comparison.

If a secret input affects artifact content, document limits on build reproducibility and evidence handling. Stripping secret values from reports does not allow pretending that input never existed.

## 6. Illustrative payload and how to read it

The JSON below is a custom illustrative model for learning how information binds together. This is the payload portion, excluding signature mechanisms and trust evidence needed for release. The materials list illustrates only partial inputs.

```json
{
  "schemaId": "example-build-provenance/v1",
  "subject": {
    "name": "orders-api-1.4.2.jar",
    "kind": "java-archive",
    "digest": {
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    }
  },
  "source": {
    "repository": "https://git.example.com/retail/orders-api",
    "revision": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  },
  "builder": {
    "id": "release-builder-production",
    "workflowId": "orders-release",
    "workflowRevision": "cccccccccccccccccccccccccccccccccccccccc"
  },
  "invocation": {
    "id": "build-demo-008",
    "attempt": 1
  },
  "recipe": {
    "id": "java-jar-release",
    "parameters": {
      "profile": "release"
    }
  },
  "materials": [
    {
      "name": "build-toolchain",
      "digest": {
        "sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
      }
    },
    {
      "name": "pkg:maven/org.example/report-core@3.2.1",
      "digest": {
        "sha256": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee"
      }
    }
  ],
  "coverage": {
    "status": "example-excerpt",
    "note": "Input list shortened for illustration"
  }
}
```

Repeated hex strings are hypothetical data, not real artifact digests.

When reading a payload, separate two questions:

1. What does the payload state about the artifact?
2. What basis is there to trust the issuing actor observed those exact facts?

For instance, `builder.id` is an assertion inside the document. Verifiers must check it aligns with the signer's authority or verified issuing identity.

The example snippet carries an illustrative-excerpt coverage status, so it fails a production policy requiring a full input set. A valid schema must not automatically count as evidence satisfying all security conditions.

In real deployments, select suitable attestation formats and supply chain assurance frameworks. When choosing, specify format versions, statement types, and assurance requirements; avoid inferring assurance levels merely from framework names or existence of a provenance file.

## 7. Issuing attestations and verifying identity

### 7.1. Managed-key model

In one model, the issuing service uses keys for which verifiers already hold trust anchors.

Requirements must specify:

- Which keys or key sets are accepted.
- Which builders, repositories, and purposes keys may sign for.
- How key usage permissions are protected.
- Key rotation, revocation, and handling of old evidence.
- Logging signing operations and detecting out-of-scope usage.

Keeping keys in hardware or managed services restricts key export, yet rights to invoke signing still need control. An untrusted script permitted to request signatures on any payload can fabricate false statements without ever extracting private keys.

Provenance generators and issuance request paths must ensure payloads belong to the exact run and are collected per contract.

### 7.2. Identity and certificate model

Another model uses certificates binding signing keys to workload or issuing service identities.

Verifiers must check per the chosen model:

- Trust chain and permitted issuers.
- Identities or claims bound inside evidence.
- Relationship between that identity and permitted builders, sources, and workflows.
- Validity windows, time conditions, and revocation policies.
- Signing-time evidence or transparency logs if required by policy.

Do not take a root certificate bundled inside a document and treat it as a trust anchor. Trust anchors and identity policies must come from protected configuration sources.

With short-lived certificates, historical verification needs suitable time models. Checking only “is the certificate currently unexpired” can reject valid historical evidence; trusting only self-declared timestamps in payloads also fails to prove signing time.

If policies require credible time evidence and that evidence is missing, results must reflect unmet conditions.

### 7.3. Signatures must cover the exact statement

Use verification mechanisms fitting the chosen format to protect exact payloads and statement types. Avoid manual string concatenation or custom cryptographic rules.

Clarify:

- Which bytes or representations are actually signed.
- Which metadata sits inside the protected boundary.
- How payload types or statement contexts are bound.
- Handling duplicate keys, ambiguous structures, or unsupported algorithms.

Do not alter whitespace or parse and re-serialize before verifying a signature computed over raw bytes, unless the format clearly specifies corresponding canonicalization mechanisms.

Transparency logs, if used, support observability and auditability under their model. Presence in a log does not by itself prove provenance contents are accurate or artifacts lack vulnerabilities.

## 8. Pre-deployment verification pipeline

A reference verification flow:

```text
1. Identify candidate artifact via immutable digest.
2. Fetch provenance and related evidence through permitted sources.
3. Enforce size limits, format, and statement type checks.
4. Verify signatures, issuing identity, and trust conditions.
5. Match subject against exact artifact digest.
6. Check repository, revision, builder, workflow, and inputs per policy.
7. Check release rights, exceptions, and current environment conditions.
8. Record decision alongside policy version and used evidence.
9. Deploy the exact approved digest.
10. Reconcile actual artifacts across the deployment scope.
```

Step ordering can optimize for performance, yet all mandatory conditions must pass before the artifact is allowed to run.

### 8.1. Do not trust content solely due to a valid signature

A signer trusted for test artifacts does not automatically hold rights to sign production artifacts. A builder valid for another repository does not automatically gain rights to release orders.

Policies must verify simultaneously:

- Verified issuing identity.
- Scope of builders or workflows that identity represents.
- Permitted sources and revisions.
- Build purpose and approval conditions.
- Specific artifact and target environment.

An `environment: production` field self-supplied by a candidate grants it no production rights.

### 8.2. Avoiding gaps between verification and use

If a verifier checks `orders-api:stable` and the system later deploys by that same tag, the tag may already point to different content.

Resolve and deploy using the verified digest. If repackaging, JAR signing, manifest edits, or artifact transformations occur, determine the final output digest and corresponding linked evidence.

For JARs, an operation altering content after digest calculation creates a different artifact. For images, verify the exact manifest/index object actually used by repositories and deployment environments.

Do not use identical filenames as evidence that contents are unchanged.

### 8.3. Keeping policies and verification data consistent

Decisions must record trust policy and release policy versions. If policies change between check and deployment, establish re-evaluation rules or conditional decision bindings.

A deployment authorization token or record, if used, should bind to digest, target environment, policy, deadline, and permitted acting principal. Provenance records usually do not carry full deployment authorization rights themselves.

When verifiers cache results, define which changes invalidate caches—especially revoking signers, removing builders from trust sets, or altering release permissions.

## 9. Writing testable security requirements

| Code | Requirement | Acceptance criteria |
| --- | --- | --- |
| SEC-PROV-01 | Every in-scope production artifact must have provenance before deployment is permitted | 100% of new artifacts passing gates have qualifying evidence; artifacts lacking evidence receive no successful verification result |
| SEC-PROV-02 | Provenance must bind to the final artifact digest | Altering one byte or swapping manifests outside attested scope fails checks |
| SEC-PROV-03 | Accept only issuers and builders within approved trust scope | Signatures from keys or identities outside permitted sets are rejected |
| SEC-PROV-04 | Repository, revision, and workflow must satisfy service release authority | Builds from forks, unapproved revisions, or out-of-policy recipes are not deployed |
| SEC-PROV-05 | Critical fields must be collected from sources with specified assurances | Candidate scripts cannot alter commit or builder identity and still obtain qualifying release evidence |
| SEC-PROV-06 | Mandatory input scope must be identified and recorded | Unobserved dynamic inputs yield incomplete results rather than being labeled complete |
| SEC-PROV-07 | Deployments must use the exact verified digest | Changing tags post-verification does not change deployed artifacts |
| SEC-PROV-08 | Verification errors or unavailable check dependencies must not count as success | Bad signatures, missing evidence, and verifier errors yield distinct statuses with no default ALLOW |
| SEC-PROV-09 | Decisions must trace back to checked artifacts, sources, policies, and identities | Rationale of a deployment can be reconstructed from protected records |
| SEC-PROV-10 | Exceptions must have scope, authority, and validity deadlines | Expired, wrong-digest, or wrong-environment exceptions do not permit deployment |
| SEC-PROV-11 | Trust revocations must affect new decisions within committed deadlines | Caches and verifiers across all control points enforce updates within limits |
| SEC-PROV-12 | Evidence and verification workflows must not leak secrets | Payloads, error logs, and diagnostic artifacts contain no keys, tokens, or passwords |

### Illustrative timelines

A service may select the following operational requirements:

- Artifacts and provenance transition to released state only when both are retrievable, verified, and linked by digest.
- A deployment decision has a 15-minute validity window and applies strictly to the digest, environment, and policy recorded in the decision.
- Emergency updates removing signers or builders from trust sets must affect all new deployment decisions within at most 15 minutes of revocation confirmation.
- Deployment evidence and decisions are retained at least 180 days after last use within illustrative policy scope.

Milestones must be chosen based on risk, storage systems, and operational capacity. Do not infer one universal default period for all products.

Provenance age and deployment permission lifetimes are two different matters. Old provenance can still accurately describe an artifact; using that artifact today still has to pass current policy.

## 10. Decision states and failure handling

The following model can be used:

| Status | Meaning | Behavior |
| --- | --- | --- |
| ALLOW | All mandatory conditions met for specific context | Deploy exact digest within decision scope |
| BLOCK | Evidence of policy violation exists | Do not deploy candidate through that gate |
| INCOMPLETE | Missing data or unable to complete checks | Wait for supplemental data, retry under control, or follow permitted workflow |
| ALLOW_WITH_EXCEPTION | Valid exception exists for policy-exemptable condition | Clearly record exception, limits, and deadline |

In the illustrative policy, skipping checks by waiving digest mismatches, bad signatures, or untrusted issuing identities is not permitted. Such failures require re-identifying artifacts or supplying valid evidence.

For legacy artifacts lacking provenance, organizations may have dedicated transition workflows using approved alternative evidence. Outcomes must explicitly display the exception rather than describing them as fully provenance-verified.

### Unavailable verification dependencies

If evidence stores, trust sources, or mandatory verification services are unreachable:

- Do not turn connection errors into “no issues”.
- Clearly record conditions that could not be checked.
- Use caches only when data age and usage conditions satisfy policy.
- Do not auto-extend expired decisions.
- Distinguish new candidates from already-running workloads.

A verifier outage may pause new deployments. Behavior for running workloads needs separate operational workflows grounded in service risk and recoverability.

### Exceptions must be specific

Exception records need exempted condition, artifact, environment, rationale, alternative evidence, accountable owner, approving authority, expiration, and exit plan.

Tool suppressions do not create risk-acceptance authority. Emergency deployment rights also do not turn an invalid signature into a valid one.

## 11. Protecting builders and evidence quality

Trustworthy provenance rests on a build process with matching assurances:

- Separate workspaces and privileges between runs per threat model.
- Withhold release secrets from untrusted code.
- Control changes to workflows, recipes, toolchains, and builder configs.
- Limit artifact export rights and mandate attestation issuance.
- Manage caches so inputs from another trust domain are not used out of policy.
- Record actual inputs and detect network accesses outside declared scope.
- Monitor trust changes, signing privilege changes, and anomalous issuing behavior.

A build with pinned inputs and controlled environments supports explainability of results. If claiming hermetic or reproducible builds, define separate conditions and tests for those claims.

Reproducibility can be affected by timestamps, packaging order, paths, and dynamic inputs. Normalizing build processes may be needed for identical outputs, yet never modify artifacts post-check while skipping digest and evidence updates.

Independent rebuilds can add evidence in suitable models. They do not eliminate risks of approved source code harboring unintended behavior, or two environments sharing the same untrusted input.

### Binding with other evidence

When SBOMs, test reports, and dependency scan results exist, bind them to exact digests or a verified link chain reaching the final artifact.

Do not attach a previous build's report to a new artifact just because application versions match. If signing or packaging alters contents, specify how evidence links survive across that step.

## 12. Provenance test matrix

| Scenario | Expected result | Related requirements |
| --- | --- | --- |
| Artifact matches permitted digest, signer, source, and workflow | ALLOW for exact context | SEC-PROV-01 through SEC-PROV-04 |
| Modify one byte of artifact post-build | Digest mismatch, BLOCK | SEC-PROV-02 |
| Payload altered after signing | Signature verification fails | SEC-PROV-03 |
| Attestation uses signer outside permitted set | BLOCK even if signature itself is valid | SEC-PROV-03 |
| Payload self-declares trusted builder yet signer lacks representation rights | BLOCK | SEC-PROV-03, SEC-PROV-05 |
| Valid signer yet repo is an unpermitted fork | BLOCK | SEC-PROV-04 |
| Workflow shares same name yet unpermitted revision | BLOCK | SEC-PROV-04 |
| Candidate script alters commit source or builder env variables | Fails to produce qualifying evidence from forged values | SEC-PROV-05 |
| Network input outside observed scope | Fails coverage; INCOMPLETE or BLOCK per policy | SEC-PROV-06 |
| One subject in attestation matches; deployed subject mismatches | Rejects borrowing another subject | SEC-PROV-02 |
| Image index and platform manifests lack required evidence links | Does not treat both as verified | SEC-PROV-02 |
| Tag swapped after ALLOW decision | Still deploys only approved digest | SEC-PROV-07 |
| Evidence store unreachable, no valid cache | INCOMPLETE, no default ALLOW | SEC-PROV-08 |
| Trust anchor self-supplied by candidate document | Not auto-added to trust set | SEC-PROV-03 |
| Historical evidence lacks time data required by policy | Does not assume signing time from self-declared timestamp | SEC-PROV-03, SEC-PROV-08 |
| Decision expired or scoped to different environment | Re-evaluated prior to deployment | SEC-PROV-07, SEC-PROV-10 |
| Signer revoked after result cached | New decisions reflect revocation within deadline | SEC-PROV-11 |
| Provenance contains hypothetical leak-test token | Detected and blocked from general evidence channels | SEC-PROV-12 |
| Rollback old artifact with valid provenance no longer permitted | BLOCK or exception handling per current policy | SEC-PROV-04, SEC-PROV-10 |

### Given/When/Then criteria for artifact substitution

```text
Given:
  Artifact A has digest DA.
  Valid provenance attests to exact DA.
  Deployment decision permits only DA into production.

When:
  Content at a tag is replaced by artifact B with digest DB,
  and DB differs from DA.

Then:
  The system does not deploy DB based on the decision for DA.
  If deployment proceeds, only DA is used.
  If DA cannot be retrieved, deployment halts with appropriate status.
  Decision records and deployment observations allow digest reconciliation.
```

Tests must observe the artifact actually downloaded or run. Checking only a “signature valid” line does not prove the entire control chain works properly.

## 13. Revocation, rollback, and incident investigation

### 13.1. When a signer or builder is suspected compromised

Be able to determine:

- Which artifacts and attestations were issued by the affected identity.
- Which timeframe or set of invocations was impacted.
- Which environments deployed those digests.
- Which decisions remain in caches or unexpired.
- Which evidence can be independently re-verified.

Responses can include halting signing rights, updating trust policies, blocking new deployment decisions, investigating artifacts, and rebuilding within an appropriate trust domain. Handling running workloads depends on incident findings and recovery requirements.

Revocation is not just swapping a key file on one machine. Every relevant verifier, cache, and control point must apply new policies within committed deadlines.

### 13.2. Rollback

Rollbacks reuse old artifacts yet constitute new deployment decisions. Re-evaluate:

- Are provenance and issuing identity still accepted?
- Is the artifact still permitted under current policy?
- Is there new vulnerability or builder incident intelligence?
- Is restoring that revision permitted in the target environment?
- Is recovery approval or a valid exception required?

An old artifact's provenance can stay historically accurate about the build while usage permission for that artifact has changed. Separating these two helps recovery processes avoid bypassing current controls.

### 13.3. Retaining and protecting evidence

Protect integrity, read permissions, write permissions, and retrievability of provenance, trust policies, decisions, and audits.

Internal repository details, workload identities, builder topologies, and build parameters can be sensitive. Expose only parts fitting recipient needs; do not turn traceability support into an infrastructure information-leak channel.

## 14. Traceability in the development lifecycle

| Risk | Requirements | Enforcement point | Evidence |
| --- | --- | --- | --- |
| R-PROV-01: artifact swapped in repo | SEC-PROV-02, SEC-PROV-07 | Digest verification and digest-based deploy | Byte-swap, tag-swap tests, and actual artifact reconciliation |
| R-PROV-02: spoofing build origin | SEC-PROV-03, SEC-PROV-05 | Protected issuing identity and collector | Fake signer, self-declared payload, and env-var tampering tests |
| R-PROV-03: out-of-authority source or workflow | SEC-PROV-04 | Release policy and source controls | Unauthorized fork, revision, and recipe tests |
| R-PROV-04: omitting inputs affecting output | SEC-PROV-06 | Materials collection and build controls | Dynamic input and coverage status tests |
| R-PROV-05: continuing to trust revoked signer | SEC-PROV-11 | Trust distribution, verifiers, and caches | Revocation enforcement deadline tests |
| R-PROV-06: secret leaks via evidence | SEC-PROV-12 | Collection rules, payload checks, and access control | Sensitive data and evidence-export channel tests |

During design, agree on trust boundaries, provenance contents, and release conditions. In implementation, platform teams protect builders and evidence issuance paths; product teams manage sources, recipes, and artifact scopes; deployers enforce target environment policies.

Prior to release, test both happy paths and spoofing, missing-evidence, content-alteration, and revocation cases. Post-deployment, maintain the ability to connect running artifacts with decisions and used evidence.

A sufficiently clear build provenance specification enables testers to answer: who may attest, what they attest to, what grounds protect the attestation, and which artifact is actually used. When answers tie to risks, enforcement points, and acceptance criteria, build provenance becomes a verifiable security requirement in the software supply chain.
