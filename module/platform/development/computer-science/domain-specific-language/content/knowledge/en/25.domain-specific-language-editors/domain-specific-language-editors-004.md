# Code Completion

In an editor for a Domain-Specific Language (DSL), **code completion** is the feature that suggests keywords, names, expressions, values, or code snippets suitable for the current cursor position. As the user types, the editor analyzes the current content and presents a list of options that can be inserted into the document. The user can pick a suggestion, keep typing to filter the list, or use navigation keys to accept a matching item.

For example, a DSL describing delivery policies might look like:

~~~text
policy giao_hang {
    area =
}
~~~

When the cursor is after the equals sign, the editor can suggest valid values of type `DeliveryArea` such as `NOI_THANH` and `NGOAI_THANH`. If the user types a dot after an order object, the editor can suggest properties of that object, such as `tong_tien`, `trang_thai`, or `ngay_tao`.

Code completion helps users explore syntax and the domain model directly as they write. It reduces spelling errors, avoids having to memorize every property name, and helps newcomers learn what options are valid at each position. To be useful, suggestions must be driven by syntactic and semantic context, ordered sensibly, inserted over the right text range, and updated fast enough not to interrupt typing.

## 1. What Is Code Completion in a DSL Editor?

Code completion is a service that analyzes the cursor position and proposes content that can validly appear there. It is commonly called autocomplete or IntelliSense, though in a full-featured editor it can encompass several kinds of suggestions.

A completion list can include:

- Keywords and operators permitted by the grammar.
- Variable, property, function, class, enum, or resource names in the current scope.
- Members of an object following member access.
- Enum values or literals matching the expected type.
- Module, package, or symbol names requiring import.
- Snippets inserting prebuilt multiline DSL constructs.
- Field names or values matching a schema.
- Actions such as adding an import or generating a missing declaration.

### 1.1. Completion vs. Quick Fixes

Completion proposes content to write at the current position. Quick fixes propose actions to resolve an already detected problem. Both features may share a symbol index or semantic model, but their goals differ.

For example, when a user types a nonexistent name, completion can suggest similarly spelled names while typing. A quick fix replaces an erroneous name with a chosen correction. Completion appends/inserts new content; a quick fix modifies content to address a diagnostic.

### 1.2. Completion vs. Full-Text Search

Full-text search returns matching strings anywhere in a document or workspace. Completion filters to what is valid at the cursor position. If the user is in a type annotation, the editor should prioritize valid types rather than every identifier or string with a similar spelling in the project.

### 1.3. Completion vs. Code Generation

Code generation produces artifacts from models or templates. Completion produces interactive suggestions inside the document being edited. A completion item may insert a multiline snippet, yet it remains a local editor selection rather than a project-wide generation pipeline.

## 2. Goals of Code Completion

A good completion feature supports both typing speed and language comprehension.

### 2.1. Reducing Syntax Memorization

Users do not need to memorize every keyword spelling or parameter order. Typing part of a keyword surfaces matching options to choose from.

### 2.2. Exploring the Domain Model

Completion introduces properties, actions, and values the user may not yet know. Typing a dot on an object reveals what operations the model exposes.

### 2.3. Reducing Input Errors

Suggesting resolved names prevents typos, casing mistakes, and references to nonexistent symbols.

### 2.4. Contextual Guidance

At each position, the editor should offer only meaningful candidates. After a declaration keyword, suggest an identifier; after a colon, suggest a type; after an equals sign, suggest expressions or literals matching the expected type.

### 2.5. Improving DSL Accessibility

Domain experts may be unfamiliar with programming syntax. Completion lets them work with familiar business concepts and learn DSL constructs through small contextual examples right where needed.

### 2.6. Supporting Incomplete Code

While typing, a document is usually in an invalid state. Completion must work even when brackets are missing, expressions are incomplete, or a keyword is only half-typed. This is an essential requirement for interactive editors.

## 3. Types of Code Completion

Different completion kinds require different data sources and ranking rules.

| Completion Kind | Examples | Typical Source |
|---|---|---|
| Keyword completion | `policy`, `workflow`, `task` | Grammar and keyword list |
| Symbol completion | `ten_bien`, `DonHang` | Scope and symbol table |
| Member completion | `don_hang.tong_tien` | Type of receiver |
| Type completion | `Money`, `Duration`, `OrderId` | Type registry |
| Enum completion | `NOI_THANH`, `NGOAI_THANH` | Enum definitions |
| Function completion | `round()`, `contains()` | Function registry |
| Named argument | `timeout`, `retries` | Function or task signature |
| Path completion | `modules/orders.dsl` | Workspace and filesystem policy |
| Snippet completion | Full `policy` declaration template | Snippet catalog |
| Import completion | Modules or symbols to import | Module index |

### 3.1. Keyword Completion

Keyword completion proposes valid keywords at the current position. The list can depend on parser state. For example, at file top level it may suggest `service`, `policy`, or `workflow`; inside an expression it may suggest operators or Boolean literals.

### 3.2. Symbol Completion

Symbol completion finds variables, functions, classes, resources, and declarations visible in the current scope. It must respect visibility, namespaces, imports, and shadowing.

