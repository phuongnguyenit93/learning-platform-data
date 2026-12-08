# Error Documentation in a DSL

A Domain-Specific Language (DSL) needs more than easy-to-learn syntax and a reliable runtime. When users write source code, configurations, rules, or workflows, they also need to understand what went wrong when a program is invalid or cannot execute. A compiler may detect errors very accurately, yet if it only returns a line such as "parse failed", users still do not know where to fix the issue. Therefore, **error documentation** is a vital part of the language experience: it explains errors that may occur, how to identify them, common causes, how to fix them, and how to continue working.

Error documentation is a structured body of content describing diagnostics and failure modes of a DSL. It connects stable error codes to messages, source locations, context, causes, remediation steps, examples, and version information. This documentation may take the form of an error reference, a troubleshooting guide, stage-by-stage compiler/runtime guides, or contextual help directly inside an editor.

Good error documentation helps users resolve issues themselves, reduces support time, and establishes consistency across the compiler, runtime, API, CLI, and IDE. It also lets the development team evolve diagnostics in a controlled way: error codes and semantics are managed as part of the public contract rather than arbitrary message strings.

## 1. Role of Error Documentation

### 1.1. Helping Users Understand and Fix Errors

A helpful error needs to answer:
- What is invalid?
- Where did the error occur?
- Why did the system detect an error?
- What can the user do to fix it?
- Are there similar-looking valid cases?
- If it cannot be fixed immediately, how can the user proceed or gather more information?

A short message helps identify the problem, while error documentation explains it in depth and provides guidance for resolution.

### 1.2. Reducing Diagnosis Time

If each error has a stable code and a dedicated documentation page, users can search by code instead of guessing from a message that may change across versions or languages.

### 1.3. Supporting Multiple Tools

The same diagnostic can appear in:
- CLI.
- IDE or language server.
- Build pipelines.
- API responses.
- Runtime logs.
- Web consoles.
- CI reports.

A unified taxonomy and error code scheme enables tools to link to the same content.

### 1.4. Maintaining Consistent Behavior

When error codes, severities, and message structures are defined, the compiler and runtime are less likely to use different names for the same error.

### 1.5. Supporting DSL Beginners

Beginners often do not yet know how to distinguish lexical, syntax, type, and runtime errors. Error documentation can explain the detection phase, provide before/after examples, and point to foundational concepts to review.

### 1.6. Supporting Maintainers

Error documentation is also an internal engineering tool:
- Clarifies validator semantics.
- Helps reviewers understand why a diagnostic is emitted.
- Discourages arbitrary error code changes.
- Serves as a basis for regression tests.
- Supports issue triage and support ticket analysis.

## 2. Errors, Exceptions, and Diagnostics

### 2.1. Error

An error is a state or condition indicating an operation cannot complete according to contract. Examples include source violating grammar, a missing field, a caller lacking permission, or an unavailable database.

### 2.2. Exception

An exception is a technical mechanism used by an implementation to propagate or represent an abnormal situation. Not every exception should be displayed directly to users.

For example, a database connection failure may raise an internal SQLException, yet the API should translate it into a diagnostic or error response with a stable code.

### 2.3. Diagnostic

A diagnostic is a structured record describing a problem or warning in source or during processing. It typically contains:
- Code.
- Severity.
- Message.
- Source span.
- Related locations.
- Context.
- Suggested fix.
- Documentation reference.

### 2.4. Warnings and Errors

A warning alerts about potentially undesirable behavior without necessarily preventing the program from running. An error usually causes compilation, validation, or execution to fail. Severities must have clear semantics.

### 2.5. Diagnostics Are Not Stack Traces

Stack traces serve implementation debugging. DSL users usually need business-level messages, source locations, and fixes. Stack traces may be recorded in internal logs, but should not be returned directly to clients or shown by default.

### 2.6. Recoverable Errors

Some errors allow continuation:
- The lexer skips an invalid character and resumes at a delimiter.
- The parser resynchronizes at a semicolon.
- A batch validator returns per-record errors.
- The runtime skips an optional rule per policy.

Documentation must clearly state which errors halt processing and which are recoverable.

## 3. Classifying Errors by DSL Stage

