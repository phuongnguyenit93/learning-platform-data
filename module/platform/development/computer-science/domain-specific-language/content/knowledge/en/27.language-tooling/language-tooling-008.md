# Documentation Generation

## 1. What is Documentation Generation?

Documentation generation is the automated process of producing documentation from source code, program structures, schemas, metadata, or semantic models. In a Domain-Specific Language (DSL) ecosystem, documentation generation turns language declarations and rules into human-readable guides, references, and descriptions for developers, operators, or domain experts.

For example, consider a DSL defining:

~~~text
namespace sales;

type Order {
    id: OrderId
    total: Money
    status: OrderStatus
}

rule high-value-order {
    description: "Require manual review for high-value orders."
    when order.total > money(10000000, VND)
    then requireManualReview(order.id)
}
~~~

A documentation generator can produce:

- A reference page for type `Order` listing fields, types, and descriptions.
- A page explaining `high-value-order`, its trigger condition, and its action.
- A catalog of functions available in the DSL.
- Relationship diagrams linking types, rules, and modules.
- Source code examples linked to their declaration locations.

Generated docs can be emitted as Markdown, HTML, JSON reference data, or formats matching the project's documentation stack. Crucially, the content is derived from structured sources, reducing duplication of facts already expressed in the DSL.

Documentation generation does not mean every word is machine-written. Strong systems combine human-authored prose with machine-extracted facts such as names, types, signatures, relationships, examples, and source positions.

## 2. Why Does a DSL Need Documentation Generation?

DSLs capture business rules, type declarations, functions, modules, and configurations shared across teams. As programs evolve, maintaining docs manually causes documentation to drift out of sync with actual behavior.

Documentation generation provides key benefits:

1. **Less duplication:** names, types, signatures, and structure are extracted straight from source or symbol indexes.
2. **Stays in sync:** declaration changes regenerate docs in the same build pipeline.
3. **Improved discoverability:** users can browse types, functions, rules, and modules structurally.
4. **Faster onboarding:** newcomers can inspect API references, examples, and DSL conventions.
5. **Operational clarity:** rule documentation explains configured conditions and actions.
6. **Traceability:** reference pages link back to exact source files and lines.
7. **Change visibility:** documentation diffs highlight public API or schema shifts during reviews.

For instance, if `calculateTax` changes its parameter from `Order` to `Invoice`, regenerated API docs immediately reveal the signature change in the pull request, alerting reviewers to downstream impact prior to release.

## 3. Types of Documentation That Can Be Generated

A DSL can produce several documentation artifacts:

| Documentation Type | Contents | Primary Audience |
|---|---|---|
| Language reference | Keywords, expressions, grammar, and semantics | DSL developers |
| API reference | Functions, types, parameters, return types, and errors | Integration developers |
| Schema reference | Records, fields, enums, constraints, and defaults | Developers and data engineers |
| Rule catalog | Rules, conditions, actions, owners, and descriptions | Analysts and operators |
| Module reference | Namespaces, imports, exports, and dependencies | Developers |
| Configuration reference | Config fields and valid values | Operators |
| Example gallery | Sample programs organized by use case | DSL learners |
| Architecture reference | Relationships among modules, types, and components | Maintainers |
| Change reference | Changes across APIs, schemas, and language versions | Upgraders |

Avoid cramming everything onto a single page when readers have distinct needs. Generate multiple linked pages from one shared document model.

## 4. Data Sources for a Documentation Generator

Documentation can draw from several sources, each contributing specific facts:

| Source | Extractable Information |
|---|---|
| DSL source | Declarations, comments, literals, and structure |
| AST/CST | Syntax trees, source locations, and node relationships |
| Symbol index | Names, kinds, signatures, visibility, and references |
| Type system | Types, constraints, overloads, and subtypes |
| Schema registry | Fields, enums, defaults, and validation rules |
| Runtime registry | Built-in functions, capabilities, and behaviors |
| Metadata | Owners, versions, categories, stability, and lifecycle |
| Example files | Sample programs and expected results |
| Build configuration | Modules, dependencies, and versions |

Establish one source of truth for each kind of fact. For example, function signatures should come from declarations or the symbol model, while business explanations come from documentation comments. If identical facts appear in multiple places, specify precedence rules for conflicts.

### 4.1. Source Comments vs. Documentation Comments