### 3.3. Member Completion

After a dot, the editor determines the type of the expression on the left and lists accessible members. If the receiver is `Order`, the editor can suggest `id`, `tong_tien`, and `trang_thai`.

### 3.4. Type-Directed Completion

If the position expects type `Money`, completion can prioritize currency literals, variables of type `Money`, or function calls returning `Money`. Type-directed completion is especially helpful when the DSL has a rich type system.

### 3.5. Snippet Completion

A snippet is a template with placeholders or tab stops. For example, selecting a `policy` snippet inserts a prebuilt declaration skeleton and moves the cursor sequentially through the policy name, condition, and body.

### 3.6. Contextual Value Completion

A field may draw values from a domain catalog or configuration data. For example, a `country` attribute can suggest country codes; a `status` attribute can suggest statuses declared in a schema.

## 4. Context at the Cursor Position

Completion relies heavily on the information the editor gathers at the cursor position.

### 4.1. Cursor Position

The editor needs an exact offset or line/column position. This determines the current token, the expression being typed, and the text range to replace when accepting a suggestion.

### 4.2. Lexical Context

The lexer indicates whether the cursor is inside an identifier, string literal, comment, number, or whitespace. If the cursor is inside a comment, normal keyword completion is usually inappropriate; inside a string, string-specific rules apply.

### 4.3. Syntactic Context

The parser or parser state identifies the active nonterminal. For example, the editor may know the cursor is at:

- Module declaration level.
- Inside a policy block.
- Parameter list.
- Position expecting an identifier.
- Position expecting an expression.
- Type declaration or annotation section.

### 4.4. Semantic Context

The semantic model provides resolved symbols, types, scopes, imports, and relationships. It tells the editor which names exist, which members are accessible, and which expressions fit.

### 4.5. Expected Tokens and Expected Types

The parser can derive the set of tokens valid next. The type checker or expression analyzer can derive the expected result type. Both signals filter candidates before ranking.

### 4.6. Typed Prefix

The editor usually identifies a prefix preceding the cursor to filter suggestions. For example, given `NO`, candidate `NOI_THANH` matches. A prefix may be a partial identifier, a qualified name, or a path segment.

### 4.7. Selection and Replacement Range

The user may already have a text span selected. Each completion item must define an accurate replacement range so accepting a suggestion does not wipe out neighboring text.

## 5. Using the Grammar to Filter Suggestions

The grammar defines which syntactic constructs are allowed. Completion can inspect the grammar to identify valid tokens or productions at the current position.

### 5.1. Expected Token Set

With predictive parsers, the expected token set can be derived from parser state, FIRST/FOLLOW sets, or parser automaton transitions. The editor uses that set to filter keywords and punctuation.

For example:

~~~text
policy giao_hang {
    <cursor>
}
~~~

At this position, the grammar might allow a member declaration, closing block delimiter, or comment. The suggestion list should reflect those options.

### 5.2. Completion in Lists

After a comma in a parameter list, the parser expects another parameter. Before a closing parenthesis, the list may already be complete. Completion should avoid pushing a new parameter when the position is already a valid termination point unless explicitly requested.

### 5.3. Completion in Expressions

In an expression, candidates depend on existing operands and operator position. After a comparison operator, suggest type-compatible expressions; after a complete Boolean expression, suggest logical operators or grammar-valid terminators.

### 5.4. Grammar and Parser Recovery

Editors routinely parse incomplete documents using recovery. Completion must not depend on the entire AST being valid. It can rely on parser states near the cursor, partial trees, or a dedicated completion parser to infer context.

### 5.5. Avoiding Reliance on Only the Nearest Keyword

Choosing suggestions based solely on the token immediately before the cursor fails on nested expressions and multiline syntax. Parser states and delimiter stacks provide much more reliable context.

## 6. Completion Based on Scope and Symbol Tables

Scopes determine which symbols are accessible at the current position.

### 6.1. Lexical Scope

In nested scopes, inner declarations can shadow outer declarations. Completion should prioritize closer symbols according to name resolution rules.

~~~text
let trang_thai = "MOI_TAO"

workflow xu_ly {
    let trang_thai = "DANG_XU_LY"
    log(trang_thai)
}
~~~

In the `log` call inside the workflow, completion should list the local `trang_thai` before the outer variable of the same name.

### 6.2. Visibility

Private or internal symbols must not be suggested from modules lacking access. Public APIs can be suggested via appropriate imports or namespaces.

### 6.3. Imports and Namespaces

Completion can suggest imported symbols, symbols in the current namespace, or importable symbols. Selecting an unimported symbol can automatically insert the import as part of the completion edit.

### 6.4. Shadowing

When multiple symbols share a name, the editor must follow exact resolution rules. Displaying distinguishing info like module, symbol kind, or scope helps users pick the right one.

### 6.5. Workspace Index

To suggest symbols from other files, the language server can maintain a project index. The index must update when files change and include only symbols belonging to the workspace or permitted dependencies.

### 6.6. Unresolved Symbols

If the document is incomplete or dependencies are not loaded, some symbols may remain unknown. Completion can offer limited suggestions while distinguishing verified candidates from name-based guesses.

## 7. Type-Directed Completion

