# Desugaring

In *language transformation*, **desugaring** is the step of translating convenient, expressive, or specialized syntactic constructs into simpler constructs already supported by the core language. The original construct is commonly referred to as *syntactic sugar*, while the transformed form is the *core representation* or *core language*.

For example, a DSL may allow writing a shorthand loop:

```text
repeat 3 times {
    send("hello")
}
```

If the core language only has variables, conditionals, and `while` loops, the compiler can transform the `repeat` construct into a counter variable and a `while` loop. Subsequent stages such as checking, optimization, and code generation only need to process the core form.

Desugaring gives a DSL readable syntax for domain users without forcing the compiler to implement a separate execution mechanism for every convenience syntax. It also establishes a clear boundary between the *surface language* and the core language.

Crucially, the transformation must preserve program meaning under the DSL contract. An incorrect desugaring can alter evaluation order, the number of times an expression is evaluated, variable scope, error handling, or side effects.

## 1. Syntactic Sugar and Core Language

Syntactic sugar is syntax added so authors can express an idea more concisely or naturally. Normally, it does not increase the computational expressiveness of the core language because it can be translated into existing constructs.

For example, if a DSL supports:

```text
when user.isActive {
    grantAccess(user)
}
```

but the core language only has `if`, desugaring can produce:

```text
if user.isActive {
    grantAccess(user)
}
```

In this case, `when` is simply an alternative way of writing an `if` conditional according to defined rules.

### 1.1. Surface Language

The surface language is the set of syntax that DSL users write directly. It may include:

- Domain-specific control-flow constructs.
- Shorthand declaration syntax.
- Convenience operators.
- Query or pipeline syntax.
- Default, optional, or resource-wrapping syntax.
- Syntax close to business terminology.

The surface language prioritizes readability and natural expression for users.

### 1.2. Core Language

The core language is the set of foundational constructs understood by later stages of the compiler. It is usually smaller than the surface language and has simpler, more uniform semantics.

A core language might consist only of:

- Literals and variables.
- Variable declarations and accesses.
- Functions and function calls.
- Basic mathematical and logical expressions.
- Conditionals and loops.
- Statement blocks and control flow.
- Data types, references, and foundational operations.

There is no single universal core language for all DSLs. The core is chosen according to compiler goals and the application domain.

### 1.3. Relationship Between the Two Forms

```text
Surface DSL
    |
    | parse
    v
Surface AST
    |
    | desugar
    v
Core AST
    |
    | semantic analysis / optimization
    v
IR or executable representation
    |
    v
Target code
```

Some compilers perform name resolution or type checking before desugaring; others perform part of it afterward. The exact order depends on AST structure, syntax kinds, and required rules. The key point is that surface constructs are transformed into a representation that subsequent steps can process consistently.

## 2. Why Is Desugaring Needed?

If every surface syntax had its own execution path, the compiler and runtime could become overly complex. Each feature would require its own parser, semantic checks, optimizer, code generator, debugger, and tooling.

Desugaring provides several benefits:

- **Reducing core language size:** multiple convenience syntaxes share a small set of core constructs.
- **Reusing later stages:** the type checker, optimizer, and backend only need to understand core nodes.
- **Decoupling syntax from execution:** designers can improve syntax with minimal runtime changes.
- **Enforcing consistent semantic rules:** equivalent surface forms are processed through the same core mechanism.
- **Supporting multiple backends:** a single core representation can generate code for multiple platforms.
- **Simplifying testing:** surface-to-core transformations can be verified independently of backends.

For example, a workflow DSL might have `retry`, `transaction`, `unless`, and `for each` syntax. If they all lower to conditional, loop, function call, and error-handling nodes, the backend does not need to understand every surface keyword.

## 3. How Desugaring Differs from Parsing and Code Generation

These stages are related but perform different tasks.

