# Software Bill of Materials — Specifying Verifiable SBOM Requirements

## 1. What is an SBOM and what problem does it solve?

A **Software Bill of Materials (SBOM)** is a structured inventory of software components within a defined scope, along with identifying data and the relationships between them. An SBOM helps answer: what components does a product have, which versions, where do they appear, and how are they related?

When notified that a library has a vulnerability, an organization needs to find the exact products, releases, and environments containing that library. Simply asking the development team “do we use this library?” can miss transitive dependencies, repackaged components, or a running image that differs from current source.

In the **Dependency and supply chain** chapter of module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, an SBOM is treated as a type of evidence serving security requirements. The goal is to turn the statement “every product must have an SBOM” into a concrete contract covering scope, completeness within scope, artifact binding, authenticity, testing, and operating procedures when information is incomplete.

After this lesson, learners need to know how to:

- Select the object and boundaries described by an SBOM.
- Specify identifying data, dependency relationships, and unknown fields.
- Bind the SBOM to the exact artifact rather than only a product name or Git commit.
- Separate SBOM verification from vulnerability scanning, impact assessment, and release approval.
- Design acceptance criteria, retention, access control, and evidence update workflows.

Component IDs, advisories, thresholds, and schemas in this lesson are learning examples. They do not describe a real vulnerability or mandatory rules for every organization.

## 2. What does an SBOM prove and what is still missing?

An accurate SBOM aids in tracing components within a defined object. Its reliability also depends on the generation method, observation scope, data sources, and verification against actual software.

| Evidence/concept | Primary question | Does not by itself prove |
| --- | --- | --- |
| SBOM | Which components does the object contain or depend on? | That all components are safe, fully declared, or currently executing |
| Manifest/lockfile | Which dependencies did the build tool declare or resolve? | That the final artifact contains only those dependencies |
| Artifact-derived SBOM | What did the tool identify inside the analyzed object? | That the tool saw every transformed, statically linked, or dynamically loaded component |
| Vulnerability scan report | Which components matched which vulnerability data at scan time? | That no unknown vulnerabilities remain, or that every finding is exploitable |
| Build provenance | By what process and inputs was the artifact created according to evidence? | That the component list is definitely complete or that code lacks malicious behavior |
| SBOM signature/attestation | Data is bound to a signing identity per a verified mechanism | That the signer is trusted by the organization, or every claim in the document is true |
| VEX/impact assessment | Within the stated scope, how is the vulnerability assessed to impact it? | That other versions, configurations, or artifacts are unaffected |
| Deployed software catalog | Which artifact and components is an instance/environment running? | That an old build's SBOM accurately describes current runtime state |

VEX in this lesson refers to vulnerability impact assessment information, managed as separate evidence with scope, source, and validity conditions. Do not use an unsubstantiated “not affected” status to strip dependency traces from an SBOM.

License data can support software usage obligation management processes. Having a license name in an SBOM does not by itself conclude the product meets all obligations; a corresponding assessment process and clear data source are needed.

## 3. Selecting the object, scope, and creation timing

### 3.1. Object being described

The object, or **subject**, can be an application archive, a package, an executable, a container image, or a product set with links to child artifacts. Precisely identify the object to which the SBOM applies.

A tag like `production` or `latest` can change targets; a filename `app.jar` can also be reused. They are convenient labels, insufficient as an immutable binding between an SBOM and software. Add the digest of the exact object per the chosen release mechanism.

For multi-platform images, distinguish the overall image index/manifest digest from the image digest for each platform. An SBOM analyzing only one platform does not automatically describe the remaining platforms. Similarly, hashing an exported file does not automatically equate to the digest identifying the image in a registry.

### 3.2. Common scopes

| Scope | Relevant content | Constraints to record |
| --- | --- | --- |
| Source/dependency declaration | Declared dependencies, vendored files, project modules | Commit, configuration/profile, and what cannot yet be inferred from source |
| Build/resolution | Resolved graph, plugins, generators, toolchain within scope | Build ID, inputs, environment, and build-only components |
| Application artifact | Packaged libraries, shaded/repackaged code, accompanying binaries/natives | Final artifact digest and identification method limitations |
| Container/appliance/distribution | Application, runtime, and OS packages inside the object | Platform, image/package digest, and child SBOM links if used |
| Runtime/deployment | Dynamically loaded plugins, volumes or added packages, external runtime | Deployment snapshot, observation timestamp, and drift detection mechanism |

Do not mix build-only components with shipped/runtime components without recording relationship types or scopes. An exposed build plugin is still a supply chain risk, but should not be misrepresented as a library packaged inside the product.

### 3.3. Illustrative scope contract

Suppose a release consists of an application JAR running in a container. Policy may require:

1. The JAR's SBOM covers packaged components, including transitive dependencies and bundled native libraries within the inventoried scope.
2. The image SBOM or linked SBOMs cover the runtime and OS packages actually present in each released image.
3. A separate build inventory or distinct relationship type for plugins/toolchains within tracked scope.
4. Runtime must not self-install out-of-contract dependencies; if permitted, updated inventory and supplemental assessment before use are required per policy.
5. Unidentified components must be noted as missing evidence, with an owner and handling plan.