Type-aware completion uses the type system to suggest fitting values.

### 7.1. Expected Type

When assigning a value to a property:

~~~text
base_fee: Money = <cursor>
~~~

The editor knows the right-hand expression expects type `Money`. Candidates can include `Money` variables, currency literals, `Money` constructors, or functions returning `Money`.

### 7.2. Member Access

Given:

~~~text
don_hang.<cursor>
~~~

If `don_hang` has type `Order`, completion lists public members of `Order`. It can group fields, methods, and computed properties.

### 7.3. Function Arguments

When typing arguments, the editor can use the function signature to suggest the next parameter, value types, and parameter names:

~~~text
round(value = <cursor>, scale = 2)
~~~

If `value` expects `Decimal`, completion prioritizes `Decimal` expressions.

### 7.4. Generic Types

For generic types such as `List<Order>`, completion inside angle brackets or type argument positions should suggest types satisfying the type parameter's constraints.

### 7.5. Union and Nullable Types

If the expected type is a union, candidates can match any valid branch. If nullable, the editor can suggest `null` or null-handling operators when supported by the DSL.

### 7.6. Incomplete Type Inference

While typing, an expression's type may not yet be resolved. Completion should fall back to syntax and scope, then refine once semantic analysis completes. Do not drop all suggestions just because part of an expression is missing.

## 8. Completion for Domain Values

DSLs often feature domain-specific vocabularies such as statuses, transaction types, regions, units, permissions, or resource names.

### 8.1. Enums

~~~text
enum DeliveryArea {
    NOI_THANH
    NGOAI_THANH
}

policy giao_hang {
    area: DeliveryArea = <cursor>
}
~~~

Completion can suggest the two declared enum values. Once the user types prefix `NGO`, candidate `NGOAI_THANH` moves to the top.

### 8.2. Literals with Units

For a `Duration` type, the editor can suggest literals with valid units such as `milliseconds`, `seconds`, `minutes`, or `hours`. If the type requires `Money<VND>`, completion can provide literal examples with the matching currency.

### 8.3. Registries and Catalogs

Some values originate from external registries like queue names, cloud regions, database schemas, or device types. Completion should access catalogs through an abstraction with caching and clear permissions.

### 8.4. Dynamic Values

If value lists change based on runtime data, the editor can suggest recent values or sample values. Clearly distinguish sample data from guaranteed valid values.

### 8.5. Filtering by Domain Conditions

A status might only be valid when an entity is in a specific prior state. Completion can filter by current state if that information is available and reliable. Otherwise, display candidates along with their applicability conditions rather than guessing state.

## 9. Ranking and Ordering Candidates

A single position may have dozens or thousands of candidates. Ranking determines which items appear at the top of the list.

### 9.1. Exact Prefix Match

Candidates starting with the prefix usually rank higher than candidates merely containing the substring in the middle. Exact matches and case-sensitive matches can rank above fuzzy matches.

### 9.2. Context Relevance

Candidates matching the expected type, scope, and grammar must be prioritized. A function with a matching name that is invalid at the current position should not top the list simply due to name similarity.

### 9.3. Recency and Frequency

The editor may factor in recently or frequently used symbols. However, recency must never override syntactic, type, or access-control constraints.

### 9.4. Proximity

Symbols in closer scopes can outrank symbols from distant modules. Candidates in the same file or block are usually more relevant than those elsewhere.

### 9.5. Relevance Score

A system might compute a composite score:

~~~text
score =
    prefix_match_weight
  + syntax_context_weight
  + type_match_weight
  + scope_proximity_weight
  + usage_frequency_weight
~~~

This is a conceptual model. Weights and combination logic must be tuned empirically; do not treat this illustrative formula as a mandatory standard.

### 9.6. Stable Ordering

When multiple candidates tie in score, use a deterministic tie-breaker such as symbol kind, name, or declaration location. A list that jumps around unpredictably while typing is hard to select from.

### 9.7. Avoiding Over-Prioritizing Popularity

Globally popular candidates may not fit the current project. Context and validity always outweigh global usage counts.

## 10. Fuzzy Matching and Prefix Filtering

Users may omit characters, mistype a letter, or vary casing. Fuzzy matching helps locate near matches.

### 10.1. Prefix Matching

If the prefix is `don`, candidates `DonHang` or `don_hang` can match depending on casing and naming convention rules.

### 10.2. Subsequence Matching

Subsequence matching allows prefix characters to appear in order without being contiguous. For example, `dHg` can match `DonHang`. This is handy for long names, though it can surface unexpected matches.

### 10.3. Camel-Case Matching

For camelCase or PascalCase names, the editor can match word initials. For example, `dH` matches `DonHang`.

### 10.4. Typo Tolerance

Edit distance or approximate matching can suggest names when a user mistypes a character. Typo-tolerant candidates should rank below exact matches.

### 10.5. Case Sensitivity

A DSL may be case-sensitive or case-insensitive. Completion must follow language semantics, though filtering can be case-insensitive as long as it only filters the list without altering the inserted symbol name.

### 10.6. Bounding Results

Fuzzy matching across a large workspace can be expensive. Limit candidate counts, use indexes, and defer broad searches when the prefix is very short.

