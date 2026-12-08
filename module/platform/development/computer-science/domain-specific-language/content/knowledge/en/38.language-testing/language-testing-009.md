# Generated Code Testing

In Domain-Specific Language (DSL) testing, **generated code testing** is the process of verifying that code or artifacts produced from a DSL are structurally sound, semantically accurate, compilable, runnable, and meet system quality requirements. A DSL compiler may take models, rules, schemas, or workflows and generate Java, Kotlin, SQL, YAML, other source code, or deployment manifests. Testing must verify the relationship between DSL inputs and generated outputs, rather than merely checking that the generator finishes without throwing an error.

For example, a user declares a service in a DSL:

~~~text
service OrderService {
    operation findOrder(id: UUID): Order
}
~~~

The generator might emit Java interfaces, DTOs, adapters, or dependency injection configurations. A small generator bug can produce wrong return types, drop annotations, create duplicate method names, or emit uncompilable source. Consequently, generated code testing requires multiple layers: comparing outputs against expected baselines, inspecting output structure, compiling, executing, verifying contracts, verifying determinism, and testing edge cases.

## 1. What Is Generated Code in a DSL?

Generated code is output produced automatically from a structured input. The input may be DSL source, an AST, a domain model, a schema, or analyzed metadata.

### 1.1. Source generation

Source generators emit source files in a target language such as Java, Kotlin, TypeScript, SQL, or another DSL. Outputs are normally fed into a downstream compiler.

### 1.2. Configuration generation

Generators may produce configuration files such as YAML, JSON, XML, properties, or deployment manifests. These files must be validated syntactically and semantically against their consuming systems.

### 1.3. Artifact generation

Some generators produce bytecode, binary descriptors, schema bundles, API clients, documentation, or metadata. Not every output is human-readable source code.

### 1.4. Model transformation

Prior to code emission, a toolchain may convert the DSL model into an intermediate representation (IR) and then translate IR into output. Tests must determine whether faults occur in parsing, semantic analysis, model transformation, or code emission.

### 1.5. Generator contracts

Generators define contracts covering supported inputs, output formats, target language versions, naming conventions, runtime dependencies, and behavior on invalid inputs. Test suites should reflect this contract.

## 2. Goals of Generated Code Testing

A strong test suite verifies outputs from form through runtime behavior.

### 2.1. Structural correctness

Generated files contain the expected declarations, fields, methods, imports, annotations, blocks, and metadata matching the model.

### 2.2. Semantic correctness

Generated code preserves the DSL's meaning. For instance, a nullable field must follow the target language or runtime library's nullability semantics.

### 2.3. Validity with the target toolchain

Source must compile under the published compiler versions and dependencies. Manifests must pass the target platform's parsers and validators.

### 2.4. Correct runtime behavior

Successful compilation does not prove a program executes properly. Verify behavior across representative inputs, boundaries, and error cases.

### 2.5. Deterministic output

Identical inputs, configuration, and generator versions must produce deterministic outputs if the generator is designed to be deterministic. Outputs must not shift due to random map iteration or unnecessary timestamps.

### 2.6. Regression protection

When the generator evolves, tests detect unintended changes to existing outputs. This matters because multiple modules or consumers may depend on generated code.

### 2.7. Traceability

Outputs can be traced back to source declarations, generator rules, and source locations. This simplifies diagnosing why a method or field was misgenerated.

## 3. Layers of Generated Code Testing

No single test category proves every aspect of generated code.

| Test layer | What it verifies |
|---|---|
| Golden / snapshot | Text output matches expected baseline |
| Structural | AST or document tree structure is accurate |
| Compilation | Output is valid for the target compiler/parser |
| Semantic | Types, signatures, schemas, and contracts are accurate |
| Runtime | Execution behavior is accurate |
| Property-based | Automatically generated inputs preserve invariants |
| Differential | Compares against another implementation or oracle |
| Metamorphic | Expected relations hold under input transformations |
| Integration | Artifacts work inside real or test environments |
| Security | Output introduces no injections or unsafe configs |
| Performance | Generator and outputs meet performance limits |

### 3.1. Golden tests

Golden tests compare generated output against expected files stored in the repository. Useful for formatting, import ordering, naming, and source structure.

### 3.2. Structural tests

Structural tests parse output into an AST or document model and verify declarations, types, and relationships instead of raw character matching.

### 3.3. Compilation tests

Compile generated sources using the real target compiler. For YAML/JSON/SQL, use corresponding parsers or validators.

### 3.4. Runtime tests

Execute generated artifacts on test inputs and check results, side effects, or exceptions.

### 3.5. Property-based tests

Generate varied DSL inputs from data generators and assert properties that must always hold.

### 3.6. Differential tests

Compare output or behavior against a reference implementation, a previous generator version, or an independent execution path.

