# Version Migration

During the evolution of a Domain-Specific Language (DSL), syntax, data models, types, rules, and program interpretation can change. A new version may rename properties, alter declaration structures, add data types, deprecate old syntax, or adjust the meaning of a rule. When that happens, DSL programs written for an earlier version must be processed so they continue working with the new toolchain.

**Version migration (or version conversion)** is the process of transforming a DSL program, model, or data from one language or schema version to another. The goal is typically to bring legacy content to the new form while preserving business meaning, or to alter meaning only through explicit, documented decisions.

For example, version 1 of a DSL might use a `timeout` property, whereas version 2 splits it into `connect_timeout` and `response_timeout`. A legacy program containing only `timeout = 30s` cannot be mechanically renamed if the two new values carry different semantics. The migration tool needs a mapping rule: it might assign 30 seconds to both, or prompt the user to choose an appropriate policy.

Version migration is more than string replacement in files. It can involve grammars, ASTs, metamodels, types, constraints, libraries, runtimes, stored data, and generated artifacts. Therefore, a sound migration process must detect the source version, identify the target version, apply controlled transformations, clearly report cases that cannot be decided automatically, and verify the post-conversion output.

## 1. What Is Version Migration?

A DSL has a lifecycle. An initial version may support only a basic set of concepts; later versions expand the model, improve expressiveness, or fix design flaws. When structure changes, content written under an older version must be read and converted according to corresponding rules.

Example DSL version 1:

```text
languageVersion = "1.0"

service DonHang {
    timeout = 30s
    retry = 3
}
```

Suppose version 2 standardizes property names and splits `timeout`:

```text
languageVersion = "2.0"

service DonHang {
    connect_timeout = 30s
    response_timeout = 30s
    retry_count = 3
}
```

Migrating from 1.0 to 2.0 requires at least two transformations: renaming `retry` to `retry_count` and mapping `timeout` to two new properties. The second transformation requires a semantic rule, not just a rename operation.

### 1.1. Targets of Migration

Depending on DSL architecture, migration targets may include:

- **Source text:** DSL files directly edited by users.
- **AST or CST:** parsed syntax trees, with or without trivia.
- **Metamodel/domain model:** models of classes, properties, relationships, and constraints.
- **Instance data:** records or objects created under a DSL schema.
- **Runtime configuration:** parameters controlling how an interpreter or engine runs.
- **Generated artifacts:** source code, schemas, manifests, or configs produced from the DSL.

These artifacts are related but not identical. Migrating source files does not automatically update data stored in a database; updating a metamodel does not automatically fix already generated API clients.

### 1.2. Source Version and Target Version

Migration always has a source version and a target version. The tool needs both to select the right sequence of transformations.

For example:

```text
sourceVersion = 1.4
targetVersion = 2.1
```

If only one version is known without identifying the source, the toolchain may parse the program with the wrong grammar or apply an inappropriate migration.

### 1.3. Migration Differs from Compilation

Compilation normally translates a program from a DSL into another target language or representation for execution. Migration translates programs between versions of the same DSL or schema. Both processes may share ASTs and transformation frameworks, but their goals differ.

### 1.4. Migration Differs from Runtime Upgrades

A runtime upgrade changes the interpreter, engine, or execution library. A new runtime might still read legacy DSL files, or it might require files to be migrated beforehand. Compatibility between source formats and runtimes must be specified separately.

## 2. Why Do DSLs Need Version Management?

A DSL used in a long-lived project often evolves to meet new requirements. Without a versioning and migration strategy, every small change could force users to manually rewrite many files.

### 2.1. Improving Language Design

Initial property names, block structures, or declaration styles may prove confusing. New versions can make syntax more consistent, eliminate redundant constructs, or replace hard-to-extend representations.

### 2.2. Expanding Domain Capabilities

A logistics DSL may add vehicle types, delivery zones, or fee calculations. An infrastructure DSL may add resource kinds or security policies. New models must integrate without breaking existing configurations.

### 2.3. Fixing Semantic Bugs

A new version may fix a previously misinterpreted rule—such as changing how a timeout is calculated or adjusting rule priority order. This is a sensitive change because identical text may produce different behavior.

### 2.4. Standardizing Types and Models

A DSL may shift from generic strings to explicit domain types, such as `String` to `OrderId`, or split `Number` into `Money`, `Duration`, and `Percentage`. Migration brings legacy data into conformance with the new type model.

### 2.5. Ecosystem Compatibility

Generators, IDEs, plugins, schemas, APIs, and runtimes can evolve independently. Versioning lets components determine whether they are compatible or require adapters or migrations.

### 2.6. Reducing Upgrade Costs

With automated migration, users can transform hundreds of files under uniform rules, review a report, and address edge cases. This cuts repetitive work and keeps output consistent.

## 3. Distinguishing Types of Versions

A DSL system can involve several types of versions simultaneously. Do not overload a single `version` field for everything when components have independent lifecycles.