“Complete” here means satisfying the declared scope via defined reconciliations. Do not claim a scanner proves no hidden components exist in every type of software.

## 4. Threat model and invariants

### 4.1. Assets and threat actors

Assets to protect are the correctness of release decisions, the ability to locate affected deployments, the integrity of component evidence, and sensitive supply chain data.

Assume actors can swap documents sent to an intake gate, supply an SBOM from another build, omit components from the manifest, or influence a build step with lower privileges than the approval policy source. A vendor might also send an incomplete SBOM without malicious intent.

If the artifact, measurement pipeline, and all trusted identities/approvals are compromised simultaneously, a self-declared SBOM cannot restore trust. Pipeline controls, artifact sources, and recovery processes outside the manifest are required.

| Risk ID | Scenario | Consequence | Requirement direction |
| --- | --- | --- | --- |
| SBR-01 | SBOM belongs to another artifact or tag changed | Finding wrong version, missing risks of running build | Bind subject by digest and verify at promote/deploy |
| SBR-02 | Listing only direct dependencies | Missing relevant transitive libraries | Reconcile resolved graph with artifact contents per scope |
| SBR-03 | Unidentified shaded, manually copied, or native binary | Component exists in product without inventory awareness | Use supplemental cross-check sources, declare blind spots/unknowns |
| SBR-04 | Swapping SBOM and published hash from same compromised source | Fake inventory still passes simple hash check | Authenticate source/attestation and separate trust roots |
| SBR-05 | Same name, wrong version or ecosystem | Misassigning vulnerabilities or skipping the right component | Identifiers with namespace/ecosystem and handling uncertain matches |
| SBR-06 | Schema-valid document missing relationships or broken references | Unknown which subject owns component or dependency path | Validate graph, unique IDs, and existing references |
| SBR-07 | Stale vulnerability data or failing scanner reporting clean | Approval based on insufficient data | Distinguish not found, unscanable, and stale data |
| SBR-08 | Applying VEX/exceptions outside artifact or validity conditions | Unblocking a build that truly needs remediation | Bind assessment to scope and re-verify validity |
| SBR-09 | Uploading oversized document or remote references | Parser overload or unintended remote resource fetches | Input limits, safe parsing, and disabling out-of-contract resolution |
| SBR-10 | Runtime installs extra plugins after SBOM generation | Released SBOM differs from executing software | Control dynamic loading and track deployment inventory |
| SBR-11 | Distributing SBOM containing secrets, internal paths, or sensitive info | Leaking data and system architecture | Minimization, access control, controlled sharing versions |
| SBR-12 | Rollback restores only artifact, losing evidence links | Cannot trace components/decisions in restored build | Retain and restore linked artifact–SBOM–policy–assessment sets |

### 4.2. Invariants to protect

- Decisions for an artifact use only an SBOM whose subject matches that exact artifact and whose scope suffices for the decision.
- Unauthenticated documents, broken graphs, or missing evidence must never automatically turn into “no risk”.
- A dependency does not vanish from the inventory simply because it was exempted or assessed as unaffected in one scenario.
- Do not allow modifying an SBOM after verification/attestation while reusing old verification results.
- Decisions at build time do not automatically apply forever across all deployments, configurations, and future vulnerability intelligence.

## 5. SBOM data contract

### 5.1. Data groups to define

| Group | Example contents | What to verify |
| --- | --- | --- |
| Document | Document ID, schema/version, creation timestamp, tool/author | Supported format, data source, unambiguous version |
| Subject | Artifact type, name, version, digest, platform when needed | Matches final object and declared digest algorithm/format |
| Component | Component reference, name, version, ecosystem/namespace, supplier when known | Accurate identification, no arbitrary version strings guessed |
| Additional identifiers | Package URL or ecosystem-appropriate ID, component digest when available | Do not auto-generate false IDs without sufficient evidence |
| Relationships | Which components subject contains/depends on; transitive edges | Unique IDs, existing references, meaningful relationship types and scope |
| Scope and limits | Included/excluded, unidentified components, reconciliation sources | Do not silently drop what tools cannot see |
| Other metadata | Source, declared license, document references, attestation info | State confidence level and protect sensitive data |

These are example data requirement groups, not a claim that every format mandates the exact same field names. Exchange formats like SPDX or CycloneDX can be selected, provided schema version, profile, mandatory fields, and handling of unsupported fields are locked down. Format conversion must not drop relationships or unknown parts undetected.

### 5.2. Identifiers and unknowns

A display name alone is usually insufficient: two ecosystems or two vendors can have components with the same name. Version, namespace, ecosystem, variant, and artifact evidence prevent misassignment.

Package URL can support package identification, but does not replace a specific build's digest; two artifacts with different bytes can share a name/version if the publishing process permits overwriting content. Do not assume packages with the same name are the exact package just to increase vulnerability match rates.

If version or supplier is unknown, record an unknown state per profile and preserve the source/owner needing verification. Do not replace unknown with `0.0.0`, an empty string, or “latest” to pass validation. An inventory error must not default to no components.

