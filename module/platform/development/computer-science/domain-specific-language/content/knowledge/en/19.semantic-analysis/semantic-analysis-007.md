# Warnings and Errors

In a Domain-Specific Language (DSL), a program can be syntactically valid yet still semantically invalid. The parser verifies that the text conforms to the grammar; semantic analysis continues by checking names, types, relationships, permissions, and domain rules. When problems are detected, the system must notify the author via **errors** or **warnings**. These messages are commonly referred to collectively as **diagnostics**.

For example, the parser may accept the declaration:

```text
policy giao_hang {
    base_fee = 30000 VND
    free_when don_hang.tong_tien >= 500000 VND
    area = NOII_THANH
}
```

The structure above may conform to the grammar, yet `NOII_THANH` may be an undeclared region name. That is a reference-resolution or semantic error. If the author declares a region that is never used, the system might emit a warning reminding them to review the configuration. If a soon-to-be-removed rule is still used, the system can also warn about potential incompatibility in future versions.

Good diagnostics tell users where the problem lies, why it matters, and how to fix it. In a DSL, this is especially important because users are often domain experts rather than compiler engineers. Messages should use familiar domain terminology, distinguish errors that prevent acceptance from warnings indicating risks, and retain enough metadata for IDEs, build tools, or pipelines to process automatically.

## 1. Diagnostics in semantic analysis

A **diagnostic** is a structured record describing an issue, its associated location, and its severity level. Diagnostics may be emitted by the lexer, parser, name resolver, type checker, domain validator, or runtime. In this article, the focus is on issues discovered during semantic analysis.

Semantic checking typically runs after the parser constructs an AST or syntactic model. The system can resolve names, infer types, validate references, check constraints, and evaluate statically determinable domain rules.

### 1.1. Why distinguish errors and warnings?

Not every issue carries the same impact. Referencing a non-existent resource may prevent the program from executing properly; that is an error. Leaving an optional attribute unset may still be valid yet noteworthy; that can be a warning. An accepted declaration that is rarely used might warrant only an informational note.

If every issue is treated as an error, the DSL becomes overly rigid and frustrating. If every issue is merely a warning, invalid programs can reach runtime and corrupt data. Severity should reflect actual consequences and the language contract.

### 1.2. Diagnostics are not exceptions

Diagnostics are data collected by a compiler or validator to present to the user. Exceptions are a control-flow or failure-signaling mechanism during software execution. A semantic error in a DSL program does not have to be implemented by throwing an exception.

For example, a validator can gather ten independent errors in a single pass and return a list of diagnostics. Throwing an exception on the first error forces the user to fix one issue at a time and repeat the run many times.

### 1.3. Diagnostics can arise across multiple stages

A DSL pipeline can emit messages at various stages:

- Lexer: invalid characters or malformed literals.
- Parser: text structure violating the grammar.
- Name resolution: variable, class, function, or resource name not found.
- Type checking: incompatible operand, parameter, or result types.
- Semantic validation: violated structural or domain rules.
- Runtime: actual data or execution environment causing an operation to fail.

Each stage should tag diagnostics with their source and maintain stable error codes so both users and tools can classify them.

## 2. Diagnostic severity levels

Common levels are error, warning, information, and hint. A project may use different names, provided their levels and effects are clearly defined.

| Severity | Meaning | Typical impact |
|---|---|---|
| Error | Program violates a mandatory condition | Cannot build or execute in strict mode |
| Warning | Risk, questionable configuration, or future error potential | May proceed if policy allows |
| Information | Helpful details about the program or behavior | Does not block build |
| Hint | Suggestion for improvement or alternative phrasing | Does not block build |

### 2.1. Error

An error indicates a violation preventing the program from fulfilling its semantic contract. Examples:

- Using a non-existent resource name.
- Assigning a `Date` value to an attribute requiring `Money`.
- Declaring two duplicate unique identifiers in the same scope.
- Referencing an inaccessible element.
- Violating a mandatory model invariant.
- Calling a function with arguments not matching its type signature.

Normally, if unresolved errors remain, the compiler produces no executable artifacts or the build pipeline fails. Some editors still continue analysis to surface additional errors and support autocomplete.

### 2.2. Warning

A warning indicates a notable situation that does not necessarily invalidate the program. Examples:

- Unused variable or declaration.
- Configuration value far outside typical ranges.
- Rule shadowed by a higher-priority rule.
- An API or attribute marked deprecated.
- Configuration likely to incur high cost or unpredictable behavior.
- A branch that appears impossible to trigger.

Warnings should have a sound basis and explain their consequences. Do not use a warning to express a mandatory condition that the compiler actually must reject.

### 2.3. Information

Information provides data helping users understand analysis outcomes—such as "this rule applies to 12 resource types" or "the default value of 30 minutes is being used". Informational messages do not necessarily require action.

### 2.4. Hint

Hints typically suggest cleaner, more readable, or more consistent phrasing. For example, a DSL might suggest using dedicated currency literal syntax instead of a verbose conversion call. Hints should stay lightweight and avoid implying the program is broken.

### 2.5. Severity vs. display priority

Severity reflects semantic impact. Priority can be used to sort messages by urgency or likelihood of requiring immediate attention. The two are not identical: a warning may warrant high display priority if it involves impending data loss.

## 3. Semantic errors and common categories

Semantic errors arise when a program's structure parses cleanly yet violates rules of meaning. They can be categorized by the contract violated.

### 3.1. Name resolution errors

A name is used but does not exist in an accessible scope:

```text
policy giao_hang {
    free_when don_hang.tong_tien >= 500000 VND
    area = NOII_THANH
}
```

If the model declares only `NOI_THANH`, `NOII_THANH` cannot be resolved. This is a reference error. The system can suggest close matches, but should not auto-replace when multiple candidates exist.

### 3.2. Type errors

An operation receives an incompatible value:

```text
don_hang.tong_tien + don_hang.ngay_tao
```

If `tong_tien` has type `Money` and `ngay_tao` has type `Date`, addition is invalid unless the DSL explicitly defines that operation.

### 3.3. Duplicate errors

Two declarations sharing a name in a scope requiring uniqueness can conflict:

```text
variable phi_giao_hang = 30000 VND
variable phi_giao_hang = 45000 VND
```

If the DSL forbids redeclaration, the compiler should point to both the first and second declarations so the user sees the conflict.

### 3.4. Relationship and model reference errors

A relationship may point to a non-existent object, the wrong kind, or violate multiplicity—for example, an order requiring exactly one customer while lacking a valid customer reference.

### 3.5. Domain constraint errors

A well-typed value may still violate a domain rule:

```text
khoi_luong = -2 kg
```

`-2 kg` still has type `Weight`, yet violates the invariant that weight must be greater than 0.

### 3.6. Permission and capability errors

A workflow DSL might reference an operation that the current role is not permitted to perform. This is a semantic permission error if permissions are defined in the static model; if permissions depend on runtime identity, the system may have to re-check at runtime.

### 3.7. Configuration inconsistency errors

Two configuration settings can contradict one another, such as a sub-step timeout exceeding the overall workflow deadline, or two policies claiming the same scope without priority rules. Depending on the DSL contract, these are errors or warnings.

## 4. Common semantic warnings

Warnings are not merely minor errors. They can highlight valid yet suspicious, hard-to-maintain, or potentially surprising behavior.

### 4.1. Unused declarations

A variable, function, policy, or attribute is declared without being referenced. This can indicate dead code, forgotten settings, or work in progress.

Not every unreferenced declaration is a problem. A public API or entry point may be invoked externally and thus show no internal references. The validator must distinguish public from private scope.

### 4.2. Implicit default values

If a user omits an attribute and the runtime applies a default, an informational note or warning can be emitted when that default significantly affects behavior.

For example, a policy omitting `retry_count` defaults to 3 attempts. If that choice is critical, a notice helps the user recognize the actual runtime behavior.

### 4.3. Ineffective configuration

A rule may be valid yet never fire because its condition is completely covered by a preceding rule. This is a candidate for an unreachable or shadowed rule warning.

### 4.4. Deprecated APIs or syntax

When an attribute or function is deprecated, the compiler can warn users to migrate to the newer form before a future release removes it.

### 4.5. Potentially lossy conversions

An allowed type conversion that may round, truncate, or drop data can emit a warning—for example, converting `Decimal` to `Integer` or `DateTime` to `Date`.

### 4.6. Overly broad configuration scope

A policy might apply to all resources when the author likely intended a smaller subset. If the system has enough context to recognize this, it can warn about the broad impact scope.