| Version type | Description | Example |
|---|---|---|
| Language version | DSL syntax and semantics version | DSL 2.0 |
| Schema/metamodel version | Data structure or metamodel version | Model schema 4 |
| Runtime version | Interpreter or execution engine version | Runtime 3.2 |
| Generator version | Code generator and template version | Generator 5.1 |
| Target version | Output language or platform version | Java 21, SQL dialect |
| Data version | Stored instance data version | Record schema 7 |
| Plugin/API version | Integration contract version | Plugin API 2 |

For example, a file might use DSL language version 2.0, metamodel version 3, be processed by runtime 4.1, and generate Java 21 code. Each version answers a different question.

### 3.1. Language Version

The language version dictates the grammar, keywords, types, and semantic rules that the parser and semantic analyzer must apply.

### 3.2. Metamodel Version

The metamodel version governs model structure: classes, properties, relationships, multiplicities, types, and constraints. It can change even when textual syntax barely changes.

### 3.3. Runtime Version

The runtime version governs execution capabilities, APIs, libraries, and engine behavior. A new runtime may support multiple language versions or only a specific subset.

### 3.4. Generator and Target Versions

A generator may change templates or type mappings without altering the DSL. The target version determines which output constructs are allowed—for example, Java 17 and Java 21 support different language features.

### 3.5. Compatibility Matrix

For multi-component products, publish a compatibility matrix. For example, runtime 4.x may read language 1.5 through 2.2; generator 5.x may accept metamodel 3.x. Matrices prevent assuming the latest component always reads every legacy format.

## 4. Versioning Conventions

Versions need consistent formatting and meaning so the toolchain can gauge the magnitude of changes.

### 4.1. Semantic Versioning

A common convention is `MAJOR.MINOR.PATCH`:

- **MAJOR:** Incompatible changes that may require migration or program edits.
- **MINOR:** Feature additions compatible within the published contract.
- **PATCH:** Bug fixes or improvements not intended to break compatibility contracts.

For example, `2.4.1` has major 2, minor 4, and patch 1. Original SemVer rules apply to APIs or products; when applied to a DSL, the team must clearly define what constitutes a breaking language change.

### 4.2. DSL File Version

Files can declare their version explicitly:

```text
language "shipping-policy" version "2.0"

policy giao_hang {
    ...
}
```

Or use header metadata:

```yaml
language: shipping-policy
languageVersion: 2.0
```

These are illustrative forms. Pick a single canonical representation or define explicit precedence if the project supports both metadata and in-body declarations.

### 4.3. Version Ranges

A project may specify a version range:

```text
requires language >= 2.0, < 3.0
```

Version ranges help when an application supports multiple minor releases while remaining incompatible with the next major release.

### 4.4. Pre-Release Versions

Tags like `2.0.0-alpha.1`, `2.0.0-beta.2`, or `2.0.0-rc.1` represent experimental releases. Production files should not depend on experimental syntax if runtime and migration stability are not yet guaranteed.

## 5. Backward Compatibility and Forward Compatibility

Compatibility is critical when designing version changes.

### 5.1. Backward Compatibility

Backward compatibility generally means a newer version of a tool can still read or process content created under an older version. For instance, runtime 2.x still accepts DSL 1.x files.

Backward compatibility can be achieved via multi-version parsers, adapters, or implicit migrations. Distinguish "readable" from "identical behavior": a parser may accept an old file while new semantics still alter its output.

### 5.2. Forward Compatibility

Forward compatibility generally means an older tool can safely ignore or process some content created by a newer version. This is hard to guarantee if the new version introduces syntax or meaning unknown to the old tool.

Formats with extension points or non-intrusive metadata support forward compatibility better.

### 5.3. Source Compatibility

Source compatibility concerns whether old source programs are still accepted by the new compiler/parser. Renaming keywords or dropping productions can break source compatibility.

### 5.4. Binary/API Compatibility

If a DSL generates bytecode, classes, or APIs, source schema changes can affect binary compatibility or consumer contracts. This is an issue in generated artifacts, not just DSL files.

### 5.5. Semantic Compatibility

Two versions may parse the same text yet interpret it differently. For example, `timeout = 30s` previously applied to the entire request, whereas the new version applies it only to connection setup. This is a semantic change and must be treated as breaking if it alters observable behavior.

### 5.6. Data Compatibility

Instance data stored under an old schema may require conversion to fit a new schema. Compatibility of declaration files does not automatically guarantee compatibility of stored data.

## 6. Classifying Version Changes

Before writing a migration, classify changes to understand which transformations are needed.

| Change type | Example | Common handling approach |
|---|---|---|
| Rename | `retry` to `retry_count` | Rename node/property |
| Add optional field | Add optional `description` | Populate default or leave blank |
| Add required field | Add required `region` | Infer, prompt user, or report error |
| Remove field | Drop `legacy_mode` | Delete if obsolete, or migrate to replacement |
| Split field | `timeout` into two timeouts | Map via rule or require decision |
| Merge fields | `host` and `port` into `endpoint` | Combine values per new syntax |
| Change type | `String` to `Duration` | Parse and validate data |
| Change cardinality | Single endpoint to list of endpoints | Wrap single value into collection |
| Change semantics | Change rule precedence order | Analyze impact and require confirmation |
| Change grammar | Change delimiters or block syntax | Rewrite syntax or re-render source |

