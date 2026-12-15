# Transitive dependency

## 1. What is a transitive dependency and why does it need separate security requirements?

A **transitive dependency** is a component that a system uses through another component's dependency relationship. If application A declares library B, and B depends on C, then C is a transitive dependency of A in the resolution context under consideration. B is a direct dependency because A declares that relationship.

Whether a relationship is direct or transitive depends on the root point, not an immutable property of a package. C can be transitive for A yet direct for B. If A adds a direct declaration for C, C's role in the graph also shifts; protection responsibilities do not diminish just because C previously sat multiple layers deep.

In the **Dependency and supply chain** chapter of the security requirements module, the challenge is turning risks from pulled-in components into concrete, measurable, evidence-backed requirements. The dependency list in a root declaration file is insufficient to conclude which components the application uses, where they came from, or whether vulnerabilities have been fixed.

An indirect library can parse untrusted data, handle authentication, load native code, or execute right during the build process. Adversaries do not need to alter dependencies the team explicitly declared if they can compromise a deeper link and get the pipeline to accept its artifact.

### Learning objectives

After this lesson, learners can:

1. Distinguish declarations, resolution outcomes, and components actually packaged or executed.
2. Identify every path introducing an indirect component into runtime or the build environment.
3. Write requirements for inventory, artifact sources, vulnerability assessment, and pipeline controls.
4. Choose between upgrading parent dependencies, managing versions, replacing, or excluding based on risk and compatibility.
5. Tie remediation decisions to graphs, release artifacts, test evidence, and exception deadlines.

## 2. From declaration list to actual graph

### 2.1. Three representations to distinguish

| Representation | Which question does it answer? | What does it not by itself prove? |
|---|---|---|
| Declared dependencies | Which components or constraints did the author request? | Final version, downloaded artifact, and release contents |
| Resolved graph | Which components/versions did the resolver pick for a specific configuration? | All code packaged, dynamically loaded, or fetched in other steps |
| Artifact and execution environment inventory | Which components does the release or build actually use? | That components lack vulnerabilities or are definitely unexploitable |

A project can have different results across runtime, test, build tools, annotation processors, operating systems, or profiles. Inventories must bind to specific configurations, platforms, and releases. Do not take a graph from a test command on a developer workstation as the sole evidence for production artifacts.

Graphs are often rendered as trees for readability, yet one component can have multiple parents and multiple paths from the root. Repeated or collapsed lines in reports do not mean only one relationship remains. If metadata contains cycles or cannot resolve fully, tools must handle them boundedly and report an undetermined state rather than dropping edges and marking the inventory complete.

### 2.2. Example with multiple paths to the same dependency

Package names, versions, and advisory codes in this lesson are hypothetical data for learning design; they do not describe real vulnerabilities in an existing product.

```text
report-service
├── http-adapter:3.2                  [direct, runtime]
│   └── token-parser:2.4              [transitive, runtime]
│       └── codec-core:1.6            [transitive, runtime]
├── export-engine:5.0                 [direct, runtime]
│   └── codec-core:1.6                [transitive, runtime]
└── test-fixture:2.0                  [direct, test]
    └── fixture-server:1.3            [transitive, test]
```

`codec-core:1.6` appears via two runtime paths. Excluding only the edge `token-parser → codec-core` leaves the path through `export-engine` intact. With a shared classloader and a resolution choosing one codec version, one artifact may serve multiple callers; with isolation or separate packaging, multiple versions can coexist. Read actual outputs instead of guessing from declaration diagrams.

`fixture-server:1.3` belongs to the test graph in the example and is not packaged into runtime. However, if it executes in CI with privileges to read secrets or write release artifacts, supply chain risks still require handling. “Not in the production JAR” does not mean “cannot affect production”.

### 2.3. Requested version differs from selected version

