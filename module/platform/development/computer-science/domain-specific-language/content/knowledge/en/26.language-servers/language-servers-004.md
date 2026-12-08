# Real-Time Diagnostics

## 1. Real-time diagnostics in a Language Server

A Domain-Specific Language (DSL) typically has its own syntax, data types, business rules, and resources. When users write a DSL in an editor, they need early feedback on which parts have syntax errors, which names are undeclared, which expressions have incompatible types, or which configurations violate domain rules.

**Real-time diagnostics** is the ability to analyze a document while the user is editing it and send diagnostic results back to the editor with low latency. Diagnostics can appear shortly after the user pauses typing, after saving a file, or when a dependent document changes.

In the Language Server Protocol (LSP) architecture, the language server performs language analysis and sends or returns diagnostics to the language client. The editor can render error squiggles, warning icons, hover explanations, the Problems list, and code fix actions.

For example, the user is writing:

~~~text
pipeline "daily-sales" {
    source "orders.csv"
    filter amount > "high"
    output "sales.csv"
}
~~~

The parser can recognize the statement structure. The semantic analyzer knows `amount` is numeric while `"high"` is a string, so it creates a diagnostic for an incompatible type comparison. The language server converts that diagnostic into LSP positions and metadata so the editor highlights the offending expression.

Real-time diagnostics aim to:

- Detect syntactic and semantic errors as early as possible.
- Pinpoint the exact relevant location in the document.
- Explain the cause with understandable messages.
- Update results as content changes.
- Avoid showing stale results from previous document versions.
- Keep the editor responsive even in large workspaces.
- Provide stable metadata to integrate with the Problems panel, code actions, and other tools.

Here, "real-time" does not mean every keystroke must be analyzed synchronously during typing. A good language server typically uses debouncing, cancellation of stale work, incremental analysis, and background processing to balance latency against computational cost.

## 2. Diagnostics and error categories

A diagnostic is a structured description of an issue or piece of information that the language server attaches to a document location. It is not necessarily a fatal error. A diagnostic can be an error, warning, information, or hint.

### 2.1. Syntax diagnostics

The parser detects text that violates the grammar:

~~~text
pipeline "daily" {
    source "orders.csv"
    filter amount >
}
~~~

After the greater-than sign, the parser expects an expression. The language server can report a missing operand at the end of the line or immediately after the operator.

### 2.2. Semantic diagnostics

The syntax may be valid while the meaning is invalid:

~~~text
filter unknown_field > 10
~~~

If the source schema has no `unknown_field`, the name resolver or semantic analyzer reports an unrecognized reference.

### 2.3. Type diagnostics

~~~text
filter order_total > "expensive"
~~~

If `order_total` is numeric, comparing it with a string may be invalid. The diagnostic should indicate the actual type and the expected type.

### 2.4. Domain rule diagnostics

~~~text
service "billing" {
    replicas 0
}
~~~

The value may have the valid type `Integer` yet violate a domain rule requiring `replicas` to be greater than or equal to 1. This is a validation diagnostic, not a parser error.

### 2.5. Lint and quality diagnostics

~~~text
let unused_limit = 100
~~~

An unused variable can produce a warning or hint. This is a code quality suggestion and does not necessarily prevent the program from running.

### 2.6. Environment diagnostics

The language server may report a missing source file, an uninstalled plugin, an unloadable schema, or an incompatible runtime version. Document errors should be distinguished from environment errors so users know whether to fix their code or system configuration.

## 3. Diagnostic processing architecture

A language server typically receives client events, updates document state, runs analysis, and converts results into LSP messages.

~~~text
Editor
   |
   | didOpen / didChange
   v
Language Server
   |
   v
Document Store
   |
   v
Debounce / Scheduler
   |
   v
Parser
   |
   v
Name Resolution
   |
   v
Type and Domain Analysis
   |
   v
Diagnostic Mapper
   |
   v
LSP Diagnostics
   |
   v
Editor Problems / Decorations
~~~

Core components:

- **Document Store:** retains current content, URI, and version of open documents.
- **Scheduler:** decides when analysis runs, manages debouncing, and cancels obsolete work.
- **Parser:** constructs syntax structures and detects grammar errors.
- **Semantic Analyzer:** resolves symbols, checks types, and validates domain rules.
- **Diagnostic Collector:** gathers issues across multiple stages.
- **Diagnostic Mapper:** translates internal source spans into LSP `Range` and `Diagnostic` objects.
- **Publisher or Request Handler:** sends notifications or responds to pull diagnostic requests.

Not every language server needs strictly separate classes. However, separating responsibilities makes version control, source positioning, and update policies easier to manage.

## 4. Document lifecycle in LSP

The language server must track documents to know which content is being analyzed.

### 4.1. didOpen

When a user opens a document, the client sends `textDocument/didOpen` with URI, `languageId`, `version`, and current content. The server creates document state and can start analyzing immediately.

### 4.2. didChange

When content changes, the client sends `textDocument/didChange`. The message may contain the full new text or incremental text edits depending on the negotiated document synchronization mode.

The server updates the content and version before starting analysis for the new state.

