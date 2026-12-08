# Generated-Code Formatting

## 1. What Is Generated-Code Formatting?

In a code generation pipeline, a DSL is parsed and transformed into target-language code such as Java, Kotlin, TypeScript, SQL, or a configuration format. **Generated-code formatting** is the step of organizing the output code so that it is readable, consistent, easy to review, and convenient for development tools.

For example, a DSL describing a computation:

~~~text
rule discount { when order.total > 1000000 then applyDiscount(order, 10) }
~~~

can generate Java. A minimal output form:

~~~java
public boolean apply(Order order){if(order.getTotal().compareTo(Money.of(1000000))>0){discountService.apply(order,10);return true;}return false;}
~~~

A formatted form:

~~~java
public boolean apply(Order order) {
    if (order.getTotal().compareTo(Money.of(1_000_000)) > 0) {
        discountService.apply(order, 10);
        return true;
    }

    return false;
}
~~~

Both snippets express the same logic. Good formatting clarifies conditional structure, statement blocks, and return flow, making generated code easier for developers to inspect and maintain.

Formatting is part of artifact quality. Generated code is frequently read in pull requests, used for debugging, committed to repositories, or processed further by compilers and other formatters. Therefore, code generators need clear formatting rules and must produce stable output.

## 2. Formatting Must Not Alter Semantics

The primary goal of a formatter is changing presentation while preserving program meaning. Formatting changes typically include:

- Adding or removing syntactically insignificant whitespace.
- Breaking lines at expression or statement boundaries.
- Indenting blocks.
- Placing braces and commas according to convention.
- Sorting or grouping imports when permitted by the language and defined by rules.
- Normalizing literal notation or statement terminators when equivalence is guaranteed.

A formatter must not arbitrarily:

- Reorder expressions with side effects.
- Reorder statements or conditional branches.
- Add, remove, or move parentheses in ways that alter operator precedence.
- Change data types or literal values.
- Strip comments significant to tooling.
- Rewrite APIs or business logic.

For example, the expression:

~~~java
calculateFirst() + calculateSecond()
~~~

may have side effects in both calls. Changing it to:

~~~java
calculateSecond() + calculateFirst()
~~~

is no longer a formatting change because evaluation order can affect state and results.

Formatting must also preserve precedence. The expression:

~~~java
a + b * c
~~~

is not equivalent to:

~~~java
(a + b) * c
~~~

If the formatter reconstructs expressions from an AST, it must insert parentheses wherever required to preserve the original expression tree.

## 3. Where Does the Formatter Sit in the Code Generation Pipeline?

A common pipeline:

~~~mermaid
flowchart TD
    A["DSL source"] --> B["Lexer and parser"]
    B --> C["AST"]
    C --> D["Semantic analysis"]
    D --> E["IR / code model"]
    E --> F["Code emitter"]
    F --> G["Generated source"]
    G --> H["Formatter / pretty printer"]
    H --> I["Formatted artifact"]
    I --> J["Compiler, tests or packaging"]
~~~

A formatter can be integrated directly into the code emitter or run as a separate step after code generation. Each choice has advantages:

| Organization | Characteristics | When Suitable |
|---|---|---|
| Self-formatting emitter | Emitter decides whitespace, line breaks, and indentation while writing nodes | Small generators, simple target grammars |
| Shared pretty printer | AST or code model is converted to a document structure and a renderer decides layout | Generators with many node kinds needing consistent layout rules |
| External formatter | Generate code first, then invoke the target language's formatter | Need strict compliance with ecosystem style guides or standard formatters |
| Hybrid | Emitter produces valid source, formatter normalizes presentation | Multiple targets or leveraging existing formatters |

A good architecture separates **code structure generation** from **code presentation**. The emitter is responsible for emitting accurate structure and tokens; the pretty printer is responsible for layout choices within syntactic and style bounds.

## 4. Direct Generation vs. Generation from a Code Model