| Stage | Responsibility | Example output |
|---|---|---|
| Lexing | Convert characters to tokens | `IF`, `IDENTIFIER`, `LBRACE` |
| Parsing | Build syntactic structure | Surface AST with `Repeat` node |
| Desugaring | Translate convenience syntax to core constructs | `Let`, `While`, `If` |
| Semantic analysis | Resolve names, check types and rules | AST with symbol/type information |
| Lowering | Convert high-level constructs to lower IR | Basic blocks, temporaries |
| Code generation | Emit code for target | Bytecode, JavaScript, native code |

The boundary between desugaring and lowering is not always absolute. In a compiler, desugaring may be part of lowering. Conceptually, however, desugaring focuses on removing syntactic sugar at the language level, while lowering may continue converting core constructs into representations closer to the machine or runtime.

### 3.1. Parsing Does Not Automatically Eliminate Syntactic Sugar

The parser can produce dedicated nodes for surface syntax:

```text
RepeatStatement(count, body)
```

That node preserves the author's original intent. Desugaring is the next step that converts it into core nodes.

### 3.2. Desugaring Does Not Necessarily Emit Machine Code

After desugaring, the program can still be an AST. The compiler does not yet need to decide on registers, memory addresses, or machine instructions.

### 3.3. A Transformation May Consist of Multiple Steps

A surface construct can pass through one or more intermediate representations:

```text
Surface AST -> Normalized AST -> Core AST -> IR
```

Splitting into multiple steps keeps each transformation focused, traceable, and easier to debug.

## 4. Simple Example: The `unless` Construct

A DSL might support:

```text
unless user.isBlocked {
    allowRequest(user)
}
```

If the core language only has `if`, it can be transformed into:

```text
if not user.isBlocked {
    allowRequest(user)
}
```

Transformation rule:

```text
Unless(condition, body)
    => If(Not(condition), body, EmptyBlock)
```

Here `EmptyBlock` is an empty else branch if the core AST requires both branches. If the core AST allows an optional else branch, no empty node is needed.

This transformation is straightforward because the condition is evaluated only once in both forms. If the DSL has special rules for null values or truthiness, `not` must preserve those exact rules.

## 5. Desugaring the `repeat` Loop

Suppose a DSL supports:

```text
repeat 3 times {
    log("step")
}
```

The core language has variables, comparisons, increments, and `while`. Desugaring can produce:

```text
let counter = 0
while counter < 3 {
    log("step")
    counter = counter + 1
}
```

### 5.1. Transformation Rule

It can be expressed conceptually as:

```text
Repeat(count, body)
    => Let(temp, 0,
           While(temp < count,
                 Block(body, temp = temp + 1)))
```

This is a conceptual description. In an actual implementation, one must handle the `count` value, counter type, temporary variable naming, overflow, and behavior when the repeat count is negative or non-integer.

### 5.2. Evaluating the Repeat Count Expression Exactly Once

Consider:

```text
repeat calculateLimit() times {
    work()
}
```

If desugaring produces:

```text
while counter < calculateLimit() {
    work()
    counter = counter + 1
}
```

then `calculateLimit()` is called on every condition check. This differs from a `repeat` construct whose semantics evaluate the repeat count once before starting.

To preserve semantics, store the result in a temporary variable:

```text
let limit = calculateLimit()
let counter = 0
while counter < limit {
    work()
    counter = counter + 1
}
```

This is an important example showing that desugaring is not just replacing keywords with similar-looking code. It must preserve evaluation counts and expression side effects.

## 6. Desugaring Compound Assignments

A DSL may support compound assignment operators:

```text
total += amount
```

If the core language only has assignment and addition, this can be transformed into:

```text
total = total + amount
```

For simple variables, the transformation is usually correct. However, for complex target expressions:

```text
getAccount().balance += calculateFee()
```

If directly converted to:

```text
getAccount().balance = getAccount().balance + calculateFee()
```

