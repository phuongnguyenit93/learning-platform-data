# Preserving Provenance to Trace Errors Across Multiple Sub-Specifications

In declarative programming, a specification can be composed from many smaller specifications: imported schemas, inherited rules, expanded macros, combined policies, DSL-generated queries, or configurations lowered into child resources. The executor usually does not run the original authored text directly. It parses, normalizes, expands, and transforms the specification into an intermediate representation or multiple child specifications before checking and executing them.

When a child specification raises an error, the error location in the transformed representation may no longer correspond directly to a line in the file the user wrote. If the composition process loses node provenance, messages degrade to things like "invalid constraint at generated-spec-17" or "unsupported operator at step 4". Users do not know which file, rule, or macro to fix.

To make errors diagnosable, each part of the composed specification must preserve **source provenance**: which document it came from, at which location, through which transformations, and linked to which parent specifications. When the executor reports an error on a child node, the system uses that information to map the error back to the authoring source while retaining enough context to explain the composition chain.

## 1. The Problem: Errors Occur in Child Specifications, Users Fix Parent Specifications

Suppose a user writes a top-level policy:

```yaml
policy: order-access
imports:
  - common/tenant-scope.yml
  - common/role-check.yml
rules:
  - use: owner-can-update
    with:
      resource: order
  - use: finance-approval
    with:
      amount-limit: 50000000
```

The compiler may expand this policy into child rules, attach tenant conditions, check roles, and produce executable expressions. A child rule might fail because variable `resource.ownerId` does not exist in `order`'s schema, or because the type of `amount-limit` is incompatible.

A message that merely reports an error in the expanded rule is not enough. The user needs to know:

- Which child rule produced the error?
- Did that rule come from an imported file, a macro, a template, or a declaration line in the parent policy?
- Which argument to `use` produced the invalid value?
- Did multiple sources contribute to the failing node?
- Did the error arise during parsing, type-checking, planning, or runtime?

Preserving provenance throughout composition answers these questions. This is part of the tooling contract: transforming specifications must never destroy error explainability for specification authors.

## 2. Source Provenance Differs from Data Lineage and Distributed Tracing

Three related concepts answer different questions:

| Concept | Question | Example |
|---|---|---|
| Source provenance | Where was this node or rule authored, and via which transformations was it created? | `policy.yml`, line 12, macro call `owner-can-update` |
| Data lineage | From which data sources was this data value or result computed? | Column `net_revenue` computed from `orders.amount` minus `refunds.amount` |
| Distributed tracing | Which services/spans did this request or execution pass through? | `request-123` traversed API, policy engine, and database |

Source provenance is tied to the authoring structure and origins of specifications. Data lineage tracks data sources and data transformations. Distributed tracing tracks a runtime execution across runtime components.

A runtime error may require all three: a trace ID to locate the request, data lineage to see which records participated, and source provenance to pinpoint which rule or expression generated the failing query.

## 3. Origin Model: Minimal Information to Retain

A node in a post-composition specification should be able to reference one or more origins. An origin can contain:

| Field | Meaning |
|---|---|
| `sourceId` | Stable identifier of the source document |
| `sourceUri` | Logical URI or path to open the document |
| `revision` | Commit, version, or content digest of the document |
| `range` | Start/end location in the source |
| `path` | JSON Pointer, YAML path, or DSL node path |
| `nodeId` | Stable authoring node ID if available |
| `relation` | Source role: direct, import, macro call, inherited, generated |
| `transformId` | Transformation that produced the current node |
| `parentOrigins` | Chain of parent origins or references to parent origins |

Not every system needs every field. However, keeping only a line number is usually insufficient: files can be renamed, contents can be edited, multiple nodes can sit on the same line, and a child node can be constructed from multiple sources.

Illustrative structure:

```json
{
  "sourceId": "policy:order-access",
  "sourceUri": "workspace://policies/order-access.yml",
  "revision": "sha256:7a1...",
  "range": {
    "start": {"line": 8, "column": 5},
    "end": {"line": 11, "column": 31}
  },
  "path": "/rules/0",
  "relation": "macro-call",
  "transformId": "expand-rule-template"
}
```

This is an illustrative format, not a universal standard. What matters is that the origin is stable enough for diagnostics to reopen the right revision and the right source region.

## 4. Source Ranges and Position Conventions

Position information needs clear conventions. Different tools count columns in UTF-8 bytes, Unicode code points, UTF-16 code units, or grapheme clusters. If the parser counts bytes while the editor interprets UTF-16 columns, Vietnamese diacritics or non-ASCII characters can shift locations.