Ordinary comments serve readers viewing source files. Documentation comments attach to declarations and are extracted by the generator.

For example:

~~~text
/**
 * Calculates the tax for an order.
 *
 * The result uses the currency of the order.
 *
 * @param order Order to calculate.
 * @return Calculated tax amount.
 */
function calculateTax(order: Order): Money {
    ...
}
~~~

The generator associates this comment with the `calculateTax` symbol, extracting the summary, parameters, and return description when rendering API references.

### 4.2. Structured Metadata

Facts awkward to express in prose can be captured via annotations or metadata:

~~~text
@category "Order Processing"
@since "2.1"
@stability "stable"
@owner "Commerce Platform"
function calculateTax(order: Order): Money;
~~~

Metadata lets generators produce categorized indexes, version badges, stability tags, and ownership labels. Define a schema for annotations to prevent arbitrary, inconsistent values.

### 4.3. Runtime Registries

If a DSL calls host-registered built-in functions, part of the API lives outside DSL source files. The documentation generator can pull signatures and descriptions from the function registry or extension metadata.

Do not blindly list every function in the registry without checking whether it is exported to DSL users; runtimes often contain internal helpers not meant as public API.

## 5. Documentation Generation Pipeline

A typical documentation pipeline:

~~~mermaid
flowchart TD
    A["DSL source and metadata"] --> B["Lexer and parser"]
    B --> C["AST and symbol model"]
    D["Schema and runtime registry"] --> E["Documentation model"]
    C --> E
    F["Examples and project config"] --> E
    E --> G["Link and reference resolution"]
    G --> H["Templates / renderers"]
    H --> I["Markdown / HTML / JSON"]
    I --> J["Validation and build checks"]
~~~

Core steps:

1. **Collect inputs:** gather sources, modules, schemas, metadata, and examples.
2. **Parse:** parse DSL code into an AST or CST.
3. **Extract symbols:** gather declarations, types, signatures, visibility, and source spans.
4. **Enrich semantics:** resolve imports, types, references, and runtime functions.
5. **Build document model:** convert facts into an intermediate doc-centric structure.
6. **Resolve links:** wire links to types, functions, modules, and source positions.
7. **Render:** apply templates to emit Markdown, HTML, or structured data.
8. **Validate:** verify links, examples, metadata, and generated outputs.
9. **Package artifacts:** prepare output files for downstream consumption.

Decoupling the document model from renderers lets one data model output multiple formats without duplicating extraction logic.

## 6. Building the Document Model

The document model is an intermediate structure representing content to display. It may include:

- Documents and sections.
- Headings, paragraphs, and lists.
- Code examples.
- API or schema items.
- Tables.
- Links and cross-references.
- Warnings, notes, and deprecation notices.
- Source locations.
- Metadata for navigation or search.

Example function model:

~~~text
ApiDocument
  title: calculateTax
  kind: Function
  qualifiedName: sales.tax.calculateTax
  summary: Calculates tax for an order.
  parameters:
    - name: order
      type: Order
      description: Order to calculate.
  returns:
    type: Money
    description: Calculated tax amount.
  since: 2.1
  source:
    file: src/sales/tax.dsl
    line: 12
~~~

Renderers can turn this model into Markdown tables, anchored HTML pages, or JSON search indexes.

The document model should hold resolved symbol data where needed—for example, parameter type `Order` can carry a symbol reference to the `Order` page rather than a plain `"Order"` string so renderers emit accurate cross-links.

## 7. Extracting API References

API references document components that DSL users can invoke or reference.

For functions, details typically include:

- Name and qualified name.
- Full signature.
- Parameters and types.
- Return type.
- Overloads.
- Generic constraints if any.
- Visibility.
- Potential exceptions or errors.
- Required side effects or capabilities.
- Descriptions, examples, and introduction version.

For example:

~~~text
function requireManualReview(orderId: OrderId): ReviewRequest
~~~

A reference page might present:

| Item | Content |
|---|---|
| Function | `requireManualReview` |
| Parameter | `orderId: OrderId` |
| Return | `ReviewRequest` |
| Capability | `review:create` |
| Side effect | Creates a review request |
| Stability | Stable |

For overloads, generate an overview entry listing each signature individually. Never collapse overloads into one synthetic signature, as that hides type and behavioral differences.

## 8. Generating Type and Schema Documentation

