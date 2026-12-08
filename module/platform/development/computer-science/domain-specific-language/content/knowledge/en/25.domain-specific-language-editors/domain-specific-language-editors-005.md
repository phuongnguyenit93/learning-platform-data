# Hover Display

In a DSL (*Domain-Specific Language*) editor, **hover display** (or *hover information*) is a feature that shows a concise information panel when the user hovers the mouse pointer over a location in source code. The information typically explains the hovered symbol, data type, function signature, documentation, inferred value, or related warnings.

For example, suppose the user writes:

```text
service "catalog" {
    replicas = 3
    region = "asia-southeast1"
}
```

When hovering over `replicas`, the editor might show:

```text
replicas: Integer
Number of service instances.
Valid values: positive integer.
```

When hovering over `region`, hover can show its type, field description, supported values, or a link to configuration docs.

Hover helps users understand code right where they are working without switching to external documentation or manually hunting down definitions. It is especially valuable for DSLs with many attributes, domain types, built-in functions, and configuration rules.

## 1. Hover in the Editor Experience

Hover is a form of *contextual assistance*. The editor identifies the pointer location, asks the language service for relevant information at that location, and renders the result in a popup or tooltip.

Displayed info can include:

- Name and kind of the hovered symbol.
- Data type of a variable, property, or expression.
- Function signature, parameters, and return type.
- Symbol documentation.
- Inferred value or evaluated expression.
- Details on enums, constants, or literals.
- Warnings, deprecations, or discouraged usage notices.
- Brief notes on DSL rules or active syntax.

Hover is typically read-only informational display. It differs from completion, where the editor proposes insertable code; from go to definition, where the editor jumps to a declaration; and from diagnostics, where the editor continuously reports issues needing attention.

### 1.1. Examples of Hover Types

In a service declaration DSL:

```text
service "catalog" {
    replicas = 3
    image = "catalog:v2"
    deploy(region = "asia-southeast1")
}
```

Hover can supply different info depending on position:

| Position | Displayed Information |
|---|---|
| `replicas` | Type `Integer`, property description, value bounds |
| `3` | Literal type, inferred value, units if any |
| `image` | Type `String`, property description and examples |
| `deploy` | Function signature, parameters, return type |
| `region` in call | Parameter name, type, accepted values |
| Enum name | Member description and deprecation notice if any |

### 1.2. Hover by Position, Not Just by Word

Identical character strings can represent different symbols depending on scope.

```text
namespace billing {
    model Invoice { }
}

namespace inventory {
    model Invoice { }
}
```

Hovering over `Invoice` in namespace `billing` must display documentation for `billing.Invoice`; in namespace `inventory`, it must display documentation for `inventory.Invoice`.

Therefore, high-quality hover relies on name resolution and symbol identity rather than simply grabbing the word near the cursor and looking up a flat name table.

## 2. Hover Processing Flow

A hover feature typically coordinates the editor client, language server or language service, parser, semantic analyzer, and documentation store.

```text
User hovers pointer over code
            |
            v
Editor determines document and position
            |
            v
Sends hover request to language service
            |
            v
Finds token / AST node at position
            |
            v
Resolves symbol and data type
            |
            v
Collects documentation and metadata
            |
            v
Builds structured hover content
            |
            v
Editor renders popup
```

Depending on architecture, some steps may be precomputed. For example, the AST, symbol table, and type info may live in a workspace snapshot; upon receiving a hover request, the language service simply queries existing data.

### 2.1. Identifying the Document

The editor must send the identifier of the open document, typically a URI or document handle. URIs let the language service distinguish files sharing the same filename in different folders.

### 2.2. Identifying the Position

The hover position is typically sent as line and column or offset. The language service must translate it accurately into the document text, respecting the protocol's position encoding convention.

### 2.3. Finding the Node or Symbol

