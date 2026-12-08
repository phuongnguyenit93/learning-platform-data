# Document Synchronization

A Language Server is a process that provides language capabilities to an editor, such as parsing, code completion, hover, go to declaration, rename, and diagnostics. For those capabilities to accurately reflect the content the user is seeing, the client (editor) and server must maintain a consistent representation of every open document. **Document synchronization** is the mechanism for exchanging text changes between the client and the language server, managing document lifecycle, content versions, and position representations.

Document synchronization is the foundation of the Language Server Protocol (LSP). When a user types a character, the editor updates its local buffer first and then sends a change notification to the server. The server applies the change to its in-memory copy, updates the lexer/parser and relevant indexes, and then returns diagnostics or serves requests for completion, hover, and other operations. If the two sides disagree on versions, offsets, newlines, or edit ordering, results can point to the wrong positions, analyze stale content, or overwrite unsaved changes.

A sound design must clearly define which copy the client and server hold, which notifications mark open/edit/save/close, whether changes are transmitted as full text or per-range edits, how versions and asynchronous tasks are handled, and how to recover when the connection or synchronization state is disrupted.

## 1. Two copies of the document and the source of truth

In an editor, an open document typically has an in-memory buffer. This buffer may contain changes that have not been saved to disk. The language server maintains an in-memory copy to analyze and return results.

This can be visualized as:

~~~mermaid
flowchart LR
    A[Editor buffer] -->|LSP notifications| B[Language server document store]
    B --> C[Lexer and parser]
    C --> D[AST and semantic model]
    D --> E[Diagnostics and language features]
    E -->|LSP responses/notifications| A
    A -->|Save| F[File on disk]
~~~

While a document is open, the editor's buffer is normally the source of truth for its current content. The file on disk may be older because the user has not saved yet. The server must not re-read the file from disk and overwrite its in-memory copy with older content when receiving completion or diagnostic requests.

For example, the file on disk contains:

~~~text
replicas = 2
~~~

The user changes it in the editor to:

~~~text
replicas = 3
~~~

Before the user presses Save, the server must analyze the value `3` if the client has sent the change. Re-reading the file from disk would revert the server back to `2` and cause results to mismatch what the user sees.

Three states must be distinguished:

- **Editor buffer:** content currently displayed and potentially unsaved.
- **Server document snapshot:** content snapshot the server has received and is using for analysis.
- **Disk content:** content written to the filesystem.

Document synchronization ensures the server tracks and stays consistent with the buffer according to LSP notifications. Writing to disk is a separate operation.

## 2. Document lifecycle in LSP

LSP defines the primary notifications for managing the document lifecycle:

| Notification | Direction | Meaning |
|---|---|---|
| `textDocument/didOpen` | Client → Server | Document is opened; sends URI, `languageId`, `version`, and full text |
| `textDocument/didChange` | Client → Server | Buffer content changed |
| `textDocument/willSave` | Client → Server | Client is about to save the document, if supported |
| `textDocument/willSaveWaitUntil` | Client → Server | Client requests edits from the server to apply before saving, if supported |
| `textDocument/didSave` | Client → Server | Document has been saved |
| `textDocument/didClose` | Client → Server | Document is closed |

A simple lifecycle sequence:

~~~mermaid
sequenceDiagram
    participant E as Editor
    participant L as Language Server
    E->>L: didOpen(uri, version, text)
    E->>L: didChange(uri, version, changes)
    L->>L: Apply changes and analyze
    L-->>E: publishDiagnostics(uri, version, diagnostics)
    E->>L: didSave(uri)
    E->>L: didClose(uri)
    L->>L: Release open-document state
~~~

### 2.1. didOpen

When a document is opened, the client sends the entire current content along with the URI, language ID, and version. The server creates document state in memory and initializes the line index, lexer/parser, or necessary structures.

Illustrative notification:

~~~json
{
  "jsonrpc": "2.0",
  "method": "textDocument/didOpen",
  "params": {
    "textDocument": {
      "uri": "file:///workspace/app.dsl",
      "languageId": "mydsl",
      "version": 1,
      "text": "service \"catalog\" {}"
    }
  }
}
~~~