### 4.1. Direct String Concatenation

Simple generators can build code by concatenating strings:

~~~java
String source = "if (" + condition + ") {"
        + action + "}";
~~~

This is easy to start with, yet quickly becomes unmanageable with nested blocks, comments, imports, multi-line expressions, or multiple target languages. Isolated string concatenations easily produce inconsistent whitespace and separator bugs.

### 4.2. Generation from an AST or Code Model

A more sustainable approach is constructing nodes describing target code structure:

~~~text
MethodDeclaration
  modifiers: public
  returnType: boolean
  name: apply
  parameters:
    - Order order
  body:
    - IfStatement
        condition: order.total > threshold
        then:
          - ExpressionStatement(applyDiscount(order, 10))
          - ReturnStatement(true)
    - ReturnStatement(false)
~~~

The code model can be the generator's own AST or a code generation library API. The emitter traverses the model and builds a document structure. The formatter then lays out this structure into source text.

Advantages of a code model:

- Node types and valid positions are explicitly represented.
- Easy to check for missing required elements before writing.
- Indentation and line-breaking rules can be shared.
- Metadata, comments, and source mappings can be preserved.
- Reduces manual assembly of braces and delimiters in multiple places.

## 5. Pretty Printing and the Document Model

Pretty printing is the technique of turning a program structure into readable text according to presentation rules. A pretty printer typically does not decide semantics; it takes an existing structure and chooses how to display it.

A document model may comprise these components:

- Text: an unaltered piece of text.
- Line: a potential line-break position.
- Soft line: a space if it fits on the line, or a newline if needed.
- Hard line: always emits a newline.
- Concat: concatenates documents.
- Indent/Nest: increases indentation level of contents.
- Group: tries to render a group on one line; if it does not fit, breaks at its line-break points.

Example describing a function call:

~~~text
Group(
  Concat(
    Text("calculate("),
    Nest(4, SoftLine + Join(SoftLine, arguments)),
    SoftLine,
    Text(")")
  )
)
~~~

If the argument list is short, the renderer can produce:

~~~java
calculate(order, tax, discount)
~~~

If the list is long, the exact same document structure can be laid out as:

~~~java
calculate(
    order,
    tax,
    discount
)
~~~

The key insight is that the emitter constructs a layout description, while the renderer chooses line breaks based on width and formatting rules.

## 6. Line Width and Line-Breaking Rules

Formatters usually have a line width limit, such as 100 or 120 columns. This is a layout target rather than a syntax restriction. When an expression exceeds the width, the formatter finds valid break points.

Example:

~~~java
registerRule("large-order", order -> order.total() > threshold, requireManualReview());
~~~

Can be formatted as:

~~~java
registerRule(
    "large-order",
    order -> order.total() > threshold,
    requireManualReview()
);
~~~

Typically suitable break points:

- After commas in parameter or argument lists.
- Before or after operators per the style guide.
- Between parts of chained expressions.
- Between imports or declarations.
- Before blocks or control branches.

Not every position between tokens is a valid break point. The formatter must understand structure or rely on tokenization so it does not split identifiers, literals, or multi-character operators.

### 6.1. Groups and Layout Selection

A group can take two forms:

- Flat: soft lines turn into spaces if the entire group fits within the width.
- Broken: soft lines become newlines when the group does not fit.

The renderer algorithm estimates whether the group fits within the remaining line width. If it fits, choose flat; otherwise, choose broken. For nested documents, decisions can be made independently at each group.

### 6.2. Indentation and Nesting

Indentation indicates block structure:

~~~java
if (condition) {
    if (nestedCondition) {
        execute();
    }
}
~~~

The formatter needs to define:

- Number of spaces per indent level.
- Whether tabs or spaces are used.
- How continuation lines are aligned.
- How parameters are aligned when lists span multiple lines.
- How chained methods or multi-line expressions are aligned.

Rules must be consistent across nodes, independent of the order in which emitters are called.

