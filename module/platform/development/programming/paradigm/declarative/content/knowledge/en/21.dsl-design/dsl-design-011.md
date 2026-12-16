# Documenting Contracts, Examples, and Unsupported Cases

A DSL (Domain-Specific Language) lets users describe queries, rules, pipelines, or desired states in a language tailored to an application domain. Users can write valid specifications only when they understand which constructs the language accepts, what expressions mean, how the engine executes them, and which limits must be respected.

Therefore, DSL documentation must specify the **language contract**, illustrate it with examples that have deterministic outcomes, and openly disclose unsupported cases. Documentation is not merely a list of keywords or syntax snippets. It bridges specification authors, engine implementers, and downstream systems consuming the results.

A strong contract answers: which inputs are valid, what each construct means, which types and values are accepted, which evaluation ordering is guaranteed, which side effects may occur, how errors are represented, and which behaviors fall outside supported scope. Everything left unguaranteed must be explicitly stated so users do not depend on accidental behavior of a particular engine version.

## 1. DSL Documentation Must Describe a Verifiable Contract

Suppose a DSL supports defining reporting pipelines:

```text
pipeline monthly_sales {
    source "orders.csv"
    where status == "PAID"
    group by region
    aggregate sum(amount) as revenue
}
```

Looking at this example alone, users still do not know:

- Which base directory `source` resolves relative paths against.
- Whether `status` comparisons are case-sensitive.
- Which numeric type `amount` must have and how `null` is handled.
- Whether `group by` preserves group ordering.
- Whether `sum` ignores or rejects `null` values.
- Whether the pipeline reads the file upon declaration or only upon execution.
- Whether large files are streamed.
- Whether JSON, databases, or multiple files are supported.

Contract documentation must answer questions affecting correctness and operability. Where guarantees do not exist, state limits explicitly instead of letting users guess.

### 1.1. Distinguish Three Layers of Documentation

A DSL documentation suite can be divided into three linked layers:

1. **Reference:** precisely defines syntax, keywords, types, operators, functions, parameters, and rules.
2. **Guide/tutorial:** teaches users how to solve a concrete task with the DSL.
3. **Compatibility and limitations:** documents versions, platforms, unimplemented features, limits, and conditional behaviors.

Reference answers "what does the language specify?"; guide answers "how do I accomplish work with the language?"; compatibility/limitations answers "what is not guaranteed in the current environment?"

### 1.2. An Example Never Replaces a Specification

An example only illustrates one case. Never leave users to extrapolate from a single example that:

- All expressions share the same precedence.
- All data sources share the same schema.
- All transformations are pure or parallelizable.
- All errors halt the entire pipeline.
- All versions support the same features.

Pair examples with general rules, boundary conditions, and explicit lists of unsupported cases.

## 2. Use Normative Language Consistently

Technical documentation should distinguish mandatory requirements, strong recommendations, and optional behaviors. You can adopt a keyword convention:

| Keyword | Meaning in documentation |
| --- | --- |
| **MUST** | Mandatory requirement for an implementation or specification to conform to the contract. |
| **MUST NOT** | Behavior prohibited by the contract. |
| **SHOULD** | Strong recommendation; deviate only with justification and full awareness of consequences. |
| **SHOULD NOT** | Practice carrying significant risk; exceptions must be weighed carefully. |
| **MAY** | Permitted option; not guaranteed to be provided by every implementation. |

If using these terms normatively, define them right in the documentation. Avoid vague phrasing like "usually," "probably," or "engine-dependent" for behaviors where users need concrete guarantees.

### 2.1. Identify the Subject of Every Requirement

Ambiguous example:

> Pipelines should handle data errors appropriately.

Clearer example:

> When `on_error = "fail"`, the engine MUST halt the pipeline on the first error and return a diagnostic containing an error code and source location. When `on_error = "skip_record"`, the engine MAY skip faulty records if the connector supports record identities; the engine MUST increment the skipped-record counter.

The second statement specifies the condition, actor, behavior, and observable outcome.

### 2.2. Separate Guarantees from Implementation Details

A contract should describe observable behavior users can rely on without promising unnecessary internal algorithms.

