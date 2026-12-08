# Quick Fixes in DSLs

In a DSL (*Domain-Specific Language*), a parser can recognize syntactic structure while the semantic analyzer still detects issues such as non-existent field names, incompatible data types, missing required attributes, or conflicting options. Users need to understand the error and edit the text. Good tooling assists by proposing concrete edits right at the relevant location.

A **quick fix** is an edit action attached to a diagnostic or a source region. When the user selects that action, the editor applies one or more predefined changes. Quick fixes typically resolve a specific issue, such as renaming an attribute, inserting a missing field, replacing an enum value, or adjusting an expression's type.

For example, an order-configuration DSL might contain:

```text
when order.totla > 100000
then shipping.fee = 0
```

The semantic analyzer detects that no `totla` attribute exists on type `Order` and suggests `total`. A quick fix can replace just the `totla` span with `total`. The user inspects the suggestion and applies it; the editor updates the text and re-analyzes.

Quick fixes shorten the error-repair loop, yet must rest on sufficiently reliable information. An incorrect edit can alter the meaning of a policy, configuration, or workflow. Therefore, quick-fix design must account for edit scope, preconditions, previews, and undo behavior.

## 1. What is a quick fix?

A quick fix is an actionable edit offered to resolve a diagnostic or improve DSL structure at the selected location. It is usually surfaced as a code action in an editor, context menu, suggestion icon, or CLI command.

A quick fix typically includes:

- **Associated diagnostic:** the problem triggering the edit action.
- **Title:** a brief description of what will change.
- **Applicability scope:** the affected location or text ranges.
- **Edits:** one or more text replacements, insertions, or deletions.
- **Preconditions:** the context in which the action remains valid.
- **Confidence level:** whether it is a safe fix or a suggestion requiring review.
- **Supplementary details:** rationale, preview, or related documentation.

Example:

```text
error DSL-NAME-004: attribute "totla" not found

help: did you mean "total"

Quick fix:
  Change "totla" to "total"
```

A quick fix differs from an ordinary error message in that it specifies an applicable edit. A diagnostic may simply explain the issue without offering a quick fix if the system lacks sufficient certainty to propose a reliable edit.

### Quick fixes vs. refactoring

These two concepts overlap somewhat, yet their goals usually differ:

- **Quick fix:** resolves a specific issue or warning at the current site.
- **Refactoring:** restructures code over a broader scope while preserving intended behavior.

For instance, fixing a misspelled field name is a quick fix. Renaming an attribute across an entire module and updating every reference is usually a refactoring.

Tooling may share the same edit machinery for both, yet should categorize actions clearly so users understand scope and impact.

## 2. How quick fixes emerge from semantic analysis

The semantic analyzer understands the domain model and identifies issues that the parser cannot catch from grammar alone.

Example:

```text
service "catalog" {
    replicas = "three"
    regoin = "ap-southeast"
}
```

The parser accepts the block, assignments, and string literals. Semantic analysis detects:

- `replicas` expects `Integer` but received `String`.
- `regoin` is not a declared attribute; the author likely meant `region`.

From these diagnostics, tooling can offer different quick fixes:

- Convert `"three"` to an integer, if an unambiguous conversion exists.
- Rename `regoin` to `region` if the candidate name is sufficiently certain.

Not every semantic error can be fixed automatically. When `replicas` has the string `"three"`, tooling cannot be sure whether the user intended `3`, another expression, or another configuration field. It can suggest an edit while leaving the final decision to the user.

### Relationship between diagnostics and code actions

A diagnostic can have zero, one, or multiple repair actions. Conversely, a single action can resolve multiple diagnostics if they stem from the same root cause.

For example, a missing variable declaration can trigger diagnostics at several usage sites. An "Add declaration" action can resolve all of those references once scope and context are clear.

## 3. Common types of quick fixes

### 3.1. Fixing non-existent names

A user mistypes a field, variable, function, or resource name.

```text
when customer.regoin == "north"
```

