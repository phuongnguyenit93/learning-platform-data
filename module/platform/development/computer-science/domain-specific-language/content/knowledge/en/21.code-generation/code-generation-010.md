# Generated Output Validation

In a compiler for a Domain-Specific Language (DSL), the code generation step transforms an AST or IR into source code, bytecode, SQL, configurations, or another output form. However, successfully producing an output file does not prove that the output is valid or preserves the intended semantics of the DSL program. **Generated output validation** is the process of confirming that the code generator's product satisfies the target contract and preserves the semantics defined for the DSL.

Generated output validation spans multiple layers: whether the output follows target syntax, compiles or loads successfully, uses valid types and APIs, behaves equivalently to the DSL, and is safe, deterministic, and traceable. Depending on the target, validation may invoke another compiler, re-parse the output, run tests, validate schemas, execute inside a sandbox, or compare against a reference interpreter.

This is a critical step in the code generation pipeline because backend bugs can turn a valid DSL into a broken, hard-to-debug, or dangerous target program. A sound validation strategy should be grounded in the target contract, distinguish DSL authors' errors from code generator bugs, and provide traceability back to the source.

## 1. Why Validate Generated Output?

Code generators typically process semantically analyzed ASTs or IR. Even so, the backend can still emit faulty outputs due to errors in type mapping, precedence, literal escaping, target naming, runtime APIs, or target versions.

For example, the DSL contains the expression:

```text
2 + 3 * 4
```

If the backend emits `((2 + 3) * 4)` instead of `2 + (3 * 4)`, target code may compile successfully while yielding a result differing from DSL semantics. Syntax checks alone will not catch this bug.

Another example is a query DSL:

```text
query activeCustomers {
    from Customer
    where status == ACTIVE
    select id, name
}
```

The backend might emit syntactically valid SQL yet concatenate user data directly into query strings, introducing SQL injection. Therefore, output must be validated for syntax, behavior, and security.

### 1.1. Core Objectives

- Confirm output conforms to target grammar or format.
- Confirm code compiles, links, loads, or is accepted by the target system.
- Verify mappings of types, operators, control flow, and runtime APIs.
- Confirm output behavior matches DSL semantics within supported scope.
- Detect escaping flaws, injections, unintended access, and unsafe configs.
- Ensure source maps, debug metadata, and provenance remain usable.
- Detect unstable outputs or unexpected environmental dependencies.
- Provide clear diagnostics attributing errors to the DSL, backend, or target environment.

### 1.2. Successful Generation Does Not Equal Correct Output

Different verification states can be distinguished:

| State | What Is Confirmed | What Is Not Guaranteed |
|---|---|---|
| File created | Backend successfully wrote output | Syntax and semantics |
| Parse succeeded | Output has valid syntactic structure | Types, linkage, and behavior |
| Compile succeeded | Target compiler accepted the code | Whether behavior matches DSL |
| Runtime tests passed | Checked cases run properly | Unchecked cases |
| Conformance achieved | Output satisfies defined contract and test suite | Every conceivable bug in every environment |

Validation should be reported within its specific scope. A successful compile must not be reported as proof that semantics are comprehensively verified.

## 2. Where Does Output Validation Sit in the Pipeline?

A pipeline can be organized as follows:

```text
DSL source
    |
    v
Lexer / Parser
    |
    v
AST
    |
    v
Name resolution / Semantic analysis
    |
    v
Type checking / Domain validation
    |
    v
Lowering / Optimization
    |
    v
Target code generator
    |
    v
Generated output
    |
    +--> Parse / format validation
    +--> Target compiler / linker
    +--> Static analysis / security checks
    +--> Runtime and semantic tests
    +--> Source-map validation
    |
    v
Validated artifact
```

Not every project needs to run every check above on every build. For instance, compile checks can run in CI; semantic equivalence tests can run in the backend test suite; JSON schema validation can execute immediately upon output creation.

### 2.1. Pre-Generation and Post-Generation Validation

