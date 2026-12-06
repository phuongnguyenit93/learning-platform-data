# Linking Provenance and Component Bills of Materials to Released Artifacts

## 1. Opening Scenario: Scanned, Signed, Yet Unsure What Is Deployed

The `team-commerce` team creates the `orders-api` service using an **Internal Developer Platform (IDP)** standard template. The pipeline runs Software Composition Analysis (SCA), generates a Software Bill of Materials (SBOM), builds a container image, and creates a provenance file describing the source commit and build workflow. The release is then tagged `v1.8.0`, pushed to the registry, and deployed to production.

Two days later, an advisory emerges for a library inside the image. The security team has three questions: **which libraries does the running image contain**, **from which source/build was that image produced**, and **do the SBOM/provenance evidence actually belong to the running image**? If the reports only name `orders-api:latest`, sit in an expired CI job, or were generated before the last rebuild, the organization cannot answer with certainty.

This is an **evidence-to-artifact binding** problem, not merely "run more scanners."

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP is designed as **an internal product** allowing developers to self-create services, provision resources, and deploy along *golden paths*, with a service catalog, templates, self-service APIs, guardrails, operations, and developer experience metrics. In the **Supply Chain Security** chapter, the platform must make **provenance** and **component bills of materials** a verifiable part of **every released artifact**, rather than two disconnected report files.

**Core principle:** you must prove that **this SBOM, this provenance, these check results, and this signature all describe the exact same set of artifact bytes released and deployed**, within a specific verification policy scope. An SBOM file existing does not mean it is accurate; signed provenance does not mean every dependency is safe; a release tag does not guarantee immutable content.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish artifacts, releases, digests, SBOMs, provenance, attestations, signatures, and policy decisions.
2. Design the identification chain **source revision → trusted build → artifact digest → evidence → promotion → deployed digest**.
3. Generate and govern SBOMs aligned with source, build environments, runtime artifacts, and individual architectures.
4. Verify provenance, signer identity, builder, subject digest, and trust roots within permitted scopes.
5. Choose approaches for attaching evidence to OCI artifacts or evidence stores, handling registry migrations/air-gapped environments.
6. Protect pipelines against artifact substitution, mutable tags, metadata swapping, and misapplying evidence from other builds.
7. Use evidence for admission, audits, inventory, vulnerability response, and self-service UX in an IDP.
8. Test and measure coverage, accuracy, and resilience of the evidence chain.

## 2. Semantics of Six Commonly Conflated Objects

| Object | What It Describes | What Not to Infer |
| --- | --- | --- |
| **Source revision** | Snapshot of code/config at an identifiable commit | Binary certainly corresponds to commit without build attestation |
| **Artifact** | Specific bytes: container image, package, binary, chart, or template bundle | Safe contents or trusted publisher |
| **Release** | Published product version with artifact set, release notes, and support scope | All artifacts in the release share one digest or are deployed |
| **SBOM** | Software components and relationships recorded by a tool/author | Complete inventory, zero CVEs, or compliant licenses |
| **Build provenance** | Claims/evidence about source, builder, workflow, and build process | Source/build contains no malicious code |
| **Attestation/signature** | Mechanism binding a statement or digest to a verifiable signing identity | Signer automatically belongs to trust policy or statement is always true |

**Policy assessment** is a seventh object worth recording: it documents that at a specific time, a set of evidence for an **exact artifact and environment** passed or failed specific rules. This is a **conditional decision**, not a permanent property of the artifact.

### Example of a Properly Scoped Statement

> Artifact `registry.example.internal/team-commerce/orders-api@sha256:…` was built from the specified commit by an approved builder; has an SBOM bound to that digest; release checks under policy version 7 PASSED at evaluation time. Production deployment must still verify permissions, revocations, and deployment-time policy.

This statement is far more accurate than "the image was scanned so it is safe."

## 3. Forming a Linked Graph, Not a Folder of JSON Files

Supply chain information is **a relational graph**. Every edge needs an identifying key and an evidence source.

~~~mermaid
flowchart TD
    SRC["Repository + immutable commit"] --> BUILD["Trusted build workflow / builder identity"]
    INPUT["Dependency resolution + build inputs"] --> BUILD
    BUILD --> OUT["Artifact digest A"]
    OUT --> SBOM["SBOM: subject A"]
    OUT --> PROV["Provenance: subject A"]
    OUT --> SCAN["Scan result: subject A"]
    OUT --> SIGN["Signature / signed attestations"]
    SBOM --> DEC["Release policy assessment"]
    PROV --> DEC
    SCAN --> DEC
    SIGN --> DEC
    DEC --> REL["Release manifest / catalog"]
    OUT --> REL
    REL --> PROMOTE["Promotion by digest"]
    PROMOTE --> ADM["Environment admission: reverify"]
    ADM --> DEP["Deployment observed digest"]
    DEP --> INVENTORY["Service catalog + runtime inventory"]
~~~

**Not every arrow on the diagram requires a separate microservice.** Evidence can be stored as OCI referrers, in an artifact store, or in a relational database. At minimum, however, every link must answer:

- **Subject**: which artifact does this evidence describe?
- **Issuer/producer**: who generated the evidence and how?
- **Integrity**: could the evidence have been altered or swapped?
- **Scope**: which environments/capabilities are these check types sufficient for?
- **Time**: when was it generated, signed, and evaluated?
- **Verification**: who/where verifies it, against which trust roots/policies?
- **Consumption**: which releases, deployments, and services actually used the artifact?

Without a subject digest, even a properly formatted SBOM can be attached to the wrong image.

## 4. Artifact Identity: Name, Version, and Digest Serve Three Different Purposes

An artifact can be referenced by repository name, tag/version, or digest:

~~~text
registry.example.internal/team-commerce/orders-api
registry.example.internal/team-commerce/orders-api:v1.8.0
registry.example.internal/team-commerce/orders-api@sha256:<digest-of-artifact>
~~~

In this example, `<digest-of-artifact>` is explanatory notation, **not a usable digest**.

| Identifier | Serves | Weakness |
| --- | --- | --- |
| Repository/package name | Discovery, ownership, access control | Does not pinpoint a specific build |
| Semantic version | Release notes, compatibility, user support | Tag/version can be overwritten if unpinned |
| Git branch/tag | Convenient source selection | Reference can move |
| Commit hash | Lookup for source snapshot | Does not prove artifact was built from that snapshot |
| Content digest | Binds exact **bytes** via cryptographic hash | Does not itself prove publisher, build, or safety |
| Release ID | Groups multiple artifacts, metadata, and release policies | Must explicitly list child digests |

**Never use `latest` or `stable` as the final binding key for SBOM/provenance.** When tags move, reports can point to different contents. Versions are how humans name releases; **digests are the anchor of content evidence**.

### Correctness of Digests

A `sha256` digest is computed over a **specific object and byte representation**. Do not hash a Dockerfile and treat it as the image digest. In OCI, an object may be an index or a manifest; one object's digest does not substitute for another's.

## 5. OCI Container Images: Index, Manifest, Config, and Layers Are Related Yet Have Distinct Digests

A multi-platform image can be published via an **OCI image index** pointing to multiple per-architecture image manifests, each referencing config and layer blobs.

~~~mermaid
flowchart TD
    IDX["Image index digest I"] --> AMD["linux/amd64 manifest digest A"]
    IDX --> ARM["linux/arm64 manifest digest B"]
    AMD --> C1["Config + layers for amd64"]
    ARM --> C2["Config + layers for arm64"]
    IDX --> REL["Release-level evidence subject I"]
    AMD --> SA["Platform SBOM subject A"]
    ARM --> SB["Platform SBOM subject B"]
~~~

Decisions to make early:

- Does a release use the **index digest** to represent a multi-platform product or individual manifest digests?
- Does the SBOM cover the **entire index**, each platform, or a set of artifacts?
- Does the admission verifier check the index, the manifest selected to run, or both per policy?
- Which **deployed reference and resolved manifest digest** does runtime inventory record?
- If an image supports only one architecture, can the model be simplified without confusion?
- When adding `arm64`, are new builds/releases and evidence produced or are old ones reused?

**An `amd64` SBOM must not be assumed to cover `arm64`.** OS packages or binaries can differ. A signature bound only to the index may suffice for certain identity decisions, yet **does not prove component details of individual manifests** unless policy/evidence explicitly states the scope.

## 6. When to Generate an SBOM: Before or After Build?

Distinguish **four different scopes**.