If the schema defines `region` and similarity is high enough, tooling can propose changing `regoin` to `region`.

### 3.2. Adding required components

A declaration missing a required attribute can be fixed by inserting a line or field.

```text
service "catalog" {
    image = "catalog:v2"
}
```

If the schema requires `replicas`, a quick fix can insert `replicas = 1`. However, default values must be grounded in the schema or specification; never guess a business value arbitrarily.

### 3.3. Replacing enum values

```text
environment = "prodution"
```

If valid values are `development`, `staging`, and `production`, tooling can suggest replacing `prodution` with `production`.

### 3.4. Type conversions

A value can be converted to the target type when the conversion is lossless or governed by explicit rules.

```text
timeout = 30000
```

If the DSL expects `Duration` and the specification defines unitless numbers as milliseconds, a quick fix can rewrite it to `timeout = 30000ms`. Without such a convention, tooling must not attach units by guesswork.

### 3.5. Removing or replacing conflicting attributes

```text
cache = true
cache = false
```

If the DSL forbids duplicate declarations, tooling can suggest deleting one entry. Yet if two values could reflect inherited or overridden settings, tooling must understand the semantics before picking which line to remove.

### 3.6. Updating deprecated syntax

An older attribute can be replaced with its newer name:

```text
region_name = "ap-southeast"
```

A quick fix can change `region_name` to `region` if the two attributes are equivalent in the current version. If semantics or defaults changed, explain the impact before applying.

### 3.7. Adding imports or reference declarations

If a type or function exists in another module yet is not in scope, tooling can insert an import or reference declaration. It must resolve the right namespace, version, and module layout.

## 4. Distinguishing safe fixes and suggestions

Not every edit action carries the same certainty.

A **safe fix** is an edit directly deducible from rules and context, with narrow, predictable impact—for instance, inserting a missing delimiter or replacing a token with a uniquely determined canonical name.

A **suggestion** is a plausible proposal that requires user review—for example, renaming a field to one of several similar names or selecting an alternative configuration value.

Classification:

| Kind | Certainty level | Presentation |
|---|---|---|
| Safe fix | High, unambiguous rule | "Add closing block delimiter" |
| Suggested fix | Likely match | "Did you mean `region`?" |
| Refactoring action | Broad scope, multiple sites | Display edit count and preview |
| Manual guidance | No safe edit computable | Guide user to edit manually |

Classification is more than colors or icons. It must reflect how the action was derived and its actual change scope.

### Offering no quick fix is also a valid outcome

If a diagnostic has no sufficiently reliable repair, the system should explain the error and point to documentation. Always forcing a "Fix" button misleads users into thinking an edit is safe when it is not.

## 5. Modeling a quick fix

A system should represent quick fixes as structured objects rather than plain display strings.

Illustrative JSON example:

```json
{
  "id": "rename-unknown-field",
  "title": "Change 'regoin' to 'region'",
  "kind": "quickfix",
  "diagnosticCode": "DSL-NAME-004",
  "applicability": "automatic",
  "edits": [
    {
      "source": "pipeline.dsl",
      "startOffset": 42,
      "endOffset": 48,
      "newText": "region"
    }
  ]
}
```

Fields may include:

- **id:** action identifier within the session or API.
- **title:** user-facing label.
- **kind:** quick fix, refactor, or source action.
- **diagnosticCode:** associated diagnostic category.
- **applicability:** applicability level or confirmation requirement.
- **edits:** list of text modifications.
- **command:** follow-up command if needed, such as triggering re-analysis.
- **metadata:** details supporting preview, grouping, or policy-compliant telemetry.

Internal IDs do not need to remain stable across all versions. If clients must recognize action types long-term, expose a documented code or kind separately.

### Edits as source-range replacements

A text edit typically specifies:

- Target source or document.
- Start position.
- End position.
- Replacement text.

A common convention is a half-open interval: start is inclusive, end is immediately past the span. Under this convention, span length equals `end - start`, and insertions are represented by `start == end`.