Suppose upgrading `token-parser` causes it to request `codec-core:1.8`, while `export-engine` still requests `1.6`. One cannot conclude the whole application now uses `1.8` solely from that change. Resolvers also apply version selection rules, platform/BOM constraints, overrides, lockfiles, profiles, and other packaging paths.

A resolver may prioritize a branch, a constraint, or a version per ecosystem rules. Do not assume tools always pick the newest or safest version. Evidence must specify the selected version and selection rationale for the exact configuration.

Even a displayed version `1.8` does not sufficiently identify an artifact if sources can swap contents under the same version. Bind components to permitted sources, artifact identifiers, and digests of used bytes. A digest only identifies contents; it does not prove the author is trustworthy or contents are non-malicious.

## 3. Threat model for transitive dependencies

### 3.1. Assets and trust boundaries

Assets to protect include application code and data, runtime process privileges, CI secrets, release artifacts, signatures/provenance, and post-update recoverability. The dependency graph is part of the chain bringing vendor code into those privilege domains.

```mermaid
flowchart LR
    M["Manifest, platform, and locks/constraints"] --> R["Resolver under controlled configuration"]
    S["External repositories and metadata"] --> R
    R --> G["Resolved graph + source + digest"]
    G --> B["Isolated build; control tools and processors"]
    B --> P["Packaged artifact"]
    P --> I["Inventory/SBOM and policy checks"]
    I --> D["Promote by digest and deploy"]
    A["New advisories and exploit evidence"] --> E["Re-evaluate running releases"]
    D --> E
    E --> F["Fix, mitigate, or time-boxed exception"]
```

Teams control root manifests yet usually do not control all metadata, maintainers, repositories, or code of deeper dependencies. Pipelines must decide which information is accepted, under what identities, and before external code executes.

### 3.2. Risk scenarios

| Code | Scenario | What must be proven |
|---|---|---|
| R1 | An indirect component has a vulnerability and processes untrusted input | Which releases are affected, dependency paths, and exploit conditions |
| R2 | A build tool or processor dependency executes code with high CI privileges | Pre-execution controls, isolation, and least privilege |
| R3 | Resolver fetches artifact from wrong source or altered content | Source policies, identifiers, digests, and trust chains |
| R4 | Shaded/repacked/vendored or dynamically loaded code missed by inventory | Reconciliation of graph with artifact and execution behavior |
| R5 | Overrides/exclusions clear alerts yet break app or leave other paths open | All paths addressed and compatibility/functional tests passed |
| R6 | Stale exceptions, reachability results, or assessment data | Scope, evidence, owner, and re-evaluation deadlines |
| R7 | Gate uses graphs, advisories, or scan results from another release | Digest bindings, configurations, and evidence freshness |

### 3.3. Known vulnerabilities and malware are two distinct problems

A scanner reporting zero alerts may simply mean available data has not identified an applicable vulnerability. It does not prove a package is non-malicious, download sources are accurate, or publishers are uncompromised.

Dependency confusion, maintainer account takeovers, artifact swapping, or registry abuse can affect both direct and indirect components. Auto-selecting the latest version does not solve those scenarios. Source policies, graph change reviews, build privilege controls, and provenance evidence must coordinate with vulnerability management.

## 4. Specifying inventory for the full closure to protect

### 4.1. Defining closure by purpose

A **dependency closure** is the set of components reachable along dependency relationships from a root within a defined scope. In security requirements, state the root, relationship types, configuration, platform, and collection timestamp; do not just say “scan all dependencies”.

The reference profile for `report-service` requires:

- Runtime graph of the release and inventory of libraries actually residing inside the release artifact or runtime environment.
- Test graph and build tool/processor/plugin graph capable of running in the pipeline, recorded separately to evaluate execution privileges.
- Identification of embedded/shaded code, native libraries, vendored code, and permitted extra download steps; unidentified parts must be recorded as undetermined.
- If the release is a container image, additionally link the runtime/base image inventory per deployment scope; a Java graph does not represent OS packages.