| Inventory Type | Subject | May Contain | Does Not Necessarily Contain |
| --- | --- | --- | --- |
| **Source SBOM** | Source repo/revision | Package manifests, lockfiles, module references | Actual packages inside the image |
| **Build environment SBOM** | Toolchain/runner/build image | Compilers, build plugins, tool dependencies | Only runtime dependencies |
| **Artifact/runtime SBOM** | Final image/package/binary | Runtime libs, OS packages, files/binaries | Tools stripped during multi-stage builds |
| **Deployment inventory** | Running service | Deployed digests, sidecars/agents/config resources | Every dependency from source/build stages |

You cannot pick one SBOM type and claim it answers every question. **Artifact SBOMs** are central here because they must bind to **released bytes**. Still, build-time dependencies matter for compiler/toolchain attacks; a separate SBOM or provenance materials record may be needed.

### Multi-Stage Build Difference Example

A Dockerfile builds Node.js with dev tools in the first stage, copying minimal outputs to the runtime stage. An SBOM generated from package manifests may include test/build dependencies; an SBOM scanning the final image may exclude them while including OS libraries carried by the base image.

The two outputs **do not necessarily contradict each other**. They are assertions about **two distinct subjects/scopes**. The IDP must label scope clearly so reviewers neither demand source-only packages appear in runtime images nor overlook build environment risks.

## 7. SPDX and CycloneDX: Use Exchange Standards, Yet Define Quality

**SPDX** and **CycloneDX** are widely used SBOM formats. Each ecosystem has its own modeling conventions and features; choose formats based on tooling, policy, subjects, and interoperability. Do not assume every version or converter preserves all relationships completely.

### Content Elements to Understand

- SBOM document identity: format/spec version, generation time, creator/tool.
- **Subject**: root artifact or package described by the inventory.
- Component identity: name, version, package ecosystem, identifiers.
- Hashes or integrity metadata when provided by trusted sources.
- Dependency/relationship edges.
- License metadata and origin details when available.
- Scope/coverage evidence and unknown components.
- Explicit links to artifact digests or release manifests.

### Package URL (purl), CPE, and bom-ref/SPDXID Do Not Replace Artifact Digests

| Identifier | Role |
| --- | --- |
| **purl** | Identifies a package in a specific ecosystem/version with standard syntax |
| **CPE** | Product/platform identifier in some advisory systems; matching can be ambiguous |
| **CycloneDX bom-ref** | Internal reference among components within a BOM |
| **SPDXID / element identifier** | References elements and relationships within an SPDX document |
| **Cryptographic file/hash** | Binds content of the hashed object per algorithm |
| **OCI digest** | Identifies a specific OCI manifest/index/blob |

When referencing vulnerability advisories, record **package matching confidence**. An approximate CPE or package-name match does not constitute proof that runtime carries an exploitable component.

## 8. Simplified SBOM Example and Its Scope

The snippet below illustrates **information fields to think through**, not a complete CycloneDX/SPDX document for production tools:

~~~json
{
  "format": "illustrative-sbom",
  "schemaVersion": "1",
  "documentId": "sbom-orders-api-release-180",
  "subject": {
    "artifactType": "oci-image-manifest",
    "repository": "registry.example.internal/team-commerce/orders-api",
    "digest": "sha256:REPLACE_WITH_REAL_DIGEST",
    "platform": "linux/amd64"
  },
  "generatedAt": "2026-12-01T08:00:00Z",
  "generator": {"name": "approved-image-sbom-generator", "version": "example"},
  "components": [
    {"id": "pkg-1", "name": "example-runtime", "version": "1.2.0", "type": "library"},
    {"id": "pkg-2", "name": "example-os-lib", "version": "4.1", "type": "os-package"}
  ],
  "relationships": [
    {"from": "root-image", "to": "pkg-1", "type": "contains"},
    {"from": "root-image", "to": "pkg-2", "type": "contains"}
  ],
  "coverage": {"scope": "final-runtime-image", "completeness": "tool-dependent"}
}
~~~

Package names and versions are **hypothetical**; the digest string is an **invalid placeholder**. Real implementations should emit SBOMs via tools supporting standard formats, attach real digests, and validate against the corresponding schema.

### Confusing "Complete" with "Unknown"

If a scanner does not recognize a custom-built binary, it may omit it or list only a raw file. Never record `100% complete` without a method to verify coverage. Explicitly note limitations: dynamic linking, binary vendoring, language packages, generated code, transitive dependencies, or runtime-downloaded artifacts.

## 9. Techniques for Generating SBOMs for the Exact Artifact

A practical workflow:

1. Build the final image/package in a **trusted build environment**.
2. Retrieve the actual output digest from the registry/build output.
3. Generate the SBOM **on the exact artifact or reconcilable object**; if generated from source, record a separate scope.
4. Validate SBOM syntax/schema.
5. Verify root/subject metadata links to the exact digest and artifact type.
6. Compare the inventory against dependency lockfiles/build outputs where useful to spot coverage gaps.
7. Record SBOM generator version, timestamp, and input scope.
8. Protect SBOM integrity (signature/attestation/evidence store per policy).
9. Store SBOMs lookup-capable by digest beyond the lifetime of CI jobs.
10. Include **SBOM references** in release manifests, the portal, and APIs.

### Avoiding Two Confusions

- **An existing SBOM** does not guarantee accurate or complete package enumeration.
- **A digest-bound SBOM** does not prove it came from a trusted pipeline; verify **producer identity and SBOM/evidence integrity**, especially when used for admission decisions.

A useful check: for the same digest, different tools can report different component counts. Policies should not hastily declare one tool wrong based solely on count differences; consider **scope, detection strategy, and component identification**.

## 10. Provenance: "Who Built It," "From Where," and "By Which Process"

Build provenance supplies information linking an artifact to its **source and build environment**:

- Source repository and **immutable commit/revision**.
- Applied workflow or build definition.
- Builder identity and build platform trust boundary.
- Declared or observed inputs/materials/dependencies per format.
- Build invocation/environment metadata within provided limits.
- Output subject: **artifact name and digest**.
- Attestation producer, signature, and identity claims.
- Verification timestamp/source and policy version.

### Do Not Infer Provenance from Image Names or Labels

Image `orders-api:v1.8.0` has label `org.opencontainers.image.revision=a1b2c3`. That label is useful for lookup, yet if a builder can arbitrarily set it, it **does not prove** the image was built from that commit. You need **evidence issued by a trusted builder**, bound to the digest, with verified signatures/identities.

### Do Not Equate Repository Trust with Builder Trust

A repo with strong branch protection still carries risk if the build worker can fetch dependencies from uncontrolled sources. Conversely, a validly identified builder may be asked to build unreviewed source. Policy must evaluate **both source identity/revision and builder/workflow** according to risk level.

## 11. Attestation: A Structured Statement About a Subject

A common model is the **in-toto Statement**, carrying a subject and a predicate; **SLSA provenance** is a structured provenance format suited to specific ecosystems. Attestations let machines understand **what statement is made, about which artifact, and by whom**, rather than attaching human-only PDFs.

**Illustrative example** of a statement-like structure, incomplete for real verification:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.internal/team-commerce/orders-api",
      "digest": {"sha256": "REPLACE_WITH_REAL_64_HEX_DIGEST"}
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.internal/build/container",
      "externalParameters": {
        "sourceRevision": "commit-abc123"
      },
      "resolvedDependencies": []
    },
    "runDetails": {
      "builder": {"id": "https://builder.example.internal/approved-release"}
    }
  }
}
~~~

**This is neither a complete SLSA provenance nor real evidence**: digest, buildType, revision, and omitted fields are placeholders. In real deployments, use official generators/verifiers matching the predicate version, rather than hand-crafting JSON and calling it verified provenance.

### What Verifiers Must Check

1. Envelope/signature or integrity-protecting channel of the attestation.
2. Trust root and signer/attester identity.
3. `_type` and `predicateType` match policy-accepted formats.
4. **Subject digest matches the artifact under evaluation**.
5. Builder identity/workflow/source repo belong to the allow policy for the capability/environment.
6. Mandatory predicate attributes are present and semantically valid.
7. Evidence is not revoked or violating version policy.
8. Final decision records scope, timestamp, and audit.

**Reading JSON and seeing a valid `builder.id` string is not provenance verification.** You must verify the statement's authenticity and the issuer's authority.

## 12. Artifact Signatures and Attestation Signatures Are Not the Same

You may encounter:

- **Artifact signature**: signs a content digest or artifact descriptor under a chosen mechanism.
- **Attestation signature**: protects an SBOM/provenance/policy assessment statement bound to a subject.
- **Release manifest signature**: protects the list of artifacts/evidence refs for a release.
- **Repository commit/tag signature**: pertains to source/change history.

Signatures are **not interchangeable** unless policy defines sufficiently strong relationships. A signed commit does not prove a matching image; a signed image does not prove an SBOM lists accurate packages; a signed SBOM does not guarantee runtime runs that exact image.

### Three Conditions Before Accepting a Signature