## 6. Constructing accurate edits

Quick fixes must replace exact source spans. If positions shift off target, tooling can corrupt tokens or break structure.

Suppose the source is:

```text
when order.totla > 100000
```

The edit should target only the identifier's span:

```text
start = start position of "totla"
end   = position immediately after "totla"
newText = "total"
```

Never replace the entire line when only one name needs changing. Narrow spans reduce the risk of wiping out comments, whitespace, or user formatting.

### Offsets, lines, and columns

Tools can express positions via offsets or line/column pairs. Standardize the unit:

- UTF-8 bytes.
- Unicode code points.
- UTF-16 code units.
- Visual editor columns.

If the lexer records UTF-16 offsets while quick fixes compute byte offsets, replacement ranges will drift whenever non-ASCII text appears. DSLs supporting Vietnamese text must handle Unicode consistently.

### Never reconstruct positions from displayed strings

Source ranges must come directly from tokens or AST nodes carrying source spans. Searching the document again for a matching substring risks hitting a different occurrence.

For example, the word `region` may appear in comments, other blocks, or multiple references. Diagnostics must retain the exact span of the offending node.

## 7. Multiple edits in one quick fix

A single action may require multiple simultaneous edits.

For example, when renaming an attribute across a document, a quick fix or refactoring may emit multiple edits:

```text
service "catalog" {
    regoin = "ap-southeast"
}

service "billing" {
    regoin = "eu-west"
}
```

A "Change all `regoin` to `region`" action modifies two spans. Before applying, tooling must confirm that those sites truly represent the same symbol or issue rather than accidental text matches.

### Applying edits in safe order

If offsets are computed against the original document, applying edits from back to front prevents earlier replacements from shifting offsets of later edits. Alternatively, use a workspace edit API that manages document versions and ranges.

Never apply individual edits piecemeal when the action forms one logical unit. If the third edit fails after the first two are written, the document is left half-edited.

### Atomicity

A multi-edit quick fix should apply transactionally:

1. Verify all edit ranges remain valid.
2. Check that edits do not conflict, or apply defined merge rules.
3. Produce the new document version.
4. Apply all changes together.
5. On error, preserve the prior version intact.
6. Record a single undo step for the entire action.

Atomicity spares users from manually cleaning up partially applied quick fixes.

## 8. Applicability conditions and re-checking context

A quick fix suggested at analysis time may become stale once the user edits the document.

Example:

1. The parser flags `regoin` as unknown.
2. The editor suggests replacing it with `region`.
3. The user manually edits the token to `regionCode`.
4. The stale quick fix remains in the menu before the UI refreshes.

Applying the stale edit by offset would overwrite the user's new text incorrectly.

### Document versions or snapshots

Every quick fix should be bound to the document version or source snapshot from which it was generated. Before applying, the editor can:

- Confirm the document version still matches.
- Verify the source range still contains the expected text.
- Re-evaluate applicability preconditions.
- Request fresh actions from semantic analysis if the document changed.

If confirmation fails, reject the stale edit and recompute quick fixes.

### Preconditions

A quick fix can define preconditions:

- Associated diagnostic still exists.
- AST node still has the same kind.
- Target symbol still exists and remains accessible.
- Schema or DSL version has not changed.
- Source span has not been modified.
- No conflicting edits exist.

Preconditions should be verified right before applying, not only when populating menus.

## 9. Preview, confirmation, and undo

Before applying an action with significant scope, tooling should let users preview what will change.

### Preview

A preview can display:

- Before and after snippets.
- Count of modified files or spans.
- Old and new values.
- Impacted declarations or references.
- Potential configuration or semantic impacts.

Example:

```diff
-    regoin = "ap-southeast"
+    region = "ap-southeast"
```

For a simple quick fix replacing one token, previews can be compact. For multi-file refactorings, previews should allow inspecting individual spans and total edit counts.

### Confirmation

Small safe fixes can apply directly depending on editor UX. Actions capable of altering semantics, deleting data, or touching multiple files should require explicit user confirmation.