For example, you can promise "the engine MAY push pure filters down to the source when results remain equivalent," without promising that the optimizer always picks a specific algorithm. Promising "always uses hash join" turns an optimizer upgrade into a breaking change even when query results stay identical.

## 3. State Scope and Target Audience Explicitly

The introduction should state:

- Which class of problems the DSL solves.
- Who authors specifications and who executes them.
- High-level inputs and outputs.
- Which engine or runtime implements the DSL.
- Which version the documentation applies to.
- Which problems fall out of scope.

Example:

> FlowSpec is a declarative DSL for tabular data processing pipelines. This document describes FlowSpec 2.x syntax and semantics on the standard engine. It focuses on CSV sources, filtering, grouping, and aggregation. Direct database integration and user-supplied code execution are out of scope for this version.

Stating scope clarifies whether a missing capability is an intentional product boundary or simply undocumented.

## 4. Document Syntax with Grammar and Examples

Reference documentation must define valid constructs. EBNF or an equivalent notation can express the grammar.

Simplified grammar example:

```ebnf
pipeline       = "pipeline", identifier, "{", statement*, "}" ;
statement      = source-statement
               | where-statement
               | group-statement
               | aggregate-statement ;
source-statement = "source", string-literal ;
where-statement  = "where", expression ;
group-statement  = "group", "by", identifier-list ;
aggregate-statement = "aggregate", aggregate-call, "as", identifier ;
identifier-list  = identifier, { ",", identifier } ;
```

Grammar describes token structure and syntactic relationships. It does not fully specify types, scoping, operator meaning, data limits, or side effects. Those aspects must be documented separately.

### 4.1. Explain Tokens and Lexical Conventions

Documentation should state:

- Are identifiers case-sensitive?
- Can keywords be used as field names?
- Do strings use single quotes, double quotes, or both?
- Which escape sequences are supported?
- What comment syntax is used and where may comments appear?
- Do decimals use a period or comma?
- Which formats do date/time literals follow?
- Is Unicode supported inside identifiers?

Example:

```text
source "orders.csv"       // strings use double quotes
where amount >= 100.50     // period is the decimal separator
```

If the DSL does not support locale-specific decimal commas, state that clearly. Never let users infer literal grammar from UI number formatting.

### 4.2. Explain Precedence and Associativity

For an expression like:

```text
where amount + tax * rate > threshold
```

documentation must state whether `*` binds tighter than `+`, how comparison operators associate, and whether chained comparisons are allowed.

If precedence follows familiar conventions, show:

```text
amount + (tax * rate) > threshold
```

If the DSL uses non-standard rules, highlight them explicitly and include parenthesized examples to prevent misunderstandings.

## 5. Document the Type System and Data Schemas

Users need to know what type each expression produces and which types can combine.

A baseline type table:

| Type | Meaning | Literal or example |
| --- | --- | --- |
| `Boolean` | True/false value | `true`, `false` |
| `Integer` | Whole number | `12` |
| `Decimal` | Exact decimal per engine semantics | `12.50` |
| `String` | Character string | `"north"` |
| `Date` | Calendar date | `date("2026-12-09")` |
| `Timestamp` | Instant per stated timezone/offset convention | `timestamp("2026-12-09T10:00:00Z")` |
| `List<T>` | List of values of type `T` | `[1, 2, 3]` |

Do not merely list type names. Explain nullability, conversions, precision, overflow, timezones, and comparison rules whenever they affect outcomes.

### 5.1. Expression Output Types

Reference example:

| Expression | Input types | Output type |
| --- | --- | --- |
| `amount > 100` | `Decimal`, `Integer` | `Boolean` if cross-type comparison is supported |
| `lower(name)` | `String` | `String` |
| `count(*)` | Record set | `Integer` |
| `sum(amount)` | `Decimal` | `Decimal` or `null` per published aggregation rules |

If a function is overloaded, document overload resolution rules and how ambiguous matches are handled.

### 5.2. Null, Missing, and Empty

These are distinct states:

- `null`: field is present with a null value per data semantics.
- `missing`: field does not exist in the record or is undeclared.
- `empty`: value exists and is an empty string or collection.

Example:

```json
{}
{ "note": null }
{ "note": "" }
```