| Condition | Question |
| --- | --- |
| **Cryptographic validity** | Does the signature match the message/digest it protects? |
| **Identity trust** | Does the signer/issuer/key belong to policy for this artifact type and scope? |
| **Semantic binding** | Does the signed message bind the **exact artifact, release, and workflow** needed? |

If any of the three is missing, "signature verified" can mislead. A portal `PASS` must specify **which checks succeeded**, rather than implicitly guaranteeing the entire chain.

## 13. Signing Workflows and Trust Roots

A signing system may use managed keys, KMS/HSM, short-lived certificates from workload identity, or equivalent mechanisms. Choose the approach according to the organization's trust model.

### Designing Builder/Publisher Identities

- Use release pipeline workload identities constrained by repo/ref/workflow.
- Avoid long-lived private signing keys sitting in repositories or shared across all CI jobs.
- Separate jobs handling untrusted pull requests from jobs holding publish/signing rights.
- Control who can alter build workflows, issuer trust policies, and registry permissions.
- Maintain key/certificate rotation and revocation plans.
- Record provenance of the **release path** itself, not just application code.
- Test verifiers at release/admission time, not only right after the pipeline signs.

### If Using Keyless Systems

Short-lived certificate signing can reduce long-lived private key management, yet **does not eliminate verifying identity, issuer, timestamp/trust evidence, and policy conditions**. Never accept every keyless signature by default.

Not every developer needs to understand trust root internals. The IDP should enforce them automatically and explain blocks clearly: "Artifact is signed, but the publishing identity is not on the production allowlist."

## 14. Binding Evidence Precisely to the Subject Digest

A simple illustration:

~~~text
Image digest A
  +-- SBOM subject A          PASS
  +-- Provenance subject A    PASS
  +-- Signature on A          PASS
  +-- Policy assessment A     PASS

Image digest B
  +-- SBOM subject A          NOT APPLICABLE
  +-- Provenance subject A    NOT APPLICABLE
  +-- Signature on A          NOT APPLICABLE
~~~

If the source commit matches yet build B differs by a single byte, B has a **different digest** and must be evaluated against evidence bound to B. Never "move" an SBOM/attestation from A to B merely by renaming files.

### Checking in Both Directions

**Artifact → evidence:** query the registry/evidence store by digest and verify all corresponding subjects/evidence.

**Evidence → artifact:** inspect which digest the evidence points to, locate those exact bytes, and reconcile against the registry or running resources.

In either direction, never treat a URL to a report file as cryptographic binding evidence. URL content can change; verifiable digests/signatures/references are required.

## 15. Releasing by Digest, Not by Scan Results of Mutable Tags

Unsafe sequence:

1. Scan image `orders-api:release-candidate`.
2. Generate an SBOM for the content at that moment.
3. Record `PASS` in CI.
4. Another job pushes new content to the same tag.
5. GitOps pulls the tag and deploys digest B.

**Digest A's PASS result does not apply to B.** This is a *time-of-check/time-of-use (TOCTOU)* flaw.

### More Reliable Sequence

1. Build final artifact, compute/retrieve **digest A**.
2. Generate SBOM/provenance/scan evidence with **subject A**.
3. Verify integrity, signer, and policy for A.
4. Fix the release manifest with `artifactDigest=A`.
5. Promote by referencing A, without rebuilding under the same name.
6. Admission or deployment controller verifies **actual digest A** at consumption time.
7. Runtime inventory records the actual applied digest.
8. If the build changes, create digest B and a new evidence chain.

A tag may continue existing as a **friendly alias**, but must never replace the subject key of evidence.

## 16. Where to Store Evidence: Same Registry or Separate Metadata Store?

No single deployment choice fits every IDP. What matters is **digest-based retrieval, integrity, and retention**.

| Option | Advantages | Risks/Conditions |
| --- | --- | --- |
| **OCI artifacts/referrers** attached to images | Natural for container registries; queryable by subject | Registry/copy tools must support and preserve referrer graphs |
| **Separate evidence store** | Uniform across many artifact types and retention rules | Needs its own subject digest keys, signers, and integrity |
| **CI artifact storage** | Easy initially | CI jobs expire, URLs unstable, linkage easily lost during promotion |
| **Release manifest with evidence refs** | Bundles multi-artifact releases, easy to audit | Refs must be immutable and verifiable; do not trust self-declared manifests |
| **Source repository** | Convenient for reviews | Does not guarantee SBOM matches final built artifact |

A solid architecture may **combine** OCI referrers to bind evidence to images, a release metadata store for querying, and archival storage with proper retention. Duplicating every byte is unnecessary when reliable content-addressed storage exists.

### OCI Referrers and Related Artifacts

In the OCI ecosystem, an artifact can reference a **subject** that is a manifest/index digest. Registry discovery/referrers mechanisms help locate related documents. Copy, cleanup, and retention tools must be tested: **copying an image does not automatically mean SBOM and provenance referrers were copied**.

Where registries or tooling lack full support, use alternative storage/retrieval approaches, but **never drop the subject digest binding**.

## 17. Release Manifest: Packaging Outputs and Evidence into One Release Unit

A release may combine images, Helm charts, config bundles, plugins, templates, and multi-platform variants. Maintain a **release manifest/bill of release** listing the **set of immutable artifact references** and evidence links.

**Hypothetical** model example:

~~~yaml
apiVersion: idp.example.internal/v1
kind: ReleaseRecord
metadata:
  releaseId: orders-api-1.8.0
  serviceRef: team-commerce/orders-api
spec:
  source:
    repository: https://git.example.internal/team-commerce/orders-api
    revision: commit-abc123
  artifacts:
    - id: runtime-image-index
      kind: oci-image-index
      repository: registry.example.internal/team-commerce/orders-api
      digest: "sha256:REPLACE_WITH_VALID_DIGEST"
      evidence:
        sbom:
          ref: "evidence://sbom/orders-api-index-180"
          subjectDigest: "sha256:REPLACE_WITH_VALID_DIGEST"
        provenance:
          ref: "evidence://provenance/orders-api-180"
          subjectDigest: "sha256:REPLACE_WITH_VALID_DIGEST"
        signature:
          ref: "evidence://signature/orders-api-180"
          subjectDigest: "sha256:REPLACE_WITH_VALID_DIGEST"
    - id: deployment-chart
      kind: helm-chart
      digest: "sha256:REPLACE_WITH_CHART_DIGEST"
      evidence:
        provenance:
          ref: "evidence://provenance/orders-chart-180"
  assessment:
    policyId: standard-service-release
    policyVersion: "7"
    decision: PASS
    evaluatedAt: "2026-12-01T08:15:00Z"
~~~

**This is an example schema; URIs and digests are fictional and cannot be deployed.** Real implementations must declare **manifest identity/integrity** and a signed release record if the manifest drives release decisions.

### Do Not Sign an Ambiguous Manifest

If a release manifest only records `image:orders-api:v1.8.0` without a digest, the record does not prove which version was evaluated. If the manifest carries digests yet lacks integrity protection, anyone with metadata edit rights could swap artifact/evidence pairs. Records therefore require **immutable data and validation at every consumption**.

## 18. Multi-Architecture Releases: Do Not Lose Coverage Behind a Single Index Signature

Suppose `orders-api` is built for `linux/amd64` and `linux/arm64`. Runtime images per architecture may hold different packages and binaries. Design transparent **evidence coverage**:

| Subject | Appropriate Evidence | What Can Be Asserted |
| --- | --- | --- |
| Index digest I | Release-level provenance/signature and manifest inventory | Which index was released |
| Manifest digest A | SBOM + scan for amd64, matching attestation | Components/known vulnerabilities of the amd64 image |
| Manifest digest B | SBOM + scan for arm64, matching attestation | Components/known vulnerabilities of the arm64 image |
| Source commit C | Source SAST, secret scan, and review evidence | Which checks ran on source C |
| Deployed workload D | Runtime observed index/manifest digest | Which image a node/workload actually pulled |

A release-level summary can aggregate results from A and B, yet must state **which architectures are covered and which lack evidence**. If admission checks only the index signature while runtime pulls an unscanned manifest B, policy must consciously permit or block that.

### Platform Expansion Scenario

Today a release ships amd64 only. Tomorrow arm64 is added under the same semantic version; the new index digest and new evidence must be evaluated. Never blindly reuse amd64's `SBOM_PASS` for the new platform.

## 19. Same Source Commit, Yet Two Builds Need Not Be Identical

Rebuilding from the same commit can yield different artifacts because:

- Lockfiles/dependency registries changed or resolution was unpinned.
- Base image tags changed digests.
- Build timestamps or build metadata differ.
- Toolchains/compilers/build plugins changed.
- Nondeterministic file ordering/compression or generated outputs.
- Build secrets/feature flags/environment differences.
- Runner compromise or uncontrolled dependencies.