then `getAccount()` is called twice. If the function has side effects or returns two different objects, behavior has changed.

A correct desugaring must evaluate the target once and store the necessary reference:

```text
let receiver = getAccount()
let oldValue = receiver.balance
let newValue = oldValue + calculateFee()
receiver.balance = newValue
```

Implementation details depend on the DSL's l-value model, getters/setters, computed properties, and evaluation order rules.

## 7. Desugaring Logical Operators

A DSL may support `and` and `or` operators with *short-circuit evaluation*.

If the core language only has `if`, the expression:

```text
a and b
```

can be transformed into:

```text
if a then b else false
```

And:

```text
a or b
```

can be transformed into:

```text
if a then true else b
```

The crucial point is that `b` is evaluated only when necessary. If translated into a regular function call:

```text
and(a, b)
```

and the host language evaluates both arguments before calling the function, `b` will always be evaluated. That breaks short-circuiting if `b` can fail or cause side effects.

Desugaring must use a core construct capable of deferring evaluation of the unneeded branch, such as `if` or an equivalent control-flow node.

## 8. Desugaring the Null-Coalescing Operator

A DSL may provide the `??` operator to select a default value when the left-hand expression is null:

```text
displayName = user.nickname ?? "Anonymous"
```

If the core language has conditionals and temporary variables, this can be transformed into:

```text
let temp = user.nickname
let displayName = if temp != null then temp else "Anonymous"
```

The temporary variable guarantees `user.nickname` is read only once. This can matter if property access invokes a getter with side effects or if the value could change between two reads.

### 8.1. Distinguishing Null from Falsy Values

Some languages use fallback operators based on truthiness, whereas `??` typically checks only for null or absent values. If the DSL distinguishes `false`, `0`, empty string, and null, desugaring must check the exact condition.

For example, `0 ?? 10` normally returns `0`, not `10`, if the operator only replaces null.

### 8.2. Data Types

If `user.nickname` has type `Option<String>` or nullable string, desugaring must produce a result of the right type. The core language can use pattern matching or null checks to unwrap the inner value.

## 9. Desugaring Optional Chaining

Optional chaining allows deep access through a potentially null value without raising an error when an intermediate link is absent.

For example:

```text
city = customer?.address?.city
```

A conceptual transformation:

```text
let c = customer
if c == null {
    null
} else {
    let a = c.address
    if a == null {
        null
    } else {
        a.city
    }
}
```

Temporary variables guarantee each receiver is evaluated the exact number of times. If property accesses invoke getters, repeated calls could cause side effects or different results.

### 9.1. Optional Method Call

Syntax such as:

```text
customer?.refresh()
```

must be transformed into a conditional that calls `refresh()` only when `customer` is non-null. The method must not be invoked first before checking the receiver.

### 9.2. Optional Chaining and Result Type

The result is typically lifted into a nullable or optional type. If `city` normally has type `String`, the optional chaining expression may have type `String?`. The type checker needs to understand the post-desugaring type or store metadata about the type lifting.

## 10. Desugaring `for each` Loops

A DSL may allow:

```text
for item in items {
    process(item)
}
```

If the core language has an iterator protocol, it can be transformed into:

```text
let iterator = items.iterator()
while iterator.hasNext() {
    let item = iterator.next()
    process(item)
}
```

### 10.1. Evaluating the Collection Once

The collection expression must be evaluated exactly once:

```text
for item in loadItems() {
    process(item)
}
```

If `loadItems()` were called on every iteration, behavior and performance could change. Desugaring should store the collection or iterator in a temporary variable.

### 10.2. Loop Variable Scope

The variable `item` typically exists only inside the loop body. If the core representation uses a variable with a broader scope, the compiler must create an inner scope or temporary name to avoid colliding with an outer variable of the same name.

### 10.3. Break and Continue