### 4.7. Always-true or always-false conditions

If static analysis proves a condition is always true or always false, a warning helps authors spot redundant branches or no-op rules. Avoid warnings based on weak guesses when conditions depend on runtime data.

## 5. Distinguishing semantic errors from syntax and runtime errors

Proper classification ensures diagnostics appear at the right stage and prevents blaming the wrong component.

| Kind | Example | Typical detection stage |
|---|---|---|
| Lexical error | Unclosed string | Lexing |
| Syntax error | Missing `}` | Parsing |
| Name resolution error | Undeclared reference `NOII_THANH` | Semantic analysis |
| Type error | Adding `Money` and `Date` | Type checking |
| Domain constraint error | Negative weight | Semantic validation or runtime |
| Environment error | Exchange-rate service unresponsive | Runtime |

### 5.1. Valid syntax, invalid semantics

The parser checks structure solely against the grammar. It accepts `area = NOII_THANH` because `NOII_THANH` is a valid identifier. Only the name resolver knows that the name does not exist in the region registry.

### 5.2. Valid type, invalid domain

`-2 kg` has type `Weight`; type checking does not necessarily reject it. The domain validator checks `weight > 0` and catches the violation.

### 5.3. Runtime errors cannot always be caught statically

If values are loaded from an API or database, the compiler cannot know ahead of time whether the service will return valid data. The program must enforce runtime checks and report integration errors if incoming data violates the contract.

## 6. Diagnostic generation and processing pipeline

A semantic analysis pipeline can collect diagnostics from multiple checkers, then normalize and sort them before returning them to the user.

```mermaid
flowchart TD
    A[AST and model] --> B[Name resolution]
    B --> C[Type checking]
    C --> D[Relationship and constraint checks]
    D --> E[Consistency analysis]
    E --> F[Diagnostic collector]
    F --> G[Deduplicate and attach locations]
    G --> H[Sort by severity / location]
    H --> I[IDE, CLI or build report]
```

### 6.1. Independent checkers

Each analyzer should be responsible for a well-defined rule set. The name resolver should not enforce every domain invariant; the type checker should not decide runtime permissions if permissions depend on the logged-in user.

### 6.2. Diagnostic collector

The collector gathers diagnostics from analyzers and normalizes their format. It can attach source identifiers, severity, source spans, related locations, and IDE metadata.

### 6.3. Dependent analysis

Some analyzers rely on outputs from earlier steps. Type checking usually needs name resolution to succeed; relationship checks need to know the classes and types of both reference endpoints. The pipeline must define execution order and how errored nodes are handled.

### 6.4. Continuing after errors

One error should not always halt all analyzers immediately. If one independent declaration fails, other sections can still be checked. However, analyzers must avoid drawing conclusions from unreliable data and avoid generating cascades of secondary errors.

### 6.5. Strict mode vs. editor mode

Build mode may require zero errors and treat certain warnings as errors per project policy. Editor mode typically prioritizes collecting many diagnostics to help users fix code. Both modes can share the same analyzers while differing in presentation policy and acceptance thresholds.

## 7. Structure of a diagnostic

Never store diagnostics solely as plain text strings. A structured data record with clear fields lets IDEs, CLIs, logs, and automated tools reuse information without reverse-parsing prose.

### 7.1. Core fields

A diagnostic typically includes:

| Field | Purpose |
|---|---|
| `code` | Stable identifier for the rule or issue category |
| `severity` | Error, warning, information, or hint |
| `message` | Concise user-facing description |
| `source` | Analyzer or component that detected the issue |
| `range` | Start and end position in source |
| `relatedInformation` | Related locations or supplementary info |
| `tags` | E.g., `deprecated` or `unnecessary` |
| `help` | Additional documentation or guidance |
| `fixes` | Suggested edits if available |

### 7.2. Example structure

```json
{
  "code": "DSL-SEM-021",
  "severity": "error",
  "source": "name-resolver",
  "message": "Delivery area 'NOII_THANH' was not found.",
  "range": {
    "startLine": 4,
    "startColumn": 12,
    "endLine": 4,
    "endColumn": 22
  },
  "relatedInformation": [],
  "help": "Check the area names declared in the registry."
}
```

This structure is illustrative, not a mandatory schema. An application may use LSP Diagnostic, custom JSON, or an internal data type.