Avoid blanket rules requiring either zero confirmation for everything or multi-step prompts for trivial fixes. Confirmation friction should match edit scope and risk.

### Undo

Every quick fix should be reversible via editor undo. Multi-edit fixes should undo together as a single unit.

Undo lets users try a suggestion without fear of losing prior state. However, text undo cannot automatically revert external side effects if a tool ran commands or mutated external systems. Quick fixes should restrict themselves to editing configuration source; execution steps need separate boundaries and confirmations.

## 10. Example: fixing a non-existent field name

Suppose `Order`'s schema has fields `id`, `total`, and `status`. The user writes:

```text
when order.totla > 500000
then shipping.fee = 0
```

The semantic analyzer emits the diagnostic:

```text
DSL-NAME-004: Attribute "totla" not found in Order.
Did you mean "total"?
```

Quick-fix generation flow:

1. The analyzer retrieves the symbol or schema of `order`.
2. It inspects valid fields on type `Order`.
3. It finds candidates close to `totla`.
4. It checks whether one candidate meets the confidence threshold.
5. It extracts the source span of the offending identifier.
6. It constructs a text edit replacing that exact span.
7. It binds the edit to the diagnostic and document version.
8. The editor displays the action `Change 'totla' to 'total'`.
9. When selected, the editor validates the range and applies the edit.
10. The parser and semantic analyzer re-run to refresh diagnostics.

Result:

```text
when order.total > 500000
then shipping.fee = 0
```

If multiple fields match closely—such as `total`, `totalBeforeTax`, and `totalPaid`—the system can present multiple suggestions instead of guessing one silently.

## 11. Example: adding a required attribute

Suppose a resource requires `region` and `image`:

```text
service "catalog" {
    image = "catalog:v2"
}
```

The diagnostic reports missing `region`. If the schema specifies a single default value for the current environment, tooling can offer:

```text
Add attribute region = "ap-southeast"
```

If multiple valid regions exist or the choice dictates deployment placement, tooling should never pick one silently. It can offer inserting a placeholder:

```text
region = "<choose-region>"
```

Placeholders must remain flagged so users know to replace them. Alternatively, open a completion dropdown in the editor. Quick fixes should avoid generating configurations that appear valid while encoding a business decision the user never made.

## 12. Example: fixing a data type

Suppose attribute `retries` expects an `Integer` from 0 to 5:

```text
task "build" {
    retries = "3"
}
```

If the string contains a simple numeric literal, tooling can suggest stripping quotes:

```diff
-    retries = "3"
+    retries = 3
```

However, not every string can be safely converted. For `"three"`, tooling cannot reliably guess the intended integer in general. It should state the expected type and let the user enter a value.

Target-type semantics also matter. If the DSL distinguishes integers, decimals, and unit-qualified numbers, conversions must adhere strictly to those rules. Never rewrite `30000` to `30s` unless you know the bare number represents milliseconds.

## 13. Example: replacing deprecated syntax

A DSL release might replace `region_name` with `region`:

```text
service "catalog" {
    region_name = "ap-southeast"
}
```

A diagnostic warns that the old attribute is still accepted yet slated for removal in a future version. A "Use attribute `region`" quick fix rewrites the key name.

Before offering it, the analyzer must confirm:

- The new attribute directly replaces the old one.
- Data types and units match, or a defined conversion exists.
- Default values have not shifted in ways that change behavior.
- The new key is not already declared in the same block.
- The active DSL version supports the new attribute.

If semantics differ, the quick fix should explain the difference or ask the user to choose a migration path rather than blindly renaming.

## 14. Quick fixes across semantic analysis and the editor

The semantic analyzer typically emits diagnostics from the AST and domain model. A code-action provider layer translates diagnostics into repair edits.

General flow:

```mermaid
flowchart TD
    A["DSL source"] --> B["Parser builds AST"]
    B --> C["Semantic analysis"]
    C --> D["Diagnostic with source span"]
    D --> E["Code action provider"]
    E --> F["Quick fix + text edits"]
    F --> G["Editor displays actions"]
    G --> H["User selects"]
    H --> I["Check version and source span"]
    I --> J["Apply edits"]
    J --> K["Re-analyze"]
    K --> L["Updated diagnostics"]
```

Responsibilities should be separated:

- The parser constructs structure and source spans.
- The semantic analyzer detects issues and can attach repair metadata.
- The code-action provider builds actions relevant to the cursor or diagnostic.
- The editor displays, previews, and applies edits.
- The parser/analyzer re-runs on the updated text.

Dedicated desktop editors are not mandatory; CLIs or web interfaces can surface quick fixes using the exact same data model.

## 15. Quick-fix scope: line, block, file, or workspace

Quick fixes can operate across multiple scopes:

| Scope | Example | Notes |
|---|---|---|
| Token | Fix misspelled field name | Small edit, easy to preview |
| Expression | Wrap in parentheses or convert type | Must preserve precedence and semantics |
| Block | Insert required attribute | Must preserve indentation and ordering |
| File | Rename multiple references | Must inspect every occurrence |
| Workspace | Update imports or referenced schemas | Must validate multiple documents and versions |

Wider scopes raise conflict risks and unintended side effects. Tooling should state how many spans or files will change prior to applying.

### Preserving formatting and comments

When inserting an attribute into a block, quick fixes must respect indentation, line endings, separators, and document style. If comments are attached to a line, deleting or moving that line must preserve comments in proper context.

Avoid re-serializing the entire AST back to text for a small localized fix unless a formatter is explicitly designed to normalize the whole file and the user asked for it.

## 16. Multi-option quick fixes and action ranking

A diagnostic may admit several valid fixes—for example, a misspelled field might be close to two valid names.

Tooling can offer:

- Change to `region`.
- Change to `regionCode`.
- Open schema reference.

Do not pick one automatically merely because its edit distance is slightly smaller. Candidates can be ranked by name similarity, type compatibility, context, and permitted fields at that site, subject to a confidence threshold.

### Ranking actions

Criteria for ordering actions:

- Actions directly resolving the current diagnostic.
- Safe actions with minimal blast radius.
- Actions matching active types and schemas.
- Actions that avoid data loss or sweeping configuration changes.
- Actions supporting preview and undo.

Display order should not bury other important options. When multiple plausible choices exist, present them clearly.

## 17. Batch fixes — applying multiple quick fixes

When a file has multiple instances of the same issue, tooling can support applying multiple quick fixes together.

For instance, multiple attributes still use the deprecated `region_name`. The user can opt to update all of them.

Batch fixes require care:

1. Compute every edit against the same source version.
2. Ensure edits do not overlap unless merge rules exist.
3. Decide whether one invalidated edit aborts the entire batch or is skipped individually.
4. Show total edit counts and affected spans in preview.
5. Undo the entire batch as a single unit.
6. Re-analyze afterward to confirm the resulting state.

Batch actions are convenient yet riskier than localized quick fixes. Especially for field names or business values, confirm every site genuinely refers to the same symbol rather than sharing spelling coincidentally.

## 18. Interaction with formatters and AST transformations

Quick fixes usually edit source text directly, whereas some tools construct a modified AST and serialize it back. Each approach involves tradeoffs.

### Text edits

Advantages:

- Modifies only narrow spans.
- Preserves most formatting and comments.
- Integrates smoothly with editor APIs.
- Enables direct diff previews.

Limitations:

- Requires exact source spans.
- Multiple edits can collide.
- Positions shift after edits.

### AST transformations

Advantages:

- Operates at the semantic structural level.
- Can enforce complex structural node rules.
- Easy to guarantee resulting nodes conform to the AST schema.

Limitations:

- Printing the full AST can alter formatting or drop comments.
- Requires source mapping to retain positions.
- Harder to generate minimal, readable diffs.