Validating AST/IR prior to code generation weeds out unqualified inputs: unresolved nodes, unknown types, or features unsupported by the target. Post-generation validation confirms the backend transformed a valid model into valid output.

Both layers complement each other. Validating inputs alone lets emitter bugs slip through. Validating outputs alone yields diagnostics hard to trace back because source context and DSL intent have been lowered away.

### 2.2. Validation in Development vs. Production

In development environments, the compiler can perform extra re-parsing, test compilation, and quick tests for early feedback. In production, artifacts can be validated once in the build pipeline, signed or packaged as verified artifacts, and then deployed identically.

Never validate one output and then regenerate another unverified version without content-binding hashes. The deployed artifact must be the exact validated artifact.

## 3. Defining the Output Contract

Before validating, we must know what output must conform to. The output contract specifies format, version, runtime, APIs, limits, and semantics promised by the backend.

Java target example:

| Property | Example Contract |
|---|---|
| Language | Java |
| Version | Java 21 |
| Encoding | UTF-8 |
| Package | Mapped from DSL module |
| Runtime library | Compatible `dsl-runtime` version |
| Null model | Optional and null checks per DSL |
| Decimals | `BigDecimal` with defined rounding mode |
| Error model | Runtime exceptions carrying source metadata |
| Build artifacts | Classes and associated metadata |

For SQL, the contract must specify dialect, schema, parameter binding, and null semantics. For JSON/YAML, the contract must define schema, version, and required fields.

### 3.1. Checking the Right Target Version

Code valid in a newer version may be invalid in the version users actually deploy. Validation must use the exact declared target and runtime versions.

### 3.2. Checking Runtime Compatibility

Output may reference classes or functions missing from the actual runtime. Verify that dependencies and APIs used by the code generator exist in supported runtime versions.

### 3.3. Target Capabilities

Not every DSL feature can be represented on every target. The contract must list supported capabilities, or the backend must reject unmappable nodes. Never silently emit an approximate construct with different semantics.

## 4. Validating Output Structure and Syntax

The first layer confirms output adheres to the format required by the target.

### 4.1. Re-Parsing Generated Source Code

For targets with parsers, re-parse output using the target parser or equivalent tooling. This catches bugs like missing braces, wrong delimiters, invalid literals, or malformed syntax emitted by the emitter.

For example, if the DSL generates Java, invoke a Java parser or run the Java compiler in check mode. For SQL, use a dialect parser or database in a test environment.

Re-parsing only confirms syntax. It does not prove symbols exist, types align, or behavior is correct.

### 4.2. Schema Validation for Data Formats

When output is JSON, YAML, XML, or a configuration format, validate both syntax and schema:

- Is the JSON parseable?
- Are required fields present?
- Are field types accurate?
- Are enum or scalar values within allowed sets?
- Are cross-field references and relationships valid?

For example, JSON output may parse cleanly while `replicas` is the string `"3"` instead of a schema-mandated integer. Schema validation is needed after syntax parsing.

### 4.3. Checking File and Artifact Structure

For multi-file outputs, check manifests, packages, paths, filenames, encodings, and required file sets. A Java class might be syntactically valid yet sit in the wrong package path; an artifact might lack metadata expected by the runtime.

### 4.4. Do Not Rely Solely on Regex

Regexes help with simple format checks, yet cannot replace target parsers for nested or complex grammars. For example, searching for `;` cannot prove every Java statement terminates properly because semicolons can appear inside strings or comments.

## 5. Compilation, Linking, and Trial Loading

For compiled target languages, a key validation step is invoking the target compiler or linker.

### 5.1. Compiling Generated Source

Trial compilation catches many errors invisible to parsing:

- Type mismatches.
- Non-existent methods or classes.
- Wrong packages or imports.
- Mismatched function signatures.
- Accessing private members.
- Unsatisfied generic bounds.
- Generated syntax unsupported by the target language version.