### 5.3. Relationships and completeness within scope

Every component reference must be unique within the document. Every edge must point to an existing reference or an external object referenced per contract. Do not silently drop faulty edges and treat the graph as valid.

Do not force every dependency graph to be a tree. A component may be shared by many others; cyclic relationships must also be handled according to data semantics rather than causing infinite parser loops. Traversal algorithms need visited sets and resource limits.

Reconciling the graph with dependency resolution catches omissions in declarations. Reconciling with artifact contents catches packaging differences. Both sources might miss a transformed library; state identification limits and require supplemental evidence when risk demands.

## 6. Verifiable SBOM requirements set

The following table is an illustrative policy for a product group. Specific owners and thresholds must be finalized based on risk, tool capability, and support lifecycle; do not present them as default obligations of a standard.

| ID | Requirement | Owner | Passing evidence |
| --- | --- | --- | --- |
| SBOM-01 | Every released artifact type must have an approved SBOM scope, generation/reconciliation method, exclusions, and owner. | Product/build owner | Scope dossier specifies application, OS/runtime, platform, and which build/runtime components fall under whose responsibility |
| SBOM-02 | Accept only supported schemas/versions/profiles; check mandatory fields and semantics required for decisions. Do not treat parseable JSON/XML as a valid SBOM. | Supply chain platform | Valid documents accepted; wrong schema, profile missing fields, or missing critical unsupported fields are handled explicitly |
| SBOM-03 | Subject must bind to the exact final artifact digest per object type; each child platform/object must have corresponding evidence per scope. | Build/release | Changing one byte or switching to another image/platform fails binding; tags do not replace digests as verification identifiers |
| SBOM-04 | SBOM source/attestation must be verified against permitted identities, privileges, and trust roots; results must bind to exact document bytes and subject. | Security/platform | Document tampering, unapproved signers, or reusing another subject's evidence is rejected |
| SBOM-05 | Components must have unique references and identifying data per profile; unknowns must be explicitly represented without fabricating versions or suppliers. | Build/vendor | Checks for duplicate IDs, bad ecosystem/version, and unknowns; missing parts have owners assigned |
| SBOM-06 | Scope-required relationships must be preserved, references resolvable per contract; graph traversal does not drop shared components or loop infinitely. | Platform | Tests for dangling edges, transitive components, shared dependencies, and cyclic graphs per relationship type |
| SBOM-07 | Reconcile SBOM against resolved graph and artifact contents within approved scope; all discrepancies require decisions without silently ignoring blind spots. | Build/product owner | Fixtures with copied/shaded/native libraries or non-manifest packages trigger discrepancy/unknown detection |
| SBOM-08 | Each new artifact must generate or provide an SBOM applying strictly to it before release; a failed generation step must not return an old SBOM as new evidence. | Build/release | New build has new subject digest; generator failure blocks or enters proper exception flow rather than reusing previous output |
| SBOM-09 | Vulnerability assessment reports must record engine/ruleset, data source and timestamp, and evaluation time; e.g., data no older than 24 hours at gate. Failed/stale scans must not report no vulnerabilities found. | Vulnerability management | Inject stale DB, timeout, and engine error; decision distinguishes sufficient data from unassessed |
| SBOM-10 | VEX/exceptions apply strictly to approved advisories, components, artifacts/scopes, and conditions; expiration or changed conditions require re-evaluation. | Product/security | Attempt applying assessment to different digest/config, lacking basis, or expired; not automatically exempted |
| SBOM-11 | Gate must distinguish missing SBOM, subject mismatch, failed auth, coverage gap, findings, and unclear assessment. Blocking/exception behavior is pre-specified without failing open on tool errors. | Release/security | Test each state and audit reasons; positive test proves qualifying artifacts still pass |
| SBOM-12 | Deployments must link to artifact digest and corresponding SBOM; runtime component additions/swaps must be blocked or update inventory and re-evaluate before use per policy. | Operations/platform | Swapping image or loading out-of-contract plugins creates drift and avoids misusing old inventory conclusions |
| SBOM-13 | Intake gate must limit resources: e.g., max 10 MiB uncompressed data, 100,000 components, 500,000 relationships, and 30s parse/validate in resource-bounded workers. Do not auto-fetch external references. | Platform | Zip bombs, over-limit graphs, or remote references do not cause unintended fetches or uncontrolled overload |
| SBOM-14 | SBOMs must be classified and access-controlled; contain no secrets. Externally shared versions must go through minimization rules and get distinct IDs/evidence if contents change. | Data owner/security | Check for secrets/sensitive metadata, unauthorized access, and redacted copies not reusing original signatures |
| SBOM-15 | Retain artifact–SBOM–attestation–policy–assessment links throughout support lifetime plus e.g. 180 days, per active retention/investigation rules; test recoverability. | Release/operations | Old versions queryable and links/evidence recoverable; data under valid retention holds is not deleted |
| SBOM-16 | Have a query process from component/advisory to products and deployments; e.g., produce initial list within 4 hours of receiving actionable advisory, including uncertain matches. | Response/product owner | Drills locate right artifacts, platforms, environments, and owners; do not drop unknowns just to meet deadlines |
| SBOM-17 | Promote, rollback, and restore must check current subject, scope, and policy; a valid old SBOM does not keep old risk decisions valid. | Release/operations | Restore prior build with old assessment or changed signer rights; decision relies on current rules |
| SBOM-18 | Audit must log artifact/SBOM digest, policy revision, source identity, and reason code; metrics must observe coverage/unknowns/failed assessments without exposing secrets or creating unbounded cardinality labels. | Platform/operations | Gate decisions reconstructible; error logs do not dump sensitive contents or say “clean” when evidence is missing |

