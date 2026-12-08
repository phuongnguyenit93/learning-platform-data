# Integrating Generated Artifacts

In a system using a Domain-Specific Language (DSL), a compiler or generator can produce many kinds of outputs: source code, configuration, schemas, client APIs, documentation, metadata, resources, or deployment packages. Collectively, these outputs are called **generated artifacts**. Producing a new file is only part of the workflow. The artifact must also connect to the framework and workbench so other components can discover, compile, validate, display, package, and consume it properly.

**Integrating generated artifacts** is the process of incorporating generator outputs into the lifecycle of a project or development tool. This process covers defining artifact contracts, managing locations and metadata, registering with the framework, configuring builds and runtimes, linking dependencies, preserving source mappings, managing versions, and handling updates or removal of obsolete artifacts.

If files are simply written to an arbitrary directory, the framework may fail to locate generated classes, the build system may skip new sources, the IDE may fail to index symbols, or the runtime may load the wrong version. Integration must be designed as part of the DSL architecture, with clear boundaries between generated content, consumers, and artifact management state.

## 1. What Is a Generated Artifact?

A generated artifact is an output created automatically from a DSL, domain model, schema, template, or other input data. It can be an intermediate output or a product consumed directly.

Common types:

| Artifact Type | Examples | Consumers |
|---|---|---|
| Generated source | Java, Kotlin, TypeScript, C# | Compiler and IDE |
| Configuration | YAML, JSON, XML, properties | Framework or runtime |
| Schema | JSON Schema, XSD, database schema | Validator, API gateway, database |
| Client/server stub | REST client, RPC stub, adapter | Service-calling applications |
| Resource | Route table, registry, lookup table | Runtime framework |
| Documentation | API reference, model diagram | Developers and operators |
| Metadata | Manifest, source map, symbol index | Build tools, IDE, debugger |
| Package | JAR, bundle, plugin, or deployment archive | Package manager and runtime |

A workflow DSL might generate a Java class to register tasks, YAML to configure the runner, and JSON metadata for the IDE to render the workflow graph. All three outputs derive from the same source model yet serve different consumers.

A generated artifact should be treated as a first-class build product. It has an identity, version, provenance, dependencies, and lifecycle. Do not rely solely on file names to identify which generator produced an artifact or whether it remains valid.

## 2. From Code Generation to Integration

A general pipeline may include these stages:

~~~mermaid
flowchart TD
    A[DSL source and model] --> B[Parse and validate]
    B --> C[Generator]
    C --> D[Generated artifact set]
    D --> E[Artifact validation]
    E --> F[Staging and manifest]
    F --> G[Framework and workbench registration]
    G --> H[Build and package integration]
    H --> I[Runtime or IDE consumption]
    I --> J[Diagnostics and lifecycle feedback]
~~~

Each stage has a distinct responsibility:

1. **Generation:** produce artifact content from a validated model.
2. **Artifact validation:** check format, structure, references, and completeness of outputs.
3. **Staging:** prepare artifacts and metadata before publication.
4. **Registration:** inform the framework or workbench about the artifact and its role.
5. **Build integration:** place generated sources/resources into the right source sets or task graph.
6. **Packaging:** bundle artifacts alongside required dependencies.
7. **Consumption:** compiler, IDE, framework, or runtime reads and uses the artifact.
8. **Lifecycle management:** update, invalidate, replace, and remove stale artifacts.

Separating stages isolates errors cleanly. If the generator emits invalid JSON, that is a generation or validation error. If the JSON is valid but the runtime cannot find it, that points to a registration or packaging issue. If the IDE still displays an older version, inspect indexing and invalidation.

## 3. Artifact Contracts

The framework and workbench must know how to recognize and consume artifacts. An artifact contract defines the minimum metadata allowing a consumer to use an output without guessing.

A contract typically includes:

