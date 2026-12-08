# Incremental Updates

A Language Server provides language services to an editor such as parsing, error diagnostics, completion suggestions, go to declaration, find references, syntax highlighting, and hover information. Users modify documents continuously: adding a character, deleting an expression, renaming a variable, or pasting a code block. If the server had to re-analyze the entire workspace after every edit, responsiveness would suffer and resources would be wasted. **Incremental updates** is the approach of processing only the data or results affected by a change while reusing everything that remains valid.

For example, a 20,000-line DSL file defines many entities and workflows. The user edits a property name in a rule at line 8,500. The Language Server needs to receive the exact modified text span, update the document snapshot, re-analyze the relevant syntactic region, identify affected symbols and diagnostics, and publish results for the right document version. Modules independent of that change can keep using their existing analysis results.

Incremental updates are not merely receiving a small text edit instead of the whole file. They form an end-to-end strategy spanning document synchronization, version management, buffer structures, lexers/parsers, semantic analysis, dependency graphs, caching, diagnostics, and editor features. A system that updates only the text buffer incrementally while re-running all analyses from scratch has not yet realized the full benefits of incremental processing.

## 1. What are incremental updates?

An incremental update applies one or more edits to the current state and then recomputes only outputs that may be affected. Prior state is reused wherever the system determines it remains valid.

In a Language Server, updates can be incremental at multiple levels:

- **Incremental document synchronization:** the client sends changed text spans rather than the entire document.
- **Incremental text storage:** the buffer applies edits without copying large strings in full.
- **Incremental lexing:** the lexer re-scans only the affected region and resumes from a safe checkpoint.
- **Incremental parsing:** the parser updates the syntax tree, preserving unchanged subtrees.
- **Incremental semantic analysis:** only re-resolves names, infers types, and checks parts dependent on the change.
- **Incremental diagnostics:** recomputes and publishes affected diagnostics.
- **Incremental editor features:** updates outlines, folding, semantic tokens, completion context, and symbol indexes for the new version.

These levels depend on one another. A text edit can alter tokens; altered tokens can alter the AST; an altered AST can affect symbol tables and files referencing those symbols.

### Comparing full updates and incremental updates

| Approach | Data sent by client | Server work | Characteristics |
|---|---|---|---|
| Full synchronization | Entire document text after every change | Replaces snapshot and often re-analyzes everything | Simple, easy to recover, but consumes bandwidth and CPU. |
| Incremental synchronization | Ranges and replacement text | Applies edits to current snapshot | Reduces payload size; requires exact range and version management. |
| Incremental analysis | Usually still receives edits via protocol | Recomputes only affected regions and dependencies | Lowers analysis latency; requires suitable parser and dependency tracking. |

Full synchronization and incremental analysis are choices at different layers. A server can receive full documents yet still analyze incrementally; conversely, a server can receive tiny edits and then re-parse the entire file.

## 2. Why does a Language Server need incremental updates?

### Fast responsiveness while typing

Editors can send changes after every input action. If every keystroke triggers comprehensive parsing, type checking, and workspace scanning, users will experience lag in completion, diagnostics, or hover.

### Large documents and workspaces

A DSL project may span hundreds or thousands of files. An edit in one file usually impacts only a fraction of the dependency graph. Incremental analysis bounds the work.

### Lower CPU and memory usage

Reusing valid tokens, ASTs, symbols, and semantic results cuts allocations and garbage collection. This matters for a Language Server running in the background throughout an editing session.

### Keeping editor UI state stable

Outlines, folding, selections, diagnostics, and semantic highlighting can update by node identity instead of rebuilding everything. Users see far less flickering in outline trees or lost expansion states.

### Supporting multiple concurrent documents

A server may handle many open files, workspace folders, and asynchronous requests simultaneously. Incremental updates manage load effectively, provided versions and dependencies are tightly controlled.

## 3. Document synchronization in the Language Server Protocol

The Language Server Protocol (LSP) defines how client and server synchronize document content. The client sends notifications when documents are opened, changed, saved, or closed.

Key text notifications include:

- `textDocument/didOpen`: document is opened and current content is provided.
- `textDocument/didChange`: document content changes.
- `textDocument/didSave`: document is saved; may optionally include content.
- `textDocument/didClose`: document is closed.

### didOpen

Upon receiving `didOpen`, the server creates document state for the client-supplied URI and version, stores the text content, and begins analysis. For open documents, the server normally treats client-managed content as the authoritative latest source, even when the file on disk has unsaved changes.

### didChange

`didChange` carries a new version and a `contentChanges` list. Depending on the negotiated sync kind, each change contains either the full text or a range plus replacement text.

In incremental mode, the server applies changes in the exact order sent. Each subsequent change is interpreted against the document state resulting from all preceding changes in the same notification. Applying changes out of order or against a different snapshot causes server content to drift from the client.

### didSave

`didSave` indicates the document was saved. It does not replace `didChange`: editor edits may already have been sent before saving. The server can use save events to run tasks requiring persisted content, such as project-wide validation or build checks.

### didClose

When a document closes, the server releases open-document state or switches back to reading from the filesystem per policy. If the document had unsaved edits, the server must distinguish the last editor snapshot from the file on disk.