A hybrid architecture uses the AST to decide the repair semantically, then emits minimal text edits anchored to source spans. This combines semantic awareness with source-text preservation.

## 19. Quick fixes and security

Quick fixes can alter configurations, policies, or resource references. Never assume every edit action is harmless.

Guidelines:

- Never auto-populate secrets or credentials.
- Never alter access permissions, endpoints, or deployment environments without explicit user selection.
- Never delete configurations affecting live resources merely to silence a diagnostic.
- Verify write permissions on documents and workspaces before applying edits.
- Escape untrusted content inside previews.
- Restrict quick fixes to authorized documents and scopes.
- Keep configuration edits separate from operational deployment or execution actions.

A good quick fix repairs the source text without introducing unintended side effects.

## 20. Common quick-fix design mistakes

**Editing against stale positions.** The user modified the text, yet an old action applies at outdated offsets. Always verify document version and target span content.

**Replacing whole lines when only a token needs changing.** This wipes out comments, spacing, or formatting. Restrict edits to the minimal reasonable source span.

**Guessing business values.** Choosing regions, permissions, or retry limits arbitrarily changes behavior. Populate defaults only when specified by schema or specification.

**Always offering a quick fix despite low certainty.** Weak suggestions trick users into applying broken edits. Offering no quick fix is valid.

**Applying multiple edits non-atomically.** If part fails, the document is left half-updated. Pre-validate and apply transactionally.

**Omitting previews for large changes.** Users cannot tell how many sites or files will be altered. Always surface impact scope.

**Lacking undo support.** Users hesitate to try fixes if they cannot revert easily. Record actions as single undoable units.

**Dropping comments and formatting.** Re-serializing whole files introduces noisy unrelated diffs. Prefer localized edits where appropriate.

**Conflating quick fixes with refactorings.** Fixing one local issue and restructuring across a workspace carry different scope and risk. Label and preview them clearly.

**Not re-analyzing after applying.** A quick fix may resolve the first error while exposing another. Editors must refresh diagnostics on the new version.

## 21. Process for designing and applying quick fixes

When building a quick fix for a DSL, follow this sequence:

1. Identify the diagnostic and its semantic root cause.
2. Determine the domain data or schema required to derive the fix.
3. Enumerate valid options and assess certainty levels.
4. Choose a safe fix or emit multiple suggestions when ambiguous.
5. Extract source spans from AST/tokens rather than scanning raw text.
6. Construct text edits or AST transformations with the smallest reasonable scope.
7. Bind the action to a document version and preconditions.
8. Decide whether preview or explicit confirmation is required.
9. Check for conflicts and apply edits atomically.
10. Record a single undoable step.
11. Re-analyze the document and refresh diagnostics.
12. Ensure edits never leak secrets or modify out-of-scope resources.

A quick fix should make clear to users what it will change, why that change makes sense, and how to revert if the outcome is not what they expected.

## 22. Self-check questions

1. What is a quick fix, and how does it differ from a regular diagnostic?
2. How does a quick fix differ from a refactoring in goal and scope?
3. Distinguish a safe fix from a suggestion.
4. What fields does a structured quick fix typically contain?
5. Why should source spans come from tokens or AST nodes rather than string searches across a file?
6. What conventions must offsets, lines, and columns agree on?
7. How can multiple edits be applied without shifting positions?
8. Why should a batch fix be applied transactionally?
9. What bugs do document versions prevent when applying older actions?
10. When should previews and confirmations be required?
11. Why is undo important for quick fixes?
12. When are text edits preferable, and when are AST transformations a better fit?
13. Why should business values never be guessed when inserting required attributes?
14. How should multiple field-rename suggestions be handled?
15. Design a quick fix for a misspelled attribute name in a configuration DSL and trace the full flow from diagnostic to re-analysis.

Understanding how quick fixes are built enables connecting semantic diagnostics to safe editing operations, offering grounded suggestions, and helping users repair DSLs rapidly while staying in full control of source changes and configuration semantics.
