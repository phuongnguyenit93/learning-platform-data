# Storage and Distribution

## 1. Role of Storage and Distribution in DSL Architecture

A Domain-Specific Language (DSL) often has multiple coexisting artifacts: syntax definitions, semantic rules, parsers, validators, interpreters or code generators, supporting libraries, and programs written in that DSL. When a DSL is used across a team or multiple systems, it is necessary to determine how these artifacts are stored, versioned, and delivered to the right execution environments.

**Storage** answers questions such as:

- Where is user-authored DSL code stored and in what format?
- How are language definitions, schemas, grammars, and libraries managed?
- Are syntax trees or compilation outputs stored, or regenerated from source when needed?
- How can a previously executed configuration version be restored?

**Distribution** answers questions such as:

- Where do DSL authors obtain the compiler, runtime, plugins, and libraries?
- Does an application obtain DSL programs by bundling them, downloading from a registry, or fetching via an API?
- How do we ensure execution environments use the exact right language version and dependencies?
- How are updates released without breaking existing DSL programs?

Both concerns directly affect reproducibility, maintainability, scalability, and DSL operations. A language with good syntax but no clear mechanism for storage, release, and upgrades is difficult to operate reliably in production.

## 2. Categories of Data to Store

Do not treat everything related to a DSL as a single file type. A system typically has at least four categories of data.

| Data category | Contents | Examples |
|---|---|---|
| DSL definition | Syntax, schemas, data types, semantic rules, and language version | ANTLR grammar, JSON Schema, type definitions |
| DSL programs | Content authored by users or dev teams in the DSL | Rule files, workflows, YAML, SQL |
| Generated artifacts | ASTs, bytecode, auto-generated source code, compiled packages, or indexes | AST cache, Java source generated from DSL, compiler package |
| Operational data | Release history, execution state, logs, results, audit records | Execution records, audit logs, deployment records |

These categories have different lifecycles. DSL definitions change when language developers release a new version. DSL programs change with business requirements. Compiled artifacts can be regenerated from source and the right toolchain. Operational data must be stored per audit policies, retention periods, and recovery requirements.

For example, an automation platform might store:

- Workflow definitions and DSL versions in Git.
- Compiler releases in an artifact repository.
- User-created workflows in a database or object storage.
- Parsed ASTs in a cache to reduce load times.
- Workflow execution history in a database for lookup and auditing.

Separating data categories helps choose the right storage technology and avoids turning one data store into a catch-all bucket.

## 3. Storing DSL Source Code

### 3.1. Source Code Is Usually the Source of Truth

For textual DSLs, source code is the human-readable, reviewable, and version-control-friendly representation. Example:

~~~yaml
languageVersion: "2.1"
workflow:
  name: publish-report
  steps:
    - action: load-data
      source: monthly-sales
    - action: generate-report
      format: pdf
    - action: publish
      destination: report-archive
~~~

The file above describes a workflow. It can be stored alongside application code in Git, in a configuration repository, or managed via a dedicated DSL storage service. The choice depends on who authors the content, update frequency, collaboration needs, and deployment style.

With DSL programs managed in Git, a team can:

- Inspect change history and see who modified a rule.
- Review changes via pull requests.
- Diff two versions before releasing.
- Pin a specific tag or commit to a deployment.
- Roll back to a known-good configuration.

If business users need to edit programs through a UI, the system can store content in a database or object storage. Wherever it is stored, retain version history along with author info, modification timestamp, approval status, and language version.

### 3.2. Choosing a Storage Format

Storage formats should reflect the nature of the DSL:

- **Plain text or custom syntax:** fits DSLs with an independent grammar requiring comments, block structures, or expressions.
- **JSON or YAML:** fits declarative DSLs with clear data structures that need exchange across multiple systems.
- **Relational database:** fits when DSL programs are managed as records with ownership, approval workflows, versioning, and links to users or projects.
- **Object storage:** fits large files, release bundles, attachments, and immutable archives.
- **Git repository:** fits source code requiring reviews, branching, merging, and detailed change history.