### 3.7. Integration tests

Feed generated outputs into real consumers such as application compilers, schema registries, test database instances, or deployment validators.

## 4. Golden Tests and Snapshot Tests

Golden testing provides a visual way to control text changes emitted by a generator.

### 4.1. How it works

Tests generate output from a DSL fixture, read expected files, and compare contents. On mismatch, tests report diffs for reviewers to inspect.

### 4.2. Fixture layout

Organize as input/output pairs:

~~~text
tests/
  generator/
    fixtures/
      simple-service/
        input.dsl
        expected/
          OrderService.java
          OrderDto.java
      nullable-field/
        input.dsl
        expected/
          Customer.java
~~~

### 4.3. Advantages

Golden files reveal exact output changes. Especially effective for source code or configs needing human review.

### 4.4. Limitations

Whitespace or import-order edits can create noisy diffs without semantic changes. Golden tests also do not prove outputs compile or execute properly.

### 4.5. Snapshot updates

Never auto-accept new snapshots after failures. Review diffs, understand reasons, and run structural/compile tests before updating expected outputs.

### 4.6. Small, focused golden files

Each fixture should test one or a few clear traits. Oversized fixtures make diffs hard to read and obscure regressions.

### 4.7. Avoid snapshotting volatile data

Keep timestamps, absolute paths, random identifiers, and environment details out of golden outputs unless part of the contract. When unavoidable, inject fake clocks or ID providers for deterministic results.

### 4.8. Normalization

Normalize line endings or non-semantic metadata before comparing. Do not over-normalize to the point of hiding formatting or content bugs.

## 5. Structural Testing Using ASTs

Text comparison is not always the best way to inspect source code.

### 5.1. Parsing generated source

Use a target-language parser to parse output into an AST. Unparseable output surfaces syntax errors prior to invoking full compilation.

### 5.2. Checking declarations

Verify classes, interfaces, enums, fields, methods, constructors, and modifiers are generated accurately.

### 5.3. Checking signatures

Verify method names, parameter ordering, generic types, return types, visibility, and exception declarations.

### 5.4. Checking annotations

Annotations for nullability, serialization, validation, or dependency injection affect runtime behavior. Structural tests verify annotations appear at the right targets with expected values.

### 5.5. Checking imports

Verify required imports exist, no types are missing, and no ambiguous or unused imports appear if clean output is mandated by policy.

### 5.6. Checking modifiers

`public`/`private`, `static`/`final`, `async`, or `abstract` modifiers change APIs and semantics. Checking via AST avoids brittle string matching.

### 5.7. Checking config structures

For YAML/JSON/XML, parse into trees and inspect keys, values, types, and nesting rather than substring matching.

### 5.8. Meaningful structural assertions

Assertions should express contracts—e.g., class `OrderService` has method `findOrder` taking `UUID` and returning `Order`. Counting nodes or files alone is rarely enough.

## 6. Compilation Tests

Compilation tests confirm generated sources are valid under the target compiler and dependencies.

### 6.1. Compiling against exact target versions

If the DSL supports Java 17 and Java 21, test all published targets. Code using newer APIs may compile on one JDK while failing on older JDKs.

### 6.2. Dependency classpaths

Generated sources may reference runtime libraries, annotations, or frameworks. Compile tests must match the released contract classpath.

### 6.3. Multi-file compilation

Declarations often reference each other. Compiling files individually misses package, visibility, or cyclic reference errors; compile file sets together just as consumers do.

### 6.4. Generic types

Verify generic parameters, bounds, variance, and wildcards. Some generic bugs emerge only when the compiler type-checks full usage sites.

### 6.5. Nullability and optional values

Compile tests catch type mismatches between nullable/non-null or `Optional` wrappers. However, nullability semantics still require runtime tests if the target compiler lacks strict enforcement.

### 6.6. Annotation processors and secondary generation

If target builds run annotation processors, tests must exercise that full pipeline to catch conflicts between DSL generation and compiler generation.

### 6.7. Compiler diagnostics

When compilation fails, capture diagnostics with source locations and generated file paths. Test harnesses should surface useful compiler output without flooding logs.

### 6.8. Compilation does not prove runtime correctness

Code can compile cleanly while referencing the wrong field, calling methods out of order, or performing wrong conversions. Compilation testing is one necessary layer, not a replacement for behavioral tests.

## 7. Runtime and Behavioral Tests

Runtime tests verify that generated artifacts execute the behavior specified by the DSL.

### 7.1. Testing via public APIs

Instantiate generated classes or services through the public API consumers actually use. Avoid testing private implementation details unless contracted.

### 7.2. Input/output cases

Test representative inputs, boundaries, `null`, missing values, and malformed data. Compare outputs against expected business results.

