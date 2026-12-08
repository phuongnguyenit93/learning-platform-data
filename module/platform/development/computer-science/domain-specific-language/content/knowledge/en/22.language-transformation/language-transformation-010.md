# Backward Compatibility

## 1. What Is Backward Compatibility?

Backward compatibility is the ability of a newer version to continue supporting programs, data, interfaces, or artifacts created with an older version under a published contract. As a DSL evolves, users often accumulate many rule files, configurations, schemas, and generated code running across diverse environments. If every language upgrade forces them to rewrite all legacy content, maintenance costs and deployment risks rise sharply.

For example, version 1 of a DSL allows:

~~~text
rule large-order {
    when order.total > 1000000
    then requireReview(order.id)
}
~~~

In version 2, the development team wants to rename the function to `requireManualReview`. A backward-compatible system can continue recognizing the old name for a transition period:

~~~text
rule large-order {
    when order.total > 1000000
    then requireReview(order.id)
}
~~~

or provide a compatibility alias so legacy programs keep running:

~~~text
function requireReview(orderId) {
    return requireManualReview(orderId);
}
~~~

Backward compatibility does not mean a product can never change. It means changes are managed under an explicit policy: what must keep working, what is marked deprecated, which versions remain supported, and how users can migrate.

In a language transformation system, this concept spans far beyond DSL syntax. It can involve grammars, semantics, ASTs, IR, compilers, runtimes, extension APIs, schemas, bytecode, and generated source code.

## 2. Backward Compatibility vs. Forward Compatibility

Two concepts are frequently discussed together:

- **Backward compatibility:** a newer version can continue processing inputs or artifacts from an older version.
- **Forward compatibility:** an older component can handle data or inputs produced by a newer version at a defined level.

For example, a version 2 DSL compiler reading a file written for version 1 is backward compatibility. Conversely, a version 1 tool reading a version 2 file without failing—perhaps ignoring extension fields per rules—is a form of forward compatibility.

| Scenario | Producer version | Consumer version | Compatibility kind |
|---|---|---|---|
| New compiler reads old DSL | DSL v1 | Compiler v2 | Backward |
| New runtime executes old bytecode | Bytecode v1 | Runtime v2 | Backward |
| Old tool ignores newly added field | Data v2 | Tool v1 | Forward, if schema permits |
| Old compiler reads unknown new syntax | DSL v2 | Compiler v1 | Usually incompatible without extension rules |

Never assume forward compatibility is supported merely because a parser skips unknown tokens. Skipping unrecognized syntax can cause programs to be misinterpreted partially and produce wrong behavior. Specify precisely which elements may be safely ignored.

## 3. Compatibility Layers in a DSL Ecosystem

A DSL system can carry multiple contracts. Compatibility must be evaluated per layer:

| Layer | What must stay stable | Example breaking change |
|---|---|---|
| Source compatibility | Legacy DSL code still parses or compiles | Removing a keyword or changing required syntax |
| Semantic compatibility | Same program and inputs still yield equivalent meaning | Changing threshold calculation or evaluation order |
| API compatibility | Extensions or host integrations still compile/call old APIs | Removing a method in the compiler SDK |
| Binary compatibility | Existing bytecode or built artifacts still link/run | Changing instructions or ABI without adapters |
| Data/schema compatibility | Legacy config files and stored data still load | Renaming a field without alias support |
| Generated-code compatibility | Previously generated code still builds or runs in supported environments | Changing runtime signatures that generated source depends on |
| Operational compatibility | Legacy deployment and operational workflows keep working | Changing cache formats or service protocols |

A change may be compatible at one layer while breaking another. For instance, a new compiler may still parse legacy DSL yet emit code with a different execution order. Source compatibility holds, whereas semantic compatibility breaks.

Therefore, stating "this release is backward compatible" must specify scope: compatible with source, API, bytecode, schemas, or all artifacts across a specific version range.

## 4. Identifying the Contract to Protect

Compatibility cannot be maintained if the team does not know what users depend on. Before modifying a DSL, define the public contract:

- Public syntax and supported keywords.
- Data types, operators, and type inference rules.
- Expression meanings, default values, and execution order.
- Function names, signatures, overloads, and extension points.
- File formats, schemas, and import rules.
- AST, IR, or bytecode if persisted or exchanged externally.
- Compiler, interpreter, and runtime APIs.
- Error codes, diagnostics, and report formats consumed by external tooling.

An internal detail becomes part of the contract only when users are permitted to depend on it or documentation commits to supporting it. Conversely, if the AST is strictly private inside the compiler and never serialized, the team can evolve it more freely.

Classify components into:

1. **Public stable:** guaranteed compatible under versioning policy.
2. **Public experimental:** subject to change with clear warnings and limited support.
3. **Internal:** no stability guarantees; external applications should not depend on it.

API docs and package boundaries must reflect these classifications. Avoid accidentally exposing an internal class publicly and then being forced to maintain it long-term because users started relying on it.

## 5. Backward Compatibility of DSL Syntax

Grammar is one of the most visible compatibility surfaces. A new compiler often needs to keep accepting valid programs written under older grammars.

For example, DSL v1 uses:

~~~text
when order.total > 1000000
~~~

DSL v2 introduces clearer expression syntax:

~~~text
when order.total exceeds money(1000000, VND)
~~~

Both forms can be kept during transition and mapped to the same AST:

~~~text
ComparisonExpression
  operator: GREATER_THAN
  left: order.total
  right: money(1000000, VND)
~~~

This keeps semantic analysis and code generation unaware of whether an expression came from legacy or new syntax.

### 5.1. Adding Syntax Is Usually Easier Than Removing Syntax

Adding a new keyword or expression form generally disrupts fewer existing programs than removing or altering old syntax. Even adding keywords, however, can collide if users were previously allowed to name identifiers identically.

For instance, if v2 adds a `match` keyword while v1 allowed variables named `match`, legacy code:

~~~text
let match = "approved";
~~~

may be parsed differently by the new parser. Handling options include:

- Using soft/contextual keywords valid only in specific syntactic positions.
- Continuing to allow `match` as an identifier in legacy contexts.
- Requiring opt-in to the new language version to enable the keyword.
- Providing escape syntax for identifiers colliding with keywords.

### 5.2. Never Silently Change Semantics

More dangerous than changing grammar is keeping old syntax while altering meaning. For example, v1 evaluates `and` with short-circuiting, whereas v2 evaluates both sides. Programs still parse, yet trigger different side effects or null errors.

Semantic changes must be treated as breaking changes whenever they affect observable results. If needed, provide versioned language modes or explicit migrations.

## 6. Language Versions and Grammar Selection

One way to control compatibility is tagging programs with a language version:

~~~text
languageVersion = "1";

rule discount {
    when order.total > 1000000
    then applyDiscount(order, 10)
}
~~~

A new compiler can support multiple language versions:

~~~text
Compiler v3
  ├── Parser for DSL v1
  ├── Parser for DSL v2
  └── Parser for DSL v3
~~~

Versions can be selected via:

- File headers in the DSL file.
- Project manifests.
- Build configuration.
- Metadata attached to compiled artifacts.

Do not automatically apply the newest grammar to every legacy file if semantics changed. Explicit versions tell the compiler how to parse and interpret the program.

### 6.1. Default Version

If a file omits a version, the compiler needs a policy:

- Default to the oldest supported version.
- Default from project configuration.
- Default to the current version while emitting a warning.
- Require explicit version declarations in new projects.

Each option involves trade-offs. Project-wide defaults aid synchronized upgrades; mandatory explicit versions aid reproducibility at the cost of extra config. Avoid letting the exact same file change meaning simply because it ran on a compiler with a different default version.

## 7. AST and IR Compatibility

ASTs (Abstract Syntax Trees) and IRs (Intermediate Representations) are typically internal structures bridging the parser, semantic analysis, and code generator. When they exist purely in memory during a single compilation, they can evolve flexibly. Once serialized, cached long-term, exposed to plugins, or exchanged across processes, they become versioned formats requiring compatibility policies.

Example AST v1 representing a comparison:

~~~text
BinaryExpression
  operator: ">"
  left: MemberAccess(order, total)
  right: NumberLiteral(1000000)
~~~

AST v2 may normalize to:

~~~text
ComparisonExpression
  kind: GREATER_THAN
  operands:
    - MemberAccess(order, total)
    - MoneyLiteral(1000000, VND)
~~~

If AST v1 is persisted on disk, compiler v2 needs one of these strategies:

1. Continue reading the v1 format.
2. Migrate AST v1 to the new internal model.
3. Require regenerating caches from DSL sources.
4. Reject stale caches clearly and fall back to re-parsing.

Caches can generally be purged and rebuilt, so they do not necessarily require long-term compatibility. Distinguish ephemeral internal caches from user-saved or exchanged artifacts.

## 8. Bytecode and Runtime Compatibility

If a DSL compiles to custom bytecode, the instruction set is a contract between the compiler and the virtual machine.

Example bytecode v1:

~~~text
LOAD_FIELD order.total
PUSH_NUMBER 1000000
GREATER_THAN
CALL requireReview 1
~~~

Runtime v2 wants to replace `GREATER_THAN` with `COMPARE_GT`. Options include:

- Keeping the old instruction as an alias.
- Adding a bytecode v1-to-v2 conversion step.
- Using a bytecode version header to pick the right decoder.
- Supporting a published window of older bytecode versions.

Bytecode artifacts should embed metadata:

~~~text
artifactVersion: 2
languageVersion: 1
compilerVersion: 3.4
runtimeAbi: 2
~~~

These versions serve distinct purposes. `languageVersion` describes DSL syntax/semantics; `artifactVersion` describes the file or bytecode container format; `runtimeAbi` describes the calling contract between artifact and runtime.

Do not collapse all layers into a single version number when layers evolve independently.

## 9. API and Extension Point Compatibility

A DSL often lets host applications register functions, custom types, plugins, or providers. When extension APIs change, existing extensions may fail to compile or run.

Example interface v1:

~~~java
public interface DslFunction {
    String name();
    Value invoke(List<Value> arguments);
}
~~~

V2 needs to pass an execution context:

~~~java
public interface DslFunctionV2 {
    String name();
    Value invoke(List<Value> arguments, EvaluationContext context);
}
~~~

Transition can be supported via an adapter:

~~~java
public final class LegacyFunctionAdapter implements DslFunctionV2 {
    private final LegacyDslFunction delegate;

    public LegacyFunctionAdapter(LegacyDslFunction delegate) {
        this.delegate = delegate;
    }

    @Override
    public String name() {
        return delegate.name();
    }

    @Override
    public Value invoke(
            List<Value> arguments,
            EvaluationContext context) {
        return delegate.invoke(arguments);
    }
}
~~~

Adapters let legacy extensions keep working during migration. However, if the new API supplies capabilities or data needed for correctness, an adapter should not synthesize a dangerous dummy default. Clearly surface which parts of the new API cannot be satisfied through the adapter.

### 9.1. Adding Methods to Interfaces

In Java, adding an abstract method to a public interface breaks compilation of user implementations. Default methods sometimes preserve source and binary compatibility:

~~~java
public interface Rule {
    String name();

    default boolean enabled() {
        return true;
    }
}
~~~

Default methods are safe only when the default behavior makes sense for every legacy implementation. Watch for method collisions with other interfaces and unintended side effects.

### 9.2. Keep Adapters and Facades Small

When changing APIs, place compatibility shims at the boundary:

- Facades preserving old API names.
- Adapters translating old types to new types.
- Deprecated wrappers forwarding calls to current implementations.
- Registries supporting multiple extension versions during transition.

Avoid letting legacy and new logic diverge into two separate long-term implementations when a shared implementation behind a thin adapter suffices.

## 10. Schema and Configuration Data Compatibility

Configuration DSLs typically read or write structured formats like YAML, JSON, XML, HCL, or custom formats. When schemas evolve, old files may stop validating.

Example v1:

~~~yaml
retryCount: 3
timeout: 30
~~~

V2 renames fields:

~~~yaml
maxAttempts: 3
timeoutSeconds: 30
~~~

To read legacy configs, loaders can accept aliases:

~~~yaml
retryCount: 3
~~~

mapped onto the internal `maxAttempts` field. If both `retryCount` and `maxAttempts` appear together, define an explicit rule: raise a conflict error, prefer the new field, or allow only when values match.