### 7.3. Stable error codes

Error codes should remain stable across versions as long as external tools depend on them. Wording can be refined or translated, while stable codes keep tests, suppressions, and integrations decoupled from exact message text.

### 7.4. Source and analyzer

The `source` field indicates whether a diagnostic came from `type-checker`, `domain-validator`, `deprecation-analyzer`, or another component. This helps when users filter messages or engineering teams investigate a rule.

## 8. Source locations and related information

An accurate message without a pinpoint location is still hard to fix. The semantic analyzer must maintain links between the AST/model and source text.

### 8.1. Source span

A source span is the positional range of a node or token in a source file. It usually stores start/end offsets or start/end line and column pairs.

For example, if `NOII_THANH` fails to resolve, the range should cover that identifier specifically rather than the entire `policy` declaration.

### 8.2. Primary location and related locations

A duplicate declaration error should point to the second declaration and link back to the first declaration. A relationship violation may need to show both ends of the reference. `relatedInformation` enables presenting multiple locations within a single diagnostic.

### 8.3. Generated or transformed ASTs

If an AST is constructed from multiple files, macros, or includes, a node may lack a direct single source position. The system must maintain source maps or origin chains so users know which file and segment produced the issue.

### 8.4. Synthetic locations

Some errors involve default values or compiler-synthesized nodes. When no corresponding source snippet exists, attach the error to the enclosing declaration or surface it as a file-level diagnostic. Never fabricate fake positions that jump users to the wrong line.

### 8.5. Lines and columns in Unicode

A DSL can contain Unicode characters and Vietnamese diacritics. The system must standardize whether columns are measured in bytes, code points, or UTF-16 code units—especially when integrating with editors or the Language Server Protocol. Mismatched conventions across components shift underline highlights off target.

## 9. Writing clear error messages

Messages should help users grasp the issue even if they do not know internal compiler terminology.

### 9.1. State the problem first

Write "Delivery area `NOII_THANH` was not found" rather than "Resolution failure at symbol node". The opening sentence directly tells the user what needs fixing.

### 9.2. State expected vs. actual

For type errors, clearly state both the expected type and the actual type:

```text
Cannot assign Date to attribute tong_tien.
Expected type: Money<VND>
Actual type: Date
```

### 9.3. Explain the impact

For warnings, explain why the situation deserves attention:

```text
Rule 'mien_phi_vung_A' can never trigger because rule
'mien_phi_tat_ca' shares the same condition and runs first.
```

### 9.4. Use consistent terminology

If documentation uses "delivery area", avoid calling the same concept "region", "zone", or "sector" elsewhere without explanation. Consistent domain naming helps users recognize the issue.

### 9.5. Avoid blaming or judging

Messages should describe program state, not critique the author. "This attribute has not been declared" is clearer than "You mistyped the attribute".

### 9.6. Separate message and help

`message` should stay brief and describe the core issue. `help` or documentation can elaborate on the rule, fix steps, and examples. Never cram an entire manual into a single message line.

## 10. Related information and linked errors

A semantic error can depend on multiple declarations or data sources. A single location alone may be insufficient to explain why.

### 10.1. Duplicate declarations

```text
variable retry_count = 3
...
variable retry_count = 5
```

The primary diagnostic can sit on the second declaration, while `relatedInformation` points to the first:

```text
Name 'retry_count' is already declared in this scope.
Previous declaration is at config.dsl:2:1.
```

### 10.2. Relationship violations

If one object references another of the wrong type, the diagnostic can point to the bad reference and link to the target type definition.

### 10.3. Multi-attribute invariant violations

A constraint may depend on `start_time` and `end_time`. When `end_time` precedes `start_time`, the message should point to both values so users see the conflicting relationship.

### 10.4. Causal chains

One error can trigger multiple downstream errors. For example, an unresolved class name prevents the type checker from knowing attribute types, causing many subsequent operations to fail checking. Diagnostics should link secondary errors to the root cause or suppress repetitive reports.

## 11. Quick fixes and repair suggestions

Some diagnostics can include quick-fix actions, enabling users to resolve errors directly in the editor without hunting for replacement syntax.

### 11.1. Suggesting close names

If `NOII_THANH` closely resembles `NOI_THANH` and only one valid candidate exists, the IDE can suggest renaming it. If multiple candidates match, present a list of choices.