### 7.3. Side effects

If generated code writes to databases, emits events, or invokes services, verify side effects in isolated test environments.

### 7.4. Error behavior

Verify exceptions, error codes, validation results, and fallback behaviors. Generated code must never silently swallow errors or turn them into valid results.

### 7.5. Resource lifecycles

Generated code may open files, connections, or streams. Verify closing/releasing on both success and exception paths.

### 7.6. Concurrency

If generated code runs concurrently, test for race conditions, shared mutable state, and thread safety per contract.

### 7.7. Serialization round-trips

For DTO or schema code, serialize and deserialize and compare values. Check nullability, enums, decimals, and timestamps.

### 7.8. Integration runtime

Run generated services against test databases, in-memory brokers, or fake HTTP servers to verify realistic interactions.

## 8. Testing Mappings from DSL to Target Code

Generators translate DSL semantics into target-language constructs. Test mappings across diverse inputs.

### 8.1. Type mappings

Maintain a mapping table from DSL types to target types. For example, DSL `UUID` maps to `java.util.UUID`; DSL `Money` maps to a domain class rather than floating point.

### 8.2. Optional and nullable mappings

Define how optional, `null`, and default fields are represented. Test these states individually so missing is never confused with `null`.

### 8.3. Collection mappings

Verify lists, sets, maps, element types, and ordering. If the DSL does not guarantee map order, generated output should not rely on arbitrary ordering.

### 8.4. Enum mappings

Verify constant names, serialization names, and handling of unknown values. Extensible enums may need an unknown-value strategy.

### 8.5. Date/time mappings

Verify `LocalDate`, `LocalDateTime`, `Instant`, timezones, and precision. Wrong timezone conversions can introduce bugs even when source compiles cleanly.

### 8.6. Decimal and unit mappings

Monetary amounts, percentages, durations, and sizes need explicit units. Never lower to floating point when exact decimal semantics are required.

### 8.7. Reference mappings

Verify imports, module references, and qualified names. Two same-named types in distinct namespaces must resolve cleanly.

### 8.8. Unsupported types

If the DSL allows a type unsupported by a target, the generator should emit a clear diagnostic or follow documented mappings rather than silently emitting an approximate type.

## 9. Testing Names and Identifiers

DSL names can become class, method, field, package, or file names.

### 9.1. Naming conventions

Verify `PascalCase`, `camelCase`, `snake_case`, or other published generator conventions.

### 9.2. Reserved words

DSL names may collide with target-language keywords. The generator must escape, rename by rule, or reject with a diagnostic.

### 9.3. Invalid characters

Identifiers may contain spaces, hyphens, Unicode, or special characters. Verify normalization and preservation of links to original names.

### 9.4. Collisions

Two distinct DSL names might normalize to the same target identifier. The generator must detect collisions instead of overwriting files or producing duplicate classes.

### 9.5. Case sensitivity

Filesystems may treat filenames case-insensitively while target languages are case-sensitive. Tests must cover platform differences.

### 9.6. Unicode normalization

Two identifiers may appear identical while having different Unicode representations. Pick a normalization policy and test equivalent characters.

### 9.7. Stable naming

Generated names should remain stable across runs when input semantics do not change. Avoid depending on collection iteration order or random suffixes unless explicitly required.

## 10. Testing Escaping and Injection in Generated Output

Generators frequently embed strings from the DSL into target source code or configuration—a major source of quoting and injection bugs.

### 10.1. String literals

Verify quotes, backslashes, newlines, tabs, Unicode, and control characters escape properly for the target language.

### 10.2. SQL generation

If the DSL generates SQL, verify identifier quoting, parameter binding, literal encoding, and dialect compatibility. Never concatenate runtime data directly into SQL strings.

### 10.3. HTML/JavaScript generation

Verify context-appropriate encoding for HTML text, attributes, URLs, and scripts. Escaping designed for HTML is not automatically safe inside JavaScript.

### 10.4. Shell/config generation

If generating scripts or commands, pass data via structured arguments or shell-specific escaping. Never splice untrusted inputs into command strings.

### 10.5. Path generation

Verify filenames and output paths cannot escape the output root or overwrite files not owned by the generator.

### 10.6. Template delimiters

If target outputs contain characters matching template delimiters, verify escaping so data is never interpreted as template expressions.

### 10.7. Security regression fixtures

Retain inputs containing special character sequences and verify generated output does not execute or interpret them as control syntax.

## 11. Deterministic Generation and Reproducibility

A deterministic generator produces identical output given identical inputs, configuration, and toolchain version.

### 11.1. Stable ordering

Sort imports, declarations, fields, and emitted files using deterministic rules. Never depend on unordered map iteration.

### 11.2. Timestamps