- **Artifact ID:** stable identifier scoped to the project or workspace.
- **Type/kind:** source, resource, schema, metadata, package, or other kind.
- **Location:** path or URI where the artifact is stored.
- **Format:** Java source, JSON, YAML, bytecode, or specific format.
- **Version:** schema or format version of the artifact.
- **Generator identity:** name and version of the generator that produced the artifact.
- **Input provenance:** DSL file, model ID, revision, or source content hash.
- **Dependencies:** required artifacts or runtime components.
- **Target:** target language, platform, framework version, or profile.
- **Integrity:** checksum/hash to detect content changes.
- **Mappings:** source map, source spans, or symbol mappings if needed.
- **Lifecycle metadata:** status, creation time, and replacement policy.

Conceptual manifest example:

~~~json
{
  "artifactId": "workflow.release.java",
  "kind": "generated-source",
  "format": "java",
  "location": "build/generated/sources/workflow/ReleaseWorkflow.java",
  "generator": {
    "id": "workflow-dsl",
    "version": "2.4.0"
  },
  "schemaVersion": "3",
  "source": {
    "uri": "file:///workspace/workflows/release.dsl",
    "revision": "sha256:..."
  },
  "target": {
    "language": "java",
    "release": "21"
  },
  "dependencies": [
    "workflow-runtime:2.4.0"
  ],
  "checksum": "sha256:..."
}
~~~

This is an illustrative structure, not a mandatory schema. What matters is that producer and consumer agree on field semantics. If the framework knows only a file path without its format or version, it can misprocess the artifact.

## 4. Artifact IDs and Naming Rules

An artifact ID should be stable and scoped. File names may shift due to naming rules, while logical IDs let the framework recognize the same artifact across generation runs.

IDs can be constructed from:

- Workspace or project ID.
- Module or namespace.
- Artifact kind.
- DSL element identifier.
- Target platform or profile.

Examples:

~~~text
project:shop/module:orders/kind:java-source/symbol:OrderService
project:shop/module:orders/kind:route-table/target:production
~~~

Do not use absolute paths on a developer's machine as IDs. Those paths differ across Windows, Linux, CI, and other build machines. Use URIs or workspace-normalized relative paths.

If artifact file names derive from user-entered names in the DSL, sanitize identifiers, handle invalid characters, and detect collisions. Two distinct names might collapse to the same file name after stripping accents or changing case. Generators need an explicit collision policy rather than overwriting silently.

## 5. Storage Locations and Output Classification

Generated artifacts should be stored in locations matching their role.

Example project layout:

~~~text
project/
  src/
    main/
      dsl/
        orders.dsl
      java/
        handwritten/
  build/
    generated/
      sources/
        workflow/
      resources/
        workflow/
      metadata/
        manifests/
        sourcemaps/
  dist/
    application.jar
~~~

Common guidelines:

- Build-time generated code typically goes under `build/generated` or an equivalent directory.
- Generated resources should be separated from source code.
- Metadata such as manifests and source maps can live alongside artifacts or in a dedicated metadata directory.
- Temporary and staging artifacts must not be treated as official output by runtimes or IDEs.
- Output directories should be configurable rather than hard-coded in the generator.

Not every project uses the layout above. Some repositories commit generated sources for code review; others generate strictly during builds. Decide explicitly whether artifacts belong under version control or are regenerated on every build.

## 6. Registering Artifacts with the Framework

Once created, artifacts must be made known to the framework. Registration declares that an artifact exists, what kind it is, and how the framework should use it.

For example, a DSL framework may need to register:

- Generated service classes in a dependency injection container.
- Route tables in a web router.
- Workflow definitions in a scheduler.
- Schemas in a validation registry.
- Plugin descriptors in an extension registry.
- Resource bundles in a resource loader.

Conceptual API:

~~~java
interface ArtifactRegistry {
    void register(ArtifactDescriptor descriptor);
    Optional<ArtifactDescriptor> find(ArtifactId id);
    void unregister(ArtifactId id);
}
~~~