Type references document records, classes, enums, unions, interfaces, or domain types. A type page may include:

- Overview description.
- Fields or properties.
- Field types.
- Optionality and defaults.
- Constraints or validation rules.
- Inheritance or composition relationships.
- Initialization examples.
- Links to related types.

For example:

~~~text
/**
 * Represents an order submitted by a customer.
 *
 * @invariant total is non-negative.
 */
type Order {
    /** Stable order identifier. */
    id: OrderId

    /** Total amount in the order currency. */
    total: Money

    /** Current processing state. */
    status: OrderStatus
}
~~~

Generated documentation can build a table:

| Field | Type | Description |
|---|---|---|
| `id` | `OrderId` | Stable order identifier |
| `total` | `Money` | Total amount in the order currency |
| `status` | `OrderStatus` | Current processing state |

If a schema imposes constraints like non-negative totals, display them in a dedicated section rather than listing only `Money` when users need value bounds.

## 9. Generating Rule Catalogs for Business DSLs

For rule or policy DSLs, generated docs act as a catalog serving both developers and operators.

A rule entry can cover:

- Rule ID and display name.
- Business description.
- Trigger or condition.
- Action.
- Input data.
- Dependencies.
- Owner or responsible team.
- Priority or execution order.
- Enabled/disabled status.
- Version and effective dates if applicable.

For example:

~~~text
@category "Fraud Prevention"
@owner "Risk Operations"
@since "3.0"
rule high-value-order {
    description: "Route high-value orders into manual review."
    when order.total > money(10000000, VND)
    then requireManualReview(order.id)
}
~~~

The generator can emit a catalog page:

| Property | Value |
|---|---|
| Rule | `high-value-order` |
| Category | Fraud Prevention |
| Owner | Risk Operations |
| Since | 3.0 |
| Condition | `order.total` greater than 10,000,000 VND |
| Action | `requireManualReview(order.id)` |

If conditions are rendered as prose, use rule-based converters. Never guess business meanings from arbitrary complex expressions unless accuracy is guaranteed; instead, display the author's `description` alongside the raw source expression.

## 10. Documentation Comments and Tag Conventions

Consistent comment conventions raise documentation quality.

Useful tags include:

| Tag | Meaning |
|---|---|
| `@param` | Parameter description |
| `@return` | Return value description |
| `@throws` | Potential errors raised |
| `@example` | Usage example |
| `@see` | Cross-reference to related symbols |
| `@since` | Version introduced |
| `@deprecated` | Deprecation status and replacement |
| `@category` | Documentation group |
| `@owner` | Owning team |
| `@stability` | Stability level |
| `@requires` | Required capabilities or dependencies |

These tags are illustrative; DSLs may choose other names, provided they are defined in the grammar or metadata schema and validated.

### 10.1. Completeness Checks

Generators can warn when public functions lack descriptions, parameters go undocumented, or types lack examples. These are documentation checks, not substitutes for syntax or type checking.

Policies can vary by visibility:

- Public APIs require descriptions and examples.
- Internal helpers need brief descriptions only.
- Experimental APIs require warning badges.
- Deprecated APIs require migration pointers.

Never auto-fill blank fields with filler text like `"This function does something"`. Missing docs should stay visibly flagged so authors fill them in.

### 10.2. Markdown in Documentation Comments

Supporting Markdown inside comments lets authors write lists, links, and code blocks. However, escape or sanitize embedded HTML when rendering onto public websites.

The parser should preserve comment source spans and bind each comment to the right declaration. A comment sitting between two declarations must not attach to both unless defined by language rules.

## 11. Generating Examples and Code Samples

Examples are vital to DSL documentation. Generators can gather examples from:

- Code blocks inside documentation comments.
- Standalone example files.
- Verified test fixtures.
- Extracted source snippets.
- Samples synthesized from schemas or function signatures.

Function example:

~~~text
/**
 * Calculates tax for an order.
 *
 * @example
 * let tax = calculateTax(order);
 */
function calculateTax(order: Order): Money;
~~~

An example can carry metadata:

~~~yaml
id: calculate-tax-basic
title: Calculate tax for an order
source: examples/tax/basic.dsl
languageVersion: 2
expected: valid
~~~

### 11.1. Verifying Runnable Examples

When an example is marked runnable, the pipeline can:

1. Parse the example.
2. Resolve dependencies.
3. Type-check or validate it.
4. Run it in a sandbox if needed.
5. Compare actual output with expected results.

Not every code block is a standalone program. Use explicit metadata to distinguish illustrative snippets, context-dependent snippets, and self-contained runnable examples.

### 11.2. Never Expose Real Data

Examples must never use production data containing personal information or secrets. Use synthetic fixtures, anonymized data, or mock values. Never pull live database records into generated docs.

## 12. Cross-References and Inter-Page Links

API documentation becomes far more useful when readers can jump from one symbol to related symbols.

For example:

- Function `calculateTax` links to type `Order`.
- Field `total` links to type `Money`.
- Rule `high-value-order` links to function `requireManualReview`.
- Module `sales.tax` links to its exported declarations.

A link model can store:

~~~text
Link
  targetSymbolId: symbol-order-01
  targetDocument: types/Order.md
  anchor: field-total
~~~

### 12.1. Resolving Links

A link resolver needs to:

1. Locate the target symbol by identity.
2. Identify the generated doc page for that symbol.
3. Compute the relative path or URL for the output format.
4. Generate stable anchors.
5. Handle symbols that do not have dedicated pages.

Avoid building links simply by concatenating symbol names into file paths, as special characters or colliding names will break them.

### 12.2. Stable Anchors

Anchors can derive from qualified names and symbol kinds. Short names alone cause anchor collisions across overloads or modules.

If a symbol is renamed, anchors may change. For externally linked docs, consider maintaining redirects or anchor aliases for a transition period.

### 12.3. Links to Source

Doc pages can link to source files in repositories or editors. Tie URLs to specific commits or revisions so links always match the documented version rather than pointing at moving branches.

## 13. Generating Diagrams and Relationship Charts

From the AST, symbol index, or dependency graph, generators can emit diagrams for:

- Module dependencies.
- Type inheritance or composition.
- Function call graphs.
- Rule dependencies.
- Data flow across workflow steps.
- Schema and field relationships.

Dependency example:

~~~mermaid
flowchart TD
    A["approval rule"] --> B["calculateTax"]
    A --> C["requireManualReview"]
    B --> D["Order"]
    B --> E["Money"]
~~~

Diagrams clarify structure quickly, though size must be bounded. For large graphs, split diagrams per module or offer interactive filterable views.

Graph generators must not infer edges merely from matching names; base edges on resolved references or build-model dependencies.

## 14. Output Formats and Templates

One document model can render into multiple formats:

| Output | Purpose |
|---|---|
| Markdown | Repositories, code reviews, and text-based docs |
| HTML | Documentation websites with navigation and search |
| JSON | Search indexes, tooling, and integrations |
| XML | Doc systems or pipelines requiring XML |
| PDF | Release packages or fixed archival snapshots |
| Man pages | Command-line documentation |

Renderers can use templates for page headers, API sections, type tables, example blocks, and footers.

Example Markdown structure:

~~~text
# calculateTax

Calculates tax for an order.

## Signature

    calculateTax(order: Order): Money

## Parameters

| Name | Type | Description |
|---|---|---|
| order | Order | Order to calculate |

## Returns

Money representing the calculated tax.
~~~

Separate templates from extraction logic. Changing website styling should not touch parsers or symbol models, and grammar changes should not break renderers if the document model contract holds.

## 15. Navigation, Search, and Tables of Contents

For large documentation sets, generators should build navigation:

- Module overview pages.
- Type and function listings.
- Rule catalogs grouped by category.
- Per-symbol pages.
- Alphabetical or prefix indexes.
- Search indexes containing names, summaries, and metadata.

A search index entry might store:

~~~json
{
  "id": "sales.tax.calculateTax",
  "title": "calculateTax",
  "kind": "Function",
  "summary": "Calculates tax for an order.",
  "url": "api/sales/tax/calculateTax.html"
}
~~~

Search should distinguish symbol kinds and modules to provide context when identical names appear in multiple places.

## 16. Source Locations and Traceability

Generated docs can cite declaration sites:

~~~text
Defined in: src/sales/tax.dsl, line 12
~~~

Source locations aid:

- Jumping directly from docs to source.
- Investigating rule behavior or bugs.
- Reviewing changes.
- Tracing documentation back to exact revisions.

If docs come from formatted source or ASTs, carry source spans through the pipeline. Storing only symbol names fails to pinpoint exact sites when overloads or duplicates exist.