Do not force every build tool into the runtime SBOM. Preserve accurate roles and keep separate build inventories/evidence rather than lumping everything into one list and assessing them as if sharing the same exploitation path.

### 4.2. Minimum data for a component

| Field | Purpose |
|---|---|
| Component identity | Ecosystem, namespace/name, and version, avoiding name collisions across systems |
| Artifact identity | Variant/classifier/platform or attributes needed to pinpoint the exact binary |
| Digest and source | Link used bytes to permitted repository/proxy |
| Relationships and root path | Identify what pulled it in, remaining paths, and who needs to fix |
| Scope/phase | Runtime, test, build, processor, or extra loaded component |
| Location in release | Archive/layer/path or non-packaged runtime status |
| Resolution context | Commit, configuration, platform, lock/constraints, and resolution tool/config |
| Assessment reference | Advisories, context evidence, policy decisions, and exceptions if any |

Do not use JAR filenames as unique identifiers. An archive can be renamed, contain multiple components, or have names/versions misrepresenting contents. Evidence from resolvers and artifact analysis must complement each other.

### 4.3. SBOMs, lockfiles, and provenance play distinct roles

SBOMs describe components and relationships per generated data; quality depends on tools, scope, and identification capability. Lockfiles or locking mechanisms address preserving resolution results within tool-supported contexts. Provenance links artifacts to their creation process and attested attributes.

No single evidence type certifies “no vulnerabilities”. A locked graph can lock an easily attacked version; a signed SBOM can sign an incomplete list; valid provenance still needs cross-checking against trusted builders and policies.

Requirements must specify creation location, verification location, digest of the described artifact, and handling of unclassified components. For the production profile in this lesson, unidentified out-of-contract components or missing mandatory inventories are promotion blockers, not clean results.

## 5. Controlling sources and resolution outcomes

### 5.1. Permitted repositories and publishing rights

Resolvers must use approved source sets with mapping rules for internal and external namespaces. Do not let internal packages fall back to public registries merely because private sources fail or lack requested versions. Proxies/caches must also preserve sources and artifact integrity, not merely speed up downloads.

Repository credentials need least privilege and purpose-fitting scope. Jobs only reading dependencies must not hold rights to overwrite release artifacts or publish packages into internal namespaces. Do not expose repository tokens in logs when resolvers error out.

Checksums or signatures must be evaluated against trusted sources. If both artifact and checksum come from the same compromised source, matching does not by itself prove the content is organizationally approved. Policies must govern metadata sources, publishers, or approved digests fitting the threat model.

### 5.2. Reducing unreviewed changes

Release profiles need deterministic resolution outcomes, with versions/constraints and locking mechanisms or equivalent controls. Dynamic selectors, version ranges, or mutable-content artifacts require separate policies; do not let them silently alter graphs between verification and release builds.

When dependencies change, reviews need to inspect added/removed graph segments, new sources, executable tools, and privilege changes. A diff bumping one direct dependency version can pull in dozens of other components.

Caches must not become a route bypassing source/digest checks. Detect differing bytes for an approved identifier, retain evidence, and reject per policy. One configuration's lockfile also does not automatically lock plugins, toolchains, or external downloads outside that mechanism.

## 6. From advisory to impact conclusion

### 6.1. Do not equate severity with release risk

Assessments must identify exact component/version, advisory reliability, trigger conditions, runtime/build role, and privileges code can wield. Is the affected feature enabled? Does it process untrusted data? Are there execution paths via reflection, plugins, serialization, or native code missed by static tools?

For runtime vulnerabilities, library presence does not prove exploitation conditions are met. Conversely, seeing no calls in a static report does not suffice to conclude safety. For build tools, absence from runtime does not eliminate risks of stealing secrets or altering artifacts during builds.

### 6.2. Not-affected conclusions require evidence and deadlines

An assessment record may list: component and artifact digest, advisory, exclusion conditions, relevant config/features, verification method, owner, and mandatory re-evaluation events. When using VEX-style documents or records, check source and applicability scope rather than trusting merely a “not affected” field.