The language service locates the token, AST node, or semantic token enclosing the requested position. If over an identifier, it looks up the corresponding symbol reference. If over an expression, it retrieves the inferred type of that expression.

### 2.4. Generating Content and Returning Results

Once details are gathered, the service constructs the hover payload. Results can contain Markdown or plaintext formatted content, optionally accompanied by a source range depending on the protocol.

## 3. Hover and the Language Server Protocol

An editor can integrate directly with a dedicated compiler or language service. A common way to support many editors is the **Language Server Protocol (LSP)**. LSP defines communication between editor clients and language servers for features such as hover, completion, diagnostics, and go to definition.

In LSP, the client sends a `textDocument/hover` request with the document and cursor position. The server returns a `Hover` containing content and an optional range.

Illustrative JSON request example:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "textDocument/hover",
  "params": {
    "textDocument": {
      "uri": "file:///workspace/service.dsl"
    },
    "position": {
      "line": 1,
      "character": 5
    }
  }
}
```

The server might return Markdown content:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "contents": {
      "kind": "markdown",
      "value": "**replicas**: `Integer`\n\nNumber of service instances."
    }
  }
}
```

This is a simplified example illustrating structure. Field names, position encoding rules, and compatibility details must follow the LSP version supported by the client and server.

### 3.1. `textDocument/hover`

This is the request sent by the client when hover info is needed. The server receives the document URI and position, then returns hover content or `null` if no relevant info exists.

### 3.2. Hover Content

LSP supports formatted content, commonly Markdown or plaintext. Markdown allows rendering symbol names, code blocks, parameter lists, and documentation links cleanly.

### 3.3. Range

A hover response can include the range to which the content applies. The range informs the client of the related text span, while exact popup placement is decided by the editor.

### 3.4. Client Capabilities

Not all editors render every formatting feature or extension identically. The language server should emit content matching negotiated capabilities or conventions supported by the client.

## 4. Identifying the Hovered Target

Finding the target at the cursor position is the foundational step. Many cases arise:

- Cursor over an identifier.
- Cursor over a function name or type name.
- Cursor over a parameter name.
- Cursor over a literal.
- Cursor over an operator.
- Cursor over a keyword.
- Cursor inside a comment or string literal.
- Cursor over whitespace or a position with no node.

### 4.1. Hovering an Identifier

For example:

```text
customerId = customer.id
```

Hovering `customerId` can show the variable's type and declaration location. Hovering `customer` shows the variable's type; hovering `id` shows the property's type and documentation.

### 4.2. Hovering a Function

For example:

```text
result = calculateTotal(items, taxRate)
```

Hovering `calculateTotal` might display:

```text
calculateTotal(items: List<Item>, taxRate: Decimal): Money

Calculates the total value of items after applying tax.
```

### 4.3. Hovering a Parameter

If the cursor is over `taxRate` in a named-argument call, the editor can show the parameter description and expected type.

### 4.4. Hovering a Literal

Given:

```text
timeout = 30s
```

Hovering `30s` can display type `Duration`, its normalized equivalent of 30 seconds, or the DSL's unit rules.

### 4.5. Hovering a Keyword

Some editors provide syntax descriptions for keywords such as `workflow`, `retry`, `transaction`, or `match`. Content can come from grammar documentation or language server metadata.

### 4.6. Hovering Comments and Strings

Inside comments or string literals, the server can show information on escape sequences, interpolation, or formatting rules. If nothing useful applies, returning `null` is appropriate.

## 5. Semantic-Analysis-Driven Hover

Hover is most useful when it reflects the actual meaning of code, so it typically leverages semantic analysis results.

### 5.1. Symbol Resolution

Given a name `Customer`, the analyzer must know which declaration it resolves to under the active namespace, module, and imports. Hover uses the symbol ID to fetch the exact documentation and metadata.

### 5.2. Type Information

The type checker can provide:

- Declared type of a variable.
- Inferred type of an expression.
- Parameter and return types.
- Generic types after type argument substitution.
- Nullable or optional types.
- Literal types or constant values.

For example:

```text
let subtotal = 120.50
let tax = subtotal * 0.1
let total = subtotal + tax
```

Hovering `total` can display `Decimal` if the DSL infers decimal types for these expressions.

### 5.3. Generic Types

Given:

```text
repository: Repository<Customer>
```

Hover should show the instantiated type with `Customer` applied, rather than only the uninstantiated `Repository<T>`, when the type checker has concrete information.

### 5.4. Overload Resolution

A function name can have multiple overloads. Hovering a specific call site should prioritize the signature selected by the resolver. If information is insufficient to disambiguate, the server can show candidate overloads or note that it is undetermined.

### 5.5. Incomplete Type Inference

While the user types, an expression may be incomplete. Hover can show a tentative type, partial information, or nothing. Avoid stating a final type with certainty when the analyzer lacks complete data.

## 6. Hover Content by Symbol Kind

A hover provider can apply different templates depending on symbol kind.

| Symbol Kind | Appropriate Content |
|---|---|
| Variable | Name, type, inferred value, declaration location |
| Field/property | Type, description, default, constraints |
| Function | Signature, parameters, return type, documentation |
| Model/type | Qualified name, fields, generic parameters, description |
| Enum member | Parent enum, value, meaning |
| Constant | Type and constant value |
| Keyword | Syntactic meaning and examples |
| Operator | Operand types, result type, and semantics |
| Resource | Resource type, properties, and status |
| Deprecated symbol | Deprecation reason, version, and recommended replacement |

### 6.1. Hover for DSL Properties

For example:

```text
database "orders" {
    replicas = 2
}
```

Hovering `replicas` might show:

```text
replicas: Integer

Number of replicas for the database service.

Default: 1
Minimum: 1
Maximum: 10
```

This information can come from a DSL schema, annotations, or compiler metadata.

### 6.2. Hover for Built-In Functions

A DSL may provide domain functions such as:

```text
publish(event: DomainEvent): Result
```

Hover can explain that the function sends an event to a broker, state error conditions, and link to API docs.

### 6.3. Hover for Enums

```text
status = OrderStatus.PAID
```

Hovering `PAID` might display:

```text
OrderStatus.PAID

The order has been successfully paid.
```

### 6.4. Hover for Deprecated Symbols

If a property is deprecated:

```text
legacyRegion = "asia"
```

Hover can show a notice and suggestion:

```text
legacyRegion: String

Deprecated since version 2.4.
Use `region` instead.
```

This supplements diagnostic warnings and does not replace diagnostics when tools need file-level or CI error reporting.

## 7. Combining Documentation with Type Information

Hover typically draws from two content sources:

1. Information inferred by the analyzer from the current program.
2. Documentation supplied by the DSL designer or library authors.

For example, the analyzer knows `timeout` has type `Duration`, while documentation explains default units and bounds.

A hover structure can be built as:

```text
HoverInfo {
    signature: "timeout: Duration"
    documentation: "Maximum time to wait for a response."
    details: [
        "Default: 30s",
        "Minimum: 1s"
    ]
    links: [
        "Configuration reference"
    ]
}
```

### 7.1. Documentation from Source Comments

A DSL may support doc comments:

```text
/// Number of service instances.
/// Must be a positive integer.
property replicas: Integer = 1
```

The compiler can attach the doc comment to symbol `replicas` and expose it to the hover provider.

### 7.2. Documentation from Schema Metadata

Some DSLs annotate models with metadata:

```text
@description("Deployment region of the service")
@example("asia-southeast1")
region: String
```

The hover provider reads these annotations and formats them with a template.

### 7.3. Documentation from Libraries

If a symbol comes from a dependency, documentation can come from package metadata, generated API docs, or the library's symbol index. Match the exact dependency version to avoid showing documentation from a different version than the symbol in use.