### 6.1. Syntax Changes

Syntax changes affect the lexer/parser. Migration typically parses old source using the corresponding grammar, then re-renders under the new grammar.

### 6.2. Model Changes

The metamodel may rename classes, properties, relationships, or multiplicities. If an intermediate model has a stable representation, migration can transform the model and apply the new serializer.

### 6.3. Type Changes

Converting `String` to `Date`, `Money`, or `Duration` requires parsing values and determining units. Never simply rename the type in text if underlying values could be invalid.

### 6.4. Semantic Changes

Semantic changes require impact analysis. A syntactic change may preserve meaning, whereas a tiny change to a property name might alter policy scope.

## 7. Version Migration Pipeline Architecture

A migration pipeline should separate version detection, source reading, transformation, and output writing.

```mermaid
flowchart TD
    A[DSL source / model] --> B[Detect source version]
    B --> C[Load source grammar / schema]
    C --> D[Parse and validate source]
    D --> E[Build normalized model]
    E --> F[Select migration path]
    F --> G[Apply ordered transformations]
    G --> H[Validate target model]
    H --> I[Render target version]
    I --> J[Validate target output]
    J --> K[Migration report]
    K --> L[Write or preview result]
```

### 7.1. Detecting the Source Version

The toolchain reads version markers, metadata, or project configuration. If no marker exists, apply an explicit rule: assume a documented default version, ask the user, or attempt unambiguous parser detection. Never silently guess when multiple grammars accept the same text.

### 7.2. Loading the Source Grammar or Schema

To interpret an old program accurately, the parser needs the grammar and semantics of the source version. Parsing an old file with the new grammar may fail or yield a different interpretation.

### 7.3. Validating the Source

Check whether the file is valid under the source version. If the source already has errors, migration may still handle some cases, though original errors must be preserved and distinguished from transformation errors.

### 7.4. Building an Intermediate Model

A versioned AST, normalized metamodel, or intermediate representation (IR) can be used. IR decouples version-specific grammars from transformations and target renderers.

### 7.5. Selecting a Migration Path

When multiple versions are supported, the tool needs a transformation chain from source to target—for example, `1.0 -> 1.1 -> 2.0 -> 2.2`. Each step declares its input, output, and applicability conditions.

### 7.6. Validating the Target

After transformation, validate the model against the target schema and rules. Completing the transformation algorithm does not guarantee the target model is valid.

### 7.7. Rendering and Writing Output

Output can be rendered as new text, displayed as a diff, or written to target files. Support preview and backup before overwriting sources.

## 8. Detecting and Declaring Versions in a DSL

Accurate version detection is the first step in choosing the right parser and migration.

### 8.1. Version Markers in Files

One approach places a marker at the top of the file:

```text
// DSL-Version: 1.3
policy giao_hang {
    ...
}
```

Markers need easily recognizable syntax before the full parser runs. They can reside in a header or external metadata.

### 8.2. Versions in a Project Manifest

A multi-file project can declare its version in a shared manifest:

```yaml
project: shipping-config
language: shipping-policy
languageVersion: 2.1
```

Child files inherit the project version unless the DSL allows overrides. If multiple sources declare a version, define precedence and report an error on conflict.

### 8.3. Versions by Namespace or Schema Identifier

XML/JSON models can use versioned namespaces or schema URIs. This helps when tooling determines the schema before reading content.

### 8.4. Missing Version Markers

For legacy files lacking a version marker, tools can:

- Use a documented default version for legacy files.
- Rely on project version or external metadata.
- Trial-parse with older grammars if unambiguous.
- Ask the user to specify the source version.

Detection results should be recorded in the migration report for auditability.

### 8.5. Invalid or Unsupported Versions

If a file declares a version newer than the toolchain supports, never silently parse it as the closest version. Report the requested version, the maximum supported version, and the option to upgrade the toolchain.

## 9. Direct vs. Multi-Step Migration Strategies

Two common ways exist to organize migrations.

### 9.1. Direct Migration

Each source version has a direct migration to the target version:

```text
1.0 -> 2.0
1.1 -> 2.0
1.2 -> 2.0
```

Pros: can be optimized specifically for each source. Cons: the number of migration paths grows quickly as versions accumulate.

### 9.2. Step-by-Step Migration

Migration is broken into small incremental steps:

```text
1.0 -> 1.1 -> 1.2 -> 2.0
```

Each step handles a single change or group of related changes. This reuses transformations and makes each stage easier to test.

### 9.3. Migration Graph

Versions can be modeled as nodes and transformations as directed edges. A migration planner searches for a valid path from source to target.