## 11. Snippets and Placeholders

Snippets insert multi-part templates with fields for the user to fill in.

### 11.1. Declaration Snippets

A `policy` snippet might insert:

~~~text
policy $1:ten_policy {
    area = $2:NOI_THANH
    base_fee = $3:30000 VND
    $0
}
~~~

The tab-stop syntax above is illustrative; actual syntax depends on the editor or protocol. Users can jump from the policy name to `area`, `base_fee`, and finally the exit position.

### 11.2. Placeholders and Tab Order

Placeholders should follow a logical order matching how users complete the construct. Default values should be valid under the grammar and type system whenever possible.

### 11.3. Multiline Snippets

Multiline snippets must match the indentation of the insertion point. When inserted inside an indented block, the editor should apply base indentation so structure stays aligned.

### 11.4. Context-Aware Snippets

A snippet can vary by model kind. For instance, a data-sync task might need `timeout` and `retry`, whereas a computation task needs input/output types. Completion should offer snippets only in matching contexts.

### 11.5. Snippets and Format-on-Type

After inserting a snippet, a formatter or indentation engine may normalize whitespace. Ensure tab stops still point to the right positions after formatting.

## 12. Triggers and Requesting Completion

Completion can be invoked manually or automatically.

### 12.1. Manual Invocation

The user presses a completion shortcut to request suggestions at the current position. Manual invocation is useful when the editor does not auto-open or when the user wants to view all options.

### 12.2. Automatic Triggers

The editor can auto-trigger completion after typing:

- Part of an identifier.
- A dot for member access.
- A colon for a type annotation.
- An opening parenthesis for arguments.
- A DSL-specific special character.

### 12.3. Trigger Characters

A language server can declare trigger characters. When the user types one, the client sends a completion request. Avoid registering every punctuation mark as a trigger, as that creates noisy popups and excess requests.

### 12.4. Retriggering

While the popup is open, subsequent characters can prompt the server to recompute candidates—for example, typing more of a prefix or typing a dot to start member access.

### 12.5. Debouncing

Debouncing delays requests briefly to coalesce rapid keystrokes. Delays that are too long make completion feel sluggish; delays that are too short generate redundant requests.

### 12.6. Respecting User Preferences

Some users dislike popups appearing constantly. The editor should allow configuring automatic completion, manual invocation, and trigger types.

## 13. Inserting a Completion Item into the Document

Candidates are useful only when inserted at the right position with the right text.

### 13.1. Insert Text

A completion item can insert a simple string such as a symbol name or keyword.

### 13.2. Text Edit Range

If the user has already typed part of a name, the item should replace that prefix. For example, if the document has `donH` and the item is `DonHang`, the editor replaces `donH` with `DonHang` rather than appending the remainder.

### 13.3. Insert and Replace Ranges

Some protocols allow specifying both an insert range (when continuing to type) and a replace range (when accepting the item). This handles cases where the cursor is mid-identifier or followed by a suffix.

### 13.4. Commit Characters

A commit character accepts the currently selected item and inserts or processes that character as well. For instance, typing a dot can accept a variable name and immediately open member completion. Avoid swallowing or duplicating the commit character.

### 13.5. Additional Text Edits

Selecting a symbol may require adding an import or adjusting a namespace. A completion item can carry additional text edits elsewhere in the file. These edits must not overlap and must be applied atomically as one consistent operation.

### 13.6. Avoiding Edits Outside Expected Bounds

Completion should replace only the intended prefix or designated span. Deleting surrounding whitespace, comments, or adjacent tokens can corrupt user data.

## 14. Display Details for Each Suggestion

A list of bare names is sometimes insufficient to tell candidates apart.

### 14.1. Label

The label is the primary name shown in the list, such as `tong_tien` or `retry_count`.

### 14.2. Kind

Kind indicates whether the candidate is a keyword, variable, function, class, enum member, property, module, or snippet. Icons or grouping can reflect `kind`.

### 14.3. Detail

Detail provides short metadata such as type or signature:

~~~text
tong_tien    Money<VND>
round        (value: Decimal, scale: Integer) -> Decimal
~~~

### 14.4. Documentation

Documentation explains purpose, units, defaults, or usage examples. Detailed documentation can be fetched lazily when the user highlights or hovers a candidate to keep the initial list fast.

### 14.5. Sort Text and Filter Text

`sortText` lets the engine order candidates by custom criteria; `filterText` lets a candidate match multiple search forms. Both fields may differ from the display label.

### 14.6. Deprecated and Unavailable Items

Deprecated symbols may still appear to support legacy code, but should be visually marked and ranked below current alternatives. Inaccessible candidates should not be presented as valid choices.

## 15. Language Server Protocol Integration

The Language Server Protocol (LSP) standardizes communication between editor clients and language servers. Completion is one of its core services.

### 15.1. Completion Request

The client sends a completion request with the text document URI, cursor position, and context info. The server returns a list of completion items or a `CompletionList`.

### 15.2. Completion Item

A `CompletionItem` can include `label`, `kind`, `detail`, `documentation`, `sortText`, `filterText`, `insertText`, `textEdit`, `additionalTextEdits`, `commitCharacters`, and `command`.