**Reproducible builds** are a strong goal where achievable; independent builds producing identical bytes boost confidence, though not every current workflow is fully reproducible.

### Using the Concept Correctly

- Provenance **records** inputs and the build process at the actual assurance level.
- Artifact digests **identify outputs**.
- Reproducibility tests raise assurance, yet **do not replace** signers/identities/policies.
- If a rebuild yields a different digest, **separate evidence is required** for the new digest, even from identical source.
- Pin dependency sources and versions to reduce unexpected variance.

Never claim a build is reproducible merely because the application version did not change.

## 20. Choosing Check Scopes by Artifact Type

| Artifact | Evidence to Consider | Key Nuances |
| --- | --- | --- |
| **OCI image** | Final-image SBOM, scan, provenance, signature | Index/manifest, OS packages, runtime deps |
| **Language package** | Package SBOM, dependency/lock metadata, provenance, signature | Package registry identity and install scripts |
| **Executable/binary** | Best-effort SBOM, provenance, hash/signature | Static/dynamic libs can be hard to detect |
| **Helm chart** | Chart digest, source/build provenance, config/IaC policy | Chart can reference separate image digests |
| **Terraform module** | Module source/version, provider dependencies, policy results | Plan/apply context and cloud effects |
| **Service template** | Bundle digest, provenance, dependency/hook assessment | Must also scan **generated repos** after scaffolding |
| **Backend plugin** | Package/image SBOM, provenance, permissions attestation | Runtime API scopes, isolation, egress |
| **Integration connector** | Adapter binary/package, provenance, OAuth/webhook policy | Host identity, token scopes, and exchanged data |

**An artifact can reference other artifacts.** For instance, a Helm chart may be signed while the image it deploys is unverified. Link **chart digest → declared image digest → actual deployed image digest** and check each object under policy. Never infer every image is signed merely because the chart is signed.

## 21. Trustworthiness of Scanners/Generators Is Also a Link in the Chain

If an SBOM generator runs in an untrusted job, an attestation producer can be modified by users, or scan results are stored in editable artifacts, gates can be bypassed with **forged evidence**.

### Rules for Protecting Evidence Generation

1. Run evidence-generation steps in CI/build environments with governed identities.
2. Pin/govern versions of scanners, SBOM generators, signing tools, and reusable workflows.
3. Isolate secrets and signing permissions from jobs running unreviewed PR code.
4. Ensure `SBOM/provenance/scan` outputs bind to the **exact inspected subject artifact**.
5. Prevent other jobs from overwriting evaluated evidence files without creating a new revision.
6. Store evidence via content-addressed references or equivalent integrity controls.
7. Distinguish **scan completed with zero findings** from **scan did not run or failed**.
8. Verify evidence source/identity against trust policy during decisions.
9. Save scanner/ruleset/advisory data snapshots when historical re-evaluation is needed.
10. Maintain audits and decision revocation when a build/evidence producer is compromised.

A pipeline can emit a syntactically valid SBOM that **completely omits OS packages** because the tool lacked support for the image's OS. A signature cannot turn partial coverage into completeness.

## 22. Designing a Release Pipeline That Produces Evidence in the Right Order

A golden path should not require every service owner to figure out how to sign and attach SBOMs. The IDP can supply a **reusable release workflow** generating evidence by default while retaining permissions and policy in the backend.

### Reference Sequence

1. **Checkout** an immutable source revision from a verified repository and authorized workflow.
2. **Resolve dependencies** per lockfiles, registry policies, and managed build environments.
3. **Build** the artifact on a runner with proper identity, permissions, and provenance collection.
4. **Publish or stage** the artifact to obtain the real immutable digest; confirm byte identity.
5. **Generate SBOMs** from the artifact and additional scopes if policy requires.
6. **Scan** source/dependencies/final artifact, recording scope and coverage.
7. **Emit provenance** created by a trusted builder, bound to the subject digest.
8. **Sign** artifact/attestation per trust policy and protect evidence bytes.
9. **Re-verify** digest, signer identity, predicate, SBOM metadata, and policy.
10. **Record release** including digests, evidence refs, policy assessment, owner, and timestamps.
11. **Promote** the exact digest across environments without re-assembling under another tag lacking verification.
12. **Admission/reconcile** verifies at deployment time and records the actual digest in service inventory.

~~~mermaid
sequenceDiagram
    participant Git as Approved Git Revision
    participant CI as Trusted Builder
    participant Reg as Artifact Registry
    participant Store as Evidence Store
    participant Gate as Policy Verifier
    participant IDP as Release Catalog
    Git->>CI: Immutable revision
    CI->>CI: Build, collect build provenance
    CI->>Reg: Publish image by digest
    Reg-->>CI: Subject digest A
    CI->>Store: Publish SBOM, provenance, scan for A
    CI->>Gate: Evaluate A + signed evidence
    Gate->>Store: Fetch/verify subject and identities
    Gate-->>CI: PASS / BLOCK / REVIEW
    CI->>IDP: Record release A + refs + decision
    IDP-->>CI: Release record ID
~~~

The diagram does not imply all evidence is produced **after** the build. Some source scans occur earlier; only the **final evidence binding to the artifact digest** must be explicit and never guessed.

### Separating Privileges Across Stages

PR validation can run on lower-trust inputs with restricted read permissions. Signing and release jobs should use dedicated short-lived identities absent from untrusted PR jobs. Promotion jobs need target-environment deploy rights, yet should not rewrite source or forge provenance.

## 23. Illustrative YAML Workflow: A Contract Independent of CI Vendors

~~~yaml
# Pseudocode YAML: job/action names are examples, NOT a runnable pipeline.
workflow: idp-standard-release
version: "1"
inputs:
  serviceRef: team-commerce/orders-api
  sourceRevision: commit-abc123

jobs:
  verify-source:
    identity: read-only-pr-checker
    steps:
      - run-sast-and-secret-checks
      - resolve-approved-lockfile
      - check-dependency-and-license-policy

  build-artifact:
    requires: verify-source
    identity: trusted-release-builder
    steps:
      - fetch-immutable-source-revision
      - build-using-approved-toolchain
      - publish-content-addressed-artifact
    outputs:
      artifactDigest: resolved-by-registry

  produce-evidence:
    requires: build-artifact
    identity: trusted-attestation-producer
    steps:
      - generate-runtime-sbom-for-artifact-digest
      - perform-final-artifact-scan
      - emit-provenance-with-subject-digest
      - sign-artifact-and-attestations
      - publish-evidence-references

  release-gate:
    requires: produce-evidence
    identity: release-policy-verifier
    steps:
      - reverify-evidence-signatures-and-identity
      - require-evidence-subject-equals-artifact-digest
      - evaluate-policy-and-record-decision
      - publish-release-record-on-pass
~~~

**Actions only illustrate the concept.** When using GitHub Actions, GitLab CI, Tekton, Argo, Jenkins, or another platform, verify runner/job permission semantics and choose evaluated implementations. The `requires` syntax and fields above are not a CI standard.

### Invariants to Enforce with Tests

- Build jobs accept only identified source revisions.
- Evidence producers cannot alter the artifact after obtaining its digest.
- Policy gates check the subject of every SBOM/provenance/signature.
- Release records reference only approved artifact digests.
- Promotion steps cannot fetch a new mutable tag and assign an old PASS.

## 24. Release Assessment: A "PASS" Must Come with Conditions

A decision should not be a global boolean. It needs at least:

| Attribute | Contents |
| --- | --- |
| **Subject** | Artifact digest, artifact type, and (if applicable) platform |
| **Policy** | Policy ID/version and environment/capability scope |
| **Evidence set** | SBOM, provenance, signature, scans, checks, and references |
| **Verifier** | Identity/trust roots and tool/policy versions |
| **Time** | Evaluation timestamp, validity/freshness window |
| **Decision** | PASS/BLOCK/REVIEW/UNKNOWN or published status |
| **Reason codes** | Passing, missing, and failing rules |
| **Exceptions** | Scope, approver, expiry if permitted by policy |
| **Actor/ownership** | Who requested, who signed, who holds promote rights |
| **Audit/correlation** | Related operation ID, assessment ID, request ID |

Hypothetical record example:

~~~json
{
  "assessmentId": "assessment-rel-180",
  "subject": {
    "artifactKind": "oci-image-index",
    "repository": "registry.example.internal/team-commerce/orders-api",
    "digest": "sha256:REPLACE_WITH_REAL_DIGEST"
  },
  "targetEnvironment": "staging",
  "policy": {"id": "standard-service-release", "version": "7"},
  "evidence": {
    "sbomRefs": ["evidence://sbom/index180", "evidence://sbom/amd64-180", "evidence://sbom/arm64-180"],
    "provenanceRef": "evidence://provenance/rel180",
    "signatureRef": "evidence://signature/rel180"
  },
  "checks": [
    {"code": "SUBJECT_DIGEST_MATCH", "status": "PASS"},
    {"code": "PUBLISHER_IDENTITY_VERIFIED", "status": "PASS"},
    {"code": "PLATFORM_SBOM_COVERAGE", "status": "PASS"}
  ],
  "decision": "PASS",
  "evaluatedAt": "2026-12-01T08:15:00Z"
}
~~~

This is **illustrative data**: no real attestations exist, nor is it a deployed API. In production systems, `PASS` must be produced by the verifier **after reading real evidence**, never via client-submitted fields.

## 25. Promotion: Keep the Artifact Constant, Re-Evaluate Usage Scope

An artifact passing in staging is not automatically allowed in production. **Artifact identity** stays fixed, yet **policy and environmental context** differ.

~~~mermaid
flowchart LR
    A["Release digest A + evidence"] --> G1{"Staging policy"}
    G1 -- "PASS" --> STG["Deploy staging A"]
    STG --> TEST["Runtime/acceptance checks"]
    TEST --> G2{"Production policy + approval"}
    A --> G2
    G2 -- "PASS" --> PROD["Deploy production A"]
    G2 -- "BLOCK" --> REPAIR["Remediate / review"]
    PROD --> OBS["Observe actual deployed digest"]
~~~

### What Can Be Retained vs. What Must Be Re-Evaluated?

- **Retain:** content digest, build provenance, SBOM belonging to the same subject (if the artifact has not changed).
- **Re-evaluate:** production policy and permissions, vulnerability intelligence/freshness, revocations, required approvals, runtime constraints.
- **Do not auto-carry:** dev/staging-only exceptions, secret access privileges, backup requirements, or approvals from other environments.
- **If rebuilt:** new artifact digest and new evidence, even with the same tag or commit.

A common release strategy is **build once, promote by digest**; if an organization must rebuild per environment, the workflow must recognize distinct artifacts and establish separate evidence chains.

## 26. Admission: The Final Checkpoint Blocking Wrong or Missing Evidence

An IDP can integrate policy-as-code, image policies, GitOps controllers, or equivalent admission mechanisms. The **verifier at the point of consumption** must read the exact artifact/manifest to be used, rather than trusting an `approved` label stored in the portal.

### Conditions Worth Checking at Deployment Time

1. Actual image/Helm/package digest matches a valid release record.
2. Artifact signature and attestations match the **subject digest**.
3. Publisher/build identity and provenance satisfy environment policy.
4. Mandatory SBOM/scanning evidence is present with proper integrity and coverage.
5. Not revoked/suspended and no expired exceptions.
6. Deploy authorization, target service/environment, and manifest revision are allowed.
7. No drift altered the artifact reference after approval.
8. Additional runtime/IaC/network/secret policies still apply.
9. Decision carries audit and reason codes so operators/developers can fix issues.
10. Runtime inventory records the **actual running digest**, not only initial labels.

**Do not treat admission as merely "checking image signatures."** Each organization chooses verification depth, yet policies must make explicit what has been accepted and what is verified elsewhere.

## 27. GitOps: Merging a Commit Does Not Replace Release Evidence

In GitOps, a repository describes desired state. A PR might merely change an image reference or chart version; the controller then reconciles and rolls out.

### Trustworthy Flow

1. PR contains an **image/Helm digest** or a reference governed by a strict resolver.
2. PR check verifies **release evidence** and produces a plan/diff.
3. Reviewers inspect changes and risks per environment.
4. Merge records the approved desired revision.
5. GitOps controller re-checks policy/admission against the resolved artifact.
6. Runtime confirms the actual applied digest and READY/DEGRADED health.
7. IDP links **PR → desired revision → release assessment → deployed digest**.

### Commonly Misunderstood Scenario

A PR updating `orders-api:v1.8.0` merges cleanly, yet admission finds the image digest lacks mandatory provenance. Here:

- **PR state**: MERGED.
- **Release evidence**: insufficient for production.
- **Deployment operation**: BLOCKED/FAILED per contract.
- **Resource health**: the old version may remain READY; the new version has not rolled out.

The portal must not display "released to production" solely because Git merged. Release accuracy requires both **artifact evidence** and **runtime observation**.

## 28. APIs for Querying Evidence: Automation Without Scraping the Portal

An IDP API can expose the following capabilities (**illustrative** paths):

| Purpose | Hypothetical Endpoint | Considerations |
| --- | --- | --- |
| Find releases by service | `GET /v1/services/{id}/releases` | Permissions, pagination, owner |
| Inspect artifact by digest | `GET /v1/artifacts/{digest}` | Clear digest encoding and kind |
| List evidence refs | `GET /v1/artifacts/{id}/evidence` | Returns type, subject, issuer, verification status |
| View assessment | `GET /v1/assessments/{id}` | Policy version, reason codes, timestamp |
| Request verification | `POST /v1/artifacts:verify` | Clear idempotency or async semantics |
| View runtime deployment | `GET /v1/deployments/{id}` | Desired/observed digest and health |
| Find impacted services | `POST /v1/supply-chain/impact-query` | Scope/authorization, no cross-tenant leaks |

### Verification Request Example

~~~http
POST /v1/artifacts:verify
Authorization: Bearer <authorized-workload-token>
Content-Type: application/json

{
  "artifact": {
    "kind": "oci-image-index",
    "repository": "registry.example.internal/team-commerce/orders-api",
    "digest": "sha256:REPLACE_WITH_REAL_DIGEST"
  },
  "policyId": "standard-service-release",
  "targetEnvironment": "production"
}
~~~

Example verification output:

~~~json
{
  "verificationId": "verify-180-prod",
  "decision": "BLOCK",
  "artifactDigest": "sha256:REPLACE_WITH_REAL_DIGEST",
  "reasonCodes": ["MISSING_ARM64_SBOM"],
  "evidence": [
    {"kind": "provenance", "status": "VERIFIED"},
    {"kind": "sbom", "platform": "linux/amd64", "status": "VERIFIED"},
    {"kind": "sbom", "platform": "linux/arm64", "status": "MISSING"}
  ],
  "nextActions": [
    {
      "type": "REGENERATE_EVIDENCE",
      "label": "Add SBOM for arm64 artifact"
    }
  ]
}
~~~

Real APIs must not let clients define arbitrary trust policies. When verification takes time, return `202 Accepted` and an operation ID; **accepting a verify request differs from verify PASS**.

## 29. CLI/SDK: Commands and Outputs Must Be Auditable

The CLI is a useful interface for CI and power users, yet must never implement a different policy than the portal.

~~~bash
# Illustrative hypothetical commands; not an existing IDP CLI
idp artifacts inspect --digest <digest> --output json
idp artifacts evidence list --digest <digest>
idp artifacts verify --digest <digest> --environment production
idp releases get orders-api-1.8.0
idp deployments describe dep-42 --output json
~~~

The CLI should:

- Return exit codes consistent with policy conclusions and transport errors.
- Distinguish **FAIL, UNKNOWN, UNAVAILABLE**; never treat timeouts as PASS.
- Support JSON so scripts read `decision`, `reasonCodes`, and `assessmentId`.
- Display subject digest, policy version, verified signer identity, and links.
- Never print private keys/tokens or unnecessary sensitive evidence content.
- Support reading evidence details according to permissions.
- Avoid forcing browser login in CI; use scoped workload identities.
- Maintain versioning/compatibility policies for schemas/CLI output.

**Never let a script detect "PASS" by string-matching inside prose descriptions.** Use machine-readable fields per contract.

## 30. Service Catalog Experience: Prove Rather Than Just Pinning Badges

The catalog can display each service and release with an **easily inspectable origin trail**.

### What a Release Detail View Should Show

| Field | Example |
| --- | --- |
| Service and owner | `team-commerce/orders-api` / `team-commerce` |
| Release | `1.8.0` / release ID |
| Source revision | Commit and repository, permission-gated link |
| Build workflow | Trusted builder + workflow/revision |
| Artifact identity | Index/manifest digest, platform variants |
| SBOM | Format, creation date, coverage, permission-gated link |
| Provenance | Predicate type, builder/source, and verification status |
| Signatures | Signer identity and result, not merely "signed" |
| Policy assessment | Profile/version, PASS/BLOCK/REVIEW/UNKNOWN |
| Deployment | Environment, desired and actual digest, readiness |
| Lifecycle | Deprecated/revoked, available upgrade/rollback |
| Support | Runbook and owner for evidence failures |

Prioritize **actionable conclusions**: developers want to know if they can deploy and why. Detailed SBOM/provenance views should be expandable for specialists without forcing everyone to read raw JSON.