### 7.4. Prioritizing and Merging Content

A symbol may have docs from several sources: source comments, schema registries, package docs, and generated metadata. The tool needs precedence rules to prevent duplicate text or conflicting details.

## 8. Formatting Hover Content

Hover should be concise, structured, and easy to scan. Markdown is typically effective because it supports headings, code blocks, lists, and links.

For example:

```markdown
**calculateTotal**(`items: List<Item>`): `Money`

Calculates the total value of a list of items.

**Parameters**
- `items`: Items to calculate.

**Returns**
- `Money`: Total value before invoicing.
```

### 8.1. Show Signatures First

For functions or methods, the signature is usually what users check first. Longer documentation can sit below it.

### 8.2. Use Code Formatting for Technical Names

Symbol names, types, parameters, and literals read more cleanly in inline code or code blocks.

### 8.3. Avoid Overly Long Content

Hover is not a full documentation page. If docs are long, show a summary plus a link to open full documentation. Excessively tall popups obscure code and impede navigation.

### 8.4. Documentation Links

Provide links to API references or guides. Point links to the matching version of the library or DSL so users do not read outdated or future documentation.

### 8.5. Copyable Content

Some editors allow selecting and copying hover text. Keep text formatting clean and avoid relying entirely on color or icons to convey meaning.

## 9. Hover for Diagnostics and Warnings

Hover can supplement diagnostic messages at the hovered position.

For example:

```text
replicas = 0
```

If a rule requires a positive integer, hover might explain:

```text
replicas: Integer

Number of instances must be greater than 0.
Current value: 0
```

Still, diagnostics remain a dedicated mechanism for reporting problems. Hover appears only when the user actively points at a location; errors needing persistent visibility in a Problems panel or underline must never rely solely on hover.

### 9.1. Diagnostic Codes

If error codes exist, hover can show the code with an explanation link. This lets users look up details without inflating the primary message.

### 9.2. Quick Fixes

Hover can explain how to fix an issue, while applying a quick fix belongs to code actions. Hovering should never silently modify file contents without explicit user action.

### 9.3. Syntax Errors

If the parser has not produced a reliable node at that spot, the service can show grammar hints or expected tokens. When no accurate information is available, returning no hover is better than inventing a guess.

## 10. Designing a Hover Provider

In language service architecture, a hover provider accepts a document and position and returns hover content.

A conceptual interface:

```text
HoverProvider {
    provideHover(document, position, context): HoverResult?
}
```

The provider can coordinate several components:

- Syntax service to locate the node.
- Symbol resolver to identify the symbol.
- Type service to supply types.
- Documentation provider to retrieve descriptions.
- Diagnostic service to fetch related warnings.
- Renderer to format content per client capabilities.

### 10.1. Separating Providers by Information Kind

There can be dedicated providers for:

- Symbol hover.
- Type hover.
- Documentation hover.
- Literal/value hover.
- Keyword hover.
- Diagnostic hover.

An orchestrator merges results by priority. For instance, hovering a resolved identifier prioritizes symbol signature and docs; hovering a literal prioritizes type and value.

### 10.2. Priority Rules

When multiple providers return results, rules must govern which content is shown. Complementary parts can be merged or the highest-confidence provider chosen.

Do not concatenate duplicate fragments that repeat signatures or documentation.

### 10.3. No Result

If the cursor sits on whitespace, a metadata-free comment, or a token with no useful info, the provider can return `null`. Empty popups or generic filler degrade the experience.

## 11. Performance and Latency

Hover is a frequent interactive action. Users may sweep the pointer across many tokens continuously, so the service must respond fast and avoid unnecessary heavy work.

### 11.1. Reusing Existing Semantic Results

If the AST, symbol index, and type info have already been computed for the current document version, hover should query those structures instead of rerunning the entire compiler pipeline.

### 11.2. Client Debouncing and Delay