Avoid injecting wall-clock timestamps into outputs unless necessary. If build timestamps are required, inject a controllable clock for testing.

### 11.3. Random identifiers

Avoid random identifiers in stable outputs unless needed. If IDs are required, use seeds or input-derived identities per contract.

### 11.4. Environment independence

Ensure outputs do not vary by locale, timezone, absolute workspace paths, or undeclared environment variables.

### 11.5. Toolchain versions

Generator versions, template versions, target compiler versions, and dependency versions can affect outputs. Reproducibility requires recording them.

### 11.6. Byte-for-byte stability

For artifacts requiring reproducible builds, compare hashes or bytes. For source text, compare contents normalized per published line-ending policy.

### 11.7. Repeated generation

Run the generator twice on the same input and confirm identical outputs without duplicate files or accumulating content.

### 11.8. Clean vs. incremental generation

Compare clean-directory generation against incremental updates. Both must yield identical final artifacts.

## 12. Testing Source Mapping and Diagnostics

Generated code often needs links back to DSL locations to support debugging.

### 12.1. Source maps

Source maps or mapping metadata link generated lines/columns back to DSL source spans. Tests confirm mappings point to accurate declarations and expressions.

### 12.2. Diagnostic mapping

Compile errors in generated files can translate back into DSL diagnostics. Verify files, lines, columns, and messages map accurately.

### 12.3. Multiple source origins

A generated method may derive from multiple declarations or templates. Mappings should support multiple origins or identify primary origins.

### 12.4. Generated line shifts

Formatting edits or added imports shift line numbers. Mappings must regenerate from current output rather than reusing stale offsets.

### 12.5. Synthetic code

Some generated code has no direct source counterpart. Diagnostics should mark generated/synthetic regions so IDEs do not point users to bogus positions.

### 12.6. Debug metadata

If the target supports debug symbols, verify source paths and line tables are packaged properly. Never embed sensitive absolute paths in release artifacts.

## 13. Testing Generated Configuration and Schemas

Not all generated artifacts are source code. Configuration files and schemas also require verification.

### 13.1. Parsing output

Parse YAML, JSON, XML, SQL, or manifests with corresponding parsers. Tests catch syntax errors and invalid structures.

### 13.2. Schema validation

Use target-platform schemas or validators to verify required fields, types, enums, and constraints.

### 13.3. Semantic validation

A manifest may be schema-valid yet reference non-existent resources or contain conflicting settings. Add semantic validation.

### 13.4. Environment variants

Generate outputs for development, test, staging, and production; confirm each profile carries proper endpoints, resources, and policies.

### 13.5. Secret handling

Generated configs must never embed real secrets outside allowed scopes. Tests can plant canary values to detect leaks across files, logs, and artifacts.

### 13.6. Schema evolution

Verify generated schemas remain compatible with old or new consumers per policy. For database migrations, verify ordering and safety of migration scripts.

### 13.7. Deployment validation

Run target-platform validators or dry-runs against manifests before applying. Successful parsing alone does not prove deployments will succeed.

## 14. Property-Based Testing for Generators

Property-based testing constructs varied inputs from a model and checks invariants that must always hold.

### 14.1. Input generators

Generate DSL models combining types, fields, annotations, names, and dependencies. Test data generators should record seeds for failure reproduction.

### 14.2. Property: generated output parses

For every valid input in the test domain, generated source must parse cleanly with the target parser.

### 14.3. Property: compilation

For small fixtures, generated source must compile cleanly under selected target configurations.

### 14.4. Property: round-trips

If the DSL supports import/export or serialize/deserialize, verify round-tripped models match original models semantically.

### 14.5. Property: stable generation

Identical inputs and configurations must yield identical outputs across repeated runs.

### 14.6. Property: no name collisions

Distinct declarations in supported domains must never silently produce identical target identifiers or overwrite outputs.

### 14.7. Property: semantic invariants

For example, nullable DSL fields must never lower into non-null primitives if doing so loses the ability to represent `null`.

### 14.8. Shrinking

When a property fails, frameworks shrink the input down to a minimal case. Save minimized fixtures as regression tests.

### 14.9. Domain boundaries

Generate small, large, empty, many-field, nested-type, generic, and special-name inputs within DSL limits.

## 15. Differential and Metamorphic Testing

When expected outputs are difficult to author directly, test relationships across processing paths.

### 15.1. Differential testing

Run the same model through two generator versions or two independent backends and compare semantics. Explain differences—not every text diff is a bug.

### 15.2. Reference implementations

A simple implementation or interpreter can act as an oracle for generated code. For instance, compute rule outputs via the interpreter and compare against generated code execution.

### 15.3. Metamorphic testing

Transform inputs in ways with known semantic effects and inspect output relations. For instance, adding comments or whitespace must not change generated program behavior.

### 15.4. Reordering invariants

