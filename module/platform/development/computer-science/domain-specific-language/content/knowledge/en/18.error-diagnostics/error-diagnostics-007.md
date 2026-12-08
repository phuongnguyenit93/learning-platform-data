# Fix Suggestions

## 1. What are diagnostic repair suggestions?

In a Domain-Specific Language (DSL), the parser, semantic checker, or runtime can detect a problem in a program. A **diagnostic repair suggestion** is a concrete proposal helping the author understand how to resolve that issue.

For example, suppose a user writes:

~~~text
discount 10 precent
~~~

The parser or name checker can detect that `precent` is not a valid unit. A diagnostic stating only:

~~~text
Unknown unit: precent
~~~

tells what is wrong. A more helpful suggestion is:

~~~text
Unknown unit "precent". Did you mean "percent"?
~~~

If the tool knows the exact location and replacement, it can offer an edit operation:

~~~text
discount 10 percent
~~~

Fix suggestions bridge the gap from spotting an issue to resolving it. In an IDE, proposals appear as quick fixes, code actions, fix buttons, or option menus. In a CLI, they can be displayed as command flags, replacement snippets, or patches.

A well-designed system distinguishes:

- **Diagnostic:** describes the detected issue.
- **Suggestion:** proposes one or more ways to resolve the issue.
- **Text edit:** a concrete modification to source text.
- **Code action:** a user-selectable operation that may contain one or more text edits or other actions.
- **Refactoring:** structural program changes to improve design, typically not aimed at fixing a specific diagnostic.

A diagnostic may lack a suggestion if the tool does not have enough information to propose a safe repair. Conversely, a code action can be offered contextually even without an error, such as generating a declaration or converting syntax.

## 2. Good diagnostics are the foundation of fix suggestions

Reliable suggestions cannot be built if the diagnostic fails to pinpoint the issue and source location.

A diagnostic typically includes:

| Component | Role | Example |
|---|---|---|
| Code | Stable error identifier for machines and tools | `DSL_UNKNOWN_UNIT` |
| Severity | Level of seriousness | `Error`, `Warning`, `Information` |
| Message | Concise explanation | `Unknown unit "precent"` |
| Primary range | Main span of the problem | From first to last character of `precent` |
| Related information | Related locations | Where valid units are declared |
| Expected / actual | Expected vs. encountered values | `percent` / `precent` |
| Tags | Additional tags | `Deprecated`, `Unnecessary` |
| Data | Internal metadata for code actions | `SymbolId` or error kind |

Diagnostics should point directly to the relevant slice. If only one identifier on a line is wrong, highlight that identifier rather than the whole file.

### 2.1 Stable error codes

Do not use the full message sentence as an error identifier. Message text may be edited or translated into other languages. Stable error codes allow:

- Quick fixes to match the exact diagnostic kind.
- IDEs to group and filter errors.
- Documentation to link to specific rules.
- Tests to assert error kinds without coupling to wording.
- Suppression policies or per-code severity overrides.

Example:

~~~text
code = DSL_UNKNOWN_IDENTIFIER
message = Unknown identifier "custmer"
~~~

### 2.2 Accurate source locations

A fix suggestion must know which slice of text is being replaced. Source ranges typically have start and end positions:

~~~text
start = line 4, column 18
end   = line 4, column 25
~~~

Column counting conventions must align. Some protocols use UTF-16 code units, whereas other libraries use byte offsets or Unicode code points. If lexer, parser, editor, and code actions disagree on conventions, edits can corrupt characters—especially in Unicode text.

### 2.3 Related information

A diagnostic can reference multiple locations. For instance, a duplicate declaration should point to both the current declaration and the earlier one:

~~~text
Duplicate declaration "taxRate".
The previous declaration is at config.dsl:3:5.
~~~

Related information helps users understand the source of the conflict and enables appropriate rename suggestions.

## 3. Categories of fix suggestions

Not all suggestions behave alike. Categorizing them helps tools pick suitable presentation and automation levels.

### 3.1 Syntax fixes

Example:

~~~text
if customer.active
  approve()
~~~

