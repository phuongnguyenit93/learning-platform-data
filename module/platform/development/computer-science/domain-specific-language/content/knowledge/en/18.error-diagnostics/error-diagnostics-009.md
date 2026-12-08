# Error Codes and Severity Levels

In a DSL (*Domain-Specific Language*), tools routinely need to report when a program has invalid syntax, bad references, business-rule violations, or runtime issues. These structured notices are called **diagnostics**. Two central pieces of metadata in a diagnostic are its **error code** (*diagnostic/error code*) and **severity**.

The error code identifies an issue category so users, IDEs, documentation, and automation can reference it consistently. Severity indicates how serious the issue is and typically implies how the user should respond. For instance, a syntax error blocking parsing usually has severity `error`, whereas a deprecated construct still supported for now might be reported as a `warning`.

Error code and severity are related but not interchangeable. The code answers "What kind of issue is this?", while severity answers "How severely does this issue impact using the program?". One code can apply to many occurrences of the same problem, while severity may be configurable per project policy if the tool supports it.

## 1. Diagnostics in DSL tooling

A diagnostic is a structured record describing an issue or informational note detected in source code. It can be emitted by the lexer, parser, semantic analyzer, validator, compiler, formatter, or runtime.

For example, consider this DSL config:

```text
service "catalog" {
    replicas = 0
    region = "unknown-region"
}
```

The tool can detect:

- `replicas` must be a positive integer, yet its value is `0`.
- `region` is not in the list of supported system regions.

These two issues can have distinct codes because they belong to different domain rules. Both can share severity `error` if the program cannot be deployed with that configuration.

A diagnostic typically holds the following fields:

| Field | Meaning |
|---|---|
| `code` | Stable identifier of the issue category |
| `severity` | Seriousness or attention level |
| `message` | Concise user-facing description of the issue |
| `range` or `span` | Source location to highlight |
| `source` | Component emitting the diagnostic, e.g., parser or validator |
| `relatedInformation` | Related positions or supplemental info |
| `help` or `suggestion` | Remediation steps or applicable edits |
| `tags` | Additional tags such as deprecated or unnecessary |

Not every tool includes all of these fields. What matters is that the diagnostic format is clear enough for both humans and machines to consume.

## 2. What is an error code?

An error code is a concise, stable identifier for a diagnostic category. Examples:

```text
DSL1001: Unknown identifier 'customerId'
DSL2004: Expected closing brace '}'
DSL3012: Property 'replicas' must be greater than zero
```

These codes are illustrative examples. Each project must define its own code ranges, naming conventions, and meanings.

### 2.1. Codes identify the issue category

Message wording may evolve across versions, display languages, or contexts. Error codes let tools recognize the same issue category without parsing natural-language text.

For example, an IDE can recognize `DSL3012` as the rule governing `replicas` values and surface matching documentation or quick fixes.

### 2.2. Codes should not encode the entire message

Codes should be short, stable, and independent of specific phrasing. Do not invent a new code for every distinct bad value if they violate the exact same rule.

For example, these cases can share one code:

```text
replicas = 0
replicas = -1
replicas = 2.5
```

If all three violate the rule "`replicas` must be a positive integer", they can share code `DSL3012`, while the message states the actual value and specific reason.

### 2.3. Error codes vs. diagnostic instance IDs

An error code typically identifies an **issue type**, not uniquely one specific occurrence. A single file may contain multiple diagnostics with the same code if the rule is violated at multiple spots.

When tracking individual occurrences for IDE updates, a tool can compute a separate diagnostic instance ID from document, position, rule code, or analysis state. That ID has a different lifecycle from the public error code.

## 3. Designing an error code system

A well-designed coding scheme helps users look up rules quickly and helps maintainers support tools long-term.

### 3.1. Choosing a code format

Common formats include:

```text
DSL1001
PARSER-004
SEM-012
CFG203
```

A code can consist of:

- Product or language prefix, such as `DSL`.
- Functional group, such as `LEX`, `PARSE`, `TYPE`, `MODEL`.
- Sequential number within the group.

Examples:

```text
DSL-PARSE-0042
DSL-TYPE-0017
DSL-MODEL-0008
```

Structured codes let readers spot the issue area at a glance, though avoid making codes overly long or creating rigid classification boundaries. Every code must be documented in an official registry or guide.