There is no single best format for every DSL. An expression-heavy DSL can become hard to read if forced into deeply nested JSON. Conversely, a declarative DSL with many fields and lists may be easier to validate when represented in YAML or JSON.

### 3.3. Preserving Original Content

When users edit a DSL, decide whether the system must preserve exact original formatting or only preserve program meaning.

A parser usually converts text into an Abstract Syntax Tree (AST). The AST captures syntactic structure and meaning, yet may omit comments, whitespace, optional parentheses, or original formatting. If the system serializes an AST back to a file, the result may be semantically equivalent without matching the exact text the user entered.

There are two common storage patterns:

1. Keep the original source code as the canonical source of truth, treating the AST as derived, regenerable data.
2. Use a structured model as the canonical source of truth while storing positions, comments, and formatting metadata if near-original text reconstruction is needed.

For developer tooling and configurations reviewed in Git, keeping original source code is usually best. For visual editors, a structured model may be canonical; however, rules must be defined for preserving comments, element ordering, and extension fields unknown to the current version.

## 4. Storing ASTs and Compiled Artifacts

The DSL processing pipeline can typically be represented as follows:

~~~mermaid
flowchart TD
    A["DSL Source Code"] --> B["Parser"]
    B --> C["AST"]
    C --> D["Semantic and Type Checking"]
    D --> E["IR or Execution Plan"]
    E --> F["Interpreter / Code Generator"]
    F --> G["Execution or Target Program"]
    C -.-> H["AST Cache"]
    E -.-> I["Artifact Cache"]
~~~

An AST (Abstract Syntax Tree) is a tree structure describing parsed syntactic elements. An Intermediate Representation (IR) is a representation suited for subsequent optimization, checking, or code generation passes. Depending on architecture, a compiler may emit bytecode, code in another language, or an execution plan.

### 4.1. Should ASTs Be Persisted?

Storing ASTs can reduce re-parsing time for large programs or allow multiple services to share a normalized representation. However, an AST depends on parser version, grammar, and sometimes compiler version. If the grammar changes, old ASTs may become incompatible.

Therefore, if storing ASTs, metadata should state at least:

- DSL identifier and version.
- Parser or compiler version that generated the AST.
- Relevant schema or semantic rule set version.
- Hash of the input source code.
- AST serialization format version.

When any factor affecting parsing changes, the system must determine whether the cached AST is still valid. If not, regenerate it from source.

### 4.2. Caches vs. Canonical Data

ASTs, IRs, and bytecode are usually derived data. If they can be reliably reproduced from source code and a deterministic toolchain, they can be stored in a cache or artifact repository. Never let a cache become the sole copy of a program, because caches can be evicted, expire, or become incompatible.

A cache key should depend on the inputs that genuinely affect the output, such as:

~~~text
hash(source) + languageVersion + compilerVersion + dependencyLock
~~~

Using only filename or modification timestamp risks returning stale cache entries after the grammar, libraries, or compiler have changed.

### 4.3. Storing Code Generation Outputs

If a DSL generates Java, SQL, or deployment configuration, distinguish human-maintained source code from auto-generated code. Generated code can be stored as an artifact for deployment or debugging, yet must remain traceable to:

- Source DSL code.
- Compiler version.
- Versions of libraries or plugins.
- Build parameters.
- Build hash or identifier.

This information enables reproducible builds and explains why two builds might differ.

## 5. DSL Versioning

A DSL system has multiple types of versions that should not be collapsed into a single number:

| Version | Meaning |
|---|---|
| Language version | Syntax and semantics version that a DSL program follows |
| Compiler/runtime version | Version of the tool that parses, checks, and executes the DSL |
| Package/library version | Version of libraries or extensions used by the DSL program |
| Program revision | Revision of the DSL document or program itself |
| Artifact version | Version of the built and published bundle |

For example, a workflow might declare language version 2.1, be compiled with compiler 3.4.0, depend on library `sales-actions` 1.8.2, and have revision 42. These numbers answer different questions when reproducing or investigating a run.

### 5.1. Language Versions and Compatibility

As a DSL evolves, changes generally fall into one of three categories:

- **Backward-compatible:** old programs keep their meaning and run on the new compiler.
- **Feature additions:** new syntax or behavior is added without altering existing programs.
- **Breaking changes:** removing a construct, altering expression meaning, or tightening validation rules.

Clear versioning rules help users know which programs require edits. For example, a `major.minor` language version might be used: major bumps may contain breaking changes; minor bumps add compatible features; patches fix implementation bugs without changing public semantics. This is a policy chosen by the DSL project, not a mandatory rule for all languages.

### 5.2. Declaring Versions Inside Programs

A program should declare the language version it uses or carry equivalent metadata:

~~~yaml
languageVersion: "2.1"
name: monthly-report
steps:
  - action: load-data
    source: monthly-sales
  - action: export
    format: pdf
~~~

When loading a program, the runtime can check this version and choose the matching parser, schema, or compatibility mode. If the requested version is unsupported, the system should report a clear error rather than silently interpreting it under a different version.

### 5.3. Migration and Deprecation

When legacy DSL constructs need replacement, a migration tool can convert them automatically or semi-automatically. A typical path includes:

1. Marking old syntax as deprecated and issuing warnings.
2. Documenting the new syntax and rationale for change.
3. Providing tooling to check whether existing programs are affected.
4. Providing a migration tool if the transformation is unambiguous.
5. Maintaining compatibility tests for legacy programs during the transition period.
6. Removing old syntax only according to the published versioning policy.

Migrations should support previewing changes and preserving backups of originals. Never automatically overwrite production programs in bulk without an approval process and rollback capability.

## 6. Packaging and Distributing a DSL

DSL distribution can mean distributing tooling to author the language, distributing DSL programs to the runtime, or both. Distinguish the following models.

### 6.1. Bundling with the Application

An application can bundle the parser, compiler, or runtime together with DSL programs. This produces a single deployable unit and guarantees tool versions stay synchronized with the application version.

This fits when the DSL is used internally by a single application, the number of programs is small, and the DSL lifecycle is tightly tied to the application lifecycle.

The limitation is that updating the compiler or a DSL program may require rebuilding and redeploying the application. If multiple applications share one DSL, keeping versions synchronized can also become complex.

### 6.2. Distribution via Package or Artifact Repository

Compilers, runtimes, plugins, and DSL libraries can be packaged as artifacts and published through a package registry or artifact repository. For instance, Java libraries can be published as Maven artifacts; Gradle plugins can be distributed via a plugin portal or private repository.

A DSL package should include:

- Unique name and version.
- Compatible language version metadata.
- Dependency list.
- Required grammar, schema, or resource files.
- Compiler, runtime, or plugin if provided by the package.
- Documentation, examples, and release notes.
- Hash or signature to verify integrity and provenance.

A package manager resolves dependencies and fetches exact versions. For environments requiring reproducible builds, pin dependency versions or use a dependency lock file rather than always pulling latest.

### 6.3. Distribution via a DSL Registry

A DSL registry is a service that stores and serves programs, modules, schemas, or packages by identifier and version. The registry can be an internal service or a component of the DSL platform.

For example, a rules system might store modules:

- `pricing/discount-policy:2.3.0`
- `shipping/zone-rules:1.4.1`
- `fraud/transaction-checks:5.0.0`

Applications request a module by explicit identifier and version. The registry returns the content along with metadata, signatures, or checksums. Multiple services can thus share rules, and operations teams can manage releases centrally.

A registry must support access control, version history, release states, search, and retention policies. For business-critical programs, establish a review and approval workflow before promoting a version to production status.

### 6.4. Distribution via API or Control Plane

Instead of fetching files directly, an application can pull DSL programs through an API. A control plane manages versions, permissions, and decides which program applies in each environment. The runtime (data plane) fetches the approved version and executes it.

This model fits when there are many runtimes, centralized configuration updates are required, or per-tenant policies are managed. However, it increases dependence on the network and central service. Define what the runtime does when the registry or control plane is temporarily unreachable: continue using a cached copy, refuse to start, or fall back to a safe state.