## 7. Parentheses and Expression Precedence

When printing expressions from an AST, the formatter must preserve precedence structure. Each expression node can carry precedence and associativity.

Examples:

~~~text
a + b * c
(a + b) * c
a - (b - c)
~~~

The first two expressions differ due to precedence. The third expression requires parentheses because subtraction is not associative in a way that lets parentheses be dropped arbitrarily.

An expression-printing algorithm typically receives the parent context's precedence:

1. Determine the precedence of the current node.
2. Compare against the precedence of the position where the node is printed.
3. Add parentheses if omitting them would cause the parser to build a different tree.
4. Handle left/right associativity to preserve operand grouping.

Pseudocode example:

~~~text
printExpression(node, parentPrecedence):
    own = precedence(node)
    needsParens = own < parentPrecedence
    if needsParens:
        emit("(")
    print node according to its kind
    if needsParens:
        emit(")")
~~~

In a real implementation, parenthesization conditions also depend on associativity and left/right operand position. Do not compare only a single precedence number while ignoring cases like a - (b - c).

## 8. Formatting Common Code Constructs

### 8.1. Declarations and Imports

Imports are usually placed at the top of the file, one import per line:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
~~~

If the formatter sorts imports, there must be clear rules for package groups, static imports, aliases, wildcards, and comments attached to imports. Sorting is safe only when the language does not assign semantic meaning to import order and module loading has no side effects.

### 8.2. Function or Method Declarations

~~~java
public Money calculateTotal(
        Order order,
        TaxPolicy taxPolicy,
        DiscountPolicy discountPolicy) {
    Money subtotal = order.subtotal();
    Money tax = taxPolicy.calculate(subtotal);
    Money discount = discountPolicy.calculate(subtotal);

    return subtotal.add(tax).subtract(discount);
}
~~~

The formatter needs to define how signatures wrap, parameter alignment, opening brace placement, and blank lines between statements.

### 8.3. Conditionals and Loops

~~~java
if (order.isEligible() && order.total().isPositive()) {
    approve(order);
} else {
    requestReview(order);
}
~~~

Control branches should have an easily scannable layout. The formatter must consistently handle block braces, spacing around operators, and line wrapping for long conditions.

### 8.4. Collection and Object Literals

~~~java
List<String> supportedRegions = List.of(
    "NORTH",
    "CENTRAL",
    "SOUTH"
);
~~~

For multi-field object literals or maps:

~~~text
shippingPolicy = {
    method: "STANDARD",
    maxWeight: 25,
    requiresSignature: true
}
~~~

The formatter can place each element on its own line if the collection is long or contains comments. Trailing commas should only be added if the target language permits them.

### 8.5. Long Strings

Strings cannot be wrapped arbitrarily because newlines can alter their values. If the target language supports string concatenation or text blocks, the formatter can use the corresponding layout, yet must preserve exact content.

Example:

~~~java
String message = "The order requires manual review because "
        + "its total exceeds the configured threshold.";
~~~

When using text blocks, check target-language indentation and newline rules to avoid altering string content.

## 9. Comments and Metadata in Generated Code

Comments can be generated from DSL descriptions, rule documentation, or metadata:

~~~java
/**
 * Routes high-value orders to manual review.
 *
 * Source rule: large-order
 */
public boolean reviewLargeOrder(Order order) {
    ...
}
~~~

The formatter must determine which node a comment attaches to:

- File header comments.
- Leading declaration comments.
- Trailing end-of-line comments.
- Interior block comments.
- Documentation comments.
- Generator-created marker comments.

If comments are attached to AST nodes, when a node moves or is reformatted, comments move with it per policy. If comments are merely appended to output as free strings, the formatter may misplace them or lose links.

Some tools use markers to identify generated code regions:

~~~java
// Generated by RuleCompiler. Do not edit this section.
~~~