### 3.1. Encoding and Source Loading Errors

Occur before or while reading source:
- Unsupported encoding.
- File not found.
- Missing read permission.
- Source too large.
- Invalid include path.
- Truncated or incomplete file.

### 3.2. Lexical Errors

The lexer cannot recognize a character sequence as a valid token:
- Unsupported character.
- Unclosed string.
- Invalid escape sequence.
- Malformed numeric literal.
- Unterminated comment.

### 3.3. Syntax Errors

The parser receives a token stream but cannot build a structure matching the grammar:
- Missing brace/parenthesis.
- Missing keyword.
- Wrong component order.
- Incomplete expression.
- Extra separator.

### 3.4. Semantic Errors

The syntactic structure is valid, yet the meaning is invalid:
- Reference to an undeclared variable.
- Calling a nonexistent function.
- Field absent from a type.
- Two branches returning incompatible types.
- Rule containing an unreachable state.

### 3.5. Type-Checking Errors

Expressions use incompatible types:
- Comparing Boolean with Money.
- Assigning String to Integer.
- Passing an argument of the wrong type.
- Mixing incompatible units.
- Using a nullable value as non-nullable.

### 3.6. Validation Errors

The model or payload violates constraints:
- Missing required field.
- Value out of range.
- String exceeding max length.
- Unsupported enum value.
- Invalid data relationship.

### 3.7. Compilation and Code Generation Errors

A program may pass parsing and type checking yet fail to generate an artifact:
- Backend does not support an IR node.
- Incompatible target platform.
- Unresolved dependency.
- Code generation failure.
- Artifact exceeds size limits.

### 3.8. Runtime Errors

Appear only when the program executes:
- Division by zero.
- Referenced data does not exist.
- Timeout.
- Resource limit exceeded.
- External service unavailable.
- Plugin failure.
- Invalid state transition.

### 3.9. Authorization and Security Errors

Examples:
- Caller lacks permission to invoke a function.
- Resource belongs to another tenant.
- Capability not granted.
- Invalid plugin signature.
- Runtime rejects a dangerous operation.

### 3.10. Deployment and Packaging Errors

Examples:
- Invalid package manifest.
- Incompatible plugin version.
- Missing runtime dependency.
- Checksum mismatch.
- Missing environment configuration.
- Incomplete migration.

## 4. Designing a Taxonomy and Error Codes

### 4.1. Why Are Error Codes Needed?

Messages can be rewritten, translated, or adjusted for clarity. Stable error codes enable:
- Looking up documentation pages.
- Writing wording-independent tests.
- Aggregating statistics by error type.
- Linking support tickets.
- Maintaining compatibility between CLI and IDE.

### 4.2. Code Structure

A system can use prefixes by subsystem and error group:

~~~text
DSL-LEX-001   Invalid character
DSL-PARSE-004 Missing closing parenthesis
DSL-TYPE-012  Incompatible argument type
DSL-RUN-003   Execution time exceeded
DSL-AUTH-002  Unauthorized resource access
~~~

This format is only an example. What matters is that codes are unique, stable, and follow allocation rules.

### 4.3. Namespaces

Namespaces can be divided by:
- LEX: lexer.
- PARSE: parser.
- NAME: name resolution.
- TYPE: type checking.
- VALID: validation.
- COMPILE: compiler/backend.
- RUN: runtime.
- API: API contract.
- AUTH: authorization.
- PKG: packaging/deployment.

Do not create overly granular prefixes if they make the taxonomy hard to manage.

### 4.4. Never Reuse Codes

A published code should not have its meaning changed for a different error. If a diagnostic is removed, keep the code in retired or reserved status so history and tools do not misinterpret it.

### 4.5. Error Codes and Severity

Severities typically include:
- Error.
- Warning.
- Information.
- Hint.

Severity may vary by context, but the code must retain stable semantics. For example, a warning in the editor might be elevated to an error under strict build mode; this must be documented clearly.

### 4.6. Error Codes Are Not Messages

Do not embed the entire message text into the code. The code is an identifier; the message is a human explanation. Do not use message text as an API key because wording can change.

### 4.7. Error Registry

