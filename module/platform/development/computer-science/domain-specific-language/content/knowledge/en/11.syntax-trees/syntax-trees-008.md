# Visitors and Listeners

## 1. Why Are Visitors and Listeners Needed When Processing Syntax Trees?

When a Domain-Specific Language (DSL) is parsed, the parser usually generates a tree structure to represent source content. That structure can be a **parse tree** reflecting grammar productions or an **Abstract Syntax Tree (AST)** focusing on program meaning.

Once the tree is built, the system needs to perform many tasks:

- Evaluate expression values.
- Check types and business rules.
- Collect variable, function, type, or declaration names.
- Build symbol tables and check scopes.
- Transform the tree into an intermediate representation.
- Generate source code, SQL, or configuration.
- Pretty-print the DSL in a uniform format.
- Locate and explain errors.

If each task traverses the tree in its own ad-hoc way, code easily duplicates, becomes hard to maintain, and may handle node kinds inconsistently. **Visitor** and **Listener** are two patterns for organizing tree traversal, separating tree structure from the operations performed on the tree.

The two patterns have similar goals yet differ in control flow:

- A Visitor usually lets the operation explicitly call the corresponding method for each node and receive a return value.
- A Listener usually receives callbacks when a walker enters or exits a node; a walker controls traversal order.

In the ANTLR ecosystem, both approaches are commonly provided for parse trees. In hand-built Java ASTs, Visitor is also a frequent object-oriented design pattern.

## 2. Parse Trees and ASTs Before Choosing a Traversal Approach

Visitors or Listeners do not replace parsers. They operate after the parser has produced the tree structure.

### 2.1 Parse Tree

A parse tree shows how a token sequence matches the grammar. Nodes typically correspond to rules or syntactic constructs.

Grammar example:

~~~text
expression
    : expression '+' term
    | term
    ;

term
    : NUMBER
    ;
~~~

With input:

~~~text
1 + 2
~~~

The parse tree may hold nodes for the expression rule, term rule, plus token, and number tokens. This structure is useful when needing to know exactly what the user wrote and which syntax was applied.

### 2.2 Abstract Syntax Tree

An AST removes many syntactic details unnecessary for semantic processing steps. The same expression above can be represented as:

~~~text
Add
├── Number(1)
└── Number(2)
~~~

The AST focuses on addition and the two operands. It does not necessarily keep parentheses, delimiters, or every intermediate grammar node.

### 2.3 Which Tree Should Be Traversed?

| Need | Typically suitable structure |
|---|---|
| Reporting syntax errors by exact rule and token | Parse tree |
| Collecting info from parser callbacks | Parse tree |
| Evaluating or checking normalized expressions | AST |
| Generating code by domain concepts | AST or IR |
| Reprinting exact source form | Parse tree with tokens and source locations |
| Grammar-independent semantic analysis | AST or IR |

A pipeline often uses the parse tree to build an AST, then uses Visitors on the AST for semantic analysis, optimization, or code generation. However, small DSLs can operate directly on the parse tree if the grammar structure is suitable.

## 3. What Is the Visitor Pattern?

Visitor is a design pattern allowing operations on a node structure to be defined without placing all logic for each operation inside the node classes themselves.

A Visitor usually has:

1. An interface or abstract class declaring a processing method for each node kind.
2. Nodes providing an accept method to invoke the right Visitor method.
3. A concrete Visitor class implementing the desired operation.
4. A return value that can be a computed result, new model, code string, or analysis object.

Dispatch flow:

~~~text
node.accept(visitor)
       |
       v
visitor.visitAdd(node)
       |
       +--> traverse left operand
       |
       +--> traverse right operand
       |
       v
    return result
~~~

Visitor is typically suitable when there is a relatively stable set of nodes yet many different operations needed over them.

## 4. Simple Visitor Implementation in Java

Suppose the DSL's AST has numeric expressions:

~~~java
interface Expression {
    <R> R accept(ExpressionVisitor<R> visitor);
}

interface ExpressionVisitor<R> {
    R visitNumber(NumberExpression expression);
    R visitAdd(AddExpression expression);
    R visitMultiply(MultiplyExpression expression);
}
~~~

The nodes:

~~~java
final class NumberExpression implements Expression {
    private final int value;