### 3.2. Grouping codes by processing phase

A DSL can partition codes by detection phase:

| Group | Example prefix | Issue category |
|---|---|---|
| Lexical analysis | `LEX` | Invalid character or literal |
| Parsing | `PARSE` | Missing token, invalid grammar structure |
| Name resolution | `NAME` | Undefined or ambiguous name |
| Data types | `TYPE` | Type or operator incompatibility |
| Domain rules | `RULE` | Invariant or business condition violation |
| Configuration | `CONFIG` | Wrong or missing config value |
| Deprecation | `DEPR` | Legacy syntax or API scheduled for removal |
| Runtime | `RUN` | Error during program execution |

This is a reference layout. Projects may choose other groupings provided code scope and ownership are clear.

### 3.3. Number ranges and ownership

When using numeric codes, reserve ranges per group or module. Example:

| Hypothetical code range | Group |
|---|---|
| `1000–1999` | Lexer and tokens |
| `2000–2999` | Parser and grammar |
| `3000–3999` | Names, types, and semantic analysis |
| `4000–4999` | Domain rules and validation |
| `5000–5999` | Runtime and integration |
| `6000–6999` | Compatibility and deprecation warnings |

Never reuse a published code for a different meaning. If a rule is retired, mark the old code retired in the registry and retain its lookup history.

### 3.4. Codes stable across versions

Error codes may be referenced in:

- User guides and FAQs.
- IDE filters.
- Configurations promoting severity to error.
- CI scripts categorizing failures.
- Error reports and telemetry.
- Support ticketing systems.

If the same code changes meaning between versions, those integrations break or misclassify. Keep code meanings stable. If a rule changes fundamentally, issue a new code or clearly document the transition.

## 4. Diagnostic severity levels

Severity describes how serious or actionable a diagnostic is. A standard set includes:

1. `error` – defect making the program or an essential section invalid.
2. `warning` – potential bug, unintended behavior, or future risk, though tools can still proceed.
3. `information` – helpful info about how the tool interpreted or processed the program.
4. `hint` – minor suggestion for style, clarity, or simplification.

Some tools also define `fatal`, `critical`, `note`, `debug`, or `off`. These are not uniform across all DSLs; clearly define their ordering and semantics.

### 4.1. Error

`error` is used when the tool determines the program violates a mandatory rule or cannot proceed with a required operation.

Example:

```text
service "catalog" {
    replicas = "three"
}
```

If `replicas` must be an integer, a string value invalidates the config. The validator can emit:

```text
DSL-TYPE-0017 error: property 'replicas' expects Integer, found String
```

In strict compiler mode, an error fails compilation or validation. However, an IDE can still keep analyzing remaining lines to report additional diagnostics.

### 4.2. Warning

`warning` highlights a noteworthy issue that does not necessarily stop processing.

Example:

```text
service "catalog" {
    legacyNetworkMode = true
}
```

If `legacyNetworkMode` still works yet is outdated, the tool can emit:

```text
DSL-DEPR-0003 warning: 'legacyNetworkMode' is deprecated; use 'network.mode'
```

Warnings are commonly used for:

- APIs or syntax slated for removal.
- Values that can cause unintended behavior.
- Suboptimal yet valid configurations.
- Declarations likely never referenced.
- Compatibility or maintenance risks.

Use warnings selectively. Too many unimportant warnings train users to ignore critical ones.

### 4.3. Information

`information` provides helpful details without necessarily indicating an error or risk.

Example:

```text
DSL-INFO-0002 information: module 'analytics' was resolved from dependency version 2.1
```

This helps users confirm which module or setting the tool selected. Never use `information` for mandatory errors.

### 4.4. Hint

`hint` typically suggests minor improvements, such as shorter syntax or removing redundant elements.

Example:

```text
DSL-STYLE-0010 hint: parentheses around this expression are unnecessary
```

Hints may pair with quick fixes. Users can safely ignore them without affecting program validity.

### 4.5. Fatal or critical

Some tools use `fatal` or `critical` for severe failures halting the entire process, such as failing to read a startup config file or failing to load a required grammar.

If using `fatal`, distinguish it from normal `error`:

- `error`: the program or part of the input is invalid; the tool can continue analyzing to report more errors.
- `fatal`: the tool cannot meaningfully continue its current task.