The server should handle repeated opens according to the client lifecycle and LSP rules. An open URI typically corresponds to one active document state. If an invalid state transition is received, log it and recover gracefully rather than creating multiple unlinked copies.

### 2.2. didChange

When the buffer changes, the client sends a `didChange` notification. The payload can be the entire new text or one or more ranged edits, depending on the synchronization capability negotiated during initialization.

The server must apply changes in the exact order and update the version. Afterward, it can schedule re-analysis and update diagnostics.

### 2.3. didSave

`didSave` notifies that the document has been saved. If the client and server negotiated the appropriate capability, the notification may include the full text. The server can use this event to run expensive checks, write caches, or synchronize state with build tools.

Do not assume `didSave` always includes the text content. Behavior depends on capabilities and how the client sends the notification.

### 2.4. didClose

When a document closes, the server releases the open buffer state, cancels analysis tasks that are no longer needed, and clears open-session caches if appropriate. The document may still exist on disk; `didClose` does not mean deleting the file.

If the server maintains a workspace index or project-wide cache, it may continue keeping the analyzed model at the workspace level. Distinguish between project caches and the buffer state of an open document.

## 3. Negotiating synchronization mode

The client advertises its capabilities and the server advertises its synchronization capability in the initialize result. Part of the server capabilities is text document synchronization.

LSP supports the following primary modes:

| Mode | Conceptual value | Behavior |
|---|---|---|
| None | No text change synchronization | Server does not receive `didChange` via this mechanism |
| Full | Entire content | Every change sends the full current text |
| Incremental | Ranged changes | Sends inserted, deleted, or replaced text spans |

The server can also declare whether it receives open/close and save notifications. The client must respect the negotiated capabilities and not assume the server supports every notification type.

### 3.1. Full synchronization

In Full mode, each `didChange` carries the entire new buffer content. This approach is straightforward: the server replaces the current text with the received text.

Advantages:

- Change-application logic is easy to implement.
- Low risk of offset errors when handling many small edits.
- State recovery is relatively easy because every notification is a full snapshot.
- Suitable for small DSLs or infrequently modified documents.

Limitations:

- Every keystroke may transmit the entire file.
- High bandwidth usage for large documents.
- Server has to decode and update large amounts of unchanged content.
- Can create memory allocation pressure and repeated analysis overhead.

Full sync is a reasonable choice when simplicity outweighs transmission cost, or when documents are small. It does not necessarily mean the server must parse from scratch on every change; the server can still diff snapshots and use incremental analysis internally.

### 3.2. Incremental synchronization

In Incremental mode, the client sends a list of changes containing ranges and new text. The server applies edits to its current snapshot.

For example, the user changes `2` to `3`:

~~~json
{
  "textDocument": {
    "uri": "file:///workspace/app.dsl",
    "version": 7
  },
  "contentChanges": [
    {
      "range": {
        "start": { "line": 1, "character": 14 },
        "end": { "line": 1, "character": 15 }
      },
      "text": "3"
    }
  ]
}
~~~

A range has an inclusive start and an exclusive end. `line` and `character` coordinates follow LSP conventions and the negotiated position encoding.

Advantages:

- Only transmits changed parts.
- Reduces protocol data when the user edits a few characters.
- Can be leveraged to update the line index, tokens, and syntax tree locally.

Limitations:

- The server must apply ranges accurately.
- Wrong position encoding or line index will corrupt all subsequent edits.
- Changes in the same notification must be applied in order.
- Hard to recover if the server misses an incremental notification.

For large documents and interactive editors, incremental sync is often beneficial. However, it requires strict version and position management.

## 4. Structure of contentChanges

A `didChange` contains a `contentChanges` list. Each element can represent the full text or a ranged edit.

A ranged edit typically has:

- **range.start:** start position.
- **range.end:** end position.
- **text:** replacement text.

If `range` is not provided, the element represents a full-document replacement. Client and server must adhere to the negotiated format.