Frameworks may use an in-memory registry, on-disk manifests, service loaders, or a custom plugin mechanism. Regardless of mechanism, registration should be idempotent: registering the same artifact twice must not create duplicate runtime components when the contract requires one.

### 6.1. Kind-Based Registration

Consumers must handle artifacts based on `kind`. For instance:

- `generated-source` feeds into the compiler.
- `generated-resource` feeds into resource processing.
- `schema` feeds into the validation registry.
- `plugin-descriptor` feeds into the plugin loader.
- `source-map` feeds into the debugger/diagnostic adapter.

Avoid relying on a single generic handler keyed solely by file extension. A JSON file could be runtime configuration, a manifest, or test data; its role must be declared explicitly.

### 6.2. Registration Order

Some artifacts depend on other artifacts. For example, a generated service needs a runtime library; a schema registry needs schemas loaded before validating documents. Registration must follow dependency order or use two phases: register all descriptors first, then resolve dependencies.

If a missing dependency is detected, the framework should emit an error naming both the dependent artifact and the missing dependency.

## 7. Integrating Generated Sources into the Build System

Generated sources are compiled only if the build system knows where they reside. For Java, generated source directories must be added to the appropriate source set or task graph.

Conceptual Gradle configuration:

~~~kotlin
val generatedDslDir =
    layout.buildDirectory.dir("generated/sources/dsl/main")

sourceSets {
    main {
        java.srcDir(generatedDslDir)
    }
}

tasks.named("compileJava") {
    dependsOn("generateDslSources")
}
~~~

Exact task names and dependency syntax depend on plugins and project layout. The snippet illustrates the relationship: the code generation task must finish before the compilation task reads those files.

In Maven, generated sources are typically added via plugins or build-helper mechanisms. In other ecosystems, use the corresponding build tool extension points.

### 7.1. Declaring Task Dependencies

The build system must understand that the generator is a prerequisite for downstream consumers. If compile runs before generate, compilation fails with missing classes. If generate runs after compile, outputs are missing from the current build artifact.

Task relationships must be declared in the dependency graph rather than relying on accidental ordering in a build script.

### 7.2. Task Inputs and Outputs

Build tasks should declare:

- DSL files or model snapshots as inputs.
- Generator configuration and schema version as inputs.
- Generated directories as outputs.
- Tool versions or runtime dependencies affecting outputs.
- Environment values permitted to affect generation.

Accurate declarations make build caching and incremental builds work correctly. If a setting affects output content yet is omitted from task inputs, the build system may reuse stale outputs.

### 7.3. Avoid Adding Generated Sources Multiple Times

Some plugins automatically register generated directories; if a build script adds the same directory again via another mechanism, classes may compile twice or create redundant task wiring. Assign a single place to register each source set's output.

## 8. Integrating Generated Resources

Not every artifact is source code. JSON, YAML, schemas, route tables, templates, or metadata may need resource processing and packaging with the application.

Example layout:

~~~text
build/generated/resources/dsl/
  routes.json
  workflow-index.json
  schemas/
    order.schema.json
~~~

The build system must:

- Add the resource directory to the proper resource set.
- Preserve relative paths expected by the runtime.
- Handle duplicate resources.
- Define precedence if identically named resources exist.
- Package necessary metadata.
- Exclude staging or temporary files from packages.

If the runtime loads resources from the classpath, artifacts must sit at the proper path inside the JAR or package. Existing on disk does not guarantee an artifact was packaged.

## 9. Integrating with Dependencies and Runtime Libraries

Generated code typically invokes runtime library APIs. The generator and runtime must remain compatible in API, version, and semantics.

Generated Java example:

~~~java
public final class ReleaseWorkflow {
    public static Workflow create(WorkflowRuntime runtime) {
        return runtime.workflow("release")
            .task("compile", task -> task.retries(2))
            .task("publish", task -> task.dependsOn("compile"));
    }
}
~~~

This code depends on `Workflow`, `WorkflowRuntime`, and the builder API. Artifact descriptors or build plugins must express the required runtime dependency.