```mermaid
flowchart LR
    V10[1.0] --> V11[1.1]
    V10 --> V20[2.0]
    V11 --> V12[1.2]
    V12 --> V20
    V20 --> V21[2.1]
```

If multiple paths exist, choose according to policy: fewest steps, tested paths, or developer-recommended routes. Never choose arbitrarily, because migrations may not commute.

### 9.4. When to Use Direct Migration

Direct migration fits when few versions are supported or a major overhaul needs specialized conversion. Multi-step migration fits when many releases exist and steps can be reused.

### 9.5. Supporting All Paths Is Not Mandatory

A product may support direct upgrades only from a recent window of source versions. Very old versions may require upgrading through an intermediate tool or exporting to a neutral format first.

## 10. Syntax and AST Transformations

A robust approach parses legacy text into an AST, transforms nodes, and serializes under the new grammar.

### 10.1. Renaming Nodes or Properties

Example old AST:

```text
Service
  name: DonHang
  property:
    name: retry
    value: 3
```

New AST:

```text
Service
  name: DonHang
  property:
    name: retry_count
    value: 3
```

The transformation renames the property in the model rather than doing blind text search-and-replace in files.

### 10.2. Adding New Nodes

If the new version requires or introduces an optional property, migration can add a node with a default value:

```text
cache_enabled = false
```

Default values must come from the language contract or defined migration config, not arbitrary guesses.

### 10.3. Removing Old Nodes

If a property has been removed and holds no meaning, the transformation can delete the node. If it holds valuable user data, warn or preserve its content in metadata/extension fields before removal.

### 10.4. Splitting Nodes

A property can split into multiple new properties—for instance, `timeout` into `connect_timeout` and `response_timeout`. Without a unique derivation, migration generates values per published policy or requests manual decisions.

### 10.5. Merging Nodes

Two fields `host` and `port` can merge into `endpoint`. The transformation must handle formatting, defaults, and cases where one of the two is missing.

### 10.6. Preserving Comments and Formatting

Standard ASTs often drop comments, whitespace, and original layout. To retain these details, use a CST, token trivia, or source-preserving rewrites. Otherwise, the serializer can reformat the entire file under the new standard.

## 11. Metamodel and Domain Model Transformations

When model structure changes, migration can operate on the metamodel rather than raw text.

### 11.1. Renaming Classes or Properties

Suppose class `DeliveryOrder` is renamed to `ShipmentOrder`. The transformation must update definitions, references, associations, constraints, and related metadata.

### 11.2. Changing Property Types

A property `duration: String` may change to `duration: Duration`. Migration must parse strings like `"30s"`, check units, and convert to the new representation.

### 11.3. Changing Multiplicity

A single relation `customer: Customer` may change to `customers: List<Customer>`. Migration wraps the old reference in a single-element list, or assigns an empty list if the old property was absent.

### 11.4. Changing Inheritance and Composition

A model may pull common properties from several classes up into a superclass. Migration moves properties and updates access paths while preserving instance values.

### 11.5. Changing Constraints

Constraints may be renamed, split, or tightened. If new conditions are stricter, some legacy models may become invalid. Migration should report violating instances rather than altering data without a policy.

### 11.6. Keeping Stable Identifiers

Whenever possible, model elements should have stable IDs independent of display names. During renames, IDs preserve links to documentation, mappings, plugins, or external data.

## 12. Type and Value Conversions

Type changes are often the most error-prone source of data loss.

### 12.1. Converting Strings to Domain Types

For example:

```text
timeout = "30s"
```

is converted to:

```text
timeout = 30s
```

Migration must parse numbers and units, handle whitespace, abbreviations, and legacy formats. Unparseable values require diagnostics and preserving the original value in the report.

### 12.2. Converting Numbers to Typed Units

A field `retry_delay = 5000` might mean milliseconds in an older version. The new version requires `Duration`. The transformation needs the legacy unit from the specification—it cannot infer it from the number `5000` alone.

### 12.3. Converting Enums

Enums may rename values or split one value into multiple. A mapping table might look like:

| Old value | New value | Notes |
|---|---|---|
| `LOCAL` | `NOI_THANH` | Direct mapping per domain rule |
| `REMOTE` | `NGOAI_THANH` | Direct mapping per domain rule |
| `SPECIAL` | Undetermined | User must pick the new value |

### 12.4. Converting Currencies

If legacy data stores only a numeric amount without a currency code, migration needs the currency from configuration or user input. Never infer currency from the host machine's locale.

### 12.5. Rounding and Precision Loss

Converting `Decimal` to `Integer` or reducing decimal scale can lose information. Rounding policies must be published and reported; cases that cannot preserve exactness may require confirmation.

### 12.6. Date/Time and Timezones

If an older version stored timestamps without timezones, migration cannot always determine an absolute instant. Determine the source timezone from configuration or flag undetermined values for user review.

## 13. Semantic Changes and Preserving Behavior

A major goal of migration is often preserving observable behavior even when new syntax differs.