Reachability or “feature disabled” conclusions must be revisited when code, configurations, dependency graphs, or deployments change. Do not create global suppressions by package name that silence alerts on all future releases.

In the example, `ADV-DEMO-01` hypothetically affects `codec-core:1.6` when processing a report input type and has an illustrative fix `1.8`. This is lab data. In real systems, affected ranges and fixes must come from evidence sources accepted by organizational processes, not inferred from higher version numbers.

## 7. Addressing transitive dependencies without masking risk

### 7.1. Options and what to verify

| Option | When potentially appropriate | What to verify |
|---|---|---|
| Upgrade parent dependency | Vendor updated dependency and supports new combination | Other parent paths, final version, and functional changes |
| Manage/constrain transitive version | Need to pick fixed version and callers are compatible | Constraints take real effect; does not break ABI/API or behavior |
| Replace parent dependency or feature | Component unmaintained or overly privileged | Remaining code, data migration, and functional gaps |
| Exclude dependency | Proven unneeded by feature or valid replacement exists | No other paths remain and runtime does not error calling features |
| Temporary mitigation | Cannot update yet, yet controls block exploit conditions | End-to-end efficacy, deadline, monitoring, and risk owner |

No option counts as successful merely because a tool stops printing an alert line. Rebuild the graph, cross-check the artifact, and test affected functional paths. Address tests, processors, and build tools in their own scopes rather than runtime alone.

### 7.2. Example: upgrading parent and checking every path

Suppose `http-adapter:3.3` pulls in `token-parser:2.5` requesting `codec-core:1.8`. Post-upgrade, the path via `export-engine:5.0` still requests `1.6`. Upgrading `export-engine`, applying supported constraints, or swapping features may be required; results depend on resolvers and packaging.

The desired outcome for the example profile is no `codec-core:1.6` binary inside the affected release scope, the fixed component used properly, and all needed callers working. If a `1.6` copy is shaded inside a parent archive, external graph overrides might not change it. In that case, a parent build with updated embedded code or handling that exact archive is needed.

### 7.3. Example: managing versions in a Maven project

This XML snippet illustrates hypothetical coordinates from the lesson, not dependencies to install in real projects:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>example.learning</groupId>
            <artifactId>codec-core</artifactId>
            <version>1.8</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`dependencyManagement` manages versions/configurations when the dependency belongs to the corresponding graph; it does not add a library to an application just by appearing in the management list. A BOM/platform is also management data, not proof that packaged artifacts changed or the selected version is certainly safe.

After edits, read effective resolution results for the right module/profile and check the release artifact. If adding C as a direct dependency to control versions, understand that you altered the declared graph and assumed maintenance responsibility for it; do not add a line just to “force the scanner”.

Tests must exercise call paths from both `token-parser` and `export-engine`, including boundary data and error behavior. Successful compilation does not prove compatibility in behavior, reflection, serialization, native interfaces, or runtime class loading order.

### 7.4. Example: exclusion handles only one path