If DSL rules dictate declaration order does not affect semantics, permuting declarations must preserve output behavior. Where order is significant, tests confirm corresponding semantics.

### 15.5. Renaming transformations

Renaming a symbol and updating all references should rename only corresponding target identifiers without altering behavior.

### 15.6. Dead declarations

Adding an unreferenced declaration should not alter runtime behavior, even if output files or metadata change per contract.

### 15.7. Comparing interpreter and generated backend

If the DSL has an interpreter, identical inputs must yield equivalent results across the interpreter and generated code. This strongly exposes semantic drift between backends.

## 16. Testing Compatibility Across Target Versions

Generators may support multiple compiler, runtime, or platform versions.

### 16.1. Target matrices

Define supported target versions and run compile/validation tests across each required version.

### 16.2. Runtime compatibility

Generated code may compile yet invoke runtime APIs absent in older versions. Verify dependencies and runtime APIs per target.

### 16.3. Language feature compatibility

The generator must know the target language version to emit appropriate syntax, such as records, sealed types, or pattern matching.

### 16.4. Platform variants

When generating for Windows, Linux, or varied architectures, test paths, line endings, native libraries, and platform-specific APIs.

### 16.5. Backward compatibility

Generated public APIs may be consumed externally. Compare signatures or ABIs across generator versions to detect breaking changes.

### 16.6. Schema compatibility

For generated API or event schemas, run compatibility checkers between prior and new versions.

### 16.7. Deprecation

When changing naming or APIs, generators may emit deprecation annotations or compatibility adapters during transition windows.

## 17. Testing Errors and Invalid Inputs

Generators must reject or handle invalid inputs in a controlled way.

### 17.1. Syntax errors

Grammatically invalid DSL inputs must emit clear diagnostics without letting the generator proceed on broken ASTs as if valid.

### 17.2. Semantic errors

Non-existent references, type mismatches, or duplicate declarations must be caught prior to code emission.

### 17.3. Unsupported constructs

If a backend lacks support for a feature, emit a specific error with source location. Never silently emit approximate code that alters semantics.

### 17.4. Boundary values

Test long names, high field counts, deep nesting, empty collections, Unicode strings, and boundary numeric values.

### 17.5. Error aggregation

Collect multiple independent diagnostics in a single pass when possible. However, never produce release outputs when correctness-blocking errors occur.

### 17.6. No partial artifacts

If generation fails midway, do not let partial new output be mistaken for a complete build. Emit to a staging directory and commit output only after all steps succeed.

### 17.7. Recovery

After failures, subsequent runs must clean or replace staging outputs properly. Never let leftover files from prior failures cause false test passes.

## 18. Testing Performance and Scale

A generator may work well on small fixtures yet become slow or memory-hungry on large projects.

### 18.1. Throughput

Measure declarations, files, or nodes generated per unit time.

### 18.2. Latency

Measure elapsed time from receiving a model until output is ready, including parsing, transformation, formatting, and I/O if within generator scope.

### 18.3. Memory profiles

Monitor peak memory, AST retention, template contexts, and output buffers. Stream outputs safely instead of holding everything in memory when feasible.

### 18.4. Large fixtures

Build projects with module, field, rule, and dependency counts approximating production workloads. Benchmarks must repeat and record environment conditions.

### 18.5. Incremental generation

Edit a single declaration in a large project and measure how many files regenerate. Verify final outputs match full generation.

### 18.6. Parallel generation

If emitting files concurrently, test for race conditions, collisions, deterministic ordering, and I/O limits.

### 18.7. Performance regressions

Track benchmarks across versions. A minor change in template engines or AST traversals can cause exponential cost increases.

## 19. Security Testing of Generated Code

Generated code can introduce attack surfaces into consuming applications.

### 19.1. Injection resistance

Use fixtures containing quotes, newlines, comment markers, Unicode, and control-syntax-like strings. Verify outputs preserve them strictly as data.

### 19.2. Unsafe APIs

Confirm the generator never emits shell commands, unsafe deserialization, or unnecessary reflection from ordinary inputs.

### 19.3. Path safety

Module and file names from the DSL must never construct output paths outside the output root.

### 19.4. Secret leakage

Never embed environment credentials into generated source or manifests. Secret references must remain references per contract.

### 19.5. Permission defaults

Generated deployment configs should enforce least privilege by policy and never open extra endpoints, ports, or roles unnecessarily.

### 19.6. Dependency safety

Generated source or manifests should not introduce off-allowlist dependencies or unpinned versions when policy forbids them.

### 19.7. Static analysis

Run linters, SAST, or rule checkers on generated code. Distinguish generator faults from target-project warnings.

### 19.8. Fuzzed source strings

Fuzz fields flowing into identifiers, string literals, paths, and annotations to uncover escaping or injection bugs.