Maintain a central registry containing code, title, subsystem, default severity, introduced version, deprecated version, owner, and documentation URL or slug.

## 5. Structure of an Error Documentation Page

An error reference page should follow a consistent layout.

### 5.1. Title and Code

Display the code and short title:
- DSL-PARSE-004 — Missing closing parenthesis.

### 5.2. Sample Message

Show the actual message users see, including location:
~~~text
policy.dsl:12:5: error DSL-PARSE-004:
Expected ')' to close this expression.
~~~

### 5.3. Meaning

Explain what the error indicates in clear language without merely repeating the message verbatim.

### 5.4. Common Causes

List likely causes. Distinguish certain causes from possibilities that need investigation.

### 5.5. How to Fix

Provide concrete steps in order:
1. Open the file and navigate to the reported location.
2. Inspect the open construct.
3. Add the missing delimiter or fix the expression.
4. Re-run the validator.

### 5.6. Invalid Example

~~~text
when (order.total >= 100000
then fee = 0
~~~

### 5.7. Valid Example

~~~text
when (order.total >= 100000)
then fee = 0
~~~

### 5.8. Version Notes

State the version where the error was introduced, any message or behavior changes, and affected versions.

### 5.9. Related Links

Link to:
- Grammar reference.
- Construct tutorial.
- Type system guide.
- Troubleshooting.
- Release notes or migration guide.

### 5.10. When to File a Bug

If the error persists after following the guide, ask users to provide the error code, DSL version, tool version, a source snippet stripped of sensitive data, and reproduction steps.

## 6. Writing Helpful Error Messages

### 6.1. Describe What the System Expected

Messages should state the expected token, type, or condition:
~~~text
Expected ')' after the condition.
~~~

Better than a generic statement:
~~~text
Invalid syntax.
~~~

### 6.2. Provide Exact Locations

Prefer underlining the relevant span. If an error is detected later, add a related location pointing to where the construct started.

### 6.3. Use DSL Terminology

Use keyword, field, and type names that users see in source. Avoid exposing internal class or method names.

### 6.4. Do Not Overstate Certainty

If the compiler does not know the exact cause, use phrasing like "The expression may be missing..." instead of asserting a single cause.

### 6.5. Conditional Fix Suggestions

Suggested fixes should appear only when the system has sufficient evidence. A wrong quick fix can alter semantics.

### 6.6. Avoid Overly Long Messages

Inline messages should be concise. Deep explanations, examples, and multiple causes belong on the linked documentation page.

### 6.7. Distinguish Expected and Actual

Example:
~~~text
Expected Integer but found String.
Field: order.quantity
~~~

Expected/actual details help users understand type mismatches faster.

### 6.8. Do Not Blame the User

Messages should describe the issue in source or context without judgmental phrasing like "You wrote this incorrectly".

### 6.9. Do Not Expose Implementation Details

Never return SQL queries, stack traces, internal filesystem paths, secrets, connection strings, or sensitive class names in public messages.

## 7. Source Locations and Diagnostic Spans

### 7.1. File, Line, and Column

Error documentation must explain location conventions:
- Are lines 1-based or 0-based?
- Are columns 1-based or 0-based?
- Are offsets counted in bytes, UTF-16 units, or code points?
- What tab width is used for display?

### 7.2. Primary Span

The primary span points directly to the offending location. It should be tight enough for users to see where to look.

### 7.3. Related Spans

An error may involve two locations. For instance, a duplicate declaration needs to highlight both the new declaration and the prior declaration.

### 7.4. EOF Diagnostics

When a closing brace is missing at the end of a file, the location may be a zero-width EOF. Documentation should explain that the error was detected where the parser needed the next token.

### 7.5. Generated Source and Source Maps

If the DSL is preprocessed or uses includes, diagnostics must point to the original file or provide mapping. Documentation must state whether displayed positions refer to generated source or author-written source.

### 7.6. Unicode

The offset of a Unicode character can differ between UTF-8 bytes and UTF-16 code units. If users report shifted positions, identify which tool is rendering the diagnostic and its offset unit.

## 8. Lexer Errors and How to Document Them

### 8.1. Invalid Character

Sample code: DSL-LEX-001.

Explain:
- The character is not part of the valid token character set at that position.
- Check encoding, characters copied from documents, or visually similar Unicode characters.
- If the character is needed, consult the identifier or string grammar.

### 8.2. Unterminated String

Sample code: DSL-LEX-002.

Causes:
- Missing closing quote.
- An escape altered how the lexer sees the delimiter.
- Multiline strings are not supported.

Fixes:
- Close the string.
- Use a valid escape sequence.
- Switch to multiline syntax if supported by the DSL.

### 8.3. Invalid Escape

Sample code: DSL-LEX-003.

Documentation must list valid escapes and provide before/after examples, rather than merely saying "invalid escape sequence".

### 8.4. Invalid Numeric Literal

Sample code: DSL-LEX-004.

State supported number formats, exponents, underscores, decimal separators, and limits. Distinguish lexical format errors from overflow when converting to a numeric type.

### 8.5. Unterminated Comment

Sample code: DSL-LEX-005.

Indicate where the comment started, the required closing delimiter, and whether nested comments are supported.

### 8.6. Unicode Identifier Errors

Explain allowed character classes, normalization policy, and how to replace invalid characters with valid names.

## 9. Parser and Syntax Errors

### 9.1. Unexpected Token

Documentation must explain which token appeared, which token group the parser expected, and an example of valid structure.

### 9.2. Missing Delimiter

For example missing ), ], }, or comma. Indicate where the construct began and where the parser detected the missing delimiter.