### 6.1. Specification template for subject binding

```text
ID: SBOM-03
Goal: release decisions apply strictly to the exact inventoried artifact
Risk: SBR-01
Scope: final JAR after packaging and image of each released platform
Inputs: immutable artifact, subject digest in authenticated document/evidence
Pass conditions:
  - Object type and digest algorithm/format are supported
  - Digest measured on the exact object matches authenticated subject digest
  - Platforms and child SBOMs meet approved scope
Fail:
  - Do not promote/deploy via normal decision path
  - Record subject mismatch or missing-scope evidence; do not use tag instead of digest
Owner: build and release team
Tests: T-SBOM-02, T-SBOM-03, T-SBOM-14
Evidence: artifact digest, SBOM digest, platform, policy revision, and decision
```

## 7. Architecture for generating, verifying, and using SBOMs

### 7.1. Reference flow

```text
Source + resolved graph + packaged components
                 |
                 v
Build/package final artifact in controlled process
                 |
                 +--> Generate/reconcile SBOM & record identification limits
                 |              |
                 |              v
                 |     Check schema + graph + coverage
                 |              |
                 |              v
                 |     Attest exact document/subject per approved mechanism
                 |              |
                 v              v
Immutable artifact store <--> Evidence store & component index
                 |
                 v
Vulnerability assessment + scoped assessment/VEX/exceptions
                 |
                 v
Gate per current policy → promote/deploy exact digest
                 |
                 v
Runtime inventory + incident queries + re-evaluation on data changes
```

For vendor-provided SBOMs, the system must still verify source, subject, scope, and quality per contract. One cannot conclude an inventory is complete solely because the document is signed by the vendor.

### 7.2. Ordering and immutability

The artifact must be identified after steps that can change its bytes or identifying structure. If signing/repackaging changes the digest, bind the SBOM to the final object or maintain an accepted transformation chain/evidence per contract.

An SBOM can reference the artifact digest, while the SBOM's own digest is computed separately over the completed document. Do not design circular references where a document or artifact contains the hash of all bytes currently being edited. When embedding an SBOM inside an artifact, establish clear rules for subject identification and packaging order; do not assume pre-embedding hashes match final artifact hashes.

After verification/attestation, store the document and artifact under immutable identifiers. If editing a field, even metadata, produce a corresponding document/revision and evidence per the signing mechanism. Do not allow a URL to silently overwrite content already accepted by the gate.

### 7.3. Gate verification

```text
evaluate_release(artifact, sbom, evidence, policy):
    enforce_input_and_resource_limits(sbom, evidence)
    parse_with_external_resolution_disabled()
    validate_supported_schema_profile_and_semantics()
    verify_document_source_and_authorized_identity(evidence, policy)
    bind_verified_document_bytes_to_its_evidence()
    verify_subject_digest_type_platform_and_artifact_binding(artifact)
    validate_component_identifiers_and_relationships()
    reconcile_declared_scope_with_resolution_and_artifact_observations()
    classify_unknowns_and_coverage_gaps()
    assessment = evaluate_with_approved_fresh_vulnerability_data()
    apply_only_in_scope_current_vex_and_approved_exceptions(assessment)
    decide_using_explicit_policy_without_error_to_success_fallback()
    persist_audit_and_evidence_links()
```

Safe parsing must happen on untrusted data; document authentication does not permit bypassing input limits. Conversely, successful parsing does not make the document source trustworthy. Trust configuration of the verifier must not be arbitrarily taken from the very document under verification.

## 8. Example SBOM and dependency path

This example describes a JAR containing `demo-http` and `demo-parser`. All names/versions are hypothetical data. The following JSON is an **internal model for explaining requirements**, not an SPDX or CycloneDX document ready to feed directly to those formats' validators.

```json
{
  "documentId": "sbom-demo-release-1",
  "profile": "training-application-archive-v1",
  "subject": {
    "componentRef": "app",
    "kind": "application-archive",
    "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "scope": {
    "included": ["bundled-java-components"],
    "excluded": ["runtime-jre", "container-os", "build-plugins"],
    "unknownComponents": []
  },
  "components": [
    {
      "ref": "app",
      "name": "demo-orders",
      "version": "1.0.0"
    },
    {
      "ref": "http-client",
      "name": "demo-http",
      "version": "2.1.0",
      "packageUrl": "pkg:maven/example.demo/demo-http@2.1.0"
    },
    {
      "ref": "parser",
      "name": "demo-parser",
      "version": "3.1.0",
      "packageUrl": "pkg:maven/example.demo/demo-parser@3.1.0"
    }
  ],
  "relationships": [
    {"from": "app", "type": "dependsOn", "to": "http-client"},
    {"from": "http-client", "type": "dependsOn", "to": "parser"}
  ]
}
```

