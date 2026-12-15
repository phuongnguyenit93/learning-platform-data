# Dependency inventory

## 1. Inventory is the foundation for knowing what the system depends on

In the **Dependency and supply chain** chapter, a dependency inventory is a managed collection of information about the software components that a product uses to be built, packaged, or operated. A useful inventory must answer which component, which version or revision, where it appears, how it entered, and what evidence supports that conclusion.

When news breaks that a library has been compromised, the first question is usually not “did the tool detect a vulnerability?” but rather:

- Which products contain or use that exact component?
- Which releases and deployments are involved?
- Is it a direct dependency, transitive dependency, build tool, or dynamically loaded plugin?
- Who is responsible for confirming and remediating it?
- Which parts of the answer are not yet verified?

A dependency declaration file in a repository does not sufficiently answer these questions. What is resolved during a build, what is actually packaged, and what components are loaded at runtime can differ.

In the security requirements module, the goal “fully manage dependencies” needs to be translated into a verifiable chain:

**Missing identification risk → inventory scope → identifiers and relationships → evidence sources → acceptance criteria → response queries.**

After this lesson, learners can:

- Distinguish between inventory, manifest, dependency graph, SBOM, and provenance.
- Specify scope for direct, transitive, build, runtime, and embedded components.
- Design identifiers, artifact/deployment links, and representations of unknown states.
- Write requirements for creating, updating, querying, protecting, and restoring an inventory.
- Build test criteria with ground-truth data rather than only checking that a tool ran successfully.

The package names, digests, time thresholds, and scales below are learning examples, not data from a real product or mandatory standards for every project.

## 2. Distinguishing types of information that are often conflated

| Concept | Primary question | Limits to recognize |
|---|---|---|
| Declared manifest | Which dependencies and constraints does the project request? | May contain version ranges, profiles, conditions, and declarations that are not packaged |
| Resolution result | Which versions and artifacts did a specific build select? | Does not by itself prove all those components end up in the release package |
| Dependency graph | Which component depends on which component? | A graph missing nodes or edges can still be syntactically valid |
| SBOM | An exchange document describing components and relationships within a declared scope | Must be bound to subject, timestamp, scope, and generation method; having a file does not mean it is complete |
| Dependency inventory | A system for managing and querying records linked to products, artifacts, and operations | Must preserve history and evidence, avoiding turning into an org-wide list of names |
| Provenance | Where, when, and by what process was an artifact created? | Does not by itself replace a description of the artifact's components |
| Risk assessment result | What advisories apply to a component and what is the impact in context? | This information changes independently of an immutable artifact's component list |