If the grammar requires the `then` keyword:

~~~text
if customer.active then
  approve()
~~~

The suggestion can insert the missing token where the parser expected it.

### 3.2 Name or symbol fixes

Example:

~~~text
apply_discount(order.totl)
~~~

If a similar property `order.total` exists with a compatible type, the tool can propose replacing `totl` with `total`.

### 3.3 Data type fixes

Example:

~~~text
timeout = "30"
~~~

If `timeout` requires `Duration`, the suggestion can convert it to:

~~~text
timeout = 30 seconds
~~~

A safe conversion is not always available. If a string can hold complex formats or ambiguous values, the tool should explain the expected type rather than fabricating a potentially wrong conversion.

### 3.4 Parameter and function signature fixes

Example:

~~~text
send_email(customer.email, true, "urgent", 10)
~~~

If the function accepts only three parameters, the suggestion can flag the extra argument or propose another overload/function. Auto-deleting an argument is safe only when the tool knows with certainty the argument is unneeded and side-effect free.

### 3.5 Scope and import fixes

Example:

~~~text
use calculate_tax(order)
~~~

If `calculate_tax` exists in another module, a code action can propose adding the corresponding import. However, if multiple symbols share the name, the tool must display the choices rather than silently picking one.

### 3.6 Configuration value fixes

Example:

~~~text
retry_count = -3
~~~

If the domain requires a non-negative retry count, the tool can suggest the nearest valid value or link to documentation on limits. Do not automatically change `-3` to `0` without knowing the user's intent.

### 3.7 Null and optional data fixes

Example:

~~~text
print(customer.address.city)
~~~

If `address` is nullable, suggestions might include a null check or safe navigation:

~~~text
print(customer.address?.city)
~~~

Both options have different semantics. A null check can require a fallback branch; safe navigation propagates null. Tools should present choices and explain their effects instead of treating them as equivalent.

## 4. Data model for diagnostics and code actions

A clean architecture separates diagnostics from repair proposals.

Example Java model:

~~~java
record SourceRange(
    int startOffset,
    int endOffset
) {}

enum Severity {
    ERROR,
    WARNING,
    INFORMATION
}

record Diagnostic(
    String code,
    Severity severity,
    String message,
    SourceRange range
) {}

record TextEdit(
    SourceRange range,
    String newText
) {}

record CodeAction(
    String title,
    String kind,
    List<TextEdit> edits,
    boolean preferred
) {}
~~~

This is a minimal illustrative model. Production systems typically add document URI, document version, related information, diagnostic association, commands, workspace edits, and metadata.

### 4.1 One diagnostic with multiple code actions

For example, an undefined name may offer several choices:

- Rename to the closest matching symbol.
- Add an import for a matching symbol.
- Create a new declaration.
- Rename another declaration to resolve shadowing.

Do not bundle multiple alternatives into one edit. Users need to see the intent of each action clearly.

### 4.2 One code action with multiple text edits

A single action may require modifying multiple locations:

- Renaming a symbol at all reference sites.
- Adding an import at the top of the file and updating the call site.
- Wrapping an expression in parentheses and adjusting related spots.
- Updating a declaration alongside its usage sites.

Edits must be applied atomically as one consistent change. If one edit fails because the document changed, never leave the file half-updated.

### 4.3 Diagnostics do not require code actions

An error may require a user's business decision. For example, two conflicting rules cannot be auto-fixed if the tool does not know which rule takes priority. In such cases, a clear diagnostic with related information is far more valuable than a speculative quick fix.

## 5. Generating suggestions from different error sources

Where an error is detected shapes how proposals are generated.

### 5.1 Parser diagnostics

The parser knows:

- The token just encountered.
- The expected token or production.
- Where the parser stopped.
- Applicable grammar branches.

From this, the parser can propose:

- Inserting a missing token.
- Removing an extra token.
- Replacing a wrong token with an expected one.
- Adding a closing parenthesis or terminator.

Example:

~~~text
discount 10 percent
~~~

If a terminator is missing per the grammar:

~~~text
discount 10 percent;
~~~

The parser can construct an insertion edit right after `percent`.