The target compiler should be configured with exact classpaths, module paths, target versions, and compiler flags matching real build environments.

### 5.2. Linking and Dependency Resolution

Even when individual source files compile in isolation, the full artifact may fail linking or dependency resolution. Verify external symbols, runtime libraries, plugins, and required modules.

### 5.3. Trial Loading or Instantiation

For some runtimes, loading classes, modules, or workflow definitions catches configuration bugs that surface only post-compilation. For instance, a dependency injection container misses a binding, a workflow engine fails to recognize a task type, or a plugin descriptor is invalid.

### 5.4. Validation Environments Must Be Controlled

Trial compilation or loading should use isolated environments, pinned dependencies, and produce no unintended side effects. If validation executes generator-created code, apply sandboxing and appropriate privilege limits.

## 6. Validating Type Mappings

Output can be syntactically valid yet type-wrong if the backend maps types inaccurately.

DSL example:

```text
let amount: Money = order.total
```

If `Money` maps to `double` while DSL semantics mandate exact decimal precision and currency, output may compile yet break business calculations.

### 6.1. Type Mapping

Checks must verify:

- Source types map to defined target types.
- Nullable/optional modifiers are not lost.
- Generics and variance are handled accurately.
- Domain types like `Money` or `CustomerId` are not conflated.
- Precision, overflow, and rounding are preserved.
- Operator result types match runtime signatures.

### 6.2. Checking Operations

For example, a DSL defines `Money * Percentage -> Money`. The backend must emit the matching target call or expression. Emitting `Money * double` when the runtime lacks that overload fails compilation; if it exists with different rounding semantics than the DSL, compilation succeeds while behavior diverges.

### 6.3. Nullability and Missing Values

If the DSL distinguishes null, missing, and unknown, output must preserve those distinctions. Collapsing all three into `null` or a default value can alter conditional outcomes and access behaviors.

### 6.4. Validating Type Metadata

For targets with type erasure or weak runtime typing, compilers may need runtime metadata or checks. Output validation should confirm sufficient metadata is emitted to enforce DSL constraints at runtime.

## 7. Validating Semantic Preservation

This is the most crucial layer: output must execute with the same meaning as the source DSL program across supported features.

### 7.1. Comparing Against a Reference Interpreter

If the DSL has an interpreter, run identical inputs through both the interpreter and the generated target program, then compare observable results.

```text
                 DSL program
                      |
             +--------+--------+
             |                 |
             v                 v
       Reference interpreter  Code generator
             |                 |
             v                 v
       Reference result     Generated target
                               |
                               v
                          Target runtime
                               |
                               v
                         Target result
             |                 |
             +--------compare--+
```

Comparisons should cover return values, mutated state, errors, order of side effects, and other observable outcomes.

### 7.2. Golden Tests

Golden tests store expected outputs for specific DSL inputs. When the code generator changes, tests compare new outputs against reference snapshots.

Golden tests excel at catching unintended shifts in names, formatting, file layouts, and mappings. However, whitespace differences do not necessarily mean broken semantics; decide whether to compare byte-for-byte or normalize outputs before comparing.

### 7.3. Differential Testing

Differential testing executes the same program across multiple execution engines or backends and compares results. For example, an interpreter, a Java backend, and a bytecode backend must produce equivalent outcomes across their shared feature set.

### 7.4. Property-Based Testing

Generate many valid ASTs or DSL programs, execute through both the interpreter and generated target, and verify invariants. This expands input coverage beyond handwritten examples.

### 7.5. Boundary and Edge-Case Testing

Key cases include:

- Negative numbers, huge numbers, overflow, and rounding.
- Null, missing, and unknown values.
- Unicode strings, escape sequences, and empty strings.
- Empty lists, single-element lists, and multi-element lists.
- Untaken conditional branches.
- Short-circuiting and evaluation order.
- Exceptions and failures from external services.
- Boundary values for refinement types or measurement units.

## 8. Validating Control Flow and Evaluation Order