Avoid defining too many similar severity levels unless they drive noticeably different behavior.

## 5. Severity levels and tool behavior

Severity is more than display color. It can govern exit codes, deployment gates, CI policies, or how IDEs render diagnostics.

A simple policy:

| Severity | Valid program? | Default CI | Typical display |
|---|---|---|---|
| Fatal | Cannot continue | Fails | Critical error notice |
| Error | Invalid under mandatory rules | Fails | Error highlight |
| Warning | Can continue with risk | Policy-dependent | Warning marker |
| Information | Not an error | Succeeds if no other errors | Info notice |
| Hint | Not an error | Succeeds | Subtle suggestion |

This table is an example policy. Every tool must document which severities fail validation.

### 5.1. Severity is not synonymous with exit code

An exit code is the outcome of a process or CLI command. Severity is a property of an individual diagnostic. One run can emit diagnostics across several severities while returning a single overall exit code.

Example:

```text
DSL-TYPE-0017 error: invalid property type
DSL-DEPR-0003 warning: deprecated property
DSL-STYLE-0010 hint: unnecessary parentheses

Process exit code: 1
```

Exit code `1` indicates validation failed because an error occurred, even though warnings and hints were also present. Tools must define explicit exit-code aggregation rules.

### 5.2. Warnings can become errors via configuration

A project may opt into strict mode where certain warnings are promoted to errors. For example, a team may forbid deprecated syntax on release branches.

```text
diagnostics {
    warningsAsErrors = ["DSL-DEPR-0003"]
}
```

This syntax is hypothetical. Distinguish the original severity emitted by the analyzer from the effective severity after applying configuration policies. This preserves the diagnostic's intrinsic nature while letting projects enforce custom quality gates.

### 5.3. Disabling or filtering diagnostics

A tool may allow suppressing specific codes:

```text
diagnostics {
    disabled = ["DSL-STYLE-0010"]
}
```

Suppression should be controlled and clearly scoped—by project, file, line, or block. Overly broad suppression risks masking real bugs.

## 6. Distinguishing severity from issue category

Severity expresses seriousness. **Category** (or **kind**) describes the subject area of the diagnostic. Store these two attributes separately.

Examples:

| Diagnostic | Category | Severity |
|---|---|---|
| Unrecognized character `@` | Lexical | Error |
| Name `Customer` does not exist | Name resolution | Error |
| Property `legacyMode` is deprecated | Compatibility | Warning |
| Unused import | Style/Usage | Hint or Warning |
| Selected dependency version 2.1 | Build/Resolution | Information |

One category can contain diagnostics of varying severities. For instance, a type warning might be a `warning` in lenient mode and an `error` in strict mode.

## 7. Designing messages tied to error codes

The error code identifies the rule; the message explains the concrete instance. A good message is clear, pinpoints the relevant element, and saves the user from guessing.

Poor message example:

```text
Invalid value.
```

Clearer message:

```text
DSL-RULE-0042 error: property 'replicas' must be an integer greater than 0; found 0
```

The second message states:

- Rule code: `DSL-RULE-0042`.
- Severity: `error`.
- Target element: `replicas`.
- Expected condition: integer greater than 0.
- Actual value: `0`.

### 7.1. Messages should describe the issue, not just repeat the code

Avoid messages like `Error DSL1001` because they give no clue what to fix. Codes are for lookup; messages are for contextual explanation.

### 7.2. Separate message templates from arguments

A good design stores a message template alongside arguments:

```text
code: DSL-RULE-0042
template: "property '{property}' must be greater than {minimum}; found {actual}"
arguments:
  property: replicas
  minimum: 0
  actual: 0
```

Renderers generate messages for terminals, IDEs, or docs. This supports localization and lets machines inspect arguments without parsing formatted text.

### 7.3. Remediation guidance and quick fixes

Diagnostics can add `help` or `suggestion`:

```text
DSL-DEPR-0003 warning: 'legacyNetworkMode' is deprecated
Help: replace it with 'network.mode'
```

If a safe automatic fix exists, provide a quick fix with a replacement range and new text. Do not suggest auto-edits when the tool lacks confidence that program meaning stays intact.

## 8. Source location and related information