SPDX provides a model for representing packages, files, and the relationships between them. CycloneDX provides models for components, dependencies, services, and information about the completeness of the described components. When selecting an exchange format, use the agreed schema version and profile. [SPDX: Composition of a document](https://spdx.github.io/spdx-spec/v2.3.1/composition-of-an-SPDX-document/), [CycloneDX: Specification overview](https://www.cyclonedx.org/specification/overview/)

Provenance describes the origin and build process of an artifact; in SLSA, this information supports traceability back to the source and software production process. The inventory should link to that evidence when available, rather than using a component list to infer a trustworthy build. [SLSA: Provenance](https://slsa.dev/spec/v1.2/provenance)

An inventory with no vulnerability alerts can still be missing components. Conversely, a component being present in the inventory is not enough to conclude that a specific vulnerability is exploitable. Reachability, configuration, and exploitability belong to subsequent evaluation; do not delete a component from the inventory just because it is currently assumed not to be affected.

## 3. Defining scope before requiring “completeness”

### 3.1. Layers to consider

| Layer | Illustrative components | Reason it must be identified |
|---|---|---|
| Application | Directly referenced libraries | Related to application functionality and data |
| Transitive dependency | A parser pulled in by an SDK | Not in direct declarations but may enter the release package |
| Build | Compiler extensions, plugins, annotation processors, code generators | Can affect output contents or the build environment |
| Test | Libraries and tools used only during testing | Have privileges in the pipeline even if they do not need to exist in the production package |
| Base runtime | JRE, native libraries, OS packages in the image | Can create risks outside the application library graph |
| Packaging | Vendored code, embedded libraries, third-party binaries | May not appear in the package manager |
| Dynamic runtime | Plugins, agents, or modules loaded post-deployment | May appear after the base package's SBOM was generated |
| Related deployment components | Sidecars or auxiliary images | Have separate artifact lifecycles while participating in service delivery |

Scope does not necessarily mean merging all layers into one document. Separate application inventory, build environment inventory, and runtime inventory can be used and then linked by subject, build ID, and deployment.

External SaaS services or APIs are also architectural dependencies, but they are not automatically packages inside one's own artifact. If tracking them, record the service type and corresponding relationship rather than assigning a fake library version to fill out a table.

### 3.2. Direct, transitive, and present are different dimensions

“Direct” describes a relationship to a chosen root. “Transitive” describes a path through other components. A library can be a direct dependency of module A while being transitive for the composite product.

“Present in the artifact” is a different conclusion requiring packaging evidence. “Loaded at runtime” is an observation at yet another point in time.

In Java, scopes, optional dependencies, exclusions, and version selection mechanisms affect the dependency result. One cannot simply gather every version appearing in a POM and treat them as the released libraries. [Maven: Dependency mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)

For example, a dependency declared for compile may be provided separately by the environment; a test library not intended for packaging may still be accidentally bundled. The inventory must reflect evidence from each stage rather than inferring completely from scope names.

### 3.3. Pinning down the inventoried unit

The specification must clarify whether the inventory describes:

- A repository at which commit.
- A build with which configuration and platform.
- A JAR or archive with which digest.
- An image for which specific platform.
- A deployment with which instances and plugins at the time of observation.

An image tag or release name is only a label that may need resolution. For multi-platform images, distinguish the composite index from the actual image selected for each platform. If contents differ, do not use a single package list and ignore the differences.

The host kernel should not be recorded as a package bundled inside the image if it does not reside there. It can be referenced in an operating environment inventory under a separate scope.

## 4. Starting from risk scenarios and response questions

Consider a document service with a reporting library, a sync SDK, and a separate runtime image:

```text
documents-service
  -> report-sdk 2.4.0
       -> document-parser 1.7.0
  -> sync-sdk 3.1.0
       -> document-parser 1.7.0

build pipeline
  -> code-generation-plugin 4.3.0

deployment
  -> application image
  -> separately provisioned runtime agent
```

Names and versions are hypothetical. This graph shows the same component can have multiple entry paths. If merged by name and only one parent is kept, the operations team might fix `report-sdk` while still leaving the parser via `sync-sdk`.

| Risk ID | Scenario | Consequence |
|---|---|---|
| R-INV-01 | Only recording direct dependencies | Missing transitive components that need review |
| R-INV-02 | Merging by name, lacking ecosystem or artifact content | Confusing packages, versions, or variants |
| R-INV-03 | SBOM not bound to the exact artifact | Using a list from another build to make a release decision |
| R-INV-04 | Ignoring embedded or dynamically loaded components | Executable code exists without traceability |
| R-INV-05 | Losing the link between artifact and deployment | Not knowing where a running build is when an incident response is needed |
| R-INV-06 | Inventory tampered with, forged, or over-exposed | Wrong decisions or leaking internal structure |
| R-INV-07 | Failing to represent unknown parts | Reporting “not present” when data is actually insufficient |
| R-INV-08 | History overwritten or deleted prematurely | Unable to investigate old releases or verify rollbacks |

Acceptance questions should derive from risks. For example, “find every deployment containing document-parser 1.7.0” requires linking component → artifact → release → deployment, not just a version column in a package table.

If the question is “which artifacts were built using a compromised build plugin”, an additional link of build dependency → build execution → output is required. An SBOM describing only packaged contents may not suffice for that question.

## 5. Designing identifiers, relationships, and evidence

### 5.1. Identifiers must fit query purposes

A record may require multiple layers of identification:

| Layer | Required data in the example |
|---|---|
| Logical component | Ecosystem, namespace, name, resolved version or revision |
| Concrete artifact | Digest algorithm, full digest, package type, and required qualifiers/variants |
| Inventory subject | Digest of the JAR/image or corresponding immutable identifier |
| Occurrence | Location within the subject, layer, or containing package |
| Deployment | Environment, deployment unit, actual artifact, and observation time |
| Evidence | Data source, tool/method, configuration version, and collection timestamp |

Package URL helps represent package identifiers by ecosystem with structure such as type, namespace, name, version, and qualifiers. The hypothetical example `pkg:maven/com.example/document-parser@1.7.0` describes a Maven package. [Package-URL: Specification](https://github.com/package-url/purl-spec)

A purl does not by itself prove which bytes were downloaded or who published them. Separate digests and source evidence are needed per the contract.

Do not use the path `lib/parser.jar` as the sole identifier: two files with the same name can have different contents. Do not automatically merge two artifacts just because they share group, name, and version when their digests differ. The difference may be a valid variant or an anomaly requiring clarification; keep enough context to decide.

Conversely, the same digest may have multiple labels or multiple occurrences. Deduplication must preserve relationships and occurrence locations.

### 5.2. Separating declared, measured, and inferred information

Fields prone to misinterpretation need source and status:

- Version declared in metadata is not wholly identical to version confirmed from the artifact.
- Supplier recorded in vendor documentation is not the same as a verified identity.
- A download repository is not automatically the package owner or producer.
- Not observing a component being loaded does not prove it does not exist in the package.
- Lacking dependency data for a closed SDK does not mean that SDK has no dependencies.

If version is missing while digest is measured, keep the record, state the unknown reason, and note the scope still needing clarification. Do not fabricate a version from the filename.

If reliable supplier or license data is not yet available, represent an unknown status with the evidence source. Filling in metadata does not replace legal decisions or usage rights evaluation.

### 5.3. Graphs must preserve accurate edge semantics

Relationships can differ:

| Conceptual relationship | Meaning |
|---|---|
| depends-on | Component A depends on component B within a specified context |
| contains | Artifact A contains component B |
| built-with | Build uses tool or dependency B to produce the output |
| deployed-as | Release or artifact is deployed to an operational unit |
| derived-from | Component was transformed from another source |
| observed-loaded | An occurrence was observed loaded at runtime within a defined time window |

These are internal conceptual names for this lesson. When exporting SPDX or CycloneDX, map them to the relationships and structures actually supported by the chosen format version; do not assume the names above are standard enums.

A graph is not necessarily a tree. Multiple parents or multiple paths to the same component are information that must be preserved. References must point to existing nodes or a clearly identified external document; do not leave dangling edges while reporting complete data.

## 6. Data contract for inventory

### 6.1. Which fields are required to support decisions?

| Field group | Requirement in the illustrative baseline |
|---|---|
| Subject | Artifact type, immutable identifier, and full digest if artifact bytes are available to measure |
| Snapshot | Inventory ID, revision, creation time, scope, method, and completion status |
| Component | Stable internal ID within snapshot, ecosystem/name, version, or unknown status |
| Relationships | Root, parent/child or document links; build/packaged/runtime context |
| Source | Collection source, tool info, relevant configuration, timestamp, and evidence reference |
| Quality | Analyzed scope, gaps, conflicts, and unknown reasons |
| Accountability | Product owning team, gap handler, and assigned remediation deadline |
| Operations | Release/deployment link, latest confirmation, and current/historical status |

Required fields need rules for missing, empty, wrong type, and unknown. “Unknown version” is a meaningful status, different from being left blank due to a sync error.

For components with measured digests, store both the algorithm and the full value. Do not accept truncated digests as comparison evidence at the release gate.

### 6.2. Illustrative excerpt

This is a record following a custom schema, extracted from a larger inventory; it is not a complete SPDX or CycloneDX document. Repeated-digit digests are only learning placeholders and do not verify a real artifact.

```json
{
  "inventoryId": "inv-documents-build-208",
  "revision": 1,
  "subject": {
    "release": "documents-service-1.8.0",
    "digest": {
      "algorithm": "SHA-256",
      "value": "2222222222222222222222222222222222222222222222222222222222222222"
    }
  },
  "component": {
    "ref": "cmp-document-parser",
    "purl": "pkg:maven/com.example/document-parser@1.7.0",
    "resolvedVersion": "1.7.0",
    "digest": {
      "algorithm": "SHA-256",
      "value": "1111111111111111111111111111111111111111111111111111111111111111"
    },
    "contexts": ["packaged-runtime"],
    "occurrences": [
      {
        "path": "lib/document-parser-1.7.0.jar",
        "evidenceRef": "ev-package-analysis-208"
      }
    ],
    "introducedThrough": ["cmp-report-sdk", "cmp-sync-sdk"],
    "supplierAssessment": {
      "status": "unknown",
      "reason": "publisher-identity-not-yet-verified"
    }
  },
  "evidence": {
    "ref": "ev-package-analysis-208",
    "method": "final-artifact-analysis",
    "observedAt": "2026-11-27T03:00:00Z"
  },
  "ownerTeam": "documents-platform"
}
```

In a full snapshot, references such as `cmp-report-sdk` and `cmp-sync-sdk` must be resolved; neither relationship may be lost when merging data.

Occurrence paths must specify the artifact context. If a library is shaded or code is embedded into another file, do not keep a non-existent JAR path. Source/transformation evidence, identified location, and an appropriate confidence level are required.

## 7. Sample security requirements set

### 7.1. A complete requirement

**INV-01 — Inventory must be bound to the exact released artifact**

- **Risks:** R-INV-03, R-INV-05, and R-INV-08.
- **Scope:** all application artifacts promoted to production in the managed pipeline.
- **Condition:** after packaging completes, before promotion.
- **Requirement:** generate or verify inventory for the candidate artifact's exact digest; do not bind solely to branch name, tag, or version.
- **Evidence:** subject digest, build execution ID, inventory snapshot, generation source, and verification result.
- **When missing or mismatched:** do not promote that artifact; do not automatically reuse the inventory of a “similar” build.
- **Acceptance criteria:** modifying a single byte of the artifact or swapping the inventory with one from another build causes the binding check to fail.
- **Limitation:** correct digest binding does not by itself prove the inventory content is complete; that requires separate requirements.

If an embedded SBOM resides inside the artifact, define how to identify the subject to avoid a circular “embedding the digest of the very file containing the digest”. One approach is storing the final binding evidence outside the artifact after packaging; the architecture must lock down the subject and creation order.

### 7.2. Additional requirements

| ID | Requirement in the illustrative baseline | Primary acceptance criteria |
|---|---|---|
| INV-02 | Application inventory covers direct and transitive dependencies within the declared resolved/packaged scope. | Test dataset with multi-level and multi-parent dependencies is accurately identified; not just reading direct declarations. |
| INV-03 | Build, test, packaged, and runtime are separate linked contexts. | Build plugins are not reported as running JARs; build tools remain traceable to their relevant outputs. |
| INV-04 | Vendored code, embedded libraries, native libraries, and non-package-manager artifacts must be identified or explicitly recorded as gaps. | A manually added JAR or shaded code is not skipped and reported as complete. |
| INV-05 | Identifiers must preserve ecosystem, namespace, version/revision, necessary variants, and measured digest. | Same-named packages across ecosystems or identical coordinates with different digests are not merged away. |
| INV-06 | Every conclusion on presence and version has an evidence source, timestamp, and confirmation status. | Supplier-provided data and artifact observations are distinguished; conflicts are not silently overwritten. |
| INV-07 | Releases link to immutable artifacts; deployments link to actual artifacts and corresponding inventories. | Querying from a deployment returns the exact running build, not just the repository's latest build. |
| INV-08 | Dynamically loaded components within a managed loader's scope must be verified and durably registered before activation. | Plugins lacking mandatory identity/evidence are not loaded; do not block the entire service if only an optional plugin feature is rejected. |
| INV-09 | Snapshots declare scope, completion status, and gaps; do not infer “not present” from “unknown”. | Unanalyzable SDKs have records and issues to resolve; query results state where data is insufficient. |
| INV-10 | Only authorized sources may create, edit, or confirm inventory; history and evidence are protected. | Editing a published snapshot must create a new audited revision; do not alter old content while keeping the same identity. |
| INV-11 | The system supports querying component → artifact → deployment → owner and in reverse. | Results include all known paths in ground-truth data, not missing results by keeping only one parent. |
| INV-12 | Policies exist for freshness, retention, revocation, and data recovery. | Stale data is flagged; rollbacks and investigations still access the committed history accurately. |

For identification gaps, the project may allow exceptions within an accepted risk scope, with an owner, rationale, and remediation deadline. Exceptions do not make the inventory complete.

In this baseline, a wrong subject digest or tampered evidence cannot be bypassed via a “missing metadata” exception. The binding/evidence must be fixed before promotion.

## 8. Collection and reconciliation in the development lifecycle

### 8.1. Combining sources with different strengths

A conceptual workflow:

```text
Manifest and build configuration
    -> Capture resolution results of the exact build
    -> Capture build dependencies and tools per scope
    -> Package final artifact
    -> Analyze artifact/image contents
    -> Reconcile, record discrepancies and gaps
    -> Bind snapshot to immutable subject
    -> Check release conditions
    -> Link deployment and add runtime observations
```

No single source in the chain solves every case by itself. Resolution results know the selected versions; artifact analysis detects content added or removed during packaging; runtime observation reveals plugins or agents appearing afterward.

Collection configuration and build variants must be recorded. Two different profiles, operating systems, or architectures can produce different outputs even from the same commit.

### 8.2. Reconciling discrepancies rather than summing all lists

| Discrepancy | Question to clarify | Inventory behavior |
|---|---|---|
| Declared but not resolved | Is the dependency conditional, excluded, or configuration not activated? | Keep in declared view; do not auto-report as packaged |
| Resolved but not found in package | Is it build/test-only, environment-provided, or stripped during packaging? | Record context and evidence; do not auto-conclude irrelevant |
| In package but not in resolve graph | Manual file, embedded library, vendor SDK, or collection error? | Create record with gap; apply appropriate acceptance gate |
| Runtime observation not in artifact snapshot | Plugin, agent, sidecar, or drift? | Bind to exact operational unit and investigate entry path |
| Same coordinates but different digest | Different classifier, rebuild, different source, or altered artifact? | Keep both pieces of evidence; do not merge before explaining |
| Supplier and measurement conflict | Outdated metadata, different artifact, or faulty identification method? | Record conflict and confirmer; do not pick a source just because it is newer |

If a scanner reports not finding a library in a shaded artifact, do not use that negative result to erase reliable evidence from the packaging process. Evaluate method limitations and produce substantiated conclusions.

### 8.3. Dynamic dependencies need appropriate enforcement points

For plugins loaded after deployment, scanning the image only at build time will not cover operational state.

In the example baseline, a managed loader must check identity, digest, provisioned source, and register the occurrence before allowing the plugin to run. This requirement demands an enforceable loader architecture, not just a reporting sync job.

If legacy systems can only detect after loading, explicitly document the lag and limitations. Do not describe it as a mechanism preventing unknown components from running.

When a plugin is unloaded, preserve start/end history and artifact links. If the observation source loses contact, transition status to unconfirmed rather than concluding the plugin disappeared.

## 9. Specifying freshness, quality, and queries

### 9.1. Freshness has multiple clocks

| Information | Milestones to manage |
|---|---|
| Immutable artifact components | Creation/analysis time and corrective snapshot revisions |
| Deployment link | Deployment acceptance time and actual artifact confirmation time |
| Dynamic loaded components | Registration, load, observation, and unload times |
| Vendor metadata | Receipt time and information verification time |
| Linked vulnerability alerts | Risk data update time, separate from content inventory |

There is no need to create another component list just because a new advisory arrives for an unchanged artifact. Update the risk assessment and keep the link to the same subject.

If an old inventory is found to have misidentified a component, create a new revision for the same subject, keeping edit history, evidence source, and timestamp. Do not alter the artifact to legitimize a wrong record.

### 9.2. Examples of measurable targets

A project might select the following targets:

- Every in-scope production artifact must have a snapshot passing verification gates before promotion.
- Deployment links must be registered within 15 minutes of the platform deployment acceptance event.
- At least once every 24 hours, reconcile managed deployments with actual artifacts and flag overdue observations.
- For a dataset of up to 10,000 deployments and a defined concurrent query load, 95% of component → deployment queries complete within 5 seconds.
- Retain snapshots and links for the release support lifecycle plus an investigation period defined by the project.

These are illustrative targets to be measured in a representative environment. “Reconcile every 24 hours” does not by itself guarantee all drift is detected within 24 hours if data sources or collection pipelines do not have corresponding latency bounds.

Overdue deployment links must appear as gaps rather than being excluded from the denominator to make percentages look better. If total unmanaged assets are unknown, do not publish ratios as if covering the entire organization.

### 9.3. Avoiding misleading metrics

Useful metrics include:

- Number of candidate artifacts with valid subject binding over total in-scope candidate artifacts.
- Number of deployments with still-confirmed links over total deployments recorded by the managed platform.
- Number of open gaps by type, age, and owner.
- Number of identifier or evidence conflicts awaiting confirmation.
- Response time and result completeness on ground-truth datasets.

One cannot calculate “100% of actual components identified” solely from the count of components found by tools, because the missed portion is unknown.

## 10. Protecting inventory and recoverability

Inventory can disclose system structure, internal packages, old versions, deployment locations, and team names. Access control is needed for reading, editing, exporting, and sharing by audience.

Separate:

- Data creator or submitter.
- Source and quality confirmer.
- Release or gap acceptance decision maker.
- Result reader for operations and response.

Do not store repository credentials, pipeline tokens, or deployment secrets in source URLs and collection logs. External data such as package names, paths, and supplier notes must be validated and safely displayed.

### 10.1. Integrity and authority constraints

Digests help verify content but do not by themselves confirm the provider's identity. Signatures or attestations are meaningful only when checking the correct signing principal, granted scope, subject, and trust policy.

A signed inventory can still miss components if the creator or collection method is incomplete. Verify authority and integrity separately from data quality.

Release gates must use the snapshot checked by digest and revision, avoiding a gap between “checked inventory A” and “actually fetched inventory B” during promotion.

### 10.2. Incidents and recovery

If the inventory store is unavailable, the baseline may block new promotions when mandatory evidence cannot be verified. Do not infer that all running workloads must be stopped just because the inventory UI is temporarily down.

Backups, recovery testing, and mechanisms to rebuild query indexes from durable data are needed. Snapshots, relationships, edit history, and deployment links are all recovery targets; restoring only a package name table is insufficient.

When rolling back software, use the inventory of the exact restored artifact and record a new deployment event. Do not update a “current” label in a way that erases timestamps of when the old build previously ran.

Deleting expired data must comply with policies and active investigation holds. Retention policies must be finalized by the project; the lesson does not mandate a universal legal timeframe.

## 11. Test plan and acceptance evidence

The ground-truth dataset should include test applications with known components: direct, multi-level, multi-parent, build-only, manually added files, embedded components, and dynamic plugins. Ground-truth evidence must be independent of the algorithm under test.

| Case | Setup or action | Acceptance result |
|---|---|---|
| T01 | Direct library pulls two-level transitive dependencies | Identifies all nodes and dependency paths within declared scope |
| T02 | Two SDKs both introduce a parser | Preserves both paths; component deduplication does not drop parents or occurrences |
| T03 | Two ecosystems have packages with the same name | No cross-merging; queries return the right ecosystem scope |
| T04 | Same coordinates/version but two digests | Preserves differences and evidence; no silent overwrite |
| T05 | Build plugins and test-only libraries present | Records accurate context; not misreported as packaged for runtime |
| T06 | Additional JAR packaged outside package manager | Detected or gap declared, with clear owner and acceptance gate |
| T07 | Shading, vendored code, or closed SDK | Preserves evidence-backed source/transformation info; unknown does not become absent |
| T08 | Artifact modified after inventory creation | Subject binding check fails; artifact is not promoted |
| T09 | Inventory from another build with same version label used | Rejected if subject does not match |
| T10 | Runtime loads plugin via managed loader | Loads only after verification and registration; missing mandatory evidence is rejected |
| T11 | Deployment observation source loses connectivity | Records unconfirmed/overdue status; does not delete deployment from results |
| T12 | Query component existing across multiple artifacts and deployments | Returns all links in ground truth, owners, and evidence status |
| T13 | Unauthorized account edits published snapshot | Rejected; history unaltered, appropriate audit recorded |
| T14 | Fix identification error on published snapshot | Creates new revision, preserves prior version and edit reason; subject remains accurate |
| T15 | Rollback to older artifact | Links exact old inventory and preserves both before/after deployment history |
| T16 | Export then import data via chosen format | No loss of identifiers, relationships, context, or required profile gaps |
| T17 | Restore store and indexes from backup | Snapshots, relationships, and deployments queryable again per recovery objectives |
| T18 | Incomplete inventory or invalid schema | Not reported as complete; acceptance gate handles per policy |

T16 requires semantic checks after schema validation. A syntactically valid JSON document can still contain dangling references or lose critical relationships.

### 11.1. Given–When–Then example

```gherkin
Given artifact A has an inventory bound to A's digest
And artifact B has the same release label but a different digest
When the pipeline requests to promote B using A's inventory
Then the promotion request is rejected
And no valid deployment link is created for B using that snapshot
And audit logs the proposed subject, snapshot, outcome, and reason code
And A's inventory history is not modified
```

A corresponding positive case must prove that artifact A with valid evidence passes the gate and links to the correct deployment.

Do not just check that the collection command returns a success exit code. Verify that the output has the right subject, all known relationships, states gaps, and supports the defined response queries.

## 12. Exercise: turning a library list into inventory requirements

A team maintains a two-column table of library names and versions. The table is updated when developers remember to edit it; there are no transitive dependencies, digests, build IDs, or deployments.

When advised that a parser might be compromised, the team sees the parser is missing from the table and concludes they are unaffected. Later, they discover it lives inside a packaged SDK and an agent loaded additionally at startup.

Write a specification to fix the process:

1. Lock down scope for application, build, runtime image, and dynamically loaded components.
2. Define immutable subject, component, occurrence, and relationships.
3. Specify evidence sources for resolved, packaged, and observed-runtime.
4. State behavior when version, supplier, relationships, or analysis results are missing.
5. Place release gates and plugin registration requirements before activation.
6. Design the component → artifact → deployment → owner query.
7. Add criteria for edit history, loss of connectivity, rollback, and recovery.

A sample traceability chain:

| Link | Content |
|---|---|
| Risk | R-INV-01 and R-INV-04: parser entered indirectly or loaded outside base package |
| Requirement | INV-02, INV-04, and INV-08 |
| Architecture | Collect resolution results, final artifact analysis, managed loader |
| Data | Component ID, digest, parent, occurrence, subject, and evidence |
| Testing | T01, T06, T07, and T10 |
| Operational evidence | Per-artifact inventory, runtime registration, and still-confirmed deployment links |

The deliverable to achieve is not just a table with more rows. It is a verifiable contract on what is known, what is missing, and how to go from a component to the exact release, running system, and accountable person.
