# AST Testing

In a compiler or DSL (Domain-Specific Language) tool, the parser converts source text into a data structure that downstream processing stages can understand. That structure is usually represented as an **Abstract Syntax Tree (AST)**. **AST testing** verifies that the parser and model-building stages produce the right structure, maintain proper node relationships, assign accurate expression kinds, and preserve information needed for semantic analysis, code generation, and tooling.

A parser can accept text yet still produce a faulty AST: operators grouped incorrectly, child nodes placed under the wrong parent, statement order inverted, identifiers lost, source ranges inaccurate, or syntactic sugar lowered into an unexpected model. If tests only check that parsing throws no exception, these bugs can propagate deep into the compiler and cause hard-to-find misbehavior. AST tests catch issues right at the boundary between source text and program structure.

## 1. What is an AST?

An AST is a tree representation of the syntactic structure meaningful to a compiler. Each node represents a construct such as a module, declaration, statement, expression, type, pattern, or literal. Purely syntactic tokens like parentheses, semicolons, or whitespace are usually not kept as standalone nodes if they are unnecessary for subsequent stages.

DSL example:

~~~text
let total = price * quantity + shipping
~~~

The AST may take the form:

~~~text
VariableDeclaration
├── name: total
└── initializer: BinaryExpression (+)
    ├── left: BinaryExpression (*)
    │   ├── Identifier(price)
    │   └── Identifier(quantity)
    └── right: Identifier(shipping)
~~~

The tree shows multiplication grouped before addition according to the language's precedence.

### 1.1. AST vs. parse tree

A parse tree directly reflects grammar productions and can contain many intermediate nodes and punctuation tokens. An AST is simplified around the structure meaningful to the compiler.

| Parse tree | AST |
|---|---|
| Close to grammar productions | Close to program semantics |
| May contain intermediate nodes | Usually omits unnecessary nodes |
| Retains many syntactic details | Focuses on expression/declaration structure |
| Suited for parser analysis | Suited for semantic analysis and transformation |

A framework may call its parsed model an AST even if it still keeps some syntactic details. What matters in testing is clearly defining the model's contract.

### 1.2. AST and Concrete Syntax Tree

A Concrete Syntax Tree (CST) usually retains syntactic details like parentheses, keywords, comments, and tokens. An AST may discard those details or store them in a separate node model or source trivia. If a formatter, refactoring tool, or round-trip serializer requires comments and whitespace, the separately retained syntactic data must be tested.

### 1.3. AST and semantic model

The AST reflects syntactic structure. The semantic model can add symbol bindings, types, scopes, control flow, and resolved information. A compiler may use the same object graph for both or transform the AST into different intermediate representations (IR).

## 2. Why Test the AST?

The AST is the contract between the parser and most of the compiler pipeline. A bug here can affect multiple components simultaneously.

AST testing helps:

- Verify the grammar produces the right node types.
- Verify operator precedence and associativity.
- Verify parent-child relationships.
- Check declaration and statement ordering.
- Ensure literals and identifiers preserve exact values.
- Verify source spans and token locations.
- Check that syntactic sugar lowers into the proper core nodes.
- Detect missing, extra, or duplicated nodes.
- Ensure the AST can be processed by visitors and transformers.
- Keep the model stable as the grammar evolves.

### 2.1. Parsing without errors is not enough

The parser may report no errors yet still parse with the wrong meaning. Example:

~~~text
a + b * c
~~~

If the AST is `Multiply(Add(a,b),c)` instead of `Add(a,Multiply(b,c))`, the parser built the wrong tree despite having no syntax errors.

### 2.2. AST snapshots alone are not enough

Snapshots make the entire tree visible, but if tests only compare serialized text without checking node semantics, bugs can slip through. Combine structural assertions, invariants, and downstream behavioral tests.

### 2.3. AST tests do not replace parser tests

Parser tests usually cover syntactic acceptance and rejection. AST tests focus on the constructed tree structure. The two groups are related, but the questions they verify differ.

## 3. Scope of AST Testing

AST testing can be divided into multiple layers:

| Test layer | Objective |
|---|---|
| Node construction | Node types and fields are created accurately |
| Tree structure | Parent, child, and ordering are right |
| Expression structure | Precedence, associativity, and operands |
| Literal tests | Literal values and types are accurate |
| Source mapping | Ranges, tokens, and line/column |
| Desugaring tests | Syntactic sugar transforms into proper core nodes |
| Semantic annotations | Symbol/type metadata attached properly if part of AST contract |
| Visitor tests | Tree traversal and node handling work properly |
| Transformation tests | Rewrites produce valid trees |
| Serialization tests | AST serializes/deserializes properly |
| Property tests | Invariants hold across diverse inputs |
| Fuzz tests | Parser/AST builder withstands abnormal inputs |

Keep boundaries clear: parser/AST tests do not need to verify all of code generation if the goal is validating the tree. However, some integration tests can verify downstream consumers interpret the AST correctly.

## 4. Designing Input Fixtures

A fixture is a small source text focused on a specific construct. Good fixtures keep failure output readable and reduce dependencies.

Example:

~~~text
let answer = 42
~~~

This fixture can verify:

- Root node is `Module` or `Program`.
- Exactly one `VariableDeclaration` exists.
- Variable name is `answer`.
- Initializer is `IntegerLiteral`.
- Literal value is `42`.
- Source span covers the declaration properly.

### 4.1. Minimal fixtures

Each fixture should test one primary concept when possible. Separate fixtures for function declarations, call expressions, `if` statements, and array literals make it clear which construct failed.

### 4.2. Composite fixtures

Beyond minimal fixtures, multi-construct programs are needed to test relationships between declarations, scope nesting, nested expressions, and statement order.

### 4.3. Valid and invalid inputs

AST tests primarily inspect trees from valid inputs. For invalid inputs, you can test error-recovery ASTs or partial trees if the parser commits to supporting them. Do not assume every parser produces a full AST after a syntax error.

### 4.4. Fixture naming

Fixture names should describe the trait under test, such as `precedence-multiplication-before-addition.dsl` or `nested-blocks.dsl`. Test names should state the invariant being protected.

## 5. Checking the Root and Node Types

The first step is verifying the root node and child nodes have the expected types.

Example AST model:

~~~text
Program
└── declarations: Declaration[]
    ├── VariableDeclaration
    ├── FunctionDeclaration
    └── TypeDeclaration
~~~

Tests need to verify the root type, declaration count, and node type at each position.

### 5.1. Root node

A DSL file typically yields `Program`, `Module`, `Document`, or `CompilationUnit`. Verify the root is non-null and carries the right module identity if the grammar includes module declarations.

### 5.2. Node counts

Checking node counts catches missing or duplicated declarations. However, count alone is insufficient because two differently structured trees can have the same node count.

### 5.3. Node type assertions

Assert concrete node types at key positions rather than comparing class names as strings if the framework provides a type-safe API.

### 5.4. Unknown node types

When the grammar expands, visitor and transformer tests should detect new unhandled node types. Exhaustive pattern matching or a failing default branch in tests can enforce this.

## 6. Checking Parent-Child Relationships

An AST is an ownership tree. Every child node must belong to the right parent, and the structure must contain no cycles if modeled as a tree.

Example:

~~~text
IfStatement
├── condition: BinaryExpression
├── thenBranch: Block
└── elseBranch: Block
~~~

Tests can verify:

- `condition` is a child of `IfStatement`.
- `thenBranch` and `elseBranch` are not swapped.
- Statements inside a block belong to the right block.
- A node does not mistakenly appear in two places if containment requires a single parent.
- Parent pointers, if present, point back to the parent node.

### 6.1. Parent pointers

Some ASTs store only parent-to-child edges; others also store parent pointers. When parent pointers exist, tests must check bidirectional consistency.

### 6.2. Shared nodes

Some representations use a DAG rather than a tree and allow shared nodes. In that case, tests must verify sharing semantics instead of assuming every node has a single parent.

### 6.3. Cycle detection

An AST tree should not contain cycles. A bug in a transformer could accidentally attach an ancestor as a child. Invariant tests or traversals with a visited set can detect cycles.

## 7. Testing Precedence and Associativity

Expression parsing is where AST tests are especially critical. The grammar must reflect proper precedence and associativity.