### 11.2. Adding missing declarations

When a referenced name does not exist, a quick fix might generate a stub declaration. However, scope and declaration kind must be unambiguous; never synthesize domain objects blindly from an unknown name.

### 11.3. Replacing deprecated APIs

If an old API has an equivalent replacement, the compiler can offer a migration edit. Ensure the rewrite preserves meaning and does not drop parameters.

### 11.4. Explicit type conversions

For lossy-conversion warnings, a quick fix can insert a conversion function or rounding annotation. This action must express a concrete policy rather than picking an arbitrary rule.

### 11.5. Code actions are not unconditional auto-fixes

A diagnostic may offer multiple code actions, letting the user pick the appropriate one. Auto-fixes should run automatically only when the edit is guaranteed safe, narrow in impact, and explicitly enabled by configuration.

### 11.6. Modeling edits

A code action usually consists of one or more text edits: file, range, and replacement text. If multiple edits depend on one another, apply them atomically to avoid leaving a broken intermediate state.

## 12. Warnings that can be promoted to errors

An organization may require certain warnings to be addressed prior to building or releasing. This mechanism is commonly called `warnings-as-errors`.

### 12.1. Severity policy

Default severities are defined by the DSL or analyzer. Projects can configure severity overrides for specific warning codes, for example:

```text
diagnostics {
    unused-variable = warning
    deprecated-api = error
    implicit-lossy-conversion = error
}
```

This syntax is illustrative; toolchains may use separate configuration files.

### 12.2. Do not alter the underlying rule's nature

Promoting a warning to an error is a project acceptance policy. It does not mean the underlying semantic rule changed. The IDE can still show the warning's origin alongside its effective severity.

### 12.3. Build impact

A build can fail if any promoted warnings remain. CI should print clearly which warnings were treated as errors under policy so users understand why the build failed.

### 12.4. Avoid promoting all warnings indiscriminately

If too many minor warnings become build-breaking errors, teams may start ignoring or disabling warnings altogether. Prioritize warnings that carry clear risk and have practical fixes.

## 13. Suppression and warning management

Sometimes a warning is intentional. The system may allow **suppression** (controlled ignoring), provided scope is bounded and reasons are recorded.

### 13.1. Suppression by code

Users can disable a specific warning category at the project level. Configuration should reference stable diagnostic codes rather than message prose.

### 13.2. Local suppression

An annotation or directive can suppress a warning on a single declaration:

```text
@suppress("DSL-WARN-012", reason = "Legacy system compatibility")
policy legacy_shipping {
    ...
}
```

This syntax is illustrative. The DSL must define which nodes suppression applies to, whether it propagates to child nodes, and how unknown warning codes are caught.

### 13.3. Justified suppression

Requiring a reason helps reviewers understand why a warning was bypassed. Change-management workflows may also require a ticket ID or owner.

### 13.4. Never suppress mandatory errors

Do not allow suppression to turn a safety violation or mandatory semantic error into an accepted program if doing so breaks the DSL contract. If exceptions are ever needed, they must use a strictly specified mechanism with proper authorization.

### 13.5. Tracking stale suppressions

A suppression may become unnecessary once the underlying code is fixed. The analyzer or a separate check can flag unused suppressions so teams clean up stale configuration.

## 14. Diagnostics in IDEs and Language Servers

IDEs require fast-updating, accurately positioned, interactive diagnostics. A widely used protocol is the Language Server Protocol (LSP), where a server pushes diagnostic lists to the client.

### 14.1. Publishing diagnostics

A language server typically analyzes files upon edits and publishes diagnostics tied to document URIs. Each diagnostic includes `range`, `severity`, `code`, `source`, and `message`.

### 14.2. Updating and clearing resolved errors

When a user edits a file, the server must publish the refreshed diagnostic set. Once an error is fixed, the old diagnostic must disappear from the editor. Never append new errors without replacing prior results.

### 14.3. Multi-file diagnostics

An error may stem from another module. The server can flag the location in the current file and link related information in the defining file. In large workspaces, manage diagnostic updates whenever dependencies change.

### 14.4. Code actions

The IDE can request code actions at a specific cursor range or diagnostic. The server returns options such as adding an import, fixing a typo, migrating an API, or inserting a required attribute.