Documentation must clarify whether `where note == null` matches missing fields, whether `count` counts nulls, and how `sum` handles an all-null group. Never let users guess by analogy to another language.

### 5.3. Conversion and Coercion

If the DSL automatically widens `Integer` to `Decimal`, state when conversion happens and whether precision loss can occur. If `String` does not auto-convert to numbers, explain `"100"` versus `100` explicitly.

Distinguish between:

- **Explicit conversion:** author invokes a conversion function or cast operator.
- **Implicit coercion:** engine converts types automatically under defined rules.
- **Validation:** checking whether a value belongs to a valid domain.

Avoid using "convert" loosely for all three cases.

## 6. Document Semantics of Every Construct

For every statement, operator, or function, reference docs should follow a consistent template:

1. Syntax.
2. Input and output types.
3. Meaning.
4. Preconditions or limits.
5. Null and error behavior.
6. Side effects or execution characteristics.
7. Valid and invalid examples.

Example for `where`:

| Property | Illustrative contract |
| --- | --- |
| Syntax | `where <Boolean expression>` |
| Input | An expression returning `Boolean` per record. |
| Output | Only records for which the expression evaluates to `true`. |
| Null | If the result is `null`, the record is excluded; this rule must be documented explicitly. |
| Side effects | Predicates MUST be pure so the engine may optimize or push down to sources. |
| Errors | Type-conversion failures may emit diagnostics per the pipeline's error policy. |

This is only illustrative semantics for the FlowSpec example. Another DSL may define null or error handling differently, as long as it documents it consistently.

### 6.1. Comparison Operators

Reference docs should state:

- Which types are comparable.
- Whether cross-type comparisons are permitted.
- Whether string comparisons are case-sensitive.
- Which locale/collation applies.
- Whether comparing against `null` yields `false`, `null`, or an error.
- Whether floating-point comparisons use tolerance or exact equality.

### 6.2. Aggregate Functions

For `sum`, `avg`, `min`, `max`, and `count`, describe:

- Supported input types.
- Whether nulls are ignored or propagate `null`.
- What an empty set returns.
- How overflow or precision is handled.
- Whether evaluation order can affect floating-point results.
- Whether distributed/parallel execution is permitted and what tolerance applies.

### 6.3. Declarative Control Constructs

If the DSL provides `when`, `case`, `retry`, `transaction`, or `cache`, document trigger conditions, scope, ordering, and limits explicitly. Never just list the construct name alongside one example.

## 7. Examples Must Include Inputs, Specifications, and Expected Results

A useful example gives readers enough data to verify understanding. At minimum, include:

- Goal to achieve.
- Input data or schema.
- DSL snippet.
- Expected output or observable behavior.
- Explanation of key steps.
- Assumptions or preconditions of the example.

### 7.1. Complete Example

Goal: compute paid revenue by region.

Input:

| order_id | region | status | amount |
| --- | --- | --- | ---: |
| 101 | NORTH | PAID | 120.00 |
| 102 | SOUTH | PAID | 80.00 |
| 103 | NORTH | PENDING | 50.00 |
| 104 | NORTH | PAID | 30.00 |

Specification:

```text
pipeline paid_revenue_by_region {
    source "orders.csv"
    where status == "PAID"
    group by region
    aggregate sum(amount) as revenue
}
```

Expected output:

| region | revenue |
| --- | ---: |
| NORTH | 150.00 |
| SOUTH | 80.00 |

Explanation:

1. Read four records from the CSV source.
2. Retain records with `status == "PAID"`.
3. Group records by `region`.
4. Sum `amount` within each group.

The example must explicitly note the assumptions that `amount` is non-null `Decimal` and `region` is non-null. Otherwise, null handling and null-group behavior must also be described.

### 7.2. Small Isolated Examples per Feature

Alongside end-to-end examples, give each feature an isolated micro-example. When illustrating `sum`, omit unrelated `retry`, `cache`, and multi-join clauses. Small examples help readers identify exactly which feature is being demonstrated.

### 7.3. Valid vs. Invalid Comparison Examples