Editors normally wait briefly after the pointer stops before issuing a hover request. This prevents firing requests for every pixel moved. Dwell delay is a client UX choice, not a DSL rule.

### 11.3. Canceling Stale Requests

If the user moves the pointer elsewhere, the previous request becomes obsolete. Client and server should support cancellation when the protocol permits and stop expensive computation for outdated requests.

### 11.4. Non-Blocking UI

Language services can run asynchronously. The editor should never freeze while the hover provider queries large symbol indexes or external docs.

### 11.5. Bounding Work

Hover should enforce time and content-size limits. If external docs or remote lookups fail to respond promptly, return local info first or omit non-essential parts.

## 12. Caching Hover

Hover results can be cached to lower latency, provided the cache is keyed to the right document and semantic state.

### 12.1. Cache Keys

A cache key can incorporate:

- Document URI.
- Document version or content hash.
- Position or symbol identity.
- Workspace snapshot ID.
- Dependency version if documentation depends on a package.
- Locale or output format if content is localized.

Caching solely by symbol name can serve the wrong documentation when two namespaces share a symbol name.

### 12.2. Invalidation

Invalidate cached entries when:

- The document changes.
- A symbol is renamed or changes type.
- A dependency version changes.
- Documentation comments change.
- The workspace symbol index updates.
- Settings or locale affecting output change.

### 12.3. Caching by Symbol Identity

If many sites reference the same symbol, documentation and signatures can be cached by symbol identity. Type inference or context-specific details may still need caching per position and document snapshot.

### 12.4. Avoiding Stale Data

Hover may be computed while the user edits the file. If a result returns after the document advances to a newer version, the editor should discard it or the server should verify the version before replying.

## 13. Hover in Multi-File Workspaces

DSLs often allow importing symbols from other files. Hover must operate across file boundaries.

For example:

```text
# models/customer.dsl
namespace crm {
    /// Customer profile in the system.
    public model Customer {
        id: String
        name: String
    }
}
```

```text
# api/registration.dsl
import crm.Customer

function register(customer: Customer): Result
```

Hovering `Customer` in `registration.dsl` can display documentation from the declaration in `customer.dsl`, along with its qualified name and type.

### 13.1. Symbol Index

The language service needs a way to look up symbols across files. The symbol index can store qualified name, symbol ID, declaration location, type, visibility, and documentation.

### 13.2. Unresolved Dependencies

If a module is not loaded or a dependency is unresolved, hover can show the name and partial info or note that the symbol is unresolved. Do not show metadata from a mismatched dependency version.

### 13.3. Documentation from External Libraries

If a symbol originates from a package, hover can pull package documentation or bundled metadata, bound strictly to the resolved package version.

## 14. Hover and Incomplete Content

Users often hover while writing code, before the source parses cleanly.

For example:

```text
workflow createOrder(order: Order) {
    validate order.
```

The parser may not yet recognize what follows the dot. Hovering `order` can still report type `Order`, whereas hovering right after the dot may yield no result.

### 14.1. Error Recovery

The parser can produce a partial AST or error nodes so the language service continues providing hover in unaffected regions.

### 14.2. Partial Semantic Results

The type checker may know types for some expressions even when other parts of the program fail. Hover should rely on confident info and avoid speculating beyond available data.

### 14.3. Unknown State

If a type cannot be inferred yet, the service can display `Unknown`, `Unresolved`, or a DSL-appropriate message. Never pretend a type is known when it is not.

## 15. User Experience

Hover should appear at the right moment, provide adequate info, and stay out of the way of editing.

### 15.1. Trigger Timing

Popups normally appear after the pointer pauses over an informative region. Appearing immediately on mouse motion causes flicker and obscures code.

### 15.2. Popup Placement

Editors place popups near the cursor while keeping them inside the viewport. If a popup covers critical lines, users can move the cursor away or pin info into another panel.

### 15.3. Size and Scrolling