Example:

~~~text
a + b * c
~~~

Expected tree:

~~~text
Add
├── a
└── Multiply
    ├── b
    └── c
~~~

### 7.1. Precedence

Operators with higher precedence bind tighter first. Tests should cover multiple operator pairs, such as multiplication/addition, comparison/logical AND, and logical AND/OR.

### 7.2. Left associativity

Subtraction is typically left-associative:

~~~text
a - b - c
~~~

Expected tree:

~~~text
Subtract
├── Subtract
│   ├── a
│   └── b
└── c
~~~

It is equivalent to `(a - b) - c`, not `a - (b - c)`.

### 7.3. Right associativity

Assignment or exponentiation may be right-associative depending on the DSL:

~~~text
a = b = c
~~~

If assignment is right-associative, the expected tree is `Assign(a, Assign(b,c))`.

### 7.4. Parentheses

Parentheses can alter grouping:

~~~text
(a + b) * c
~~~

The AST must show `Add` as the left operand of `Multiply`. Even if the AST omits `ParenthesizedExpression`, the grouping must be preserved.

### 7.5. Unary and binary operators

`-a * b` needs to distinguish unary minus from binary subtraction. Tests should verify node types and operand relationships.

### 7.6. Chaining

Expressions like `a.b(c).d` need tests confirming chained member accesses and calls are nested in the right order.

## 8. Literals and Identifiers

Literals are values written directly in source; identifiers are names referencing symbols or declarations.

Common literals:

- Integers and decimals.
- Strings.
- Booleans.
- Null.
- Date/time.
- Duration.
- Array/object literals.
- Enum literals or domain-specific literals.

### 8.1. Numeric literals

Tests need to check values, radices, signs, separators, precision, and overflow behavior per contract. For example, `1_000` may parse as `1000` if the grammar allows separators.

### 8.2. String literals

Check escape sequences, Unicode, multiline strings, raw strings, and quote styles if semantics distinguish them. The AST value is typically the decoded string rather than the raw source token.

### 8.3. Booleans and null

Verify `true`, `false`, and `null` create the right literal nodes and are not parsed as identifiers.

### 8.4. Identifiers

Check names, case sensitivity, Unicode identifier rules, and qualified name segments. Avoid tests that only compare raw source text if the AST stores normalized names.

### 8.5. Qualified names

For instance, `sales.Order.total` may create a `QualifiedName` with three segments or a normalized string. Tests must match the chosen representation and ensure segment order does not change.

## 9. Declarations and Statements

The AST must distinguish declarations that introduce symbols from statements that control flow or perform actions.

Example:

~~~text
module sales

type Money
let taxRate = 0.1

function total(price: Money, quantity: Integer) {
    return price * quantity
}
~~~

Tests can verify:

- Module declaration.
- Type declaration.
- Variable declaration.
- Function declaration.
- Parameter list.
- Return statement.
- Body block and statement ordering.

### 9.1. Declaration order

If the DSL preserves source order, the declaration list must maintain the same order. If the compiler normalizes order, test that normalization contract.

### 9.2. Optional sections

A declaration may have optional annotations, generic parameters, modifiers, or bodies. Tests should cover both presence and absence of each part.

### 9.3. Nested declarations

Some DSLs allow nested types or functions inside namespaces/modules. Tests must verify containment and generated qualified names.

### 9.4. Statement sequences

Inside a block, statement order is meaningful. The AST must neither reorder nor drop statements during parsing.

## 10. Testing Type Syntax and Generic Nodes

DSLs may support type annotations, generic types, unions, optional types, or function types.

Example:

~~~text
let orders: List<Order>
let result: Money | Error
let callback: (Order) -> Boolean
~~~

Tests must verify:

- Type references build the right nodes.
- Generic arguments keep their order.
- Union types include all members.
- Optional types are represented properly.
- Function types retain parameters and return types.
- Nested generics are not mis-split at delimiters.

### 10.1. Type syntax and resolved types

The AST may keep `TypeReference` nodes; the semantic analyzer later resolves them into `TypeSymbol`. AST tests should not conflate these two layers when separated.

### 10.2. Generic parameters