Manage:

- Minimum/maximum supported runtime versions.
- Deprecated or removed APIs.
- Transitive dependencies.
- Classpath/module path.
- Plugin versions and generator versions.
- Runtime feature flags.
- Compatibility between generated sources and runtime binaries.

A newer generator may emit calls to methods introduced only in a newer runtime. If a project uses an older runtime, errors surface late at compile or runtime. Detect incompatibilities early using target metadata and version constraints.

## 10. Integrating with Framework Extension Points

Frameworks commonly offer extension points such as plugins, service providers, annotation scanning, dependency injection, or registries. Generated artifacts must conform to the contract required by the framework.

For example, a generated plugin descriptor might declare:

~~~json
{
  "id": "orders.dsl",
  "entryPoint": "com.example.generated.OrdersModule",
  "apiVersion": "2",
  "capabilities": ["routes", "validation"]
}
~~~

The framework loader can read the descriptor, check the API version, and instantiate the entry point.

When integrating, specify:

- Whether artifacts are auto-discovered or explicitly registered.
- When the framework scans for artifacts.
- Constructor or factory contracts.
- Dependency injection scopes.
- Error handling when initialization fails.
- How plugins unload or reload.
- Permissions and capabilities granted to the artifact.

Generated code should not depend on internal framework details when public extension APIs exist. Using public APIs keeps artifacts stable across framework upgrades.

## 11. Integration in Workbenches and IDEs

A workbench is an environment supporting authoring, editing, inspecting, and managing DSL components. It can include editors, project explorers, model views, generator panels, validation views, artifact browsers, and build integration.

Generated artifacts must be recognized by the workbench so users can:

- View the list of artifacts generated from a DSL source.
- Open an artifact or its corresponding source.
- Inspect generate/build status.
- Receive diagnostics and source mappings.
- Distinguish generated files from handwritten files.
- View dependencies between artifacts.
- Regenerate when sources change.
- Preview diffs prior to updating.
- Remove or archive artifacts according to ownership.
- Detect stale or missing artifacts.

The workbench can visualize relationships:

~~~mermaid
flowchart TD
    A[orders.dsl] --> B[Order model]
    B --> C[OrderService.java]
    B --> D[order.schema.json]
    B --> E[OrderRoutes.json]
    C --> F[Java compiler]
    D --> G[Schema registry]
    E --> H[HTTP runtime]
~~~

An artifact browser can display IDs, kinds, sources, versions, targets, checksums, and statuses. This helps users trace where an artifact originated and which components consume it.

## 12. Generated Artifacts and the Workspace Model

Workbenches typically maintain a workspace model tracking projects, modules, source folders, resource folders, and dependencies. When the generator emits artifacts, the workbench must update the workspace model or notify interested services.

A typical flow:

1. The generator writes artifacts to the output directory.
2. The artifact registry updates descriptors.
3. The workspace model flags new or modified resources.
4. Indexers scan generated sources/resources.
5. The language server updates symbol and reference indices.
6. Build integration picks up new outputs.
7. The UI refreshes the artifact explorer and diagnostics.

Do not force users to close and reopen the project after every generation if the workbench provides refresh APIs or resource deltas. Scope refreshes to changed paths to avoid re-indexing the entire workspace unnecessarily.

## 13. Generated Sources and Language Servers

If generated sources are written in a language supported by the IDE, the language server or IDE indexer must treat that directory as a source root. This enables completion, go-to-definition, references, and diagnostics across generated code.

Decide:

- Whether generated sources are indexed like regular sources.
- Whether diagnostics from generated code are displayed.
- Whether users are allowed to edit them directly.
- Whether errors map back to the DSL source via source maps.
- Whether generated symbols are excluded from certain search results.
- How indices invalidate when the DSL source changes.

Some IDEs badge generated directories visually and warn against manual edits. Even so, indexing remains essential whenever handwritten code depends on generated code.