Prioritize core information. For longer documentation, cap popup height with internal scrolling or offer an action to open full documentation.

### 15.4. Not Blocking Primary Actions

Hover should not pop up while the user is selecting text, dragging, actively typing, or performing actions where a tooltip interferes. Clients should check pointer and interaction state.

### 15.5. Interacting with the Popup

Some editors let users move the pointer into the popup to select and copy text or click links. Keep the popup stable briefly so it does not vanish the instant the pointer leaves the underlying token.

## 16. Accessibility

Mouse-driven hover is insufficient for all users. A good assistance feature must be accessible via keyboard and assistive technology.

Key principles:

- Provide a command or shortcut to show hover info at the caret.
- Allow the popup to receive focus when users need to interact.
- Support closing with Escape or an equivalent action.
- Ensure clear reading order for screen readers.
- Do not use color alone to distinguish errors, warnings, or deprecations.
- Give links descriptive labels rather than cryptic icons.
- Avoid dismissing content too quickly when focus moves.

### 16.1. Keyboard-Triggered Hover

Editors can provide a “Show Hover” or “Show Documentation” command to open information at the current caret without a mouse.

### 16.2. Screen Readers

Hover content should use sensible headings, lists, and code formatting. When the popup opens, the editor should announce it appropriately without dumping unrelated surrounding noise.

### 16.3. Touch Devices

Touch screens lack continuous mouse hover. Provide tap-on-symbol, long-press, or context-menu actions to open the same information.

## 17. Security When Rendering Hover

Hover content may come from source comments, package documentation, or text authored by others. Treat all hover content as untrusted data.

### 17.1. Markdown and HTML

If Markdown or HTML is permitted, the renderer must enforce safe sanitization policies. Never execute embedded scripts or allow content to access the editor environment.

### 17.2. External Links

Links inside documentation must follow editor security policies. Users should know when a link opens an external page.

### 17.3. Never Execute Code to Generate Hover

Hover must never automatically run DSL code, macros, or arbitrary scripts just to produce descriptions. Extract info statically from the AST, semantic metadata, or safely processed documentation.

### 17.4. Secrets in Data

Do not display passwords, tokens, or sensitive literals in hover merely because they appear as constant values. If hover shows constant values, redact fields marked as secret.

### 17.5. Dependency Documentation

Package docs can contain malicious payloads or unsafe links. Sanitize rendered content and restrict interactive capabilities.

## 18. Configuring Hover in DSL Tooling

A DSL tool may expose settings controlling what hover displays:

```text
editor {
    hover {
        showType = true
        showDocumentation = true
        showDefaultValue = true
        showDeprecatedNotice = true
        maxDocumentationLines = 20
    }
}
```

This is an illustrative configuration. Some options belong to the editor client and others to the language server; do not assume DSL source controls all of them.

### 18.1. Workspace Options

A workspace may tune detail levels or disable specific providers if docs are verbose or security policies require restriction.

### 18.2. User Options

Users can customize dwell delay, popup dimensions, or shortcuts per editor. These preferences normally do not belong in DSL source files.

### 18.3. Locale

Documentation may exist in multiple languages. The hover provider can select text matching the user's locale when packages ship translations, while keeping symbol names and technical signatures intact.

## 19. Interaction with Other Editor Features

Hover is part of a language tooling ecosystem and regularly shares data with other features.

| Feature | Relationship with Hover |
|---|---|
| Completion | Can share symbol/type metadata to document suggested items |
| Go to definition | Shares symbol identity, but jumps to declaration rather than showing a popup |
| Find references | Shares symbol index to locate all usage sites |
| Signature help | Shows parameters while typing a call; hover shows the full signature |
| Diagnostics | Hover can explain errors at a location, though diagnostics have their own lifecycle |
| Rename | Uses symbol identity, not display strings from hover |
| Code actions | Can offer fixes referenced in hover text |
| Semantic highlighting | Can share semantic classification to determine symbol kind |