### 5.2 Name resolution diagnostics

The name resolver knows which symbols exist in the current scope and modules. It can suggest:

- Similarly spelled names.
- Missing imports.
- Creating declarations.
- Using an already resolved in-scope name.

Near-match name suggestions should draw from accessible, context-valid symbols rather than blind string matching across the entire project.

### 5.3 Type checking diagnostics

The type checker knows both actual and expected types. It can suggest:

- Explicit type conversion.
- Using a property or function returning a compatible type.
- Adding a null check.
- Adjusting a literal or unit.
- Selecting an appropriate overload.

Example:

~~~text
price + duration
~~~

If `price` is `Money` and `duration` is `Duration`, addition is invalid. Do not suggest casting `Duration` to `Money` because no sensible conversion exists. The suggestion should explain the type incompatibility and guide the user toward the intended expression.

### 5.4 Domain validation diagnostics

The domain checker knows constraints such as positive quantities, end dates not preceding start dates, or bounded rates.

Example:

~~~text
discount = 150 percent
~~~

If the domain caps discounts between 0 and 100%, the tool can state the allowed limit. However, when many valid values exist, it should not pick one arbitrarily without basis.

### 5.5 Runtime diagnostics

The runtime can detect that live data fails conditions:

- Missing required property.
- Out-of-bounds value at execution time.
- Service unavailable.
- Execution permission denied.

These errors usually cannot be repaired by editing DSL text. Suggestions can point users to the data field, configuration, or permission needing updates. Avoid proposing source edits when the root cause lies in runtime data.

## 6. Fix suggestions from the parser

Parsers can typically generate several basic kinds of edits.

### 6.1 Inserting a missing token

Input:

~~~text
let total = 10
print(total)
~~~

If the DSL requires semicolons:

~~~text
let total = 10;
print(total);
~~~

Diagnostics can point where the parser expected `SEMICOLON`. A code action inserts the semicolon at statement end.

Auto-insert only when the spot is unambiguous. If multiple placements exist or insertion alters how code parses, offer a previewable suggestion.

### 6.2 Deleting an extraneous token

Input:

~~~text
print(total)); 
~~~

If the second closing parenthesis is unmatched, the parser can propose deleting the extra token.

Before deleting, verify whether the token could belong to an enclosing construct. With deeply nested blocks, deleting the wrong delimiter can break the rest of the file.

### 6.3 Replacing an invalid token

Input:

~~~text
if customer.active ture
~~~

If the parser or validator recognizes `ture` as close to the literal `true`, it can propose replacing that word.

Fixing a token via a small localized replacement is usually safer than rewriting the whole statement.

### 6.4 Adding brackets or delimiters

Input:

~~~text
calculate(a, b
~~~

The parser can propose inserting a closing parenthesis at the appropriate spot. If both a parenthesis and a semicolon are missing, multiple repairs may exist; the tool should present one or more explained code actions.

## 7. Near-match name suggestions

A common mistake in DSLs is misspelling an identifier, property, enum, or function name.

Example:

~~~text
customer.emali
~~~

The current scope has property `email`. The tool can propose replacing `emali` with `email`.

### 7.1 Edit distance

A simple way to find similar names is Levenshtein distance, which counts the minimum insertions, deletions, or substitutions needed to transform one string into another.

Example:

~~~text
emali -> email
~~~

Similarity scoring can weigh:

- Absolute edit distance.
- Name length.
- Shared prefix or suffix.
- Casing and underscores.
- Transposition weight for swapped adjacent characters.

String distance is only a heuristic signal. It does not prove two symbols carry the same meaning.

### 7.2 Filtering by scope and type

Suppose two similarly named symbols exist:

- `customer.email: String`
- `customer.emailVerified: Boolean`

If the context requires a `Boolean`, `emailVerified` may be the better match despite a larger character distance. Ranking should therefore combine:

1. Is the symbol visible in the current scope?
2. Is the symbol accessible under visibility permissions?
3. Is the symbol's type compatible with the context?
4. Does the symbol play the same kind of role as the misspelled name?
5. How textually similar is the name?

### 7.3 When multiple candidates exist

If two names score comparably, present the options:

~~~text
Unknown identifier "status".
Possible matches:
  account.status
  order.status
~~~

Do not silently pick one symbol when context cannot disambiguate.

## 8. Type conversion suggestions

The type checker can generate suggestions when the actual type conflicts with the expected type.

### 8.1 Safe conversions

For instance, an `Integer` may widen to `Decimal` if the DSL defines a lossless conversion:

~~~text
let amount: Decimal = 10
~~~

If the type system allows implicit widening, no quick fix is needed. If the DSL requires explicit conversion, a code action can insert a cast or constructor:

~~~text
let amount: Decimal = decimal(10)
~~~

### 8.2 Lossy conversions

Converting `Decimal` to `Integer` can drop fractional digits. Never auto-propose a plain cast without knowing the desired rounding rule.

Options can be presented:

- Round to nearest.
- Round down (floor).
- Round up (ceiling).
- Reject conversion and require explicit handling.

### 8.3 Unit conversions

Example:

~~~text
timeout = 30
~~~

If `timeout` requires `Duration`, the tool might suggest:

~~~text
timeout = 30 seconds
~~~

Yet if the intended unit is unknown, the tool should not blindly assume `seconds`. It can offer choices based on domain conventions or show a message explaining the expected type.

### 8.4 Nullability

If a `String?` value is passed to a `String` parameter, suggestions might include:

- Checking for null before the call.
- Supplying a default value.
- Using safe navigation if the result may also be nullable.
- Switching to a nullable-aware API if one exists.

Each choice carries different semantics and must be presented distinctly.

## 9. Import and scope suggestions

When an identifier exists in another module yet has not been imported, the compiler can propose adding an import.

Example:

~~~text
use calculate_tax(order)
~~~

Symbol `calculate_tax` lives in module `finance.tax`. Code action:

~~~text
import finance.tax.calculate_tax
~~~

Once added, the call resolves cleanly.

### 9.1 Multiple symbols with the same name

If multiple modules provide `calculate_tax`, the tool should present choices showing module names and signatures. Never pick the first search result automatically.

### 9.2 Aliased imports

If names collide, an alias can be proposed:

~~~text
import finance.tax.calculate_tax as calculate_vat
~~~

Updating the usage sites must be applied consistently across the appropriate scope.

### 9.3 Visibility checks

A symbol may exist yet be private or inaccessible from the current module. Do not suggest importing an inaccessible symbol as if it were a valid fix.

## 10. Fix suggestions in IDEs

In IDEs, suggestions typically appear as quick fixes or code actions.

A common flow:

1. User places the cursor or opens the diagnostics list.
2. IDE requests code actions at the active range.
3. Language server receives the diagnostic and document context.
4. Server generates matching actions.
5. IDE displays titles, action kinds, and optionally previews.
6. User picks an action.
7. IDE applies the workspace edit.
8. Document is re-analyzed and diagnostics refresh.

### 10.1 Quick fixes vs. refactoring

Quick fixes attach to a specific diagnostic, such as renaming a typoed identifier.

Refactorings can be invoked independently, such as:

- Rename symbol.
- Extract expression.
- Inline variable.
- Move declaration.

A code action can be categorized as quick fix or refactoring. Tag it appropriately so the IDE displays and groups actions properly.

### 10.2 Preview before applying

For multi-line or multi-file changes, previews help users understand full impact. High-risk operations like project-wide renames, schema changes, or updating multiple policies should offer clear previews.

### 10.3 Applying against document versions

Code actions are built against a specific text version. If the user keeps typing before choosing an action, old ranges may no longer match.

The system should:

- Attach version or document identifiers to edits.
- Verify the document still matches before applying.
- Reject or recompute actions if content changed.
- Never apply edits to stale ranges.

## 11. Text edits and workspace edits

A text edit typically contains:

- Target document.
- Source range.
- Replacement text.

A workspace edit can contain multiple text edits across one or more documents.

Symbol rename example:

~~~text
Before:
let custmer = load_customer(10)
print(custmer.name)

After:
let customer = load_customer(10)
print(customer.name)
~~~

The code action must update both the declaration and all references identified by the name resolver. Never replace every raw string `custmer` in the file, as that could corrupt string literals, comments, or unrelated symbols.

### 11.1 Non-overlapping ranges

Edits within the same document usually must have non-overlapping ranges or apply under deterministic rules. Overlapping edits yield undefined results.

Before dispatching a workspace edit, verify:

- Every range belongs to the right document.
- Ranges match the document version.
- Edits do not overlap per protocol contract.
- Application order does not shift offsets of subsequent edits.
- Target documents remain open or writable.

### 11.2 Atomic application

Multi-edit actions should apply as one consistent unit. If any part cannot be applied, the tool should fail cleanly or request recomputation rather than leaving source half-old and half-new.

## 12. Ranking fix suggestions

A diagnostic may have several possible repairs. The system must rank proposals so the most helpful choice appears first.

Signals to consider:

- Confidence of the link between error and edit.
- Type compatibility.
- Whether the symbol is already in scope.
- Number of edits needed.
- Scope of change: single token, statement, single file, or multiple files.
- Risk of altering program behavior.
- Eligibility for automatic application.
- User selection history if permitted by product policy.

### 12.1 Illustrative ranking score

A score can be modeled as:

\[
Score = w_1 C + w_2 T + w_3 S - w_4 R - w_5 E
\]

Where:

- `C`: confidence in relation to the diagnostic.
- `T`: type compatibility score.
- `S`: scope suitability score.
- `R`: risk of changing behavior.
- `E`: cost or breadth of the edit.
- `w`: weights tuned to tool goals.

This is only an illustrative model, not a mandatory formula. Systems may use rule-based ranking or statistical models, yet final ordering must be explainable and testable.

### 12.2 Preferred default suggestion

If a proposal has high confidence, modifies a single token, and preserves semantics, it can be marked `preferred`. When alternatives carry different risks or meanings, avoid flagging one as default.

### 12.3 Do not confuse string similarity with correctness

A similarly spelled name may reside in the wrong module or scope. The closest numeric value may still be wrong for business logic. Ranking must combine syntax, symbol, type, and domain info.

## 13. Automation levels and safety

Not every suggestion should be applied automatically.

Levels can be separated into:

| Level | Behavior | Example |
|---|---|---|
| Informational suggestion | Explains only, no edit | Stating expected type |
| Selectable quick fix | User confirms an edit | Replacing `precent` with `percent` |
| Preferred quick fix | High-confidence edit ranked first | Inserting missing semicolon |
| Configured auto-fix | Tool applies pre-approved edits | Formatting or mechanical cleanups |
| Multi-scope refactoring | Requires preview and confirmation | Project-wide symbol rename |

### 13.1 Safe auto-fixes

An edit is generally safer when:

- The error location is unambiguous.
- Only one reasonable fix exists.
- It does not cause unintended business behavior changes.
- It does not impact unrelated symbols.
- Output can be re-validated immediately after applying.

For instance, inserting a missing semicolon at statement end is fairly safe if the grammar is unambiguous.

### 13.2 When NOT to auto-fix

Never automatically:

- Pick between two modules providing the same symbol.
- Alter a business value merely to force it into bounds.
- Delete an argument that could have side effects.
- Choose a time zone or currency the user did not specify.
- Replace a nullable expression with an arbitrary default value.
- Delete a rule or declaration simply because it conflicts.

In these cases, provide explanations and reviewable options.

### 13.3 Avoid destructive edits

Code actions must preserve unrelated user content. Rewriting an entire file to fix one small token can wipe out comments, formatting, or unsaved edits.

Prefer small, tightly scoped edits touching only what is needed.

## 14. Context-aware repair instead of plain string matching

Good suggestions understand DSL structure.

Example:

~~~text
discount = "10 percent"
~~~

If `discount` requires `Percentage`, simple string replacement is inadequate. The tool needs to know the literal parses as a number plus unit or requires a specific constructor.

A context-aware workflow:

1. Locate the AST node attached to the diagnostic.
2. Determine the expected type at that spot.
3. Search valid expressions or symbols in scope.
4. Generate candidate edits per error category.
5. Check whether candidates produce valid structure.
6. Rank by fitness and risk.

### 14.1 Type-directed suggestions

If a parameter expects `Duration`, prioritize values or expressions of type `Duration`. Do not pick an identifier simply because its spelling is close.

### 14.2 Scope-aware suggestions

If a name is undefined in the current block yet a similar name exists in another module, check visibility and imports. A suggestion is valid only if importing actually grants access to the symbol.

### 14.3 Domain-aware suggestions

A scheduling DSL may have valid weekday names. Suggesting `Saturday` for a close typo is reasonable when the domain is finite and clear. A tax or currency DSL demands greater caution because changing values alters financial decisions.

## 15. Fixing errors during parser recovery

Parsers often try to continue after an error to emit multiple diagnostics. However, a parse tree produced after recovery may contain synthetic tokens or incomplete contexts.

Suggestions from recovered trees need extra care:

- Check whether the diagnostic came from a real token or a synthetic token.
- Do not use a fake range as an edit position in source.
- Do not propose deleting a token if the parser itself inserted a placeholder.
- Do not generate code actions from unreliable contexts.
- Optionally defer suggestions until the parser reaches a stable construct.

For example, if the parser inserted a synthetic closing parenthesis to continue parsing, the diagnostic can suggest the user add that parenthesis in source. Because a synthetic token's range is not real source text, the code action must use the parser's insertion point.

## 16. Fix suggestions and machine-readable languages

Some DSLs are written by humans; others are auto-generated or used inside configuration pipelines. Repair proposals may differ accordingly.

For human-authored DSLs:

- Prioritize clear explanations.
- Propose a few reasoned fixes.
- Preserve formatting and comments.
- Enable previews.

For auto-generated DSLs:

- Emit coded errors and JSON structures.
- Attach source spans or config paths.
- Suggest fixing at the schema or generator layer.
- Avoid patching generated output when the source template should be edited.

If a DSL file was generated by another tool, editing the output directly may be overwritten on the next build. Diagnostics should point to the upstream source or original config file when possible.

## 17. Language Server Protocol

In IDEs, the Language Server Protocol (LSP) is widely used to exchange diagnostics, code actions, and edits between clients and language servers.

A general flow:

~~~text
Editor
  |
  | didOpen / didChange
  v
Language Server
  |
  | parse + analyze
  v
Diagnostics
  |
  | publishDiagnostics
  v
Editor
  |
  | codeAction request
  v
Language Server
  |
  | CodeAction + WorkspaceEdit
  v
Editor applies edit
~~~

### 17.1 Publish diagnostics

The server sends a list of diagnostics for a document, typically with range, severity, code, source, and message. The client renders underlines, problems lists, or hover tips.

### 17.2 Code action request

The client requests code actions for a range or set of diagnostics. The server can return:

- Quick fixes.
- Refactorings.
- Source actions like format or organize imports.
- Server-defined commands.

### 17.3 WorkspaceEdit

A code action can carry a `WorkspaceEdit` containing changes across one or more documents. When verifying document versions is required, server and client must use versioned document changes per protocol capabilities.

### 17.4 Resolving code actions

To reduce upfront cost, servers can return initial actions with minimal fields and compute full edits when the client requests `resolve`. For instance, a list of rename edits can be computed when the user opens the menu rather than upfront for every diagnostic.

Never return a code action with a title that cannot execute. If an action needs recomputing because the document changed, the server should return an appropriate error or ask the client to request fresh actions.

## 18. Fix suggestions in CLIs and automated pipelines

Not all DSL users work inside an IDE.

### 18.1 CLI

A CLI can display:

~~~text
config.dsl:4:18: error DSL_UNKNOWN_UNIT
Unknown unit "precent".
Suggested replacement: "percent"
~~~

It may support:

~~~text
dsl check --suggest
dsl fix --preview
dsl fix --apply
~~~

These command names are illustrative. A tool should cleanly separate showing suggestions, previewing patches, and applying edits.

### 18.2 CI

In CI, suggestions can be exported as:

- JSON diagnostics.
- SARIF or analysis-compatible formats.
- Patch artifacts.
- Line-attached annotations.

Never let CI silently apply business edits solely because a quick fix exists. Pipelines can generate patches for human review.

### 18.3 Batch fixes

When applying multiple fixes at once:

- Determine edit ordering.
- Detect conflicting edits.
- Ensure subsequent edits remain valid after earlier ones.
- Re-run parser and validator.
- Record modified files.
- Support rollback or cancellation if any step fails.

## 19. Validating a suggestion before showing it

Heuristic suggestions can be wrong. Systems can validate candidates before presenting them.

A validation workflow:

1. Apply a simulated edit on a source snapshot.
2. Re-parse the affected region or document.
3. Verify syntax errors decrease.
4. Run name resolution and type checking on the relevant scope.
5. Verify the target diagnostic is resolved.
6. Check that no severe new errors were introduced.
7. Assess edit scope and risk.

Not every suggestion can be proven right. Passing parsing confirms syntactic validity only—not business correctness.

### 19.1 Do not demand all errors vanish

One edit may solve the current error while leaving unrelated errors untouched. Evaluate errors related to the edit rather than requiring zero diagnostics project-wide.

### 19.2 Before-and-after comparison

Compare:

- Target diagnostic.
- New diagnostics in the edited region.
- Inferred types before and after.
- Symbol bindings.
- Relevant AST or IR.
- Domain tests if available.

For edits affecting behavior, require preview and confirmation rather than treating successful parsing as sufficient.

### 19.3 Candidate validation is not an absolute guarantee

A validated suggestion might still miss the author's intent. Present it as a proposal and allow user review.

## 20. Testing fix suggestion systems

Test diagnostics, candidate edits, and post-application outcomes.

### 20.1 Testing diagnostics

- Stable error codes.
- Accurate severities.
- Clear messages.
- Ranges highlight exact tokens or expressions.
- Related information points accurately.

### 20.2 Testing suggestions

- Does the diagnostic produce the expected actions?
- Do titles accurately describe changes?
- Do edits target exact ranges?
- Does replacement text preserve formatting?
- Are actions suppressed when preconditions fail?
- Is suggestion ordering sensible?

### 20.3 Testing edit application

For each quick fix:

1. Prepare pre-edit source.
2. Produce diagnostic.
3. Fetch code action.
4. Apply text edit.
5. Compare post-edit source with expected output.
6. Re-parse and re-validate.

### 20.4 Testing Unicode and ranges

Test with:

- Accented characters.
- Emoji.
- Non-BMP characters.
- CRLF and LF.
- Tabs and spaces.
- Files with and without trailing newlines.

These catch offset and column conversion bugs.

### 20.5 Testing multiple edits

- Two non-overlapping edits.
- Overlapping edits rejected or handled per rules.
- Document version changed before application.
- Read-only file in workspace.
- Multi-site renames preserve symbol bindings.

## 21. Measuring suggestion quality

Beyond functional tests, effectiveness can be tracked using metrics:

- **Acceptance rate:** share of suggestions chosen by users.
- **Application success:** share of edits applied cleanly.
- **Resolution rate:** share of target diagnostics disappearing after application.
- **Regression rate:** share of suggestions introducing errors or breaking programs.
- **Time to repair:** average time from spotting an error to fixing it.
- **Precision:** share of valid suggestions among displayed ones.

Never optimize acceptance rate in isolation. A tempting suggestion that frequently introduces semantic bugs indicates a low-quality system.

If collecting telemetry, follow product data policies. DSL source can contain sensitive info; never send raw text or identifiers to analytics services without proper grounds and consent.

## 22. Common mistakes

### Offering a single fix when multiple interpretations exist

An identifier might match multiple symbols or a value might fit multiple units.

**Remedy:** display contextual choices and explain their differences.

### Relying solely on string similarity

A similarly spelled name may belong to the wrong scope or type.

**Remedy:** combine edit distance with symbol resolution, visibility, and type compatibility.

### Auto-fixing business values

Changing `150%` to `100%` may make the program valid yet violate intent.

**Remedy:** state the valid bounds and let the user decide the value.

### Replacing whole text instead of minimal ranges

Replacing a full line or file can wipe out comments, formatting, or adjacent edits.

**Remedy:** use small text edits with precise source ranges.

### Applying actions to stale document versions

Old ranges point to different text after the user keeps typing.

**Remedy:** attach versions, check snapshots, and recompute actions when needed.

### Failing to verify multi-site edits

A rename might update a declaration yet miss references or corrupt string literals.

**Remedy:** rely on symbol bindings and verify the complete workspace edit.

### Treating successful parsing as business correctness

A candidate may be syntactically valid yet semantically wrong.

**Remedy:** check types, symbol bindings, and domain constraints; require review on impactful changes.

### Suggesting source edits for runtime data errors

If a service times out or input data is missing, the source may be completely valid.

**Remedy:** distinguish source errors, data errors, and infrastructure errors before creating actions.

## 23. Workflow for designing fix suggestions

When building repair features for a DSL, follow this sequence:

1. **Standardize diagnostics:** error codes, severities, messages, source ranges, and related info.
2. **Classify root causes:** syntax, name, type, domain, data, or infrastructure.
3. **Determine context:** AST node, symbol, expected type, scope, and document version.
4. **Generate candidates:** build one or more text edits or code actions.
5. **Filter candidates:** drop invalid, inaccessible, or unacceptably risky proposals.
6. **Rank:** score using confidence, type, scope, breadth, and risk.
7. **Validate edits:** check ranges, versions, overlaps, and atomicity.
8. **Present appropriately:** quick fix, preview, choices, or instructional guidance.
9. **Apply and re-analyze:** update source and diagnostics.
10. **Measure outcomes:** track resolution rate, regressions, and repair experience.

Each suggestion should answer three questions: where is the issue, what edit is proposed, and what might that edit affect?

## 24. Comprehensive example

Suppose a user writes:

~~~text
policy "Gold discount"
  when customer.tier == GOLD
   and order.total >= 2000000 VND
  then discount 10 precent
~~~

The system detects `precent` is an undefined unit.

### 24.1 Diagnostic

~~~text
code: DSL_UNKNOWN_UNIT
severity: ERROR
message: Unknown unit "precent"
range: token "precent"
~~~

### 24.2 Candidate

The name index contains valid unit `percent` and no other comparably close candidate.

Code action:

~~~text
Title: Replace "precent" with "percent"
Edit:
  range = token "precent"
  newText = "percent"
~~~

### 24.3 Candidate validation

After simulated application:

~~~text
then discount 10 percent
~~~

The parser recognizes the percentage literal. The type checker confirms `Percentage` matches the `discount` action. Diagnostic `DSL_UNKNOWN_UNIT` disappears and no related new errors arise.

### 24.4 Result

The IDE displays the quick fix:

~~~text
Replace "precent" with "percent"
~~~

The user selects the action, the editor applies the edit at the exact range, and re-analysis runs. Unrelated parts of the source remain untouched.

## 25. Self-check questions

1. Distinguish diagnostic, suggestion, text edit, and code action.
2. Why do diagnostics need stable error codes and accurate source ranges?
3. Besides string distance, what factors should near-match name suggestions consider?
4. When can a syntactic fix be applied automatically?
5. Why do business-value edits typically require user confirmation?
6. Distinguish quick fixes from refactoring.
7. What guarantees must a multi-location workspace edit provide?
8. Why check document version before applying edits?
9. How can semantic predicates or parser recovery affect repair suggestions?
10. Through what steps does LSP exchange diagnostics and code actions?
11. Why is successful parsing insufficient to prove a candidate right?
12. Which metrics help evaluate fix suggestion quality?

Fix suggestions bridge diagnosis and remediation. When diagnostics carry accurate locations, candidates emerge from syntactic and semantic context, and edits are checked against document versions and risk levels, DSL tooling helps users fix errors rapidly while keeping control over their changes.