### 9.3. Missing Keyword

If a block requires when or then, explain component ordering and show a correct example.

### 9.4. Unexpected End of File

Usually caused by an incomplete block, string, or expression. Documentation should link to the page for the corresponding construct.

### 9.5. Ambiguous Syntax

If the grammar cannot determine how to parse an input, explain precedence or require parentheses to disambiguate.

### 9.6. Error Recovery

In an editor, the parser may continue after an error to surface multiple diagnostics. Documentation should distinguish the primary diagnostic from cascading errors caused by recovery.

### 9.7. Quick Fixes

If a closing delimiter can be inserted automatically, describe how to preview and apply it. Do not silently alter source without user confirmation per editor policy.

## 10. Name Resolution and Semantic Errors

### 10.1. Unknown Identifier

Sample code: DSL-NAME-001.

The message should state the symbol name and scope:
~~~text
Unknown field 'totla' on type Order.
Did you mean 'total'?
~~~

Show fuzzy-match suggestions only when confidence is sufficiently high.

### 10.2. Undefined Variable

Indicate where it is used, the current scope, and how to declare it or pass it as a parameter.

### 10.3. Duplicate Declaration

Highlight both the duplicate declaration and the original declaration. Explain uniqueness rules and applicable scope.

### 10.4. Unknown Function

Display the function name, namespace, and matching overload list if safe to expose.

### 10.5. Invalid Member Access

Explain the receiver type and the missing member. For example customer.address.zipCode if Address has no zipCode field.

### 10.6. Unreachable Rule

If the analyzer detects a rule that can never run because an earlier rule covers all conditions, explain the conflicting conditions and how to reorder or adjust the rules.

### 10.7. Circular Dependency

Identify the symbols or modules forming the cycle, how to trace the dependency path, and ways to break the cycle.

## 11. Type-Checking Errors

### 11.1. Type Mismatch

Sample code: DSL-TYPE-001.

~~~text
Expected Integer but found String.
Expression: order.quantity
~~~

Documentation should indicate:
- Expected type.
- Actual type.
- Location.
- Supported conversions if any.
- Why implicit conversion did not occur.

### 11.2. Argument Count Mismatch

Show the function signature, expected argument count, and actual count. With overloads, point to close candidates.

### 11.3. Nullability Violation

Explain why a potentially null value was used where non-null is required. Suggest a null check or a default with clear semantics.

### 11.4. Unit Mismatch

For example adding Money VND with Money USD or comparing meters with kilograms. State expected units and valid conversions if any.

### 11.5. Generic Type Mismatch

Explain the inferred type parameter and the unsatisfied constraint. Avoid displaying only cryptic internal type names.

### 11.6. Ambiguous Overload