```xml
<dependency>
    <groupId>example.learning</groupId>
    <artifactId>http-adapter</artifactId>
    <version>3.2</version>
    <exclusions>
        <exclusion>
            <groupId>example.learning</groupId>
            <artifactId>codec-core</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

The exclusion in the example removes the component only from the dependency path configured via `http-adapter`; `export-engine → codec-core` can still pull it in. Do not equate one branch vanishing from a report with removing the entire component.

If parent code still needs the codec after removing all paths, the application can suffer class-loading errors or misbehavior. Disabling entire dependencies transitively can also leave many needed components missing. Use exclusions only when proving functionality does not need them or replacements meet contracts.

Scopes, optional dependencies, exclusions, and constraints follow ecosystem/configuration rules. Security requirements should state end-to-end desired behavior and actual evidence rather than assuming a keyword carries identical effect across all tools.

## 8. Embedding requirements into pipelines and operations

### 8.1. Controls before dependency code executes

Build plugins, processors, generators, or install scripts can execute before an artifact exists to scan. Identify them as code-executing consumers, control sources and versions, restrict network/write privileges, withhold production secrets from steps that do not need them, and separate build privileges from signing/releasing.

When pre-execution resolution/review steps exist, the metadata-processing tool itself must sit inside a restricted build domain. Do not let dependency checks trigger untrusted hooks with release privileges. End-of-pipeline scanning cannot undo a stolen secret or an external system tampered with during build steps.

### 8.2. Gates must bind to the released artifact

A reference flow:

```text
controlled_release_build(source, approved_config):
    context = identify_commit_platform_and_config(source, approved_config)
    graph = resolve_with_approved_sources_and_version_policy(context)
    record_graph_sources_and_artifact_digests(graph)
    enforce_build_tool_policy_before_execution(graph.build_tools)

    artifact = build_in_isolated_environment(context, graph)
    artifact_digest = digest(artifact)
    inventory = inspect_packaged_components_and_permitted_runtime_inputs(artifact)
    reconcile(graph.runtime, inventory)
    require no unexplained_component_or_missing_required_inventory

    assessment = assess_components(
        graph, inventory, trusted_advisory_snapshot, approved_policy
    )
    require assessment.permits_promotion
    evidence = bind_evidence(
        artifact_digest, context, graph, inventory, assessment,
        policy_version, advisory_snapshot_id, exceptions_with_expiry
    )
    authorize_promotion_for_exact_digest(artifact_digest, evidence)