## 7. Reference Architecture for a DSL Platform

A shared DSL platform can be organized into the following components:

~~~mermaid
flowchart LR
    U["DSL Author"] --> E["Editor / CLI / API"]
    E --> S["Source Store"]
    S --> V["Version & Review"]
    V --> C["Compiler Service"]
    C --> A["Artifact Repository"]
    A --> R["Runtime"]
    R --> O["Execution Store / Logs"]
    P["Package Registry"] --> C
    P --> R
    M["Monitoring & Audit"] --- V
    M --- R
~~~

Component roles:

- **Editor, CLI, or API:** creates, edits, validates, and submits DSL programs.
- **Source Store:** stores source content and revision history.
- **Version & Review:** manages versions, approval state, and release permissions.
- **Compiler Service:** parses syntax, checks semantics, resolves dependencies, and produces artifacts.
- **Artifact Repository:** stores immutable artifacts by ID, version, and hash.
- **Package Registry:** distributes compilers, runtimes, plugins, and extension libraries.
- **Runtime:** loads approved artifacts and executes according to policy.
- **Execution Store and Logs:** stores execution state, results, and investigation records.
- **Monitoring & Audit:** tracks administrative actions, releases, and execution behavior.

Not every system needs to deploy each component as an independent service. At small scale, the source store, compiler, and registry can live in the same application. As traffic and team count grow, boundaries can be split out to scale independently.

## 8. Workflow from Authoring DSL to Runtime

A controlled release workflow can consist of:

1. User creates or edits a DSL program in an editor, IDE, or repository.
2. System validates format, checks language version, and verifies required fields.
3. Compiler parses syntax, checks types, and validates semantic rules.
4. System resolves dependencies, builds the artifact, and records build input metadata.
5. Automated tests run against the program or artifact.
6. Authorized reviewers review and approve the version.
7. Immutable artifact is published to the registry or repository.
8. Runtime loads the exact approved artifact and configuration.
9. Execution records version IDs, results, and audit information.

An example CI/CD pipeline for a DSL can be depicted as follows:

~~~mermaid
flowchart TD
    A["Commit DSL program"] --> B["Lint and validate"]
    B --> C["Compile"]
    C --> D["Unit / Integration tests"]
    D --> E{"Review and approval"}
    E -->|Approved| F["Publish artifact"]
    E -->|Rejected| G["Fix program"]
    G --> A
    F --> H["Deploy or update runtime"]
    H --> I["Monitor and audit"]
~~~

Crucially, the version that was tested must be the version that is released. If the system recompiles from latest source when the runtime starts up, the running program might differ from the reviewed version. Publishing immutable artifacts prevents this discrepancy.

## 9. Managing Dependencies Between DSL Modules

A DSL program can use modules, functions, schemas, or plugins published by other teams. For example, a workflow calls `sales-actions`, which in turn depends on `common-types`.

During distribution, manage:

- Exact package identifiers and versions.
- Accepted version ranges.
- Direct and transitive dependency relationships.
- Conflict resolution rules when two packages require conflicting versions.
- Hashes of downloaded packages.
- Allowed registry sources.

For applications needing reproducibility, generate a lock file or build manifest recording all resolved dependency versions. The runtime must not automatically swap in a newer library version just because one exists.

If the DSL allows third-party plugins, decide whether plugins run in-process or in an isolated environment. In-process plugins may have broader access, requiring strict checks on publisher source, signatures, granted permissions, and compatible versions.

## 10. Security and Integrity in Storage and Distribution

DSL programs may contain logic affecting money, customer data, infrastructure, or production workflows. Storage and distribution must therefore enforce appropriate safeguards.

### 10.1. Authentication and Authorization

Not every user should be allowed to edit or release every program. Permissions can be scoped by project, tenant, environment, and action:

- Read programs.
- Create revisions or edit content.
- Review and approve.
- Publish versions.
- Deploy to production.
- Revoke or deprecate versions.

Apply the principle of least privilege. Someone authorized to edit content does not necessarily have permission to deploy that content to production.

### 10.2. Integrity and Provenance Checks