A digest of 64 `a` characters is purely synthetic to illustrate data shape, not a measured digest of a real artifact. A real gate must independently measure or verify the object's digest obtained from a controlled release stream and check it against authenticated evidence.

The illustrative graph is `app → demo-http → demo-parser`. Looking only at app's direct dependencies might miss parser. Deleting the `parser` component while keeping the edge pointing to it must fail reference checks. Deleting both component and edge may leave a structurally valid graph; resolution/artifact content reconciliation is needed to find the missing piece.

The `unknownComponents: []` list is a claim by the document, not proof that the scanner saw everything. Store the method, reconciliation, and limitations to evaluate that claim.

The `excluded` section prevents using this list to conclude the entire container is inventoried. Image gates still need runtime/OS and platform evidence per scope. Separate build inventories must track needed plugins/toolchains; do not lump them into invalid runtime relationships just to inflate component counts.

### 8.1. Example of evaluating a synthetic advisory

Suppose test advisory `ADVISORY-DEMO-001` specifies the affected range for `example.demo/demo-parser` as versions from 3.0.0 up to before 3.2.0. This is a fixture condition, not information about a real library.

With the inventory above, matching must recognize `demo-parser@3.1.0` as a candidate and indicate the transitive path from app. Then apply policy according to severity, impact likelihood, and permitted evidence. Do not drop the candidate just because the application did not declare parser directly.

If the next build uses parser 3.2.1, it falls outside this synthetic advisory's affected range under fixture version rules. That does not prove the new build has no other vulnerabilities. A new artifact SBOM and re-evaluation with current data are needed.

A VEX stating “not affected because the code path is unreachable in config X” can only be applied under the exact evaluated artifact/conditions. Changing configurations, plugins, or call paths can invalidate that conclusion; the component must still remain in the inventory.

## 9. Implementing artifact binding verification

### 9.1. Java example for measuring an archive digest

The example uses JDK 17 and illustrates only one check of SBOM-03: comparing an archive file's SHA-256 against the subject digest obtained from authenticated evidence. File paths are controlled by the pipeline, not arbitrarily fetched from a URL/path inside an untrusted SBOM.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Objects;

public final class SbomArtifactBinding {
    public static boolean matchesArchive(
            Path artifact, String authenticatedSubjectSha256)
            throws IOException, NoSuchAlgorithmException {
        Objects.requireNonNull(artifact);
        if (authenticatedSubjectSha256 == null
                || !authenticatedSubjectSha256.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid subject digest encoding");
        }

        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[8192];
        try (InputStream input = Files.newInputStream(artifact)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                sha256.update(buffer, 0, count);
            }
        }