```

Functions describe responsibilities, not APIs that provide guarantees out of the box. `reconcile` must explain valid differences like unpackaged test dependencies and flag unexplained differences, including embedded code. If runtime-loaded components exist, require inventory and policy for that path; if unmanageable, disable the corresponding capability in the release profile.

Do not scan artifact A then sign or deploy artifact B because of identical name/version. Evidence must link commit, graph/configuration, SBOM/inventory, assessment results, exceptions, and exact promoted artifact digest. Signed documents are useful only when consumers verify signatures, signing principals, scopes, and relevant policies.

### 8.3. Re-evaluating what is running

New advisories can emerge after a release has been accepted. Link inventories to current deployments to locate affected releases/instances rather than scanning only new pull requests.

When facing malicious dependencies or suspect builders, block related release paths, quarantine artifacts, and assess used secrets/privileges. Rebuilding from the same untrusted cache or merely bumping version metadata is insufficient to restore the trust chain. Verify permitted sources, builders, and inputs before re-releasing.

Rollbacks may select only artifacts still accepted by current policy. If an old release contains a newly confirmed dangerous component, do not auto-reopen expired exceptions to roll back. Disabling features, limiting traffic, or alternative recovery options may be needed per identified risk.

## 9. Specifying timelines, exceptions, and audits

### 9.1. Measurable reference profile

The following milestones are examples for `report-service`; organizations must choose based on risk and response capacity:

| Condition | Example requirement |
|---|---|
| Inventory/graph | Generated and bound for each release artifact prior to promote; do not reuse another release's graph |
| Advisory snapshot at gate | Successfully refreshed within last 24 hours; newly received relevant advisories must be processed even if prior snapshot is still within window |
| Triage relevant alerts | Completed within 24 hours of management system receiving signal |
| Applicable critical with exploit conditions and lacking satisfactory controls | Block new promotes; for existing production, fix or apply verified controls within 72 hours of confirmed impact |
| Profile exceptions | At most 7 days from issuance, bound to exact component/release/scope, no auto-renewal |
| Artifact and byte verification | All in-scope components identified or marked undetermined; mandatory unknowns must not be marked clean |

Do not wait out 72 hours if signs of exploitation or malware already exist; activate incident response and immediate controls accordingly. A remediation SLO is a profile's maximum handling deadline, not permission to keep operating despite active impact.

If advisory sources or scanners fail, status is unassessed per evidence severity and deadline, not “0 vulnerabilities”. When exceeding 24 hours or lacking mandatory evidence, gates must not promote new releases. Handling running deployments requires separate operational workflows; do not shut down the entire system simply because a scan service briefly fails.

### 9.2. Exceptions must be strictly scoped

Exception records need component/version/digest, advisory or risk, artifact/deployment, applicability conditions, rationale, mitigations, accountable owner, approving authority, and expiration date. Fix plans must tie to dependency paths and parent dependencies requiring change.

Exceptions must not apply to all future versions under a package name. Changes to artifacts, graphs, configurations, or exploit conditions must trigger re-evaluation. Upon expiration, gates reject using the exception; renewals require a new decision with updated evidence, not scripts auto-advancing dates.

### 9.3. Audits and metrics reflecting the real problem

Log resolution events, graph changes, artifact downloads, policy decisions, exception grants/expirations, and digest-bound promotions. Data fields need commit, config/platform, component/path, sanitized source, digest, advisory snapshot, policy version, decision, timestamp, and actor.

Do not write repository tokens, credential-bearing URLs, secret environment variables, or full config contents into logs. Scanner/SBOM reports can expose internal architecture; appropriate access rights and retention policies are required.

Useful metrics include releases lacking mandatory inventory, unidentified components, expiring exceptions, triage/fix times, and deployments still affected. Counting total alerts or direct dependencies is insufficient to reflect full-graph risk. A “100% coverage” figure must state denominator and scope; do not infer it proves all embedded code has been detected.

## 10. Matrix of risks, requirements, and acceptance evidence

The word “must” below describes obligations of the reference profile, without claiming example milestones are universal standards. Feature owners own component usage; build/release platforms own corresponding enforcement; security teams support policies and risk assessment.

| ID / risk | Verifiable requirement | Enforcement point / owner | Cases and evidence |
|---|---|---|---|
| TD-01 / R4, R7 | Every release must have a per-config graph and runtime inventory; build/test/tooling identified in separate scopes. | Resolver, artifact analysis; build and feature teams | AC-01: deep, test-only, build-only, and embedded code have accurate states, unknowns not dropped. |
| TD-02 / R1, R5 | For components needing remediation, identify all paths from root in scope; removing one edge does not count as full removal. | Graph analysis; feature team | AC-02: remaining path via export-engine keeps codec under evaluation. |
| TD-03 / R3 | Artifacts must come from permitted sources, bound to ID and digest; wrong sources or mismatched bytes rejected. | Repository/proxy and resolver; supply chain platform | AC-03: test fallback source and swap bytes; cannot build/promote with that artifact. |
| TD-04 / R3, R7 | Releases must have versions/constraints and outcome locking/controls; drift between check and build detected. | Resolver, cache, and gate; build/release | AC-04: changing metadata/selectors/cache alters graph so old evidence is not reused. |
| TD-05 / R2 | External tools/plugins/processors must pass policy before execution and run with least privilege, separated from unnecessary signing/release rights. | Builder and CI identity; build platform | AC-05: fixture build cannot read production secrets or write out-of-band promoted artifacts. |
| TD-06 / R1, R6 | Assessments must specify component, advisory, applicable conditions, phase, and evidence; not-affected conclusions have scope and re-evaluation triggers. | Assessor and application owner | AC-06: changing features/config/graph forces review of old conclusions. |
| TD-07 / R1, R5 | Upgrades/overrides/exclusions accepted only after checking graph, artifact, and compatibility of relevant callers. | Build, test, and change review; feature team | AC-07: old version gone outside valid exceptions and parse/export paths still meet contracts. |
| TD-08 / R4, R7 | Graph/SBOM/assessment/exception evidence must bind to exact artifact digest and context; promote only permitted digests. | Gate and deploy; release team | AC-08: swapping artifact or using another release's SBOM is rejected. |
| TD-09 / R1, R7 | Gate must handle missing/failed/stale evidence; advisory snapshots >24h or missing mandatory checks never become clean results. | Gate, evaluation data; platform and security | AC-09: scanner errors, stale feeds, and unidentified components block promote per policy. |
| TD-10 / R1, R6 | Triage in 24h, handle applicable criticals in 72h from confirmation; exceptions max 7 days, no auto-renewal. | Risk management and deployment inventory; feature owner | AC-10: controlled clocks prove deadlines, expirations, and exception scopes enforced. |
| TD-11 / R3, R7 | Audits must trace decisions to source/component/digest/context/policy and mask credentials across all in-scope outputs. | CI, proxy, gate, and audit; operations | AC-11: reconcile full event trail, zero fixture secret markers in logs/error reports. |
| TD-12 / R2, R6 | New advisories and supply chain incidents must pinpoint affected deployments; recovery/rollback does not bypass current policy. | Inventory, incident, and deploy; ops/release | AC-12: locates exact running releases, blocks dangerous rollbacks, and re-releases from accepted inputs. |

## 11. Example tests and acceptance criteria

### 11.1. Controlled test environment

Use fixture packages/repositories matching the Section 2 graph, benign artifacts with known digests, and hypothetical advisory `ADV-DEMO-01`. The fixture set can include a shaded version, a test-only component, and a plugin that only tries accessing a sandbox marker; do not use real malware or real production credentials.

Each case needs evidence at the resolver, artifact, and gate/deploy decision points. Valid paths must work: if all dependency downloads fail because a test registry is broken, failing to promote does not prove policies distinguish properly.

### 11.2. Acceptance cases

**AC-01 — Context-aware inventory, tracing TD-01.**

Given the sample graph and a release with runtime components, test-only fixtures, build-only tools, plus an archive embedding the codec; when generating release graph/inventory; then phases are distinguished and embedded/unidentified components are detected or clearly noted. A mandatory undetermined component must block complete inventory status, not silently become absent. Runtime SBOMs are not required to list unpackaged tools as if running in runtime.

**AC-02 — Multiple paths to the same component, tracing TD-02.**

Given codec entering via `token-parser` and `export-engine`; when excluding only the `http-adapter` branch; then graph/artifact still shows the remaining path and the `ADV-DEMO-01` assessment does not vanish. When addressing all paths, prove no old binary remains in scope, including separately packaged copies if any.

**AC-03 — Source and digest, tracing TD-03.**

Make the private repository fail to find a package and serve a same-named package from an out-of-policy source; the resolver must not auto-accept fallback. Next, alter bytes of a fixture version while keeping identifiers; digest checks must detect and block use per policy. Control case is an artifact from an allowed source/digest downloading and processing cleanly. Do not check only checksums self-provided by the same byte-altered source.

**AC-04 — Resolution drift, tracing TD-04.**

After generating verification evidence, alter dynamic selector metadata, constraints, or fixture cache contents before build. The system must preserve approved results or detect drift and force re-resolution/re-evaluation. Run runtime and test configurations separately to confirm one config's lock or evidence does not implicitly substitute for the other.

**AC-05 — Dependencies running during build, tracing TD-05.**

Have a fixture plugin/processor attempt benign probes: reading an ungranted hypothetical secret path, making network calls outside allowlists, or writing to signing/release areas. Pre-execution policies and sandboxes must deny out-of-scope capabilities, generate audits, and keep ungated artifacts out of release. The plugin's absence from the runtime SBOM must not cause this case to be skipped.

**AC-06 — Impact condition assessment, tracing TD-06.**

With the hypothetical advisory, create a config disabling the affected processing path and record evidence/scope for the corresponding conclusion. Then enable the feature or change callers/graphs so conditions can apply; the old conclusion must no longer apply automatically. Test a case where reachability tools miss a reflection path; undetermined status must not serve as definite proof of non-impact.

**AC-07 — Fixing properly while maintaining compatibility, tracing TD-07.**

Apply each option—parent upgrade, version management, and exclusion—on fixtures. Post-change, inspect actual versions/digests and embedded copies; exercise normal parse/export flows, boundary data, and errors. An override that clears alerts yet causes class-loading errors or wrong report contents must be rejected. A valid fix must satisfy both policy and functional contracts.

**AC-08 — Binding evidence to releases, tracing TD-08.**

Assess artifact A then attempt promoting B with the same name/version but different digest; gate must reject. Try attaching an SBOM, graph, or exception from another release, config, or mismatched platform; the system must detect the mismatch. Control case is promoting the exact permitted digest alongside valid evidence.

**AC-09 — Failures and data freshness, tracing TD-09.**

Force scanner errors, return reports missing mandatory parts, or age the latest successful advisory update past 24 hours. Gate must not interpret those cases as zero risk. Intake a new relevant advisory while the old snapshot is still under 24 hours; affected releases must be re-evaluated against the new signal rather than waiting for snapshot expiration to act.

**AC-10 — Deadlines and exceptions, tracing TD-10.**

Use controlled clocks to measure signal intake to triage within 24 hours and applicable critical confirmation to remediation within 72 hours. Create a fixture exception capped at 7 days, then test using it with another version/digest or past expiration; gate must reject. Graph/config changes invalidating exception assumptions must trigger re-evaluation. Do not mark passing merely because a time-boxed ticket was filed if overdue states go undetected or unhandled.

**AC-11 — Audit and sensitive data, tracing TD-11.**

Execute resolution, source rejection, graph changes, exception issuance, and fixture promotion. Reconcile actor, component/path, digest, context, advisory snapshot, and policy version. Use a marked fixture repository token to inspect CI logs, resolver errors, reports, and diagnostic artifacts; the marker must not leak. Reports must keep enough identifiers to investigate even with sensitive URLs masked.

**AC-12 — Post-release advisories and recovery, tracing TD-12.**

Deploy two fixture releases with different graphs then intake `ADV-DEMO-01`; inventory must pinpoint affected releases/deployments and open owned remediation tasks. Attempt rolling back to a policy-blocked digest; deploy must not skip gates merely because it previously succeeded. With signals of tampered builders or caches, workflows must quarantine affected inputs and re-release only when current source/build evidence meets requirements.

### 11.3. Dossier acceptance criteria

Acceptance dossiers must link TD-01–TD-12 to owners, enforcement configurations, artifact digests, and AC-01–AC-12 results on the real architecture. The cases above are test specifications to execute, not claims that a specific system has already run and passed.

Evidence must explain non-applicable or undetermined parts; do not use a clean report to conceal uncollected areas. When changing resolvers, repositories, packaging tools, classifiers/platforms, processors, or policies, re-run affected cases and update conclusions.

## 12. Misconceptions to avoid when writing requirements

| Insufficient phrasing | Clearer specification |
|---|---|
| “Review only libraries added by our team.” | Define runtime/build closures and code sources per release, including all in-scope indirect levels. |
| “Having a lockfile means it's safe.” | Verify controlled graphs/bytes and assess risks of exact locked components. |
| “Add an exclusion to clear alerts.” | Prove all paths and embedded copies are handled, preserving functionality and privileges. |
| “Low severity or unreachable, so ignore permanently.” | Record context, evidence, deadline, and re-evaluation events; separate missing data from unaffected. |
| “Having an SBOM or signature achieves supply chain security.” | Verify scope, trust sources, digest binding, and artifact usage policies. |
| “Scanning at the end of the pipeline is enough.” | Control build-time executing code prior to run, assess artifacts before promote, and monitor post-release advisories. |

A good requirement on transitive dependencies answers which components entered the system, via which paths, from which sources, where they can execute, and on what evidence they were accepted. Graphs clarify relationships; inventories confirm actual scope; policies and tests turn those observations into verifiable release decisions.