## 20. Testing Formatters and Output Normalization

Formatting is part of the contract whenever output is committed or reviewed.

### 20.1. Formatting rules

Verify indentation, line wrapping, blank lines, import ordering, and trailing newlines per chosen convention.

### 20.2. Formatter idempotence

Run the formatter twice and confirm the second pass leaves output unchanged. This is a valuable property for formatting pipelines.

### 20.3. Formatter/compiler agreement

Formatters must never alter semantics or emit unparseable source. Run the parser/compiler after formatting.

### 20.4. Line endings

Normalize LF or CRLF per policy. Avoid failing golden tests solely over environment line endings if line endings carry no semantics.

### 20.5. Encoding

Outputs typically require UTF-8. Verify BOMs, Unicode, and invalid characters per target toolchain contracts.

### 20.6. Whitespace significance

Never strip whitespace arbitrarily in SQL, templates, or whitespace-sensitive languages. Normalization must fit the output format.

## 21. Testing Multi-File and Atomic Output

Generators typically emit interconnected file sets.

### 21.1. Output manifests

Emit manifests listing generated files, artifact types, hashes, and source origins. Tests verify file sets match without extra files.

### 21.2. Cross-file references

Verify generated classes or modules import/reference other files accurately. Compile the full output set to catch linking errors.

### 21.3. Atomic generation

Emit to a staging directory, validate outputs, and swap into the active output directory. This prevents consumers from seeing half-old, half-new file sets.

### 21.4. Stale file cleanup

When declarations are deleted, corresponding generated files must be cleaned per ownership rules. Never delete user-managed files.

### 21.5. Ownership markers

Generated files may carry headers or metadata indicating generator ownership. Toolchains should verify ownership before overwriting or deleting.

### 21.6. Partial failures

If generating one file fails, retain old outputs or discard staging. Tests verify no mixed states occur.

### 21.7. Concurrent invocations

Two generator runs on the same project can overwrite each other. Use locks or revisioned output directories with atomic promotion.

## 22. Source Fixtures and Test Data Design

Test quality depends on representative, understandable fixtures.

### 22.1. Small focused fixtures

Each fixture should isolate one feature such as nullable fields, enums, generics, nested objects, or annotations.

### 22.2. Realistic fixtures

Include select near-real projects to catch cross-feature interactions.

### 22.3. Edge-case fixtures

Build fixtures for special identifiers, string escaping, duplicate names, empty models, nested types, and version boundaries.

### 22.4. Invalid fixtures

Retain inputs with syntax errors, type mismatches, unresolved references, and unsupported constructs to test diagnostics.

### 22.5. Expected output organization

Separate expected outputs by target or backend. Never share a single golden file when target language versions produce differing syntax.

### 22.6. Fixture naming

Fixture names should identify the tested trait, such as `generic-bound`, `nullable-collection`, or `escaped-string`, making test reports self-explanatory.

### 22.7. Test isolation

Give each test a dedicated output directory and clean up afterward. Never let leftover files from prior tests pass subsequent tests artificially.

## 23. Test Harnesses for Generators

Test harnesses execute a consistent sequence of steps across many fixtures.

### 23.1. Loading DSL fixtures

Read inputs and target version configs from the fixture.

### 23.2. Parsing and validating

Run the parser and semantic analyzer; tests can inspect diagnostics before invoking the generator.

### 23.3. Generating output

Invoke the generator with test-controlled clocks, ID providers, filesystems, and configurations.

### 23.4. Inspecting output

List emitted files, check encodings, parse outputs, or compare golden files.

### 23.5. Compiling

Run the target compiler in an isolated test process or build the fixture project.

### 23.6. Executing

Run runtime tests on generated classes or artifacts.

### 23.7. Comparing results

Compare expected outputs/behavior, diagnostics, and metadata. On failure, reports should name the fixture and relevant generated file.

### 23.8. Capturing diagnostics

Bound stdout/stderr and compiler diagnostics. Never mask root causes with generic "generation failed" messages.

### 23.9. Seeds and reproducibility

For property-based tests, save seeds and minimized inputs to reproduce failures.

## 24. Mutation Testing for Generator Tests

Mutation testing evaluates whether the test suite detects intentional faults injected into the generator.

### 24.1. Mutation examples

Try changing type mappings, dropping annotations, swapping parameter order, dropping escaping, or altering null handling.

### 24.2. Killing mutants

A mutant is killed when at least one test fails upon detecting the change. Surviving mutants may reveal missing assertions or untested features.

### 24.3. Mutation scores

The mutation score is the fraction of mutants caught among examined mutants. Treat it as a reference metric, not an absolute measure of quality.

### 24.4. Equivalent mutants