| Case | DSL | Outcome |
| --- | --- | --- |
| Valid | `where amount > 100` | Accepted if `amount` is a supported numeric type. |
| Wrong type | `where amount > "100"` | Rejected if no number-string coercion exists. |
| Wrong name | `group by regoin` | Rejected if schema lacks field `regoin`. |
| Invalid value | `retry max_attempts = 0` | Rejected if minimum bound is 1. |

Pair each invalid example with its corresponding diagnostic or error code. Never just label it "invalid."

## 8. Documenting Evaluation Order and Optimizations

Users must know which parts of a specification guarantee ordering and which parts the engine may transform.

Pipeline example:

```text
source -> filter -> map -> aggregate -> write
```

Documentation should distinguish:

- **Logical order:** data relationships and semantics expressed by the specification.
- **Physical plan:** how the engine executes, which may differ from textual order.
- **Observable order:** ordering that users or external systems are permitted to observe.

If pure filters can be pushed down to sources, state that the engine may do so whenever outcomes remain equivalent. When `limit`, `sort`, or side effects are present, explain the conditions governing transformations.

### 8.1. Is `ORDER BY` Present?

If the DSL returns an unordered collection of records, never promise deterministic ordering matching file or read order. If users need ordering, provide an `order by` operator and document tie-breakers.

Example:

```text
order by created_at asc, order_id asc
```

The secondary key `order_id` ensures deterministic order when multiple records share the same `created_at`.

### 8.2. Parallel Execution

If the engine can parallelize execution, clarify:

- Which operations can run in parallel.
- Whether encounter order is preserved.
- Whether aggregations require associative/commutative functions.
- Whether side effects are prohibited or restricted.
- Whether floating-point results can vary due to reduction order.

Never make a blanket claim like "pipelines run in parallel" if only certain stages parallelize.

### 8.3. Lazy Evaluation

If pipelines run only upon a terminal operation or explicit execution command, state when sources are read and when errors surface. Building a specification does not necessarily read files or open database connections.

## 9. Documenting Errors and Error-Handling Policies

The contract must state at which stage errors are detected and how pipelines react.

Classification table:

| Error category | Example | Typically detected at |
| --- | --- | --- |
| Lexical/syntax | Bad token, missing closing brace | Parse time |
| Name/type | Missing field, incompatible types | Validation/compile time |
| Configuration | Parameter out of valid bounds | Configuration time |
| Data validation | Record fails conversion to target type | Runtime or ingestion |
| Environment | Missing file, insufficient permissions | Runtime/setup |
| Resource limit | Timeout, memory, or quota exceeded | Runtime |

### 9.1. Fail-Fast, Skip, and Quarantine

If the DSL supports error-handling policies for bad records, define them explicitly:

- `fail`: stop on the first error or after collecting a batch of errors?
- `skip`: which records are skipped, and are counts recorded?
- `quarantine`: where are bad records stored, and is sensitive data protected?
- `retry`: which errors trigger retries, how many attempts, and what backoff?

Never leave an option name undefined. For instance, `on_error = "skip"` could mean skip record, skip stage, or skip pipeline; documentation must be exact.

### 9.2. Structured Diagnostics

Error messages should include stable codes, severities, source ranges, causes, observed facts, and fix guidance. If an error stems from an external schema or file, link the DSL position to the offending data location when available.

### 9.3. Never Promise Rollback Without a Transaction Contract

If a pipeline writes files, sends messages, and updates a database, a mid-run failure will not automatically roll back all external side effects. Document transaction boundaries, partial outputs, cleanup, and retry behavior clearly.

## 10. Documenting Side Effects and Access Permissions

Stages may perform pure computation or interact with external systems. Label every stage clearly:

| Category | Example | Questions to answer |
| --- | --- | --- |
| Pure transformation | Pure `map`, `filter`, `group` | Can it be reordered or cached? |
| Read effect | Reading files, querying databases | What snapshot point applies? Is re-reading safe? |
| Write effect | Writing files, updating tables | Are transactions or atomicity provided? |
| External effect | Sending emails, HTTP calls, publishing events | How do retries, idempotency, and compensation work? |

If an operation has side effects, never describe it as a pure function merely because its syntax looks like an expression.

### 10.1. Access Permissions

State which identity the engine uses to access sources: end user, service account, or configured credentials. If permissions are checked at runtime, users must know authorization errors can happen during execution.