Example modifying a property:

~~~text
replicas = 2
port = 8080
~~~

The user edits it to:

~~~text
replicas = 3
port = 8080
~~~

An edit may replace just the digit character. The server preserves the rest of the text and replaces that exact range.

### 4.1. Order of applying multiple edits

Edits in `contentChanges` are applied in the order they appear in the array. Each subsequent edit is evaluated against the text state produced after all preceding edits have been applied.

For example, the first edit inserts a line at the top of the document. The second edit's range refers to the content after that insertion, not always the initial snapshot. The server must not collect all ranges and apply them simultaneously against an old text version unless it performs proper coordinate transformations.

### 4.2. Mixing full-text edits with ranged edits

If an element has no `range`, it replaces the entire content at the point that element is applied. Any subsequent elements, if present, must be applied to this new text.

Normal clients do not need to mix representations in a single notification without reason. Still, the server must handle this per specification and not assume every element has a `range`.

### 4.3. Do not arbitrarily apply edits in reverse order

Some internal editing APIs apply edits in descending offset order to avoid shifting positions. That strategy differs from LSP's requirement to apply the `contentChanges` list sequentially. When translating LSP edits to an internal batch API, the adapter must correctly transform ordering and coordinates.

## 5. Document version

Every open document has a version managed by the client and sent in `didOpen`/`didChange`. The version is an integer used to distinguish content states over time.

Example:

| Event | Version | Content |
|---|---:|---|
| `didOpen` | 1 | Initial document |
| `didChange` | 2 | Edit service name |
| `didChange` | 3 | Add `replicas` attribute |
| `didChange` | 4 | Edit `replicas` value |
| `didSave` | May not carry a new version | Notifies that current state was saved |

Versions normally increase as content changes. The server should store the version alongside the snapshot and use it to identify stale results or late notifications.

### 5.1. Version is not a timestamp

Do not treat the version as wall-clock time or use it to compare across different documents. A version belongs to a specific document and a specific open lifecycle. It can start from an arbitrary value and is meaningful only in the sequence sent by the client.

### 5.2. Discarding stale results

Suppose the server starts analyzing version 10. Before it finishes, the client sends version 11. Analysis of version 10 may finish after version 11. If the server publishes stale diagnostics after newer results, the editor will show errors that no longer exist.

Before publishing results, the server must compare the analyzed snapshot's version with the current version. If they no longer match, discard the stale result or use it only for non-UI caches.

### 5.3. Invalid or duplicate versions

If a version lower than the current state is received, the server must avoid applying it blindly. Depending on the lifecycle and client, this could be a late notification, a restarted state, or a synchronization error. The server should log the anomaly, drop stale data as appropriate, and request resynchronization if the current state cannot be trusted.

Never increment the version on behalf of the client. The server stores the version sent by the client and uses it to tag results with the corresponding snapshot.

## 6. Position encoding and text coordinates

LSP represents positions using `line` and `character`. Both are 0-based integers. Line 0 is the first line; character 0 is the start of the line.

The unit of `character` depends on the position encoding. In modern LSP, client and server can negotiate encodings such as UTF-8, UTF-16, or UTF-32. If no other encoding is negotiated, UTF-16 is the default under LSP rules.

This matters for Unicode. A visible character does not necessarily correspond to a single UTF-16 or UTF-8 unit.

For example, the string:

~~~text
A😀B
~~~

has three Unicode code points, but the emoji lies outside the BMP and therefore takes two UTF-16 code units and four UTF-8 bytes. Consequently, the position of `B` differs by encoding:

| Encoding | Character index of `B` |
|---|---:|
| UTF-8 | 5 bytes |
| UTF-16 | 3 code units |
| UTF-32 | 2 code points |

This example counts from the start of the line and excludes newlines. The server must use the negotiated encoding when converting `line`/`character` to internal offsets.

### 6.1. Do not mix internal offsets with LSP characters