List matching overloads and ask the user to specify the type or conversion explicitly. Never pick an overload arbitrarily.

### 11.7. Conversion Failure

Distinguish conversions that are allowed by type rules yet fail on a specific runtime value from conversions that are invalid in the type system itself.

## 12. Validation and Payload Errors

### 12.1. Required Field Missing

State the field path, schema, and how to supply the field. Distinguish missing from null if the API gives them separate semantics.

### 12.2. Value Out of Range

Display the constraint and actual value when non-sensitive:
~~~text
Field 'quantity' must be between 1 and 1000.
Received: 0.
~~~

### 12.3. Invalid Enum

List supported values if the list is non-sensitive and reasonably sized.

### 12.4. Invalid Format

State the expected format, such as ISO date format, identifier syntax, or currency code.

### 12.5. Cross-Field Validation

If startDate must precede endDate, identify both fields and the violated relationship rather than highlighting only the second field.

### 12.6. Unknown Field

Explain whether the schema is strict or lenient. If a similarly named field exists, suggest the proper spelling.

### 12.7. Schema Version Mismatch

State the required schema version, supplied version, and migration path.

## 13. Runtime and External Dependency Errors

### 13.1. Runtime Failures

Documentation must distinguish errors caused by source, runtime data, resources, or external dependencies. The same source may succeed with different inputs.

### 13.2. Division by Zero

State the expression, location, and data condition causing division by zero. Fixes may include a guard or business-specific zero handling.

### 13.3. Missing Runtime Data

If a field or record is absent from context, state the data key, expected source, and how to provide it. Do not expose sensitive data.

### 13.4. Timeouts

State the timed-out operation, current limit, and how to inspect the query or expression. Do not encourage raising timeouts indefinitely.

### 13.5. Resource Limits

Explain CPU, memory, recursion, query row, or output size limits. Provide ways to reduce complexity or split workloads.

### 13.6. External Service Unavailable

State the logical dependency, request/correlation ID, and retry policy. Distinguish transient failures from configuration or authorization errors.

### 13.7. Plugin Failures

State plugin ID and version, extension point, lifecycle phase, and how to check compatibility. Do not show secrets or internal stack traces by default.

### 13.8. Non-Deterministic Failures

If outcomes depend on time, concurrency, or external state, instruct users to collect timestamps, policy versions, and correlation IDs for reproduction.

## 14. Authorization and Security Errors

### 14.1. Permission Denied

Explain the denied action and resource without leaking information the caller is unauthorized to see.

### 14.2. Tenant Boundaries

Do not disclose whether a resource exists in another tenant. Messages can use generic wording and a correlation ID for support investigation.

### 14.3. Capability Unavailable

State the required capability and how administrators grant it per policy. Never suggest disabling security controls to bypass errors.

### 14.4. Injection Rejected

If the runtime rejects an unsafe expression or query structure, explain which input is disallowed and how to use parameters or supported APIs.

### 14.5. Signature or Package Trust Failures

State the package identity, version, and verification type that failed. Never instruct users to bypass signature validation in production.

### 14.6. Security-Sensitive Diagnostics

Public messages must not reveal:
- Stack traces.
- Full SQL or commands.
- Secrets/tokens.
- Internal paths.
- Internal hostnames.
- Personal data.
- Guard details that could help bypass controls.

## 15. API and CLI Errors

### 15.1. Error Response Schema

APIs should use a consistent structure:
~~~json
{
  "type": "https://docs.example.invalid/errors/validation",
  "title": "Payload validation failed",
  "status": 400,
  "code": "DSL-VALID-002",
  "detail": "One or more fields do not satisfy the schema.",
  "correlationId": "req-902",
  "errors": [
    {
      "field": "order.quantity",
      "code": "MINIMUM_VALUE",
      "message": "Quantity must be at least 1."
    }
  ]
}
~~~

### 15.2. HTTP Status and DSL Error Codes

HTTP status describes the protocol error class. The DSL error code describes the specific problem. Do not rely on HTTP status as the sole error code.

### 15.3. CLI Exit Codes

A CLI can distinguish:
- Source/compile errors.
- Runtime errors.
- Configuration errors.
- Authentication/authorization errors.
- Internal failures.