### 10.2. Secrets and Sensitive Data

Never encourage embedding passwords or tokens directly in DSL source. Document secret-reference mechanisms, read permissions, and redaction in diagnostics and logs.

### 10.3. Retries and Idempotency

If a stage writing data or calling APIs may retry, document retry triggers, transient error classes, attempt limits, backoff schedules, and duplicate-effect prevention. Never assume every operation is safe to retry.

## 11. Publicly Disclosing Unsupported Cases

Trustworthy documentation states not only supported features, but also what falls outside the contract. This prevents users from relying on untested or uncommitted behavior.

Classify gaps into categories:

1. **Out of design scope:** the DSL is not intended to solve that class of problem.
2. **Not yet implemented:** may be on the roadmap, currently unavailable.
3. **Prohibited for safety or correctness:** disallowed because of risk.
4. **Conditional:** supported only on a specific engine, connector, version, or configuration.
5. **Unguaranteed:** might happen to work accidentally, yet users must not rely on it.

### 11.1. Support Status Table Example

| Feature | Status | Notes |
| --- | --- | --- |
| UTF-8 CSV sources | Supported | With headers; configurable delimiter. |
| JSON Lines sources | Supported since 2.1 | One JSON object per line. |
| Direct database connections | Not supported | Use a separate ingestion step to produce a supported source. |
| Arbitrary Java/JavaScript inside expressions | Not supported | DSL permits only registered functions. |
| Regex lookbehind | Unsupported in standard engine | Use the documented regex subset. |
| Parallel aggregation with custom side-effecting functions | Not supported | Aggregate functions MUST be pure and obey reduction contracts. |

This table is an illustrative presentation format; every product must reflect its own actual status.

### 11.2. Provide Safe Alternatives for Unsupported Features

Simply stating "not supported" may not suffice. When a safe workaround exists, state it:

> The DSL does not currently read JDBC databases directly. Use a supported ingestion connector to export data into a tabular source, then reference that source in the pipeline.

Never suggest workarounds that compromise semantics, security, or data integrity.

### 11.3. Distinguish Unsupported from Invalid and Unavailable

- **Invalid:** syntax or values violate the DSL grammar or contract.
- **Unsupported:** a request that may make sense in another language or system, yet the current DSL/engine does not implement it.
- **Unavailable:** a supported feature that the current environment cannot provide (e.g., connector not installed).

Documentation and diagnostics should distinguish all three so users know whether to fix source text, redesign, or configure the environment.

### 11.4. Do Not Turn Uncommitted Behavior into Guarantees

If the current engine happens to preserve record order even without `order by`, documentation must not promise that as a guarantee. If a lenient parser currently accepts non-grammar syntax, do not present it as a supported feature.

## 12. Documenting Resource and Scale Limits

A syntactically valid specification can still exceed engine operational limits. Disclose key bounds:

- Maximum file or payload size.
- Number of stages, expressions, or nested blocks.
- Recursion depth or AST size.
- Number of processed records/partitions.
- Default and maximum timeouts.
- Memory, concurrency, and quotas.
- String length or collection element limits.
- Output size and collected error limits.

If limits depend on deployment configuration, explain how to inspect runtime settings and how the engine reports limit breaches.

### 12.1. Hard Limits vs. Configurable Limits

Distinguish between:

- Hard grammar or engine limits.
- Configurable default limits.
- Environment or tenant quotas.
- Connector or data-source limits.

Never document a deployment configuration value as if it were an immutable language property.

### 12.2. Complexity and Performance Characteristics

You do not need to promise absolute wall-clock timings. However, document traits like `sort` requiring memory proportional to record count, `group by` holding state proportional to group count, or regexes having potentially high complexity. Highlight safety caps where they exist.

## 13. Documenting Versioning and Compatibility

DSLs evolve over time. Tie documentation explicitly to language, engine, and connector versions.

### 13.1. Language Version Differs from Engine Version

A newer engine may support multiple language versions or introduce new feature sets. Specify:

- Grammar version.
- Semantics version.
- Engine version.
- Relevant connector/plugin versions.
- Schema or configuration format version.

Avoid relying on a single monolithic version number when components evolve on independent lifecycles.