### 4.3. didSave

The client may send `textDocument/didSave` when saving a file. The server can use this event to run checks requiring disk operations or update artifacts tied to saved content.

Do not assume diagnostics only update on save. With proper synchronization settings, diagnostics can update as the user types.

### 4.4. didClose

When a document closes, the server needs to clean up temporary state, cancel running analyses, and clear published diagnostics if required by protocol or client policy. The document may still exist on disk; closing the editor does not mean deleting the file.

### 4.5. Document version

The version identifies which text revision diagnostics belong to. If analysis for version 7 finishes after the document has moved to version 8, the server must not publish the stale results as if they applied to the new content.

## 5. Push diagnostics and pull diagnostics

LSP supports two diagnostic exchange models: server-pushed notifications and client-pulled requests.

### 5.1. Push diagnostics

In the push model, the server sends the `textDocument/publishDiagnostics` notification when results are ready:

~~~json
{
  "jsonrpc": "2.0",
  "method": "textDocument/publishDiagnostics",
  "params": {
    "uri": "file:///workspace/orders.dsl",
    "version": 12,
    "diagnostics": [
      {
        "range": {
          "start": { "line": 2, "character": 11 },
          "end": { "line": 2, "character": 28 }
        },
        "severity": 1,
        "source": "dsl-semantic",
        "code": "DSL-TYPE-004",
        "message": "Cannot compare Decimal value with String."
      }
    ]
  }
}
~~~

Illustrative JSON-RPC example. In LSP, `line` and `character` are zero-based positions; `character` interpretation depends on the negotiated position encoding, defaulting to UTF-16 when no other encoding is negotiated.

Advantages of push:

- Server proactively pushes updates once analysis completes.
- Fits traditional editor workflows.
- Client does not need to poll for results repeatedly.

Caveats:

- Server must manage stale results and publishing order.
- A notification for a URI replaces the previous diagnostic set for that URI.
- Must send an empty list when no issues remain to clear old error markers.

### 5.2. Pull diagnostics

In the pull model, the client sends a `textDocument/diagnostic` request and the server returns a report. Pull diagnostics were added in LSP 3.17.

Request example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "textDocument/diagnostic",
  "params": {
    "textDocument": {
      "uri": "file:///workspace/orders.dsl"
    }
  }
}
~~~

The server can return a full report containing the diagnostic list, or an unchanged report if results have not changed relative to the `resultId` supplied by the client.

Full report example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "kind": "full",
    "resultId": "orders-v12",
    "items": []
  }
}
~~~

`resultId` lets server and client avoid retransmitting unchanged data. The server should only return `unchanged` when it can verify the current report matches the exact result already known by the client.

### 5.3. Workspace diagnostics

Pull diagnostics also support querying diagnostics across the workspace. The server can return results per document and use partial results/progress to stream chunks when the workspace is large.

Workspace diagnostics are helpful when:

- Users want to see errors in unopened files.
- The server needs to update results after shared schemas or modules change.
- Tools want to display overall project health.

The server must respect advertised client capabilities and not assume all clients support the same form of pull diagnostics.

### 5.4. Choosing push or pull

| Criterion | Push | Pull |
|---|---|---|
| Initiator | Server | Client |
| Update mechanism | `publishDiagnostics` notification | `diagnostic` request |
| Caching | Server manages publish state itself | Uses `resultId` and `unchanged` reports |
| Large workspaces | Needs publish strategies and caps | Can use workspace reports and partial results |
| Compatibility | Widely supported by language clients | Depends on capabilities and LSP version |

A server can support one or both models via capability negotiation. Avoid sending duplicate streams of results if the client does not expect them.

## 6. Structure of an LSP Diagnostic

A `Diagnostic` is an object with fields describing location, severity, error code, source, and explanatory message.

Common fields:

| Field | Purpose |
|---|---|
| `range` | Affected text range |
| `severity` | Error, Warning, Information, or Hint |
| `code` | Diagnostic kind identifier |
| `codeDescription` | URI to documentation explaining the code, if any |
| `source` | Name of the component generating the diagnostic |
| `message` | Explanatory text |
| `tags` | Tags such as `Unnecessary` or `Deprecated` |
| `relatedInformation` | Related locations in one or more documents |
| `data` | Extra data preserved for the server to use in code actions or follow-up handling |

Not every field is mandatory. The server should provide sufficient information and keep formatting stable.

### 6.1. Range

A range consists of `start` and `end`. Line and character positions are zero-based. `end` is typically exclusive.

Example:

~~~text
filter amount > "high"
       ^^^^^^^^^^^^^^^
~~~

The diagnostic can attach to the entire comparison expression or just the mistyped string. The range should be precise enough for the editor to highlight the exact text the user needs to fix.

### 6.2. Severity

LSP defines four levels:

| Value | Level | Common meaning |
|---:|---|---|
| 1 | Error | Program or construct is invalid |
| 2 | Warning | Notable issue, though execution/processing may continue |
| 3 | Information | Helpful informational note |
| 4 | Hint | Light suggestion or improvement tip |