## 4. Negotiating synchronization mode

In LSP, the server advertises document synchronization capabilities via `textDocumentSync`. Basic synchronization kinds include:

| Kind | Meaning |
|---|---|
| `None` | Does not receive content change sync via text document synchronization. |
| `Full` | Client sends the full document text after changes. |
| `Incremental` | Client sends ranged change deltas. |

The server must announce its supported kind in the `initialize` response. The client uses the negotiated capability to decide what `didChange` payloads to send.

### Full sync is not the wrong choice

For small DSLs, very fast parsers, or servers lacking an incremental parser, full sync can be appropriate and less error-prone. You can ship full sync first and upgrade the analysis layer once measurements demonstrate the need.

### Incremental sync requires consistent snapshots

With incremental sync, the server must hold the exact baseline content before applying an edit. If the server misses a notification or sees an unexplained version jump, subsequent ranges become invalid. You need a strategy to detect desynchronization and request full content from the client when appropriate mechanisms exist.

### Content sync does not mean synchronous analysis

The server can apply text edits immediately while running parsing and semantic analysis asynchronously. Therefore, document state and analysis state must be managed separately yet linked by version.

## 5. Structure of a text change

An incremental content change typically includes:

- `range`: start and end positions of the replaced span.
- `text`: new text replacing that range.
- `rangeLength`: legacy/deprecated field in LSP; do not rely on it instead of `range` and document state.

For example, current document:

~~~text
entity Order {
    total: Money;
}
~~~

The user changes `Money` to `Decimal` via a single edit spanning from the first character to the end of the type name. The server replaces that exact slice in its snapshot.

### Ranges are half-open

A range is specified by `start` and `end`; the end position lies outside the replaced span. This convention allows empty ranges to represent text insertions and lets lengths be computed as `end - start` in the same coordinate space.

### Insert, delete, and replace

- **Insert:** empty range at a position, `text` contains new content.
- **Delete:** non-empty range, empty `text`.
- **Replace:** non-empty range, `text` contains replacement content.

### Multiple changes in a single notification

If a notification carries multiple content changes, the server applies them sequentially in array order. After each change, the current snapshot changes; thus, the next change's range refers to the text produced by the previous change. Never collect all ranges and apply them in reverse or in parallel unless doing so preserves sequential protocol semantics.

## 6. Line, column, and encoding positions

LSP positions use zero-based line and character indices. The unit of `character` depends on the negotiated position encoding. If no other encoding is negotiated per protocol version, UTF-16 is the traditional default.

Common units:

- UTF-8 code unit: bytes in a UTF-8 string.
- UTF-16 code unit: UTF-16 code units.
- Unicode code point: Unicode scalar values.

These do not always align. A character outside the BMP occupies two UTF-16 code units, one code point, and up to four bytes in UTF-8.

### Unicode example

Suppose a line contains:

~~~text
let symbol = "😀"; let total: Money;
~~~

If the server computes offsets using UTF-8 bytes while the client sends UTF-16 positions, the position of `total` will shift after the emoji. Such bugs rarely surface in ASCII-only test suites.

### Coordinate conversion

A source manager can expose helper functions:

~~~text
positionToOffset(line, character, encoding)
offsetToPosition(offset, encoding)
~~~

Centralize conversion logic in a single module rather than letting the lexer, parser, and LSP adapter re-implement it separately. Test CRLF, LF, tabs, surrogate pairs, and combining characters.

### Line index

`SourceText` can store the start offset of each line. When an edit alters newlines, update the line index for the affected span. Finding a line via binary search over line starts is much faster than scanning from the start of the file on every request.

## 7. Document versions and snapshot management

Every open document in the client has a version. The server must attach content and all analysis results to the corresponding version.

A document state can include:

~~~text
DocumentState
  uri
  languageId
  clientVersion
  textSnapshot
  lineIndex
  lastAppliedChange
  analysisVersion
  parseResult
  semanticResult
~~~

`clientVersion` is the content version the server has applied. `analysisVersion` is the snapshot version that the current parse/semantic results represent. The two versions can differ while background analysis is running.

### Never share one mutable string across tasks

If a parser reads content while another thread mutates the same string or buffer, the parser can observe a torn half-old, half-new snapshot. Use immutable snapshots, copy-on-write, or versioned buffers so every analysis job sees a consistent state.

### Versions increase even when content matches

Undo/redo or making and reverting an edit can produce a new version whose text matches an earlier snapshot. Versions define protocol state ordering, not necessarily content hashes.

### Detecting non-contiguous versions

LSP versions are client-supplied integers, and the server must enforce policies suited to the client. If a change arrives that cannot apply to the current snapshot, avoid continuing analysis on corrupted content. Mark the document out-of-sync and await full content or trigger resynchronization.

## 8. Text buffers for efficient editing

If applying each edit allocates a brand-new full-document string, the cost becomes high for long files and rapid edits. Specialized text buffer structures handle insertions and deletions more efficiently.

### Plain strings

For small documents, immutable strings and string replacement are simple enough. Full buffer copy costs are negligible when files are short and update rates are modest.

### Rope

A rope represents text as a tree of string segments. Inserting or deleting at a position updates only a handful of nodes instead of shifting the entire trailing text. Ropes suit large editor buffers with frequent edits.