### 13.2. Compatibility Matrix

Example:

| Language version | Engine 2.0 | Engine 2.1 | Engine 3.0 |
| --- | --- | --- | --- |
| 1.x | Supported | Supported | Deprecated mode |
| 2.0 | Not supported | Supported | Supported |
| 2.1 | Not supported | Partial | Supported |

Matrices must reflect verified status. If only certain connectors or features work, explain the scope of `Partial`.

### 13.3. Breaking vs. Non-Breaking Changes

Contract-breaking changes include:

- Removing or redefining keywords.
- Changing operator precedence or null semantics.
- Changing function return types.
- Changing observable ordering.
- Changing error handling or side-effect behavior.
- Narrowing accepted value domains.
- Changing defaults in ways that alter outcomes.

Adding new functions is usually lower risk, yet can still cause name collisions or shift overload resolution. Assess impact rather than trusting the label of a change.

### 13.4. Deprecation and Migration

When deprecating a construct, document:

- Version where deprecation began.
- Reason for deprecation.
- Replacement syntax or construct.
- Emitted diagnostic or warning.
- Planned removal version, if decided.
- Migration tooling, if available.

Never silently alter semantics of legacy specifications.

## 14. Examples Must Include Unsupported and Error Cases

A balanced example suite covers:

1. Happy path: standard case succeeding.
2. Boundary: values right at limits.
3. Invalid syntax/type: malformed or mistyped specification.
4. Unsupported feature: request outside DSL capabilities.
5. Runtime failure: valid specification failing due to data/environment.
6. Side effects: illustrating commit, retry, or output boundaries.

Example for `order by`:

**Supported:**

```text
order by created_at asc, order_id asc
```

**Not supported:**

```text
order by random()
```

If the DSL forbids volatile functions inside `order by`, state so explicitly. Never let this fail only with an unexplained runtime error.

**Conditionally limited:**

```text
order by created_at desc
```

If a source connector lacks sort pushdown, the engine may sort in memory subject to memory limits. Documentation should separate supported language semantics from connector pushdown optimizations.

## 15. Documenting External System Interactions

If the DSL integrates external data sources, connectors, plugins, or functions, document:

- Supported connector types and versions.
- Schema type mappings.
- Handling of `null`, decimals, timestamps, and timezones.
- Authentication and authorization.
- Timeouts, retries, pagination, and rate limits.
- Transaction or consistency guarantees.
- Behavior on mid-stream disconnection.
- Handling of underlying data mutations while the pipeline runs.

For example, a database connector may provide a transaction-isolated snapshot, whereas a CSV file reflects bytes as read at runtime. Both have different consistency semantics even if the DSL abstracts both as relations.

Never hide these differences behind a uniform abstraction if they affect outcomes or reproducibility.

## 16. Examples Should Be Runnable and Automatically Tested

Documentation examples frequently drift out of date as grammars, functions, or defaults change. Turn critical examples into executable documentation.

### 16.1. Doctests

An example can declare inputs alongside expected outputs:

````text
```flowspec-test
input:
  - { region: NORTH, status: PAID, amount: 120.00 }
  - { region: NORTH, status: PENDING, amount: 50.00 }
  - { region: SOUTH, status: PAID, amount: 80.00 }

spec:
  pipeline paid_revenue {
      where status == "PAID"
      group by region
      aggregate sum(amount) as revenue
  }

expect:
  - { region: NORTH, revenue: 120.00 }
  - { region: SOUTH, revenue: 80.00 }
```
````

This format is illustrative. Your DSL test runner may use its own fixture format, while keeping inputs, source, and expected outputs side-by-side for readers.

### 16.2. Test Error Examples Too

Invalid examples can also be executable tests:

````text
```flowspec-test
spec: |
  where amount > "100"

expect-diagnostic:
  code: DSL-TYPE-004
  severity: error
```
````

This test confirms documentation accurately reflects not only valid syntax, but also exact error codes emitted by the engine.

### 16.3. Separate Content Testing from Presentation Testing

- Parser/engine tests verify examples yield right outputs.
- Diagnostic tests verify codes, severities, and source ranges.
- Renderer tests verify code-block formatting and output rendering.
- Link checkers verify cross-references are intact.
- Version checks confirm examples target the right DSL version.