### 13.1. Behavioral Equivalence

Two programs are behaviorally equivalent if, given the same specified inputs and environment, they produce equivalent outputs or observable effects under the DSL contract.

Full equivalence cannot always be proven. Still, migration can preserve critical properties such as trigger conditions, priority order, timeouts, permissions, and calculation results.

### 13.2. Changing Defaults

If default values change across versions, legacy files that omit a property may behave differently on a new runtime. Migration can explicitly emit the old default value into the new file to preserve behavior.

For example, v1 defaults `retry = 3`, v2 defaults `retry_count = 5`. To preserve behavior, migration should emit `retry_count = 3` rather than omitting the property and letting v2 use default `5`.

### 13.3. Changing Priority Order

If rules are evaluated in declaration order in v1 but by explicit `priority` in v2, migration must translate declaration order into corresponding `priority` values. If two rules have unclear ordering or runtime-dependent order, flag the undetermined case.

### 13.4. Changing Units or Scope

A timeout previously measured in milliseconds but measured in seconds in the new version causes huge discrepancies if the raw number is kept. A property previously applied globally but now scoped per-service also alters behavior.

### 13.5. Migrations Intentionally Altering Behavior

Some migrations fix bugs or remove unsafe behaviors. In those cases, preserving all legacy behavior is impossible. Document intentional changes clearly, describe their impact, and offer options if needed.

## 14. Deprecation and Transition Periods

Not every change must remove old syntax immediately. **Deprecation** marks legacy syntax, properties, or APIs as no longer recommended and scheduled for future removal.

### 14.1. Marking as Deprecated

The compiler can accept old syntax while emitting warnings:

```text
retry = 3  // deprecated; use retry_count
```

Messages should name the replacement and planned removal version if decided.

### 14.2. Compatibility Timeline

A rollout roadmap might consist of:

1. Version A introduces the new syntax while still accepting the old syntax.
2. Version B emits warnings upon encountering the old syntax.
3. Version C ships a migration tool and requires conversion.
4. Version D removes the old syntax.

The exact schedule depends on risk tolerance and release policy.

### 14.3. Temporary Aliases

The parser can accept both old and new names temporarily, while the semantic model normalizes them to the same internal property. Emit warnings for the old name so users know to migrate.

### 14.4. Do Not Extend Aliases Indefinitely

Legacy aliases increase grammar, documentation, and testing complexity. Set a removal milestone or explicitly commit to long-term support.

### 14.5. Scoped Compatibility

A release may accept legacy syntax in legacy-versioned files while rejecting it in new files. This can be controlled via version markers or compatibility mode.

## 15. Writing Transformation Rules

Migration should be decomposed into small, named rules with explicit applicability conditions.

### 15.1. Structure of a Transformation

A transformation can specify:

- Rule ID or name.
- Source version and target version.
- Target node or construct.
- Preconditions.
- Transformation logic.
- Postconditions.
- Diagnostics or warnings.
- Whether it is reversible.

### 15.2. Example: Renaming a Property

Pseudocode:

```java
void migrateRetry(PropertyNode property) {
    if (property.name().equals("retry")) {
        property.setName("retry_count");
    }
}
```

This rule is simple if `retry` had only one meaning in the old version. If the same name appeared across multiple model kinds with different meanings, check node type and context before renaming.

### 15.3. Example: Converting a String to Duration

```java
Duration migrateDuration(String oldValue) {
    return parseLegacyDuration(oldValue);
}
```

`parseLegacyDuration` must clearly define supported formats like `"30s"`, `"500ms"`, or `"2m"`. If a value is invalid, migration must return a located error rather than picking an arbitrary default.

### 15.4. Preconditions and Postconditions

Preconditions may require that the old node has the expected type and has not yet been converted. Postconditions may verify that the old name no longer exists and the new property holds an equivalent value.

### 15.5. Conditional Transformations

A rule may apply only when the source version falls within a range or when metadata carries a specific flag. Conditions must be explicit so rules do not mistakenly apply to already migrated models.

## 16. Ordering and Composability of Transformations

Multiple transformations can apply to one model. Their order can affect the final result.

### 16.1. Dependencies Between Steps

For instance, before splitting `timeout` into two new properties, its string type must be normalized to `Duration`. Therefore, the duration-parsing transformation must run before the field-splitting transformation.

### 16.2. Non-Commutative Transformations

Two transformations `A` and `B` do not commute if `A(B(model))` differs from `B(A(model))`. In that case, the migration planner must enforce an ordering.

### 16.3. Dependency Graph

Step dependencies can be modeled as a directed acyclic graph (DAG). Topological sort yields a valid execution order. If a dependency cycle occurs, reconsider how transformations are split.

### 16.4. Preventing Unintended Re-Application

A rule should know whether a model has already been migrated—via version markers, metadata, or target node shapes. Re-running the same migration must not modify data a second time.

### 16.5. Merging Coupled Steps