Use revision/commit IDs in remote source URLs, and use relative paths rather than local machine absolute paths in local builds.

## 17. Versioning Documentation

Documentation must declare which DSL or API version it describes:

~~~text
Language version: 2
Runtime API: 3.1
Generated from revision: a1b2c3d
~~~

Distinguish between:

- Language version: DSL syntax and semantics.
- Compiler version: version of the build tool.
- Runtime API version: available functions and types at runtime.
- Schema version: described data structures.
- Documentation template version: layout and rendering version.

Citing only the compiler version leaves readers unsure which runtime API applies.

### 17.1. Multi-Version Documentation

When supporting multiple language versions, publish separate doc sets per version or provide version filters. Never mix APIs from different versions unmarked, or users will copy samples incompatible with their projects.

### 17.2. Deprecated and Removed APIs

Generators can surface:

- Deprecated since version.
- Replacement API.
- Planned removal version if announced.
- Migration notes.

Removed APIs should remain accessible in versioned archives so users upgrading older projects can still look them up.

## 18. Deterministic Documentation Generation

A good documentation generator produces stable outputs given identical sources, metadata, configurations, and tool versions.

Determinism ensures:

- Git diffs show only meaningful edits.
- Documentation builds are reproducible.
- Caching works reliably.
- Reviewers immediately see public API changes.
- Builds do not churn randomly.

Sources of non-determinism include:

- Unordered map or set iteration.
- Current timestamps.
- Host absolute paths.
- Filesystem-dependent file ordering.
- Environment locale or timezone.
- Unpinned template or formatter versions.
- Random anchor IDs.

Best practices:

1. Sort modules and symbols deterministically.
2. Derive anchors from qualified names or stable IDs.
3. Omit build timestamps unless genuinely needed.
4. Normalize encodings and line endings.
5. Pin renderer and template versions.
6. Keep local machine paths out of output.

## 19. Incremental Generation and Caching

In large workspaces, regenerating every page on every edit can be slow. Incremental generation rebuilds only affected pages.

For example:

- Editing a doc comment on `calculateTax` updates the function page and possibly the module index.
- Editing public type `Order` updates the `Order` page, referencing signatures, and related search index entries.
- Editing shared templates usually requires re-rendering all pages.
- Editing the dependency graph updates module overviews and dependency diagrams.

Cache keys can combine:

- Content hash of the declaration.
- Hash of the documentation comment.
- Symbol model version.
- Dependency or link target versions.
- Template version.
- Renderer version.
- Output format and configuration.

Do not cache solely by filename: a file can keep its name while declarations change, and unrelated edits in one file need not re-render unaffected pages if the document model tracks granularity.

### 19.1. Documentation Dependencies

A function page may depend on types used in its signature. If a type is renamed or moved across modules, referencing links and pages must update even if the function's own comment stayed untouched.

A documentation dependency graph tracks which pages must re-render when symbols or metadata change.

## 20. Validating Generated Documentation

Generated documentation still requires structural and link checks:

- Public symbols carry required descriptions per policy.
- Tags such as `@param` and `@return` match actual signatures.
- Internal links resolve to existing pages and anchors.
- No duplicate anchors exist.
- Runnable examples parse and pass execution checks.
- Source links point to valid files and revisions.
- Version metadata is present.
- Outputs contain no secrets or restricted data.
- Emitted Markdown/HTML is valid per renderer rules.

### 20.1. Broken Links

If function A links to type B, which lacks a generated page, the link resolver needs an explicit policy:

- Generate a page for B if B is public.
- Link to the module page containing B.
- Render the name as unlinked text.
- Emit a documentation diagnostic for authors to fix.

Never silently emit broken URLs leading to 404 pages.

### 20.2. Documentation Coverage

Coverage can measure the share of documented public APIs:

~~~text
documented public symbols / total public symbols
~~~

Coverage measures presence only, not prose quality—a present comment can still be unhelpful. Treat coverage as a supporting signal, never the sole metric.

### 20.3. Example Validation

Run examples flagged as runnable inside constrained environments and assert outputs. For partial illustrative snippets, supply required context or fixtures to the validator.

## 21. Security and Content Control

Documentation generators ingest comments, annotations, and metadata authored by many contributors. Never implicitly trust that content when rendering HTML or websites.