Backends can emit syntactically valid code that alters grouping or execution order.

### 8.1. Operator Precedence

DSL:

```text
a + b * c
```

If `*` has higher precedence than `+`, output must preserve `a + (b * c)`. If the emitter drops parentheses improperly, the target may construct a different expression tree.

### 8.2. Associativity

The expression `a - b - c` typically means `(a - b) - c`. The backend must not emit different grouping if the target uses different associativity rules or after lowering expressions into specific structures.

### 8.3. Short-Circuiting

If the DSL defines `and` and `or` as short-circuiting, the target must not evaluate skipped branches. Replacing `and` with a function taking two eagerly evaluated arguments can alter side effects.

### 8.4. Statement Ordering

Actions inside blocks may require sequential execution. The backend must not reorder them if actions have side effects or depend on prior state.

### 8.5. Exceptions and Finally

If the DSL specifies cleanup, rollback, or finally semantics, the target must guarantee those steps execute even when errors occur. Test both normal paths and exception paths.

## 9. Validating SQL Targets

When generating SQL, output validation must consider both dialect and execution mechanics.

### 9.1. Parsing by Exact Dialect

SQL differs across PostgreSQL, SQLite, MySQL, SQL Server, and other DBMSs. Validation via parsers or databases must use the exact target dialect.

### 9.2. Parameter Binding

Data values should be passed via bind parameters rather than concatenated into SQL strings.

Safe example:

```sql
SELECT id, name
FROM Customer
WHERE status = ? AND age >= ?
```

The values `ACTIVE` and `18` pass separately via parameter APIs. Table and column names must come from validated schemas or symbols, then be quoted per dialect.

### 9.3. Null and Boolean Semantics

SQL uses three-valued logic in many expressions. If the DSL uses two-valued logic, the backend must translate explicitly to avoid altering filter outcomes.

### 9.4. Schema and Permission Checks

Queries can be syntactically valid yet reference non-existent tables/columns or lack database permissions. Validate using schema metadata, prepared statements, or running against a test database with a representative schema.

### 9.5. Query Plan Checks

For some query DSLs, query plans can be inspected to catch full table scans or unused indexes. This is a dedicated performance check and does not replace correctness checks.

## 10. Validating JSON, YAML, and Configuration Outputs

When targets are data formats or configs, validation typically involves multiple layers:

1. Parse format syntax.
2. Validate schema.
3. Check cross-field references and relationships.
4. Check schema or API version.
5. Trial-load into the target system inside a safe environment.

Deployment configuration example:

```yaml
service:
  name: order-api
  replicas: 3
  port: 8080
```

A YAML parser confirms syntax alone. Schemas may enforce that `replicas` is a positive integer, `port` lies in a valid range, and `name` obeys naming rules. Target systems may also enforce resource, network, or permission policies.

### 10.1. Schema Versions

Outputs must declare the schema version supported by consumers. Files valid under a new schema may be rejected by older runtimes.

### 10.2. Defaults and Omitted Fields

If the generator omits a field assuming the target provides a default, verify the target default matches DSL semantics. Defaults can change across target versions.

## 11. Output Security Validation

Generated output can become input to compilers, databases, shells, browsers, or deployment systems. Therefore, inspect how data and identifiers are represented.

### 11.1. Injection

Common risks:

- SQL injection when concatenating data into queries.
- Command injection when generating shell commands.
- Code injection when interpolating user strings into source code.
- Template injection when data is interpreted as template expressions.
- Path traversal when filenames or paths come from inputs.

Primary defenses are separating data from code structure, using parameterization, context-aware encoders, identifier allowlists, and path validation.

### 11.2. Context-Aware Escaping

There is no single escape function safe across all targets. Escaping for Java strings, JavaScript strings, JSON strings, HTML, SQL literals, and shell arguments follows distinct rules.

Generators should use target-specific APIs or libraries rather than manually replacing a few characters.

### 11.3. Generated Dependencies and APIs