Check parameter names, constraints, default types, and ordering. For nested generics, test depth and grouping.

### 10.3. Optional and nullable

Distinguish optional types from `null` values if the DSL separates the two concepts. The AST must keep the appropriate marker or node.

## 11. Source Spans and Source Mapping

Source locations enable the compiler to attach diagnostics, editor highlights, and refactorings to the right text spans.

A node may store:

- Start offset.
- End offset.
- Start line/column.
- End line/column.
- Tokens or source slices.
- URI/resource identity.

### 11.1. Inclusive vs. exclusive ranges

Determine whether the end offset is inclusive or exclusive. Most editor protocols use end-exclusive ranges; tests must follow the exact convention to avoid off-by-one character bugs.

### 11.2. Whitespace and comments

Node ranges may cover only tokens or the full construct. Comments may reside in separate trivia. Tests should verify ranges per contract rather than guessing.

### 11.3. Unicode

UTF-8 byte offsets, UTF-16 code units, and Unicode code points can differ. Fixtures with non-ASCII characters or emojis help verify offset conversion.

### 11.4. Multiline constructs

Multiline strings, blocks, and wrapped expressions must have accurate line/column positions. Tests should verify both start and end.

### 11.5. Generated nodes

Nodes produced by desugaring may lack a direct source span. They can keep an origin mapping back to the source construct. Tests need to confirm generated nodes trace back to source locations when tooling requires it.

## 12. Error Recovery and Partial ASTs

Editors frequently parse while the user is typing, so source can be incomplete. Some parsers produce partial ASTs and error nodes instead of rejecting the entire file.

Example:

~~~text
function calculate(price: Money {
    return price +
}
~~~

### 12.1. Error nodes

If the model has `ErrorNode` or `MissingToken` nodes, tests must verify the positions and error kinds created. Error nodes should retain enough information for diagnostics and editor features to work.

### 12.2. Partial declarations

The parser can produce a `FunctionDeclaration` even with a missing parenthesis or incomplete body. Unpopulated fields must be represented consistently, such as null, empty lists, or missing-node markers.

### 12.3. No crashes on incomplete ASTs

Visitors, validators, and content assist may be invoked on a partial AST. Unit tests should confirm they handle missing data states without unexpected exceptions.

### 12.4. Error recovery must not corrupt adjacent nodes

An error in one declaration should not cause the parser to lose all subsequent declarations if the grammar has a recovery strategy. Tests should place an error between two valid constructs and verify the subsequent node is still built.

## 13. Syntactic Sugar and Desugaring

Syntactic sugar is a convenient syntax transformed into a simpler core representation.

Example if the DSL allows:

~~~text
x += 1
~~~

Desugaring may produce:

~~~text
x = x + 1
~~~

### 13.1. Checking before and after desugaring

Raw ASTs from the parser and normalized ASTs can be tested separately. Each stage has a different contract.

### 13.2. Semantics must be preserved

Desugaring must not change evaluation order or evaluation count of expressions. For example, if the target has side effects, rewrites must avoid evaluating it twice.

### 13.3. Source origin

Newly created nodes should retain origin mapping so diagnostics on core nodes can show the original syntactic sugar location.

### 13.4. Idempotence

Some normalization passes should be idempotent: running them again must not keep altering the tree. This can be verified by serializing or structurally comparing after one and two runs.

## 14. AST Visitors and Tree Traversal

The visitor pattern is a common way to traverse an AST by node type.

Conceptual interface example:

~~~java
interface AstVisitor<R> {
    R visitProgram(Program node);
    R visitFunction(FunctionDeclaration node);
    R visitBinary(BinaryExpression node);
    R visitLiteral(LiteralExpression node);
}
~~~

### 14.1. Visitor coverage

When adding a new node type, visitors need explicit handling. Tests can build a fixture containing every node type or use an exhaustive visitor to detect unhandled cases.

### 14.2. Traversal order

Pre-order, post-order, and in-order traversals have different meanings. Tests must confirm traversal follows the contract, especially when consumers depend on order to build output.

### 14.3. Short-circuit traversal

A visitor may stop when it finds a matching node. Tests should verify callbacks stop being invoked once the visitor requests termination.

### 14.4. Null/optional children

Visitors must handle missing optional bodies, else branches, or initializers. Testing partial ASTs ensures traversals do not dereference null.

### 14.5. Parent traversal

If a visitor can walk up to parents, prevent infinite loops when the structure contains shared nodes or parent pointers.

## 15. AST Transformations

A compiler may transform the AST across multiple passes: desugaring, constant folding, normalization, lowering, or instrumentation.

Constant folding example:

~~~text
2 * (3 + 4)
~~~

May be transformed into:

~~~text
14
~~~

### 15.1. Structural assertions

After transformation, tests check node types, values, child counts, and invariants. Do not only check output text because serializers can mask structural bugs.

### 15.2. Preserving source mapping

Transformations should preserve source origins for replaced nodes. Diagnostics after optimization still need to point back to DSL source.

### 15.3. Preserving semantics

Tests can compare evaluation of the AST before and after transformation on sample inputs. For pure expressions, results must be equivalent.

### 15.4. Transformation ordering

Passes can depend on one another. For example, desugaring needs to run before type lowering. Integration tests must confirm the pipeline runs passes in the right order.

### 15.5. Immutable and mutable ASTs

If the AST is immutable, transformations typically return a new tree; if mutable, check that mutations do not corrupt shared nodes. Tests must follow the chosen ownership model.

## 16. Snapshot/Golden Tests

Snapshot tests serialize the AST into a readable format and compare it with an expected file.

Example snapshot:

~~~text
Program
  VariableDeclaration
    name: answer
    initializer:
      IntegerLiteral
        value: 42
~~~

### 16.1. Advantages

- Easy to see the whole tree.
- Diffs reveal structural changes.
- Useful when refactoring grammars or AST models.
- Allows storing many fixtures without writing long assertions.

### 16.2. Limitations

- Snapshots may change due to formatting or unimportant node metadata.
- Long expected outputs are hard to review.
- Tests may accept wrong changes if snapshots are updated mechanically.
- Hard to express general invariants via text comparison alone.

### 16.3. Normalizing snapshots

Strip unstable data such as absolute paths, random IDs, or timestamps if not part of the contract. Retain source ranges when those are under test.

### 16.4. Reviewing snapshot changes

When updating a snapshot, reviewers must understand why the tree changed: new grammar, new semantics, or regression. Never automatically accept every snapshot diff.

## 17. Structural Assertions

Structural assertions verify individual parts of the AST through a type-safe API.

Pseudocode example:

~~~java
Program program = parser.parse("let answer = 42");

assertThat(program.declarations()).hasSize(1);

VariableDeclaration declaration =
    (VariableDeclaration) program.declarations().get(0);

assertThat(declaration.name()).isEqualTo("answer");
assertThat(declaration.initializer())
    .isInstanceOf(IntegerLiteral.class);

IntegerLiteral literal =
    (IntegerLiteral) declaration.initializer();

assertThat(literal.value()).isEqualTo(42);
~~~

### 17.1. Assert node type before casting

Tests should assert type before casting so failure messages are informative. If the language or test framework supports typed accessors, prefer them.

### 17.2. Assert child order

Use list assertions to confirm statement/declaration order. Do not convert lists to sets when order is meaningful.

### 17.3. Assert absence

Checking that a node does not exist is also important, such as verifying punctuation tokens do not become semantic nodes or a declaration is not duplicated.

### 17.4. Assert source ranges

Compare offsets/ranges against expected positions from the fixture. Create helpers to translate line/column positions and test encoding consistently.

## 18. Property-Based Testing for ASTs

Property-based testing generates numerous inputs via generators and checks invariants instead of relying solely on fixed fixtures.

Useful properties:

- Every child node has a type permitted by the grammar.
- The tree has no cycles if the model requires a tree.
- Serializing then reparsing preserves structure per supported semantics.
- Every source range lies within source bounds.
- Declaration lists preserve source order if required by contract.
- Visitors can traverse the entire tree without crashing.
- Desugaring preserves evaluation results for pure expressions.
- Node IDs do not collide within scopes requiring uniqueness.

### 18.1. AST generators

You can generate valid ASTs first and serialize them into DSL source. Reparse the source and compare structures. This exercises the parser across many nested forms.

### 18.2. Bounded depth

Generators need expression/block depth limits to avoid overly large inputs and slow tests. Depth can be stepped across levels to test recursion.

### 18.3. Shrinking

When a property fails, shrinking finds a smaller input still reproducing the bug. A 200-node expression can shrink down to `a + b * c`, clarifying a precedence bug.

### 18.4. Deterministic seeds

Log the seed when a test fails so it can be reproduced. CI should save the seed and minimized input in failure artifacts.

## 19. Fuzz Testing the Parser and AST Builder

Fuzz testing feeds random or mutated inputs to the parser to detect crashes, hangs, stack overflows, and memory bugs.

Techniques:

- Mutation-based fuzzing: swap tokens, drop delimiters, insert characters.
- Grammar-based fuzzing: generate source from the grammar then mutate slightly.
- Coverage-guided fuzzing: prioritize inputs reaching new code paths.
- Differential fuzzing: compare different parsers or implementations if available.

### 19.1. Fuzzing invalid inputs

Syntactically invalid inputs must still be handled safely. The parser should not crash or hang infinitely on long delimiter chains, unknown tokens, or deep nesting.

### 19.2. Fuzzing Unicode

Test combining characters, surrogate pairs, encoding-invalid sequences, and Unicode identifiers if supported by the DSL.

### 19.3. Resource limits

Bound input size, nesting depth, and parse time. Fuzz tests can uncover denial-of-service issues from excessive recursion or backtracking.

### 19.4. Regression corpus

Every input that once crashed the parser should be saved as a regression fixture after fixing the bug.

## 20. Round-Trip and Serialization Tests

Some DSLs need to serialize an AST back to source and reparse it.

~~~text
source
  -> parse
  -> AST
  -> serialize
  -> source2
  -> parse
  -> AST2
~~~

### 20.1. Structural round-trip

If the serializer normalizes formatting, `source2` does not need to match the original source byte-for-byte. What matters is that `AST2` is equivalent to `AST` under supported semantics.

### 20.2. Comment preservation

If the serializer must preserve comments, tests need to confirm comments and their relative positions are not lost. If the AST discards comments, test the separate node/trivia model.

### 20.3. Canonical formatting

If the serializer produces a canonical form, verify that serializing a second time leaves output unchanged. This is formatting idempotence.

### 20.4. Unsupported constructs

If the AST contains a node that cannot be serialized, the serializer must report a clear error rather than emitting invalid source or silently dropping the node.

## 21. ASTs and Semantic Analysis

The semantic analyzer typically traverses the AST to resolve symbols, check types, and emit diagnostics. Some tests verify the AST carries sufficient information for these stages.

Example:

~~~text
let price: Money = 100
~~~

The AST may be syntactically valid, while the type checker detects that a numeric literal is incompatible with `Money` if the DSL lacks implicit conversion.

### 21.1. Keeping test boundaries clear

AST tests verify nodes and fields are parsed properly. Semantic tests verify names resolve, types are valid, and domain rules hold. Separating them clarifies whether a bug lies in the parser or analyzer.

### 21.2. AST annotations

If semantic passes attach symbol or type metadata onto nodes, test the lifecycle: metadata is created, invalidated, and updated when source changes.

### 21.3. Unresolved references

An AST may still contain unresolved `Reference` nodes. Do not treat unresolved symbols as parser failures when linking runs in a later pass.

### 21.4. Error-tolerant analysis

Editors may run semantic analysis on partial ASTs. Tests must confirm the analyzer skips or reports appropriate errors when nodes lack children.

## 22. Incremental Parsing and AST Updates

IDEs usually do not reparse an entire project from scratch on every character typed. Incremental parsers can update part of the AST when a document changes.

### 22.1. Document versions

The AST must be tied to the version of the source snapshot. Diagnostics or semantic results from an older version must not be applied mistakenly to a newer version.

### 22.2. Node identity

Some editors need to preserve the identity of unchanged nodes to maintain selections, outlines, or caches. Incremental parsers may reuse nodes; tests must confirm reuse rules if part of the contract.

### 22.3. Edit locality

An edit inside function `A` should not discard node identities or metadata of function `B` if the implementation promises reuse. Multi-declaration fixtures can verify this.

### 22.4. Invalidation

Changing one declaration can affect symbol references across multiple files. AST updates and semantic cache invalidation are two distinct layers; tests must separate parser updates from downstream reanalysis.

### 22.5. Concurrent edits

If an older parse task completes after a newer task, stale results must not overwrite the newer AST. Tests can use a controlled executor to simulate completion order.

## 23. Testing ASTs in Frameworks and DSL Models

Frameworks like Xtext can generate EMF models from grammars. AST tests then inspect `EObject`, containment references, attributes, and cross-reference nodes per the model contract.

Conceptual model example:

~~~text
Workflow
├── name: EString
└── steps: Step[*]

CallStep
├── operation: Operation [cross-reference]
└── arguments: Expression[*]
~~~

### 23.1. Containment

Verify child objects belong to the right containment feature and container pointers are consistent.

### 23.2. Cross-references

The parser may create proxies or reference nodes before linking. AST/model tests must distinguish parsed structure from resolved `EObject`s.

### 23.3. EMF resources

If the DSL uses `Resource`, tests should check URIs, resource contents, diagnostics, and resource sets when importing multiple files.

### 23.4. Generated model code

Do not modify generated models just to make tests pass. Tests must use the metamodel/generated classes produced from the grammar or Ecore source.

## 24. Test Organization and Test Helpers

A strong AST test suite should have a clean layout and reusable helpers.

Directory example:

~~~text
src/test/
├── parser/
│   ├── declarations/
│   ├── expressions/
│   ├── statements/
│   └── error-recovery/
├── ast/
│   ├── structure/
│   ├── source-ranges/
│   ├── visitors/
│   └── transformations/
├── fixtures/
│   ├── valid/
│   └── invalid/
└── support/
    ├── AstAssertions
    ├── AstSnapshot
    └── SourcePositionHelper
~~~

### 24.1. Parse helpers

Helpers can parse source and return the AST root while reporting diagnostics on invalid input. When testing invalid input, helpers should allow inspecting partial results.

### 24.2. AST assertion libraries

Build assertions such as `hasNodeType`, `hasName`, `hasChildAt`, `hasRange`, or `matchesSnapshot`. Helpers should produce failure messages identifying the failing node's path in the tree.

### 24.3. Path notation

Paths like `Program.declarations[0].body.statements[1]` help pinpoint the failing node without printing the entire AST.

### 24.4. Fixture utilities

If fixtures use files, helpers should normalize encodings and line endings. Avoid depending on current working directory or absolute paths on developer machines.

### 24.5. Test isolation

Parser state, symbol caches, and global registries must not leak between tests. Each test needs an isolated resource context or explicit state reset per contract.

## 25. Comprehensive Example: Testing an Expression's AST

Source:

~~~text
let result = a + b * (c - 2)
~~~

Tests can verify:

1. Root is `Program`.
2. There is one `VariableDeclaration` named `result`.
3. Initializer is `AddExpression`.
4. Left operand of `Add` is `Identifier` `a`.
5. Right operand is `MultiplyExpression`.
6. Left operand of `Multiply` is `Identifier` `b`.
7. Right operand is `SubtractExpression`.
8. Left operand of `Subtract` is `Identifier` `c`.
9. Right operand is `IntegerLiteral` with value `2`.
10. Source ranges of nested nodes lie within the source and cover the right tokens/constructs per contract.

Illustrative snapshot:

~~~text
Program
└── VariableDeclaration(name="result")
    └── Add
        ├── Identifier("a")
        └── Multiply
            ├── Identifier("b")
            └── Subtract
                ├── Identifier("c")
                └── IntegerLiteral(2)
~~~

## 26. Comprehensive Example: Java Test

The following pseudocode illustrates checking AST structure. Actual APIs depend on the project's parser and assertion framework.

~~~java
@Test
void multiplicationBindsMoreTightlyThanAddition() {
    Program program = parser.parse(
        "let result = a + b * c"
    );

    assertThat(program.declarations()).hasSize(1);

    VariableDeclaration declaration =
        (VariableDeclaration) program.declarations().get(0);

    assertThat(declaration.name()).isEqualTo("result");

    BinaryExpression add =
        (BinaryExpression) declaration.initializer();

    assertThat(add.operator()).isEqualTo(Operator.ADD);
    assertThat(add.left()).isInstanceOf(Identifier.class);

    BinaryExpression multiply =
        (BinaryExpression) add.right();

    assertThat(multiply.operator()).isEqualTo(Operator.MULTIPLY);
    assertThat(((Identifier) multiply.left()).name()).isEqualTo("b");
    assertThat(((Identifier) multiply.right()).name()).isEqualTo("c");
}
~~~

The key point is that the test asserts grouping structure rather than merely asserting that the parser reported no errors.

## 27. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Checking only error-free parsing | Structurally wrong ASTs pass tests | Assert node types and relationships |
| Using only snapshots | Diffs are hard to interpret or wrong changes get accepted | Combine with structural assertions |
| Not testing precedence | Expressions group wrongly | Fixtures for every precedence pair |
| Not testing associativity | Wrong ASTs on operator chains | Test left/right associativity |
| Ignoring source ranges | Diagnostics and editor highlights drift | Test offsets, line/column, and Unicode |
| Not testing partial ASTs | IDE crashes while user types | Test error recovery and missing nodes |
| Using overly large fixtures | Hard to pinpoint failure cause | Small fixtures plus select integration cases |
| Not checking parent-child links | Nodes attached wrongly or duplicated | Check containment and parent pointers |
| Not testing transformations | Desugaring alters semantics | Structural and equivalence tests |
| Not saving fuzz regressions | Old parser bugs reappear | Add minimized inputs to corpus |
| Using absolute paths in snapshots | Machine-dependent tests | Normalize URIs/paths |
| Sharing parser state across tests | Execution-order dependent results | Isolate resources and reset caches |
| Ignoring Unicode | Ranges wrong on real text | Add Unicode fixtures and encoding tests |

## 28. AST Testing Design Principles

When building an AST test suite, the following principles apply:

1. **Define the AST contract.** Document root, node types, fields, containment, and source mapping.
2. **Verify concrete structure.** Assert node types, operands, child order, and parent relations.
3. **Cover precedence and associativity.** Especially for expressions with multiple operators.
4. **Test literals and identifiers.** Check decoded values, formats, and qualified names.
5. **Verify source spans.** Include Unicode, multiline constructs, and end-exclusive/inclusive conventions.
6. **Separate parsing from semantic analysis.** Know whether a test verifies syntax or name/type resolution.
7. **Test error recovery.** Partial ASTs must be safe for editors and tooling if supported by the framework.
8. **Combine snapshots and assertions.** Snapshots aid visibility; assertions enforce exact invariants.
9. **Use property-based and fuzz testing.** Find deeply nested inputs and edge cases beyond handwritten fixtures.
10. **Verify transformations.** Preserve semantics and source origins.
11. **Test incremental behavior.** Check versions, reuse, and invalidation if the IDE depends on them.
12. **Isolate test state.** Avoid shared caches or resources making tests non-deterministic.
13. **Retain regression fixtures.** Every fixed AST bug should have a reproducing test.
14. **Keep tests readable.** Failure messages should identify the path and expected/actual nodes.

## 29. Conclusion

AST testing confirms that DSL text is transformed into a syntax tree matching the defined grammar and structural semantics. A reliable test suite checks the root, node types, parent-child relationships, ordering, precedence, associativity, literals, identifiers, and source ranges. For modern editors and compilers, it must also test partial ASTs, visitors, transformations, serialization, and incremental updates.

Structural assertions verify individual nodes accurately; snapshots provide visibility across the whole tree; property-based and fuzz tests broaden input coverage; regression fixtures preserve previously discovered bugs. Separating AST tests from semantic tests pinpoints failures to the right layer, while integration tests confirm downstream stages consume the tree as expected.

When the AST contract is systematically tested, grammar or parser changes carry far less risk of silently corrupting structure. That creates a solid foundation for name resolution, type checking, refactoring, code generation, and the DSL editor experience.