A helpful diagnostic usually attaches to a concrete source location. Tools can store a *source span* containing file, start/end offsets, or line/column ranges.

Example:

```text
config.dsl:2:16: error DSL-RULE-0042: property 'replicas' must be greater than 0
    replicas = 0
               ^
```

Locations let IDEs underline the right slice and help users find where to edit.

### 8.1. Primary span

The primary span identifies the focal point of the issue. For type errors, highlight the mismatched value. For undefined names, highlight the identifier.

### 8.2. Related information

An issue can span multiple spots. For instance, duplicate variable declarations:

```text
let region = "asia"
let region = "europe"
```

The diagnostic at the second declaration can include the first declaration's location to explain the conflict. Related info does not have to be an independent diagnostic.

### 8.3. Errors without a source location

Some diagnostics originate outside source text, such as failing to load a plugin or connect to a service. Without an appropriate span, attach the diagnostic to the relevant config file or surface it at workspace/process level. Never invent misleading dummy locations.

## 9. Structured diagnostics and machine-readable formats

Terminals render diagnostics as text, while IDEs and CI usually require machine-readable formats.

An illustrative JSON representation:

```json
{
  "code": "DSL-RULE-0042",
  "severity": "error",
  "category": "domain-validation",
  "message": "property 'replicas' must be greater than 0; found 0",
  "source": "dsl-validator",
  "range": {
    "file": "config.dsl",
    "start": { "line": 2, "character": 16 },
    "end": { "line": 2, "character": 17 }
  }
}
```

Field names and coordinate conventions depend on the integration protocol. The snippet illustrates structured data, not a mandatory schema.

### 9.1. Why not output plain text strings only?

If CI classifies failures by grepping for `error` or scraping message sentences, changing display language breaks scripts. Separate `code` and `severity` fields allow stable automation.

### 9.2. LSP and IDEs

The Language Server Protocol (LSP) specifies how servers deliver diagnostics to editors. An LSP Diagnostic supports range, severity, code, source, message, tags, and related information.

One DSL server can deliver identical codes across many editors. Each IDE decides colors, underlines, and layout, while the server focuses on emitting accurate diagnostics.

### 9.3. Formats for CI

CI pipelines may require JSON, SARIF, or custom formats to aggregate findings across tools. Preserve separate code, severity, and source locations when exporting.

## 10. Severity across diagnostic phases

Each phase of a DSL pipeline emits diagnostics with distinct codes and severities.

```text
Source
  |
  v
Lexer
  |  LEX-xxxx
  v
Parser
  |  PARSE-xxxx
  v
Name / Type analysis
  |  NAME-xxxx, TYPE-xxxx
  v
Domain validation
  |  RULE-xxxx
  v
Code generation / Runtime
     GEN-xxxx, RUN-xxxx
```

Examples:

| Phase | Diagnostic | Typical severity |
|---|---|---|
| Lexer | Character outside token set | Error |
| Parser | Missing `}` | Error |
| Name resolution | Reference to undeclared name | Error |
| Type checking | Passing string to integer parameter | Error |
| Validation | Deprecated property | Warning |
| Validation | Unused import | Hint or Warning |
| Code generation | Backend lacks optional feature | Error or Warning per contract |
| Runtime | External service temporarily unresponsive | Error for that run; possibly retriable |

Severity should not be determined purely by detection phase. A parser issue is nearly always an error, whereas a runtime notice can be a warning if it is recoverable and execution continues properly as designed.

## 11. Error codes and severities in CLIs

A DSL CLI typically needs clear diagnostic presentation and severity filtering.

Example:

```text
$ dsl check config.dsl

config.dsl:2:16: error DSL-RULE-0042: property 'replicas' must be greater than 0; found 0
config.dsl:3:5: warning DSL-DEPR-0003: 'legacyRegion' is deprecated; use 'region'
config.dsl:8:1: hint DSL-STYLE-0010: remove the unused declaration 'oldEndpoint'

1 error, 1 warning, 1 hint
```

### 11.1. Exit codes

The CLI must specify clearly when a non-zero exit code is returned. A typical policy:

- At least one error or fatal: return failure code.
- Only warnings, information, or hints: return success, unless configuration treats warnings as failures.
- Zero diagnostics: return success.

Never derive exit codes arbitrarily from raw diagnostic counts without a documented policy.