Java `String`s use UTF-16 code units for indexing. This is convenient if the server selects UTF-16. If the server uses UTF-8 or UTF-32, it must convert between LSP character indices and internal string offsets.

Never use an LSP number directly as a byte offset or Java `String` index when encodings do not match.

### 6.2. Half-open ranges

An LSP range has `start` and `end`. `start` is inclusive; `end` sits immediately after the region. An empty range has `start` equal to `end` and is commonly used for text insertion.

For example, replacing from character 4 to just before character 7 means three position units in the chosen encoding will be replaced. Keep in mind `character` here is not necessarily a user-perceived grapheme cluster.

### 6.3. Line endings

The server must handle LF, CRLF, and other newline conventions supported by the parser. LSP `line`/`character` counts are based on text lines and must not treat the CR and LF of a single CRLF as two separate lines. When building a line index, record line boundaries consistently with the buffer text.

## 7. Converting LSP positions to offsets

Parsers typically operate on linear offsets, while LSP sends `line`/`character`. The server needs a line index to convert between them.

A simple structure can store the starting offset of each line:

~~~java
record LineIndex(int[] lineStartOffsets) {
    int toOffset(String text, int line, int character) {
        if (line < 0 || line >= lineStartOffsets.length) {
            throw new IllegalArgumentException("Invalid line");
        }

        int start = lineStartOffsets[line];
        int end = line + 1 < lineStartOffsets.length
            ? lineStartOffsets[line + 1]
            : text.length();

        int offset = start + character;
        if (offset > end) {
            throw new IllegalArgumentException("Invalid character");
        }
        return offset;
    }
}
~~~

This is a simplified example for the case where `character` and offsets both use UTF-16 units. A complete implementation must:

- Use the negotiated position encoding.
- Exclude newline characters from the line's character limit according to position rules.
- Handle CRLF.
- Handle surrogate pairs when using UTF-16.
- Reject or clamp invalid ranges according to the chosen policy.
- Update the line index after each edit.
- Avoid repeatedly converting the entire text if the document is large.

A line index can use an offset array for small documents. For large documents with frequent edits, data structures supporting localized updates such as a rope, piece table, or balanced tree can be used.

## 8. Applying incremental edits accurately

The server can store the document text alongside its line index and version. When receiving an edit:

1. Verify that the URI has an active document state.
2. Check the new version according to policy.
3. Convert the range from LSP positions to offsets.
4. Verify `start` does not exceed `end` and lies within bounds.
5. Replace the text slice with the new text.
6. Update the line index and version.
7. Mark the affected analysis region.
8. Schedule updates for diagnostics and the semantic model.

Pseudocode:

~~~java
void applyChange(
        OpenDocument document,
        int newVersion,
        List<ContentChange> changes) {

    if (newVersion <= document.version()) {
        handleStaleChange(document, newVersion);
        return;
    }

    String text = document.text();
    LineIndex index = document.lineIndex();

    for (ContentChange change : changes) {
        if (change.range() == null) {
            text = change.text();
            index = LineIndex.build(text);
        } else {
            int start = index.toOffset(text, change.range().start());
            int end = index.toOffset(text, change.range().end());

            if (start > end) {
                throw new InvalidEditException();
            }

            text = text.substring(0, start)
                + change.text()
                + text.substring(end);

            index = LineIndex.build(text);
        }
    }

    document.replaceSnapshot(text, index, newVersion);
}
~~~

This is illustrative pseudocode; a real server needs thread synchronization, encoding handling, and to avoid rebuilding the entire line index on every edit when the cost is too high.

### 8.1. Validating ranges

Invalid ranges can arise from client bugs, mismatched position encodings, drifted server state, or implementation bugs. The server must not silently clamp ranges to text bounds if doing so could corrupt the content. Log the error, reject unapplicable edits, and provide a mechanism to request resynchronization or re-open the document.

### 8.2. Multi-line changes

An edit can delete multiple lines and insert a new block containing newlines. The line index must update both the line count and the offsets of all subsequent lines. Adjusting only the current column without updating line offsets will shift all future edits.

## 9. Synchronizing with the parser and semantic model