### 14.5. Asynchronous diagnostics

Semantic analysis can take time. If the user keeps editing while analysis runs, stale results must never overwrite newer ones. Tag each analysis run with a document version or generation ID and publish results only if they still match.

## 15. Diagnostics in CLI, build, and CI

Not every DSL user works inside an IDE. CLI and CI workflows require both human-readable and machine-readable output.

### 15.1. Terminal formatting

A CLI can display:

```text
shipping.dsl:4:12: error DSL-SEM-021: Area 'NOII_THANH' was not found.
  4 |     area = NOII_THANH
    |            ^^^^^^^^^^
    = help: Check the area names declared in the registry.
```

File, line, column, and source snippet help users locate the exact spot.

### 15.2. Machine-readable formats

CI pipelines may require JSON, SARIF, or custom schemas for dashboard integration. Machine-readable output must preserve error codes, severities, locations, and related information.

### 15.3. Exit codes

The CLI must return clear exit codes. For example, fail the build when errors or promoted warnings exist. Printing "error" while exiting with code `0` can trick CI into treating a broken build as passing.

### 15.4. Result summaries

A build report can summarize counts of errors, warnings, and informational messages alongside detailed diagnostics. Summaries must never replace the locations and error codes needed to resolve issues.

### 15.5. Reproducible output

Given identical source, dependencies, and configuration, diagnostic ordering should be deterministic. This makes CI logs comparable and prevents spurious diffs in pull requests.

## 16. Preventing error cascades and duplicate diagnostics

One semantic error can block subsequent stages from reaching conclusions. Without controls, users receive overwhelming, unhelpful noise.

### 16.1. Distinguishing root errors from dependent errors

For instance, the name `khach_hnag` fails to resolve. Both `khach_hnag.ten` and `khach_hnag.ma` could generate follow-up errors. The system can report the root error once and mark dependent nodes as unresolved to avoid repeating the same failure.

### 16.2. Error symbols or unknown types

The compiler can use a dedicated symbol or type to represent an undetermined result. Downstream analyzers recognize that sentinel and refrain from emitting additional errors that are mere direct consequences of the earlier failure.

### 16.3. Deduplication

Two analyzers might report the same issue on the same source range. The collector can deduplicate entries based on code, location, and source, or merge them into a single diagnostic with linked details.

Never merge two distinct issues merely because they sit nearby. Deduplication must rely on diagnostic identity and semantics.

### 16.4. Capping message counts

A severely broken program can trigger thousands of diagnostics. Tooling can cap emitted messages, group them by file or analyzer, and report how many additional issues were omitted.

### 16.5. Keeping root causes prominent

When a root error spawns multiple secondary errors, prioritize displaying the root error first so users fix the underlying cause rather than chasing symptoms.

## 17. Warnings based on static analysis

Some warnings arise not from direct violations, but from analyzing program behavior or structure.

### 17.1. Unused declarations

Unreferenced declarations may indicate dead code. Analyzers should check entry points, public APIs, reflection, or plugin hooks before warning.

### 17.2. Unreachable rules

If a rule is always shadowed by a higher-priority rule, it may never take effect. Detecting this requires an accurate model of rule ordering and conditions.

### 17.3. Dead branches

If a condition can be proven always false, its branch cannot run. For conditions depending on runtime data, analyzers should avoid overconfident claims.

### 17.4. Shadowed declarations

A local variable may shadow an outer-scope name. Although valid, this can confuse readers when the two names carry distinct domain meanings.

### 17.5. Suspicious configurations

A zero timeout, infinite retries, or overly broad resource scopes can signal misconfiguration. Warnings should rely on documented rules or explainable heuristics.

### 17.6. Deprecated elements

When a feature is scheduled for removal, warnings should state the version of change, the replacement option, and any timeline to assist gradual migration.

## 18. Configuring and classifying diagnostics

A DSL project may need to adjust how warnings are displayed or enforced across development, testing, and production environments.

### 18.1. Default severity levels

Every rule should have a default severity published by the language team. Do not let individual analyzers pick severities arbitrarily without a shared policy.

### 18.2. Project-level overrides

Projects can promote or demote certain warnings as needed. Overrides should live in version-controlled configuration so all team members and CI enforce the same policy.

### 18.3. Checking profiles

Profiles can be defined such as:

- **Development:** surfaces more warnings and hints to support code improvement.
- **CI:** enforces strict severities, promoting critical warnings to errors.
- **Migration:** focuses on deprecated APIs and compatibility changes.
- **Editor:** prioritizes fast feedback, retaining helpful diagnostics while code is incomplete.

Exact profile names and levels vary by project. Ensure profiles never silently alter a program's meaning without being recorded in build configuration.

### 18.4. Scoped suppressions

Suppressions may apply to a line, declaration, file, or entire project. Broader scopes demand stronger justification and stricter governance.

### 18.5. Preserving diagnostic codes

Even when severity is overridden or a message is suppressed, the system should retain access to the original diagnostic code for reporting and trend tracking.

## 19. Comprehensive example: diagnostics for a delivery DSL

Suppose a domain model declares:

```text
enum DeliveryArea {
    NOI_THANH
    NGOAI_THANH
}

class ShippingPolicy {
    base_fee: Money<VND>
    area: DeliveryArea
    max_weight: Weight
}
```

A user writes:

```text
policy giao_hang {
    base_fee = "30000 VND"
    area = NOII_THANH
    max_weight = -5 kg
    retry_count = 3
}
```

Assume `base_fee` requires `Money<VND>`, `area` must belong to enum `DeliveryArea`, weight must be positive, and `retry_count` is not a declared model attribute.

### 19.1. Diagnostics emitted

| Illustrative code | Severity | Issue |
|---|---|---|
| `DSL-SEM-101` | Error | `String` is incompatible with `Money<VND>` |
| `DSL-SEM-102` | Error | Enum value `NOII_THANH` not found |
| `DSL-SEM-103` | Error | `max_weight` violates invariant requiring value > 0 |
| `DSL-SEM-104` | Error or warning | Undeclared attribute `retry_count`, depending on whether extensions are allowed |

### 19.2. Diagnostics with suggestions

For `NOII_THANH`, if `NOI_THANH` is the sole close match, the system can suggest renaming it. For `base_fee`, it can suggest using the literal `30000 VND` instead of a string. For `max_weight`, the message should state that the value must be positive and point to `-5 kg`.

### 19.3. Errors and warnings in the same program

Suppose the policy also uses a legacy rule that is deprecated yet still valid. The system can emit a warning for the deprecated rule alongside errors for invalidating issues. Users should clearly see that the warning is not the sole reason the build failed.

### 19.4. Build outcome

In strict build mode, the three errors definitely reject the program. The `retry_count` issue depends on the DSL contract: if all attributes must be pre-declared, it is an error; if the model permits extensible metadata, it may be valid or handled by a dedicated analyzer.

## 20. Testing warning and error systems

Diagnostics must be tested as part of the language contract. Verifying only that the compiler fails is insufficient; check diagnostic kind, location, and content.

### 20.1. Testing individual rules

For every semantic rule, prepare:

- Valid cases emitting no diagnostics.
- Violating cases emitting the exact expected error code.
- Warning-worthy cases emitting the right warning.
- Boundary cases verifying severity thresholds.

### 20.2. Testing source ranges

Verify that ranges accurately cover the relevant identifier, literal, operator, or declaration. Test Unicode text and multi-line spans.

### 20.3. Testing related information

For duplicate declarations, verify that the second declaration is the primary location and the first is linked. For relationship errors, verify that both reference endpoints are pointed to.

### 20.4. Testing severity policies

Test default warnings, promoted warnings-as-errors, scoped suppressions, and CI profiles. Identical source and configuration must yield deterministic results.

### 20.5. Testing error cascades

Create a root error that affects multiple downstream usages. Verify the system avoids flooding duplicate diagnostics and keeps the root error prominent.

### 20.6. Testing quick fixes

For each code action, verify the edit applies to the exact range and produces the expected valid semantics afterward. Never test only that a quick-fix button appears.

### 20.7. Testing CLI and CI

Verify output formatting, exit codes, diagnostic counts, and machine readability. Confirm builds fail whenever policy-designated errors occur.

### 20.8. Testing determinism and performance

Re-analyzing the same program repeatedly must emit identical diagnostics in stable order. On large files, high error counts, or deeply nested structures, the collector and analyzers must stay within reasonable resource limits.

## 21. Common mistakes

### 21.1. Treating every issue as an error