Documentation must list stable exit codes and how to use them in CI.

### 15.4. Machine-Readable Output

JSON diagnostic output helps IDE and CI integration. The output schema must be versioned and include examples.

### 15.5. Correlation IDs

When an error involves a server, return a correlation ID so users can share it with support. IDs must not contain sensitive information.

### 15.6. Retry Guidance

Recommend retries only for transient errors. Validation, type mismatches, or permission denied errors are generally not solved by retrying.

## 16. Troubleshooting Guides

### 16.1. Organizing by Symptoms

Users often search by what they observe:
- File fails to parse.
- Field not found.
- Type mismatch.
- Rule does not fire.
- Runtime timeout.
- Plugin fails to load.
- API returns 400 or 403.

Troubleshooting pages can link to multiple related error codes.

### 16.2. Decision Trees

Example when a rule produces no result:
1. Did the source compile successfully?
2. Are there diagnostics or warnings?
3. Was the rule activated?
4. Does the input contain all required fields?
5. Is the condition correct?
6. Is there a conflict resolver?
7. Did the runtime hit a dependency or permission error?

### 16.3. Distinguishing Errors from Valid Outcomes

No rule matching can be a valid outcome if the policy defines no-match. Do not present it as a runtime error if it is expected behavior.

### 16.4. Collecting a Reproduction

Guide users to create a minimal reproduction:
- Small DSL snippet.
- Anonymized input.
- DSL/compiler/runtime version.
- Command or API request.
- Expected and actual results.
- Correlation ID if available.

### 16.5. Never Request Secret Data

Do not ask users to send tokens, passwords, production data, or files containing personal data. Explain how to redact before sharing.

## 17. Website or Help Center Organization

### 17.1. Error Reference Index

The index page can group errors by subsystem and support searching by code.

### 17.2. Per-Code Pages

Each code should have a stable URL, for example:
~~~text
/docs/errors/DSL-TYPE-001
~~~

If a URL changes, add a redirect or retain an alias.

### 17.3. Stage-Based Pages

Learners can follow stages:
- Source loading.
- Lexing.
- Parsing.
- Semantic analysis.
- Type checking.
- Compilation.
- Runtime.
- Deployment.

### 17.4. Search

Search should match codes, message fragments, keywords, subsystems, and versions. Error codes must be indexed accurately.

### 17.5. Navigation

Error messages in the IDE or CLI can open the corresponding page. Documentation pages should include breadcrumbs to related topics and lessons.

### 17.6. Version Selector

Error documentation must match the DSL version. Users on older versions must not be directed to fixes that only apply to newer releases.

### 17.7. Offline Documentation

For air-gapped environments, error references can be bundled with the toolchain or provided as offline HTML/Markdown.

## 18. Localization and Message Language

### 18.1. Stable Codes, Localized Messages

Codes stay stable; messages and documentation can be translated. Tests should assert on codes and structured fields rather than translated strings.

### 18.2. Translation Keys

Keys such as DSL.TYPE.MISMATCH can manage message catalogs. Internal keys do not need to be public error codes.

### 18.3. Terminology Glossary

Maintain a glossary for terms such as token, expression, scope, type, runtime, and capability so translations stay consistent.

### 18.4. Message Interpolation

Placeholders need clear types and formats. For instance, expectedType and actualType should not be concatenated blindly into sentences in ways that break grammar in other languages.

### 18.5. Fallback Locale

If a translation is missing, fall back to the published default locale. Never let a missing translation drop a diagnostic or cause a crash.

### 18.6. Documentation Translation

Translations must track versions and update status. Display sync dates or warnings when a translation lags behind the original.

## 19. Versioning and Lifecycle of Error Documentation

### 19.1. Error Code Registry Versions

The registry should be versioned alongside the product or specification. Track newly added, deprecated, and retired codes.

### 19.2. Changing Messages

Wording can be improved without changing the code if semantics remain unchanged. However, messages are part of UX and may be snapshot-tested; note major wording changes in release notes.

### 19.3. Changing Semantics

If a code begins describing a different condition, allocate a new code or provide clear migration guidance. Never silently change meaning.

### 19.4. Deprecation