After the server updates the text snapshot, analysis structures must be updated for that snapshot:

- Token stream or lexer state.
- CST/AST.
- Symbol table.
- Reference index.
- Type information.
- Diagnostics.
- Completion and hover caches.
- Source maps or location mappings if the DSL generates code.

Not every change requires re-analyzing the entire project. An edit inside a literal might affect only one expression; renaming a declaration might affect every reference across a module or workspace.

The server can start with a full reparse for simplicity and correctness. When performance demands it, incremental parsing and dependency tracking can be introduced. Either way, results must be tagged with the version of the document snapshot from which they were derived.

## 10. Synchronization and asynchronous processing

Language servers commonly process multiple requests concurrently. Completion, hover, diagnostics, and indexing may run on separate executors. Without tying state to snapshots/versions, a request might read part of an old state and part of a new state.

Example:

1. A hover request starts at version 20.
2. The user edits the document; the server receives version 21.
3. The parser produces the version 21 AST.
4. The older hover reads the new symbol table using offsets from version 20 text.
5. The result may point to the wrong symbol or range.

One design pattern is creating immutable document snapshots:

~~~java
record DocumentSnapshot(
    String uri,
    int version,
    String text,
    SyntaxTree syntaxTree,
    SemanticModel semanticModel
) {}
~~~

Each request acquires a consistent snapshot when it begins. If the snapshot does not yet have the latest AST, the server can wait for analysis, use the latest available result per policy, or return an appropriate empty/partial result. Never mix data from multiple revisions.

### 10.1. Cancelling stale tasks

When a document changes, older analysis tasks may no longer be needed. The server can use cancellation tokens or generation IDs to stop expensive work. However, cancellation must be cooperative; running tasks must check cancellation at appropriate points.

### 10.2. Checking version before publishing

Before sending `publishDiagnostics`, the server should confirm that the results still belong to the current version. If not, discard the stale results. Similarly, completion or semantic token caches must be keyed by document version or an appropriate invalidation key.

### 10.3. Debouncing and throttling

Re-parsing immediately after every single keystroke is not always necessary. The server can debounce diagnostics over a short interval to coalesce consecutive changes. However, completion or hover needs faster responsiveness and can use the latest snapshot as soon as it arrives.

Debouncing must never drop edits. Every `didChange` must still be applied in order; only analysis or result publication may be coalesced.

## 11. Diagnostics tied to document versions

The server typically sends diagnostics via the `publishDiagnostics` notification. The payload can include the URI, version, and list of errors/warnings.

Example:

~~~json
{
  "jsonrpc": "2.0",
  "method": "textDocument/publishDiagnostics",
  "params": {
    "uri": "file:///workspace/app.dsl",
    "version": 12,
    "diagnostics": [
      {
        "range": {
          "start": { "line": 3, "character": 4 },
          "end": { "line": 3, "character": 12 }
        },
        "severity": 1,
        "message": "Unknown service reference"
      }
    ]
  }
}
~~~

The `version` helps the client know which content the diagnostics belong to. If the server emits results for an older version after the editor has moved to a newer version, the client may ignore them or display incorrect markers. Even so, the server should avoid sending stale results rather than relying solely on the client.

When errors are fixed, the server must publish a new diagnostics list, including an empty list, to clear old markers. When a document closes, the client usually removes diagnostics tied to that buffer; the server should follow LSP behavior and stop emitting results for closed document sessions.

## 12. Synchronizing open documents with the filesystem

LSP provides additional mechanisms for file changes in the workspace, such as watched files. These do not replace `didChange` for open documents.

Distinguish between:

- **didChange:** editor buffer changed.
- **didSave:** buffer was saved.
- **workspace/didChangeWatchedFiles:** filesystem reported a file was created, modified, or deleted.
- **workspace/didChangeWorkspaceFolders:** the set of workspace folders changed.

A file watcher may report that a file changed due to a Git checkout, build tool, or another editor. If that URI is currently open in the editor, the server must decide how to coordinate with the unsaved buffer.