### Example Message

> **Insufficient evidence to deploy to production.** The release has provenance from an approved builder, but lacks an SBOM for the arm64 variant. Generate the SBOM from the exact image manifest digest, re-attach it to the release, and re-run verification. The artifact has not been deployed.

**Avoid:** "Security ❌" with no reason, or "100% secure" merely because a signature exists.

## 31. Common Evidence-Binding Errors and How to Respond

| Error | Consequence | Response/Recovery |
| --- | --- | --- |
| SBOM `subject=A`, deployed `B` | Evidence does not apply | BLOCK and generate/fetch evidence for exact B |
| Provenance missing source revision | Incomplete origin traceability | REVIEW/BLOCK per policy, attach attestation |
| Attestation signed by unknown identity | Fails trust policy | BLOCK; do not accept solely on valid signature math |
| Valid-format SBOM unusually empty | Possible missing coverage | Flag suspicious, verify generator/inputs |
| Mutable tag changed post-scan | TOCTOU | Pin digest, verify at consumption |
| OCI referrers not copied across registries | Lost evidence at destination | Copy/preserve and reconcile evidence, or use evidence store |
| Source-only SBOM claimed as runtime | Misassessed dependencies | Publish separate runtime SBOM |
| One SBOM for index yet actually amd64-only | Arm64 omitted | Declare coverage, generate SBOM for missing variant |
| Valid signature, disallowed issuer | Insufficient publisher identity | Identity policy blocks; review source if legitimate |
| Scan evidence expired | Old decision may be stale | Re-evaluate advisories/policies; do not fake new PASS |
| Evidence store unreachable | Insufficient data to conclude | `VERIFICATION_UNAVAILABLE`, retry/fallback per policy |
| Release manifest edited post-approval | Lost mapping integrity | Verify signed/immutable release records |
| Container runtime runs digest differing from desired | Deployment differs from approved build | Report drift, check actual digest and admission |
| Properly signed plugin expands runtime privileges | Uncontrolled risk increase | Permission diff + independent review |
| SBOM has unidentified components | Incomplete inventory | Disclose uncertainty, improve identification |

### Never Self-Fix by "Swapping the Subject"

If an SBOM was signed for A yet B is deployed, **never edit the SBOM's subject field to B** to slip past a gate. Determine B's actual contents and generate valid evidence, or deploy A under an active approval.

## 32. CVE Feeds Change: Old SBOMs Remain Useful for Re-Evaluation

An SBOM is a **snapshot of a component inventory** of an artifact at generation time. Advisories and security policies evolve afterward.

### When a New CVE Emerges

1. Verify advisory source and package identity/equivalence.
2. Locate affected components via digest-bound SBOMs/inventories.
3. Categorize versions, dependency paths, runtime exposure, and confidence.
4. Identify deployed workloads from artifact digests.
5. Cross-reference with service owners, data classes, and environments.
6. Recommend fixes/rebuilds/mitigations or time-bound exceptions per policy.
7. Generate new digests and evidence for patched artifacts.
8. Promote new versions, verify deployed digests and health.
9. Preserve decision history; do not overwrite old assessments with un-timestamped new verdicts.

**SBOMs do not always need regeneration when a new advisory appears** if the artifact has not changed and the SBOM is accurate. New vulnerability evaluations can run on the existing SBOM/digest. However, if an SBOM omitted components or had wrong tool mappings, produce an **evidence correction with its own provenance**, never silently editing signed reports.

### Distinguishing Three Timestamps

- **Artifact build time**: bytes were created.
- **SBOM/attestation generation time**: evidence was created/published.
- **Risk/policy evaluation time**: organization evaluates evidence against current advisory data and policies.

Never treat a PASS decision from six months ago as assurance an artifact remains unaffected by new CVEs.

## 33. Lineage: Locating Every Place an Artifact Was Used During an Incident

An IDP with a service catalog is the natural place to keep the **traceability trail from source to runtime**.

~~~mermaid
flowchart TD
    SRC["Source commit C"] --> ART["Artifact digest A"]
    ART --> SBOM["SBOM / provenance / assessment"]
    ART --> REL["Release R"]
    REL --> DEP1["Deployment staging"]
    REL --> DEP2["Deployment production"]
    DEP1 --> SVC["Service orders-api"]
    DEP2 --> SVC
    ART --> PR["GitOps desired revision"]
    SVC --> OWNER["Team ownership + support"]
    ISSUE["Advisory / trust revocation"] --> SBOM
    SBOM --> IMP["Impact query: digests → deployments → owners"]
~~~

### Key Linkage Fields

- `serviceId` and current owner in the catalog.
- `sourceRepository` and `sourceRevision`.
- `releaseId` with the list of artifact digests.
- `artifactDigest` and artifact kind/platform.
- `sbomRef`, `provenanceRef`, `signatureRef` sharing the subject.
- `assessmentId`, policy profile/version, decision/evaluation time.
- `deploymentId`, environment, desired/observed digest, readiness.
- `templateId/version/digest` to generated services where relevant.
- `revocation/incidentId` and remediation state per consumer.

**Never use tags as the sole join key.** When tags move, querying `image:latest` fails to prove which workloads ran the affected digest.

### Handling Delayed Data

The service catalog may lag behind live runtime. Impact queries should report **observation timestamp and source**, distinguishing "running per inventory" from "previously deployed." During incidents, reconciling against live clusters/providers may be required to confirm actual consumers.

## 34. Revoking Signers or Provenance: Protecting Released Versions

A build identity, signing key, or publisher can be compromised. Then the issue is not merely "a CVE in a dependency," but that **the attesting origin is no longer trusted**.

### Actions Required

1. Scope the incident: signer identity, trust root, workflow, time window, and related digests.
2. Temporarily block new releases/admissions relying on the suspect identity per incident policy.
3. Inventory artifacts signed/attested by that identity, both running and stored.
4. Assess likelihood of source, artifact, or evidence forgery/swapping.
5. Revoke or rotate credentials/trust roots while preserving operational continuity.
6. Rebuild/reattest necessary artifacts along a new trusted path, or verify independently if policy allows.
7. Promote/roll back to a **digest that remains trusted** and compliant with policy.
8. Confirm runtime actual digests alongside potential side effects.
9. Record decisions, scope, and audit evidence for incident closure.

**Not every artifact signed by a compromised key is necessarily malicious**, yet none can continue being trusted unconditionally. Policies need rules grounded in timestamps, evidence, and actual assurance.

### Old Signatures and Time

A signature may have been created before the key compromise occurred. Whether it remains acceptable depends on timestamps/trust evidence, the suspected compromise window, and policy. Never judge solely from a self-declared `createdAt` field inside JSON.

## 35. Storage, Retention, and Sensitive Data in Evidence

SBOMs and provenance can disclose **internal package names, private repository URLs, build parameters, source paths, and workload identities**, so protect them as internal assets.

### Requirements to Define

- **Retention:** how long evidence is kept relative to artifact lifetimes and audit requirements.
- **Integrity:** who can write, edit, or delete evidence; whether archival/immutable storage exists.
- **Access:** developers view summaries; security/operators access details per permissions.
- **Redaction:** never embed access tokens, private keys, passwords, or build secrets in predicates/SBOMs.
- **Garbage collection:** does deleting an image/tag purge referrers/evidence?
- **Portability:** do registry copies/mirrors preserve evidence relationships?
- **Incidents:** retain investigative evidence even when artifacts are revoked.
- **Deletion/offboarding:** govern data retention when services or teams leave the catalog.
- **Trust root versions:** preserve enough references to interpret historical decisions.
- **Time format:** UTC/ISO timestamps and time-source provenance when required.

A deep link `/artifacts/{digest}/sbom` must enforce authorization, never embedding long-lived tokens. Evidence stores must never become **secret dropboxes** containing full CI environment variables.

## 36. Registry Migrations, Mirrors, and Air-Gapped Environments

When moving artifacts from staging to production registries or copying to disconnected environments, an IDP can lose SBOM/provenance links if only image manifests are copied.

### Transfer Checklist

1. Identify subject artifacts and digests **before** transfer.
2. Copy artifacts together with referrers/attestations using tools/protocols that support them; or carry evidence in verified bundles.
3. Check digests at the destination registry. Never assume manifest format conversion preserves digests.
4. Verify evidence subjects match the exact destination digests.
5. If conversion changes the digest, follow policy for **derived artifacts** with fresh provenance/evidence rather than renaming subjects.
6. Verify signer identities, trust roots, and revocation status with available data.
7. For offline verification, declare the **freshness window** of trust/advisory data.
8. Admission at the destination records decisions and deployed digests.
9. Ensure garbage collection does not accidentally prune still-needed evidence.
10. Test recovery when mirroring fails partway through.