A source range should specify:

- Whether lines are 0-based or 1-based.
- Whether columns are 0-based or 1-based.
- Whether column units are bytes, code points, or UTF-16 code units.
- Whether the range is half-open `[start, end)` or inclusive of the end position.
- Whether offsets are computed over raw file bytes or decoded strings.
- Rules for handling CRLF and LF.

A good internal convention is storing byte offsets over immutable source content, then converting to editor conventions when displaying. If storing line/column directly, explicitly document encoding and column units.

### 4.1. Use Source Snapshots or Content Digests

Line 20 is meaningful only for a specific document version. If the user edits or formats the file, that line may point to different content. Attaching `revision` or a content digest identifies which snapshot the error was detected on.

When the UI opens a file that changed since the error occurred, it can warn that the diagnostic belongs to an older revision or use a stable node ID to locate the corresponding position in the new revision if a reliable mapping exists.

## 5. Composition Graph: Preserving Parent-Child Relationships

Composition is not mere text concatenation. It creates a relationship graph among documents, source nodes, transformations, and child nodes.

Example:

```mermaid
flowchart TD
    A[order-access.yml] -->|imports| B[tenant-scope.yml]
    A -->|imports| C[role-check.yml]
    A -->|calls macro| D[owner-can-update]
    D -->|expands to| E[generated owner predicate]
    B --> F[composed policy AST]
    C --> F
    E --> F
    F --> G[execution plan]
    G --> H[runtime diagnostic]
```

Each edge should represent a meaningful relationship, such as `imports`, `extends`, `references`, `expands`, `overrides`, `generates`, or `lowers-to`. When an error occurs at H, the system walks back through the graph to find the source nodes and composition steps that produced it.

### 5.1. DAGs and Cycles

Many systems require import or inheritance graphs to be DAGs to ensure a clear processing order. If a cycle exists, the compiler must report the error right at the cycle-forming edges rather than merely reporting "recursion detected" on the last node.

Some languages allow controlled recursion. In those cases, distinguish semantically valid recursion from unsupported import cycles. The origin graph still needs to retain edges to explain dependency chains.

### 5.2. Keep Edges, Not Just Leaf Origins

If you attach only the immediate source file to a child node, you may know the node came from a macro without knowing which policy called that macro. Preserve both the direct origin and the parent-child relationship chain, or a reference able to trace back through the composition graph.

## 6. Propagating Origins Across Transformations

Every pass—parse, normalize, inline, macro expansion, desugar, optimize, or lower—must specify how origins transfer to new nodes.

A practical rule of thumb:

- Node preserved unchanged from source: retain original origin and range.
- Node reshaped from a single direct source: point to that source range and record the transform.
- Node constructed from multiple nodes: retain the set of contributing origins.
- Synthetic node generated by the compiler: mark as `generated` and retain origins of the input nodes that caused its creation.
- Eliminated node: need not carry an origin into the final AST, though diagnostics from the elimination pass may still need its origin before removal.

For example, an expression:

```text
price * quantity + tax
```

may be normalized into:

```text
add(multiply(price, quantity), tax)
```

The `multiply` and `add` nodes do not appear in that exact form in the original text. They should point to the ranges of the corresponding expressions or tokens that produced them.

### 6.1. OriginSet Instead of a Single Source Location

A node produced from multiple sources needs an origin set:

```text
ComposedNode {
  semanticNode: ...
  origins: [
    Origin(source = "base-policy.yml", path = "/rules/2"),
    Origin(source = "tenant-policy.yml", path = "/overrides/0"),
    Origin(source = "role-macro.yml", path = "/predicate")
  ]
}
```

Picking just one origin can point to only one side of a conflict and hide the other source. `OriginSet` lets diagnostics present a primary location alongside related locations.

### 6.2. Do Not Collapse Origins Too Early

During optimization, multiple nodes may be fused into one expression. If mappings are discarded before every pass capable of emitting diagnostics finishes, errors in later passes cannot be traced back to source. Only compact or discard origins once mapping is no longer needed, or maintain a side table with a sufficient lifetime.

## 7. Source Maps for Transformed Specifications

A source map is a lookup table mapping positions in a generated/transformed representation back to positions in original sources. This concept is familiar from compilers, transpilers, minifiers, and JavaScript source maps, yet applies to any DSL.

A simple mapping entry might contain:

```text
GeneratedRange: [120, 148)
OriginalSource: policies/order-access.yml
OriginalRange: [245, 273)
Transform: expand-owner-rule
```

If the executor reports an error at offset 132 in the generated expression, the source map identifies the original source span `[245, 273)`.

### 7.1. One-to-One, One-to-Many, and Many-to-One Mappings

- **One-to-one:** a node is copied or converted directly.
- **One-to-many:** a macro call generates multiple child nodes; all can point to the call site range along with the position in the macro definition.
- **Many-to-one:** a node is composed from multiple sources; the mapping must retain multiple origins.
- **No direct source:** the compiler synthesizes an auxiliary node; diagnostics should point to the nearest cause or explain that the node was auto-generated.

Not every mapping is a contiguous span. Token-level or node-level mappings may be needed rather than a single range for an entire expression.

### 7.2. Source Maps Must Be Updated After Each Transform

If a transform alters structure or reorders nodes, old generated offsets become stale. Each pass must produce updated mappings or preserve stable node IDs across passes. Never use pre-optimization AST offsets to index into post-optimization text without a corresponding translation.

## 8. Imports, Includes, and Cross-Document References

A specification can reference external documents:

```yaml
schema:
  $ref: "./common/order.schema.yml#/definitions/Order"
```

When an error occurs inside the referenced definition, diagnostics should point to `order.schema.yml` and JSON Pointer `/definitions/Order`, while also recording the reference site in the parent document.

### 8.1. Preserve Both Definition Site and Reference Site

A good diagnostic might look like:

```text
Type mismatch in referenced definition
  definition: common/order.schema.yml#/definitions/Order/amount
  referenced from: api/create-order.yml#/requestBody/schema
  expected: Decimal
  actual: String
```

The definition location helps fix the underlying content. The reference location explains why that definition participates in the current specification.

### 8.2. URI Resolution and Revisions

Relative references must resolve against the base URI of the document containing the reference, not against an arbitrary process working directory. If references can be fetched over the network, pin versions or digests so the same specification does not silently resolve to different content in a later build.

### 8.3. Cycles and Broken References

If A imports B, B imports C, and C cycles back to A, the compiler should report the cycle with the reference chain and each edge's location. If a file is missing or a digest mismatches, diagnostics must identify the failing reference and the base URI used for resolution.

## 9. Macro Expansion and Template Instantiation

Macros allow reusing template specifications. When expanding a macro, a child node can originate from two places:

1. The macro call site in the parent document.
2. The macro definition in the library.

Example:

```text
rule owner-can-update(resource) {
  subject.id == resource.ownerId
}

policy order-access {
  allow owner-can-update(order)
}
```

If `order` lacks an `ownerId` field, the error can be reported at `order` in the call site, at `resource.ownerId` in the macro definition, or both. Authors need to know whether the bug comes from the passed argument or from a macro incompatible with the resource type.

### 9.1. Expansion Stack

When macros nest, maintain an expansion stack:

```text
policy order-access
  -> macro owner-can-update(order)
      -> macro require-owner(resource)
          -> expression resource.ownerId
```

Diagnostics can highlight the deepest error site alongside the enclosing macro call frames, similar to a stack trace at the specification level.

### 9.2. Macro Arguments Also Have Origins

Argument values substituted into a template must retain the origin of the call site where they were passed. If a macro uses `amountLimit` and its value comes from `finance-policy.yml`, the error should not point solely to the generic template.

## 10. Merges, Overrides, and Multi-Source Conflicts

Composition often involves merge or override rules. For example, a base policy sets a 5-second timeout, and an environment policy overrides it to 2 seconds. When the final value is invalid, the system needs to know which value won and which source supplied it.

A merged field can retain:

```text
effectiveValue: 2s
selectedOrigin: production-policy.yml#/timeout
overriddenOrigins:
  - base-policy.yml#/timeout
mergeRule: last-wins-by-priority
```

### 10.1. Last-Wins Should Not Erase Source History

A last-wins rule produces a single final value, yet diagnostics may still need to show overridden values. If a user asks why timeout is 2 seconds, they need to see which source overrode the 5-second default.

### 10.2. Conflicts Must Show Both Sides

If two specifications declare a field where overrides are forbidden, errors should cite both locations:

```text
Conflicting definition for retry.maxAttempts
  first defined at: base.yml#/retry/maxAttempts
  conflicting definition at: service.yml#/retry/maxAttempts
  merge policy: duplicate values are forbidden
```