A mutation may leave behavior unchanged across fixtures or the entire valid domain. Distinguish equivalent mutants from weak tests.

### 24.5. Focused mutations

Prioritize mutations in mappings, escaping, branch selection, and critical semantic transformations. Avoid generating pointless mutations merely to inflate counts.

## 25. CI Pipeline for Generated Code Testing

CI should layer test execution by cost and protection level.

~~~mermaid
flowchart TD
    A[DSL and generator changes] --> B[Unit and structural tests]
    B --> C[Golden and snapshot tests]
    C --> D[Target compilation tests]
    D --> E[Runtime and contract tests]
    E --> F[Security and compatibility tests]
    F --> G[Performance suite]
    G --> H[Publish generator artifacts]
~~~

### 25.1. Fast feedback

Unit, structural, and golden tests normally run early for rapid feedback.

### 25.2. Compile matrices

Compilation tests run across supported target versions and dependency sets.

### 25.3. Runtime integration

Runtime tests can execute in containers or test services to verify contracts.

### 25.4. Security scanning

Run static analysis, dependency scanning, and injection fixtures against generated outputs.

### 25.5. Performance suites

Heavy benchmarks can run on schedules or on major generator changes. Regression gates should use stable thresholds.

### 25.6. Artifact retention

Preserve generated outputs and test reports on CI failures so reviewers can inspect them. Avoid storing secrets or real data.

### 25.7. Version matrices

Record generator versions, target compilers, runtime dependencies, and platforms in reports so failures remain reproducible.

## 26. Comprehensive Example: Testing a Java Model Generator

Suppose the DSL declares:

~~~text
model Customer {
    id: UUID
    name: String
    nickname: String?
    tags: List<String>
}
~~~

The generator emits a Java class `Customer`.

### 26.1. Golden test

Expected output includes fields, constructors, accessors, and annotations per generator conventions. Golden tests verify text output.

### 26.2. Structural test

Parse Java output and verify `Customer` has field `id` of type `UUID`, `name` of type `String`, `nickname` matching nullable mapping, and `tags` as `List<String>`.

### 26.3. Compilation test

Compile `Customer.java` with runtime dependencies. This checks imports and real type mappings.

### 26.4. Runtime test

Instantiate objects, set `nickname` to `null`, add tags, and verify getters/serialization per contract.

### 26.5. Escaping test

Use names containing quotes, newlines, and Unicode in data fixtures to verify serializers or generated literals when emitting constants.

### 26.6. Determinism test

Run the generator twice on the same model and compare output hashes. Confirm no timestamps or uncontrolled random suffixes exist.

### 26.7. Compatibility test

Compile outputs against each supported Java target and confirm generated APIs do not change unexpectedly across generator versions.

## 27. Comprehensive Example: Testing an SQL Generator

Suppose the DSL describes a table:

~~~text
table Customer {
    id: UUID primary-key
    email: String unique
    createdAt: Instant required
}
~~~

### 27.1. SQL golden tests

Compare generated `CREATE TABLE` statements against expected SQL for the selected dialect.

### 27.2. Parser tests

Parse generated SQL with the dialect's parser to validate syntax.

### 27.3. Database integration

Apply migrations on a temporary database, verify schema creation, and test constraint enforcement.

### 27.4. Constraint behavior

Attempt inserting duplicate emails to confirm unique constraints; omit `createdAt` to confirm required constraints.

### 27.5. Identifier safety

Use field names containing SQL keywords or supported special characters and verify proper quoting.

### 27.6. Migration ordering

When generating multiple migrations, verify ordering, dependencies, and applicability on prior schemas.

### 27.7. Rollback behavior

If rollback migrations are supported, run rollback scripts against fixture databases and identify what data may be lost.

## 28. Common Mistakes

### 28.1. Checking only that the generator throws no exceptions

The generator may complete while emitting faulty output. Inspect contents, structure, and behavior.

### 28.2. Relying solely on golden tests

Golden tests do not prove code compiles or runs properly. Pair with structural, compilation, and runtime tests.

### 28.3. Updating snapshots automatically without review

Blindly accepting new snapshots masks regressions. Review diffs and run higher-layer tests.

### 28.4. Not testing target compilers

Generated source may work on newer compilers while breaking older supported targets.

### 28.5. Fixtures covering only simple cases

Omitting generics, nullability, Unicode, collisions, nested types, and boundaries leaves many bugs hidden.

### 28.6. Overly brittle text comparisons

Line endings or import order create test noise. Use structural tests when semantics matter more than formatting, while keeping golden tests for textual contracts.

### 28.7. Over-normalizing

Stripping all whitespace or sorting all fields can mask output bugs. Normalize only non-semantic aspects per explicit policy.

### 28.8. Not checking stale outputs

Generators may leave behind files from deleted declarations. Verify manifests and stale file cleanup.