## 14. Source Maps and Linking Back to the Original DSL

Generated sources often have a different structure from the DSL. When a compiler or runtime reports an error in an artifact, source maps or similar metadata translate positions back to the DSL source.

An artifact package can include:

- Source maps.
- Source URIs or project-relative paths.
- Source revisions/hashes.
- Symbol IDs.
- Generated line/column positions.
- Original line/column positions.
- Generator version.

The workbench can use mappings to jump to the exact DSL line when a user clicks a diagnostic on generated code. If an artifact combines multiple DSL files, mappings must retain the exact source URI per span.

Source maps must stay synchronized with artifacts. If generated source changes while an old map remains, diagnostics point to wrong locations. Release source maps and generated outputs together under a shared build ID or linked checksum.

## 15. Artifact Dependency Graph

An artifact can depend on multiple inputs and other artifacts. For example:

- Java source depends on the domain model and runtime API.
- Route tables depend on service declarations.
- Client stubs depend on API schemas.
- Documentation depends on schemas and annotations.
- Packages depend on sources, resources, and runtime dependencies.

Relationships can be modeled as a DAG:

~~~mermaid
flowchart TD
    A[DSL files] --> B[Domain model]
    B --> C[Generated Java]
    B --> D[Generated schema]
    B --> E[Generated routes]
    C --> F[Compiled classes]
    D --> G[Validation bundle]
    E --> H[Runtime package]
    F --> H
    G --> H
~~~

Dependency graphs identify which artifacts need regeneration when inputs change. If only a route declaration changes, only the route table and downstream artifacts need regeneration; unrelated documentation or schemas need not regenerate.

Declare dependencies completely. If a generator reads a template or configuration file without declaring it as an input, caches may serve stale output after the template changes.

## 16. Incremental Generation and Invalidation

Workbenches and build systems frequently update artifacts as sources evolve. Incremental generation re-runs only affected generators or portions of generators.

An artifact remains valid only if every factor affecting its content is unchanged:

- Source revision or content hash.
- Generator version.
- Schema version.
- Template version.
- Target platform.
- Generator options.
- Runtime API contract if output depends on it.
- Hashes of dependency artifacts.

A fingerprint can be computed:

~~~text
fingerprint =
  hash(source + generatorVersion + schemaVersion
       + templateVersion + options + dependencyHashes)
~~~

If the current fingerprint matches the manifest, the artifact can be reused. Otherwise, regenerate or invalidate it.

Never rely solely on timestamps. Timestamps can suffer low resolution, change on VCS checkout, or fail to reflect actual content. Content hashes are generally more reliable, while balancing hashing cost against input size.

### 16.1. Dependency-Driven Invalidation

When an upstream artifact changes, all downstream artifacts depending on it must be reconsidered. An accurate dependency graph ensures only impacted regions invalidate.

### 16.2. Caching and Reproducibility

Artifact caches should be keyed by the full fingerprint. If a cache key omits generator options or target versions, the system may return incompatible artifacts. Cache entries should also store provenance metadata to aid debugging unexpected cache hits.

## 17. Managing the Artifact Lifecycle

An artifact typically transitions through states:

~~~mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Generated
    Generated --> Validated
    Validated --> Registered
    Registered --> Consumed
    Consumed --> Stale
    Stale --> Planned
    Generated --> Failed
    Validated --> Failed
    Registered --> Removed
    Removed --> [*]
~~~

Meanings:

- **Planned:** the artifact is included in the generation plan.
- **Generated:** content has been created.
- **Validated:** content and metadata passed checks.
- **Registered:** the framework/workbench has accepted the descriptor.
- **Consumed:** the build, IDE, or runtime has loaded/used it.
- **Stale:** inputs or dependencies changed; the artifact no longer reflects current state.
- **Failed:** generation, validation, or registration failed.
- **Removed:** the artifact was removed from the registry and storage per policy.

Not every artifact needs every state, yet modeling the lifecycle enables controlled error handling and updates.