Markers only inform readers or tooling; they do not automatically protect content from edits. If the generator must preserve user-managed regions, an explicit region model and change-merging rules are needed.

## 10. Deterministic Formatting and Reproducible Output

A good code generator should produce the exact same output string given identical inputs and configuration. This property is called deterministic output.

Deterministic output helps:

- Keep Git diffs stable across builds.
- Make hash-based artifact caching reliable.
- Ensure reviews show only actual changes.
- Reproduce builds across CI and developer environments.
- Perform regression testing using golden files.

Factors that can make output non-deterministic:

- Iterating maps or sets without stable ordering.
- Sorting imports according to locale or environment.
- Inserting current timestamps into file headers.
- Emitting absolute paths from the build machine into comments.
- Differing line endings across operating systems.
- Unpinned formatter versions or style configurations.

Recommended practices:

1. Sort data by a deterministic key when order is semantically insignificant.
2. Do not embed timestamps or local machine paths into output unless required.
3. Pin formatter versions and configurations.
4. Normalize encoding and line endings.
5. Keep node, import, and metadata ordering stable.

## 11. Idempotence: Formatting Multiple Times Without Change

A formatter should be idempotent:

\[
F(F(source)) = F(source)
\]

That means after formatting once, formatting again makes no changes to the output.

This property is vital when a pipeline has both a code generator and an external formatter. If each run keeps adding or shifting whitespace or lines, the repository will always show diffs even when logic is unchanged.

A typical workflow:

1. Generate code from the DSL.
2. Run the formatter.
3. Store the artifact.
4. In CI, re-run the formatter in check mode.
5. Fail if the formatter produces a diff.

Idempotence should be tested across many constructs: nested expressions, imports, comments, multi-line strings, generics, annotations, and empty blocks.

## 12. Canonical Formatting and Style Configuration

Canonical formatting is a standard presentation chosen as the official form for generated code. Rather than letting each emitter or developer choose styles, the entire generator follows the same rule set.

A style configuration might include:

| Setting | Example |
|---|---|
| Indent size | 4 spaces |
| Line width | 100 columns |
| Line ending | LF |
| Encoding | UTF-8 |
| Brace style | K&R or Allman |
| Trailing comma | When supported by target language |
| Blank lines | Between imports, fields, and methods |
| Import ordering | By package group and name |
| Final newline | Single newline at end of file |

Do not scatter these values across multiple emitters. A centralized configuration ensures all generated files follow one policy and makes updates easy when style guides change.

### 12.1. Per-Target-Language Configuration

One DSL may generate multiple languages. Java formatting rules cannot be applied verbatim to SQL or TypeScript. Configuration can be split into:

- General rules: encoding, line ending, final newline, line width.
- Target-specific rules: braces, imports, type annotations, semicolons, comment syntax.
- Project rules: import grouping, file names, headers, and protected code regions.

Target profiles should be versioned alongside the code generator so an upgrade does not silently reformat every artifact.

## 13. Using Target-Language Formatters

Instead of writing every rule from scratch, generators can invoke existing formatters:

| Target | Integrable Tools |
|---|---|
| Java | google-java-format, Eclipse formatter |
| Kotlin | ktfmt, ktlint |
| TypeScript/JavaScript | Prettier |
| Python | Black, Ruff formatter |
| SQL | sqlfluff or dialect-specific formatters |
| XML | Toolchain XML formatters |
| JSON | Formatters conforming to JSON or chosen dialect |

Tool selection should consider target language version, license, CI execution capability, speed, and configurability.

### 13.1. Formatter as a Post-Processing Step

The pipeline can invoke the formatter after the emitter generates source:

~~~text
AST / IR
   |
   v
Code emitter
   |
   v
Raw generated source
   |
   v
Target formatter
   |
   v
Formatted source
~~~

The advantage is that the formatter understands the real target-language grammar and can normalize constructs the generator has not handled prettily. The drawback is needing to install and manage a separate tool, potentially increasing build time and shifting styles when upgrading the formatter.