Common schema changes:

- Adding optional fields.
- Adding required fields.
- Renaming fields.
- Changing data types.
- Changing default values.
- Turning a single field into a list.
- Changing enum or state representations.

Adding optional fields is usually less disruptive than adding required fields. Changing types or defaults can alter behavior even when old files still parse.

## 11. Compatibility of Generated Source Code

Code generators emit source code targeting specific APIs and runtimes. If the runtime changes, code generated by an older compiler may fail to compile.

For example, generated v1 code calls:

~~~java
RuntimeRules.evaluate(ruleId, context);
~~~

Runtime v2 changes the API:

~~~java
RuleEngine.execute(ruleId, context, executionOptions);
~~~

Ways to preserve compatibility:

- Keep the old method as a deprecated wrapper.
- Generate code targeting a specified runtime target version.
- Provide an adapter package for legacy generated source.
- Ship a migration tool to update generated source.
- Record runtime ABI version in artifact metadata.

Code generators should decouple language target from runtime target. One DSL source version can emit code for multiple runtime API versions if the generator supports corresponding backends.

### 11.1. Is Generated Source a Public Contract?

If users save, edit, review, or integrate generated source with custom code, it effectively becomes a public artifact. Consider:

- Generated class names and signatures.
- Packages and imports.
- Implemented interfaces and annotations.
- How runtime dependencies are initialized.
- How source maps and comments are formatted.

If generated source is purely an ephemeral build artifact regenerated from DSL, it can change more freely as long as the build contract holds.

## 12. Compatible vs. Breaking Changes

Changes can be classified by impact:

| Change kind | Example | Typical assessment |
|---|---|---|
| Adding non-conflicting syntax | Adding a new operator where old identifiers are unaffected | Usually compatible |
| Adding new APIs | Adding a function or unambiguous overload | Usually compatible |
| Adding optional fields | Adding `description` to a schema | Usually compatible if readers ignore or default it |
| Renaming APIs | Removing old name and keeping only new name | Breaking |
| Removing old syntax | Dropping a declaration form in active use | Breaking |
| Changing defaults | Default timeout changed from 30s to 5s | Potentially behavior-breaking |
| Changing evaluation order | Replacing short-circuiting with eager evaluation | Semantically breaking |
| Changing return types | API returns `Money` instead of `Decimal` | Potentially source- and binary-breaking |
| Changing bytecode format | Changing instruction encoding | Breaking without legacy decoders |

Assess impact against the real contract, not merely whether code compiles. A change causing zero compile errors can still alter runtime execution.

## 13. Versioning and Semantic Versioning

Semantic Versioning (SemVer) uses `MAJOR.MINOR.PATCH`:

- **MAJOR:** incompatible changes to published contracts.
- **MINOR:** backward-compatible feature additions.
- **PATCH:** backward-compatible bug fixes.

For example:

~~~text
2.4.1
| | |
| | +-- PATCH: bug fixes
| +---- MINOR: feature additions
+------ MAJOR: incompatible changes
~~~

For DSLs, explicitly define SemVer scope across:

- Compiler/runtime version.
- Language specification version.
- Grammar or schema version.
- Bytecode/artifact version.
- Extension API version.

These components need not increment in lockstep. Compiler v4 might support language versions 1, 2, and 3; runtime ABI v2 might run bytecode artifact versions 1 and 2.

Do not label a release "minor" if it alters public behavior users rely on, even if API signatures stayed identical.

## 14. Deprecation: Warning Before Removal

Deprecation announces that an API or syntax is no longer recommended and is scheduled for removal.

A deprecation workflow may include:

1. Introduce the replacement approach.
2. Mark the legacy approach as deprecated.
3. Explain why and provide migration examples.
4. Emit warnings when users continue using legacy syntax.
5. Track usage if appropriate, permitted telemetry exists.
6. Maintain support for the announced window.
7. Remove only in a major release or scheduled compatibility milestone.

For example:

~~~text
@deprecated(
    since = "2.2",
    replacement = "requireManualReview"
)
function requireReview(orderId) {
    return requireManualReview(orderId);
}
~~~