    NumberExpression(int value) {
        this.value = value;
    }

    int value() {
        return value;
    }

    @Override
    public <R> R accept(ExpressionVisitor<R> visitor) {
        return visitor.visitNumber(this);
    }
}

final class AddExpression implements Expression {
    private final Expression left;
    private final Expression right;

    AddExpression(Expression left, Expression right) {
        this.left = left;
        this.right = right;
    }

    Expression left() {
        return left;
    }

    Expression right() {
        return right;
    }

    @Override
    public <R> R accept(ExpressionVisitor<R> visitor) {
        return visitor.visitAdd(this);
    }
}

final class MultiplyExpression implements Expression {
    private final Expression left;
    private final Expression right;

    MultiplyExpression(Expression left, Expression right) {
        this.left = left;
        this.right = right;
    }

    Expression left() {
        return left;
    }

    Expression right() {
        return right;
    }

    @Override
    public <R> R accept(ExpressionVisitor<R> visitor) {
        return visitor.visitMultiply(this);
    }
}
~~~

The key point is that each node delegates control to the Visitor method matching its node type. The Visitor does not need to manually check the type of each node with chains of if or instanceof.

### 4.1 Evaluation Visitor

We can implement a Visitor returning an Integer:

~~~java
final class EvaluationVisitor implements ExpressionVisitor<Integer> {
    @Override
    public Integer visitNumber(NumberExpression expression) {
        return expression.value();
    }

    @Override
    public Integer visitAdd(AddExpression expression) {
        int left = expression.left().accept(this);
        int right = expression.right().accept(this);
        return left + right;
    }

    @Override
    public Integer visitMultiply(MultiplyExpression expression) {
        int left = expression.left().accept(this);
        int right = expression.right().accept(this);
        return left * right;
    }
}
~~~

Usage:

~~~java
Expression expression = new MultiplyExpression(
    new AddExpression(
        new NumberExpression(1),
        new NumberExpression(2)
    ),
    new NumberExpression(3)
);

int result = expression.accept(new EvaluationVisitor());
// result = 9
~~~

The Visitor controls how child node results are combined. For an addition node, it traverses left and right and adds the two results. For a multiplication node, it multiplies the two results.

### 4.2 String-Generating Visitor

Another operation on the same AST can produce a textual expression:

~~~java
final class PrintVisitor implements ExpressionVisitor<String> {
    @Override
    public String visitNumber(NumberExpression expression) {
        return Integer.toString(expression.value());
    }

    @Override
    public String visitAdd(AddExpression expression) {
        String left = expression.left().accept(this);
        String right = expression.right().accept(this);
        return "(" + left + " + " + right + ")";
    }

    @Override
    public String visitMultiply(MultiplyExpression expression) {
        String left = expression.left().accept(this);
        String right = expression.right().accept(this);
        return "(" + left + " * " + right + ")";
    }
}
~~~

With the exact same tree, EvaluationVisitor returns a numeric result, while PrintVisitor returns a string. The AST structure does not need to know about calculations or formatting.

### 4.3 Information-Collecting Visitor

Not every Visitor returns a simple value. A Visitor can update a collection or a result object:

~~~java
final class NodeCountVisitor implements ExpressionVisitor<Integer> {
    @Override
    public Integer visitNumber(NumberExpression expression) {
        return 1;
    }

    @Override
    public Integer visitAdd(AddExpression expression) {
        return 1
            + expression.left().accept(this)
            + expression.right().accept(this);
    }

    @Override
    public Integer visitMultiply(MultiplyExpression expression) {
        return 1
            + expression.left().accept(this)
            + expression.right().accept(this);
    }
}
~~~

This Visitor counts nodes in the tree. Other operations can collect identifiers, literal counts, operator kinds, or metadata.

## 5. Visitors with Result Types and Void Visitors

In Java, generic Visitors allow specifying the result type:

~~~java
interface AstVisitor<R> {
    R visitNumber(NumberExpression node);
    R visitAdd(AddExpression node);
}
~~~

For example:

- An evaluator uses AstVisitor<Integer> or a domain result type.
- A printer uses AstVisitor<String>.
- A validator can use AstVisitor<List<Diagnostic>>.
- A code generator can use AstVisitor<GeneratedCode>.