Risks include:

- Malicious HTML or scripts embedded in comments.
- Links pointing to unsafe URL schemes.
- Secrets accidentally placed in examples or metadata.
- Absolute paths leaking host filesystem layout.
- Source snippets exposing customer data.
- Malformed Markdown breaking site navigation.

Mitigations:

1. Escape or sanitize HTML per policy.
2. Allow only approved URL schemes.
3. Scan examples and metadata prior to rendering.
4. Keep secrets and production data out of docs.
5. Normalize source paths to relative paths.
6. Restrict content supplied by plugins or extensions.
7. Enforce access controls separating internal from public docs.

If documentation serves multiple audiences, classify items as public, internal, or restricted. Never dump internal runtime registry helpers into public docs.

## 22. Build and CI Integration

Documentation generation integrates into build pipelines as a reproducible step:

1. Resolve project configuration and dependencies.
2. Parse DSL sources.
3. Run required semantic analysis.
4. Construct the document model.
5. Render chosen output formats.
6. Validate links, tags, examples, and outputs.
7. Check diffs or verify artifacts are up to date.
8. Save output as build artifacts for downstream stages.

Two common modes:

- **Generate mode:** writes fresh docs or updates existing outputs.
- **Check mode:** renders to a temporary location and fails if outputs diverge from committed docs.

Check mode catches stale committed documentation. This pipeline builds and validates artifacts; publishing or hosting them is a separate release concern.

### 22.1. When Should Generated Docs Be Committed?

Some teams commit generated Markdown/HTML for code review alongside source code; others keep them purely as build artifacts. Consider:

- Do readers browse docs directly inside the repository?
- Are doc diffs helpful during code reviews?
- Are outputs stable and reasonably sized?
- Can docs be rebuilt deterministically from pinned source and tool versions?
- Do release policies require archival copies?

If outputs are committed, never hand-edit generated files. Update source comments, metadata, examples, or templates and regenerate.

## 23. Testing a Documentation Generator

Test both information extraction and rendered outputs.

### 23.1. Extraction Tests

Supply DSL fixtures with functions, types, enums, rules, overloads, and doc comments. Verify the document model holds exact names, kinds, signatures, metadata, and source spans.

### 23.2. Golden-File Tests

Generate documentation and compare against golden baselines. Intentional template updates produce clear diffs for reviewers.

### 23.3. Link Validation Tests

Create cross-module symbol references and assert generated links, anchors, and relative paths, including unexported symbols and missing target pages.

### 23.4. Example Tests

Parse or execute examples tagged runnable and verify outputs and error reporting follow policy.

### 23.5. Determinism Tests

Run the generator repeatedly on identical inputs and configs; assert byte-identical canonical outputs.

### 23.6. Incremental Tests

Edit one declaration or comment and verify only dependent pages regenerate while unrelated pages stay unchanged where caching permits.

### 23.7. Security Tests

Test comments containing raw HTML, disallowed URL schemes, metadata with abnormal paths, and mock sensitive data in examples; assert sanitization or rejection per policy.

## 24. Tools and Ecosystem

Several tools can support parts of documentation generation:

| Tool or Category | Typical Use |
|---|---|
| Javadoc | Java API docs from declarations and doc comments |
| Dokka | Kotlin documentation and API references |
| Sphinx | Project, extension, and multi-source API docs |
| Doxygen | Multi-language API documentation |
| TypeDoc | TypeScript API documentation |
| rustdoc | Rust crate and API documentation |
| MkDocs | Documentation websites from Markdown |
| Antora | Multi-component, multi-version technical documentation |
| Custom AST generator | Tailored references for a DSL |

Some tools focus on API extraction while others focus on rendering sites. You can pair a custom DSL parser with an established static site generator rather than building parsers, template engines, and site navigation from scratch.

When choosing tools, evaluate grammar support, versioning, cross-referencing, theming, plugins, licensing, CI integration, and deterministic output.

## 25. Common Design Mistakes

### Rewriting Everything Manually

Names and signatures drift from source code. Extract structural facts from the AST or symbol model and keep human prose focused on explanation.

### Generating Docs via Regex Only

Regex struggles with overloads, scopes, imports, and nested syntax. Use the parser or symbol index for structural extraction.

### Lacking an Intermediate Document Model