### 15.3. Snippet Format

LSP supports snippet formatting in `insertText` when the client advertises snippet capability. The server must check client support before emitting snippet syntax.

### 15.4. Resolving Completion Items

The server can return a lightweight list first, then populate `documentation` or `detail` when the client calls `completionItem/resolve`. This reduces upfront cost when candidate sets are large.

### 15.5. Incomplete Results

`CompletionList` can set `isIncomplete` to signal that the list is partial and must be re-queried as the prefix changes. This helps when symbol indexes are huge or backed by remote queries.

### 15.6. Client Capabilities

The server must inspect client capabilities such as snippet support, Markdown documentation, insert/replace edits, and completion item tags. Never send features the client does not understand.

### 15.7. Synchronization and Document Versions

Completion must reflect the latest document content received by the server. If an older request finishes after a newer one, client or server must avoid displaying stale results.

## 16. Completion Engine Architecture

A completion engine can be split into independent stages for extensibility and testability.

~~~mermaid
flowchart TD
    A[Editor request and cursor] --> B[Document snapshot]
    B --> C[Lexical and parser context]
    C --> D[Semantic scope and expected type]
    D --> E[Candidate providers]
    E --> F[Filter and validate]
    F --> G[Rank and deduplicate]
    G --> H[Build completion items]
    H --> I[Return to editor]
~~~

### 16.1. Document Snapshot

The engine requires a consistent snapshot of the document at request time. If the document changes during analysis, results must be version-tagged so applicability can be checked.

### 16.2. Context Analyzer

The context analyzer determines lexical, syntactic, and semantic context at the cursor. It can consult parser state, partial AST, symbol tables, and type inference.

### 16.3. Candidate Providers

Each provider supplies one category of candidates: keyword provider, scope symbol provider, member provider, type provider, enum provider, snippet provider, or import provider.

### 16.4. Filter and Validate

Filters eliminate candidates invalid under grammar, visibility, type, or permissions. Prefix and fuzzy matching can run at this stage or during ranking.

### 16.5. Rank and Deduplicate

Multiple providers may return the same symbol. The engine must deduplicate entries and keep the best display metadata. Ranking combines match quality, context, and usefulness.

### 16.6. Completion Item Builder

The builder converts internal candidates into editor API or LSP items, populating labels, kinds, documentation, insertion edits, and commit characters.

### 16.7. Cache

Candidates or symbol indexes can be cached. Caches must be invalidated when files, dependencies, imports, or models change; stale caches can suggest deleted names or outdated types.

## 17. Incremental Updates and Performance

Completion is triggered frequently while the user types, so latency and compute cost directly shape the experience.

### 17.1. Incremental Parsing

Rather than re-parsing the whole project on every keystroke, the editor can update the syntax tree around the edit and reuse unaffected subtrees. Completion needs up-to-date parse state at the cursor.

### 17.2. Incremental Semantic Analysis

Editing a declaration can affect scopes or types in dependent regions. The semantic engine should recompute affected parts and update the symbol index.

### 17.3. Caching by Document Version

Cached results must be keyed by document version or dependency generation. Once version changes, never serve results tied to an outdated snapshot.

### 17.4. Bounding Candidates

There is no need to send tens of thousands of candidates to the editor. Cap item counts, paginate, or return `isIncomplete` so the client re-queries once the prefix grows.

### 17.5. Avoiding Slow Synchronous Queries

Completion must never block on slow network or database calls on the UI thread. Remote data needs caching, timeouts, and fallbacks. If remote results are unavailable, return local candidates first and update later if supported.

### 17.6. Canceling Stale Requests

As the user keeps typing, earlier requests become obsolete. The server should support cancellation or drop stale work to save resources.

### 17.7. Measuring Latency

Track request-to-response latency, percentile latencies, candidate counts, and cache hit rates. A useful completion engine must respond rapidly on common interactions even in large workspaces.

## 18. Handling Incomplete Documents

Completion must work while the user is actively typing, even when the parser cannot build a complete AST.

### 18.1. Partial Syntax Trees

Parser recovery can produce incomplete or error nodes. The context analyzer uses still-identifiable nodes to keep providing suggestions.

### 18.2. Cursor Inside an Identifier

When the cursor sits in the middle of an identifier, the engine must identify both prefix and suffix to construct an accurate replacement range. Do not assume the cursor is always at the end of a word.

### 18.3. Cursor After a Delimiter

After a dot, comma, colon, or opening bracket, parser state changes. Triggering completion should account for the delimiter kind and surrounding grammar.

### 18.4. Cursor Inside a String

Inside a string literal, suggestions can include string-valued enum options, paths, or schema keys. Apply proper escaping to inserted text and suppress outside language keywords.

### 18.5. Cursor Inside a Comment

Normally language completion is suppressed inside comments. However, some DSLs support comment directives such as TODOs, suppressions, or doc references; those require dedicated providers.

### 18.6. Missing Brackets or Unclosed Blocks

Recovery enables the parser to determine the nearest enclosing block. Completion should not lose all context merely because a closing brace at the end of the file is missing.

### 18.7. Incomplete Semantic Models