If an operation needs multiple results, a dedicated result class can be used instead of tuples or scattered mutable variables:

~~~java
record AnalysisResult(
    Type inferredType,
    List<Diagnostic> diagnostics
) {}
~~~

A Visitor returning no value can also be represented with Void or an interface with void methods. When using Void, each method usually returns null; in Java, a dedicated interface can be easier to read if the operation has no return value.

Choose a result type that clearly reflects the Visitor's responsibility. Avoid using Object for every operation when generics let the compiler check types.

## 6. Traversal Order and Control in Visitors

Visitors usually explicitly decide how child nodes are traversed. This differs from walker-based Listeners.

### 6.1 Pre-order

Pre-order processes the parent node first, then child nodes:

~~~java
Result visitAdd(AddExpression node) {
    before(node);
    Result left = node.left().accept(this);
    Result right = node.right().accept(this);
    return combine(node, left, right);
}
~~~

This order is useful when needing to check or set up state before descending down the tree.

### 6.2 Post-order

Post-order processes child nodes first and then aggregates at the parent node. For example, an evaluator usually needs values of both operands before performing addition.

~~~java
Result visitAdd(AddExpression node) {
    Result left = node.left().accept(this);
    Result right = node.right().accept(this);
    return add(left, right);
}
~~~

### 6.3 Stopping or Skipping a Branch

Because the Visitor actively calls child nodes, it can:

- Skip traversing a branch when unnecessary.
- Traverse only one branch conditionally.
- Stop by returning an early result or throwing a designed control exception.
- Traverse in an order different from the order stored in the node if semantics allow.

For example, an evaluator can short-circuit an AND expression: if the left side is false, evaluating the right side is unnecessary. This is a major reason to let a Visitor control traversal rather than always visiting every node.

## 7. Visitors in ASTs with Many Node Kinds

Real-world DSL ASTs usually have many node groups:

- Expression: literals, identifiers, calls, binary operations.
- Statement: assignments, conditionals, loops, or actions.
- Declaration: variables, functions, policies, rules.
- Type: primitives, collections, domain-specific types.
- Metadata: annotations, comments, or source locations.

As node count grows, the Visitor interface needs corresponding methods or a fallback strategy.

For example:

~~~java
interface DslVisitor<R> {
    R visitLiteral(LiteralExpression node);
    R visitName(NameExpression node);
    R visitCall(CallExpression node);
    R visitBinary(BinaryExpression node);
    R visitRule(RuleDeclaration node);
    R visitPolicy(PolicyDeclaration node);
}
~~~

A new node usually requires updating the interface and concrete Visitors. This can create extra work when the AST changes, yet also helps the compiler catch which operations have not handled the new node if there is no default implementation.

### 7.1 Default Methods and Fallbacks

Default methods can be provided:

~~~java
interface DslVisitor<R> {
    R visitLiteral(LiteralExpression node);
    R visitBinary(BinaryExpression node);

    default R visitUnknown(AstNode node) {
        throw new UnsupportedOperationException(
            "Unsupported node: " + node.getClass().getSimpleName()
        );
    }
}
~~~

Fallbacks reduce initial boilerplate yet can hide forgotten handling of new nodes. For critical steps like semantic analysis or code generation, unsupported behavior should be surfaced explicitly.

### 7.2 General Visitors vs. Grouped Visitors

For large ASTs, visitors can be split by responsibility:

- ExpressionVisitor handles expressions.
- StatementVisitor handles statements.
- DeclarationVisitor handles declarations.
- TypeVisitor handles types.

Splitting keeps interfaces readable and prevents a single class from having to know every construct. However, avoid creating too many tiny interfaces that complicate coordination and passing results.

## 8. What Is the Listener Pattern?

Listener is a way to process a tree via callbacks invoked as a walker passes through nodes. A Listener typically provides two events:

- **Enter:** the walker just entered a node or context.
- **Exit:** the walker finished processing child nodes and is about to leave the node.

With a tree:

~~~text
Add
├── Number(1)
└── Multiply
    ├── Number(2)
    └── Number(3)
~~~

A depth-first callback order might be:

~~~text
enter Add
  enter Number(1)
  exit Number(1)
  enter Multiply
    enter Number(2)
    exit Number(2)
    enter Number(3)
    exit Number(3)
  exit Multiply
exit Add
~~~

Listeners usually do not recursively invoke child nodes themselves. The walker is responsible for traversing the tree and firing callbacks in order. The Listener reacts to events by updating state, collecting data, or building another structure.

## 9. Listeners in ANTLR

ANTLR can generate a Listener interface and BaseListener from a grammar. Each parser rule usually has corresponding enterRule and exitRule callbacks.

Grammar example:

~~~text
grammar Calc;

program
    : expression EOF
    ;

expression
    : expression op=('*' | '/') expression
    | expression op=('+' | '-') expression
    | NUMBER
    ;

NUMBER
    : [0-9]+
    ;

WS
    : [ \\t\\r\\n]+ -> skip
    ;
~~~

This is an illustrative grammar for a parser supporting direct left recursion and precedence. For real grammars, check how the tool handles operator order and the ANTLR version in use.

After code generation, BaseListener can be extended:

~~~java
final class TraceListener extends CalcBaseListener {
    @Override
    public void enterExpression(CalcParser.ExpressionContext ctx) {
        System.out.println("enter expression");
    }

    @Override
    public void exitExpression(CalcParser.ExpressionContext ctx) {
        System.out.println("exit expression");
    }
}
~~~

The walker drives the process:

~~~java
CalcLexer lexer = new CalcLexer(CharStreams.fromString("1 + 2 * 3"));
CommonTokenStream tokens = new CommonTokenStream(lexer);
CalcParser parser = new CalcParser(tokens);

CalcParser.ProgramContext tree = parser.program();

TraceListener listener = new TraceListener();
ParseTreeWalker.DEFAULT.walk(listener, tree);
~~~

CalcLexer, CalcParser, and CalcBaseListener are generated by ANTLR from the grammar. The example assumes the project is configured with the corresponding ANTLR plugin and runtime.

## 10. Using Listeners to Build an AST

A common application of Listeners is converting a parse tree into an AST. Because the walker traverses depth-first, the listener can store results of child nodes and combine them when receiving the exit callback of the parent node.

### 10.1 Idea Using a Stack

Suppose the grammar has expressions with numbers and addition. When entering or exiting nodes:

1. On encountering a numeric literal, create a NumberExpression.
2. Push the corresponding expression node onto the stack.
3. Upon completing an operation, pop child nodes in the right order and create the parent node.
4. Push the parent node back onto the stack.

For complex expressions, rely on context structure and the production's operand count to retrieve the exact nodes. Do not assume every rule has exactly two child nodes.

### 10.2 Example Listener Building an AST on Exit Callbacks

A simple example with a grammar having only addition:

~~~text
grammar SimpleCalc;

program
    : expression EOF
    ;

expression
    : expression '+' NUMBER
    | NUMBER
    ;

NUMBER
    : [0-9]+
    ;

WS
    : [ \\t\\r\\n]+ -> skip
    ;
~~~

The Listener can store results per context:

~~~java
final class AstBuilder extends SimpleCalcBaseListener {
    private final Map<ParserRuleContext, Expression> values =
        new IdentityHashMap<>();

    @Override
    public void exitExpression(
        SimpleCalcParser.ExpressionContext ctx
    ) {
        if (ctx.NUMBER() != null) {
            int value = Integer.parseInt(ctx.NUMBER().getText());
            values.put(ctx, new NumberExpression(value));
            return;
        }

        Expression left = values.get(ctx.expression());
        int rightValue = Integer.parseInt(ctx.NUMBER().getText());
        Expression right = new NumberExpression(rightValue);

        values.put(ctx, new AddExpression(left, right));
    }

    Expression result(SimpleCalcParser.ProgramContext program) {
        return values.get(program.expression());
    }
}
~~~

With left-recursive grammars, ANTLR can generate nested context structures per expansion. The child context's exit callback fires before the parent context's exit callback, so child values are already available for lookup.

This is an illustrative example for a tiny grammar. In real applications, a context stack, context-keyed map, or visitor can be used to fetch child results. Parse errors, contexts missing nodes, and invalid tokens must be handled explicitly.