Artifacts pulled from a registry must have their hash or signature verified. Release metadata should identify who or which pipeline built the artifact, from which commit, with which compiler, and when. This helps detect artifacts tampered with outside the standard pipeline.

Package registries must protect credentials, restrict write permissions, and record audit logs. Overwriting an already-published version must be disallowed if system convention treats versions as immutable.

### 10.3. Never Store Secrets Directly in the DSL

DSL programs often need connection details or credentials. Never embed passwords, tokens, or private keys directly into source files or packages. Instead, reference secrets by name or identifier; the runtime fetches secret values from a secret manager with restricted permissions.

Example:

~~~yaml
connection:
  endpoint: https://api.example.internal
  credentialRef: secrets/report-service-token
~~~

Here, the DSL contains only a reference. The secret value is supplied at execution time under the runtime's identity. Logs and error messages must also avoid exposing secret values.

### 10.4. Restricting Execution Capabilities

If a DSL permits calling functions, plugins, or accessing files or networks, the runtime must apply an appropriate sandbox or permission policy. A DSL program should not automatically inherit all permissions of the host server process simply because it is stored in a trusted registry.

Restrictions can cover:

- Permitted functions and modules.
- Accessible directories and resources.
- Permitted network connections.
- Execution time, memory, and processing step counts.
- Concurrency limits.

DSL definitions and programs must also undergo input validation. Do not treat a syntactically valid program as safe to execute.

## 11. Reproducibility, Rollback, and Operations

An execution must record enough information to identify the exact program and environment that produced the result. Metadata typically includes:

| Field | Purpose |
|---|---|
| Program ID and revision | Identifies the specific program |
| Language version | Selects the right syntax and semantic rules |
| Compiler/runtime version | Identifies how it was parsed or executed |
| Dependency lock | Identifies libraries and plugins |
| Artifact hash | Verifies the artifact matches the published release |
| Environment ID | Identifies the execution environment |
| Execution ID and timestamp | Looks up a specific run |

When rolling back, the system should be able to point the runtime back to a previously published artifact. Rollback must include compatible dependencies, environment configuration, and related data policies. Reverting program code while ignoring schema or data changes may not restore prior behavior.

For systems with multiple runtimes, staged rollout strategies can be used:

- Canary: roll out to a small percentage of runtimes or users first.
- Rolling update: update groups of runtimes sequentially.
- Blue-green: maintain two environments and shift traffic after verification.

Strategy choice depends on DSL impact, ability to run multiple versions concurrently, and service interruption tolerances.

## 12. Example Structure of a DSL Package

A package distributing a language or module might have the layout:

~~~text
monthly-report-dsl/
├── manifest.yaml
├── grammar/
│   └── ReportDsl.g4
├── schema/
│   └── report.schema.json
├── libraries/
│   └── report-functions/
├── examples/
│   ├── monthly-report.dsl
│   └── quarterly-report.dsl
├── tests/
│   ├── valid/
│   └── invalid/
├── docs/
│   └── usage.md
└── artifacts/
    └── compiler-output/
~~~

Example manifest:

~~~yaml
package:
  name: monthly-report-dsl
  version: 1.4.0
  languageVersion: "2.1"
  compilerCompatibility: ">=3.2.0 <4.0.0"

dependencies:
  - name: common-report-types
    version: "2.0.1"

artifacts:
  grammar: grammar/ReportDsl.g4
  schema: schema/report.schema.json
~~~

The manifest helps the package manager or compiler understand package identity, version, compatibility, and dependencies. This is an illustrative example; real structure and field names depend on the specific DSL ecosystem being built.

In many projects, temporary build or cache directories should not be included in source packages. Publish only the files needed to use, verify, or reproduce artifacts. If a package contains executable code, verify its origin and permissions before allowing installation.

## 13. Choosing a Storage and Distribution Model

No single architecture fits every DSL. Choose based on scale and usage patterns:

| Scenario | Suitable storage and distribution approach | Key considerations |
|---|---|---|
| DSL used inside a single application | Store files in the same repo; bundle compiler/runtime with the app | Version alignment with application releases |
| Multiple teams developing the DSL | Git for source; package registry for compiler and libraries | Review, access control, and compatibility |
| Business users editing rules | Source store or revisioned database; registry for approved releases | Authorization, audit, and rollback |
| Multiple runtimes sharing config | Registry or API serving immutable versions | Caching, availability, and offline fallback policy |
| DSL producing large or slow-to-build artifacts | Object storage or artifact repo; cache by input hash | Reproducible builds and artifact expiration cleanup |
| Multi-tenant or multi-environment | Shared store with permission partitioning, namespaces, and per-tenant versions | Data isolation and release control |

An architecture can combine multiple approaches. For example, source code managed in Git, compiler published to a Maven repository, user programs stored in a database, artifacts kept in object storage, and runtimes pulling approved versions via an API.

## 14. Common Pitfalls

### Failing to Record the Language Version

When programs store only content without recording the DSL version, a runtime may interpret the same file under newer rules and produce different behavior. Store the language version or equivalent metadata with every revision.

### Running `latest` in Production

If the runtime always pulls `latest`, a package release can alter behavior without a corresponding review. Pin concrete versions and roll out changes through a controlled process.

### Storing Only AST or Bytecode

Without keeping source code or an editable canonical representation, reviewing original intent, diffing, and migrating becomes difficult. Define the canonical source of truth and retention policy clearly.

### Caches Not Keyed by Compiler Version

Caches generated by an older compiler may be invalid for a newer compiler. Cache keys must include all versions and dependencies affecting the output.

### Overwriting Published Artifacts

Two artifacts with the same name and version but different contents break reproducibility. Treat published artifacts as immutable; any content change must create a new version.

### Missing History and Audit Trails

When a rule changes, operations needs to know who edited it, who approved it, which version was deployed, and which runs were affected. Record revisions and key events according to audit policy.

### Distributing Plugins Without Permission Controls

Plugins can execute arbitrary code in-process. Verify provenance, restrict permissions, check compatibility, and isolate plugins from external sources.

## 15. Step-by-Step Design Guide

When designing storage and distribution for a new DSL, follow this sequence:

1. **Inventory artifacts.** Distinguish language definitions, DSL programs, libraries, compiled artifacts, and execution data.
2. **Choose the canonical source of truth.** Determine whether source code, a structured model, or a revisioned document is primary.
3. **Select storage backends.** Evaluate Git, databases, object storage, or package registries based on how data is created and consumed.
4. **Design identifiers and versions.** Explicitly track language version, compiler version, package version, and program revision.
5. **Decide what is cached.** Identify which ASTs or artifacts can be regenerated and define cache invalidation rules.
6. **Choose distribution channels.** Bundle with the app, use a package manager, registry, or API depending on runtime count and user groups.
7. **Establish a release workflow.** Validate, compile, test, review, approve, and then publish immutable artifacts.
8. **Secure data and execution.** Apply authentication, authorization, signatures, secret management, sandboxing, and auditing.
9. **Design rollback and recovery.** Retain prior versions, build metadata, and traceability to executed programs.
10. **Monitor operations.** Track load times, compatibility errors, compile errors, cache hits, execution counts, and release status.

## 16. Conclusion

Storage and distribution are essential parts of DSL architecture when a language is used in real systems. Distinguish source code, language definitions, intermediate representations, artifacts, and operational data; each has its own lifecycle and storage requirements. Source code or canonical models must be versioned, while derived ASTs and artifacts must be tied to the compiler, grammar, and dependencies that produced them.

A strong distribution mechanism delivers the exact right compiler, runtime, libraries, and programs to target environments. Registries, package managers, APIs, and CI/CD pipelines enable controlled releases. Signatures, authorization, secret management, sandboxing, auditing, and rollback capabilities protect both system integrity and safety.

When designing a DSL architecture, establish which data is canonical, which version governs interpretation, how artifacts are produced and distributed, and how the runtime behaves when dependencies or distribution services are unavailable. These decisions provide the foundation for a DSL to evolve, deploy, and operate reliably over the long term.