### Piece table

A piece table retains the original buffer alongside an append-only add buffer, representing the document as a list of spans referencing those buffers. Inserts and deletes edit the piece list, generally avoiding copying bulk text.

### Gap buffer

A gap buffer keeps an empty gap at the most recent edit location. Local edits around the cursor are fast; moving the gap far away can be costly. It fits certain editor buffer models well.

### Choosing a structure

A Language Server can leverage its LSP library's text document abstraction rather than building a complex buffer from scratch. If managing it directly, weigh:

- Document size.
- Edit frequency and locality.
- Cost of producing a snapshot for the parser.
- How the line index is computed.
- Substring extraction and offset mapping performance.
- Implementation and testing complexity.

## 9. Incremental lexing

The lexer turns text into tokens. When an edit affects only one region, the lexer can restart near that region and reuse prior or trailing tokens if lexical states converge.

### Why is lexical state needed?

Tokenization is context-sensitive. A `/` character might start a comment or act as an operator; quotes open strings; inside template strings, `${` enters expression mode. The lexer needs to know its state at the restart point.

A checkpoint can store:

~~~text
LexerCheckpoint
  offset
  tokenIndex
  lexicalMode
  delimiterStack
  interpolationDepth
  indentationState
~~~

### Restarting before the edit

When an edit happens, the lexer finds a safe checkpoint preceding the changed region. Do not restart blindly in the middle of a multi-line string or comment unless the checkpoint holds enough state to resume accurately.

### Re-lexing until convergence

After scanning the edited region, the lexer can stop when new tokens and lexical state match the old tokens and state at a valid boundary. From there, old trailing tokens can be reused with offsets shifted to the new snapshot.

Comparing token text alone is insufficient. Two identical tokens under different lexer states can cause subsequent tokens to be classified differently.

### Example

If the user edits an identifier on an ordinary code line, the lexer might re-scan only that line's tokens and converge right away. If the user inserts `/*` before a long block, the comment swallows many lines; the lexer must re-scan all the way to `*/` or EOF because downstream tokenization changed.

### Trivia

Whitespace and comments can be attached to tokens as trivia or stored separately. If outlines or formatters rely on doc comments, an incremental lexer must preserve the trivia those features require.

## 10. Incremental parsing

The parser turns tokens into a CST or AST. An incremental parser updates the existing tree after token edits instead of re-parsing the entire document.

### Immutable syntax trees

One strategy uses immutable syntax trees. When a region changes, the parser allocates new nodes for that region and necessary ancestors; unchanged subtrees are shared with the new tree. This keeps old snapshots safe for concurrent tasks.

### Re-parsing affected regions

The parser can locate the smallest node enclosing the edit and re-parse just that node. If the new structure no longer fits the parent node, the reparse scope widens upward to an ancestor.

### Syntactic convergence points

If trailing tokens after the edit match prior tokens and parser state at the boundary matches as well, the parser can reuse subsequent nodes. Parser state can encompass grammar state, context, scope nesting, or open block kinds.

### Error recovery

In an editor, documents are routinely incomplete. The parser must construct partial trees and recover from errors so outlines and diagnostics remain useful. When an edit fixes an error, the parser must remove stale error nodes and update the affected structure cleanly.

### AST and CST

A CST preserves finer syntactic details and typically suits incremental editing, formatters, and source-preserving operations. An AST is simpler for semantic analysis. Systems can keep a CST underneath and derive AST/semantic views from relevant nodes.

## 11. Incremental semantic analysis

A parse tree describes only syntactic structure. The Language Server also needs name resolution, type checking, reference resolution, and symbol indexing. These steps may span multiple parts of the workspace.

### Local edits

If the user edits a literal inside an expression, you may only need to re-infer types and diagnostics for that expression and its enclosing ancestors.

### Declaration edits

If the user renames an entity or public property, multiple files referencing that symbol may be affected. Analysis scope must expand via the dependency graph.

### Dependency graph

A semantic dependency graph can track:

- File A depends on public symbols of file B.
- Expression X depends on the type of variable Y.
- Rule P depends on action descriptor Q.
- Module M depends on schema S.
- Outline node N depends on AST subtree T.

When a node changes, the server traverses reverse dependencies to identify outputs needing invalidation.

### Fine-grained vs. coarse-grained dependencies

Fine-grained dependencies minimize recomputation at the expense of tracking overhead. Coarse-grained dependencies like "file A depends on file B" are simple to implement though they may re-analyze more than strictly necessary. You can start at the file/module level and refine based on measurements.

### Scopes and symbol tables

Modifying a declaration can alter name resolution in the current scope and nested scopes. If the symbol table is scoped, the server can invalidate affected scopes rather than rebuilding the entire workspace index.

## 12. Classifying edits and impact scope

Not every edit shares the same blast radius.