### 17.1. Stale Artifacts

If a DSL source is deleted or renamed, old artifacts may linger in the output directory. The registry must recognize that the artifact is no longer produced by the current generation pass. Delete it only after confirming ownership and ensuring no other consumer still holds references.

### 17.2. Unregistered Artifacts

A file existing without a manifest or registry entry could be handwritten, stale output, or produced by another tool. Do not assume ownership and delete it automatically. The workbench can flag it as an orphan and let the user decide.

### 17.3. Failed Registration

If generation succeeds but registration fails, the artifact is not yet ready for runtime consumption. Keep outputs in staging for debugging, or roll back publication according to policy.

## 18. Safe Artifact Updates

A single generation run may emit many artifacts. Writing files directly into the live directory one by one risks leaving a half-updated, inconsistent mix if failure strikes mid-run.

A safe workflow:

1. Generate all artifacts into staging.
2. Validate contents and descriptors.
3. Verify dependencies and target compatibility.
4. Create the new manifest.
5. Prepare the publication plan.
6. Commit outputs and manifest using a recoverable mechanism.
7. Update the registry after publication completes.
8. Invalidate consumer caches.
9. Clean up staging and obsolete artifacts according to ownership.

For a single file, atomic replacement may suffice. For multiple files, use a journal, versioned output directories, or batch commits. Updating the registry before files are ready can create dangling references to missing artifacts.

## 19. Integrating Artifacts into Packages and Deployments

Generated artifacts help at runtime only if packaged and deployed properly.

Verify:

- Whether artifacts sit on the classpath, module path, or resource path.
- Whether the runtime loader looks up artifacts by ID or path.
- Whether runtime dependencies are bundled or provided externally.
- Whether signature or checksum verification is required.
- Whether source maps remain in production packages.
- Whether development-only metadata is stripped from final packages.
- How artifacts are upgraded or rolled back.
- How environment/profile-specific artifacts are distinguished.

For instance, a JSON route table must end up inside the package read by the HTTP runtime. Existing in a local build directory does not ensure a deployment container includes it. Builds should assert that final packages actually contain expected artifacts rather than checking only that the generator task succeeded.

## 20. Plugins and Extension Registries

A workbench or framework may allow plugins to consume artifacts, and generated artifacts may register new extension implementations or capabilities.

A plugin descriptor should declare:

- Plugin ID and version.
- Entry point.
- API version.
- Artifact dependencies.
- Required capabilities.
- Compatibility constraints.
- Lifecycle hooks.
- Workbench display metadata.

Plugin loaders must validate descriptors and dependencies before loading classes or executing extensions. Never execute a plugin simply because a descriptor file appeared in a directory. Plugin sources must be trusted or sandboxed appropriately.

## 21. Integrating with Testing and Validation Pipelines

Generated artifacts should be verified at multiple levels:

- Does generated output conform to expected formats?
- Do generated sources compile?
- Do generated resources load cleanly?
- Do generated schemas validate sample data?
- Do generated plugins satisfy extension contracts?
- Can the runtime initialize with the artifacts?
- Do source maps resolve errors back to the right DSL lines?
- Does the final package contain all required artifacts and dependencies?

A build pipeline can include phases:

~~~mermaid
flowchart LR
    A[Validate DSL] --> B[Generate]
    B --> C[Validate artifacts]
    C --> D[Compile and test]
    D --> E[Package]
    E --> F[Integration test]
    F --> G[Publish or deploy]
~~~

Each phase should consume outputs from the previous phase via explicit task dependencies. If artifact validation fails, compilation and packaging should not proceed with partial stale outputs unless an explicit fallback policy exists.

## 22. Diagnostics and Provenance Tracing

When an artifact fails to integrate, diagnostics should report:

- Artifact ID and kind.
- Generator and version.
- Associated DSL source or model.
- Artifact path.
- Failing stage.
- Violated dependency or contract.
- Source span if the error originates in the DSL.
- Remediation steps.