A good warning names the legacy element, deprecation start version, replacement, and planned removal milestone if determined.

Never deprecate an API without providing a replacement or support plan. Perpetual deprecations with no roadmap leave users unsure how to act.

## 15. Migration and Converting Legacy Programs

When a legacy feature cannot be maintained indefinitely, migrations help users upgrade.

Approaches:

- Manual upgrade guides.
- Automated syntax migration tools.
- Runtime adapters.
- Schema migrations.
- Bytecode or artifact converters.
- AST-based codemods.

For example, renaming `requireReview` to `requireManualReview`. A codemod can:

1. Parse DSL source into an AST.
2. Locate `FunctionCall` nodes named `requireReview`.
3. Update the function name in the node.
4. Preserve arguments, comments, and source metadata.
5. Pretty-print DSL via the formatter.
6. Output a diff for user review.

AST-based edits are far safer than global string replacement because they modify only exact syntactic positions. Plain text replacement can accidentally alter comments, string literals, or prefix-matching names.

### 15.1. Migrations Must Be Safely Repeatable

Migrations should be idempotent—re-running makes no further edits once applied. Check version markers or verify the source already uses the new form.

For critical data, migrations need:

- Backups or snapshots beforehand.
- Dry-run mode previewing changes.
- Reports on cases that cannot convert automatically.
- Per-file execution logs.
- Rollback or recovery strategies.

Never automatically rewrite ambiguous cases without user confirmation.

## 16. Testing Backward Compatibility

Compatibility testing must use real artifacts from older versions, not merely recreated tests using new APIs.

### 16.1. Golden Corpus

Maintain a corpus of valid DSL programs from prior releases. On every compiler upgrade, run the new parser and semantic checker over the corpus.

### 16.2. Semantic Regression Testing

Run identical inputs and compare observable outputs between old and new runtimes. For programs with side effects, use test doubles or sandboxes to record actions instead of hitting live systems.

### 16.3. API Compatibility Testing

Use public API checkers or compile sample extensions built against older SDKs to catch signature, class, or interface breaks.

### 16.4. Binary and Artifact Compatibility

Store bytecode or generated artifacts from older compilers and execute them on newer runtimes across the supported compatibility matrix.

### 16.5. Schema Compatibility

Test new readers against legacy config files, manifests, and schemas—covering missing fields, extra fields, defaults, and aliases.

### 16.6. Migration Testing

Run migrations on legacy fixtures, verify expected outputs, and run a second pass to verify idempotence. For source-rewriting tools, verify comments, whitespace, and source mappings are retained as required.

## 17. Compatibility Matrices

When multiple compiler, runtime, and artifact versions exist, document supported combinations explicitly. For example:

| Compiler | Language version | Artifact version | Supported runtime |
|---|---|---|---|
| Compiler 3.x | DSL 1, 2 | 1, 2 | Runtime 2.x |
| Compiler 4.x | DSL 1, 2, 3 | 2, 3 | Runtime 3.x |
| Compiler 5.x | DSL 2, 3, 4 | 3, 4 | Runtime 4.x |

This table is illustrative. Real projects must specify support timelines and exact combinations. Never force users into trial-and-error across version pairs to discover compatibility.

Matrices should cover:

- Compiler and language versions.
- Runtime and bytecode versions.
- Generated source and runtime APIs.
- Extension SDK and plugin versions.
- Schemas and configuration data.
- Formatter or code generator versions if outputs are persisted artifacts.

## 18. Documentation and Communicating Changes

Every release should publish release notes distinguishing:

- New features.
- Non-breaking improvements.
- Bug fixes that may affect programs previously relying on buggy behavior.
- Deprecated APIs/syntax.
- Breaking changes.
- Migration instructions.
- Older versions still supported.

For semantic changes, show before-and-after examples explaining differing results. For API changes, supply replacement snippets. For schema changes, supply updated sample files and migration tools where possible.

Compatibility documentation must live where users find it before upgrading, not solely in internal post-release notes.

## 19. Common Design Mistakes

### Changing Semantics Under a PATCH Bump

Old programs still compile, yet produce different outputs. That can be a breaking change and must be judged against public behavior.

### Adding Keywords That Break Old Identifiers