| Edit kind | Typical impact | Potential update scope |
|---|---|---|
| Edit literal | Expression value and expression type/errors | Expression node and relevant ancestors. |
| Edit used identifier | Name resolution, type, and diagnostics at reference | Reference node and related dependencies. |
| Rename declaration | Symbol index and all references | Files or scopes referencing the symbol. |
| Add/remove import | Namespaces and name resolution | Whole file or modules relying on the import. |
| Edit public type/interface | Type checking and consumer references | Modules depending on the interface. |
| Edit comment | Documentation, trivia, formatting | Possibly only trivia/documentation updates. |
| Edit grammar/config | Lexing/parsing or broad semantics | Many or all documents using that language version. |
| Change file path/URI | Import resolution, source identity, and workspace index | File plus related dependency graph. |

This table is a general guide. Exact impact depends on DSL semantics, compiler module boundaries, and dependency tracking granularity.

## 13. Invalidation and caching in a Language Server

Incremental updates often rely on caching tokens, syntax trees, symbols, types, and diagnostics. Each cache entry must be tied to the snapshot or fingerprint of its inputs.

### Caching by document version

Token streams and syntax trees can be keyed by document URI and version. When a new version arrives, the server computes fresh results or updates incrementally from the previous snapshot.

### Semantic caches by dependency

Semantic results can depend on ASTs, symbol tables, imported modules, and compiler settings. When a dependency changes, only affected entries are invalidated.

### Do not reuse stale ranges directly

A token or diagnostic may stay semantically valid while its offsets shifted due to an earlier edit. When reusing nodes, the server must map ranges to the new snapshot. Without a reliable mapping, recompute the ranges or nodes.

### Cache keys

A cache key can include:

~~~text
(documentUri, documentVersion, languageVersion, parserConfigHash)
~~~

For semantic results, keys can add dependency fingerprints and project configuration versions. Never key solely by URI because one file can have multiple snapshots and analysis configurations.

### Cache eviction

When a document closes or the workspace changes, the server must release unused entries. Caches must be bounded in size so long-running sessions do not leak memory indefinitely.

## 14. Incremental diagnostics

Diagnostics include syntax errors, type errors, unresolved references, warnings, and informational notices. After an edit, the server must update diagnostics for the right version and avoid leaving fixed errors behind.

### Recomputing affected diagnostics

If an expression changes, recompute diagnostics inside that node and relevant ancestors. If a public declaration changes, update diagnostics in dependent files.

### Replacing diagnostic sets

With push diagnostics, `textDocument/publishDiagnostics` normally carries the full current diagnostics for a URI; the client replaces the previous list with the new list. The server must publish a consistent set, avoiding sending only new errors while forgetting to clear resolved ones.

### Diagnostic versions

If client and server support the `version` field in diagnostic publications, the server should tag results with the corresponding document version. Results from older versions must not overwrite newer diagnostics.

### Pull diagnostics

Newer LSP versions offer pull diagnostics, where the client requests results and can pass a `resultId` to check whether anything changed. The server can leverage cached results and respond `unchanged` when appropriate. Whether using push or pull, version consistency rules remain vital.

### Clearing diagnostics on close or fix

When a document closes or edits resolve all errors, the server must clear stale diagnostics per protocol and client policy. Otherwise, the Problems panel will display outdated errors.

## 15. Incrementally updating Language Server features

Many editor features also need to track snapshots.

### Document symbols and outlines

When declarations are added or removed, the outline must update corresponding nodes. Unchanged nodes can preserve UI expansion state if node identity is preserved. Ranges must match the new document version.

### Folding ranges

Only affected blocks need folding range recomputation if the parser tracks incremental structure. Older ranges must be shifted or replaced.

### Semantic tokens

Semantic highlighting can use full responses or delta responses via `resultId`. When one region edits, the server can recompute affected tokens and return deltas if supported by protocol/client. Deltas must apply against the exact previous result.

### Completion

Completion depends on caret position, surrounding tokens, scope, and expected type. After an edit, old completion contexts expire. Completion caches must be keyed by document version and sufficiently specific context.

### Hover and definition

Hover often queries symbol/type information at a position. Definition depends on reference resolution. Modifying a declaration or import can invalidate results across multiple files.

### References and rename

The reference index must update when symbols or usages change. Rename must rely on symbol identity and a consistent workspace snapshot; never compute text edits against an outdated index.

## 16. Workspace changes outside open documents

A Language Server does not only receive edits from the editor. Files can be modified by Git checkouts, generators, build tools, or external processes.

### File watchers

Client or server can watch file changes across the workspace. When files change externally, the server must update snapshots, dependency indexes, and affected diagnostics.

### Open documents vs. files on disk

If a document is open, editor buffer content is normally the latest source of truth for that document. A file watcher reporting disk changes must not silently overwrite the user's unsaved buffer. The server needs an open-document overlay separate from filesystem state.

### Import graphs

If an imported module changes, the server identifies which consumers need re-analysis. If a file is deleted or renamed, consumer reference resolution and diagnostics must update.

### Workspace configuration

Changing DSL versions, compiler flags, library paths, or schema registries can impact many files. Such changes need a dependency/configuration epoch so invalidation runs cleanly.

### Multi-root workspaces

A client can open multiple workspace folders. Dependencies and symbol indexes must be partitioned properly so identical URIs or module names do not collide across projects.

## 17. Incremental updates and concurrency

Language Servers process notifications and requests asynchronously. A request might start on an old version and finish after the document changed.

### Stale analysis results

Example:

1. Document is at version 10; server begins parsing and type checking.
2. Client sends an edit; document advances to version 11.
3. Server begins analyzing version 11.
4. Version 11 analysis finishes first.
5. Version 10 analysis finishes later.

If version 10 results are published after version 11, diagnostics or outlines regress to stale state.

### Version gates

Every analysis task should carry its snapshot version. Before writing caches or publishing results, the server verifies that the version is still acceptable. If not, discard the result or store it only as a cache for that old snapshot if useful.

### Immutable snapshots

Parsers and semantic analyzers should read immutable snapshots. When a new edit arrives, the server creates a new snapshot without mutating text still used by active tasks.

### Cancellation

LSP requests can be cancelled via cancellation notifications. The server should check cancellation during costly stages such as large parses, symbol searches, reference searches, or dependency traversals. Cancelling a request does not necessarily mean discarding shared computation caches if the result remains valuable for the current version.

### Debouncing and coalescing

The server can coalesce rapid edits into one analysis pass to reduce load. However, document state must still apply every edit in order; only analysis may be coalesced. Never drop a text change and apply a later change's range onto the wrong snapshot.

### Locking and parallelism

Independent documents can be analyzed in parallel, while state updates for a single document must be serialized or version-gated. Shared symbol indexes must synchronize cleanly and avoid deadlocks across dependencies.

## 18. Scheduling background analysis

A Language Server can prioritize interactive requests over background work.

### Prioritizing by interactivity

Requests like completion or hover need low latency. Workspace-wide diagnostics or indexing can run in the background and yield priority while the user types.

### Coalescing work

With rapid consecutive edits, the server can run a single semantic analysis pass for the latest snapshot instead of analyzing every intermediate version. Yet if a specific request explicitly targets an older version, honor request semantics or cancel if the client cancelled.

### Cancelling obsolete tasks

When a newer version arrives, older analysis tasks with no remaining consumers can be cancelled to save CPU. Tasks shared across requests or populating reusable caches might still be worth completing.

### Backpressure

If edits arrive faster than processing keeps up, queues can grow. The server needs bounded queues, coalescing, obsolete-task cancellation, or reduced analysis depth. Never let unbounded queues exhaust memory.

## 19. Incremental updates for symbol indexes and references

The symbol index powers declaration lookups, references, and workspace symbols. When a file changes, the server can update only the index slice belonging to that file.

### File-level index

Each file can store its declared symbols, referenced symbols, and dependency metadata. When the file changes, its file index is rebuilt or updated via AST deltas.

### Global index

The global index merges file indexes with the namespace/import graph. When a declaration changes, the server updates bindings and identifies impacted consumers.

### Rename

Rename requires locating every reference sharing a symbol identity. If the symbol index lags behind the current document version, the server must catch up or refuse to generate workspace edits from stale data.

### Duplicate symbols

Adding a new declaration can cause a name collision in scope. The server must refresh diagnostics both on the new declaration and at sites that became ambiguous.

### Index persistence

Indexes can persist to disk for faster startup. When reloading, validate source hashes, project configurations, and schema versions before trusting cached entries.

## 20. Incremental updates in projects with dependency graphs

A multi-module DSL typically forms a dependency graph. Incremental analysis uses this graph to compute the impacted module set.

Example:

~~~text
OrderWorkflow -> OrderModel
OrderWorkflow -> ApprovalPolicy
ApprovalPolicy -> CustomerModel
ApprovalPolicy -> RoleSchema
~~~

If `RoleSchema` changes, `ApprovalPolicy` may need re-analysis; `OrderWorkflow` may also be impacted transitively.

### Direct and transitive dependencies

The server must track both direct and transitive dependencies. If a module depends solely on a public interface, implementation-only changes do not necessarily invalidate every consumer. If the compiler inlines or inspects implementations, fingerprints must reflect that.

### Topological order

For acyclic graphs, dependencies can be analyzed before consumers in topological order. If cycles exist, the compiler needs explicit cyclic module semantics or error reporting. Never rely on filesystem scan order as dependency order.

### SCCs and dependency cycles

Strongly connected components identify tightly coupled module groups. A cyclic group may need to be analyzed as a unit or rejected depending on DSL specification.

### High fan-out

Hundreds of modules may depend on a single popular interface. Changing it triggers broad invalidation. The server must throttle and schedule background work while guaranteeing eventual consistency.

## 21. Incremental updates and syntax tree structure

An incremental syntax tree should preserve identities of unchanged nodes whenever possible, as many editor features rely on node identity.

### Structural sharing

Immutable trees can share unchanged subtrees between old and new snapshots. Only nodes along the path from the edited region to the root need reallocation if surrounding structure stays intact.

### Node identity

Node identity can rely on object identity within a snapshot, stable syntax IDs, or structural matching. Raw offsets make poor identities because earlier edits shift offsets.

### Green/red trees

Some syntax tree architectures use immutable green nodes (storing widths without absolute positions) paired with red nodes providing contextual parents and absolute offsets. This maximizes sharing across snapshots and avoids rewriting absolute offsets throughout unchanged subtrees.

### Reuse criteria

Subtrees can be reused only when token sequences, parser contexts, and structural invariants match. Reusing based on matching text alone can produce wrong trees if the subtree sits in a different scope or grammar context.