While a declaration is mid-edit, its symbol may lack a full type or name. The engine should track confidence and avoid making overly strict guesses from incomplete data.

## 19. Imports and Multi-File Completion

In modular DSLs, symbols may be defined in other files or packages.

### 19.1. Qualified Names

Users may type a namespace or module and then pick a symbol:

~~~text
use inventory.<cursor>
~~~

Completion can list child modules or symbols under that namespace.

### 19.2. Auto-Import

When selecting an unimported type, the editor can insert the short name at the cursor and add an import at the top of the file. Handle duplicate imports, aliases, namespace collisions, and import ordering.

### 19.3. Workspace Symbol Index

The index should store name, kind, type, visibility, module, source location, and metadata. When files are renamed or deleted, update the index so deleted symbols are not suggested.

### 19.4. Dependency Packages

Completion can surface symbols from package dependencies. Restrict to the resolved dependency version and public visibility rather than scanning internal library classes.

### 19.5. Lazy Loading

In large workspaces, load indexes per module or namespace on demand as the user types. This reduces startup time and memory footprint.

## 20. Completion for Functions, Parameters, and Expressions

DSLs often feature domain functions, built-in functions, and expression operators.

### 20.1. Function Completion

When typing a function name, completion can show its signature, return type, and description.

~~~text
contains(collection: List<T>, value: T) -> Boolean
round(value: Decimal, scale: Integer) -> Decimal
~~~

### 20.2. Parameter Name Completion

In calls using named arguments, the editor can suggest parameters not yet supplied. Already supplied parameters should be excluded unless the DSL permits repeats.

### 20.3. Parameter Hints

Parameter hints show parameter names and types while the cursor is inside a call. This is related to but distinct from completion: it explains the current argument slot rather than proposing new text to insert.

### 20.4. Overload Resolution

If a function is overloaded, the editor can inspect arguments already entered to determine matching overloads. When information is insufficient, display candidate signatures ranked by compatibility.

### 20.5. Expected Expressions

After an operator, completion can propose variables, literals, function calls, or grouped parentheses. Candidates must respect operator precedence and expression types.

### 20.6. Operator Completion

A DSL may define domain operators such as `in`, `contains`, `matches`, or `within`. Completion should suggest operators valid for the left-hand type and grammar, avoiding inapplicable operators.

## 21. Completion for Schemas, Paths, and External Resources

Some DSLs reference files, schemas, or externally managed resources.

### 21.1. Path Completion

When the cursor is at a path position, the editor can list permitted directories and files within the project scope. Paths should be normalized per DSL rules and must not expose directories outside the workspace.

### 21.2. Schema Key Completion

In schema-backed configuration, completion can suggest valid keys, value types, required fields, and descriptions. If the schema is versioned, candidates must match the declared version.

### 21.3. Resource Catalogs

Infrastructure DSLs can suggest resource types, regions, or cluster names from catalogs. Results must reflect current permissions and carry cache/timestamp policies when data changes.

### 21.4. Database Schemas

In query DSLs, completion can suggest tables, columns, and relations. Track the active schema, aliases, access rights, and metadata cache freshness.

### 21.5. Never Execute Arbitrary Queries

Completion must never execute untrusted DSL code or live queries just to gather suggestions. Data sources should expose read-only metadata APIs with dedicated permissions.

## 22. Integration with Formatters and Other Editor Features

Completion typically works alongside hover, signature help, diagnostics, rename, and formatting.

### 22.1. Hover

Hover explains the symbol under the cursor. Completion documentation can reuse the same description source to keep text consistent.

### 22.2. Diagnostics

Completion can use semantic analysis results to filter out invalid symbols or suggest close matches. Still, completion must continue working even while diagnostics are refreshing.

### 22.3. Rename

Symbol rename updates all resolved references. Completion should share the same symbol identity so it never suggests an outdated name or confuses two symbols with the same label.

### 22.4. Formatting

A formatter may run after inserting a snippet or completing a construct. Completion edits must align with indentation rules so the formatter does not unexpectedly re-edit content.

### 22.5. Signature Help

Signature help displays the function signature and active parameter while typing arguments. Completion can suggest parameter names; signature help explains the current parameter's slot and type.

### 22.6. Code Actions

A completion item can include a command or additional edits, but broad changes should be clearly communicated. Never perform sweeping mutations solely because the user picked a suggested name.

## 23. User Experience and Accessibility

The completion list must be legible, easy to control, and avoid obscuring text being typed.

### 23.1. Grouped Display

Keywords, variables, functions, types, and snippets can be grouped. Grouping clarifies candidate roles, but avoid creating too many tiny groups that make scanning harder.

### 23.2. Keyboard Navigation

Users need Up/Down navigation, Enter or Tab acceptance per configuration, Escape dismissal, and type-to-filter behavior.

### 23.3. Avoiding Premature Insertion

Automatically accepting the top candidate when typing a delimiter can cause surprising edits. Commit characters and auto-insertion must be designed carefully.

### 23.4. Clear Descriptions

Labels should be concise; details should state type or origin; documentation should explain meaning. Avoid leaking stack traces or internal compiler class names in popups.

### 23.5. Screen Readers