If two transformations make sense only together, merge them into a single migration step to avoid invalid intermediate states.

## 17. Idempotence, Reversibility, and Data Safety

Migrations can be re-run due to process crashes, retries, or automated pipelines. Understand each transformation's properties.

### 17.1. Idempotence

A migration is idempotent when running it multiple times on already converted input causes no further changes after the first run. For instance, renaming `retry` to `retry_count` must skip nodes already carrying the new name.

Idempotence helps systems with retries, though not all transformations are naturally idempotent. Generating fresh IDs or incrementing values on every run requires deduplication guards.

### 17.2. Reversibility

A migration is reversible if an inverse conversion can restore original data. Renaming fields is typically reversible absent name collisions. Collapsing multiple values into one or rounding numbers loses data and cannot be fully reversed.

### 17.3. Backups and Snapshots

Before bulk migration, create backups or snapshots. When migrating instance data, prepare a recovery plan if part of the migration fails.

### 17.4. Transactional Migration

For a single file, write output to a temporary file and atomically replace. For multiple files or databases, use transactions or appropriate staging/commit mechanisms to avoid half-old, half-new states.

### 17.5. Lossy Migrations

If conversion discards data, explicitly report which fields were lost and why. Old values can be saved in extension metadata or a migration log if traceability is needed.

### 17.6. Do Not Delete Sources Before Validating Targets

Keep originals until output parses and validates cleanly. For large data migrations, maintain checkpoints and rollback procedures.

## 18. Multi-File Migration and Dependencies

A DSL project may consist of multiple mutually referencing files. Migrating a single file in isolation can break cross-file links.

### 18.1. Project-Level Migration

Project migration must load the full manifest and dependency graph, then transform modules in an appropriate order.

### 18.2. Cross-File Symbol Renaming

When renaming a class or property, update its definition and every reference. Global text search-and-replace may mistakenly alter comments or string literals; symbol-aware refactoring based on name resolution is safer.

### 18.3. Dependency Order

If module B depends on module A, A's schema may need to migrate first to validate B. However, file writes should happen only after the entire project passes validation.

### 18.4. Circular Dependencies

Projects with circular dependencies must be handled by strongly connected components or a migration model permitting simultaneous updates. Do not assume a strict linear order always exists.

### 18.5. Cross-File References

After migration, verify all references resolve to target elements. Individual files may parse cleanly while the project remains broken due to stale cross-file references.

## 19. Data and Schema Migration

When a DSL describes stored data, version migration may need to update both schemas and existing data.

### 19.1. Schema Migration

Schema migration alters table, collection, or object-store structures: adding columns, changing types, splitting tables, merging fields, or updating constraints.

### 19.2. Data Migration

Data migration converts existing values to the new schema. For example, column `timeout_ms` might become `timeout_duration` with an interval type.

### 19.3. Expand-and-Contract

A common strategy for live systems is:

1. **Expand:** add new fields or structures while retaining old ones.
2. **Dual read/write:** the application temporarily supports both forms if needed.
3. **Backfill:** migrate legacy data to the new fields.
4. **Switch:** transition consumers to read the new form.
5. **Contract:** drop old fields once all consumers have upgraded.

This minimizes downtime but requires managing dual data state during transition.

### 19.4. Data Validation

After backfill, verify row counts, null values, uniqueness, referential integrity, and domain invariants. Mark migration complete only once post-conversion checks pass.

### 19.5. Large Datasets and Checkpoints

For large datasets, run migration in batches and save checkpoints. Each batch needs safe retry handling and tracking of succeeded/failed records.

## 20. Migration Diagnostics and Reporting

Not every case can be converted automatically. The migration tool must provide clear reports showing what completed and what requires decisions.

### 20.1. Result Categories

A migration run can record:

- **Migrated:** converted automatically.
- **Unchanged:** no changes needed.
- **Skipped:** not applicable due to configuration or scope.
- **Needs review:** multiple conversion options exist or risk of altering meaning.
- **Failed:** could not run due to invalid data or technical errors.

These statuses belong to the migration report; do not confuse them with job status or runtime status.

### 20.2. Located Diagnostics

A message should identify the file, line, node, legacy property, and relevant migration rule.

For example:

```text
MIG-204: Cannot automatically split 'timeout' into two values.
File: services/shipping.dsl
Node: service DonHang
Old value: 30s
Suggestion: Choose connect_timeout and response_timeout separately.
```

### 20.3. Migration Summary

A summary report can include files read, files modified, transformations applied, warnings, cases needing review, and errors.

### 20.4. Diff Preview

Before writing, tools should display a diff between source and target. Users can inspect syntactic changes, removed values, or decisions affecting behavior.

### 20.5. Audit Trail

In governed environments, record source/target versions, tool version, timestamp, initiator, transformation IDs, and outcomes. An audit trail supports reproducing or investigating migrations.

## 21. Automated Migration vs. User-Decision Migration

Automation should reflect mapping certainty.

### 21.1. Can Be Automated