### 10.3 Using Listeners to Collect Declarations

Listeners are also convenient for a single pass collecting information:

~~~java
final class DeclarationCollector extends MyDslBaseListener {
    private final Set<String> names = new LinkedHashSet<>();

    @Override
    public void exitVariableDeclaration(
        MyDslParser.VariableDeclarationContext ctx
    ) {
        names.add(ctx.ID().getText());
    }

    Set<String> names() {
        return Set.copyOf(names);
    }
}
~~~

Once the walker finishes, the names set holds all declared variable names. With nested scopes, a single Set may not suffice; a stack of scopes or a structured symbol table is needed.

## 11. Listeners and State Management

Because Listeners react to events, state is typically stored inside the Listener object.

Examples:

- A stack representing the current scope.
- A map storing context results.
- A list storing diagnostics.
- Counters tracking node count or depth.
- Accumulators building an AST or IR.

### 11.1 Stack for Nested Scopes

Suppose a DSL has blocks:

~~~text
scope "outer" {
  let customer = ...
  scope "inner" {
    let order = ...
  }
}
~~~

The Listener can push a scope on enter and pop it on exit:

~~~java
final class ScopeListener extends MyDslBaseListener {
    private final Deque<Scope> scopes = new ArrayDeque<>();

    @Override
    public void enterBlock(MyDslParser.BlockContext ctx) {
        scopes.push(new Scope(currentScope()));
    }

    @Override
    public void exitBlock(MyDslParser.BlockContext ctx) {
        scopes.pop();
    }

    private Scope currentScope() {
        return scopes.peek();
    }
}
~~~

This is a conceptual skeleton. A root scope must be created before walking, duplicate declarations handled, and errors reported when referencing nonexistent names. If a scope is pushed on enter, every declaration inside the block must be added to the current scope.

### 11.2 Be Careful with Reused State

A Listener typically holds mutable state. If the same instance is reused across multiple walks without resetting, data from a previous run can corrupt the next run.

Options include:

- Creating a new Listener for each analysis run.
- Providing a controlled reset method.
- Passing a separate result context for each walk.

Do not use the same Listener concurrently from multiple threads unless all state and operations are designed thread-safe. Usually, creating a fresh instance per parse is clearer and safer.

## 12. Comparing Visitor and Listener

| Criterion | Visitor | Listener |
|---|---|---|
| Traversal control | Visitor or node explicitly calls child nodes | Walker controls callback ordering |
| Processing style | Visit method for each node kind | Enter/exit callbacks for each rule or node |
| Return values | Usually has an explicit result type | Usually accumulated via state or context |
| Skipping branches | Actively avoids calling child nodes | Depends on walker control capabilities or custom mechanisms |
| Short-circuiting | Natural when Visitor controls traversal | Needs state flags or a custom walker |
| State | Can be passed via parameters or stored in Visitor | Usually stored in Listener and stacks |
| Best suited for | Evaluating, transforming, printing, code generation | Observing events, collecting, enter/exit processing |
| Traversed structure | AST or parse tree | Usually parse tree in parser generators |
| Grammar dependency | Depends on AST design; ANTLR visitors depend on rule contexts | Listeners generated from grammar tie directly to rules |

There is no rule that Visitor is always better than Listener or vice versa. Choose based on result types, level of traversal control, state management, and the tree type to process.

## 13. Visitors and Listeners in ANTLR

ANTLR can generate both API forms from the same grammar if visitor generation is enabled.

### 13.1 Listener

Listeners have enter and exit callbacks. A ParseTreeWalker traverses the tree and invokes callbacks:

~~~java
ParseTreeWalker.DEFAULT.walk(listener, tree);
~~~

Listeners do not need to call child-traversal methods themselves. If computing a result bottom-up from children to parents, results of child contexts can be stored in a map or stack and aggregated in the exit callback.

### 13.2 Visitor

ANTLR Visitors typically have visit methods corresponding to parser rules. A concrete visitor can return result type R:

~~~java
final class EvalVisitor extends CalcBaseVisitor<Integer> {
    @Override
    public Integer visitProgram(CalcParser.ProgramContext ctx) {
        return visit(ctx.expression());
    }