Never let a file watcher overwrite the content of an open buffer. You can update a separate disk snapshot, flag a conflict, or use the change to refresh the workspace index. The active buffer must still stay synchronized with client notifications.

## 13. Unsaved documents and external changes

A tricky scenario:

1. The user opens a file and edits it without saving.
2. An external process modifies the same file on disk.
3. The file watcher reports the change.
4. The editor buffer still holds its own content.

The server needs to keep both revisions clear: editor content and disk content. Depending on the feature, the server can:

- Use the editor buffer for language features on the open document.
- Update the workspace index from other unopened files.
- Emit information or diagnostics about conflicts if the application supports it.
- Wait for the editor to handle reload/merge and send a corresponding `didChange`.
- Avoid arbitrarily picking one version and overwriting the other.

This is a state-synchronization problem, not simply re-reading a file. Avoid silent overwrites that could discard unsaved changes.

## 14. URIs and document identifiers

LSP uses URIs to identify documents. For local files, URIs typically take the `file` URI form; virtual documents may use custom schemes like `untitled` or an extension-provided scheme.

The server must handle URIs consistently:

- Normalize URIs according to appropriate rules.
- Do not convert URIs to paths by naive string slicing.
- Handle percent encoding.
- Handle case sensitivity according to URI and filesystem rules.
- Do not assume every document is a local file.
- Preserve scheme and authority when identifying documents.
- Handle renames/moves according to appropriate notifications or workspace mechanisms.

Two differently formatted URIs can point to the same file. If the server does not normalize appropriately, it may create two document states for the same document. Conversely, overly aggressive normalization can erroneously merge distinct URIs on case-sensitive filesystems or remote workspaces.

## 15. Server restarts and synchronization recovery

A language server may crash, be restarted after a configuration change, or be restarted by the client. A fresh server normally has no in-memory document state.

The client must resend open state according to the lifecycle, including `didOpen` with the full current content. Do not expect the server to recover unsaved buffers merely by reading files from disk.

Upon restart:

1. The client re-initializes and negotiates capabilities.
2. The client announces currently open documents with their current state.
3. The server creates fresh snapshots from the client-sent content.
4. The server kicks off analysis and diagnostics.
5. Subsequent requests use the new snapshots.

If the server maintains a persistent cache, that cache is purely an acceleration layer. It must be validated against the URI, version, or content hash; it must never replace fresh buffer content sent by the client.

## 16. Workspace synchronization and multiple documents

A DSL can have multiple interconnected modules. Each document has its own version, while the workspace semantic model may depend on multiple documents.

Example:

~~~text
# services.dsl
service "catalog" {}
~~~

~~~text
# deployment.dsl
deploy "main" {
    target = "catalog"
}
~~~

When `services.dsl` changes, diagnostics in `deployment.dsl` may need updating because the service reference or type changed.

The server must distinguish:

- Individual document versions.
- Workspace index revision or generation.
- Snapshot of the dependency graph.
- Multi-document analysis results.

A workspace generation ID can be used to tie an indexing pass to a specific set of revisions. When a document changes, the server marks affected dependents and schedules updates. Results are published only if they still match the current workspace state.

## 17. Synchronization and language features

Many LSP features depend on content at the right version:

| Feature | Data needing synchronization |
|---|---|
| Completion | Buffer, cursor position, AST, and symbol index |
| Hover | Token at position and semantic model |
| Go to definition | References and symbol table |
| Find references | Reference index at workspace revision |
| Rename | Symbol identity and positions of all occurrences |
| Formatting | Source snapshot and formatter rules |
| Semantic tokens | Token classification per document version |
| Code actions | Current diagnostics and source ranges |
| Inlay hints | Inferred types/values and current positions |
| Diagnostics | Parser/semantic results for the corresponding snapshot |

A request typically carries only a URI and position, not necessarily an explicit version like `didChange`. The server must evaluate the request against the consistent snapshot it holds at processing time. If a request arrives right after `didChange` on the same connection, LSP message ordering requires the server to update state before handling the request; internal asynchronous architectures must preserve that ordering and snapshot consistency.