An identifier valid in an earlier version suddenly becomes a keyword. Manage this using soft keywords, language versions, or escaped identifiers.

### Removing APIs Without a Transition Window

Extensions and integrated apps break mid-build. Provide wrappers, adapters, and deprecation windows.

### Failing to Version Artifacts

The runtime cannot tell which instruction set produced the bytecode. Embed version metadata in artifacts and document supported runtime versions.

### Treating Caches as Durable Data

Legacy AST or IR caches may not fit a newer compiler. Distinguish regenerable caches from committed, supported artifacts.

### Migrating via String Replacement

Global find-and-replace corrupts comments or string literals. Use parsers, ASTs, and source spans for structural migrations.

### Lacking a Legacy Program Corpus

Testing only fresh examples misses real-world regressions. Maintain a golden corpus spanning supported versions.

### Unscoped Compatibility Claims

Saying "backward compatible" without clarifying source, runtime, schema, or API scope breeds confusion. Publish concrete matrices and compatibility layers.

## 20. Process for Managing a Potentially Breaking Change

When changing a DSL or runtime, apply this workflow:

1. **Identify affected contracts.** Grammar, semantics, API, schema, bytecode, or generated code?
2. **Find dependent users and artifacts.** Check extensions, stored programs, caches, and active runtimes.
3. **Classify change severity.** Compatible, deprecated, or breaking?
4. **Choose a transition strategy.** Aliases, adapters, versioned parsers, dual readers, or migration tools.
5. **Define language/artifact versions.** Ensure compiler and runtime know how to interpret inputs.
6. **Write tests from legacy versions.** Use real sources, binaries, schemas, or representative fixtures.
7. **Publish release notes and migration guides.** State scope, timelines, and required user actions.
8. **Monitor the deprecation window.** Emit clear warnings and maintain support per commitments.
9. **Remove at the announced milestone.** Delete only when version and policy allow.
10. **Retain regression tests.** Add past breaking-change cases to the long-term corpus.

## 21. End-to-End Example: Upgrading a DSL from v1 to v2

Suppose DSL v1 has:

~~~text
languageVersion = "1";

rule approval {
    when order.total > 1000000
    then requireReview(order.id)
}
~~~

DSL v2 wants to:

- Use unit-aware `Money` literals.
- Rename `requireReview`.
- Standardize condition syntax.

A v2 program:

~~~text
languageVersion = "2";

rule approval {
    when order.total exceeds money(1000000, VND)
    then requireManualReview(order.id)
}
~~~

Compiler v2 can process v1 sources via parser v1 and lower ASTs into a shared IR:

~~~mermaid
flowchart TD
    A["DSL v1 source"] --> B["Parser v1"]
    C["DSL v2 source"] --> D["Parser v2"]
    B --> E["Versioned AST"]
    D --> E
    E --> F["Common IR"]
    F --> G["Semantic analysis"]
    G --> H["Code generation"]
~~~

During semantic analysis, the compiler can map `requireReview` to the current implementation of `requireManualReview` while emitting warnings for deprecated syntax and names.

Users can run a migration tool to:

1. Update `languageVersion = 2`.
2. Rewrite comparison expressions to the new syntax.
3. Rename the function call in the AST.
4. Preserve comments and source locations.
5. Re-print the file using the DSL formatter.
6. Re-parse and run behavioral tests.

During the transition window, the compiler can support both v1 and v2. After the announced support milestone, the next major release can remove v1 once migrations have had sufficient tooling and adoption time.

## 22. Conclusion

Backward compatibility allows programs, data, and extensions built under older versions to keep operating as a DSL ecosystem evolves. It spans multiple layers: source, semantics, API, binary, schema, generated code, and operations. Keeping legacy code compiling is insufficient if results or side effects shift outside the contract.

An effective strategy defines public contracts, versions languages and artifacts, manages deprecations, supplies adapters or migration tools, and tests against legacy corpora. Syntax and API changes need transition windows; semantic changes demand extra care because they can break behavior even while sources remain syntactically valid.

As a DSL evolves, communicate clearly which versions read which sources or artifacts, what remains supported, and what users must do when upgrading. Intentionally managed backward compatibility lets a language evolve without forcing every application to rewrite at once.