Mixing extraction logic directly into templates prevents multi-format output and independent testing. Separate extraction from rendering with a document model.

### Skipping Cross-Reference Resolution

Pages end up with broken links or bare names lacking context. Use symbol identity and a link resolver.

### Generating Unfounded Business Prose

Inferring business intent solely from rule names or expressions produces misleading docs. Use author-written descriptions and generate prose only via strict deterministic rules.

### Not Checking Examples

Outdated or invalid syntax in examples wastes users' time. Tag runnable examples and verify them in CI.

### Non-Deterministic Output

Unordered symbols, timestamps, or host paths create noisy diffs. Normalize ordering and pin tool versions.

### Unversioned Documentation

Readers confuse APIs across versions. Stamp language, runtime, and schema versions onto pages.

### Leaking Internal Symbols

Private symbols or internal runtime helpers appear in public docs. Apply visibility and audience filters prior to rendering.

### Hand-Editing Generated Output

Manual edits get wiped on the next build. Edit source comments, metadata, examples, or templates instead.

## 26. Process for Building a DSL Documentation Generator

Implementation can proceed in order:

1. **Identify audiences and doc types.** Choose API references, schemas, rule catalogs, language guides, or combinations.
2. **Establish sources of truth.** Define what comes from source, AST, symbol index, registries, or metadata.
3. **Design doc comment conventions.** Standardize descriptions, parameter, return, example, and lifecycle tags.
4. **Build the document model.** Decouple extraction from rendering.
5. **Resolve symbols and links.** Use stable identities, qualified names, and source mappings.
6. **Build templates and renderers.** Support Markdown, HTML, or needed formats.
7. **Generate navigation and search indexes.** Group by module, category, kind, and version.
8. **Validate generated content.** Check tags, links, anchors, examples, and metadata.
9. **Ensure determinism.** Pin tool versions, sort deterministically, and normalize files.
10. **Integrate incremental builds.** Rebuild affected pages via dependency graphs.
11. **Enforce security policies.** Sanitize content and filter by audience.
12. **Test in CI.** Golden files, link checks, runnable examples, and determinism.

Start with API references backed by the symbol model and doc comments. As needs grow, expand into rule catalogs, schema pages, diagrams, and search without rewriting core extraction.

## 27. End-to-End Example: Generating API Reference from DSL

Consider the source:

~~~text
namespace sales.tax;

/**
 * Calculates tax for an order.
 *
 * @param order Order whose tax is calculated.
 * @return Tax amount in the order currency.
 * @example
 * let tax = calculateTax(order);
 */
function calculateTax(order: Order): Money;
~~~

The pipeline can:

1. Parse `FunctionDeclaration`.
2. Extract symbol `sales.tax.calculateTax`.
3. Resolve types `Order` and `Money`.
4. Parse documentation comment and tags onto the function.
5. Collect the code example.
6. Resolve links from `Order` and `Money` to their type pages.
7. Populate the document model with signature, summary, parameters, return info, example, and source span.
8. Render the Markdown API page.
9. Validate the example and links.

Generated page:

~~~markdown
# calculateTax

Calculates tax for an order.

**Qualified name:** sales.tax.calculateTax

## Signature

    calculateTax(order: Order): Money

## Parameters

| Name | Type | Description |
|---|---|---|
| order | Order | Order whose tax is calculated |

## Returns

Tax amount in the order currency.

## Example

    let tax = calculateTax(order);

**Source:** src/sales/tax.dsl
~~~

When the signature or comment changes, the generator updates the page. When type `Order` is renamed, the link resolver updates the function page and dependent pages. Because of the document model and dependency graph, updates happen automatically without rewriting template logic.

## 28. Conclusion

Documentation generation turns structured information from DSL sources, ASTs, symbol indexes, schemas, runtime registries, and metadata into readable, searchable, and traceable docs. It is especially effective for API references, schema references, rule catalogs, module documentation, and example galleries.

A sustainable architecture separates extraction from the document model and renderers, builds cross-references via symbol identity, preserves source locations, tracks versions, and produces deterministic output. Doc comments and structured metadata supply human-controlled explanations, while the parser and symbol model supply accurate technical facts.

Generated docs still need validation—checking tags, links, anchors, examples, versions, and sensitive data. Integrated into builds and CI with caching and incremental generation, documentation stays aligned with DSL evolution and becomes a dependable part of the development workflow.