## 18. Performance of document synchronization

For small documents, storing a `String` and re-parsing everything may be simple enough. For large documents or rapid edits, optimization guided by measurement is needed.

Techniques that can be used:

- Incremental sync to reduce payload size.
- Locally updated line index.
- Rope or piece table for efficient text editing.
- Incremental lexer/parser to reuse unchanged portions.
- Debouncing diagnostics and semantic analysis.
- Cancelling stale analysis tasks.
- Caching by version or content hash.
- Updating only affected parts of the dependency graph.
- Capping diagnostic counts or analysis cost for heavily broken buffers.

Do not introduce incremental parsing prematurely if full parses still meet latency targets. However, even when re-parsing fully, the server still needs accurate incremental document synchronization if the client negotiated that mode.

## 19. Synchronization error handling and recovery

A server needs policies for abnormal situations:

| Situation | Risk | Appropriate action |
|---|---|---|
| `didChange` arrives before `didOpen` | No baseline snapshot | Log, ignore, or request lifecycle recovery |
| Stale version | Applying edit to a newer snapshot | Drop stale change and resync if needed |
| Range out of bounds | Corrupts text slicing | Reject edit, log, and recover snapshot |
| Mismatched position encoding | Offset drift after Unicode | Verify negotiation and convert accurately |
| Missed edit | Server drifts from buffer | Request full text from client or reopen document |
| Stale parse task finishes late | Stale diagnostics | Check version before publishing |
| `didClose` while task is running | Results for closed document | Cancel or discard results |
| Server restart | In-memory buffers lost | Client sends `didOpen` with current text |
| File watcher reports change | Conflict with unsaved buffer | Keep editor buffer and manage disk snapshot separately |

LSP notifications do not have individual responses like requests. Therefore, the server needs logging, telemetry, and recovery mechanisms to detect inconsistent states. If the server cannot determine the current content, receiving full text again from the client is far more reliable than guessing missing edits.

## 20. Designing DocumentStore in the server

A `DocumentStore` can manage state per URI:

~~~java
record OpenDocument(
    String uri,
    String languageId,
    int version,
    String text,
    LineIndex lineIndex
) {}

interface DocumentStore {
    Optional<OpenDocument> get(String uri);
    void open(OpenDocument document);
    void applyChanges(String uri, int version, List<ContentChange> changes);
    void close(String uri);
}
~~~

In a real system, snapshots should be immutable or replaced atomically after applying an entire notification. Running requests can hold a reference to an older snapshot without it being mutated mid-flight.

`DocumentStore` must handle thread safety. Per-URI locks, per-document actors/mailboxes, or a sequential queue can be used. The goal is that two `didChange` events for the same document are never applied concurrently out of order, while different documents can still be processed in parallel.

## 21. Coordinating between DocumentStore and the workspace index

`DocumentStore` holds buffers of open documents. The workspace index typically holds project-wide information such as symbols, modules, and references. Both components have different lifecycles.

A buffer change can:

1. Update `DocumentStore` immediately.
2. Mark the new document version.
3. Parse the document and produce an AST.
4. Update the workspace index if the AST is sufficiently stable.
5. Mark dependent documents as needing re-checking.
6. Publish diagnostics when results match the current revision.

Do not update the workspace index with an older AST after a newer AST has already been published. Index updates can be tagged with document version and workspace generation to reject late results.

## 22. Example processing a sequence of changes

Suppose the initial document is:

~~~text
service "catalog" {
    replicas = 2
}
~~~

The client opens the document at version 1. The user changes `2` to `3`, then adds a `port` attribute.

A notification sequence might look like:

~~~text
didOpen(version=1, full text)
didChange(version=2, replace "2" with "3")
didChange(version=3, insert "    port = 8080\n" before closing brace)
didSave
~~~

The server executes:

1. Create snapshot version 1.
2. Apply version 2 edit onto snapshot 1.
3. Apply version 3 edit onto snapshot 2.
4. Schedule analysis of snapshot version 3.
5. Publish diagnostics for version 3 if the result is still current.
6. Receive `didSave` and update saved state if needed.