Candidates need names and kinds readable by assistive technology. Do not rely on color or icons alone to distinguish keywords from functions.

### 23.6. Controlling Size and Latency

Popups should not dominate the screen. Keep placement near the cursor, update quickly, and avoid flickering when the list changes.

### 23.7. Personal Configuration

Allow toggling automatic completion, customizing triggers, capping candidate counts, and choosing commit behavior. Experienced users often want fewer automatic popups than DSL beginners.

## 24. Security and Privacy

Completion may access workspaces, dependencies, and external catalogs. It must enforce the same security policies as other analysis features.

### 24.1. Workspace Boundaries

Indexes must not read or suggest files outside project scope and granted permissions. Path completion must prevent path traversal and avoid revealing sensitive locations.

### 24.2. Access Control

Do not suggest symbols or resources the user lacks permission to view. Invalidate caches whenever permissions change.

### 24.3. Avoiding Arbitrary External Transmission of Source

Completion requests may include in-progress code. When using remote services, establish clear policies on transmitted data, retention, and access control. Prefer local processing whenever sufficient.

### 24.4. Never Execute Candidates

Candidate generation must rely on metadata and static analysis. Never execute arbitrary project functions or scripts just to build a suggestion list.

### 24.5. Secret Filtering

Never suggest or expose secret values in documentation or completion details. If the DSL references a secret store, you may suggest permitted secret names without revealing their contents.

### 24.6. Auditing and Telemetry

If collecting telemetry on selected candidates, restrict data so sensitive values or source code are never logged. Collect aggregate latency and candidate-kind metrics rather than raw prefixes.

## 25. Testing Code Completion

Completion must be tested across cursor positions, document contents, semantic contexts, and insertion behavior.

### 25.1. Cursor-Marker Tests

Test fixtures can use a special marker to denote where completion is requested:

~~~text
policy giao_hang {
    area = <|>
}
~~~

The test runner strips the marker, sends a request at the corresponding offset, and compares returned candidates against expectations.

### 25.2. Syntactic Context Tests

Test file level, blocks, lists, expressions, strings, comments, and post-delimiter positions. Each context must yield the appropriate candidate set.

### 25.3. Scope and Visibility Tests

Construct nested variables, shadowed symbols, private members, imports, and external modules. Verify candidates are filtered strictly by name resolution.

### 25.4. Type Tests

Test expected types, member access, overloads, generics, nullables, and incomplete expressions.

### 25.5. Prefix and Ranking Tests

Test exact matches, case-insensitive matches, camel-case, fuzzy matches, and tie-breaking. Ordering must remain deterministic for identical inputs.

### 25.6. Insertion Tests

Accept candidates and verify resulting text edits, replacement ranges, commit characters, additional import edits, snippet tab stops, and indentation.

### 25.7. Incomplete Document Tests

Test missing closing delimiters, half-typed identifiers, broken expressions, and empty documents. Completion must continue offering useful candidates.

### 25.8. LSP Capability Tests

Test clients with and without support for snippets, Markdown docs, `resolve`, and insert/replace edits. The server must return compatible payloads.

### 25.9. Performance Tests

Measure latency on small and large workspaces, high symbol counts, rapid consecutive requests, and cancellation. Verify cache invalidation after file or dependency edits.

### 25.10. Security Tests

Test paths outside the workspace, unauthorized symbols, secrets, untrusted metadata, and executable templates/helpers. Completion must never leak or run out-of-scope content.

## 26. Comprehensive Example: Completion for a Delivery DSL

Suppose the domain model declares:

~~~text
enum DeliveryArea {
    NOI_THANH
    NGOAI_THANH
}

class DonHang {
    id: OrderId
    tong_tien: Money<VND>
    ngay_tao: Date
    trang_thai: OrderStatus
}

enum OrderStatus {
    MOI_TAO
    DA_XAC_NHAN
    DANG_GIAO
    DA_HUY
}
~~~

The user is writing:

~~~text
policy giao_hang {
    area: DeliveryArea = <cursor>
    when don_hang.<cursor>
}
~~~

### 26.1. Suggestions for the `area` Property

The expected type is `DeliveryArea`. The completion provider queries enum members and returns:

- `NOI_THANH`
- `NGOAI_THANH`

Candidates carry kind `enum member`, detail showing the owning enum, and documentation describing applicability if defined.

### 26.2. Suggestions After `don_hang.`

The semantic analyzer determines `don_hang` has type `DonHang`. The member provider lists `id`, `tong_tien`, `ngay_tao`, and `trang_thai` according to visibility. Once the user types prefix `tong`, ranking moves `tong_tien` to the top.

### 26.3. Suggestions After a Comparison Operator

In the expression:

~~~text
when don_hang.tong_tien >= <cursor>
~~~

The expected type is `Money<VND>`. Completion can suggest variables of the same type, currency literals, and functions returning `Money<VND>`. Values of type `Date` or `OrderStatus` are filtered out.

### 26.4. Snippet Suggestions

When the user types prefix `pol` at file level, the editor can suggest a `policy` snippet containing name, condition, and block. Accepting the snippet steps the cursor through each placeholder to fill in.

### 26.5. Auto-Import