        byte[] expected = HexFormat.of().parseHex(authenticatedSubjectSha256);
        byte[] actual = sha256.digest();
        return MessageDigest.isEqual(expected, actual);
    }
}
```

Do not catch file read errors and return true or reuse a previous run's digest result. Malformed digest format is an input error; do not widen to another algorithm chosen by the document if policy forbids it.

The function does not verify SBOM signatures, author identity, JAR contents, graph, coverage, or vulnerabilities. If the expected digest can also be arbitrarily altered by an attacker, a match does not prove the artifact source is trustworthy. For images, use the right object-type digest from a controlled registry flow, not this exported-file hash posing as an image digest.

Prevent swapping the artifact between measurement and promotion/deployment. Appropriate measures include using digest-addressed immutable objects and binding scanning, evidence storage, promotion, and deployment to that same identifier. Do not check a mutable file path and trust that path name in a subsequent step.

### 9.2. Gate results must have clear semantics

| Status | Meaning | Illustrative behavior |
| --- | --- | --- |
| PASS | Evidence sufficient within scope and permitted by policy | Promote exact artifact digest, persist decision with revision |
| INVALID_DOCUMENT | Schema, identifier, or graph error per contract | Do not use document for decisions; require fixing the exact version |
| SUBJECT_MISMATCH | SBOM does not bind to exact artifact/platform | Block promotion; do not search for “similar” SBOMs by name |
| UNTRUSTED_SOURCE | Source unverified or identity unauthorized | Block per policy; do not treat any valid signature as authorized |
| COVERAGE_GAP | Missing components/scope or unresolved unknowns | Block or route to conditional exception workflow with owner |
| ASSESSMENT_UNAVAILABLE | Scanner, data, or evaluation step failed conditions | Do not convert to “no findings”; handle error/approved exception |
| FINDINGS_BLOCKED | Findings/assessments fall under policy prohibitions | Remediate or produce evidence-backed assessment, do not delete component |
| EXCEPTION_APPROVED | Valid, scoped risk-acceptance decision in effect | Record separately from normal PASS; keep audit, deadline, and accountability |

A policy may allow certain low-risk metadata omissions, but must specify exact fields, objects, deadlines, and accountable owners. Do not use a global `ignoreErrors` flag to dismiss all parser, digest, and vulnerability data errors.

## 10. SBOM freshness vs. vulnerability assessment freshness

### 10.1. Two distinct lifecycles

An SBOM describes an object's components within a defined scope. If the artifact is immutable and scope/identification remain accurate, the SBOM does not automatically become wrong simply because it was generated last month.

Vulnerability info, matching rules, support status, deployment configurations, and assessments can change while artifact bytes stay unchanged. Thus, risk needs re-evaluation without necessarily fabricating a new SBOM just to make timestamps look fresh.

| Change | Action to consider |
| --- | --- |
| Artifact/build output changes | Generate/supply SBOM for the exact new subject, verify, and re-evaluate |
| Identification tool discovers previously missed component | Create new evidence revision for current subject, preserve history, and review affected decisions |
| Advisory data or matching ruleset changes | Re-evaluate relevant inventory using qualifying data |
| VEX/exception expires or basis changes | Re-evaluate impact status and policy decision |
| Runtime installs extra plugins or swaps components via volume | Update inventory/scope and control before use per contract |
| Only deployment label changes, keeping same digest | Maintain binding to exact subject; still check current policy/assessment for deployment decision |

The 24-hour target in SBOM-09 must specify the age of the evaluated source data, not merely when the scanner ran. Running the scanner now against a week-old database does not satisfy that target. Also distinguish data sync time from when the source published/corrected information; short data age does not prove all vulnerabilities are known.

### 10.2. Matching, applicability, and decisions

Versions must be compared using rules appropriate to the ecosystem or advisory, not arbitrary lexicographical string comparisons. An identifier with a different supplier/ecosystem must not match simply due to similar display names. Uncertain matches must be triaged for investigation rather than silently dropped or assumed definitely affected.

A finding may need prioritization based on exploitability, exposure, and business impact. An SBOM helps find targets; it does not replace threat modeling or verifying application impactability.

A VEX/assessment must state an authorized source, relevant advisory/data version, component/subject, deployment conditions, rationale, evidence, and re-evaluation triggers. Do not use “this feature isn't used” as a not-affected conclusion without proving that condition within the accepted scope.

## 11. Storage, sharing, operations, and response

### 11.1. Linked evidence bundle

Store separately yet linkably:

- Artifact digest and object-type/platform metadata.
- Intact SBOM, document digest, schema/profile version, and scope.
- Source/attestation evidence and identity verification results per policy.
- Coverage reconciliation results, unknowns, and remediation owners.
- Assessment reports alongside data/ruleset used, VEX, and relevant exceptions.
- Gate decisions, policy revisions, releases/deployments, and change history.

There is no need to stuff every vulnerability report into the base inventory. Separating inventory from assessments preserves an artifact's history while updating risk knowledge. Search indexes can be rebuilt, but raw documents and evidence must be preserved per retention policy.

### 11.2. Access control and shared editions

SBOMs can reveal internal versions, product structures, suppliers, or build environment metadata. Treat SBOMs neither as automatically public data nor automatically top secret; classify by recipient and purpose.

Do not include repository tokens, credentials, URLs with secrets, private keys, customer data, or full environment variables in the document. Author information can be an organizational/service identity per contract without over-collecting personal data.

If producing a partner-facing edition by stripping sensitive metadata, manage it as a derived version/document. Do not retain the original bytes' signature and claim it authenticates the modified bytes. Redaction must also not disguise that scope or identification data was reduced, misleading recipients about completeness.

### 11.3. From advisory to deployment

A response flow might be:

1. Intake advisory and determine ecosystem, identifier, version range, and data certainty.
2. Query component index and SBOMs, retaining candidates/unknowns needing investigation.
3. Find active artifacts, platforms, releases, and deployments; do not search only the current source branch.
4. Check scoped assessments/VEX and contact owners for handling per process.
5. Remediate, mitigate, or accept risk per authority; generate evidence for new artifacts/conditions.
6. Confirm deployments changed and retain old build history for controlled investigation/rollback.

The 4-hour initial list target is an example traceability target, not a promise that all risks are fixed within 4 hours. If platforms lack inventories or versions are unknown, clearly report gaps and owners instead of dropping them from the list.

### 11.4. Audit and metrics

Track ratios of artifacts with sufficient in-scope evidence, counts of subject mismatches, unidentified components, reconciliation discrepancies, scanner failures, stale data, blocked findings, and expiring exceptions. Always define the denominator of coverage ratios; large component counts do not prove good coverage.

Audit logs must be sufficient to reconstruct decision rationale, including subject/SBOM digests, sources, policy revisions, and assessment statuses. Limit high-cardinality metric labels; do not turn every component/version/artifact digest into global labels if the system is not built for that volume. Detailed lookup indexes and aggregate metrics serve different roles.

## 12. Acceptance test matrix

Use synthetic artifacts and advisories, test keys/identities, and controlled data sources. The fixture set should include both permitted cases and missing-evidence cases; a gate that rejects everything does not meet SBOM operational requirements.

| Test ID | Test condition | Expected result | Traceability |
| --- | --- | --- | --- |
| T-SBOM-01 | Document fits profile; another run has wrong schema, missing subject, or unsupported version | Valid one read per profile; invalid ones not treated as qualifying SBOMs | SBOM-01, 02 |
| T-SBOM-02 | Valid SBOM/evidence for artifact A; modify one byte for artifact B keeping name/tag | Subject mismatch; A's decision does not apply to B | SBOM-03 |
| T-SBOM-03 | SBOM only for one platform while release has other images/platforms, or gives index digest instead of required scope | Detects missing scope; does not extrapolate one SBOM to all platforms | SBOM-01, 03 |
| T-SBOM-04 | Alter document bytes; use cryptographically valid attestation from unauthorized signer | Rejects stale evidence or unauthorized source | SBOM-04 |
| T-SBOM-05 | Component has duplicate reference, missing version, wrong ecosystem, or unknown supplier | Duplicates/bad IDs detected; unknowns preserved and handled per policy without fabricating data | SBOM-05 |
| T-SBOM-06 | Edge points to nonexistent component; shared dependency; cyclic graph in supported data type | Does not silently drop edges; traverses full scope without infinite loop | SBOM-06, 13 |
| T-SBOM-07 | Drop both parser component and edge from SBOM while artifact/resolution still contains parser. Add fixtures for copied/shaded/native libs per scope | Reconciliation finds discrepancies or logs unknowns/blind spots; schema validity alone fails to pass | SBOM-07 |
| T-SBOM-08 | Generator fails or output missing in new build; workspace retains prior build's SBOM | Does not reuse old SBOM as new output; gate classifies missing/subject mismatch properly | SBOM-08, 11 |
| T-SBOM-09 | Scanner fails, times out, or runs on data >24h old per example contract | ASSESSMENT_UNAVAILABLE or corresponding policy state; does not report no findings | SBOM-09, 11 |
| T-SBOM-10 | VEX/exception matches advisory but for different subject/config, lacks basis, or expired | Does not auto-exempt; preserves component/finding and requires scoped evaluation | SBOM-10 |
| T-SBOM-11 | Synthetic advisory matches transitive parser; another run has valid artifact, sufficient data, no blockers | Finds exact candidate/dependency path; positive test passes gate per policy | SBOM-05, 06, 09, 11 |
| T-SBOM-12 | Payload exceeds 10 MiB uncompressed, graph exceeds quota, slow parse, or external reference requests URL fetch | Input/resource limits enforced; no out-of-contract resource fetches | SBOM-13 |
| T-SBOM-13 | SBOM contains secrets/sensitive metadata; unauthorized user downloads; redacted copy uses original attestation | Blocked/sanitized per policy, unauthorized access denied, modified document fails verification | SBOM-14 |
| T-SBOM-14 | Promote/rollback keeps tag but changes digest; assessment or source identity no longer meets current policy | Re-checks exact subject/scope/current rules; does not release based on inapplicable old results | SBOM-03, 17 |
| T-SBOM-15 | Load plugin or swap package via volume post-deployment | Detected/blocked or updates inventory and evaluates per contract; does not treat base SBOM as new runtime snapshot | SBOM-12 |
| T-SBOM-16 | Restore evidence store and drill an advisory spanning multiple releases/platforms, some versions unknown | Links restored; initial list within 4 hours includes gaps and owners | SBOM-15, 16 |
| T-SBOM-17 | Swap document/artifact at mutable path after verification but before promote | Does not pass new object under old object's decision; immutable binding holds to deploy | SBOM-03, 04, 17 |
| T-SBOM-18 | Simulate coverage gap, failed scan, and approved exception; inspect audit/metrics | Reasons and revisions accurate, not lumped into normal PASS or “clean”; no secrets leaked | SBOM-11, 18 |

### 12.1. Acceptance criteria in Given–When–Then

**AC-01 — Exact subject and valid case.** Given immutable artifact A, SBOM meeting profile/scope, permitted source, and qualifying assessment with no policy violations. When the gate evaluates and promotes. Then only A is allowed through; audit links exact artifact digest, SBOM digest, policy revision, and outcome. If only the artifact is swapped to B with different bytes, Then A's decision is not reused.

**AC-02 — Transitive dependencies do not disappear.** Given test graph/package having `app → demo-http → demo-parser`. When the SBOM omits parser and its edge. Then schema checks may still pass, but coverage checks must detect the discrepancy or missing evidence; do not declare a complete inventory for that scope.

**AC-03 — Do not confuse missing evaluation with clean.** Given valid subject inventory but stale advisory data or failed scanner. When the pipeline makes a decision. Then status reflects unassessed per policy; do not generate a “no vulnerabilities found” report in place of an error. Exceptions, if any, must have proper authority, scope, and expiry.

**AC-04 — Scoped assessments.** Given VEX approved for a specific artifact/configuration. When digest, relevant configuration, or advisory changes beyond assessment conditions. Then do not auto-inherit not-affected status; keep the component in the SBOM and re-evaluate per trigger. Do not edit inventory to make findings disappear.

**AC-05 — Traceability and recovery.** Given releases/platforms linked to SBOMs and deployments, with a test advisory matching a component. When drilling query then restore/rollback. Then initial list meets the 4-hour target, including candidates/unknowns and owners; restored build uses exact artifact–SBOM, while risk decisions are evaluated under current policy.

### 12.2. Evidence to retain for testing

Record artifact type and actual measured digest, SBOM fixture, schema/profile, generation/reconciliation method, tool versions, assessment data/ruleset, policy revision, expected/actual states, and tested deployments/platforms. For input limits, record resource usage and whether external resources were fetched. For incident queries, record uncertain cases as well, not just definite matches.

Do not use production secrets to verify signature or access tests. Do not check only HTTP success of an upload endpoint; verify which document is actually bound to which artifact and what decision was applied.

## 13. Traceability from risk to development lifecycle

```text
Goal of knowing exact components of the product to protect
  → SBR-xx: wrong subject, omitted components, forged source, stale data, runtime drift
  → SBOM-xx: scope + pass criteria + owner + failure behavior
  → Generation/reconciliation pipeline, evidence store, gate, and deployment inventory
  → T-SBOM-xx / AC-xx
  → Audit, advisory response, remediation, and post-recovery verification