Severity reflects the diagnostic level under DSL policy, not necessarily priority across every editor UI.

### 6.3. Code and source

Codes should remain stable across releases if external tools use them for filtering, documentation links, or tests. Examples:

- `DSL-PARSE-001`: missing closing brace for block.
- `DSL-NAME-002`: undeclared name.
- `DSL-TYPE-004`: incompatible operand types.
- `DSL-DEPRECATION-003`: deprecated syntax used.

`source` indicates the component emitting the diagnostic, such as `dsl-parser`, `dsl-typechecker`, or `dsl-linter`.

### 6.4. Tags

`DiagnosticTag.Unnecessary` can mark redundant code. `DiagnosticTag.Deprecated` marks deprecated constructs. Tags help editors style markers appropriately, but do not replace `message` and `severity`.

### 6.5. Related information

An error can involve multiple locations:

~~~text
let total = amount + tax
let amount = "unknown"
~~~

A diagnostic on the addition can also link to the `amount` declaration to explain where the `String` type came from. `relatedInformation` lets the client display related locations, including in other documents if supported by the client.

### 6.6. Data

The `data` field can carry opaque data needed later by the server when handling code actions. Do not use `data` to embed large payloads or sensitive information. Clients may send `data` back in subsequent requests; the server must validate and treat it as untrusted input.

## 7. Mapping source positions to LSP Ranges

Compilers often store positions as byte offsets or code points, while LSP uses `Position` with `line` and `character`. The diagnostic mapper must convert accurately.

### 7.1. Zero-based line and character

In LSP:

- The first line has `line = 0`.
- The first character of a line has `character = 0`.
- `end` position marks the closing boundary of the range.

If the parser uses 1-based lines/columns, the mapper must convert them to zero-based indices.

### 7.2. Position encoding

LSP uses the position encoding negotiated between client and server. UTF-16 is the default when no other encoding is negotiated. Some clients/servers support UTF-8 or UTF-32.

For Unicode outside the Basic Multilingual Plane, the number of UTF-8 bytes, code points, and UTF-16 code units can differ. If the parser computes columns by code point while the client expects UTF-16, ranges will drift on lines with emojis or non-BMP characters.

Character example:

~~~text
A😀B
~~~

In this string, the emoji takes one Unicode code point, two UTF-16 code units, and four UTF-8 bytes. The character offset of `B` therefore depends on the encoding.

### 7.3. Offset to position

A mapper can:

1. Maintain a table of line start offsets.
2. Find the line containing the start and end offsets.
3. Compute the distance in code units from line start to offset.
4. Convert to the negotiated encoding units.
5. Construct the `Range`.

When handling incremental edits, the line offset table must be updated or recomputed for the new text version.

### 7.4. End of file

Errors for missing tokens at the end of a file may require a zero-width range at EOF. For instance, the parser expects a closing brace when input ends. The server should place the position at the end of the document rather than creating an out-of-bounds range.

### 7.5. Multi-line ranges

A diagnostic can span multiple lines. However, an overly wide range causes the editor to underline an entire large block, making it hard to pinpoint the error. Pick the smallest span that still clearly explains the problem.

## 8. Parsing incomplete documents

While typing, text is often incomplete. A parser that only accepts complete programs may report too many transient errors.

For example, the user just typed:

~~~text
pipeline "daily" {
    filter amount >
~~~

The parser can detect the unclosed block and missing expression. Yet the user might simply be about to type the operand on the next line.

### 8.1. Error recovery

An error-recovering parser tries to keep parsing after an error so subsequent constructs are still recognized.

Techniques:

- Panic-mode recovery: skip tokens until a synchronization point like a newline, semicolon, or closing brace.
- Insertion: pretend a missing token exists and continue without modifying actual source.
- Deletion: skip an unexpected token during parsing.
- Error nodes: emit an error node in the AST so later stages can proceed.

### 8.2. Synchronization points

Synchronization points depend on the DSL grammar. For line-oriented DSLs, newlines can work well. For block-oriented DSLs, closing braces or semicolons may be more appropriate.

### 8.3. Avoiding cascade diagnostics

One syntax error can cause many subsequent rules to fail. Emitting every dependent error can flood the editor with dozens of squiggles caused by a single missing brace.

You can:

- Prioritize the root error closest to the first position.
- Use error nodes to isolate damaged regions.
- Skip semantic checks on nodes lacking sufficient information.
- Downgrade severity or suppress diagnostics inferred from the same root cause.

### 8.4. Provisional diagnostics

While the user is typing, some errors may be transient. The server can wait for a short debounce before analyzing or indicate processing status in the UI if supported by the client. Do not extend debouncing so long that the editor feels unresponsive.

## 9. Diagnostic generation pipeline

A pipeline can aggregate results from multiple stages:

~~~text
Current document snapshot
       |
       v
Lexical analysis
       |
       v
Parsing and recovery
       |
       v
Name resolution
       |
       v
Type checking
       |
       v
Domain validation
       |
       v
Lint and deprecation checks
       |
       v
Diagnostic normalization
       |
       v
LSP mapping and publication
~~~

### 9.1. Lexical diagnostics

Detects unclosed literals, invalid escape sequences, or unsupported characters.

### 9.2. Parse diagnostics

Detects unexpected tokens, missing mandatory clauses, or malformed block structures.

### 9.3. Name resolution diagnostics

Detects undeclared symbols, nonexistent imports, duplicate names, or ambiguous references.

### 9.4. Type diagnostics

Checks operands, return types, function arguments, conversions, and type constraints.

### 9.5. Domain diagnostics

Checks required attributes, out-of-range values, inter-attribute relationships, and business rules.

### 9.6. Lint diagnostics

Detects unused variables, deprecated syntax, inconsistent style, or error-prone patterns.

### 9.7. Normalize and deduplicate

Multiple passes may detect the same issue. The diagnostic collector can normalize code, source, range, and severity, then remove duplicates using an appropriate key.

Do not merge two diagnostics merely because their messages match if they refer to different locations or root causes.

## 10. Updating diagnostics quickly and efficiently

Running full analysis after every character can waste resources. Language servers commonly use coordination techniques to avoid unnecessary work.

### 10.1. Debounce

Debouncing waits for a brief quiet period after the last change before starting analysis:

~~~text
onDocumentChange:
    cancel pending timer
    schedule analysis after quiet interval
~~~

If the user types continuously, the server only analyzes once they pause. The delay must balance responsiveness against parser invocation frequency.

### 10.2. Throttle

Throttling caps the maximum analysis frequency, such as running at most once per fixed interval. Unlike debouncing, throttling can still execute while the user types continuously.

### 10.3. Cancellation

When a document changes, analysis work for an older version may no longer be useful. The server should cancel it or mark its output stale.

Cancellation saves CPU, though not every operation can be cancelled immediately. Parser stages or libraries lacking cancellation support may need to check tokens between stages.

### 10.4. Immutable snapshots

Every analysis pass should read a content snapshot with a fixed version. Never let the parser read a buffer being mutated concurrently by `didChange` events.

### 10.5. Dropping stale results

Right before publishing, the server compares the snapshot version with the current version. If they no longer match, discard the result or retain it only if protocol semantics allow and the client can identify the version.

### 10.6. Prioritizing work

Actively edited documents can be prioritized over unopened files. Workspace scans or deep linting can run in the background at lower priority.

## 11. Incremental parsing and incremental analysis

For large documents, re-analyzing everything on every change can be slow. Incremental processing recomputes only affected parts when possible.

### 11.1. Incremental parsing

The parser can reuse syntax nodes or regions unaffected by an edit. This requires the parser to maintain structure and map old offsets to new offsets.

### 11.2. Incremental name resolution

If a declaration changes, only references depending on that symbol may need re-resolution. A dependency graph helps determine the scope.

### 11.3. Incremental type checking

Changing an expression can affect types of parent nodes and dependent uses. A type checker can cache results per node/version and invalidate them when dependencies change.

### 11.4. Workspace dependency graph

One DSL module may import another module or reference a shared schema. When a schema file changes, diagnostics across many documents may need updating even if those files' own contents did not change.

### 11.5. Correct invalidation

Incremental analysis is only correct if all relevant dependencies are recorded. Missing a dependency causes the server to retain stale diagnostics or miss new errors. When uncertain, fall back to full analysis.

## 12. Avoiding stale diagnostics and race conditions

Language servers often run multiple analysis jobs concurrently. Jobs may complete out of launch order.

Example:

1. Version 10 starts analyzing.
2. User edits the file to version 11.
3. Version 11 analyzes quickly and finishes.
4. Version 10 finishes later.

If the server publishes both without checking versions, errors from version 10 can overwrite the newer diagnostics.

### 12.1. Version guard

Attach a version to every analysis job and publish only if that version is still the document's current version.

### 12.2. Generation token

Increment a generation counter on every content change. A job may publish only if its generation still matches the current generation.

### 12.3. Cancellation token

Pass a cancellation token to the parser, analyzer, and workspace access steps. Long-running stages check the token periodically.

### 12.4. Per-document serialization

State updates for a single document can be serialized, while different documents are analyzed in parallel. This reduces races on the document store, though it will not prevent bugs if the analyzer relies on shared mutable caches.

### 12.5. Workspace snapshot

If diagnostics depend on multiple files, track the snapshot or version of the dependencies used. A result might be valid for the current file yet computed against an outdated schema.

## 13. Managing published diagnostics

Diagnostics are visible state in the client. The server must manage replacing and clearing results.

### 13.1. Publish the complete set

With push diagnostics, a `publishDiagnostics` notification for a URI normally replaces all prior diagnostics for that URI. Therefore, the server must send the complete current set, not just the newly changed items.

If the server sends only a new diagnostic without preserving valid existing ones, the existing markers disappear from the editor. Conversely, failing to send an empty list when errors are resolved leaves stale markers visible.

### 13.2. Clearing diagnostics

When a document no longer has errors, send `publishDiagnostics` with an empty diagnostics array for the corresponding URI if using push mode.

### 13.3. Closed documents

When a document closes, the server must clean up state and handle diagnostics according to LSP/client conventions. Do not keep results cached as if the document were still open if version or content may have changed.

### 13.4. Cross-document diagnostics

A change in a schema can cause errors to appear in dependent modules. The server must identify affected URIs and update diagnostics for those documents, or use workspace pull diagnostics if supported by the client.

### 13.5. Diagnostic ownership

If the parser, linter, and plugins all emit diagnostics, the server must merge results and prevent one component from accidentally wiping out another component's diagnostics. Results can be stored per source/pass and aggregated into the final published set.

## 14. Related information and cross-document errors

Many DSL errors can only be explained by linking multiple locations.

Example:

~~~text
module billing {
    import common.money
    calculate total = amount + fee
}
~~~

If `fee` is declared in `common.money` with a different type, the diagnostic on the addition can link to the `fee` declaration in the imported document.

### 14.1. RelatedInformation

Related information can contain a location and message for each related site. The editor can display the declaration location or origin of the error.

### 14.2. Cross-file diagnostics

Some errors do not belong solely to a single file:

- Import cycles.
- Duplicate names across modules.
- Incompatible schemas.
- Two declarations claiming the same resource.
- Dependency version conflicts.

The server should pick a primary URI for the diagnostic and attach related locations.

### 14.3. Workspace analysis

The workspace analyzer can run on project open, when a key file changes, or on demand. Avoid scanning the entire workspace after every keystroke if the cost is too high.

### 14.4. Unopened files

The client may not hold an open buffer for a related file. The server can still read its content from the filesystem or cache subject to permissions and policy. Distinguish disk content from unsaved buffers of open documents.

## 15. Diagnostic codes, severity, and user configuration

A language server often needs to allow configuring the severity of certain rules.

### 15.1. Per-rule severity

Example:

| Rule | Default | Configurable |
|---|---|---|
| Syntax error | Error | Should not be downgraded if document cannot parse |
| Unknown symbol | Error | Depends on permissive mode |
| Unused variable | Warning | Yes |
| Deprecated syntax | Warning | Yes |
| Style preference | Hint | Yes |

Configuration should not disable conditions required to guarantee safe runtime behavior if the DSL mandates them.

### 15.2. Disabling rules

Lint rules can be allowed to be disabled per workspace or file. Disabled scopes must be clearly bounded and must not suppress diagnostics from the core parser or type checker.

### 15.3. Suppression directives

A DSL can support directives to suppress a rule:

~~~text
# diagnostic: disable DSL-LINT-012
let legacy_name = 1
~~~

Suppression should have bounded scope and leave a trace so teams can manage it. If a directive uses an invalid code or targets a nonexistent rule, the server can emit a dedicated diagnostic.

### 15.4. Stable diagnostic codes

Codes should remain stable across releases. Messages can be reworded or translated, while codes serve as reliable identifiers for tooling, documentation, and configuration.

### 15.5. Localization

Messages can be localized according to the client or server locale. Diagnostic codes and structure should remain independent of the display language.

## 16. Code actions and quick fixes

A diagnostic describes a problem; a code action proposes an edit or operation to fix or address it. The two concepts are related yet distinct.

Diagnostic example:

~~~text
Unknown attribute "replica_count".
Did you mean "replicas"?
~~~

A code action can rename `replica_count` to `replicas`.

### 16.1. Code actions from diagnostics

The client can send `textDocument/codeAction` with a range or associated diagnostics. The server returns matching actions.

### 16.2. Quick fixes

A quick fix is a code action targeting a specific issue:

- Add a missing required attribute.
- Fix a closely misspelled symbol name.
- Add an import.
- Convert a literal type.
- Insert a missing closing brace.

### 16.3. Do not auto-modify source inside diagnostics

Diagnostics only report problems. The server must not silently edit document contents merely when publishing diagnostics, unless via a separate protocol feature or explicit client-requested action.

### 16.4. Versioned edits

A `WorkspaceEdit` may need document versions to avoid applying edits to content that changed since the code action was computed. The server should check document versions or use versioned edits as appropriate.

### 16.5. Resolving code actions

If there are many actions or extra data is needed only when the user selects one, the server can use `codeAction/resolve` to compute details lazily, subject to client capabilities.

## 17. Pull diagnostics and result caching

Pull diagnostics can reduce redundant data transfer when content has not changed.

### 17.1. Result ID

The server can generate a `resultId` representing a document's diagnostic set. When the client sends that `resultId` back, the server compares it against the current state.

If results are unchanged, the server returns an `unchanged` report. If changed, it returns a new `full` report.

### 17.2. Result ID must capture all relevant state

`resultId` should reflect every factor affecting diagnostics:

- Document version or content hash.
- Compiler/language server version.
- Schema version.
- Dependency state.
- Diagnostic configuration.
- Related workspace resources.

If a schema changes while the document remains untouched, diagnostics can change. In that case, the old `resultId` is no longer valid.

### 17.3. Full report

A `full` report contains all current diagnostics for the document. The client can replace old results with the new report.

### 17.4. Unchanged report

An `unchanged` report states that results tied to the known `resultId` remain valid. The server must not return `unchanged` merely because document text is unchanged if dependencies or configuration might have changed.

### 17.5. Workspace diagnostics

Workspace diagnostics can return multiple documents, combining partial results and progress so clients do not wait for the entire workspace before receiving initial results. The server must respect negotiated capabilities and ensure reports do not mix inconsistent versions.

## 18. Performance and scalability

Real-time diagnostics must be fast enough not to disrupt editing.

### 18.1. Tiered analysis

Fast passes can run first:

1. Lexing and parsing.
2. Basic syntax checks.
3. Local symbol resolution.
4. Type checking.
5. Cross-document analysis.
6. Deep linting or expensive checks.

Fast results can be updated immediately while deep analysis runs in the background. When using push diagnostics, merge result sets properly rather than letting a fast publish wipe out valid deep diagnostics.

### 18.2. Caching

Caches can store:

- AST by document version.
- Symbol table by module.
- Resolved schemas.
- Per-node analysis results.
- Diagnostics keyed by content/dependency fingerprint.

Caches must invalidate properly when source, schema, config, or dependencies change.

### 18.3. Limiting workspace scans

Large workspaces can contain thousands of files. The server can:

- Scan by module or directory.
- Prioritize open files and nearby dependencies.
- Use file watchers to update changed parts.
- Run deep checks on demand.
- Enforce time limits and diagnostic caps.

### 18.4. Capping diagnostics

A single syntax error can trigger thousands of cascading errors. The server can cap diagnostics per file or pass and emit a summary notice if results were truncated.

### 18.5. Do not block the server event loop

If the transport or server framework uses an event loop, long CPU-bound analyses must not run directly on the event loop. Use a suitable worker executor and return results through thread-safe mechanisms.

### 18.6. Measuring latency

Measure milestones:

- Time `didChange` is received.
- Time the job starts.
- Parse duration.
- Semantic analysis duration.
- Mapping duration.
- Time published or response returned.

These metrics help pinpoint slowdowns in the scheduler, parser, dependency lookups, or LSP communication.

## 19. Diagnostics in DSLs with schemas and external resources

DSLs can reference database schemas, files, plugins, or services. Diagnostics depending on these sources need separate handling.

### 19.1. Schema loading

If a schema has not finished loading, the server may temporarily be unable to determine a field's type. Distinguish pending state from a nonexistent-field error.

### 19.2. External resources

If a source file does not exist, the diagnostic can point out the path. If the filesystem or network is temporarily unreachable, classify it as an environment issue rather than asserting the reference itself is invalid.

### 19.3. Stale schemas

A diagnostic may have been computed against an old schema. When a new schema loads, the server must invalidate dependent results and re-analyze.

### 19.4. Plugin diagnostics

Plugins can contribute diagnostics. The server must identify the source, enforce timeouts, handle plugin failures, and prevent plugins from hanging the language server.

### 19.5. Partial availability

If a metadata source is unavailable, the server can still provide syntax diagnostics and checks that do not depend on that source. Avoid turning temporary unavailability into a flood of false unknown-symbol errors.

## 20. Diagnostics for generated and virtual documents

Some DSLs have generated files, notebook cells, embedded languages, or virtual documents.

### 20.1. Generated source

The compiler might produce an intermediate file from the DSL. Errors in the generated file should map back to the DSL source so users fix the right spot.

### 20.2. Embedded languages

A DSL block might contain SQL or another expression language. The language server can invoke a dedicated analyzer and translate diagnostics back to the corresponding region in the host document.

### 20.3. Virtual documents

A virtual document has its own URI but does not necessarily exist on the filesystem. The server must manage mappings from virtual URIs back to source documents and handle lifecycle updates when the original content changes.

### 20.4. Generated diagnostics without direct source spans

If the compiler creates synthetic nodes, diagnostics can attach to the source construct that generated those nodes or use related information to explain them. Avoid returning invalid or out-of-bounds ranges.

## 21. Security and privacy of diagnostics

Diagnostics can inadvertently leak information from external systems:

- Absolute machine paths.
- Internal hostnames or endpoints.
- Sensitive configuration values.
- Secrets embedded in error messages.
- Usernames or unauthorized resources.

Principles:

- Do not include secrets or credentials in messages.
- Restrict path details to the workspace and user permissions.
- Validate URIs and paths before accessing files.
- Do not trust `diagnostic.data` sent back by the client.
- Control plugins and extensions permitted to analyze the workspace.
- Do not make arbitrary network requests simply because DSL content asks for them.
- Limit message size and diagnostic counts.

Messages should explain enough to fix the issue without exposing data outside what the user is permitted to access.

## 22. Testing real-time diagnostics

Testing must verify diagnostic content as well as update timing and lifecycle.

### 22.1. Position mapping tests

Cover:

- First and last lines.
- Unicode characters outside the BMP.
- Tabs and newlines.
- Zero-width ranges at EOF.
- Multi-line ranges.
- Encoding switches when negotiated by client/server.

### 22.2. Version tests

Launch two analysis jobs for two versions and deliberately let the older job finish after the newer one. Verify stale results do not overwrite newer diagnostics.

### 22.3. Clearing diagnostics tests

Introduce an error, verify the diagnostic is published, then fix the error and verify the diagnostic set is replaced with the updated or empty list.

### 22.4. Incremental edit tests

Send ranged edits and verify the document store matches client content. Cover multiple edits in a single notification if the sync mode permits.

### 22.5. Error recovery tests

Use incomplete documents and verify the server still finds independent errors further down without generating excessive cascading errors.

### 22.6. Cross-file tests

Modify a schema or imported module and verify diagnostics in dependent documents update.

### 22.7. Cancellation tests

Send rapid consecutive changes and verify older work is cancelled or discarded without wasting resources.

### 22.8. Push/pull tests

For push, verify `publishDiagnostics` replaces older sets and clears properly when empty. For pull, verify `full`, `unchanged`, `resultId`, and workspace reports per capability.

### 22.9. Performance tests

Measure latency on small files, large files, large workspaces, and files with many errors. Verify the server remains responsive to interactive requests while deep analysis runs in the background.

## 23. Implementing diagnostics in Java

A Java language server can use the LSP4J library for LSP communication. The examples below illustrate creating and publishing diagnostics; class names come from common LSP4J APIs and may vary by library version.

### 23.1. Creating a Diagnostic

~~~java
import org.eclipse.lsp4j.Diagnostic;
import org.eclipse.lsp4j.DiagnosticSeverity;
import org.eclipse.lsp4j.Position;
import org.eclipse.lsp4j.Range;

Diagnostic createTypeDiagnostic() {
    Diagnostic diagnostic = new Diagnostic();
    diagnostic.setRange(new Range(
        new Position(2, 11),
        new Position(2, 28)
    ));
    diagnostic.setSeverity(DiagnosticSeverity.Error);
    diagnostic.setCode("DSL-TYPE-004");
    diagnostic.setSource("dsl-typechecker");
    diagnostic.setMessage(
        "Cannot compare Decimal value with String."
    );
    return diagnostic;
}
~~~

Positions in this example are zero-based and assume the appropriate encoding. In a real server, ranges must be computed from source spans according to the negotiated position encoding, never hard-coded.

### 23.2. Publishing diagnostics

~~~java
import java.util.List;
import org.eclipse.lsp4j.PublishDiagnosticsParams;

void publish(
        String uri,
        Integer documentVersion,
        List<Diagnostic> diagnostics
) {
    PublishDiagnosticsParams params =
        new PublishDiagnosticsParams(uri, diagnostics);
    params.setVersion(documentVersion);
    client.publishDiagnostics(params);
}
~~~

This example assumes `client` is the server's `LanguageClient`. Before calling `publish`, verify `documentVersion` is still the current version. When no errors remain, pass an empty list.

### 23.3. Diagnostic collector

An internal collector can gather results:

~~~java
import java.util.ArrayList;
import java.util.List;

final class DiagnosticCollector {
    private final List<Diagnostic> diagnostics = new ArrayList<>();

    void add(Diagnostic diagnostic) {
        diagnostics.add(diagnostic);
    }

    List<Diagnostic> snapshot() {
        return List.copyOf(diagnostics);
    }
}
~~~

Each analysis phase can contribute diagnostics. Before publishing, the server can normalize, sort, and deduplicate according to policy.

### 23.4. Asynchronous analysis and version guard

~~~java
void analyzeDocument(DocumentSnapshot snapshot) {
    executor.submit(() -> {
        List<Diagnostic> result = analyzer.analyze(snapshot);

        DocumentSnapshot current =
            documentStore.get(snapshot.uri());

        if (current == null) {
            return;
        }

        if (current.version() != snapshot.version()) {
            return;
        }

        publish(
            snapshot.uri(),
            snapshot.version(),
            result
        );
    });
}
~~~

This is Java pseudocode. `DocumentSnapshot` should be immutable so the analyzer always reads consistent content for a single version. In a real implementation, handle cancellation, executor errors, and closed document state.

### 23.5. Debouncing

A scheduled task can be tracked per URI. Each `didChange` cancels the old schedule and schedules a new one. When the task runs, it grabs the latest snapshot version and starts analysis.

Avoid using a single global timer for all files if typing in one file could continually delay diagnostics for another file.

## 24. Designing stable and usable diagnostics

Diagnostics are the interface between the compiler and the user. Messages should focus on actionable issues.

### 24.1. Specific messages

Weak message:

~~~text
Invalid expression.
~~~

More helpful message:

~~~text
Cannot compare amount of type Decimal with "high" of type String.
Use a numeric value or convert explicitly.
~~~

### 24.2. Distinguishing root errors from cascading consequences

If a missing import leaves many symbols unresolved, prioritize the import diagnostic and avoid generating excessive cascading unknown-symbol errors.

### 24.3. Accurate locations

Attach the diagnostic to the smallest relevant span. If an error stems from a declaration with the wrong type, place the diagnostic on the declaration and use `relatedInformation` at the usage site.

### 24.4. Stable codes

Keep diagnostic codes stable so users can configure lint rules, write tests, and consult documentation. Changing message wording should not require changing codes if the underlying rule remains the same.

### 24.5. Distinguishing analysis states

Finding zero errors can mean the document is valid, or analysis is incomplete, or a dependency has not loaded yet. The server should avoid displaying a "no errors" state if important rules could not actually be checked yet.

## 25. Common pitfalls

### 25.1. Synchronous analysis on the communication thread

Long parses or semantic analyses can prevent the server from handling other requests promptly. Run heavy work on an appropriate executor and return results when finished.

### 25.2. Failing to tie diagnostics to document version

An older job can finish after a newer job and overwrite results. Use snapshots, versions, or generation tokens to reject stale results.

### 25.3. Publishing only changed diagnostics

Push diagnostics normally replace the entire list for a URI. Sending a partial subset can erase still-valid diagnostics. Publish the complete set or use pull/delta mechanisms per protocol.

### 25.4. Not sending an empty list

When errors are fixed, the server must clear old diagnostics. Otherwise, the editor may continue showing outdated squiggles.

### 25.5. Range drift due to Unicode

Using code points or byte offsets as if they were UTF-16 character offsets causes range drift. Convert according to the negotiated encoding.

### 25.6. Emitting too many cascading errors

Poor parser recovery can produce many errors from a single cause. Use error nodes, synchronization points, and gate semantic checks on damaged regions.

### 25.7. Ignoring external dependencies

Schema or module changes can invalidate old diagnostics. Use a dependency graph and invalidation.

### 25.8. Arbitrary severity choices

If everything is an Error, the Problems view loses prioritization value. Classify severity based on impact on program validity and DSL policy.

### 25.9. Confusing diagnostics with code actions

Diagnostics explain issues; code actions apply fixes. Separating the two keeps the client in control of when text changes occur.

### 25.10. Not checking capabilities

Not all clients support every feature for pull diagnostics, related information, code actions, or progress. The server must negotiate capabilities and provide fallbacks.

### 25.11. Caching resultId without dependencies

A document may not change while a schema changes. If `resultId` relies solely on file content, the server can return `unchanged` erroneously.

### 25.12. Messages leaking data

Error messages can contain paths, endpoints, or sensitive configuration values. Only expose information the user is authorized to see.

## 26. Workflow for building real-time diagnostics for a DSL

An implementation workflow can include:

1. **Identify diagnostic categories.** List lexer, parser, name resolution, type, domain, lint, and environment errors.
2. **Design an internal model.** Standardize codes, severities, messages, source spans, related locations, and extra data.
3. **Build a document store.** Track URIs, content, versions, and open/closed states.
4. **Integrate parser recovery.** Allow analyzing incomplete documents while limiting cascading errors.
5. **Integrate semantic analysis.** Resolve symbols, types, and dependencies.
6. **Build a diagnostic mapper.** Translate source spans to LSP `Range`s according to position encoding.
7. **Choose push or pull.** Negotiate capabilities and determine how results are cached.
8. **Add a scheduler.** Debounce, cancellation, prioritization, and worker executors.
9. **Guard versions.** Use snapshots and guards before publishing or returning reports.
10. **Manage diagnostic sets.** Replace in full, clear when empty, and update dependent documents.
11. **Add code actions.** Provide quick fixes decoupled from diagnostics.
12. **Optimize incremental analysis.** Cache and invalidate based on dependencies.
13. **Add observability.** Measure change receipt, analysis, and publish durations.
14. **Test protocol and positions.** Cover Unicode, versions, cancellation, pull/push, workspace, and cross-document errors.
15. **Control permissions and data.** Prevent secret leakage or out-of-scope resource access.

The goal is to make diagnostics accurate, version-consistent, and fast enough to support users while writing the DSL.

## 27. Self-assessment questions

1. What are real-time diagnostics and what role does a Language Server play?
2. Distinguish between syntax, semantic, type, domain-rule, and lint diagnostics.
3. How do push diagnostics differ from pull diagnostics?
4. What are the key fields of an LSP `Diagnostic`?
5. What severity levels exist in LSP?
6. Why do LSP `Position`s use zero-based indices and why does position encoding matter?
7. How can UTF-8, UTF-16, and Unicode code points produce different offsets?
8. How does parser recovery make diagnostics more useful while the user is typing?
9. What problems do debouncing, throttling, and cancellation solve?
10. Why must analysis results be tied to document versions?
11. How does incremental analysis require a dependency graph and invalidation?
12. Why should `publishDiagnostics` send the complete set and send an empty list when no errors remain?
13. How does `RelatedInformation` assist cross-document diagnostics?
14. How does a diagnostic differ from a code action and a quick fix?
15. Beyond document content, what factors must `resultId` in pull diagnostics reflect?
16. Describe how to handle an imported schema changing when the open DSL file itself has not changed.
17. Which metrics help evaluate latency and scalability of real-time diagnostics?
18. Propose a diagnostic architecture for a DSL with a parser, type checker, external schema, and multiple dependent files; explain how to avoid stale results.