### 13.2. Formatters Cannot Fix Syntactically Invalid Code

Formatters generally require parseable input. If the emitter generates invalid source, the formatter may fail or emit confusing diagnostics. Thus, the generator must still guarantee valid code structure before calling the formatter.

If a formatter supports partial formatting or error recovery, do not treat that as proof that the artifact is valid. Run the target language's compiler or parser to verify validity in the appropriate pipeline stage.

## 14. Source Maps and Mapping Back to the Original DSL

After formatting, positions in target code may differ from positions in raw code or the source DSL. When debugging, users often need to know which DSL rule generated a Java or SQL snippet.

A source map stores relationships between:

- Source spans in the DSL.
- AST or IR nodes.
- Source spans in target code.
- Generated files or artifacts.

Example:

~~~text
DSL source:
  rules/pricing.dsl:12:5-12:48

Generated source:
  build/generated/PricingRules.java:38:9-40:10
~~~

Formatters can insert lines, change whitespace, and shift tokens. If source maps are built before formatting, mappings must be updated, or a formatter capable of preserving/transforming source maps should be used.

Approaches:

1. Formatter returns a mapping from old offsets to new offsets.
2. Attach source metadata to document nodes so the renderer produces updated spans.
3. Format before constructing the final source map.
4. Use markers or external metadata to link generated regions to DSL nodes.

Do not assume post-formatting line numbers equal pre-formatting line numbers. That causes debuggers and diagnostics to point to wrong locations.

## 15. Preserving Comments, Manual Edit Regions, and Generated Markers

In some projects, generated code is committed to repositories and developers may add customizations. If the generator overwrites entire files on every run, manual changes can be lost.

Common strategies:

- Separate generated code and custom code into distinct files.
- Generate interfaces or base classes, letting users implement extensions.
- Mark generated regions and user-owned regions with stable markers.
- Merge by AST or by region instead of replacing the entire file.
- Do not edit generated files directly; modify the DSL or source templates.

Marker example:

~~~java
// <generated id="pricing-rules">
public final class PricingRules {
    ...
}
// </generated>

// User-owned extension point
final class CustomPricingHooks {
    ...
}
~~~

Markers need parsing and validation rules. If markers are deleted or improperly nested, the generator should report an error rather than silently overwriting content of unclear ownership.

The formatter must also know which regions it is allowed to format. If a user-owned region falls outside the generator's scope, the formatter should leave it alone unless the project enforces a file-wide policy.

## 16. File Formatting and Text Conventions

Beyond syntactic layout, the generator must standardize physical file properties:

### 16.1. Encoding

UTF-8 is generally the right choice for modern source code. Generators should write encoding consistently and only emit a byte order mark if required by the target toolchain.

### 16.2. Line Endings

Two common styles:

- LF: Unix-style newline.
- CRLF: Windows-style newline.

If developers and CI use different line endings, Git may display entire files as modified. Pick one standard in the repository and configure the generator, formatter, and Git attributes consistently.

### 16.3. Final Newline

Many style guides require exactly one newline at the end of a file. This helps CLI tools, diffs, and some compilers behave consistently.

### 16.4. Trailing Whitespace

Formatters should strip trailing whitespace if it has no meaning in the target format. However, do not strip whitespace inside literals or raw text content.

### 16.5. File Names and Artifact Ordering

Generated file names should be stable according to rules from the DSL or module. If the generator emits multiple files, write order and manifests should also be deterministic for reproducible builds.

## 17. Formatting Template-Generated Code

Some generators use template engines to mix data with text templates:

~~~text
public class {{className}} {
{{#each methods}}
    {{signature}} {
        {{body}}
    }
{{/each}}
}
~~~

Templates separate static text from generated data. However, whitespace and newlines in templates can yield inconsistent output if each conditional branch or loop manages indentation on its own.

Principles:

- Use unified helpers for indentation.
- Do not let individual templates define their own line-ending rules.
- Define how empty blocks are handled.
- Preserve comments and source metadata across rendering.
- Verify output using the target language's parser or formatter.
- Limit deeply nested conditional logic inside templates; move logic into models or emitters.

For code-generating templates, one option is having templates build an AST/code model instead of raw source text. This reduces formatting errors and lets the compiler check structure early.

## 18. Optimizing Formatter Performance

With thousands of generated files, formatting can consume substantial build time. Optimization approaches:

- Use a linear renderer or algorithms with clear complexity bounds.
- Reuse style configurations and immutable structures.
- Format only modified artifacts.
- Cache results by source hash, generator version, and formatter version.
- Run formatting in parallel when files are independent and tools are thread-safe.
- Avoid spawning a separate formatter process per file if batch processing is possible.

Cache keys must include every factor capable of affecting output. If only the DSL hash is used while omitting the formatter version, upgrading the formatter may still serve stale artifacts in the old style.

Do not optimize by skipping formatting on large or difficult files without explicit rules. Measure timings and identify bottlenecks before changing architecture.

## 19. Testing Generated-Code Formatting

Formatting should be tested independently of the generator's semantic correctness.

### 19.1. Golden-File Tests

Each input case has an expected output file. The test generates code and compares it exactly against the golden file. When style changes intentionally, update golden files in the same change so reviewers see the diff.

### 19.2. Idempotence Tests

Format the output once, then run the formatter again. Both results must match:

~~~text
formattedOnce  = format(source)
formattedTwice = format(formattedOnce)

assert formattedOnce == formattedTwice
~~~

### 19.3. Parse/Compile Tests

Formatted code must be accepted by the target language's parser or compiler. These tests catch formatters dropping tokens or emitters producing invalid structures.

### 19.4. Semantic Equivalence Tests

For complex formatter transformations, compare ASTs before and after formatting or run the same behavioral test suite. If the formatter only modifies whitespace, the ASTs must be equivalent.

### 19.5. Source-Map Snapshot Tests

Verify source maps after formatting still point accurately to source DSL rules or nodes. Tests should cover multi-line constructs, comments, nested expressions, and multiple files.

### 19.6. Text-Platform Tests

Check encoding, LF/CRLF, final newline, trailing whitespace, and Unicode. These tests prevent unexpected diffs between developer environments and CI.

## 20. Integrating Formatting into CI and Development Workflows

A CI pipeline can:

1. Compile or run the code generator from the DSL.
2. Run the formatter with a pinned version.
3. Verify the formatter makes no unexpected changes.
4. Compile generated code with the target compiler.
5. Run relevant unit or integration tests.
6. Store artifacts and metadata for traceability.

Two common formatter modes:

- **Write mode:** rewrites files in standard style.
- **Check mode:** checks whether files conform to style and fails if changes are needed.

In CI, check mode catches artifacts not produced via the standard pipeline or edited manually. In local development, write mode is convenient for normalizing files.

If outputs are generated completely from the DSL, review workflows should guide developers to edit the DSL or source templates. Editing generated files directly is fragile because the next build may overwrite them.

## 21. End-to-End Example: Generating and Formatting Java from a DSL

Input DSL:

~~~text
rule high-value-order {
    when order.total > money(10000000, VND)
    then requireManualReview(order.id)
}
~~~

Code model:

~~~text
ClassDeclaration("HighValueOrderRule")
  MethodDeclaration("matches", returnType = boolean)
    Parameter("order", "Order")
    Return(
      GreaterThan(
        Call(Member(order, "total")),
        Call("Money.of", 10000000, "VND")
      )
    )
  MethodDeclaration("execute", returnType = void)
    Parameter("order", "Order")
    ExpressionStatement(
      Call("reviewService.requireManualReview", Member(order, "id"))
    )
~~~

Formatted Java output:

~~~java
public final class HighValueOrderRule {
    public boolean matches(Order order) {
        return order.total().compareTo(Money.of(10_000_000, Currency.VND)) > 0;
    }