If the DSL supports `break` and `continue`, the transformation must preserve exact control points. With an iterator loop, `continue` typically jumps back to the `hasNext` check; `break` exits the loop. If the loop is lowered into a more complex structure, these branches must be mapped accurately.

## 11. Desugaring Default Declarations

A declarative DSL may allow omitting default values:

```text
service "catalog" {
    region = "asia"
}
```

If `replicas` defaults to `1`, the compiler can expand it to the full representation:

```text
service "catalog" {
    replicas = 1
    region = "asia"
}
```

This can be treated as desugaring or a model normalization step, depending on compiler architecture.

### 11.1. Distinguishing Absent Values from Null Values

If a user omits `timeout`, it may mean "use default." If they declare `timeout = null`, the meaning might be "no timeout." The two cases must not be conflated if the DSL specifies them differently.

### 11.2. Context-Dependent Defaults

A default value may depend on target, environment, or module configuration. If so, desugaring needs sufficient context to compute the value, and caches or source mappings must record those dependencies.

## 12. Desugaring Declarative Syntax into API Calls

A DSL may allow domain-specific syntax while the core language only has function calls.

For example:

```text
database "orders" {
    engine = "postgres"
    replicas = 2
}
```

This construct can be transformed into a builder call:

```text
DatabaseBuilder.create("orders")
    .engine("postgres")
    .replicas(2)
    .build()
```

Or into a core resource-declaration node with a normalized schema. The transformation choice depends on the runtime and DSL architecture.

### 12.1. Builders Are Not Always Equivalent

If a builder calls setters sequentially, evaluation order and side effects may differ from a declarative construct intended as pure data. One must determine whether property order carries meaning and when the builder is executed.

### 12.2. Validation Before Execution

A declarative DSL often wants to validate the entire configuration before creating resources. Therefore, desugaring into builder calls should not accidentally perform I/O during syntax analysis. A core configuration model can be built first, allowing the runtime to apply it after validation.

## 13. Desugaring and Semantic Preservation

A valid desugaring must preserve behavior as defined by the DSL's semantics. This is commonly called **semantic preservation**.

Intuitively, this can be expressed as:

\[
\operatorname{Meaning}(source)
\equiv
\operatorname{Meaning}(desugar(source))
\]

This notation indicates that the two forms must be equivalent with respect to the observations guaranteed by the DSL. Depending on the language, observations may include return values, final state, I/O order, exceptions, evaluation timing, and control flow.

### 13.1. Evaluation Order

If the DSL specifies left-to-right evaluation, desugaring must preserve that order. Expressions must not be rearranged into temporary calls in a different order if they have side effects.

For example:

```text
combine(nextId(), writeAudit())
```

If `nextId()` must run before `writeAudit()`, the core representation must maintain this order.

### 13.2. Evaluation Count

An expression in syntactic sugar may be meant to evaluate only once. If the transformation duplicates the expression across multiple positions, it could be evaluated multiple times.

For example, `getValue()` in `x += getValue()` should be called only once. Desugaring must use a temporary to hold the result.

### 13.3. Side Effects

Desugaring must preserve observable effects such as writing data, emitting events, or mutating state. A call must not be dropped merely because its return value is unused if that call has side effects.

### 13.4. Exceptions and Errors

Evaluation order can determine which error occurs first. If syntactic sugar evaluates one expression before another, the core form must preserve that order so exceptions and runtime diagnostics do not change unexpectedly.

### 13.5. Scope and Binding

Temporary variables created during desugaring must not collide with user-declared names. The compiler needs to generate internal names or distinct symbol IDs while maintaining proper lexical scope.

## 14. Hygiene and Temporary Variable Names

When desugaring introduces new variables, accidental capture or shadowing must be avoided.

For example, a user writes:

```text
let temp = 100
repeat 2 times {
    use(temp)
}
```

If the compiler also creates a temporary variable named `temp`, it might shadow the user's variable or cause references inside the loop body to resolve to the wrong symbol.