If version 2 analysis completes after version 3, version 2's results must be discarded. If the user closes the document before version 3 analysis completes, the server must not publish diagnostics for the closed document state.

## 23. Testing document synchronization

Testing must verify both the final text and version state/language results.

### 23.1. Lifecycle tests

- `didOpen` creates document state with the right URI and text.
- `didChange` updates content and version.
- `didSave` is handled even without attached text.
- `didClose` releases open state.
- Reopening a document creates a snapshot from client-sent content.

### 23.2. Full and incremental sync tests

- Full change replaces the entire content.
- Incremental change replaces the exact range.
- Multiple changes in one notification are applied sequentially.
- Insert, delete, and replace work properly.
- Empty ranges insert text at the exact position.
- Multi-line changes update the line index.

### 23.3. Unicode and newline tests

- ASCII.
- Characters outside the BMP.
- Combining marks.
- Tabs.
- LF and CRLF.
- Positions at end of line and EOF.
- UTF-8/UTF-16/UTF-32 conversions according to negotiated encoding.

### 23.4. Version and concurrency tests

- Consecutively increasing versions.
- Stale notifications.
- Stale-version parses finishing late.
- `didClose` while parsing is running.
- Two documents changing concurrently.
- Hover/completion requests concurrent with `didChange`.
- Server restart and client reopening documents.

### 23.5. Filesystem synchronization tests

- File watcher reports an unopened file changed.
- File watcher reports an open file changed externally.
- Unsaved buffers are not overwritten.
- Workspace folders added or removed.
- URIs with percent encoding or non-`file` schemes.

## 24. Workflow for implementing document synchronization

You can implement this in sequence:

1. **Negotiate capabilities:** read client capabilities and advertise supported sync modes.
2. **Create DocumentStore:** store URI, language ID, version, text, and line index.
3. **Handle didOpen:** create a snapshot from full client-sent content.
4. **Handle didChange:** apply full or incremental changes in exact order.
5. **Convert positions:** use the negotiated position encoding.
6. **Update snapshots atomically:** prevent requests from reading half-old, half-new state.
7. **Schedule analysis:** tie AST, semantic model, and diagnostics to the version.
8. **Discard stale results:** verify version before publishing or updating indexes.
9. **Handle save/close:** update saved state and release buffers upon close.
10. **Coordinate file watchers:** separate disk changes from buffer changes.
11. **Recover state:** accept full text again after restarts or desynchronization.
12. **Test concurrency and Unicode:** confirm exact positions and edit ordering.

## 25. Design principles

- **The editor buffer is the source of truth for open content:** never replace it with stale disk data.
- **Honor negotiated capabilities:** only use full/incremental modes supported by both sides.
- **Apply edits in exact order:** subsequent ranges are evaluated on the state after previous edits.
- **Tie versions to snapshots:** never use stale analysis results for a newer document.
- **Use the right position encoding:** UTF-8, UTF-16, or UTF-32 must be converted consistently.
- **Clear half-open ranges and line indexes:** avoid drift at line endings, newlines, and Unicode.
- **Consistent snapshots per request:** never mix AST, text, and symbol tables from different revisions.
- **Cancel or discard stale tasks:** prevent stale diagnostics and caches.
- **Separate buffers from disk state:** file watchers must not overwrite unsaved changes.
- **Standardize URI handling:** support files and virtual documents without creating duplicate states.
- **Recover with full snapshots:** when an incremental edit is lost, never guess content.
- **Test lifecycle, concurrency, and edge cases:** accurate sync is the foundation for every language feature.

Document synchronization ensures the language server analyzes the exact content the user is editing. When the open/change/save/close lifecycle is managed cleanly, full or incremental edits are applied in order, versions and position encodings are respected, and immutable snapshots and async result checks are in place, the server can deliver consistent diagnostics and language features even when documents change continuously, remain unsaved, or span dependent modules.