Reporting only the second location forces the user to hunt for the first declaration; reporting only the first hides where the conflict was introduced. Both involved origins are the bare minimum.

## 11. Generated Child Specifications and Provenance of Synthetic Nodes

A compiler may lower one parent specification into multiple child specifications for different executors. For example, a composite policy can split into:

- Tenant check predicate.
- Role check predicate.
- Ownership check predicate.
- Order status constraint.
- Execution query or plan.

Child files or nodes may not exist in the source repository. If a diagnostic only says `generated/child-3.yml:18`, the user has no such file to open.

### 11.1. Attach Origins at Generation Time

Generators should inherit origins from parent nodes and attach them to every created child node. Never try to reconstruct sources after generating output by string matching or searching for similar text; that easily breaks when identical content exists or formatting changes.

### 11.2. Generated Nodes Can Have Multiple Causes

A child node may be generated from:

- Compiler default settings.
- A macro call.
- An imported rule.
- An override.
- An executor option.

If the node fails, diagnostics should cite the closest authoring source and why the node was generated. Nodes emitted by compiler defaults can point to configuration documentation or default descriptions rather than pretending they live in a user file.

### 11.3. Separate Generated Artifacts from Provenance Metadata

Origin metadata can be stored in a sidecar file, embedded annotations, or an in-memory table. The choice depends on whether outputs cross process boundaries, caches, or remote executors. When artifacts are cached, matching provenance metadata must also be versioned and stored with the artifact or deterministically regenerated.

## 12. Diagnostics Should Retain Both Child Location and Source Location

A good diagnostic is not just a plain message string. It should be a structured object renderable in IDEs, CLIs, APIs, or logs.

Example:

```json
{
  "code": "TYPE_MISMATCH",
  "message": "Expected Decimal but found String",
  "severity": "error",
  "primary": {
    "sourceUri": "workspace://policies/order-access.yml",
    "path": "/rules/1/with/amount-limit",
    "range": {"start": {"line": 14, "column": 22}}
  },
  "related": [
    {
      "label": "Expanded by this rule template",
      "sourceUri": "workspace://templates/finance-approval.yml",
      "path": "/parameters/amount-limit"
    }
  ],
  "generatedNode": "child-spec:rule-82/condition-4",
  "transformStack": ["resolve-import", "instantiate-template", "type-check"]
}
```

A diagnostic should include:

- Stable error code for machine handling.
- Human-readable message.
- Severity level.
- Primary location.
- Related locations with labels explaining the relationship.
- Generated node or execution node, when helpful.
- Transform/import/expansion stack.
- Expected/actual values when errors involve types or capabilities.

### 12.1. Choosing the Primary Location

The primary location should be where the user can most directly fix the cause. For macro argument errors, that may be the macro call site; for template errors, the template definition; for merge conflicts, the overriding site with the original site attached.

There is no single rule for all errors. What matters is that `related` locations preserve all remaining origins and the message explains how they relate.

### 12.2. Distinguish Source Errors from Executor Runtime Errors

A runtime error such as a timeout or connection failure can occur while executing a node generated from a source range. Diagnostics should record both the source location and runtime context, without falsely blaming specification authors for infrastructure outages.

## 13. Tracing Errors Across Multiple Compiler/Executor Stages

A specification can pass through many stages:

```mermaid
flowchart TD
    A[Source documents] --> B[Parse]
    B --> C[Resolve imports]
    C --> D[Compose and merge]
    D --> E[Expand macros]
    E --> F[Type and semantic check]
    F --> G[Lower to child specs]
    G --> H[Plan]
    H --> I[Execute]
    I --> J[Runtime diagnostic]
    J --> K[Map through provenance chain]
    K --> L[Original source location + related origins]
```

Each stage can emit diagnostics. Parsers usually have direct ranges; resolvers have URIs and reference edges; composers have multiple origins; macro expanders have expansion stacks; planners have node mappings; runtimes need correlation IDs and mappings from execution nodes back to plan nodes.

If any stage replaces a node without updating provenance, the trace chain breaks precisely where it is needed most.

## 14. Tracing Runtime Errors in Distributed Systems

A child specification may be dispatched to another worker or service for execution. When an error returns, the response needs enough identifiers for the caller to look up provenance:

- `specificationId` and revision.
- `childSpecId` or execution node ID.
- `planId` or operation ID.
- `diagnosticCode` and structured details.
- `traceId`/`spanId` when linking to distributed traces.