### 11.2. Filtering by severity

The CLI can provide options such as:

```text
dsl check --min-severity warning config.dsl
```

This can display warnings and higher severities only. When filtering is supported, clarify whether it affects display only or also validation checks and exit codes.

### 11.3. Disabling specific codes

Example:

```text
dsl check --disable DSL-STYLE-0010 config.dsl
```

This option is useful when a hint clashes with project conventions. Still, tools should support repository-checked config files so all team members enforce the same policy.

## 12. Project-level severity policies

A rule has a default severity, yet projects may tune it per environment.

Example:

| Diagnostic | Default | Dev project | Release CI |
|---|---|---|---|
| Invalid syntax | Error | Error | Error |
| Undefined name | Error | Error | Error |
| Deprecated API | Warning | Warning | Error |
| Unused import | Hint | Hint | Warning |
| Non-standard formatting | Information or Hint | Hint | Warning if format enforced |

Such policies let teams tighten standards gradually without forcing immediate global rewrites.

### 12.1. Per-code configuration

Allowing per-code severity tuning prevents forcing teams to promote every warning to an error when only specific high-impact rules must be strictly enforced.

### 12.2. Per-scope configuration

Some projects permit exemptions per file or snippet. If supported, define precedence across global config, module config, and local suppressions.

### 12.3. Justified suppressions

When allowing inline diagnostic suppressions, require or encourage stating a reason:

```text
// diagnostic-disable DSL-DEPR-0003: compatibility with partner schema v1
legacyNetworkMode = true
```

This syntax is illustrative. Documented reasons help maintainers understand why an exemption exists and when it can be removed.

## 13. Error code lifecycle and versioning

Error codes must be governed as part of the tool's public interface. Once a code appears in docs, scripts, or configs, changing it impacts users.

### 13.1. Error code registry

A registry can track:

- Code.
- Short rule name.
- Long description.
- Default severity.
- Category.
- Owning component.
- Version introduced.
- Active or retired status.
- Documentation links and remediation guidance.

A registry prevents duplicate codes and enables automated reference documentation.

### 13.2. Never reuse retired codes

If `DSL-RULE-0042` once meant "`replicas` must be greater than 0", never reuse it for another error after removing the old rule. Users may still have suppressions or scripts matching the old code.

### 13.3. Changing messages

Messages can be improved without changing codes if rule meaning stays intact. For instance, wording can be clarified or translated into another language.

If a rule's fundamental meaning changes, consider allocating a new code or documenting the change clearly so external integrations do not misinterpret it.

### 13.4. Changing severities

Default severity may shift if risk is reassessed, yet doing so can cause previously passing CI builds to fail or vice versa. Document changes in release notes and give projects migration notice.

### 13.5. Retired and obsolete codes

Retired codes should retain a lookup entry or changelog note stating the last active version and replacement code if any. This helps users investigating historical logs or reading older docs.

## 14. Localization and message readability

Error codes should be stable and language-independent. Messages can be localized for users in various regions.

Example of the same diagnostic:

```text
code: DSL-RULE-0042
severity: error
messageId: property.range.invalid
arguments:
  property: replicas
  minimum: 1
  actual: 0
```

A Vietnamese renderer can display:

```text
Thuộc tính 'replicas' phải có giá trị ít nhất là 1; giá trị hiện tại là 0.
```

An English renderer can display:

```text
Property 'replicas' must be at least 1; found 0.
```

Scripts and IDEs should rely on code, severity, and structured arguments—never translated message text.

## 15. Security and sensitive data in diagnostics

Diagnostics can surface in terminals, CI logs, build reports, or issue trackers. Messages must never accidentally leak secrets.

Never include directly in messages:

- Passwords or access tokens.
- API keys.
- Unnecessary personal data.
- Sensitive internal paths or infrastructure details when recipients lack clearance.

Instead of printing a secret value, name the property or error category:

```text
DSL-CONFIG-0012 error: credential 'database.password' is missing or invalid
```

If detailed logging is required for troubleshooting, enforce access controls and mask sensitive values. High severity is never an excuse to dump raw source or secret credentials.

## 16. Comprehensive example: designing a diagnostic catalog

A service deployment DSL can define a registry such as:

| Code | Category | Default severity | Meaning |
|---|---|---|---|
| `DSL-LEX-0001` | Lexical | Error | Invalid character |
| `DSL-PARSE-0004` | Parsing | Error | Missing block closing brace |
| `DSL-NAME-0010` | Name resolution | Error | Identifier not found |
| `DSL-TYPE-0017` | Type checking | Error | Property value type mismatch |
| `DSL-RULE-0042` | Domain validation | Error | Invalid replica count |
| `DSL-DEPR-0003` | Compatibility | Warning | Deprecated property |
| `DSL-STYLE-0010` | Style | Hint | Unused declaration can be removed |
| `DSL-INFO-0002` | Resolution | Information | Dependency version selected |

Given file:

```text
service "catalog" {
    replicas = "three"
    legacyNetworkMode = true
    unusedEndpoint = "https://example.invalid"
}
```

The tool can emit:

```text
config.dsl:2:16: error DSL-TYPE-0017: property 'replicas' expects Integer, found String
config.dsl:3:5: warning DSL-DEPR-0003: 'legacyNetworkMode' is deprecated; use 'network.mode'
config.dsl:4:5: hint DSL-STYLE-0010: declaration 'unusedEndpoint' is not referenced

1 error, 1 warning, 1 hint
```

Validation exits with failure because of the error, while warnings and hints still appear so the user can clean them up too.

## 17. Guide for users encountering error codes

When encountering a diagnostic, users can follow this sequence:

1. Check severity to gauge impact.
2. Read the message to identify the affected element and violated condition.
3. Note the code to look up docs or search support resources.
4. Inspect the source location and related information.
5. Read remediation hints or apply a quick fix if available.
6. If unclear, consult the error code registry and include the tool version when filing an issue.

When submitting bug reports, attach the code, DSL tool version, minimal reproducible snippet, and full diagnostic message. Never send secrets or sensitive data in config samples.

## 18. Common mistakes

**Using messages as identifiers.** Messages evolve and get translated; tool integrations need stable codes.

**Minting new codes for every instance.** Codes identify rule types; locations and arguments describe individual occurrences.

**Inconsistent severity definitions.** If analyzers disagree on warning vs. error, CLI and CI results become unpredictable.

**Using warning for everything.** Excessive warnings erode user trust and cause real warnings to be ignored.

**Equating severity with exit code.** One run yields many diagnostics; exit codes are aggregated per CLI policy.

**Reusing retired codes.** Old scripts or suppression rules may inadvertently match a newly introduced rule.

**Failing to separate category and severity.** Issue subject and seriousness are orthogonal dimensions.

**Outputting plain strings only.** IDEs and CI need codes, severities, ranges, and structured fields for stable handling.

**Embedding secrets in messages.** Diagnostics get logged or shipped to external services; always mask sensitive data.

## 19. Takeaways

- A diagnostic is a structured record describing an error, warning, or info reported by DSL tooling.
- Error codes identify issue kinds; severity indicates seriousness or attention level.
- Codes must be stable, independent of wording, and never reused for different meanings.
- A common severity set is fatal, error, warning, information, and hint; exact semantics must be documented by the tool.
- Severity influences display, CI, exit codes, and deployment gates, yet is distinct from exit codes.
- Category describes the issue domain and should be stored separately from severity.
- Useful diagnostics need clear messages, source locations, related info, and fix hints where possible.
- Machine-readable formats let IDEs, LSPs, CI, and scripts process diagnostics without scraping prose.
- Registries and versioning keep error codes reliable across releases.
- Messages must avoid exposing passwords, tokens, and sensitive data.

## 20. Self-check questions

1. Which two distinct questions do error code and severity answer?
2. Why should error codes stay stable while messages can be updated or translated?
3. What data fields does a diagnostic typically carry?
4. Distinguish `error`, `warning`, `information`, and `hint` with DSL examples.
5. Why is severity not identical to CLI exit code?
6. How does category differ from severity?
7. Why should retired error codes never be reused for new rules?
8. How can a project promote warnings to errors via policy?
9. Why do IDEs and CI require structured diagnostics instead of plain message strings?
10. When a name is declared twice, how can a diagnostic use primary spans and related information?
11. What kinds of information should never appear in diagnostic messages or logs?
12. Propose an error coding scheme for the lexer, parser, type checker, and validator of a small DSL.