If a diagnostic is no longer emitted, mark it retired in the registry and retain its old page so users on older versions can still look it up.

### 19.5. Version-Specific Docs

Each release must link to the matching error reference. You can provide /latest and /version/4.x, but /latest should not be the only link emitted in diagnostics from older artifacts.

### 19.6. Release Notes

List:
- New error codes.
- Fixed diagnostics.
- Severity changes.
- New quick fixes.
- Removed error behaviors.
- Migration actions.

## 20. Process for Creating and Maintaining Error Documentation

### 20.1. From the Diagnostic Registry

Generate error pages from a standardized registry schema to avoid missing codes or owners. Indexes and reference tables can be generated automatically.

### 20.2. Documentation Template

Every page should use a uniform template:
- Code and title.
- Severity.
- Affected versions.
- Sample message.
- Meaning.
- Causes.
- Resolution.
- Valid/invalid examples.
- Related diagnostics.
- Issue reporting instructions.

### 20.3. Syncing with Implementation

When adding a diagnostic in code, pull requests should update:
- Registry.
- Message catalog.
- Tests.
- Documentation.
- Release notes if needed.

### 20.4. Documentation Tests

Verify:
- Every public code has a page.
- Every page references an existing code.
- No broken URLs.
- Code samples parse or fail as expected.
- Complete version metadata.

### 20.5. Ownership

Each diagnostic group needs an owner or team responsible for updates when semantics change.

### 20.6. Review

Content review needs a developer who understands the diagnostic and a technical writer or someone skilled at explaining issues to users. Domain errors also require domain experts.

### 20.7. Feedback Loop

Track zero-result searches, recurring support tickets, and frequently misunderstood diagnostics. Update documentation based on real issues.

## 21. Metrics for Evaluating Error Documentation Quality

### 21.1. Time to Resolution

Time from when a user encounters an error until they resolve it. Can be measured via support workflows or user studies.

### 21.2. Self-Service Resolution

Proportion of issues solved via documentation without support. Measure carefully so user abandonment is not mistaken for self-service resolution.

### 21.3. Search Success

Rate of finding the right page by error code or message fragment.

### 21.4. Documentation Coverage

Percentage of public diagnostics with reference pages, examples, and resolution steps.

### 21.5. Diagnostic Quality

Survey clarity, location accuracy, and usefulness of suggested fixes.

### 21.6. Staleness

Track pages untouched across multiple releases or code samples that no longer run.

### 21.7. Metrics Require Interpretation

A drop in error counts does not necessarily prove better documentation; users might simply be using a feature less. Combine telemetry, feedback, and qualitative reviews.

## 22. End-to-End Example: Documentation for Type Mismatch

### 22.1. Diagnostic

~~~text
policy.dsl:8:17: error DSL-TYPE-001:
Expected Money but found Integer.
Expression: order.total + 100
~~~

### 22.2. Meaning

The expression is adding a Money value and an Integer. The DSL does not automatically infer a currency unit for an integer.

### 22.3. Causes

- Literal is missing a currency unit.
- Field has a different type than the author expected.
- Input data was declared with an incorrect schema.
- A conversion was omitted from the expression.

### 22.4. How to Fix

If 100 represents VND currency, create a Money value with an explicit unit:

~~~text
order.total + 100 VND
~~~

If 100 is a quantity or another value, do not add it directly to Money; use an operation suited to the domain model.

### 22.5. Valid Example

~~~text
order.total + 100 VND
~~~

### 22.6. Invalid Example

~~~text
order.total + 100
~~~

### 22.7. Tests

- Expected type Money, actual Integer.
- Diagnostic code DSL-TYPE-001.
- Span points to literal 100 or the full expression per contract.
- Message is locale-independent.
- Documentation link opens the exact code page.

## 23. End-to-End Example: Runtime Error

### 23.1. Diagnostic

~~~text
policy.dsl:15:9: error DSL-RUN-003:
Evaluation exceeded the configured time limit.
Correlation ID: eval-701
~~~

### 23.2. Meaning

Evaluation did not complete within the configured time limit. This may result from a complex expression, an expensive query, or a slow external dependency.

### 23.3. Possible Causes