## 22. Incremental updates and dependency-driven diagnostics

A diagnostic can depend on multiple nodes or files. For example, an unresolved reference error lives in file A while its cause lies in an import or declaration in file B.

### Diagnostic ownership

Each diagnostic needs a primary source URI and range, code, severity, and message. If related information applies, link to declarations or sites in other files.

### Source-based invalidation

When file A changes, clear A's old diagnostics and regenerate them from the current snapshot. When file B changes, A's diagnostics must also update if references in A depend on B.

### Diagnostic deduplication

Multiple passes might emit the same error. The server can normalize keys by code, source, range, symbol, and message arguments to remove duplicates, without collapsing distinct causes that happen to share a range.

### Diagnostic stability

When an error persists across minor edits, the UI can preserve markers or tree expansion if diagnostic identity is tracked. Nonetheless, ranges and versions must still update; never retain old markers by assuming offsets never moved.

## 23. Incremental updates and semantic tokens

Semantic tokens drive semantic highlighting, distinguishing properties, types, functions, enum members, or variables. LSP supports full and delta semantic tokens for capable clients/servers.

### Full semantic tokens

The server returns all token data for the document. Simple, though potentially heavy on bandwidth for large documents.

### Delta semantic tokens

The server can send edits over previous token data keyed by `resultId`. The client applies the delta to the prior result. If the `resultId` no longer matches, request or return a full result per protocol.

### Token indices differ from text offsets

Semantic token responses normally encode relative delta line, delta character, length, token type, and modifiers. Computing deltas requires referencing the exact previous token sequence and document version.

### Invalidation

Editing an identifier alters semantic tokens locally; changing a declaration's type can alter token classifications on references in other files. Dependency graphs and semantic indexes determine the update scope.

## 24. Incremental updates for completion and hover

Completion and hover are normally requested at the current caret position and therefore need the freshest possible snapshot.

### Completion context

Completion can depend on:

- Tokens before the caret.
- Enclosing syntax node.
- Scope and symbol table.
- Expected type.
- Imported modules.
- Trigger character and completion mode.

Completion caches should be keyed by version or a fingerprint of these inputs. Editing an import or declaration can alter suggestions even when the caret did not move.

### Hover

Hover typically looks up the symbol or type of the expression at a position. If semantic analysis for a newer version is still running, the server can serve the latest available result while knowing its version, or return empty/wait briefly per policy when stale data is unsafe.

### Request position

Request positions are evaluated against the snapshot sent by the client. The server must use the matching document version/snapshot; never apply a new position blindly onto an old buffer.

## 25. Incremental updates for rename and code actions

Rename and code actions can emit edits across one or multiple files. They require consistent semantic information.

### Rename

Rename resolves the symbol at the position, finds all references, and builds a `WorkspaceEdit`. If the reference index lags behind the current version, edits may miss or mis-target occurrences. Update the index or validate document versions before emitting edits.

### Code actions

Code actions can be requested from prior diagnostics. The server must verify whether the diagnostic still applies to the current document snapshot. Returned edits need exact ranges and can use versioned `documentChanges` to guard against concurrent edits where supported by the protocol.

### Resolving code actions

A code action can be returned initially in lightweight form and resolved further upon user selection. During resolution, verify that document and dependency states have not invalidated the action.

### Multi-file edits

A rename can touch multiple files. If a file changes after the server computed the workspace edit, client or server must detect the conflict via versions. Never apply stale ranges onto newer files.

## 26. File watchers and external changes

A Language Server can receive edits outside the editor, such as generators writing files, Git checkouts, or edits made in another tool.

### Filesystem synchronization

File watcher notifications typically carry URIs and change kinds without supplying new content. The server can re-read the file, update its source snapshot, and run incremental analysis using a diff between old and new content if feasible.

### Open files

If a document is open with unsaved edits, the client's buffer normally takes precedence. File watchers must not overwrite unsaved state. The server should maintain an overlay for open documents.

### File renames and deletions

When a file is renamed or deleted, update URI mappings, import graphs, symbol indexes, and diagnostics. If modules are referenced via relative paths, consumers may need re-resolution.

### Configuration changes

Modifying compiler options or language versions can trigger broader invalidation than a single text edit. Provide notifications or reload mechanisms so the server knows the configuration epoch advanced.

## 27. Error recovery when receiving invalid edits

An edit can fail to apply if server and client drift out of sync, ranges exceed document bounds, or encoding conversions fail.

### Validating ranges

Verify start/end are valid in the current snapshot and start does not follow end. If a range exceeds bounds, never clamp silently, as that produces content diverging from the client.

### Version mismatches

When versions or notification ordering break, detect the out-of-sync state and recover per policy. You may need the client to send full text or close/reopen the document.

### Atomic application

A single notification can carry multiple changes. If a middle change fails, never leave the snapshot partially updated without the client knowing. Apply onto a temporary copy and commit atomically on success, or mark the document invalid and request resync.

### Logging

Logs should record URI, version, range, and sync error category. Avoid logging full document text by default, as it may contain sensitive data.

## 28. Architectural progression: from simple to incremental

You do not need a complete incremental compiler on day one. Evolve layer by layer, prioritizing correctness first and optimizing where measurements justify it.