    public void execute(Order order) {
        reviewService.requireManualReview(order.id());
    }
}
~~~

The pipeline can perform:

1. Parse the DSL and construct the AST.
2. Check that order.total, the money literal, and the action have valid types.
3. Build the Java code model.
4. Pretty print the code model per the Java style profile.
5. Run the Java formatter if required by the project.
6. Write UTF-8 with LF and final newline.
7. Compile the Java output.
8. Save source maps from the matches and execute methods back to the original rule.

The example shows that formatting does not alter the high-value-order rule. It merely presents classes, methods, expressions, and blocks in a readable layout.

## 22. Common Design Mistakes

### String Concatenation in Many Places

Each emitter adding whitespace and newlines independently leads to inconsistent styling. Use a document model or shared helpers for tokens, blocks, and indentation.

### Using a Formatter to Fix Broken Code

A formatter does not replace a parser or semantic checker. Ensure the code model is valid before formatting.

### Line Breaks That Alter Literals

Strings, raw text, and templates can contain significant newlines. Only break at positions allowed by the target language.

### Adding or Dropping Parentheses Incorrectly

Formatters unaware of precedence can alter expression trees. Expression printing must rely on precedence and associativity.

### Non-Deterministic Output

Unstable collection ordering, timestamps, line endings, and formatter versions cause Git diffs to shift between builds. Normalize output sources and pin configurations.

### Non-Idempotent Formatters

Multiple runs continuing to produce diffs indicate unstable layout rules or conflicting formatters. Choose one canonical style and test idempotence.

### Losing Comments or Source Mappings

Pretty printers aware only of the AST can drop comments and original DSL locations. Preserve trivia, metadata, and source spans throughout the pipeline.

### Editing Generated Files Directly

Manual edits get overwritten on the next generation pass. Separate customizations or modify the DSL/source templates.

### Incomplete Formatter Pinning

Different formatter versions between local machines and CI can produce different outputs. Manage tool versions and configs as build inputs.

## 23. Workflow for Designing Generated-Code Formatting

When building a code generator for a DSL, you can follow these steps:

1. **Identify the target language and style guide.** Specify the formatter, version, and configuration to follow.
2. **Choose a code representation.** Decide whether the emitter produces raw source, target AST, or a document model.
3. **Define the document structure.** Provide Text, Line, Group, Concat, and Indent or equivalent mechanisms.
4. **Specify layout rules.** Choose line width, indentation, brace style, blank lines, import order, and final newline.
5. **Preserve semantics.** Handle precedence, associativity, literals, and evaluation order.
6. **Preserve metadata.** Attach comments, generated markers, and source spans to appropriate nodes.
7. **Standardize files.** Choose UTF-8, line endings, and whitespace policies.
8. **Produce deterministic output.** Stabilize data ordering, pin formatter versions, and eliminate machine-dependent data.
9. **Integrate verification.** Use golden, idempotence, parse/compile, and source-map tests.
10. **Integrate into CI.** Run write/check modes per workflow and store traceable artifacts.

## 24. Conclusion

Generated-code formatting is the step of presenting artifacts produced from a DSL according to readable and consistent rules. Formatters need to understand structure or operate on a code model to decide whitespace, indentation, parentheses, and line breaks while preserving semantics. Pretty printing based on a document model decouples structural emission from layout decisions.

A solid pipeline needs to produce deterministic output, idempotent formatting, preserved comments and source maps, normalized encoding and line endings, and integrated checks with the target language compiler. You can implement a custom pretty printer or use a standard target-language formatter depending on complexity and project requirements.

When designing, treat formatting as part of the artifact contract: identical inputs and configuration must yield identical results; running the formatter multiple times produces no diff; and readers can trace generated code back to the source DSL. These principles make generated code easy to review, debug, reproduce, and maintain over the long term.