```

| Goal | Requirements | Typical verification |
| --- | --- | --- |
| Right product/artifact/platform | SBOM-01, 03, 17 | T-SBOM-02, 03, 14, 17; AC-01 |
| No omitted transitive/hard-to-detect parts | SBOM-05, 06, 07 | T-SBOM-05, 06, 07; AC-02 |
| Sources and documents not swapped | SBOM-04, 08 | T-SBOM-04, 08, 17 |
| Assessed with qualifying data | SBOM-09, 10, 11 | T-SBOM-09, 10, 11; AC-03, 04 |
| Accurate after runtime change/restore | SBOM-12, 15, 17 | T-SBOM-14, 15, 16; AC-05 |
| Document protection and incident traceability | SBOM-13, 14, 16, 18 | T-SBOM-12, 13, 16, 18 |

When changing packaging methods, build tools, generators, schemas/profiles, signer trust, advisory sources, or plugin loading mechanisms, review related requirements and tests. If a generator discovers previously missed components, determine which old decisions are impacted rather than only refreshing the next release's document.

## 14. Common mistakes and applied exercise

| Practice | Problem | Improvement |
| --- | --- | --- |
| “Having an SBOM file means the supply chain is secure.” | Has not proven scope, source, subject, or quality | Accept specific conditions and retain evidence |
| “The lockfile is the entire deployment SBOM.” | May omit packaged components, OS/runtime, or dynamic loads | Specify scope and reconcile multiple sources |
| “Same name/version means reuse the SBOM.” | Artifacts with different bytes/variants/platforms can differ in content | Bind exact digest and scope |
| “SBOM and artifact hashes match so the source is trusted.” | An actor controlling the same source can alter both | Authenticate source/attestation with an authorized trust root |
| “A validly signed SBOM is definitely complete.” | An authorized signer can still generate an incomplete inventory | Verify coverage and identification limits |
| “Scanner failed, so leave findings list empty.” | Creates false certainty | Classify as assessment unavailable, apply clear policy |
| “VEX says not affected, so delete the dependency.” | Corrupts inventory and loses traceability | Keep component; manage scoped assessment separately |
| “A month-old SBOM must be wrong.” | Confuses document age with artifact changes and risk data | Track inventory and assessment lifecycles separately |
| “Runtime plugin installs are unrelated to build SBOM.” | Executing software may have changed scope | Control or update inventory before use per policy |

A team releases containers using an overwritable tag. The SBOM is generated from direct dependencies in source, without OS/runtime. The pipeline only checks that JSON is readable and ignores scanner errors. A vendor sends a VEX without specifying an artifact digest; the operations team applies it to all environments. When a new advisory arrives, the team searches only the current source branch.

Perform the following:

1. Identify at least six risk scenarios and violated invariants.
2. Define subject, platform, and scope for application, image, and build SBOMs.
3. Write six requirements with ID, owner, pass criteria, failure handling, and test evidence.
4. Design the artifact–SBOM–attestation–assessment link through to deployment.
5. State how to detect transitive dependencies, repackaged libraries, and unidentified parts.
6. Design tests distinguishing no findings from unassessed, plus tests for out-of-scope VEX.
7. Explain the workflow for finding releases/deployments related to an advisory, including uncertain candidates and data to preserve during rollback.

Before accepting the specification, check:

- Are subject, digest, platform, and scope clear?
- Are schema/profile, generation source, tools, and identification limits documented?
- Are components, identifiers, relationships, and unknowns verified/reconciled?
- Does source/attestation bind the exact document and an authorized identity?
- Are artifact/SBOM immutable from gate to deploy?
- Do vulnerability data, assessments, and exceptions have sources, freshness, and scopes?
- Are tool errors separated from no-findings results?
- Do runtime changes, sharing access controls, retention, and recovery have owners and tests?
- Can an advisory trace back to the exact release, platform, and deployment?

An SBOM becomes useful evidence when an organization knows which object it describes, how far it observes, which sources it trusts, and which verifiable decisions rely on it.