### 16.4. Test Environments Must Be Deterministic

Examples depending on timezones, locales, randomness, clocks, or external data need pinned fixtures. Otherwise doctests will flake or produce different outcomes between CI and readers' machines.

## 17. Template for a Feature Reference Page

Use a consistent structure:

```text
Feature Name
  - Support status and version
  - Purpose
  - Syntax
  - Input/output types
  - Semantics
  - Null and error behavior
  - Evaluation order / side effects
  - Limits and unsupported cases
  - Valid examples
  - Invalid examples and diagnostics
  - Related features
```

Not every feature requires every section. Yet a uniform template prevents authors from overlooking critical details—especially limits and error handling.

## 18. Anti-Patterns in DSL Documentation

| Anti-pattern | Risk | Improvement |
| --- | --- | --- |
| Listing syntax only | Users misunderstand semantics | Add types, outcomes, null/error rules, and examples. |
| Happy-path examples only | Limits stay hidden | Add boundary, invalid, unsupported, and runtime failure cases. |
| Writing "supported" without versions | Unclear which environment applies | Tie support status to language/engine/connector versions. |
| Omitting ordering rules | Users rely on accidental behavior | Document logical, physical, and observable order. |
| Omitting null semantics | Unpredictable filtering and aggregation | Define `null`, `missing`, and `empty` separately. |
| Examples without outputs | Impossible to verify understanding | Provide inputs, expected results, and assumptions. |
| Examples tied to live data | Flaky doctests | Use small, pinned, self-contained fixtures. |
| Hiding unsupported cases | Users depend on unbuilt features | Publish support tables and safe workarounds. |
| Calling unsupported "invalid" | Users debug the wrong thing | Separate invalid, unsupported, and unavailable. |
| Promising implementation details | Blocks optimization or refactoring | Promise semantics, not unnecessary algorithms. |
| Testing docs and engine separately | Drifted, stale examples | Run doctests and contract tests in CI. |

## 19. Process for Authoring DSL Contract Documentation

When adding a feature or releasing a DSL version, follow these steps:

1. **Define scope:** target users, problems, and supported environments.
2. **Document grammar:** tokens, syntax, precedence, and associativity.
3. **Write type contracts:** input/output types, nullability, conversions, and schemas.
4. **Define semantics:** outcomes, ordering, error behavior, and side effects.
5. **Document limits:** unsupported, unavailable, quotas, and connector conditions.
6. **Build examples:** happy path, boundary, invalid, unsupported, and runtime failures.
7. **State expected outputs:** inputs, results, and assumptions must be explicit.
8. **Version everything:** language, engine, connector, and schema/config versions.
9. **Write migration guides:** deprecations, breaking changes, and upgrade paths.
10. **Automate verification:** doctests, diagnostic tests, link checks, and version checks.
11. **Review semantics:** confirm docs never promise what the engine does not guarantee.
12. **Update release notes:** list new features, changes, and removed/deprecated items.

## 20. Connection to Declarative Programming

In declarative programming, authors describe desired results, rules, or states. The engine decides how to analyze, optimize, and execute the specification. Therefore, a DSL's contract must clearly distinguish:

- Which structures the grammar accepts.
- Which types and semantics expressions carry.
- How far the engine may reorder or optimize.
- Which outcomes and side effects users can observe.
- Which limits form part of the contract.
- Which behaviors are unsupported or unguaranteed.

Examples with expected outcomes teach semantics; error examples reveal boundaries; unsupported tables prevent reliance on accidental behavior. When examples run automatically, documentation becomes a verifiable part of the specification.

## Conclusion

DSL documentation must specify the contract from syntax through semantics, data types, nulls, errors, ordering, side effects, limits, and version compatibility. Examples should include inputs, DSL snippets, expected outputs, and clear assumptions. Unsupported cases must be publicly disclosed, distinguished from invalid syntax or unready environments, and paired with safe alternatives where possible.

When references use consistent normative language, guides include runnable examples, and CI validates doctests, users can rely on documentation as a true product contract. That frees the engine to evolve its internal execution strategies while upholding every guarantee specification authors depend on.
