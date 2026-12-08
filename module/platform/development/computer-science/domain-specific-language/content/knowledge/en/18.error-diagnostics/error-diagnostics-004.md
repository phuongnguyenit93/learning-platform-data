# Error Location

In a Domain-Specific Language (DSL), **error location** is the information indicating where an issue was detected in a program or source document. A helpful diagnostic does not merely say the program is wrong; it must identify the relevant file or document, the text span of interest, start and end positions, and enough context for the user to understand and fix the issue.

For example, suppose a user writes:

~~~text
policy OrderPolicy {
    when order.totla > 1000 then approveOrder;
}
~~~

If the `Order` type lacks a `totla` property, an "Unknown property" message is only truly useful when it points straight at `totla`, while optionally linking to the `Order` declaration or suggesting `total`. Highlighting the entire file or entire line forces the user to hunt for the mistake. Pointing mistakenly at `>` or a preceding character can cause them to edit the wrong part of the program.

Error location is used throughout DSL processing: the lexer detects invalid characters, the parser detects malformed structure, the name resolver detects missing references, the type checker detects incompatible operations, the domain rule checker detects business violations, and the runtime records execution errors. IDEs, Language Servers, formatters, quick fixes, and logging systems all need a unified location model.

## 1. What is an error location?

An *error location* (or *diagnostic location*) is the source location attached to an issue detected in a program. Depending on the error kind, the location can be a point, a text span, or multiple related positions.

Common forms:

- **Point location:** a single point in source, often used when a token is missing at the end of a statement or content needs to be inserted at a position.
- **Source range/span:** a start-to-end interval, typically used to highlight an offending token, expression, or statement.
- **Related location:** one or more source spans that help explain the cause, such as the first declaration of a duplicate name.
- **Origin location:** the location of a macro, template, include, or DSL construct that generated the offending node.
- **Runtime location:** the location of the DSL rule or action executing when an error occurred.

A diagnostic can have a primary location and multiple related locations. Not every error has a precise source location: file-reading errors, environment config errors, or service connection failures may only attach to a document or config component, without a span inside DSL text.

### Example of primary and related locations

~~~text
entity Customer {
    id: CustomerId;
}

entity Customer {
    email: EmailAddress;
}
~~~

If the DSL forbids duplicate `Customer` declarations in the same namespace, the primary location can be the name in the second declaration. The related location points to the name in the first declaration. The diagnostic then explains both where the conflict occurred and where the name was already taken.

## 2. Distinguishing error location from related concepts

Error location relates to source position, source span, and diagnostic, though the concepts are not identical.

| Concept | Meaning | Example |
|---|---|---|
| Source position | A point in a source document. | Cursor position right after `then`. |
| Source range/span | A source slice with start and end points. | The entire identifier `totla`. |
| Diagnostic | A record describing an issue. | Error `Unknown property`. |
| Error location | Primary or related locations of a diagnostic. | Span of `totla` and span of `Order` declaration. |
| Stack trace | Call chain leading to a runtime error. | Runtime function called from rule `ApproveOrder`. |
| Source map | Position mapping between generated code and DSL source. | Java line mapped back to a DSL statement. |

A diagnostic can exist without a source span, e.g., failing to open a config file. A source span can also be used for non-error features such as Go to Definition or semantic highlighting.

## 3. Data model for error location

A diagnostic model usually needs more information than two offset numbers.

~~~text
Diagnostic
  code
  severity
  message
  primaryLocation
  relatedLocations
  notes
  suggestedFixes
  sourceVersion

DiagnosticLocation
  sourceId
  range
  label

SourceRange
  startOffset
  endOffset
~~~

These fields may be named differently in an API, but need a clear contract.

| Field | Role |
|---|---|
| `code` | Stable code for looking up docs, filtering errors, or writing tests. |
| `severity` | Level such as error, warning, information, or hint. |
| `message` | User-facing description of the issue. |
| `primaryLocation` | Primary source span to highlight. |
| `relatedLocations` | Other locations helping explain the issue. |
| `notes` | Supplemental info or possible causes. |
| `suggestedFixes` | Applicable repair edits. |
| `sourceVersion` | Document version the locations refer to. |

`sourceId` identifies the file or document. One must never assume offset 50 in `orders.dsl` means the same as offset 50 in `customers.dsl`. Every range must belong to an identified source.

### Model in Java

~~~java
record SourceId(String value) {}

record SourceSpan(
    SourceId sourceId,
    int startOffset,
    int endOffset
) {
    SourceSpan {
        if (startOffset < 0 || endOffset < startOffset) {
            throw new IllegalArgumentException("Invalid source span");
        }
    }
}