### Phase 1: Full document sync and full parse

Implement LSP lifecycle, document versioning, source manager, and error-tolerant parsing cleanly. This establishes correctness.

### Phase 2: Incremental text sync

Negotiate `Incremental`, apply content changes sequentially, manage line indexes and snapshots. Add tests comparing server buffers against client content.

### Phase 3: Incremental lexing/parsing

Add lexer checkpoints, token caches, immutable syntax trees, and regional re-parsing. Compare incremental trees against full parses to verify equivalence.

### Phase 4: Incremental semantic analysis

Build module/symbol dependency graphs, invalidate semantic caches, and update impacted diagnostics.

### Phase 5: Incremental editor features

Add outline reconciliation, folding updates, semantic token deltas, symbol index updates, and versioned completion caches.

### Phase 6: Scheduling and observability

Add cancellation, coalescing, backpressure, priority queues, and metrics to tune against real workloads.

## 29. End-to-end example of handling a change

Suppose the initial document is:

~~~text
entity Order {
    customer: Customer;
    total: Money;
}

policy Approval {
    when order.total >= 1000 then ManagerApproval;
}
~~~

The user changes `Money` to `Decimal`.

An incremental update flow looks like:

1. Client sends `didChange` with a new version and range covering `Money`.
2. Server checks the version and converts the range to offsets per negotiated encoding.
3. Text buffer produces a new snapshot and updates the line index.
4. Lexer restarts at a checkpoint before the edit, scans new tokens, and finds a convergence point.
5. Parser re-parses the `Order` declaration or `total` field, sharing unchanged subtrees.
6. Semantic analyzer updates the type of `Order.total`.
7. Dependency graph notes `Approval` references `Order.total`; related expressions and diagnostics are recomputed.
8. Outline node `Order` updates the `total` field's detail if the UI displays types.
9. Semantic tokens and diagnostics update for the new version.
10. Server publishes results only if the version remains the accepted current version.

If type `Money` still exists elsewhere, modules not depending on `Order.total` do not need re-analysis. If the type change alters `Order`'s public interface, dependent consumers may need semantic updates.

## 30. Testing equivalence between incremental and full analysis

A crucial way to validate incremental processing is comparing its results against full analysis on identical content.

### Differential testing

For any sequence of edits:

1. Apply edits to the incremental snapshot.
2. Collect tokens/AST/semantics from the incremental pipeline.
3. Run full lexing/parsing/semantic analysis on the complete new text.
4. Normalize comparable outputs.
5. Verify they match in semantics, diagnostics, and source ranges per contract.

Internal node IDs or cache metadata do not necessarily have to be identical. Compare all observable outputs consumers rely upon.

### Property-based edit sequences

Generate random insert, delete, and replace sequences with Unicode, newlines, comments, strings, and nested constructs. After every step, verify the server snapshot matches expected text and incremental results match full results.

### Version race tests

Make older-version analysis run slower than a newer version. Confirm stale results never overwrite newer diagnostics, outlines, or semantic tokens.

### Resynchronization tests

Simulate invalid ranges or dropped notifications. Verify the server detects desynchronization and recovers per policy rather than analyzing corrupted buffers.

## 31. Edge cases to test

These edge cases frequently expose incremental bugs:

- Inserting a comment opener at the top of a file, altering tokenization across many lines.
- Deleting a closing quote or brace, shifting parser state through EOF.
- Switching newlines between LF and CRLF.
- Inserting non-BMP characters before an actively referenced range.
- Editing an identifier into a keyword or vice versa.
- Adding an import that turns a name from unresolved to resolved or ambiguous.
- Deleting a declaration referenced by multiple files.
- Changing a public type impacting consumers.
- Modifying a file on disk while the editor buffer holds unsaved changes.
- Closing a document while analysis is still running.
- Receiving multiple changes in one notification.
- Receiving a new notification before an earlier parse completes.
- Cancelling a request while semantic analysis traverses the dependency graph.
- Changing configuration or language version while a workspace is open.

## 32. Measuring incremental update performance

Do not measure parse duration alone. Observe the entire path from notification receipt to rendered output.

Metrics to track:

- Edit byte size relative to total document size.
- Time to apply text edits.
- Time to update line index and offset mappings.
- Tokens re-lexed vs. tokens reused.
- Parser nodes recreated vs. subtrees reused.
- Modules/symbols invalidated.
- Semantic analysis duration.
- Time to first diagnostic and complete diagnostics.
- Requests cancelled or stale.
- Queue depth and scheduler wait time.
- CPU, memory allocations, and garbage collection.

### Percentile latency

Track median, p95, and p99 instead of averages alone. Large edits or high dependency fan-out can create long latency tails even when averages look low.

### Work avoided

Counting tokens, nodes, modules, or queries skipped verifies whether the incremental strategy truly reduces work. A parser can look fast on small files while still re-parsing the entire file on every edit.

### Correctness before throughput

Speeding up by skipping dependencies or keeping stale diagnostics makes latency look good while breaking correctness. Track stale results and run differential tests alongside performance benchmarks.

## 33. Common design pitfalls

**Enabling incremental sync while still re-parsing everything.** Bandwidth drops, but CPU and analysis latency barely change. Distinguish document synchronization from incremental analysis.