### 14.1. Fresh Names

Compilers often generate unique internal names such as:

```text
__desugar_counter_17
```

However, generating hard-to-collide name strings alone is not the strongest solution. An AST can use symbol IDs or identifiers marked internal to guarantee they cannot be confused with source names.

### 14.2. Accurate Scope

Temporary variables must be declared in the smallest scope appropriate for semantics. If a variable is needed only within a loop, it should not become a module-public variable.

### 14.3. Hygiene and Macros

Hygienic macros are a broader mechanism than simple desugaring. They ensure identifiers introduced by a macro do not accidentally capture identifiers at the call site, and vice versa. A desugaring system may require similar hygiene principles when creating variables or expanding syntax.

Not all desugaring is macro expansion. Desugaring usually consists of fixed transformations defined by the compiler; macros can allow users or libraries to define new expansion rules.

## 15. Desugaring Pattern Matching

A DSL may support `match`:

```text
match result {
    Success(value) => use(value)
    Failure(error) => report(error)
}
```

If the core language only has tag checks, conditionals, and field access, the compiler can convert pattern matching into a chain of checks.

Conceptual representation:

```text
let temp = result
if temp.tag == Success {
    let value = temp.value
    use(value)
} else if temp.tag == Failure {
    let error = temp.error
    report(error)
} else {
    unreachable()
}
```

### 15.1. Exhaustiveness

Before or during desugaring, the compiler can verify whether all cases of a sum type are covered. If `Result` has only `Success` and `Failure`, the two branches above are exhaustive.

### 15.2. Nested Patterns

Patterns may contain tuples, records, literals, or nested patterns. Conversion may require building a *decision tree* to avoid redundant checks and preserve proper order.

### 15.3. Guards

A branch with a guard such as:

```text
Success(value) if value > 0 => use(value)
```

must check the pattern first, then evaluate the guard. If the guard fails, matching continues to the next branch according to DSL semantics. Desugaring must preserve evaluation order and binding scope.

## 16. Desugaring Comprehensions and Pipelines

Data DSLs may offer list comprehensions:

```text
activeNames = [user.name for user in users if user.active]
```

If the core language only has iterators and loops, it can be transformed into:

```text
let result = newList()
for user in users {
    if user.active {
        result.add(user.name)
    }
}
```

### 16.1. Traversal Order

If a comprehension nests multiple loops, traversal order must be preserved. For example:

```text
[(x, y) for x in xs for y in ys]
```

typically means for each `x`, iterate over all `y`. Swapping the two loops can change element order and side effects in conditions or expressions.

### 16.2. Lazy vs. Eager Evaluation

A comprehension might build a list immediately (*eager*) or produce a *lazy* stream of values. Converting a lazy sequence into an eager list can change evaluation timing, memory usage, and side effects.

Desugaring must preserve the evaluation model declared by the DSL. If the core language cannot express lazy sequences, iterator/generator primitives may need to be added rather than lowering everything to lists.

### 16.3. Pipeline Operator

A pipeline syntax:

```text
orders |> filter(isPaid) |> map(total) |> sum
```

can be transformed into nested calls:

```text
sum(map(filter(orders, isPaid), total))
```

The transformation must define how arguments are passed, how multi-parameter functions are handled, evaluation order, and whether the pipeline is lazy or eager.

## 17. Desugaring and Type Checking

The ordering between type checking and desugaring is an important architectural decision.

### 17.1. Desugar Before Type Checking

Pros:

- The type checker only needs to handle the core AST.
- Equivalent syntaxes share the same type rules.
- Can reduce the number of cases in the semantic analyzer.

Cons:

- Some surface syntaxes require dedicated type checks before transformation.
- Diagnostics can be hard to tie back to original syntax if source mapping is lost.
- Information about user intent may be discarded too early.

### 17.2. Type Check Before Desugaring

Pros:

- Can enforce type rules specific to surface syntax.
- Easier to produce diagnostics using concepts the user wrote.

Cons:

- The type checker must understand more surface nodes.
- Type logic may be duplicated between syntactic sugar and corresponding core constructs.

### 17.3. Hybrid Approach

A compiler can perform certain steps before and after desugaring:

```text
Surface AST
   |
   v
Name resolution and surface checks
   |
   v
Desugaring
   |
   v
Core type checking
   |
   v
IR lowering
```

For example, the compiler can resolve names and check parameter counts of special syntax first, then desugar and rely on the core type checker for the rest.

## 18. Source Mapping and Diagnostics After Desugaring

After desugaring, a single core node may be created from multiple source nodes, or multiple core nodes may originate from one surface construct.

For example:

```text
repeat 5 times { work() }
```

can produce core nodes for:

- Declaring the counter variable.
- Initializing the counter value.
- Checking the condition.
- Executing the loop body.
- Incrementing the counter.

The user did not directly write these nodes. If an error arises in a generated core node, the compiler should map the diagnostic back to the `repeat` line or appropriate body span.

### 18.1. Preserving Source Spans

Generated nodes can carry the source span of the surface node that produced them. If a core node corresponds to a specific sub-part, a more precise span can be kept.

### 18.2. Origin Metadata

The compiler can store metadata such as:

```text
CoreNode {
    kind: While
    origin: SurfaceNodeId(42)
    generated: true
}
```

If a node originates from multiple sources, metadata can store multiple origins or an expansion relationship.

### 18.3. Understandable Diagnostics

Error messages should favor surface concepts. For example, instead of reporting "invalid comparison in generated while condition", report "the iteration count of `repeat` must be a non-negative integer."

Source mapping lets the compiler maintain this experience even when semantic analysis runs on the core AST.

## 19. Desugaring vs. Macro Expansion

Both desugaring and macro expansion transform syntax, but their purposes and extensibility differ.

| Criterion | Desugaring | Macro expansion |
|---|---|---|
| Rule source | Usually defined by the compiler | Can be defined by the language, user, or library |
| Scope | Known syntactic sugar | Can introduce new syntax or general construct transformations |
| Customizability | Usually fixed per compiler version | Can be extended per module or package |
| Hygiene | Needs temporary name and scope management | Typically requires explicit hygiene mechanisms |
| Goal | Convert surface syntax to core syntax | Expand or transform programs according to macro rules |

A compiler may run macro expansion before desugaring, or interleave steps depending on the language. One must avoid having macros generate syntax the desugarer does not understand, or having the desugarer strip metadata needed for macro diagnostics.

## 20. Desugaring and Optimization

Desugaring is generally not aimed at optimizing programs. Its primary goal is translating surface syntax into an equivalent core structure.

For example:

```text
unless condition { action() }
```

is transformed into `if not condition`. The compiler does not yet need to decide whether to inline `action`, eliminate unreachable branches, or merge basic blocks.

### 20.1. Separating Desugaring and Optimization

Separating the two steps helps:

- Easily identify which transformations only alter syntax.
- Verify semantic preservation more easily.
- Enable/disable optimizations while keeping identical semantics.
- Isolate bugs caused by the frontend versus the optimizer.

### 20.2. Normalization May Follow

After desugaring, the compiler can normalize the core AST into a uniform shape, such as converting all loops to `while`, all compound assignments to basic assignments, or all patterns into decision trees. Normalization can be treated as part of desugaring or as a separate pass.

## 21. Designing a Core Language for a DSL

Desugaring quality depends on whether the core language has enough primitives to express surface constructs.

### 21.1. Core Too Small

If the core only has variables and function calls, expressing `try/catch`, lazy evaluation, or generators can be very difficult. The compiler may need to generate many runtime helpers or lose the ability to preserve semantics cleanly.

### 21.2. Core Too Large