Example:

~~~text
Artifact integration failed
ID: workflow.release.java
Stage: compile
Generated file: build/generated/sources/workflow/ReleaseWorkflow.java
Source: workflows/release.dsl:12:5
Cause: runtime API 2.1 does not provide WorkflowBuilder.retryPolicy(...)
Required runtime: >= 2.4
~~~

If the error stems from build configuration, point out the missing source set or task dependency. If it occurs at runtime, preserve the original stack trace and DSL source mapping where possible.

## 23. Versioning and Compatibility

At least three versions must be distinguished:

1. **DSL/schema version:** syntax and semantics of the source.
2. **Generator version:** generation logic and output format.
3. **Runtime/framework API version:** APIs required by artifacts at runtime.

Artifact format versions and manifest versions may also exist. Avoid collapsing all of these into a single version number, since each layer evolves independently.

A compatibility matrix clarifies supported combinations:

| Generator | Runtime API | Artifact schema | Status |
|---|---|---|---|
| 2.3 | 2.3–2.x | 3 | Supported |
| 2.4 | 2.4–2.x | 3 | Supported |
| 3.0 | 3.x | 4 | Requires migration |

This table is illustrative. When artifacts are incompatible, fail early during validation or registration rather than letting failures surface later in runtime execution.

## 24. Security and Trust Boundaries

Generated artifacts can contain executable code, plugins, scripts, configuration, or resource paths. Integrating them into a framework effectively grants them privileges.

Verify:

- Did the artifact come from a trusted generator?
- Can DSL input manipulate output file paths or generated class names?
- Which capabilities may a generated plugin invoke?
- Does the runtime verify checksums/signatures?
- Can the artifact access files, networks, or secrets?
- Could manifests be tampered with or forged?
- Do source maps leak sensitive paths or source content?
- Does the artifact exceed size or resource limits?

Never treat generated code as inherently safe simply because it was produced automatically. If DSLs or templates incorporate untrusted input, outputs may carry dangerous behavior. Enforce validation, sandboxing, and permissions at appropriate boundaries.

## 25. Example: Integrating Generated Artifacts in a Java Workbench

Suppose a DSL describes workflows. The generator emits:

- `ReleaseWorkflow.java`: generated source.
- `workflow-index.json`: runtime resource.
- `ReleaseWorkflow.smap`: source mapping.
- `artifacts-manifest.json`: registration metadata.

A workbench can execute:

1. Parse and validate `release.dsl`.
2. Generate the four artifacts into staging.
3. Validate the Java source and JSON resource.
4. Write the manifest with artifact IDs, versions, hashes, and dependencies.
5. Register the generated source in the Java source set.
6. Register the JSON resource with the workflow runtime.
7. Supply the source map to the debugger.
8. Refresh the artifact explorer.
9. When the DSL changes, compute fingerprints and regenerate affected parts.
10. When a workflow is deleted, unregister its entry and delete stale owned artifacts.

A simplified Java descriptor:

~~~java
record ArtifactDescriptor(
    String id,
    ArtifactKind kind,
    Path location,
    String formatVersion,
    String generatorVersion,
    String sourceRevision,
    List<String> dependencies,
    String checksum
) {}

enum ArtifactKind {
    GENERATED_SOURCE,
    RESOURCE,
    SCHEMA,
    SOURCE_MAP,
    METADATA
}
~~~

An integration service:

~~~java
interface WorkbenchArtifactService {
    void publish(List<ArtifactDescriptor> artifacts);
    List<ArtifactDescriptor> findBySource(String sourceUri);
    void invalidate(String artifactId);
    void removeOwnedArtifacts(String sourceUri);
}
~~~

This is a design illustration. Implementations must define transactional publication, ownership checks, thread synchronization, and framework/workbench-specific APIs.

## 26. Testing Generated Artifact Integration

Tests should verify that artifacts can actually be consumed—not merely generated.