**Applying multiple changes against the same initial snapshot.** LSP content changes apply sequentially; later ranges depend on earlier changes.

**Ignoring document versions.** Stale parse outputs can overwrite newer diagnostics or outlines.

**Sharing a mutable buffer with the parser.** The parser can read inconsistent text under concurrent edits.

**Computing offsets in the wrong unit.** UTF-8 bytes, UTF-16 code units, and code points differ; Unicode causes range drift.

**Restarting the lexer at unsafe boundaries.** Strings, comments, interpolation, and indentation carry lexical state across lines.

**Reusing tokens by text equality alone.** You must check lexical state and parser context at convergence boundaries.

**Re-parsing only the smallest node without widening when needed.** Changing delimiters or grammar context can affect ancestors and siblings.

**Neglecting semantic dependency tracking.** Editing a declaration in one file leaves stale diagnostics and types in consumers.

**Forgetting to clear old diagnostics.** Fixed errors linger in the Problems panel.

**Debouncing by dropping edits.** Analysis may coalesce, yet every text change must still apply in order so buffers never drift from the client.

**No backpressure.** Analysis queues grow unbounded during rapid typing or in large workspaces.

**Failing to separate open buffers from files on disk.** File watchers can overwrite or discard unsaved edits.

**Skipping Unicode and edit-sequence tests.** ASCII-only single-edit tests miss many range bugs.

## 34. Workflow for implementing incremental updates in a Language Server

A practical roadmap includes:

1. **Define document lifecycle:** open, change, save, close, and snapshot ownership.
2. **Negotiate sync capabilities:** pick `None`, `Full`, or `Incremental` per server/client support.
3. **Standardize position encoding:** handle line/character, default UTF-16, and negotiated encodings.
4. **Build document store:** URI, version, immutable snapshots, line index, and sync state.
5. **Apply edits sequentially:** validate ranges, versions, and notification atomicity.
6. **Add incremental lexer:** checkpoints, lexical state, restarts, and convergence.
7. **Add incremental parser:** regional re-parsing, immutable subtrees, and error recovery.
8. **Build semantic dependency graph:** files, scopes, symbols, types, schemas, and imports.
9. **Design invalidation/caching:** tag every result with version and dependency fingerprints.
10. **Update diagnostics and editor features:** outlines, folding, semantic tokens, completion, and references.
11. **Manage async work:** cancellation, version gates, coalescing, priorities, and backpressure.
12. **Synchronize workspace:** file watchers, open-buffer overlays, configuration, and multi-root support.
13. **Test equivalence:** differential, property-based edits, Unicode, version races, and resync.
14. **Measure performance:** latency percentiles, work avoided, queues, memory, and stale results.

## 35. Checklist for a new incremental mechanism

When adding an incremental layer, answer:

- Which prior state is reused?
- What are the inputs and version of that state?
- What scope can an edit impact?
- Are there static or dynamic dependencies to track?
- Where are the safe restart points?
- What are the convergence or reuse criteria?
- How are source ranges mapped onto new snapshots?
- When impact scope cannot be determined, how does fallback to full recomputation work?
- Can stale tasks be cancelled?
- Are results checked against versions before publishing?
- Which dependency changes invalidate caches?
- How are stale diagnostics replaced or cleared?
- Are Unicode, newlines, multi-edit notifications, and incomplete documents handled?
- Are backpressure and memory limits enforced?
- Do differential tests verify equivalence against full computation?
- Which metrics confirm work is actually avoided?

## 36. Expected deliverables of an incremental update design

A complete incremental update design for a Language Server typically includes:

- **Document synchronization contract:** lifecycle, sync kind, content change ordering, and resynchronization.
- **Versioned document store:** URI, version, immutable snapshots, line index, and position encoding.
- **Text buffer strategy:** strings, ropes, piece tables, or a suitable buffer abstraction.
- **Incremental lexer:** checkpoints, lexical state, restarts, and convergence.
- **Incremental parser:** regional re-parsing, syntax tree reuse, parser context, and error recovery.
- **Semantic dependency model:** symbols, scopes, types, modules, imports, and invalidation graph.
- **Cache policy:** versions/fingerprints, reuse criteria, and invalidation.
- **Feature update model:** diagnostics, outlines, folding, semantic tokens, completion, hover, and references.
- **Concurrency model:** immutable snapshots, cancellation, version gates, coalescing, and backpressure.
- **Workspace synchronization:** file watchers, open-buffer overlays, configuration, and multi-root support.
- **Correctness strategy:** differential tests, property-based edits, Unicode, race, and resync tests.
- **Observability:** latency percentiles, work avoided, queues, memory, and stale-result metrics.

Incremental updates keep a Language Server responsive as documents change by reusing still-valid results and recomputing only affected regions. To do this correctly, the server must strictly manage document snapshots, versions, and position encodings; lexers and parsers need safe checkpoints and reuse criteria; semantic analysis needs a dependency graph; and diagnostics and editor features must publish against matching versions. Cancellation, concurrency control, resynchronization, and differential testing against full analysis protect the system from stale or inconsistent outputs. When these layers work in concert, a Language Server can support large DSL documents and continuous editing while preserving consistency and low latency.