If the core keeps nearly all surface syntax, desugaring does not meaningfully reduce complexity. Later stages still have to handle many node kinds and edge cases.

### 21.3. Choosing Primitives Based on Needs

A well-balanced core typically keeps foundational concepts that are hard to express efficiently with other primitives, such as:

- Conditional branches.
- Function calls and returns.
- Mutable or immutable bindings.
- Loop or jump primitives.
- Exception/effect handling if needed by the language.
- Pattern matching primitives if they cannot be safely lowered to basic conditionals.

It is not necessary to lower every construct to the lowest level immediately. Some high-level nodes can remain in the core or IR for the backend and optimizer to leverage.

## 22. Organizing Desugaring Passes

A compiler can implement desugaring as a visitor or transformer traversing the AST.

Conceptual interface example:

```text
desugar(node: SurfaceNode, context: Context): CoreNode
```

Each node type is processed by its own rule:

```text
desugar(Unless(condition, body)):
    return If(Not(desugar(condition)), desugar(body), EmptyBlock)

desugar(Repeat(count, body)):
    limit = freshTemporary()
    index = freshTemporary()
    return Let(limit, desugar(count),
        Let(index, 0,
            While(index < limit,
                Block(desugar(body), index = index + 1))))
```

This is pseudocode. A real implementation must handle data types, source origins, scopes, symbol identities, control-flow targets, and transformation errors.

### 22.1. Immutable Transformers

One design pattern is creating a new AST rather than mutating old nodes in place. The transformer takes a surface node and returns a new core node. This preserves the source AST for error reporting or debugging.

### 22.2. Context

The context may contain:

- Temporary name allocator.
- Scope and symbol environment.
- Known types or type inference information.
- Source mappings.
- Target feature flags.
- Diagnostic collector.

Context must be managed explicitly so transformations are repeatable and do not depend on non-deterministic global state.

### 22.3. Multiple Small Passes

Instead of one monolithic function handling all syntactic sugar, desugaring can be split into multiple passes:

```text
DesugarControlFlow
DesugarAssignments
DesugarOptionalAccess
DesugarDeclarations
NormalizeCoreAst
```

Pass ordering must be well-defined. A pass may produce nodes understood by a later pass, but should not emit constructs handled only by an earlier pass.

## 23. Testing Desugaring

Desugaring must be tested as a semantic transformation, not merely by checking whether the output AST has the expected node kinds.

### 23.1. Checking Output Structure

For:

```text
unless blocked { allow() }
```

tests can check that the core AST has the form `If(Not(blocked), allow(), ...)`.

### 23.2. Checking Evaluation Count

For:

```text
repeat getLimit() times { action() }
```

tests must verify that `getLimit()` is called only once if that is the surface construct's semantics.

### 23.3. Checking Order and Side Effects

Construct expressions that log or update state to verify that evaluation order before and after desugaring is equivalent.

### 23.4. Checking Scope and Capture

Create programs with variables matching the names the compiler typically generates for temporaries. The result must still bind references to the right source symbols.

### 23.5. Checking Errors and Source Mapping

If a core node triggers an error, diagnostics must point to a meaningful surface location. It should not merely show temporary variable names or auto-generated nodes.

### 23.6. Checking Execution Equivalence

For a suite of sample programs, compare observable execution of the surface program via a reference interpreter against the core program after desugaring. Observations may include return values, final state, event order, and errors.

## 24. Common Mistakes

**Replacing syntax with similar-looking code only.** Transformations must preserve semantics, not merely appearance.

**Evaluating expressions multiple times.** When expanding `+=`, optional chaining, or loops, store intermediate results if the source expression is meant to evaluate once.

**Breaking short-circuiting.** Translating `and` or `or` into normal function calls can cause both operands to be evaluated.

**Generating colliding temporary variables.** Compiler-generated names need fresh identities and accurate scopes.

**Losing source locations.** Diagnostics after desugaring must trace back to user-written syntax.