Output may reference dangerous libraries or APIs. Verify dependency lists, access permissions, and allowed APIs against system policies.

### 11.4. Never Execute Untrusted Output on Primary Hosts

If execution testing is needed, run inside sandboxes with restricted filesystem, network, CPU, and memory limits. Never expose production data or real credentials to unvalidated output.

### 11.5. Artifact and Provenance Checks

For critical builds, record output hashes, compiler versions, target profiles, dependencies, and DSL sources. Metadata aids auditing and pinpoints which inputs produced an artifact.

## 12. Validating Source Maps and Debuggability

Target code usually differs structurally from the DSL. Source maps link output positions back to source positions.

Example:

```text
DSL: rules/shipping.dsl:12
    shipping.fee = 0

Generated: ShippingRules.java:48
    context.shipping().setFee(Money.zero());
```

### 12.1. Checking That Mappings Exist

Confirm every significant target snippet has a mapping or is marked synthetic. Runtime errors in generated target code must trace back to source AST/IR nodes.

### 12.2. Mapping Accuracy

Check not only existence but also mapping precision: source spans must point to the exact corresponding node rather than drifting to adjacent declarations or expressions.

### 12.3. Generated Code Without Direct Source

Compilers can generate helpers, temporary variables, or wrappers not appearing directly in the DSL. Mark these as compiler-generated and attach origin links when helpful.

### 12.4. Unicode and Positions

Source maps must agree on offsets, lines, and columns between DSL and target. UTF-8 bytes, UTF-16 code units, and display columns can differ; faulty conversions skew debugger highlighting.

## 13. Output Determinism and Reproducibility

Identical DSL inputs, dependencies, and configuration should produce stable outputs. Determinism aids diff reviews, caching, reproducible builds, and incident investigation.

Sources of non-deterministic output:

- Unstable traversal of maps or symbol tables.
- Timestamps or absolute build machine paths.
- Randomly generated temporary variable names.
- Locales affecting numbers, dates, and string formatting.
- Unpinned dependency versions.
- Module ordering depending on filesystem listing order.

### 13.1. Determinism Checks

Generate output multiple times from identical inputs in a fixed environment and compare hashes or contents. When differences appear, determine whether they are permitted or bugs.

### 13.2. Reproducible Build Checks

Reproducible builds require controlling inputs, compiler, runtime, dependencies, and configurations. Outputs must be reproducible across build environments within promised boundaries.

### 13.3. Caching and Invalidation

Output caches must key on hashes of DSL sources, dependencies, compiler version, target profile, and runtime contract. Whenever an output-affecting input changes, the cache must invalidate.

## 14. Validating Multi-File Outputs

A backend may emit many source files, metadata, resources, and manifests. Validation must treat the artifact as a cohesive whole.

Checks can include:

- Every file referenced in the manifest exists.
- No unintended duplicate filenames or packages exist.
- Every imported class/module exists in output or dependencies.
- Source maps point to real target files.
- Metadata versions match the runtime.
- No stale files outside the current build linger if clean output is required.
- No path escapes permitted output directories.

### 14.1. Output Manifests

Generators can emit manifests listing files, artifact kinds, hashes, and associated modules. Validators compare manifests against the filesystem to spot missing or leftover files.

### 14.2. Atomic Generation

Avoid letting failed runs leave half-old, half-new output. Generate into a temporary directory, validate everything, and replace live output once all required checks pass.

### 14.3. Stale Outputs

When a declaration is removed from the DSL, its old generated file may linger. Build systems must track generator-owned files to delete or flag stale outputs safely.

## 15. Validating Multiple Backends

One DSL can emit Java, SQL, and bytecode from the same IR. Backends must satisfy identical semantics across shared features.

```text
                 Typed IR
                    |
          +---------+---------+
          |         |         |
          v         v         v
       Java BE    SQL BE   Bytecode BE
          |         |         |
          v         v         v
       JVM tests  DB tests   VM tests
          |         |         |
          +---- semantic comparison ----+
```