Changes with unambiguous one-to-one mappings that preserve meaning—such as unambiguous property renames or adding metadata with specified defaults—are suited for automation.

### 21.2. Needs Review

Changes that may alter behavior, lose data, or have multiple valid mappings must be flagged—for example, splitting one overall timeout into two independent timeouts.

### 21.3. Needs Additional Information

If legacy values lack units or timezones, migration may need user-supplied configuration. Pass this information explicitly and record it in the report.

### 21.4. Cannot Migrate Safely

If data is insufficient to determine a valid target value, the tool should stop at that node and require manual edits. Picking an arbitrary default might produce syntactically valid yet business-wrong configurations.

### 21.5. Interactive Policy

A CLI can prompt users in interactive mode; CI cannot prompt interactively and therefore needs explicit mapping configs or clear failure reports. Never use different implicit defaults between local runs and CI.

## 22. Release Process and Version Rollout

Migration is part of the DSL release strategy, not an afterthought once breaking changes ship.

### 22.1. Communicating Changes

Release notes should list new syntax, deprecated syntax, breaking changes, new defaults, semantic changes, and migration paths.

### 22.2. Providing Migration Tools Before Removal

Whenever possible, release the migration tool before or alongside the version removing old syntax. Users need time to test on a copy of their project.

### 22.3. Running Dry Runs

Dry runs analyze and generate reports/diffs without writing files. They help teams gauge change scope and review items.

### 22.4. Piloting on Part of a Project

For large projects, migrate one module or representative subset of files first. After verification, roll out to the entire project.

### 22.5. Phased Rollout

Some systems must upgrade runtimes, schemas, and DSL files in multiple stages. Define the window during which old and new versions coexist, along with read/write compatibility between them.

### 22.6. Rollback

If migration fails, know whether to revert to an old snapshot or run a reverse migration. For lossy transformations, backups are typically more reliable than guessed reverse transformations.

## 23. Testing Version Migration

Migration must be tested against fixtures of source versions and verified against target schemas/grammars.

### 23.1. Versioned Fixtures

Store sample files representing each supported version. Each fixture should have expected outputs or properties that must be preserved.

### 23.2. Unit Testing Individual Transformations

For each rule, verify preconditions, output, postconditions, and non-matching cases. Tests should cover boundary values and malformed inputs.

### 23.3. End-to-End Testing

Read an old file, detect version, parse, migrate, render, and re-parse with the new grammar. Verify diagnostics and the migration report.

### 23.4. Behavioral Equivalence Testing

If the goal is preserving behavior, run old and new programs on the same inputs or test models, then compare outputs and observable effects.

### 23.5. Idempotence Testing

Run migration twice and verify the second run makes no unintended changes. If the tool rejects files already at the target version, verify the message and exit status.

### 23.6. Lossy Data Testing

For potentially lossy transformations, verify original data is backed up or thoroughly logged in the report. Do not compare only target structures.

### 23.7. Multi-File Testing

Check cross-file references, dependency order, filenames, imports, and project manifests after migration.

### 23.8. Unsupported Version Testing

Inputs that are too old, too new, or lack version markers must yield clear results. Never parse with the wrong grammar without warning.

## 24. End-to-End Example: Upgrading a Service DSL from 1.x to 2.x

Suppose DSL 1.x looks like:

```text
language "service-config" version "1.4"

service DonHang {
    timeout = "30s"
    retry = 3
    endpoint = "https://api.example.test/orders"
}
```

DSL 2.x standardizes types and names:

```text
language "service-config" version "2.0"

service DonHang {
    connect_timeout = 30s
    response_timeout = 30s
    retry_count = 3
    endpoint = Uri("https://api.example.test/orders")
}
```

### 24.1. Defining Mappings

| 1.x Field | 2.x Field | Rule |
|---|---|---|
| `retry` | `retry_count` | Direct rename |
| `timeout` | `connect_timeout` | Parse `Duration` and assign per policy |
| `timeout` | `response_timeout` | Assign same old value if preserving legacy behavior requires it |
| `endpoint` | `endpoint: Uri` | Parse string to URI and validate scheme |

Assigning the same timeout to both fields is a migration decision in this example. Another system might require users to choose two separate values.

### 24.2. Parsing Legacy Values

`"30s"` is parsed into `Duration.ofSeconds(30)`. If the value is `"soon"`, migration cannot convert safely and must report an error at that literal.

### 24.3. Transforming the Model

The transformation renames `retry`, splits `timeout` into two nodes, and changes `endpoint`'s type from `String` to `Uri`. Processed legacy nodes are marked so they are not re-applied.

### 24.4. Validating the Target

Verify both timeouts hold valid values, `retry_count` is non-negative, `URI` uses a supported scheme, and `service` has all required properties.

### 24.5. Rendering and Verification

The renderer writes version `2.0` and serializes the new types. Parser 2.0 re-reads the output to confirm syntax. The semantic validator verifies the target model.

### 24.6. Report