- Rule contains many iterations or recursion.
- Query lacks a selective filter.
- Plugin calls a slow external service.
- Runtime quota is lower than the workload requires.

### 23.4. How to Investigate

1. Look up the evaluation using the correlation ID.
2. Identify the active phase and function.
3. Inspect the query plan or execution trace if permitted.
4. Check input size and rule revision.
5. Compare against timeout policies.
6. Optimize the expression or dependency.

### 23.5. What Not to Do

Do not increase timeouts indefinitely or disable resource limits as a default fix. If a workload genuinely requires more time, evaluate appropriate quotas and architecture.

## 24. Common Mistakes When Writing Error Documentation

### 24.1. Repeating the Message Only

A page that merely repeats "Invalid syntax" does not help users understand or fix the issue. Causes, examples, and resolution steps are needed.

### 24.2. No Error Codes

With only message text, users struggle to search and tests become fragile to wording changes.

### 24.3. Changing Codes Arbitrarily

Reusing or redefining codes breaks links, dashboards, and automation.

### 24.4. Overly Generic Guidance

"Check your configuration" is not enough. Specify key names, formats, expected values, and how to verify.

### 24.5. No Examples

Invalid and valid examples help learners spot differences faster than abstract descriptions.

### 24.6. Wrong Fix Suggestions

Quick fixes must not be offered if they could alter semantics. State assumptions or ask the user to confirm.

### 24.7. Mixing User Errors and System Errors

Syntax errors differ from internal failures. Clear classification lets users know whether to edit source or contact support.

### 24.8. Exposing Sensitive Information

Do not put stack traces, secrets, queries, or internal paths into public documentation or messages.

### 24.9. Unversioned Documentation

Users on older versions may attempt fixes that do not exist in their toolchain. Always state affected versions.

### 24.10. Untested Examples

Code samples may have syntax errors or stop running. Automate example validation whenever feasible.

## 25. Process for Building Error Documentation

A practical process:
1. **Collect diagnostics:** inventory codes from lexer, parser, semantic analyzer, runtime, API, and packaging.
2. **Standardize taxonomy:** group by subsystem, severity, and stage.
3. **Design registry:** code, title, meaning, owner, version, and documentation slug.
4. **Define diagnostic schema:** message, span, related locations, context, and suggested fix.
5. **Write pages using template:** meaning, causes, resolution, examples, and related links.
6. **Link from tools:** CLI, IDE, API, and build reports open the right page.
7. **Check security:** redact secrets and avoid exposing implementation details.
8. **Check versions:** content matches DSL/compiler/runtime versions.
9. **Automate checks:** links, code samples, registry coverage, and schema.
10. **Review with users:** technical writer, developer, and domain expert.
11. **Track effectiveness:** search success, support tickets, and time to resolution.
12. **Update per release:** add, update, deprecate, or retire codes in a controlled manner.

## 26. Self-Assessment Questions

1. How do error, exception, and diagnostic differ?
2. Why should error codes remain stable while messages may change?
3. Which stages in the DSL pipeline can emit diagnostics?
4. What sections should an error documentation page contain?
5. How do primary spans and related spans differ?
6. How do you write concise yet helpful messages?
7. Why should stack traces not be shown to DSL users?
8. What distinct roles do HTTP status codes and DSL error codes play?
9. How should error documentation handle localization and versioning?
10. How do you keep the registry, implementation, tests, and docs synchronized?
11. Which metrics help evaluate self-service issue resolution?
12. Why should code samples in an error reference be validated automatically?

## Conclusion

Error documentation is part of a DSL's contract and user experience. It must explain diagnostics by processing stage, provide stable error codes, clear messages, accurate source locations, likely causes, remediation steps, and before/after examples. Errors across lexing, parsing, semantics, types, validation, runtime, authorization, APIs, and deployment need consistent classification.

An error registry, documentation template, version policy, and release-aligned update process allow the compiler, runtime, CLI, IDE, and help center to share a common interpretation. Documentation must avoid exposing sensitive data, separate user errors from system errors, and provide safe reproduction guidance. When diagnostics are structured and documentation is verified alongside implementation, users pinpoint causes faster, resolve more issues independently, and learn the DSL through the very errors they encounter.