### 26.1. Contract Tests

- Artifact IDs are stable.
- Kinds and formats are accurate.
- Manifests contain generator/schema versions.
- Dependencies are declared completely.
- Hashes match file contents.
- Paths stay inside the output root.

### 26.2. Build Integration Tests

- Generated sources compile.
- Resources appear inside final packages.
- Task dependencies ensure generation precedes consumers.
- Build caches invalidate when inputs or generator versions change.
- No artifact is compiled or packaged twice.

### 26.3. Framework Registration Tests

- The registry discovers artifacts.
- Repeated registration does not create duplicate components.
- Missing dependencies yield clear diagnostics.
- Incompatible artifacts are rejected early.
- Unregistering or replacing releases obsolete state.

### 26.4. Workbench Tests

- Artifact browsers display accurate sources and statuses.
- Refreshes occur after generation.
- The IDE indexes generated sources.
- Diagnostics navigate back to the DSL.
- Orphan/stale artifacts are identified.
- User-authored files are never deleted during cleanup.

### 26.5. Lifecycle and Failure Tests

- Generation fails before publication.
- Registration fails after generation.
- Commits interrupt partway across multiple files.
- Sources change while generation is running.
- Two generations run concurrently.
- Rollback or recovery never leaves the registry pointing to missing outputs.

## 27. Workflow for Implementing Artifact Integration

Follow these steps:

1. **List artifact kinds:** identify whether the generator produces sources, resources, schemas, metadata, or packages.
2. **Define contracts:** IDs, formats, versions, locations, provenance, dependencies, and checksums.
3. **Choose output layouts:** separate generated sources, resources, metadata, and staging.
4. **Build manifests/registries:** track ownership and consumer-needed metadata.
5. **Wire the build graph:** declare inputs/outputs and task dependencies.
6. **Register with the framework:** connect extension points or runtime registries.
7. **Update the workbench:** refresh workspace models, indices, and artifact browsers.
8. **Preserve source mappings:** map generated positions back to DSL lines where needed.
9. **Design invalidation:** compute fingerprints and dependency graphs.
10. **Manage publication:** staging, validation, commit, and recovery.
11. **Package:** verify artifacts and dependencies land inside final distributions.
12. **Test consumers:** compile, load, register, and test runtime integration.
13. **Manage versions:** validate generator, schema, and runtime compatibility.
14. **Protect trust boundaries:** verify provenance, permissions, and integrity.

## 28. Design Principles

- **Treat artifacts as contracted products:** specify ID, kind, format, version, and provenance.
- **Separate generation from publication:** publish artifacts only after validation passes.
- **Use stable, relative paths:** avoid machine-specific developer paths.
- **Register with the right consumers:** sources, resources, schemas, and plugins need dedicated handlers.
- **Declare explicit build dependencies:** consumers run only after producers finish.
- **Track dependencies and fingerprints:** invalidation must reflect every input affecting output.
- **Keep manifests and registries consistent:** never let descriptors point to uncommitted files.
- **Manage stale/orphans by ownership:** never delete files not owned by the generator.
- **Preserve source mappings and provenance:** support diagnostics, debuggers, and traceability.
- **Check compatibility early:** generator, artifact schema, and runtime APIs must align.
- **Integrate into actual packages:** a file on disk does not guarantee runtime loading.
- **Update the workbench selectively:** refresh indices and UI scoped to changed areas.
- **Protect artifacts like executable code:** verify integrity, permissions, and capabilities.
- **Test consumers end-to-end:** verify the framework, build, IDE, and runtime actually consume the right artifacts.

Integrating generated artifacts is complete when DSL outputs become managed, properly consumed components of the framework or workbench. Clear artifact contracts, consistent manifests and registries, accurate build dependencies, source mappings, version compatibility, and recoverable lifecycles let the system know where every artifact came from, where it is used, and when it must update. Code generation thus transforms from ad-hoc file emission into a controlled phase of the DSL development and operational lifecycle.