### 28.9. Not testing atomic generation

Midway failures can leave mixed old and new outputs. Use staging directories and test failure cleanup.

### 28.10. Ignoring deterministic output

Randomly shifting outputs cause noisy diffs, cache misses, and unreproducible builds. Pin ordering, clocks, and ID sources.

### 28.11. Not testing source mapping

Generated compile errors may point to wrong DSL lines, hurting debugging. Test end-to-end mappings and diagnostics.

### 28.12. Testing only valid outputs without invalid inputs

Generators must reject or clearly report invalid, unsupported, or dangerous inputs.

### 28.13. Not testing injection

Strings flowing into SQL, shells, HTML, or source code can turn into control syntax. Maintain security fixtures for each sink.

### 28.14. Unisolated tests

Leftover outputs or developer environment settings skew results. Use dedicated workspaces and pinned dependencies.

## 29. Design Principles for Generated Code Testing

A strong generator testing strategy defines clear contracts and checks everything from minimal output units up to integrated runtime behavior.

### 29.1. Verify across multiple layers

Combine golden, structural, compilation, runtime, property-based, and integration tests. Each layer catches a distinct class of bugs.

### 29.2. Test against the DSL contract

Every DSL feature—types, nullability, enums, generics, rules, and annotations—needs fixtures expressing expected output.

### 29.3. Use real target toolchains

Compile and validate using the actual compilers/parsers consumers use, with pinned versions and dependencies.

### 29.4. Verify behavior

For generated code carrying logic, test behavior via public APIs and boundary cases.

### 29.5. Guarantee deterministic output

Identical inputs/configs/toolchains yield identical outputs. Control clocks, randomness, ordering, and environments.

### 29.6. Verify security

Test escaping, paths, injections, secret leakage, permission defaults, and dependency policies.

### 29.7. Test failures and recovery

Verify invalid inputs, generator crashes, partial outputs, cleanup, and post-failure reruns.

### 29.8. Keep fixtures small and purposeful

Each fixture targets one behavior; add select realistic integration fixtures for feature interactions.

### 29.9. Compare against oracles

Use interpreters, full compilers, or reference implementations to verify generated backend semantics.

### 29.10. Measure performance

Benchmark representative projects, high file counts, incremental generation, and memory usage. Track regressions across versions.

### 29.11. Review snapshots with discipline

Snapshot diffs should be reviewed alongside rationale, target compatibility, and compile/runtime results.

### 29.12. Save reproduction evidence

Test reports should log input fixtures, generator versions, target versions, dependencies, and seeds to replay failures.

## 30. Key Terms to Remember

| Term | Meaning |
|---|---|
| Generated Code | Source code or artifacts emitted automatically from a DSL |
| Code Generator | Component transforming models or ASTs into output |
| Golden Test | Test comparing output against stored expected files |
| Snapshot Test | Test saving and comparing output states across versions |
| Structural Test | Test checking AST or document trees instead of only text |
| Compilation Test | Test compiling output using target compilers |
| Runtime Test | Test verifying execution behavior of generated artifacts |
| Property-based Test | Test verifying invariants across automatically generated inputs |
| Differential Test | Comparing outputs or behaviors across implementations |
| Metamorphic Test | Checking output relations under controlled input transformations |
| Fixture | Inputs and supporting data prepared for tests |
| Snapshot Update | Updating expected outputs after reviewing diffs |
| AST | Abstract Syntax Tree of source |
| Type Mapping | Rules mapping DSL types to target types |
| Source Mapping | Linking generated output positions back to DSL source |
| Deterministic Generation | Producing identical output given identical inputs and configs |
| Reproducible Build | Process producing reproducible artifacts from fixed inputs/toolchains |
| Target Matrix | Set of compiler/runtime/platform versions to test |
| Contract Test | Test confirming producers/consumers or generators satisfy contracts |
| Mutation Testing | Evaluating fault detection by injecting deliberate changes |
| Atomic Generation | Publishing outputs as a complete unit after generation succeeds |
| Stale Generated File | Leftover file from a deleted source declaration |
| Code Emission | Stage writing source/artifacts from models |
| Output Normalization | Normalizing non-semantic output parts prior to comparison |
| Security Fixture | Inputs designed to test injection, paths, or data leaks |
| Test Harness | Infrastructure executing generators, checking outputs, and collecting results |

Generated code testing must verify the full path from DSL inputs to artifacts consumed by target systems. Golden tests support visual review, structural tests verify tree shapes, compilation tests check validity, runtime tests confirm behavior, and property/differential tests expand scenario coverage. Adding deterministic generation, source mapping, compatibility matrices, security fixtures, and atomic output checks allows teams to evolve generators confidently while preserving artifact contracts and reproducibility.