### Offline Does Not Mean Skipping Verification

An air-gapped verifier can validate signatures and many attestations offline if **trust roots/bundles** are sufficient and policy permits, yet may lack the latest revocations/advisories. When required data freshness is absent, outcomes must reflect **limitations**, never granting an unconditional `PASS`.

## 37. Case Study A: Same Tag, Different Digest After Inspection

**Context:** a pipeline builds `orders-api:rc`, scans it, and generates an SBOM for digest A. Another job edits the Dockerfile and rebuilds, pushing the new image to the same tag. GitOps deploys tag `rc`, actually pulling digest B.

### Broken Link

~~~text
Source commit C
    |
    +-- Build #1 → digest A → SBOM A → provenance A → PASS
    |
    +-- Build #2 → digest B → no SBOM/provenance for B
                                   |
                              Deployed B
~~~

A's `PASS` does not apply to B despite matching repository and tag.

### How to Fix

- Record and pass digest A as the immutable build output.
- Release records contain only A and evidence with subject A.
- If build B occurs, generate new SBOM/provenance/signatures for B.
- GitOps references the exact approved digest.
- Admission verifies actual digest, not merely commit/tag metadata.
- Store deployed digests in the service catalog for audits/incidents.

### Discussion Questions

1. If build B used the same source commit yet the base image tag changed, which provenance helps investigate?
2. Is signing `orders-api:rc` instead of the digest enough to stop tag mutation?
3. If tag A changes after PR approval, who must detect it and at which step?
4. Under what conditions can vulnerability triage decisions from A be reused for B, and which evidence cannot be reused?

## 38. Case Study B: Multi-Arch Release Missing arm64 SBOM

**Context:** release `orders-api:1.8.0` is an OCI image index I containing manifests A (amd64) and B (arm64). The pipeline generates an SBOM from the image resolved by an amd64 runner, yet portal metadata reports "SBOM available" for the entire release.

### Analysis

- The SBOM actually describes only A.
- Index I is a distinct subject from A, even though A belongs to the index.
- Production on arm64 can run B with OS packages different from A.
- Release policies must define **platform coverage**.
- An "SBOM available" label is insufficient to conclude full-index coverage.

### Redesign

| Check | Required Outcome |
| --- | --- |
| Resolve index | Know I and list of manifests/platforms |
| Generate SBOM | SBOM A and SBOM B, or proven equivalent coverage |
| Subject validation | Each SBOM points to its exact digest/scope |
| Scan | Assess packages/vulnerabilities per supported platform |
| Release record | List platform coverage and refs |
| Production admission | Enforce policy for the exact image/platform running |
| Inventory | Record observed manifest digest per workload/node where needed |

### Questions

1. Should production amd64 deployment proceed if SBOM B is missing? Which policy/scope governs this?
2. If only index I is signed, what else must be verified to trust individual manifests?
3. How do you avoid equating "has an SBOM" with "SBOM covers every architecture"?

## 39. Case Study C: Signed Template Producing Divergent Repositories

**Context:** `service-node-standard` version 2.1.3 is signed with full provenance. Upon using the template, the scaffolder resolves `latest` dependencies, fetches a script outside approved registries, and writes a Dockerfile with a mutable base image tag.

### Why Template Evidence Is Not Enough

The template artifact itself was verified, yet the **generated service** resolves dependencies/inputs at runtime. Two scaffolds at different times can produce **different source code and CI**. The **template bundle's SBOM** is not the **future container image's SBOM**.

### Chain to Persist

~~~mermaid
flowchart TD
    T["Trusted template digest T"] --> OP["Scaffold operation S"]
    INPUT["User inputs + pinned action/config"] --> OP
    OP --> REPO["Generated repository commit C"]
    REPO --> BUILD["Service build workflow"]
    BUILD --> IMG["Runtime image digest A"]
    IMG --> SB["Runtime SBOM subject A"]
    IMG --> PR["Build provenance subject A"]
    T --> LIN["Template lineage"]
    OP --> LIN
    REPO --> LIN
    IMG --> LIN
~~~

### Lessons

1. Govern hooks/remote dependencies right inside the scaffolder.
2. Save template ID/version/digest, filtered inputs, and operation ID.
3. Record the generated repository revision for auditing.
4. Scan/test generated repos and workflows.
5. When building images, generate SBOMs/provenance **for the new image** rather than reusing the template's SBOM.
6. If a template is revoked, locate generated services via lineage and build a remediation plan.

Never assume deleting a template from the catalog fixes services it already created.

## 40. Case Study D: Valid Provenance Yet Compromised Builder

**Context:** a release has an artifact signature, SBOM, and provenance bound to the exact digest. Later it is discovered the build runner identity was compromised for a time window, possibly building releases from unintended source.

### What to Verify

- Which signers/attestation producers were affected, over what timeframe?
- Could provenance have been forged or build inputs altered?
- Does the registry retain immutable artifact digests and publish audits?
- Which releases/deployed workloads were built by this builder?
- Is there independent build/review evidence from another trusted source?
- Could secrets/signing credentials have been exposed requiring rotation?
- How will revocation and admission handle running artifacts?

### Response

1. Temporarily halt the suspected compromised release path.
2. Revoke/rotate identities and limit blast radius per policy.
3. Query lineage builder → artifact digests → deployments.
4. Assess real impact and preserve investigative evidence.
5. Rebuild from clean source/runners, producing fresh evidence.
6. Test and roll out replacement digests, confirming actual runtime state.
7. Never call an artifact "safe" merely by re-signing a suspect artifact without verifying source/build.

**Validly signed provenance proves an assertion from an identity**, not that the identity was never compromised.

## 41. Technical Acceptance Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Build produces artifact digest A | SBOM/provenance/signature reference A with right type and scope |
| Release tag moves from A to B | B does not inherit A's PASS |
| SBOM has wrong root/subject | Gate BLOCKS/REVIEWS; never hand-edit subjects |
| Provenance subject differs from image | Verifier rejects |
| Attestation signature valid, unknown signer | Fails identity policy |
| Builder outside production allowlist | Production admission BLOCKS |
| SBOM exists without reliable package inventory | Coverage evaluated separately; not auto-PASS |
| Runtime SBOM lacks OS packages due to generator gap | Report scope/uncertainty and improve scan coverage |
| Image index has two architectures | Policy assesses platform evidence by scope |
| New architecture added | Generate/assess evidence for new manifest and index |
| Helm chart properly signed, image ref mutable | Policy inspects image reference and actual digest |
| CI generates SBOM yet fails to export from job | Release gate reports missing evidence |
| OCI referrer evidence not mirrored | BLOCK/fallback; never assume destination has evidence |
| Artifact bytes change on same-source rebuild | New digest and separate evidence |
| Release manifest edited post-approval | Integrity/version check blocks or forces re-evaluation |
| Signed SBOM violates producer policy | Not accepted as trusted evidence |
| Scanner outage | `UNAVAILABLE/UNKNOWN`, never fake PASS |
| New advisory appears | Re-evaluate artifact inventory against new data |
| Staging exception expired | Not usable for production or out-of-scope releases |
| Publisher/signing identity revoked | Re-evaluate affected digests and consumers |
| GitOps merge succeeds yet admission blocks | Deployment does not report READY |
| Runtime still runs old digest post-fix | Catalog/status reflects observed digest |
| Developer lacks permission to read provenance details | Summary permitted, details protected |
| CI token expires during verify | Explicit auth error; never flipped to PASS |
| Evidence store unreachable | Verifier reports unverifiable per fail-safe policy |
| Offline verifier holds stale trust data | Report freshness limits per policy |
| Source template revoked | Trace generated repos/services via lineage |
| Advisory impact query by purl | Package matches rated for confidence and mapped to digests |
| Replay old assessment for new release | Rejected when subject/policy context changed |
| Build job lacks attestation due to worker crash | Release gate catches missing evidence |
| Portal and CLI verify same digest/scope | Return identical backend decision and reason codes |
| Evaluated artifact garbage-collected by registry | History/evidence retention persists per policy |
| Container image copied across regions | Digests/referrers reconciled or handled as derived artifacts |

### Given–When–Then Criteria

**Given** a release manifest binds an SBOM and provenance to digest A, **when** deployment uses digest B, **then** backend/admission prevents using A's evidence to validate B.

**Given** an image index has amd64 and arm64, **when** policy requires SBOMs for all supported platforms, **then** the release gate PASSES only when every in-scope manifest has matching evidence.

**Given** the source commit is unchanged yet a build yields a new digest, **when** the new release is promoted, **then** SBOM/provenance/signature/assessment must bind to the new digest or meet a specific contract exception rather than copying old PASS verdicts.