enum Severity {
    ERROR, WARNING, INFORMATION, HINT
}

record RelatedLocation(String message, SourceSpan span) {}

record Diagnostic(
    String code,
    Severity severity,
    String message,
    SourceSpan primarySpan,
    java.util.List<RelatedLocation> relatedLocations
) {}
~~~

This is an illustrative model. In production systems, offset units, document version, optional primary spans, notes storage, and code fix structures must be defined. If `SourceSpan` can lack a source or range, represent that explicitly with an optional type rather than using dummy values like `0`.

## 4. Half-open source intervals

A common convention represents ranges as half-open intervals `[start, end)`: starting at `start` and ending just before `end`.

For example, with the string:

~~~text
totla
~~~

if the token begins at offset 0 and has length 5 in the chosen counting unit, the span is `[0, 5)`. The length equals `end - start`.

Advantages of half-open intervals:

- Length is computed directly as `end - start`.
- An empty span is represented by `start == end`.
- Adjacent spans can be `[0, 5)` and `[5, 9)` without overlapping.
- Fits many string-slicing APIs with exclusive end indices.

### Zero-width span errors

A syntax error can arise from a missing token:

~~~text
when order.total > 1000
~~~

If the DSL requires `then Action;`, the parser can report missing `then` at the end of the expression. There is no erroneous character to highlight, so the position can be an empty span `[n, n)` right after the last token. The editor can display a caret marker there with the message "Expected `then`".

Do not expand the span onto the preceding character just to avoid an empty range. The logical position should be accurate; the UI can decide how to render it.

### Enclosing span errors

Sometimes an error does not lie in a single token but across an entire construct:

~~~text
transaction {
    reserveInventory(order);
    capturePayment(order);
~~~

If the block remains unclosed at EOF, the diagnostic can point to EOF and add a related location at the opening `{`. This tells the user where to insert `}` and which construct is incomplete.

## 5. Coordinate units: bytes, Unicode, and UTF-16

One common cause of shifted error locations is different components using different coordinate units. "Offset 10" might mean the 10th byte, 10th code point, or 10th UTF-16 code unit.

### Byte offset

Byte offset counts bytes from the start of encoded data. In UTF-8, a single code point can take one to four bytes. Byte offsets suit parsers operating directly on UTF-8 buffers, yet cannot be used directly as character indices in a UTF-16 API.

### Unicode code point offset

Code point offset counts Unicode code values. A single visible character to a user may comprise multiple code points, e.g., a base letter and a combining mark. Thus, code point count does not necessarily equal visible character count.

### UTF-16 code unit offset

Java and JavaScript represent strings in UTF-16 code units. A code point outside the Basic Multilingual Plane (BMP) is represented by a surrogate pair taking two code units. Many editor APIs and language protocols also use UTF-16 for character position fields.

### Line and column

Line/column coordinates are easier to read than offsets, yet require defining:

- Are lines and columns 0-based or 1-based?
- Are columns counted in bytes, code points, UTF-16 code units, or visual cells?
- Does a tab count as one character or expand to tab width?
- Is CRLF treated as one logical newline or two separate control characters?
- How are combining characters displayed and counted?

No single convention suits every layer. Choose an internal coordinate system and convert accurately at API boundaries.

| Coordinate system | Unit | Notes |
|---|---|---|
| Byte offset | Byte | UTF-8 has multibyte characters. |
| Code point offset | Unicode code point | One visible character may have multiple code points. |
| UTF-16 offset | UTF-16 code unit | Non-BMP code points take two units. |
| Line/column | Line and defined column unit | Must define base and column counting. |
| Visual column | Display cell | Depends on tab width, font, and Unicode. |

## 6. Converting offsets to lines and columns

Compilers typically store offsets because they are stable and easy to attach to tokens. When displaying diagnostics, tooling converts offsets into lines and columns.

### Line start table

A `SourceText` can store a list of line-start offsets:

~~~text
lineStarts = [0, 21, 68, 104, ...]
~~~

Given an offset, find the largest element in `lineStarts` not exceeding that offset. The element's index gives the line; relative column is computed from the offset minus the line start, then converted to the unit required by the editor.

Using binary search, line lookup runs in \(O(\log n)\), where `n` is the number of lines. For large documents and many diagnostics, a line index converts much faster than scanning from the start of the file per error.

### LF, CRLF, and CR

Text files may use `LF` (`\n`), `CRLF` (`\r\n`), or `CR` (`\r`). The source manager must handle all newline forms properly. If `CRLF` is counted as two line breaks, all subsequent positions will be off. If only `LF` is recognized, a file using bare `CR` will report wrong line numbers.

### Tabs and display columns

A tab is one character yet can occupy multiple screen cells. If tab width is 4, the display position after a tab depends on the column before the tab. Therefore, column offsets should not be conflated with visual columns. The parser stores stable coordinates; the editor computes visual placement.

### Combining Unicode

The letter `é` can be represented by one precomposed code point or by `e` plus a combining acute accent. Both strings look identical yet have different numbers of code units. If the DSL normalizes Unicode, it must preserve a mapping back to the original text so diagnostics do not point inaccurately. If it does not normalize, all components must use the same source string and offset convention.

## 7. Error locations across DSL processing phases

Each phase detects different issues and typically has an appropriate way to select spans.

| Phase | Error kind | Where location should point |
|---|---|---|
| Source reading/decoding | Invalid encoding, unreadable file | Byte offset or document ID; may lack a text span. |
| Lexer | Invalid character, bad escape sequence | Offending character or lexeme. |
| Parser | Missing token, misplaced token, unclosed construct | Unexpected token, insertion point, or enclosing construct. |
| AST validation | Missing required field, invalid multiplicity | Node or declaration violating structure. |
| Name resolution | Undeclared name, duplicate name, ambiguous reference | Reference or conflicting declaration. |
| Type checking | Type mismatch, wrong argument count | Incompatible expression, operand, or argument. |
| Domain semantic check | Invariant or policy violation | DSL construct or value involved in violation. |
| Runtime | Failure executing action or accessing data | DSL statement/rule that triggered the operation. |
| Code generation | Cannot emit target construct | AST/IR node unsupported by backend. |

### Lexical errors

Example:

~~~text
let amount = 100 @ 5;
~~~

If `@` is not a valid token in this context, the lexer should point to `@`. If the lexer can recover and continue, it can emit an error token alongside the diagnostic.

### Syntax errors

~~~text
when order.total > 1000 approveOrder;
~~~

If the grammar requires `then` between condition and action, the parser can point to `approveOrder`—the token encountered while expecting `then`—or use an empty span before `approveOrder` to show where to insert the keyword. The diagnostic should state the expected token.

### Name resolution errors

~~~text
when order.totla > 1000 then approveOrder;
~~~

If `totla` does not exist on `Order`, the primary span should cover `totla`. A hint `total` and a related location pointing to the `Order` type declaration can be added.

### Type errors

~~~text
when order.createdAt > 100 then approveOrder;
~~~

If `createdAt` has type `DateTime` and `100` is `Integer`, the diagnostic can point to the `100` operand or the entire comparison expression, depending on how the error is explained. A related location can point to `createdAt`'s declaration so the user sees its actual type.

### Domain rule violations

~~~text
approveOrder(order) when order.paymentStatus == PENDING;
~~~

If domain policy forbids approving unpaid orders, the diagnostic should point to the violating condition or action. If the violation only emerges with runtime data, the runtime must attach the error to the source rule and relevant data per security policy.

## 8. Choosing precise spans

The primary location should highlight the smallest portion sufficient for the user to understand and fix the error. Too wide a span creates noise; too narrow a span may fail to explain the problem.

### Pointing to an invalid token

If a token is disallowed at the current position, point to that token.

~~~text
let total = ) 100;
             ^
~~~

### Pointing to a missing-token position

If the parser expects a token but hits EOF or the next token, use a point location or zero-width span where it should be inserted.

~~~text
when order.total > 1000
                        ^ expected `then`
~~~

### Pointing to the whole expression

If the error belongs to the composite construct, e.g., an invalid operator between two expressions or a condition not returning boolean, the span of the entire expression may be more appropriate.

### Pointing to the declaration name

On duplicate declarations, the primary location is typically the name in the new declaration; the related location points to the earlier declaration. When a name is undeclared, the primary span is the referenced name.

### Pointing to the parent construct when no specific token applies

Some errors violate an invariant of an entire declaration. For instance, a `Policy` must have at least one rule, yet its rule list is empty. The span of the policy declaration or the location where content should be added may be appropriate.

## 9. Primary and related locations

Multi-location diagnostics help explain relationships between source fragments.

### Duplicate declarations

~~~text
entity Order { ... }
entity Order { ... }
~~~

Primary location: the `Order` name in the second declaration. Related location: the `Order` name in the first declaration, labeled "First declaration is here".

### Type-mismatched reference

~~~text
let createdAt: DateTime;
let age: Integer = createdAt;
~~~

Primary location: the `createdAt` expression in the assignment. Related location: the declaration of `createdAt`, where type `DateTime` is established.