If unused variables and suboptimal phrasing are all marked as errors, users cannot tell mandatory violations apart from improvement tips. Severity must match real consequences.

### 21.2. Treating mandatory violations as warnings

A required yet missing reference must not be merely a warning if the runtime cannot resolve the target object. Doing so lets broken programs slip past builds.

### 21.3. Messages without locations

An error saying only "invalid model" forces users to hunt for the mistake. Always attach source ranges or corresponding model locations.

### 21.4. Relying on message prose

Tests and integrations should never identify error types by matching message wording. Rely on stable error codes and structured fields.

### 21.5. Emitting excessive cascading errors

One name-resolution failure can cause dozens of follow-on type errors. Track `unknown`/`error` states and link back to root causes.

### 21.6. Quick fixes that guess intent

Automatically renaming, converting types, or deleting settings without solid evidence can alter business semantics. Quick fixes should be previewable, verifiable options.

### 21.7. Overly broad suppressions

Disabling an entire analyzer to silence one warning hides critical errors. Scope suppressions by code and minimal region.

### 21.8. Mismatched severities between local and CI

If local environments ignore warnings while CI promotes them to errors without shared configuration, build outcomes become unpredictable. Share and version diagnostic configuration.

### 21.9. Treating warnings as certainty

Static analysis has limits. A condition that looks unreachable may depend on runtime data unknown to the analyzer. Phrasing should reflect certainty without overstating claims.

## 22. Principles for designing DSL diagnostics

A useful diagnostic system should be consistent from semantic rules through presentation.

### 22.1. Define severity by consequences

Determine whether the program still fulfills the language contract, can run safely, and requires user intervention before proceeding.

### 22.2. Assign every rule a stable code

Codes support tests, suppressions, CI, and documentation cross-links. Never reuse an old code for a different meaning.

### 22.3. Preserve locations and provenance

Every diagnostic should point to the relevant source span or model element. Use `relatedInformation` when multiple locations participate.

### 22.4. Tailor messages to domain users

Describe issues using DSL domain concepts, supplementing with types or internal names when needed. Keep terminology aligned with language documentation.

### 22.5. Control error cascades

Analyzers must recognize unresolved or errored nodes to avoid repeating the same root cause. The collector should support sensible merging and sorting.

### 22.6. Separate detection from acceptance policy

Analyzers detect problems; project configuration governs effective severity, suppression, and build gates. Separating the two lets the same rules serve both IDEs and CI.

### 22.7. Keep repair suggestions well-founded

Quick fixes should preserve meaning or clearly note options that alter behavior. Users must be able to preview and reject edits.

### 22.8. Support both humans and tooling

Diagnostics should provide both readable messages and machine-readable fields. Never force IDEs or CI to parse English prose to extract codes, locations, or severities.

## 23. Key terminology

| Term | Meaning |
|---|---|
| Diagnostic | Structured record describing an error, warning, or informational note |
| Error | Violation preventing the program from meeting validity requirements |
| Warning | Notable condition that does not necessarily invalidate the program |
| Information | Helpful details about analysis results or behavior |
| Hint | Suggestion to improve phrasing or configuration |
| Severity | Seriousness level of a diagnostic |
| Source Span / Range | Start and end position of the relevant region in source |
| Related Information | Additional locations or context linked to a diagnostic |
| Diagnostic Code | Stable identifier for an issue category |
| Quick Fix / Code Action | Repair edit suggested by tooling |
| Suppression | Mechanism to ignore a diagnostic within a defined scope |
| Warnings as Errors | Policy promoting some or all warnings to errors |
| Error Cascade | Chain of secondary errors triggered by a single root error |
| Deduplication | Removing or merging duplicate diagnostics |
| Semantic Analysis | Stage checking program meaning after parsing |
| Domain Validation | Checking domain-specific constraints and rules |
| LSP Diagnostic | Diagnostic format exchanged between a language server and an editor |

Warnings and errors form the primary interface between a semantic analyzer and DSL users. Errors must identify contract violations that disqualify a program; warnings must highlight risks or noteworthy conditions without overstating severity; information and hints help users understand or refine their code. When diagnostics carry stable codes, clear severities, exact source ranges, related information, and grounded fix suggestions, the same analysis results consistently serve IDEs, CLIs, CI pipelines, and governance tools.