    @Override
    public Integer visitNumber(CalcParser.NumberContext ctx) {
        return Integer.parseInt(ctx.NUMBER().getText());
    }

    @Override
    public Integer visitAdd(CalcParser.AddContext ctx) {
        int left = visit(ctx.left);
        int right = visit(ctx.right);
        return left + right;
    }
}
~~~

Context and field names such as NumberContext, AddContext, left, or right depend on the grammar and ANTLR-generated code. This example only illustrates using a typed visitor.

In ANTLR, some default BaseVisitor classes call visitChildren. When overriding a rule that needs a specific result, check how child results are aggregated; do not assume the default return value is always what you want.

### 13.3 Differences When Walking the Tree

With a Visitor, the author typically calls visit on child nodes:

~~~java
Integer left = visit(ctx.left);
Integer right = visit(ctx.right);
return left + right;
~~~

With a Listener, the walker automatically descends into child nodes and invokes callbacks:

~~~java
@Override
public void enterAdd(CalcParser.AddContext ctx) {
    // Handle upon entering the rule.
}

@Override
public void exitAdd(CalcParser.AddContext ctx) {
    // Handle after child rules have been traversed.
}
~~~

Visitors are convenient when needing to return a result from a branch. Listeners are convenient when observing all enter/exit events without managing recursion manually.

## 14. When Should Visitor Be Used?

Visitor is usually the right choice when:

### 14.1 Computing Results from the Tree

An evaluator needs child node results and combines them at the parent node. Typed Visitors express that relationship directly.

### 14.2 Multiple Operations Are Needed on the Same AST

One AST may be used for type checking, pretty printing, code generation, and optimization. Each operation can be a separate Visitor, keeping logic organized by responsibility.

### 14.3 Controlling Traversal Order Is Needed

A Visitor can traverse conditionally, short-circuit, or skip branches. This matters when a branch does not need evaluation or could cause side effects.

### 14.4 Transforming Trees Is Needed

A Visitor can build a new AST or a new IR from an old AST. For example, constant folding replaces an addition of two literals with a single result literal.

### 14.5 Explicit Result Types Are Desired

Generic Visitors let the compiler verify the return type of each operation. This is helpful in Java when processing steps yield different data types.

## 15. When Should Listener Be Used?

Listener is usually suitable when:

### 15.1 Reacting to Enter/Exit Events Is Needed

Some analyses naturally describe entering and leaving blocks, rules, or declarations. Listeners provide callbacks in that exact order.

### 15.2 Scanning the Tree to Collect Data Is Needed

Collecting declaration names, imports, annotations, or statistics can happen in a single pass. Listeners centralize collection in the corresponding callbacks.

### 15.3 Tracking Nested Scopes Is Needed

Entering a block can push a scope; exiting a block can pop a scope. This callback structure pairs naturally with a stack.

### 15.4 Letting the Walker Manage Traversal Is Preferred

When skipping or altering traversal order is unnecessary, letting ParseTreeWalker drive can make code shorter and easier to read.

### 15.5 Working Directly with ANTLR-Generated Parse Trees

Listeners tie to parser rules and contexts. If the task is observing syntactic structure or collecting data per the grammar, this is a convenient option.

## 16. Can Visitors and Listeners Be Combined?

Yes. A DSL pipeline can use a Listener at the parse tree stage and Visitors at the AST stage:

~~~text
DSL source
    |
    v
Lexer / Parser
    |
    v
Parse tree
    |
    v
Listener
    |
    v
AST
    |
    +--> Type-check Visitor
    |
    +--> Evaluation Visitor
    |
    +--> Pretty-print Visitor
    |
    +--> Code-generation Visitor
~~~

For example:

- A Listener collects declarations and builds the AST structure from the parse tree.
- A Visitor type-checks and returns a Type or list of diagnostics.
- Another Visitor evaluates expressions.
- Another Visitor generates Java or SQL code.

This combination separates responsibilities: the Listener works close to the grammar; Visitors work with a more stable semantic model. However, do not add both just because you can. For small DSLs, one Visitor on the parse tree may suffice; for hand-built ASTs, a Listener may be unnecessary.

## 17. Error Handling in Visitors and Listeners

Errors can occur at multiple stages:

- The parser fails to create a valid parse tree.
- The Listener encounters contexts missing tokens or nodes due to parser recovery.
- The Visitor receives an AST with invalid types or structure.
- The evaluator encounters missing data or undefined operations.
- The code generator encounters an unsupported node.

### 17.1 Retaining Source Locations

Nodes or contexts should keep source spans: file, line, column, start and end positions. Visitors or Listeners can use this info to produce diagnostics.

For example:

~~~java
record Diagnostic(
    String code,
    String message,
    SourceSpan span
) {}
~~~

Do not merely throw a generic exception without indicating the relevant node or source location.

### 17.2 Accumulate Multiple Errors or Stop Immediately?

Validators can usually collect multiple diagnostics in a single pass so users can fix multiple errors at once. Evaluators or code generators may need to stop immediately when encountering a construct that cannot be handled safely.

Choose the policy per stage:

- Validation: usually accumulates errors and warnings.
- Evaluation: can return structured error results.
- Code generation: stops if IR is invalid or target is unsupported.

### 17.3 Parse Trees After Error Recovery

Parsers may attempt recovery and create contexts containing synthetic tokens or missing nodes. Listeners and Visitors must check whether the parser had errors before assuming every context is complete.

A safe approach is skipping semantic processing if parse diagnostics contain fatal errors, or processing only parts known to be valid.

## 18. Performance and Recursion Limits

Visitors and Listeners usually traverse trees depth-first. For typical trees, traversal cost is proportional to node count. However, keep in mind:

- Very deep trees can overflow the call stack when using recursion.
- Listeners storing every context or node in maps can consume significant memory.
- Visitors allocating many intermediate objects can increase allocation overhead.
- A single node may be visited multiple times by different Visitors.
- Keeping the parse tree after creating an AST can increase memory if no longer needed.

If the DSL allows deeply nested expressions or constructs, limit input depth or use iterative traversal with an explicit stack.

Do not optimize prematurely before measuring. For moderate trees, clear recursive code is usually easier to maintain. When handling large files, benchmark on representative data and measure both time and memory.

## 19. Testing Visitors and Listeners

Testing should verify both that callbacks or methods are called properly and that semantic results are right.

### 19.1 Testing Visitors

For an evaluator:

~~~java
@Test
void evaluatesNestedExpression() {
    Expression expression = new MultiplyExpression(
        new AddExpression(
            new NumberExpression(1),
            new NumberExpression(2)
        ),
        new NumberExpression(3)
    );

    int result = expression.accept(new EvaluationVisitor());

    assertEquals(9, result);
}
~~~

Additionally include:

- A test for every node kind.
- Multi-level nested trees.
- Edge cases and error cases.
- Evaluation order when short-circuiting applies.
- New nodes being handled or explicitly rejected.

### 19.2 Testing Listeners

A Listener recording an event sequence can be used:

~~~java
final class EventLogListener extends MyDslBaseListener {
    private final List<String> events = new ArrayList<>();

    @Override
    public void enterBlock(MyDslParser.BlockContext ctx) {
        events.add("enter:block");
    }

    @Override
    public void exitBlock(MyDslParser.BlockContext ctx) {
        events.add("exit:block");
    }

    List<String> events() {
        return List.copyOf(events);
    }
}
~~~

Tests can verify enter/exit ordering on nested inputs. For AST-building Listeners, compare the resulting AST or final evaluation result rather than merely counting callbacks.

### 19.3 Testing Parse Trees and ASTs

Tests should cover:

- Valid inputs producing expected structures.
- Invalid inputs not crashing Listeners or Visitors unexpectedly.
- Source locations preserved accurately.
- ASTs produced by a Listener having the same meaning as reference ASTs.
- Visitors handling all node kinds completely.
- Correct traversal order and result aggregation order.

When the grammar changes, these tests help catch Listeners whose rule names or context structures were altered.

## 20. Common Mistakes

### Using a Visitor Yet Forgetting to Traverse Child Nodes

A visit method might process only the current node and omit child nodes, leaving part of the tree unanalyzed.

**Remedy:** clearly define which methods traverse children directly and which use a visitChildren helper; write tests for nested trees.

### Using a Listener to Return Results Without Managing State