### Wrong number of arguments in a function call

~~~text
function send(to: Email, subject: Text, body: Text);

send("ops@example.test", "Alert");
~~~

The primary location can be the entire `send(...)` call, since the error concerns argument count. The related location points to the function declaration so the user sees the expected signature.

### Dependency cycles

If two modules import each other and the DSL forbids cycles, the diagnostic can list the multiple import sites forming the cycle. The primary location can be the import edge where the cycle was detected; related locations record the remaining edges in the path.

Do not send too many unnecessary related locations. Pick positions that help the user understand the cause or navigate to related declarations.

## 10. Error locations at EOF and incomplete constructs

In IDEs, users often pause mid-typing. The lexer and parser must report useful errors even on incomplete documents.

Example:

~~~text
policy OrderPolicy {
    when order.total > 1000 then
~~~

The parser may be expecting an `Action` after `then`. The error location is EOF. The diagnostic should say "Expected an action after `then`", rather than merely "Unexpected end of file".

With an unclosed brace:

~~~text
transaction {
    reserveInventory(order);
~~~

The diagnostic can place the primary location at EOF and a related location at the opening `{`. This explains where the block missing its closing brace began.

### Synthetic tokens and insertion points

A parser may fabricate a synthetic (*missing*) token to continue parsing. A synthetic token has no actual lexeme in source, so it should carry a zero-width span at the insertion site. Do not pretend that token occupies real source text.

### Avoiding cascading errors

A first syntax error can cause the parser to emit many secondary errors. Secondary error locations can be noisy if the parser has not recovered structure. The parser should use a suitable recovery strategy and can suppress or mark diagnostics derived from a root error.

## 11. Error location and syntax recovery

A parser can recover from an error by skipping tokens, inserting dummy tokens, or synchronizing at milestone tokens such as `;`, `}`, or keywords starting the next statement.

Example:

~~~text
when order.total > then approveOrder;
when order.isPaid then capturePayment;
~~~

The parser can detect the missing expression after `>`, synchronize at `then`, and continue parsing the next rule. The first diagnostic should point to `then` or the empty position before it, depending on policy. Any error in the second rule must not mistakenly inherit the location of the first error.

### Recovery span

Some parsers preserve the span of skipped tokens to report "Unexpected tokens in this statement". This span may cover multiple tokens. Once recovery completes, the parser must re-establish the location of the subsequent construct.

### Root diagnostics and secondary diagnostics

If a missing `)` causes several following expressions to misparse, one primary error can be emitted at the missing closing parenthesis while secondary recovery errors are curtailed. This helps users fix the root cause first.

## 12. Error locations in AST and semantic checks

Parsers usually attach spans to tokens or CST/AST nodes. Semantic checkers use these spans when detecting issues.

### AST node spans

An AST node can store a span enclosing the entire source construct that produced it. Child nodes keep their own spans so diagnostics can point more precisely.

Example:

~~~text
GreaterThan
├── left: PropertyAccess(order.total)
└── right: NumberLiteral(1000)
~~~

The span of `GreaterThan` covers the whole expression; the span of `PropertyAccess` covers `order.total`; the span of the property name itself can be `total`. When the property does not exist, using the property-name span is usually better than spanning the whole comparison.

### Synthetic nodes

Some AST nodes created during desugaring or normalization lack a direct source slice. A node can inherit the span of the original syntax or store a separate origin. If an error arises from a synthetic node, the diagnostic must map back to the syntax the user wrote.

### Resolved types and references

Once an AST carries type annotations or symbol links, this metadata lets diagnostics point to both usage sites and declaration sites. For instance, a "Cannot compare DateTime with Integer" error can place its primary span on the incompatible operand and a related location on the other operand's type declaration.

## 13. Error locations in macros, templates, and includes

Macros and templates can generate constructs that do not appear literally in the calling text. A diagnostic needs to distinguish where the user invoked it, where it was defined, and where the error arose after expansion.

### Call site and definition site

~~~text
// macros/order.dsl
macro approveIfPaid(order) {
    when order.payment.status == ACCEPTED then approveOrder;
}

// policies/main.dsl
approveIfPaid(order);
~~~

If macro expansion produces an error, tooling can provide:

- Primary location at the macro call in `main.dsl`.
- Related location at the expression inside the macro definition in `order.dsl`.
- Argument location if the error involves the `order` passed in.

### Origin chain

When a construct undergoes multiple transformations, an origin chain can be preserved:

~~~text
Generated node
  <- expanded from invocation at policies/main.dsl:8
  <- defined by macro at macros/order.dsl:2
  <- argument supplied at policies/main.dsl:8
~~~

The diagnostic can choose the most appropriate position as the primary location and provide remaining steps as related locations or notes.

### Includes and imports

Every node from an included file must retain the source identity of that file. Do not rewrite all spans to the root file simply because the root file included it. If an error is in `common/rules.dsl`, the user needs to be taken to that exact file.

## 14. Error locations in generated code

A DSL may be compiled into Java, SQL, JavaScript, workflow configurations, or another target format. When an error occurs in target code, users usually need to know which DSL statement produced it.

### Source maps

A source map maps positions in a generated artifact back to DSL source locations. Example:

DSL:

~~~text
when order.total > 1000 then approveOrder;
~~~

Generated Java:

~~~java
if (order.getTotal().compareTo(new BigDecimal("1000")) > 0) {
    orderService.approve(order);
}
~~~

If `orderService.approve` throws an exception, the Java stack trace points to a generated line. A source map lets the IDE or runtime link the error back to the original DSL statement.

### One-to-many and many-to-one mappings

One DSL statement can generate many target lines; many DSL statements can be merged into one target snippet. Hence, a source map is not necessarily a one-to-one mapping. A generated snippet may need to link to an entire source declaration or a parent node.

### Support code with no direct source

The compiler may generate constructors, helpers, or validation code with no specific corresponding DSL line. These parts should be marked generated or linked to the enclosing declaration, rather than assigned a bogus source location.

## 15. Runtime error locations

Runtime errors appear after a program has passed partial or full static checks. Examples: inventory service unresponsive, live data violates assumptions, division by zero, or a business action is rejected.

### Attaching runtime failures to DSL statements

If an interpreter is executing:

~~~text
reserveInventory(order);
~~~

and the inventory service returns an error, the runtime should record the span of `reserveInventory(order)` along with the error code from the service. Diagnostics or logs can display:

~~~text
policies/order.dsl:18:5: error DSL-R401: Inventory reservation failed.
  Source action: reserveInventory(order)
  Cause: inventory service rejected the reservation.
~~~

The source location helps operators find the rule that triggered the operation. The external cause can be displayed separately, avoiding confusion between DSL syntax errors and service errors.

### DSL call stack

If a rule calls an action, the action calls a sub-workflow, and the sub-workflow calls another DSL function, the runtime can maintain a DSL-level call stack. This is more useful than internal interpreter stack traces because it shows the steps the user declared.

~~~text
DSL execution trace:
  OrderPolicy at policies/order.dsl:4
  -> ApproveOrder at workflows/approval.dsl:12
  -> reserveInventory at actions/inventory.dsl:7
~~~

### Asynchronous errors

An action may launch an async task, and an error may occur after the original execution thread finishes. The runtime needs to retain a correlation ID or execution context to link the error back to the rule and span that started the task. Do not rely on the current thread's stack frames if execution moved to another thread.

## 16. Errors across multiple files and sources

A DSL project typically spans multiple files. Error locations must attach to a source identity, not just an offset.

Example:

~~~text
project/
  main.dsl
  models/order.dsl
  policies/approval.dsl
  workflows/shipping.dsl
~~~

`approval.dsl` may reference type `Order` declared in `models/order.dsl`. If a property does not exist, the primary location is typically the reference in `approval.dsl`; a related location can point to the `Order` declaration in `order.dsl`.

### Cross-module diagnostics

An error can involve multiple sources:

- Where the name is used.
- Where the name is declared.
- Where the name is imported or aliased.
- Where the violated type or rule is defined.

Diagnostics should differentiate each location's role with labels such as "Referenced here", "Declared here", "Imported here", or "Conflicting declaration".

### Virtual sources

Not every document has a file path. A DSL may be written inside a form, an embedded editor, configuration loaded from a database, or an in-memory document. In such cases, the source ID can be a virtual URI or an application-assigned document ID. Diagnostics still need sufficient identification for the UI to navigate the user to the right input area.

## 17. Error locations in IDEs and Language Servers

IDEs use error locations to highlight spans, show tooltips, navigate, and apply quick fixes. The Language Server Protocol (LSP) is a common protocol for providing these services.

In LSP, a document is identified by URI. Diagnostics contain a range with `start` and `end`; each position has 0-based `line` and `character`. Under LSP's UTF-16 convention, `character` is measured in UTF-16 code units.

If an internal lexer uses UTF-8 byte offsets, the server must convert byte offsets to lines and UTF-16 columns before sending diagnostics. Never send raw byte offsets directly in the `character` field.

### IDE features built on error locations

| Feature | Location usage |
|---|---|
| Diagnostics | Highlighting ranges and showing messages. |
| Problems panel | Listing errors with file, line, and column. |
| Go to Location | Moving cursor to the source slice. |
| Related Information | Displaying related declarations or causes. |
| Quick Fix | Replacing or inserting text at a range. |
| Hover | Showing diagnostic details on mouse hover. |
| Code Lens | Showing extra info attached to declarations or source lines. |

### Document versions

In an editor, users may edit text while the server is analyzing. Diagnostics from an older version can point to wrong places after insertions or deletions earlier in the file. The server must tag analysis results with the input version and discard stale results when publishing.

If a quick fix was created from an old version, the client must verify the range and context before applying. Do not apply old spans to new text without mapping.

## 18. Error locations and code actions

A code action or quick fix is an applicable edit based on a diagnostic. Accurate error locations are a prerequisite so the action modifies only what is needed.

Example:

~~~text
when order.totla > 1000 then approveOrder;
~~~

The diagnostic has a primary span on `totla` and proposes replacing it with `total`.

~~~text
CodeAction
  title: Replace 'totla' with 'total'
  edit:
    range: span(totla)
    newText: "total"
~~~

A quick fix can:

- Replace a token.
- Insert a missing token at a zero-width range.
- Delete an extra token.
- Add an import or qualified name.
- Rename a declaration and its references by symbol identity.
- Create multiple text edits across one or more files.

### Distinguishing quick fixes and refactoring

A quick fix typically resolves a specific diagnostic. Refactoring may change multiple locations and files based on the semantic model. Both require accurate ranges and source identities; refactoring also must ensure references are updated by symbol rather than plain text replacement.

## 19. Error locations in graphical and form-based syntaxes

Not all DSLs are text-based. A graphical DSL may use boxes, nodes, connectors, and properties; a form-based DSL may use input fields or table rows.

### Graphical DSLs

An error can attach to:

- A node or edge ID.
- A geometric region on the canvas.
- A property of a node.
- An invalid connector.
- Edges or nodes forming a disallowed cycle.

For example, a workflow has an `ApproveOrder` node yet lacks a failure-handling branch. The diagnostic can attach to the decision node or the missing output port.

### Form-based DSLs

An error can point to field `ShippingMethod`, data row 4, or a cell holding an invalid value. Source identity can then be form ID, row ID, or cell ID instead of a text file.

### Unified diagnostic model

A generalized location model with distinct locator kinds can be used:

~~~text
TextLocation(sourceId, range)
GraphLocation(documentId, elementId, propertyId)
FormLocation(formId, rowId, fieldId)
~~~

The UI layer translates each location kind into appropriate navigation and highlighting.

## 20. Error locations and sensitive data

Diagnostics need enough detail to fix errors yet must not inadvertently disclose sensitive data. For instance, an error occurring while processing an order might involve an email, address, or customer ID. Messages shown to users do not necessarily need to embed full data values.

Key principles:

- Prefer pointing to the offending DSL expression or declaration rather than embedding live data into messages.
- Mask or strip tokens, secrets, and identifying data from logs not intended for authorized personnel.
- Separate author-facing diagnostics from operational logs for authorized staff.
- Keep a correlation ID to look up details in an access-controlled system.
- Do not place secrets or sensitive content into quick fixes or related locations.

For example, instead of showing "Payment failed for card 4111…", a diagnostic can say "Payment authorization failed for this action" and provide an authorized lookup reference ID.

## 21. Error locations and origin after transformations

A DSL program may undergo desugaring, normalization, lowering, and code generation. A node failing at a later stage may no longer correspond directly to an original text slice.

### Span inheritance

When a node is replaced by an equivalent node, the new node can inherit the source node's span. For example, `UnlessRule` is lowered into `ConditionalRule` with condition `Not(...)`; the new structure can retain the span of the `unless` statement.

### Synthetic nodes

A transformation can create multiple new nodes from a shorthand syntax. Those nodes can share a pointer to the original span or retain separate origins distinguishing what generated them.

### No direct location

Some nodes generated by optimization, such as temporary variables or helper calls, lack a dedicated source slice. They can attach the parent node's origin, be marked generated, or link to input nodes. Do not arbitrarily assign offset 0 or a random line.

### Mapping across multiple passes

If the AST goes through multiple passes, origin info must be propagated or updated throughout. If one pass constructs new nodes while dropping source metadata, later pass diagnostics may retain only IR or target code positions that users cannot understand.

## 22. Error locations in multi-version projects

Source locations always belong to a specific document snapshot. When a document changes, old ranges can become stale.

### Versioned diagnostics

Every analysis result should record the document version. If the editor's current version differs from the diagnostic's version, the client or server must discard, recompute, or remap positions using a defined mechanism.

### Incremental edits

When a user inserts characters near the top of a file, offsets of all following spans increase. When deleting a slice, offsets decrease. An old span cannot be used verbatim on the new text.

### Immutable snapshots

One design pattern creates an immutable source snapshot for each analysis run. Tokens and AST reference that snapshot. When a new version arrives, a new snapshot is created, and old results are never re-interpreted against the new text.

### Navigating to historical locations

For historical logs or build reports, locations may reference a specific commit or version. The UI should open that exact revision or indicate the location belongs to an older version, rather than opening the current file and jumping to a mismatched offset.

## 23. Formatting diagnostics for users

A good error message quickly answers three questions: what is wrong, where is it, and what to check next.

Example:

~~~text
policies/order.dsl:2:20: error DSL2003: Unknown property 'totla' on type 'Order'.
  2 |     when order.totla > 1000 then approveOrder;
    |                   ^^^^^
  help: Did you mean 'total'?
  note: 'Order' is declared in models/order.dsl:4.
~~~

A helpful format typically includes:

- Document path or name.
- Readable line and column.
- Severity and error code.
- Short message clearly stating the problem.
- Source snippet with a position marker.
- Fix hint if justified.
- Related location when extra explanation helps.

### Span length and presentation

For token errors, markers can underline the token. For missing-token errors, markers can sit at the insertion point. For whole-statement errors, the UI can use a subtle underline or highlight instead of drawing a long, hard-to-read caret line.

### Message language

Messages should use terminology consistent with DSL documentation. Stable error codes enable lookups even when messages are translated into multiple languages. Program logic should never depend on matching message text.

## 24. Multiple diagnostics and display order

A file can have many errors. The compiler or IDE must decide how to order and group diagnostics.

### Sorting by source location

A common choice sorts by source URI, start offset, and severity. This lets users read errors in order of appearance in the document.

### Grouping related errors

Multiple diagnostics may stem from one root cause. For example, a missing `}` can produce many parser errors on later lines. They can be grouped under a root error or marked as derived errors to reduce noise.

### Capping counts

On severely broken documents, a parser might emit thousands of diagnostics. An IDE can limit displayed errors or prioritize errors near the cursor. However, UI limits should not discard diagnostic data needed for build reports or tests.

### Overlapping locations

Two distinct errors may point to the same span. The UI must display both or merge info without losing codes and severities. Do not arbitrarily overwrite a high-severity diagnostic with a low-severity one.

## 25. Testing error locations

A program may be analyzed correctly while diagnostics point to the wrong place. Therefore, tests should assert error kind, message or code, and range.

### Lexer tests

Input:

~~~text
let amount = 10 @ 2;
~~~

Expect the lexer diagnostic to point strictly to `@`, without covering `10` or `2`.

### Parser tests

Input:

~~~text
when order.total > 1000
~~~

Expect the diagnostic to indicate the position needing `then` or EOF per the parser's convention.

### Name resolution tests

Input:

~~~text
when order.totla > 1000 then approveOrder;
~~~

Expect the primary span to be `totla`; related location can point to the `Order` declaration.

### Duplicate declaration tests

Input contains two declarations with the same name. Verify primary location is the conflicting declaration and related location is the prior declaration.

### Unicode tests

Place Vietnamese characters or non-BMP characters before the offending token. Verify internal offsets, line/column, and editor positions point to the exact same token. Testing ASCII alone is insufficient because coordinate systems coincide for ASCII.

### Newline and tab tests

Run the same test suite with LF, CRLF, CR, tabs, and no trailing newline. Verify lines/columns do not drift.

### Source map tests

Generate code from the DSL, intentionally trigger a runtime error in a generated action, and verify the location maps back to the corresponding DSL statement.

### Version tests

Produce diagnostics on an old version, insert text before the span, then deliver the stale result. Verify the system does not display diagnostics at wrong positions in the new version.

## 26. Example range test in Java

A simple test can assert a token's span:

~~~java
@Test
void unknownPropertyDiagnosticPointsToPropertyName() {
    String source = "when order.totla > 1000 then approveOrder;";

    Diagnostic diagnostic = analyze(source).stream()
        .filter(d -> d.code().equals("DSL2003"))
        .findFirst()
        .orElseThrow();

    SourceSpan span = diagnostic.primarySpan();
    assertEquals("totla", source.substring(
        span.startOffset(), span.endOffset()
    ));
}
~~~

This illustrative snippet assumes offsets use the same unit as Java's `String.substring`, i.e., UTF-16 code units. If the parser uses UTF-8 byte offsets, conversion is needed before slicing a Java string.

A thorough test suite can also verify source ID, version, severity, related locations, and code action content.

## 27. Common design mistakes

**Storing only line and column.** Updating positions after edits and mapping across encodings becomes difficult. Offsets and source identity usually make a better foundation; lines/columns can be computed as needed.

**Not defining the offset unit.** A lexer using bytes while the IDE uses UTF-16 causes diagnostics to drift on Unicode.

**Confusing 0-based and 1-based indexing.** Internal APIs often use 0-based indices, whereas user-facing messages typically display 1-based lines/columns. Conversion must happen at the boundary.

**Using spans that are too wide or too narrow.** Highlighting a whole file for a token error adds noise; highlighting an unrelated character can mislead the user into fixing the wrong spot.

**Lacking source identity.** An offset without an associated file or document is insufficient for navigation.

**Omitting related locations.** Duplicate declarations, type mismatches, or dependency cycles are hard to explain when pointing to only one place.

**Assigning fake locations to synthetic nodes.** Auto-generated nodes need an origin or generated status, not arbitrary pointers to the top of the file.

**Using stale diagnostics after document changes.** Old versions cause the editor to underline wrong regions.

**Ignoring newlines and Unicode.** Programs working on ASCII/LF can report wrong locations on Vietnamese or CRLF files.

**Embedding sensitive data in messages.** Error locations and logs need to be helpful yet obey access rights and data protection policies.

**Matching messages instead of error codes.** Messages can be translated or refined; codes are far more stable for tests and tooling.

## 28. Workflow for designing DSL error locations

A practical workflow may include:

1. **Define source identity:** file, URI, virtual document, or graphical model ID.
2. **Choose internal coordinate system:** bytes, code points, or UTF-16; define unit and half-open intervals clearly.
3. **Build a source manager:** store snapshots, encoding, line index, and versions.
4. **Attach spans to tokens and AST:** lexer records token spans; parser propagates spans to nodes; transformation passes retain source origins.
5. **Standardize diagnostics:** code, severity, message, primary location, related locations, and fixes.
6. **Define span selection rules:** invalid token, missing position, expression, declaration, or enclosing construct.
7. **Handle multiple sources:** imports, includes, macros, templates, and generated code.
8. **Integrate IDE/LSP:** convert accurately to protocol ranges and navigate by URI.
9. **Manage versions:** discard stale diagnostics and ensure quick fixes apply to matching snapshots.
10. **Protect data:** control message content, related info, and logs.
11. **Test coordinates:** Unicode, newlines, tabs, EOF, multiple files, source maps, and continuous edits.

## 29. Checklist template for a diagnostic

When a DSL component detects an error, consider these questions:

- Does the diagnostic have a stable code and appropriate severity?
- Is there a clear source identity?
- Does the primary location point to the exact part the user needs to inspect?
- Does the range use the right unit and start/end convention?
- For missing tokens, is the insertion point properly represented?
- Is there a related declaration or location that helps explain the cause?
- Does the message clearly state the violated condition using consistent domain terms?
- Is there a safe quick fix with sufficient info to apply?
- Does the location belong to the current document version?
- If the error originates from macros or generated code, is source origin preserved?
- Do messages and related locations avoid exposing sensitive data?
- Do tests verify ranges with Unicode, newlines, and tabs?

## 30. Deliverables after designing error locations

A complete location diagnostic design usually produces:

- **Source model:** source ID, snapshot, version, encoding, and line index.
- **Coordinate conventions:** offset, half-open ranges, line/column base, and character unit.
- **Location metadata:** spans on tokens, CST/AST, synthetic nodes, and runtime actions.
- **Diagnostic model:** code, severity, message, primary location, related locations, and code fixes.
- **Mapping mechanisms:** Unicode, LSP/editor, macros/includes, and generated-code source maps.
- **Recovery rules:** syntax error positions, EOF, synthetic tokens, and cascading errors.
- **Version policy:** handling diagnostics and quick fixes as documents change.
- **Test suite:** errors from every phase, multiple sources, Unicode, newlines, source maps, and stale-version positions.

Error location is the bridge between internal DSL analysis and the person authoring or operating the program. When source identity, ranges, coordinate units, versions, and origins are clearly defined, the compiler can emit accurate diagnostics, the IDE can navigate and edit the exact span, and the runtime can tie failures back to the rule that triggered them. A good diagnostic does not merely say what went wrong; it helps users find the exact spot, understand related context, and know what step to take next.