### 19.1. Sharing a Semantic Model

If each feature resolves names independently, results can contradict each other: hover reports one type, completion suggests another, and go to definition opens the wrong declaration. Sharing one semantic model keeps features consistent.

### 19.2. Hover and Signature Help

Signature help usually triggers when typing parentheses or commas inside a call, focusing on the active parameter. Hover supplies full signature and docs when pointing at the function name.

### 19.3. Hover and Go to Definition

Hover can display a qualified name or declaration location, while navigation remains the job of go to definition. Do not make hovering the only way to reach definitions.

## 20. Example Hover Provider Implementation

A provider can follow these conceptual steps:

```text
provideHover(document, position):
    snapshot = workspace.currentSnapshot(document)
    node = snapshot.syntax.findNodeAt(position)

    if node is none:
        return null

    symbol = snapshot.semantics.resolve(node)

    if symbol exists:
        signature = snapshot.types.signatureOf(symbol)
        docs = documentationStore.lookup(symbol.id)
        details = metadataProvider.details(symbol)
        return renderHover(signature, docs, details)

    typeInfo = snapshot.types.typeOf(node)
    if typeInfo exists:
        return renderExpressionHover(typeInfo)

    return keywordOrLiteralHover(node)
```

This is pseudocode, not an API for a specific library. A real implementation must handle document versions, cancellation, ranges, error recovery, and client capabilities.

### 20.1. Avoiding Recomputing Semantic Analysis

`workspace.currentSnapshot` represents results updated from recent edits. If the snapshot is not ready, the service can wait briefly, return partial results, or return no hover depending on policy.

### 20.2. Returning Appropriate Ranges

If hover targets an identifier, the range can span that identifier. If it targets an expression, the range can cover that expression.

### 20.3. Handling Multiple Providers

An orchestrator can invoke symbol, type, and keyword providers in order. When one returns high-confidence content, prioritize it, or merge non-overlapping sections cleanly.

## 21. Hover Example in a Declarative DSL

Suppose the DSL is:

```text
/// Deployment configuration for a service.
service "catalog" {
    replicas = 3
    region = "asia-southeast1"
    image = "catalog:v2"
}
```

Schema metadata:

```text
property replicas: Integer {
    description = "Number of service instances."
    default = 1
    minimum = 1
    maximum = 20
}

property region: String {
    description = "Deployment region."
    allowedValues = ["asia-southeast1", "us-central1"]
}
```

Hovering `replicas` might show:

```text
replicas: Integer

Number of service instances.

Default: 1
Range: 1..20
```

Hovering `region` might show:

```text
region: String

Deployment region.

Allowed values:
- asia-southeast1
- us-central1
```

If the current value were `europe-west1`, diagnostics can flag an unsupported value while hover supplements the list of valid values.

## 22. Hover Example in a DSL with Functions and Types

Suppose a library provides:

```text
/// Calculates total price of line items.
/// Excludes shipping fees.
function subtotal(items: List<LineItem>): Money
```

In code:

```text
let total = subtotal(order.items)
```

Hovering `subtotal` might display:

```text
subtotal(items: List<LineItem>): Money

Calculates total price of line items.
Excludes shipping fees.

Parameter:
- items: List of line items.

Returns:
- Money: Total value of goods.
```

Hovering `total` can show the inferred type `Money`, while hovering `order.items` can show `List<LineItem>`.

## 23. Testing Hover

Hover must be tested for both returned content and interactive behavior.

### 23.1. Position Tests

Place the cursor at:

- The middle of a symbol name.
- First and last characters of an identifier.
- Function names, parameters, and types.
- Literals and keywords.
- Comments, strings, and whitespace.
- Out-of-bounds positions or end of line.

Verify the provider locates the right node or returns no result when appropriate.

### 23.2. Name Resolution Tests