**Given** a new package advisory is published, **when** security queries impacted services, **then** the platform traces from SBOM components to artifact digests to deployed workloads/owners, explicitly noting uncertainties and observation timestamps.

**Given** a builder signing identity is no longer trusted, **when** production admission receives an artifact signed by it, **then** policy enforces revocation/suspension rather than looking solely at cryptographic signature validity.

**Given** an SBOM scan tool reports 0 vulnerabilities yet SBOM generation failed, **when** the release gate evaluates, **then** missing evidence is not treated as PASS.

## 42. Operational and Developer Experience Metrics

| Metric | Suggested Definition | Question Answered |
| --- | --- | --- |
| **Artifact evidence coverage** | % of released digests with full profile-required evidence | Are releases missing SBOMs/provenance? |
| **Subject binding correctness** | % of evidence whose subject matches exact release digest | Are versions misbound? |
| **Platform coverage** | % of manifest/index variants with appropriate SBOMs/scans | Is multi-arch covered? |
| **Trusted provenance coverage** | % of artifacts with verified provenance from allowed builders/identities | Are build origins trustworthy? |
| **Verification pass rate by reason** | PASS/BLOCK/UNKNOWN and reason codes | Which rules catch real flaws vs. false blockers? |
| **Time to complete evidence** | From artifact build to completed evidence verification | Which release steps lag? |
| **Evidence lookup latency** | Percentile lookup time for SBOM/provenance by digest | Are incidents and UI queries fast? |
| **Missing referrer/mirror rate** | % of registry copies missing required evidence | Do promotions preserve evidence? |
| **SBOM quality indicators** | Unknown components, missing versions, unmatched packages | Is the inventory usable? |
| **Advisory-to-impact time** | From new advisory to consumer/owner list | Can we respond rapidly? |
| **Revocation propagation lag** | From revocation to admission/consumer updates | What is containment latency? |
| **Deployed digest reconciliation** | % of workloads whose observed digest matches release records | Is there drift or incomplete rollout? |
| **Developer remediation time** | From policy BLOCK to passing new evidence | Does feedback help self-remediation? |
| **False block/appeal rate** | Confirmed misclassifications by policy/generators | Is the experience too noisy? |

**Never use "number of SBOMs generated" as the sole metric.** A pipeline could generate 100 SBOMs with none bound to the deployed digest. Beyond coverage, measure **binding correctness, trust verification, and traceability**.

### Example Telemetry Event

~~~json
{
  "event": "idp.release.evidence_verified",
  "releaseId": "orders-api-1.8.0",
  "serviceId": "team-commerce/orders-api",
  "artifactKind": "oci-image-index",
  "artifactDigest": "sha256:REPLACE_WITH_REAL_DIGEST",
  "policyVersion": "7",
  "decision": "PASS",
  "verifiedEvidenceKinds": ["sbom", "provenance", "artifact-signature"],
  "platformCoverage": ["linux/amd64", "linux/arm64"],
  "verificationDurationMs": 820
}
~~~

This is sample telemetry schema only, not proof a real artifact was verified. Never log keys, tokens, source secrets, or full private repository metadata beyond minimum needs.

## 43. Maturity-Based Rollout Roadmap

### Level 1 — Start with a Golden Path That Has Clear Artifacts

Pick a service template producing container images. Identify service owner, source revision, actual digest, and registry. Ensure CI captures the post-build artifact digest and uses it for deployments instead of mutable tags.

### Level 2 — Generate Final-Artifact SBOMs and Store by Digest

Add an image SBOM generator with explicit version/coverage, validating schema and subject binding. Export SBOMs to durable storage, queryable from the service catalog via artifact digest.

### Level 3 — Add Provenance, Signatures, and Verifiers

Define trusted builder/publisher identities, emit exact-subject attestations, secure the signing path, and write policies verifying issuer/source/build workflows.

### Level 4 — Release Records and Policy Gates

Bind evidence to immutable release manifests, persist environment-scoped policy assessments, add PR feedback, APIs, and CLI for self-service diagnosis. Block missing/mismatched evidence at release gates.

### Level 5 — Promotion/Admission and Multi-Platform

Promote identical digests; verify artifacts at consumption points. Support OCI referrers/evidence stores, mirrors, multi-platform SBOMs, and observed runtime digests.

### Level 6 — Incidents, Continuous Re-Evaluation, and Experience

Link SBOM components to advisories and deployed inventory, support revocation/rotation, query impacted services, reduce false blocks, enrich remediation links, and track DX.

### Clear Ownership

| Role | Responsibility |
| --- | --- |
| **IDP product owner** | Release/evidence experience for developers |
| **Build platform owner** | Trusted builders, source/build links, and signing |
| **SBOM/scanner owner** | Generator versions, coverage, validation, quality |
| **Artifact registry owner** | Immutability, referrers, copy/GC/retention |
| **Policy/security owner** | Trust roots, verification, scopes, and revocation |
| **Capability/template owner** | Default golden paths, outputs, and generated-service lineage |
| **Service owner** | Release approvals, remediation, and runtime impact |
| **GitOps/deployment owner** | Promotion/admission and actual digest inventory |
| **Incident response** | Impact queries and recovery when evidence is suspect |

## 44. Checklist Before Releasing Artifacts with Provenance and SBOMs

- [ ] Artifact/release IDs are defined with immutable digests as the primary binding key.
- [ ] Source commits, image manifests/indexes, packages/charts, and deployed digests are distinguished.
- [ ] Release records list exact artifact types and digests, not solely mutable tags.
- [ ] Source checks bind to revisions; runtime SBOMs bind to final artifacts.
- [ ] SBOMs use supported formats/schemas, recording producer, timestamp, subject, component identities, and scope.
- [ ] Policies address completeness/unknown components and tool limitations.
- [ ] For multi-platform, index/manifests and per-architecture coverage are explicitly recorded.
- [ ] SBOM integrity/producer identity is protected proportional to risk.
- [ ] Provenance includes source revision, build workflow, trusted builder identity, and subject digest.
- [ ] Attestation signatures, issuers, identities, and predicates are checked by the verifier.
- [ ] Self-declared builder/source fields in JSON are never trusted on face value.
- [ ] Artifact signatures and attestation signatures are distinguished by purpose.
- [ ] Signing keys/trust roots have governance, rotation/revocation, and audits.
- [ ] Signing/publish jobs are isolated from untrusted PR code execution paths.
- [ ] Scan results carry subject, scanner version, coverage, and policy context.
- [ ] Policy decisions distinguish PASS/BLOCK/REVIEW/UNKNOWN with explicit reason codes.
- [ ] An SBOM/provenance for digest A cannot be used for digest B.
- [ ] Release manifests/evidence references have integrity and appropriate retention.
- [ ] Registry copies/mirrors do not silently drop referrers; reconciliation exists.
- [ ] Promotions operate by digest without silent rebuilds inheriting old verdicts.
- [ ] GitOps/admission verifies the exact digest consumed.
- [ ] Deployed inventory records desired/actual digests and independent runtime health.
- [ ] Service catalog traces source → artifact → evidence → deployment → owner.
- [ ] Template/service lineage records the template digest and version used.
- [ ] Plugins/integrations carry separate evidence plus permission/scope reviews.
- [ ] Mechanisms exist to re-evaluate new CVEs/advisories over existing inventory.
- [ ] Revocation and builder compromise have runbooks, impact queries, and replacement paths.
- [ ] Verifier outages, stale trust data, and missing SBOMs are reported honestly.
- [ ] Evidence storage never leaks tokens, private keys, or sensitive build parameters.
- [ ] APIs, CLI, portal, and PRs share the same subjects, policy decisions, and error codes.
- [ ] Tests cover tag mutation, multi-arch mismatch, evidence substitution, and GC/mirroring.
- [ ] Measure coverage, binding correctness, time to verify, time to impact, and developer recovery.
- [ ] Never market "signed/has SBOM" as an absolute safety guarantee.

## 45. Conclusion

**Linking provenance and component bills of materials to released artifacts** is not merely archiving two extra JSON files alongside CI outputs. It is designing **verifiable relationships** across source revisions, trusted builders, artifact digests, SBOMs, provenance, signatures, policy assessments, and actually deployed digests.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, this model belongs inside *golden paths* and self-service platform APIs so developers need not stitch tools together per service. The service catalog enables discovery and traceability, templates standardize pipelines, policies block wrong evidence at release/deployment gates, and operation history plus observability show what is actually running.

When every release carries **evidence bound to the exact bytes, exact origin, exact scope, and exact time**, platform teams can respond to advisories, vendor changes, rollbacks, certificate revocations, or incident investigations far faster. Developers get messages explaining clear causes, fix paths, and outcomes instead of an unverifiable badge. That forms the bedrock for a **secure software supply chain and reliable self-service experience**, governed as an internal product.