If `OrderStatus` resides in another module, completion can propose the symbol and add the corresponding import. If multiple modules define a type with the same name, `detail` displays the module so the user can disambiguate.

### 26.6. Incomplete Documents

If a closing block brace is missing at the end of the file, parser recovery preserves the `policy` context. Completion continues suggesting properties and expressions instead of treating the entire document as unparseable.

## 27. Common Mistakes

### 27.1. Suggesting Every Symbol in the Project

Overly broad lists make selection difficult and expose invalid symbols. Filter by grammar, scope, type, and visibility.

### 27.2. Relying Only on Static Keywords

Completion that lists only keywords cannot assist with domain names, member access, enums, imports, or types. DSL editors must leverage the semantic model.

### 27.3. Working Only When the File Parses Cleanly

Users frequently type in temporarily broken states. Completion must build on partial parses and parser recovery.

### 27.4. Unstable Ranking

Lists that constantly shuffle order cause mis-selections. Use deterministic tie-breakers and prevent popularity scores from overriding context.

### 27.5. Inserting Wrong Replacement Ranges

Appending text instead of replacing the prefix properly causes duplicated identifiers or corrupted suffixes. Test cursors placed mid-word.

### 27.6. Auto-Import Creating Conflicts

Adding imports without checking name collisions or aliases can introduce ambiguity. Import edits must be validated against the symbol resolver.

### 27.7. Slow Completion

Running network queries or synchronous full-project analysis on every keystroke freezes the editor. Use incremental analysis, caching, cancellation, and timeouts.

### 27.8. Serving Stale Data

Candidates from an outdated symbol index can point to deleted symbols or old types. Version caches and invalidate accurately.

### 27.9. Ignoring Client Capabilities

Sending snippets or edit formats unsupported by the client can insert broken text. Check client capabilities in the language server.

### 27.10. Leaking Sensitive Information

Suggesting unauthorized paths, secrets, or restricted resources leaks sensitive data. Completion must enforce workspace boundaries and access control.

## 28. Design Principles for DSL Completion

A strong completion engine balances accuracy, speed, and clarity.

### 28.1. Context Before List Breadth

Prefer fewer, contextually accurate candidates. Apply grammar, scope, type, and visibility filters before ranking.

### 28.2. Share the Semantic Model

Completion should share symbol identities, type systems, and name resolution with the compiler so it does not propose constructs the compiler rejects.

### 28.3. Support Partial Documents

Parser recovery and incremental analysis keep completion functional while documents are half-typed.

### 28.4. Predictable Insertion

Every item needs a clear label, fitting kind, accurate insertion range, and consistent commit behavior.

### 28.5. Separate Providers

Keyword, symbol, member, type, enum, snippet, and import providers can evolve independently while sharing filtering, ranking, and item building.

### 28.6. Optimize for Interactivity

Caching, debouncing, cancellation, candidate caps, and lazy resolution cut latency. Tag results with document versions.

### 28.7. Respect Permissions and Data Policies

Never suggest out-of-scope symbols, expose secrets, or execute arbitrary code to compute candidates.

### 28.8. Test Real User Flows

Tests should check not only whether a candidate appears, but also ordering, insertion, snippets, imports, cursor placement, and resilience on broken documents.

## 29. Key Terminology

| Term | Meaning |
|---|---|
| Code Completion | Proposing content that can be entered next at the cursor position |
| Autocomplete | Common name for automatic completion suggestions |
| IntelliSense | Suite of context-aware code authoring assistance features |
| Completion Item | A candidate shown to the user that can be accepted |
| Prefix Matching | Filtering candidates starting with the typed string |
| Fuzzy Matching | Finding approximate candidate matches without exact prefixing |
| Ranking | Ordering candidates by relevance |
| Scope | Region governing which symbols are accessible |
| Symbol Table | Data structure storing declared symbol information |
| Expected Type | Type an expression at the current position must satisfy |
| Member Completion | Suggesting members following object member access |
| Snippet | Template code block containing placeholders or tab stops |
| Trigger Character | Character causing the editor to automatically request completion |
| Commit Character | Character accepting a candidate and continuing input |
| Replacement Range | Text span replaced when a suggestion is accepted |
| Auto-import | Automatically inserting an import when picking an external symbol |
| Partial Parse Tree | Incomplete syntax tree built when a document has syntax errors |
| Incremental Parsing | Updating parse results limited to changed regions |
| Completion Provider | Component supplying a category of candidates |
| Completion Resolve | Lazily populating details or documentation for a returned candidate |
| LSP | Protocol for communication between editors and language servers |
| Client Capabilities | Features supported by the editor client |
| Cache Invalidation | Discarding cached data when underlying inputs change |
| Signature Help | Displaying function signatures and parameters during a call |

Code completion is an essential part of authoring a DSL in an editor. It combines parser context, scope, type information, and domain data to propose valid choices right at the cursor. A useful completion engine ranks by context, inserts over exact spans, supports snippets and imports, keeps working on incomplete documents, responds quickly, and enforces access rules. By sharing the semantic model with the compiler and testing both candidate generation and insertion behavior, completion helps users write DSLs faster, make fewer errors, and understand the language's full capabilities.