Create two symbols sharing a name in separate namespaces and confirm hover displays the right symbol per imports and scope.

### 23.3. Type Information Tests

Test variables, expressions, generics, overloads, nullable types, and literals. Specifically test states where type inference is incomplete.

### 23.4. Documentation Tests

Verify doc comments, package docs, default values, and deprecation metadata merge according to rules. Test missing documentation cases.

### 23.5. Formatted Content Tests

Test Markdown, code blocks, links, special characters, and long text. Verify the client renders cleanly without executing unsafe HTML or scripts.

### 23.6. Update and Cache Tests

After changing a type or documentation, hover must reflect the new document version. Stale cache entries or mismatched dependency versions must never be served.

### 23.7. Performance Tests

Measure response latency for local symbols, dependency symbols, and large workspaces. Test cancellation when the pointer moves continuously.

### 23.8. Accessibility Tests

Verify keyboard-triggered hover, focus handling, Escape dismissal, screen readers, and behavior on non-mouse devices.

## 24. Common Mistakes

**Matching only the word near the cursor.** Identical names in different namespaces can be distinct symbols. Hover should use semantic resolution whenever possible.

**Showing declared types instead of instantiated types.** For generics, overloads, or inference, use the semantic result at the specific call or usage site.

**Re-running the whole compiler per hover.** Causes severe latency. Reuse cached ASTs, symbol indexes, and semantic snapshots.

**Returning overly verbose content.** Hover should provide brief inline help, with links for full documentation.

**Ignoring document versions.** Stale results can appear after the user has edited the code.

**Caching only by symbol name.** Two same-named symbols can differ in type and documentation. Key caches by symbol identity and snapshot.

**Using hover instead of diagnostics.** Critical errors need proper diagnostics so users see them without hovering.

**Neglecting keyboard and screen-reader support.** Users without mice will struggle to access information.

**Rendering documentation unsafely.** Text from source or dependencies must never execute arbitrary scripts.

**Exposing sensitive values.** Hovering secret literals can inadvertently leak tokens or passwords.

**Ignoring multi-file workspaces.** Symbols from other modules must resolve and fetch docs for the right dependency version.

## 25. Key Takeaways

- Hover displays contextual information when the user points at a location in the editor.
- Content typically covers symbol, type, signature, documentation, metadata, and notices.
- Quality hover relies on the AST, symbol resolution, and type info rather than raw text matching.
- LSP provides `textDocument/hover` for editors and language servers to exchange hover info.
- Content can use Markdown or plaintext; ranges highlight the relevant text span.
- Documentation can originate from source comments, schema metadata, or package docs.
- Hover differs from completion, go to definition, signature help, and diagnostics even when sharing a semantic model.
- Performance depends on semantic snapshots, cancellation, content bounds, and invalidated caches.
- Multi-file hover requires a symbol index and accurate dependency versioning.
- The feature must support keyboards, screen readers, and touch devices.
- Hover payloads must be sanitized and never reveal secrets.

## 26. Self-Check Questions

1. What is hover display and how does it help DSL users?
2. How does hover differ from completion, go to definition, and diagnostics?
3. Why must hovering two same-named symbols in different namespaces yield different results?
4. What steps make up the `textDocument/hover` flow in LSP?
5. What kinds of information can appear when hovering variables, functions, properties, and literals?
6. Why should hover use semantic analysis results instead of raw token text lookup?
7. From what sources can documentation be gathered and how should it be merged?
8. Why does hover need document version tracking and cancellation?
9. What components belong in a hover cache key and when must invalidation occur?
10. When the parser is incomplete, how can a language service still provide partial hover?
11. Which principles make hover accessible via keyboard and screen readers?
12. Why must Markdown or dependency documentation be handled safely?
13. How does hover resolve the right symbol in multi-file, multi-module workspaces?
14. Describe a hover provider output for property `replicas` including type, description, default, and value bounds.