**Mixing desugaring with optimization.** When both types of transformations sit in the same pass without clear boundaries, proving correctness and debugging become harder.

**Lowering too many constructs into the core too early.** Some high-level constructs remain valuable for type checking, diagnostics, optimization, or backends.

**Ignoring evaluation order and exceptions.** Changing order can cause programs to exhibit different observable behavior.

**Assuming all syntactic sugar can be lowered to function calls.** Short-circuiting, bindings, control flow, and lazy evaluation may require dedicated primitives.

## 25. End-to-End Example: Workflow DSL

Suppose a workflow DSL supports:

```text
workflow notifyCustomer(order) {
    repeat 2 times {
        retry sendEmail(order.customer) on NetworkError
    }

    unless order.isPaid {
        raise PaymentRequired
    }

    displayName = order.customer?.profile?.name ?? "Guest"
}
```

The core language can support:

- Variables and temporaries.
- `while` and `if`.
- Function calls.
- Null checks.
- Exception handling.
- Assignment.

Desugaring passes can be organized as:

1. `repeat 2 times` into a temporary counter and `while`.
2. `retry ... on NetworkError` into a retry control loop with an appropriate error handler.
3. `unless condition` into `if not condition`.
4. Optional chaining into nested null checks with temporaries.
5. `??` into a null check and default value selection.

Pass ordering must ensure later passes understand nodes produced by earlier passes. `retry` may need to retain error type info and task boundaries until exception lowering processes it. Optional chaining must preserve exact evaluation counts for each receiver. `repeat` must evaluate its iteration count strictly according to DSL rules.

After desugaring, the type checker and backend can operate on a more uniform core AST, while source mappings still allow diagnostics to display `repeat`, `unless`, `?.`, or `??` as written by the user.

## 26. Key Takeaways

- Desugaring translates syntactic sugar from the surface language into simpler constructs in the core language.
- Syntactic sugar makes a DSL easier to write and read; a core language lets the compiler share semantic analysis, optimization, and code generation stages.
- Desugaring differs from parsing: the parser builds the surface AST, while the desugarer transforms that AST.
- Desugaring is not synonymous with code generation; the result is usually still an AST or intermediate representation.
- Semantic preservation requires maintaining values, state, evaluation order, evaluation counts, side effects, exceptions, and scope per the DSL contract.
- Temporaries and symbol identities prevent duplicate evaluations and variable capture.
- Short-circuiting, optional chaining, loops, and compound assignments are cases that require careful handling.
- Source mapping keeps post-transformation diagnostics pointing back to surface syntax.
- Desugaring differs from macro expansion; macros typically provide broader syntactic extensibility.
- Separating desugaring from optimization makes the compiler easier to understand, test, and maintain.

## 27. Self-Check Questions

1. What is desugaring? How do syntactic sugar and the core language differ?
2. Why might a DSL provide rich surface syntax while needing only a small set of core constructs?
3. Distinguish parsing, desugaring, lowering, and code generation.
4. When translating `repeat calculateLimit() times`, why should the result of `calculateLimit()` be stored in a temporary?
5. Why can't `a and b` always be translated into a function call `and(a, b)`?
6. When desugaring `getAccount().balance += fee()`, what must be guaranteed about the number of times `getAccount()` is called?
7. Which semantic properties must optional chaining preserve?
8. Why do compiler-generated temporary variables need fresh identities and separate scopes?
9. Besides return values, what observations must semantic preservation consider?
10. How does source mapping help users when errors occur in auto-generated core nodes?
11. How does desugaring differ from macro expansion in purpose and extensibility?
12. Describe how to lower `for item in items` into an iterator loop and explain how to preserve `break`/`continue`.
13. When should a high-level construct be kept in the core or IR instead of immediately lowering it to lower-level primitives?
14. Propose test cases to prove that desugaring a convenience operator does not alter side effects.