```text
Source version: 1.4
Target version: 2.0
Files scanned: 12
Files migrated: 10
Files unchanged: 1
Needs review: 1
Errors: 0
Warnings: 2
```

These numbers illustrate a report format. In practice, a migration report should list every file and transformation applied.

## 25. Common Mistakes

### 25.1. Direct String Replacement on Files

Full-text search-and-replace can mistakenly edit comments, string literals, or unrelated identifiers. For structural changes, parse and transform context-aware ASTs/models.

### 25.2. Failing to Detect Source Version

Applying a new grammar to an old file causes parser misinterpretations. Always identify the source version before selecting a parser or migration.

### 25.3. Collapsing All Version Types into One

Language, schema, runtime, and generator have independent lifecycles. Using a single version number can cause the toolchain to select wrong rules.

### 25.4. Changing Syntax While Ignoring Semantics

A file may parse cleanly after migration yet behave differently due to changed defaults, units, or priority orders. Verify key behavioral properties.

### 25.5. Guessing Missing Data

Without knowing timezone, currency, or legacy field meaning, picking arbitrary defaults can corrupt data. Require configuration or flag for review.

### 25.6. Neglecting Cross-File References

Renaming a model in its definition file alone leaves stale references in other modules. Project-level migration must resolve and update symbols.

### 25.7. Non-Idempotent Migrations

Re-running may add duplicate fields, double values, or keep mutating data. Mark version and transformation state.

### 25.8. Lacking Backups or Diffs

Overwriting files in place makes recovery hard when a mapping is wrong. Support dry runs, diffs, and backups before replacing.

### 25.9. Skipping Target Grammar Verification

Transformations can emit syntactically invalid text. Re-parse with the target parser and validate the model after conversion.

### 25.10. Ignoring Plugin Version Compatibility

Plugins may depend on old APIs or metamodels. Upgrading a DSL without checking plugins can break the toolchain even when source files migrated cleanly.

## 26. Principles for Designing a Migration System

A reliable migration system needs clear contracts and observable results.

### 26.1. Clear Version Markers

Every file or project needs an unambiguous way to identify its version. Default rules for legacy files must be documented.

### 26.2. Small, Named Transformations

Each migration rule should handle one clear change, with an ID, preconditions, postconditions, and corresponding tests.

### 26.3. Preserve Semantics Whenever Possible

Syntax changes should not silently alter behavior. If a semantic change is intentional, clearly report it and provide remediation guidance.

### 26.4. Separate Automated from Decision-Required Cases

Automate only when mappings are well-founded. Ambiguous or lossy cases should pause at the affected scope and request review.

### 26.5. Support Dry Runs and Diffs

Users must be able to preview changes before writing files or data. Dry runs also help CI assess migration scope.

### 26.6. Protect Original Data

Backups, staging, transactions, and audit trails enable recovery when migration fails.

### 26.7. Verify the Target Version

Re-parse, validate the metamodel, and check references post-migration. For semantic changes, add behavioral tests.

### 26.8. Time-Bounded Compatibility

Deprecations, aliases, and compatibility modes need a sunset schedule. Supporting legacy syntax indefinitely increases maintenance cost and hampers removing old design flaws.

### 26.9. Record Provenance

Store source/target versions, tools, rules, and configs so how outputs were produced can always be explained.

## 27. Key Terms to Remember

| Term | Meaning |
|---|---|
| Version Migration | Converting a program or model from one version to another |
| Source Version | Version of the input data or program |
| Target Version | Version the output must reach |
| Language Version | Version of DSL syntax and semantics |
| Metamodel Version | Version of the DSL model structure |
| Runtime Version | Version of the DSL execution engine |
| Backward Compatibility | Ability of a newer version to process legacy content under a compatibility contract |
| Forward Compatibility | Ability of an older version to safely handle partial newer content |
| Semantic Compatibility | Ability to preserve meaning and observable behavior |
| Migration Path | Chain of transformations from source version to target version |
| Transformation Rule | Rule converting a construct or value |
| Intermediate Representation (IR) | Intermediate model decoupling source and target versions |
| Deprecation | Marking legacy elements as discouraged and scheduled for removal |
| Idempotence | Property where re-running leaves already stabilized results unchanged |
| Reversible Migration | Migration that can be inverted to restore original information |
| Lossy Migration | Migration that loses part of the information or precision |
| Dry Run | Trial run generating a report without writing actual changes |
| Expand-and-Contract | Phased schema change strategy to maintain compatibility |
| Migration Report | Summary of processed files, nodes, and transformations |
| Source Map | Mapping between post-transformation elements and original source locations |

Version migration enables a DSL to evolve while safeguarding previously created programs, models, and data. A reliable migration knows the exact source version, applies transformations in order, preserves behavior when intended, surfaces lossy or decision-required cases, and validates output against the target version contract. When versioning, deprecation, compatibility, and migration are designed together, language evolution becomes a predictable, testable, and controllable process rather than a risky mass edit.