Listeners lack a natural return type like Visitors. Using shared variables without distinguishing contexts can overwrite child results or attach them to the wrong parent node.

**Remedy:** use a stack, context-keyed map, or structured result object; clearly define when to push, pop, and aggregate.

### Assuming Enter and Exit Callbacks Are Equivalent

Enter occurs before visiting child nodes; exit occurs after child nodes have been traversed. Placing aggregation logic in the wrong callback can find child data unready.

**Remedy:** use enter for state setup, and exit for aggregating from children when appropriate.

### Letting a Listener Retain State Across Multiple Parses

Stale data can corrupt results of subsequent runs.

**Remedy:** create a new instance per walk or reset state in a controlled manner.

### Coupling Business Logic Too Tightly to the Parse Tree

Changing the grammar can alter contexts and callbacks, forcing business logic changes.

**Remedy:** consider converting the parse tree into an AST or a more stable domain model before running multiple analysis steps.

### Creating Too Many Tiny Visitors

One class per operation can make sense, yet splitting too finely complicates context passing and coordination.

**Remedy:** group by meaningful responsibilities and use structured result objects.

### Assuming Listeners Are Always Slower Than Visitors

Performance depends on node count, traversal passes, allocated objects, and state management. Pattern names alone do not determine performance.

**Remedy:** measure with appropriate benchmarks on realistic workloads.

## 21. Selection and Implementation Workflow

When building a syntax tree processing step for a DSL, you can follow:

1. **Identify input structure:** parser-generator parse tree or hand-built AST.
2. **Identify required output:** values, diagnostics, symbol table, new AST, IR, or source code.
3. **Determine control needs:** whether short-circuiting or skipping branches is needed, or just full tree traversal.
4. **Pick the pattern:** Visitor for explicit control and typed results; Listener for event-based callbacks and walker-driven traversal.
5. **Design state:** decide whether data passes via parameters, return values, stacks, or contexts.
6. **Separate responsibilities:** avoid mixing parsing, validation, evaluation, and code generation in one class.
7. **Keep source locations:** ensure diagnostics can point back to the DSL file.
8. **Test:** check single nodes, nested trees, errors, traversal order, and results.
9. **Measure performance when needed:** check depth and representative input sizes.
10. **Document:** describe who owns traversal and how to add new nodes.

## 22. Integrated Architecture Example for a DSL

A DSL system might organize components as:

~~~text
Source file
    |
    v
Lexer / Parser
    |
    v
Parse tree
    |
    +--> Error listener
    |
    v
AST builder listener
    |
    v
AST
    |
    +--> Name-resolution visitor
    |
    +--> Type-check visitor
    |
    +--> Evaluation visitor
    |
    +--> Pretty-print visitor
    |
    +--> Code-generation visitor
~~~

Each step has one responsibility:

- Error listener collects errors from the lexer/parser.
- AST builder listener converts syntactic structure into a leaner model.
- Name-resolution visitor resolves identifiers and scopes.
- Type-check visitor determines types and emits diagnostics.
- Evaluation visitor computes results in context.
- Pretty-print visitor produces formatted text.
- Code-generation visitor translates AST or IR to target.

This is a reference organization. A small DSL can drop steps; a large system can add IR, an optimizer, or multiple backends. There is no need to force every project to use every component.

## 23. Self-Check Questions

1. Distinguish a parse tree from an AST.
2. By what mechanism does Visitor separate operations from node structure?
3. Why are generic Visitors useful in Java?
4. Distinguish pre-order and post-order traversal.
5. In what order do Listeners receive enter and exit callbacks?
6. Why do Listeners typically use a stack or map to aggregate results?
7. State the advantage of Visitor when short-circuiting is needed.
8. When is a Listener suitable for collecting declarations and managing scopes?
9. How can Listeners and Visitors be combined in the same DSL pipeline?
10. Why is it necessary to keep source locations in the AST or parse context?
11. What must be tested when the grammar changes?
12. How can state bugs be avoided when reusing a Listener?

When choosing Visitor or Listener, start from the work to be performed on the tree. If typed results and traversal control are needed, Visitor is usually convenient. If reacting to enter/exit events in a walker-controlled pass is needed, Listener is often more natural. What matters is keeping the responsibility, state, and semantics of each processing step clear.