You do not necessarily need to transmit full source text inside runtime messages. Send source ID, revision, and node ID, then look up metadata in a controlled registry. This shrinks payloads and avoids leaking sensitive specification content.

### 14.1. Revisions Must Match the Running Artifact

If a child spec was built from revision A while the registry has moved to revision B, looking up lines in B can point to the wrong content. Artifacts, provenance maps, and revisions must be bound together via content digests or build IDs.

### 14.2. Retries and Duplicate Diagnostics

An execution may retry multiple times and emit the same error. Attach operation ID, attempt number, and execution node ID to distinguish repeated errors of one run from independent runs.

## 15. Carrying Provenance Through Caches and Build Artifacts

If the compiler caches composition results, provenance maps must be treated as part of the relevant output. A cache hit restoring only the child spec without its source mapping produces untraceable errors.

Cache keys should reflect:

- Contents and revisions of all source documents.
- Grammar and semantic rule versions.
- Macro/template and extension versions.
- Composition and transform configuration.
- Compiler version if it affects node mapping.

Build artifacts can form a pair:

```text
compiled-child-spec.bin
compiled-child-spec.provenance.json
```

Both files must share the same revision/cache key. Never pair a new artifact with an old source map or vice versa.

## 16. Stable Node IDs and Tracing Across Edits

Line/column numbers shift when users insert lines or format documents. Stable node IDs help preserve links across revisions if the system has a way to identify corresponding nodes.

A node ID can be derived from:

- IDs assigned by authoring tools.
- IDs explicitly declared in the DSL.
- Structural IDs based on parent paths.
- Fingerprints from content and context.

No strategy is perfect. Line-based IDs change when lines are inserted; content-based IDs change on formatting or renaming; structural-position IDs change on reordering. Define clearly what kinds of edits "stable" survives.

When an ID cannot be preserved, diagnostics must remain anchored to the old revision and display that corresponding snapshot. Never silently attach an old error to a new node merely because it shares a line number or name.

## 17. Multiple Contributing Sources: Conflicts and Ambiguity

A composed expression may originate from multiple policies or schemas. When ambiguity arises, diagnostics need to explain the set of involved sources.

For example, two schemas both define `Customer.status` with different enums. A compiler might:

- Report a conflict citing both definitions.
- Apply a declared merge rule.
- Select one definition by precedence and record the overridden definition.

Never select arbitrarily based on filesystem order or directory scan order. If precedence is part of semantics, declare it and record it in provenance.

### 17.1. Direct vs. Indirect Origins

Diagnostics can classify origins:

- Primary origin: the node directly declaring the offending value.
- Contributing origin: another node participating in the result.
- Overridden origin: a source that was overridden.
- Transform origin: the rule or macro that generated the node.
- Generated origin: compiler-generated default.

Classification keeps the UI from displaying a long, uninformative list of files.

## 18. Performance and Size of Provenance Metadata

Retaining full provenance increases memory usage and artifact size. You can optimize without sacrificing traceability:

- Use a source table so each document is stored once.
- Use integer indices to reference origins instead of copying URIs/ranges onto every node.
- Intern repeated strings and transform IDs.
- Coalesce contiguous ranges when proven to come from the same origin.
- Use side tables or out-of-band source maps when continuous AST access is unnecessary.
- Record mapping granularity appropriate to diagnostic needs.
- Store revisions/digests rather than embedding full source text.
- Lazy-load source content only when a user opens a diagnostic.

Do not strip provenance just to save a few bytes if runtime needs it to explain errors. Set retention policies aligned with artifact lifecycles: source maps must live at least as long as the artifact can run or be investigated.

## 19. Security and Access Control When Displaying Sources

Provenance can contain internal paths, tenant names, policy names, or locations inside confidential configs. Diagnostics must respect source read permissions.

Guidelines:

- Do not return absolute filesystem paths to unauthorized callers.
- Use controlled logical URIs or source IDs.
- Check authorization before opening source ranges.
- Redact secrets and sensitive values from error messages.
- Avoid sending full source text in events or logs unnecessarily.
- Restrict access to provenance registries and audit reads of sensitive data.

A user might be allowed to know which policy denied a request without being permitted to read internal rule contents. The system can show authorized policy codes and logical locations while hiding source text.

## 20. Testing Source Provenance

Provenance must be tested as part of compiler output, not just by asserting on error message strings.

Maintain a shared **provenance conformance suite** across compiler backends or executor adapters. Each implementation receives the same composition fixture and must emit diagnostics with contract-equivalent source ID, revision, primary range, and related origins. This suite catches a new backend accidentally dropping mappings that existing backends preserve.