### 15.1. Conformance Suites

Build a shared test suite of DSL programs and expected outcomes. Each backend executes the suite on its target. Unsupported features per backend must be declared explicitly rather than silently skipped.

### 15.2. Comparing Observable Behavior

Backends do not have to produce identical code, yet must exhibit equivalent observable behavior: return values, state, errors, and side effects per DSL semantics.

### 15.3. Capability Matrices

A capability matrix tracks which targets support which features:

| DSL Feature | Java Backend | SQL Backend | Bytecode Backend |
|---|---|---|---|
| Boolean expressions | Yes | Yes, requires null mapping | Yes |
| Custom domain functions | Runtime API | Only with UDF/mapping | Runtime call |
| Side-effect actions | Yes | Usually restricted | Yes |
| Workflow retry | Runtime support | Not direct | Runtime support |

Actual matrices must be maintained per backend version and target profile.

## 16. Classifying Errors During Output Validation

When validation fails, distinguish root causes so users or maintainers know who acts next.

| Error Category | Example | Likely Responsible Party |
|---|---|---|
| Source DSL error | Invalid expression or type mismatch | DSL author or frontend |
| Lowering error | Node improperly lowered to IR | Compiler team |
| Code generator error | Missing brace, wrong mapping, or missing import | Backend team |
| Target compatibility error | Using API unavailable in target version | Target config or backend |
| Dependency error | Missing runtime library or version conflict | Build/dependency setup |
| Semantic error | Output runs yet diverges from DSL behavior | Compiler/runtime implementation |
| Environment error | Database, filesystem, or runtime unavailable | Test environment |
| Security policy error | Output uses forbidden API or dependency | Backend/policy configuration |

### 16.1. Diagnostics Should Trace Back to DSL Sources

If the target compiler flags an error on a generated line, source maps should locate the matching DSL node. Diagnostics can present both target location and DSL location.

### 16.2. Internal Generator Bugs

If a validated IR node cannot be emitted by the backend, that is usually missing support or an internal backend bug. Do not tell users DSL syntax is invalid when failures happen after semantic analysis.

### 16.3. Do Not Mask Failures with Fallback Output

When validation fails, do not silently substitute default snippets or stale outputs. Invalid artifacts must be marked failed to prevent accidental deployment.

## 17. Organizing the Validation Pipeline

A pipeline can be tiered by cost and purpose:

| Tier | Contents | Appropriate Timing |
|---|---|---|
| Fast structural checks | Files, encoding, syntax, schemas, and manifests | Every generation pass |
| Target compile checks | Compile/link/load with target toolchain | CI or build validation |
| Semantic tests | Comparing interpreter and generated outputs | Backend test suites |
| Security checks | Injection, dependencies, API policies, sandboxing | CI and pre-release |
| Reproducibility checks | Repeated generation and output/hash comparisons | CI or release pipelines |
| Deployment validation | Trial loading in staging target systems | Pre-deployment |

### 17.1. Fail Fast

Structural and syntax errors should be caught early because they are cheap and block costlier stages. If output fails parsing, skip running execution tests on it.

### 17.2. Parallelizing Independent Checks

Independent checks can run concurrently: source map validation, static security scans, and determinism checks. However, compilation requires written outputs, and runtime tests require compiled artifacts. Model dependencies cleanly.

### 17.3. Recording Traceable Results

Every validation run should record compiler version, target profile, input hash, output hash, toolchain version, and per-tier outcomes. This identifies precisely which artifact passed verification.

## 18. Comprehensive Example: Validating Java Output from a DSL

Source DSL:

```text
rule freeShipping {
    when order.total >= Money(1_000_000, VND)
         and order.status == PAID
    then order.shippingFee = Money.zero(VND)
}
```

Backend generates Java:

```java
public final class ShippingRules {
    public static void applyFreeShipping(Order order) {
        boolean eligible =
            order.total().compareTo(Money.of(1_000_000, Currency.VND)) >= 0
            && order.status() == OrderStatus.PAID;

        if (eligible) {
            order.setShippingFee(Money.zero(Currency.VND));
        }
    }
}
```

A validation workflow might include:

1. **Structural check:** confirm Java file creation, UTF-8 encoding, and package path.
2. **Parse/compile:** compile using exact Java version and runtime libraries.
3. **Type/API check:** confirm `Money`, `Order`, `OrderStatus`, and referenced methods exist with matching signatures.
4. **Semantic test:** construct orders below, at, and above threshold; check shipping fees after execution.
5. **Boundary test:** test mismatched currencies, null values if allowed, and errors on invalid data.
6. **Source-map check:** errors inside the generated method trace back to the DSL rule line.
7. **Determinism check:** regenerate with identical input and profile to confirm output stability.
8. **Artifact check:** confirm all required classes and metadata exist in the output bundle.

If compilation fails because `Money.zero` does not exist, that is likely a runtime API mapping bug. If compilation succeeds yet threshold checks fail, review comparison semantics or currency representation. If only source locations drift, inspect the source-map builder.

## 19. Comprehensive Example: Validating SQL Output

DSL:

```text
query adultCustomers {
    from Customer
    where age >= minimumAge and status == ACTIVE
    select id, name
}
```

Generated SQL:

```sql
SELECT id, name
FROM Customer
WHERE age >= ? AND status = ?
```

Validation steps:

1. Parse against the selected SQL dialect.
2. Verify `Customer`, `age`, `status`, `id`, and `name` exist in the schema.
3. Confirm bind parameters have compatible types.
4. Prepare the statement in a test database.
5. Execute on data fixtures and compare results against the DSL interpreter.
6. Verify null semantics and collation when they affect results.
7. Inspect query plans if performance requirements apply.
8. Confirm input data is never concatenated into SQL text.

Successfully parsing SQL does not prove schema alignment or security. Multiple validation layers are therefore necessary.

## 20. Validating Generated Code in CI

CI can automate validation so every compiler or DSL change is checked consistently.

Sample pipeline:

```text
Checkout source + dependencies
          |
          v
Run DSL frontend and semantic checks
          |
          v
Generate target artifacts
          |
          v
Validate file structure / schema
          |
          v
Compile / parse with target toolchain
          |
          v
Run conformance and runtime tests
          |
          v
Run security and reproducibility checks
          |
          v
Package validated artifact + metadata
```

### 20.1. Do Not Ignore Validation Failures

If validation is mandatory, CI must fail whenever an essential step fails. Do not log warnings and proceed to package invalid artifacts.

### 20.2. Separating Required and Extended Tests

Checks can be tiered by criticality:

- Required: parsing, schemas, compilation, and core semantic tests.
- Extended: property-based, fuzzing, performance, and deep security scans.
- Environment-specific: databases or workflow engines in staging.

Tiering keeps CI runtimes reasonable without turning mandatory correctness checks into optional ones unintentionally.

### 20.3. Preserving Validated Artifacts

Artifacts should be hashed and stored with validation metadata. At deployment, use that exact artifact instead of regenerating downstream with potentially differing settings.

## 21. Fuzzing and Resilience Testing of Code Generators

Fuzzing generates diverse DSL programs or input ASTs to uncover cases causing generators to crash, hang, emit unparseable output, or behave anomalously.

### 21.1. Grammar-Based Fuzzing

Generating inputs from grammar yields numerous nearly-valid DSL programs. Focus on deeply nested expressions, large collections, Unicode names, boundary literals, and operator combinations.

### 21.2. Mutation-Based Fuzzing

Start from valid programs and mutate tokens, types, literals, or structures to check how the compiler handles near-invalid inputs.

### 21.3. Checking Invariants

Useful invariants:

- Generator never crashes on valid ASTs.
- Output is valid per target parser.
- Every referenced symbol has a mapping or dependency.
- Output does not exceed defined resource bounds.
- Identical inputs and configs produce deterministic outputs.
- Runtime behavior preserves specified semantic invariants.

Fuzzing complements example-based testing; it does not replace domain tests or conformance suites.

## 22. Validation Performance

Output validation can be time-consuming, especially when invoking target compilers, databases, or large test suites.

Manage costs by:

- Running cheap checks before expensive checks.
- Re-validating only affected outputs when dependency graphs allow.
- Caching results keyed on input, compiler, target profile, and toolchain hashes.
- Splitting suites into smoke, conformance, and stress tests.
- Running independent checks in parallel.
- Using minimal test environments compatible with real runtimes.

Never skip semantic or security checks merely because they are slow. Schedule when they run, yet ensure mandatory checks execute prior to release or deployment.

## 23. Common Pitfalls in Generated Output Validation

| Pitfall | Consequence | Remedy |
|---|---|---|
| Checking only file existence | Output may have broken syntax or semantics | Parse and compile with target toolchain |
| Compiling without running tests | Syntactically valid code with wrong behavior slips through | Use conformance and differential tests |
| Validating with wrong target version | Results fail to reflect deployment environments | Pin target profile and toolchain |
| Comparing text without semantics | Whitespace changes fail builds or behavioral bugs pass | Combine golden, compile, and execution tests |
| Ignoring null and precision | Business calculations fail at boundaries | Test types, arithmetic, and missing values |
| Using raw strings for SQL or code | Injections and broken output syntax | Parameterize and encode per target |
| Not checking runtime dependencies | Output compiles yet fails to load or run | Verify linking, loading, and runtime contracts |
| Not checking source maps | Target errors are hard to trace back to DSL | Validate mappings and related spans |
| Not checking determinism | Unstable diffs and caching | Re-generate and compare outputs/hashes |
| Substituting fresh output for validated artifacts | Deployed artifact may differ from validated one | Hash and ship exact verified artifacts |
| Not classifying errors | Users cannot tell DSL errors from backend bugs | Tiered diagnostics and source mappings |

## 24. Design Principles for Generated Output Validation

When building a DSL compiler, apply these principles:

1. **Define the output contract first.** Specify target version, runtime, schema, and supported limits.
2. **Validate from cheap to expensive.** Start with files, syntax, and schemas before compilation and execution.
3. **Use real target tooling.** Parse, compile, link, or load with exact deployment versions and settings.
4. **Verify semantics.** Compare interpreter and generated outputs on representative test suites.
5. **Test types and edge cases.** Cover nulls, precision, overflow, units, and evaluation order.
6. **Verify security.** Parameterize data, encode by context, and restrict trial execution privileges.
7. **Validate source maps.** Ensure output errors trace back to the DSL.
8. **Validate multi-file outputs as one artifact.** Check manifests, dependencies, and metadata consistency.
9. **Ensure determinism.** Test repeated generation and key caches on all dependencies.
10. **Classify diagnostics.** Distinguish source, lowering, backend, target, and environment errors.
11. **Preserve validated artifacts.** Package or deploy exact verified outputs with hashes and validation records.
12. **Automate in CI.** Make mandatory checks gating conditions for merges or releases.

## 25. Conclusion

Generated output validation confirms that a code generator's product satisfies the target contract and preserves DSL meaning. It encompasses structural checks, parsing, schemas, compilation, linking, runtime checks, semantics, security, source maps, determinism, and artifact integrity.

No single check suffices to verify every dimension. Successful parsing shows only valid syntax; successful compilation shows only target compiler acceptance; behavioral tests alone provide evidence that output implements DSL semantics across tested cases.

An effective validation pipeline starts with an output contract, uses exact target toolchains, combines structural and semantic tests, enforces security boundaries, and preserves source mappings for error traceability. When automated and bound to concrete artifacts, code generation becomes far more trustworthy and maintainable as the DSL or targets evolve.