Test groups should cover:

1. **Parse mapping:** tokens and AST nodes point to exact source lines/columns.
2. **Import mapping:** errors in referenced documents point to both the definition file and the reference site.
3. **Macro mapping:** errors in expanded nodes preserve both macro definition and call site.
4. **Merge mapping:** conflicts show two or more origins.
5. **Transform mapping:** after normalize/lower/optimize, nodes remain traceable.
6. **Generated nodes:** errors in compiler-generated nodes identify corresponding authoring causes or defaults.
7. **Revision mapping:** stale diagnostics open the exact compiled snapshot.
8. **Unicode/range:** positions are accurate with Vietnamese text, emoji, CRLF, and UTF-8.
9. **Cache round-trip:** cache hits restore both the child artifact and the provenance map.
10. **Distributed runtime:** worker errors return exact spec ID, revision, and node ID.
11. **Security:** unauthorized callers cannot read sensitive sources.
12. **Property-based:** generate diverse transform chains and verify every node has an origin or explicit `generated` tag.

### 20.1. Golden Diagnostics

Store fixtures containing source documents, composition graphs, expected errors, and structured diagnostics. Compare codes, primary ranges, related locations, and transform stacks. Avoid comparing exact message prose verbatim since wording may be improved or localized.

### 20.2. Ensuring No Origins Are Lost

A useful invariant for compiler pipelines:

```text
For every executable node:
  origins is not empty
  OR generatedReason is present
```

This invariant does not apply blindly to every internal helper node, yet helps catch executable nodes lacking explanatory origins. For synthetic nodes, `generatedReason` should point to the transform or input nodes that created them.

## 21. Example of Tracing an Error Across Multiple Sub-Specifications

Suppose:

- `service-policy.yml` invokes macro `require-owner(order)`.
- `common/ownership.rule` defines the macro.
- The macro expands to `order.ownerId == subject.id`.
- The type checker finds that `ownerId` does not exist on schema `Order`.

A good diagnostic could be:

```text
TYPE_UNKNOWN_FIELD: Field 'ownerId' does not exist on type Order

Primary location:
  service-policy.yml:12:28
  argument 'order' passed to require-owner(order)

Related location:
  common/ownership.rule:4:20
  macro accesses resource.ownerId here

Schema origin:
  schemas/order.yml#/properties

Expansion path:
  service-policy.yml
    -> require-owner(order)
    -> ownership.rule:4
    -> generated predicate #child-18

Revision:
  service-policy: sha256:...
  ownership.rule: sha256:...
  order schema: sha256:...
```

The message reveals that the error occurred inside a macro, which policy passed the argument, and which schema defines type `Order`. The author can decide whether to fix the field name in the macro, update the schema, or pass a different resource type.

## 22. Checklist for Preserving Provenance During Composition

1. Does each source document have a stable ID, URI, and revision?
2. Does the parser record ranges with explicit byte/column conventions?
3. Do AST nodes retain direct origins or stable node IDs?
4. Do imports/references preserve both definition sites and call/reference sites?
5. Does macro expansion retain the expansion stack and argument origins?
6. Do merges/overrides record the selected origin and overridden origins?
7. Do nodes built from multiple sources carry an `OriginSet` rather than an arbitrary single location?
8. Does every transform propagate or update the source map?
9. Do generated nodes record a generated reason and contributing origins?
10. Are source maps bound to the exact compiler version, artifact, and revision?
11. Can runtime diagnostics map execution nodes back to plan nodes and source nodes?
12. Do caches save and restore provenance metadata alongside artifacts?
13. Do distributed workers return spec revision, child node ID, and diagnostic code?
14. Do diagnostics clearly report primary location, related locations, and transform stack?
15. Are Unicode, line/column, and range conventions tested?
16. Is provenance protected by source read permissions and secret redaction policies?
17. Are there golden, property-based, cache, and runtime tests to catch lost origins?

When a specification is composed from multiple sources, errors in child nodes must trace back to where the author declared the cause. Source IDs and revisions identify the exact snapshot; ranges and paths pinpoint positions; composition graphs preserve import, macro, merge, and transform relationships; source maps connect transformed nodes back to source nodes; structured diagnostics present the primary site alongside related origins. Preserving provenance throughout the pipeline lets executors optimize and emit child specifications while retaining full explainability and debuggability at the original specification level.
