# Denotational Semantics

When designing a **Domain-Specific Language (DSL)**, syntax tells us which programs are structurally valid, whereas semantics determines what those programs mean. **Denotational semantics** describes the meaning of each language construct by mapping it to a mathematical object in a semantic domain.

Instead of describing step by step what the machine must execute, this approach answers the question: "Which value, state, function, result set, or model does this DSL construct denote?". For example, an expression `price * quantity` can be mapped to the numeric value obtained by multiplying the values of the two variables; a pipeline declaration can be mapped to a graph of steps and dependency relations; an update statement can be mapped to a state-transformation function.

Denotational semantics is especially useful when a DSL requires precise, consistent rules that can be reasoned about. It helps define language behavior independently of the parser or execution platform, while establishing a foundation for proving compiler correctness, optimizations, and program transformations.

## 1. What Is Denotational Semantics?

Denotational semantics is a method of defining program meaning via a mapping from syntactic constructs to mathematical values or objects. This mapping is commonly called the **semantic function** or **denotation function**.

Double-bracket notation is commonly used to represent the meaning of an expression. For example:

\[
\llbracket e \rrbracket : Env \rightarrow Value
\]

Expression `e` is mapped to a function taking an environment `Env` and returning a `Value`. The environment holds the current values of the variable names or identifiers used by the expression.

If the environment binds `x = 4` and `y = 3`, then:

\[
\llbracket x + y \rrbracket(\rho) = 4 + 3 = 7
\]

Here \(\rho\) is the environment mapping `x` to `4` and `y` to `3`. This formula defines the expression's meaning without specifying how a CPU reads tokens, allocates stack frames, or executes machine instructions.

A complete semantic definition typically needs to specify:

- The value domains the program can represent.
- How variable names and resource names map to values.
- The meaning of each expression, statement, and declaration kind.
- How errors, undefined values, or non-terminating computations are handled.
- How smaller components combine into the meaning of larger constructs.

## 2. Abstract Syntax and Semantic Domains

To define semantics, we first identify which constructs the DSL has and how they are represented after parsing. Typically, **abstract syntax** or an AST is used to describe the structural forms of a program.

For example, an arithmetic expression DSL might have the abstract syntax:

```text
Expr ::= Integer(n)
       | Variable(name)
       | Add(left, right)
       | Multiply(left, right)
```

The AST for `x + 2 * y` can be represented as:

```text
Add(
    Variable("x"),
    Multiply(Integer(2), Variable("y"))
)
```

The AST discards surface details such as whitespace or parentheses when they are unnecessary to represent structure. It preserves the operand-operator relationships that semantics must interpret.

A **semantic domain** is the mathematical set used to represent meaning. For an arithmetic DSL, the value domain may be the integers:

\[
Value = \mathbb{Z}
\]

For a DSL supporting integers, reals, and booleans, the domain can be a disjoint union:

\[
Value = Integer + Real + Boolean
\]

The `+` symbol here denotes a tagged union of value types. A real-world system may also require strings, datetimes, lists, records, resources, or error values.

### 2.1. Environment

An environment is a mapping from identifiers to values:

\[
Env = Identifier \rightarrow Value
\]

Example:

\[
\rho = \{x \mapsto 4,\ y \mapsto 3\}
\]

When a mapping needs to be updated, the notation \(\rho[x \mapsto v]\) can be used, meaning a new environment identical to \(\rho\) except that `x` maps to value \(v\).

Environments are typically used to represent name scopes and values readable at a point in a program. In a configuration DSL, it may map variable names to configuration values; in a workflow DSL, it may map step names or parameters to corresponding models.

### 2.2. Store

Environment and store can serve two distinct purposes. The environment typically represents name resolution; the store holds values that can change during execution.

\[
Store = Location \rightarrow Value
\]

For example, the environment maps `balance` to memory location \(\ell_1\), while the store maps \(\ell_1\) to a balance of `100`. When a deposit command updates the balance, the store changes while the environment can remain unchanged.

Not every DSL needs a mutable store. An immutable configuration declaration DSL may only need an environment or data model. DSLs describing processes, transactions, or stateful programs usually require an explicit state domain.

## 3. Semantic Functions and Compositionality

A key characteristic of denotational semantics is **compositionality**: the meaning of a larger construct is determined from the meanings of its smaller components together with how they are combined.

For `Add(left, right)`, the meaning is defined in terms of the meanings of `left` and `right`:

\[
\llbracket Add(e_1,e_2) \rrbracket(\rho)
= \llbracket e_1 \rrbracket(\rho)
+ \llbracket e_2 \rrbracket(\rho)
\]

For `Multiply`:

\[
\llbracket Multiply(e_1,e_2) \rrbracket(\rho)
= \llbracket e_1 \rrbracket(\rho)
\times \llbracket e_2 \rrbracket(\rho)
\]

Thus, to understand `x + 2 * y`, there is no need to define a special rule for the entire expression. We define the meanings of integers, variables, addition, and multiplication, and then combine them according to the AST.

Compositionality offers several benefits:

- Each language construct can be defined and explained independently.
- When adding a new construct, one usually only needs to define its meaning in terms of existing components.
- One can reason about large programs by reasoning about small parts.
- It is straightforward to compare two programs or expressions for identical meaning.
- It provides a basis for optimization and transformation verification.

Compositionality does not imply that every detail is isolated. An expression may depend on an environment, state, exceptions, or effects. What matters is that those dependencies are incorporated explicitly into the semantic domains and the signatures of semantic functions.

## 4. Defining Semantics for Expressions

Consider a simple arithmetic DSL:

```text
expression ::= integer
             | identifier
             | expression "+" expression
             | expression "*" expression
```

We define the value domain and semantic function:

\[
Value = \mathbb{Z}
\]

\[
\mathcal{E}: Expr \rightarrow (Env \rightarrow Value)
\]

Rules:

**Integer**

\[
\mathcal{E}(Integer(n))(\rho) = n
\]

**Variable**

\[
\mathcal{E}(Variable(x))(\rho) = \rho(x)
\]

**Addition**

\[
\mathcal{E}(Add(e_1,e_2))(\rho)
= \mathcal{E}(e_1)(\rho) + \mathcal{E}(e_2)(\rho)
\]

**Multiplication**

\[
\mathcal{E}(Multiply(e_1,e_2))(\rho)
= \mathcal{E}(e_1)(\rho) \times \mathcal{E}(e_2)(\rho)
\]

Given the environment \(\rho = \{x \mapsto 4, y \mapsto 3\}\):

\[
\begin{aligned}
\mathcal{E}(Add(Variable(x), Multiply(Integer(2), Variable(y))))(\rho)
&= \mathcal{E}(Variable(x))(\rho) \\
&\quad + \mathcal{E}(Multiply(Integer(2),Variable(y)))(\rho) \\
&= 4 + (2 \times 3) \\
&= 10
\end{aligned}
\]

The definition above clarifies both operator grouping order and variable lookup. The precedence of `*` over `+` is typically reflected in the grammar/AST; the semantic function then interprets the resolved AST structure.

## 5. Defining Semantics for Boolean Expressions

DSLs often require conditional expressions to describe rules or execution branches. We can extend the value domain:

\[
Value = Integer + Boolean
\]

And define the nodes:

```text
BoolExpr ::= BooleanLiteral(value)
           | Equal(left, right)
           | LessThan(left, right)
           | And(left, right)
           | Not(expression)
```

Examples:

\[
\mathcal{B}(BooleanLiteral(b))(\rho) = b
\]

\[
\mathcal{B}(LessThan(e_1,e_2))(\rho)
= \mathcal{E}(e_1)(\rho) < \mathcal{E}(e_2)(\rho)
\]

\[
\mathcal{B}(Not(b))(\rho) = \neg \mathcal{B}(b)(\rho)
\]

For `And`, one must decide whether the DSL uses pure boolean logic or short-circuiting. If expressions are pure values without effects, one can define:

\[
\mathcal{B}(And(b_1,b_2))(\rho)
= \mathcal{B}(b_1)(\rho) \land \mathcal{B}(b_2)(\rho)
\]

If the right-hand side can raise an error or produce effects, evaluation order and short-circuiting must be modeled explicitly. For instance, `false and (1 / 0 == 2)` may return `false` without evaluating the right-hand side if the DSL specifies short-circuiting; if the DSL evaluates both sides, division by zero may cause an error.

## 6. Semantics of Statements and State Transformations

Expressions typically return values. Statements can change state. Accordingly, the semantic function of a statement typically has the form:

\[
\mathcal{C}: Command \rightarrow (Store \rightarrow Store)
\]

A statement is interpreted as a function taking the current state and returning a new state.

DSL example:

```text
balance = balance + amount
```

If the environment maps `balance` to location \(\ell_b\) and `amount` to location \(\ell_a\), the semantics of assignment can update the store at \(\ell_b\):

\[
\mathcal{C}(Assign(x,e))(\sigma)
= \sigma[\rho(x) \mapsto \mathcal{E}(e)(\rho)]
\]

In this formula, \(\rho\) is the name-resolution environment and \(\sigma\) is the store. Assignment evaluates the expression in the current environment and produces a new store with the location of `x` updated.

A declarative DSL might have no assignment statements. In that case, statements can be mapped to a new model instead of a store-transforming function. The semantic function signature must accurately reflect the nature of the domain.

## 7. Semantics of Conditional Constructs

Consider the statement:

```text
if condition {
    thenCommand
} else {
    elseCommand
}
```

Under state semantics, it can be defined as:

\[
\mathcal{C}(If(b,c_1,c_2))(\sigma)
= \begin{cases}
\mathcal{C}(c_1)(\sigma), & \mathcal{B}(b)(\rho_\sigma)=true \\
\mathcal{C}(c_2)(\sigma), & \mathcal{B}(b)(\rho_\sigma)=false
\end{cases}
\]

Here \(\rho_\sigma\) is the environment or context reading values in state \(\sigma\). The formula states that the meaning of `if` is to select the semantic outcome of the branch corresponding to the condition's value.

If the DSL omits the `else` branch, the absent branch can be defined as a no-op command that leaves state unchanged:

\[
\mathcal{C}(Skip)(\sigma)=\sigma
\]

Thus, `if condition { body }` can be understood as `If(condition, body, Skip)`.

## 8. Semantics of Loops and Fixed Points

Loops are more complex because the number of iterations depends on state and the condition. Consider:

```text
while condition {
    body
}
```

Conceptually, the loop keeps applying the semantics of `body` while the condition holds and terminates when it becomes false. One mathematical way to define this uses a **fixed point**.

Let \(F\) be a transformer over state functions:

\[
F(g)(\sigma) =
\begin{cases}
g(\mathcal{C}(body)(\sigma)), & \mathcal{B}(condition)(\rho_\sigma)=true \\
\sigma, & \mathcal{B}(condition)(\rho_\sigma)=false
\end{cases}
\]

The loop's semantics is described by a fixed point of \(F\):

\[
\mathcal{C}(While(condition,body)) = fix(F)
\]

Intuitively, the loop's outcome must satisfy the rule: if the condition still holds, execute the loop body and continue; if false, keep the state and terminate.

In domain theory, the **least fixed point** is usually chosen to select the appropriate solution, especially when representing undefinedness or non-terminating loops. The notation \(fix(F)\) must be understood within an appropriate mathematical domain; not every arbitrary function has a least fixed point unless the requisite conditions are established.

A configuration-only DSL may have no runtime loops. However, a workflow DSL may have loop, retry, or polling steps. In such cases, semantics must specify stopping conditions, iteration limits, wait intervals, and error handling so behavior is unambiguous.

## 9. Semantics of Declarations and Name Scope

A DSL typically allows declaring variables, resources, pipelines, or rules. The meaning of a declaration may be to extend an environment or construct a domain model.

Example:

```text
let taxRate = 0.1
let total = subtotal * (1 + taxRate)
```

An environment can be extended when processing a declaration:

\[
\mathcal{D}(Let(x,e))(\rho)
= \rho[x \mapsto \mathcal{E}(e)(\rho)]
\]

If the DSL has nested scopes, each block can create a child environment. Upon leaving the block, the outer environment is restored. Shadowing rules must be defined: whether an inner declaration is permitted to reuse a name declared outside.

Example:

```text
let limit = 10

scope {
    let limit = 5
    use limit
}

use limit
```

If the DSL uses lexical scoping, `use limit` inside the block reads `5`; the statement outside the block reads `10`. Denotational semantics represents this by defining how child environments are created and queried.

## 10. Semantics for Declarative and Workflow DSLs

Not every DSL represents numeric computation programs. The semantic domain should reflect the domain the DSL describes.

### 10.1. Configuration DSLs

A configuration DSL can map source files to a canonical configuration:

\[
\mathcal{D}: ConfigSource \rightarrow ConfigurationModel
\]

Example:

```text
service "orders-api" {
    replicas = 3
    image = "example/orders:2.4"
}
```

The program's denotation can be a record:

```text
ServiceConfig {
    name = "orders-api"
    replicas = 3
    image = "example/orders:2.4"
}
```

Semantics must specify default values, how configurations from multiple files merge, environment-based inheritance, and handling of conflicting properties. If the same configuration can be written in multiple syntactic ways, those forms should map to the same model when they have the same meaning.

### 10.2. Workflow DSLs

A workflow DSL can map a program to a directed graph:

\[
\mathcal{W}: WorkflowSource \rightarrow (Steps, Dependencies)
\]

Example:

```text
step build { command "gradle build" }
step test  { command "gradle test" after build }
step pack  { command "gradle jar" after test }
```

The denotation can be a graph:

```mermaid
flowchart LR
    A[build] --> B[test]
    B --> C[pack]
```

Semantics must define whether `after build` means `test` runs only after `build` succeeds or simply after it finishes regardless of outcome. It must also define handling for missing dependencies, cycles, failed steps, retries, and steps eligible to run in parallel.

### 10.3. Business Rule DSLs

A rule DSL can map each rule to a function from context to decision:

\[
\mathcal{R}: Rule \rightarrow (Context \rightarrow Decision)
\]

Example:

```text
rule "priority-customer" {
    when customer.totalSpent > 10000000
    then customer.setPriority(true)
}
```

The rule's denotation can be a function taking customer information and returning a decision or set of actions. If rules have effects, the result domain must describe those effects rather than returning just a boolean.

## 11. Error Values, Undefinedness, and Non-Termination

Simple semantic definitions often assume every expression returns a value. In real languages, expressions can fail, reference undeclared variables, or fail to terminate.

One way to extend the result domain:

\[
Result(Value) = Value + Error
\]

The semantic function can return `Result<Value>` instead of just `Value`:

\[
\mathcal{E}: Expr \rightarrow (Env \rightarrow Result(Value))
\]

For example, division can be defined as:

\[
\mathcal{E}(Divide(e_1,e_2))(\rho) =
\begin{cases}
Error(DivisionByZero), & \mathcal{E}(e_2)(\rho)=0 \\
\mathcal{E}(e_1)(\rho) / \mathcal{E}(e_2)(\rho), & \text{otherwise}
\end{cases}
\]

This is an illustrative form; a real definition must also handle subexpressions that have already errored and invalid data types.

For non-termination, semantic theory can add a \(\bot\) (bottom) element representing an undefined result or a computation without a finite result:

\[
Value_\bot = Value \cup \{\bot\}
\]

In the semantic domain, \(\bot\) is typically the least element under an information ordering. It is not simply synonymous with `null`, `false`, or a business error. Observable errors must be clearly distinguished from non-termination or missing information.

## 12. Semantics with Effects and State

Some DSLs describe operations with side effects such as writing files, sending messages, updating databases, or deploying services. Mapping statements solely to a value does not fully describe their behavior.

The result domain can be extended to include state and effects:

\[
\mathcal{C}: Command \rightarrow (State \rightarrow Result(State, Output))
\]

Where:

- `State` is the domain state or runtime state.
- `Result` represents success or error.
- `Output` may contain events, logs, service invocation requests, or modeled effects.

For instance, a command `emit OrderPlaced` can be defined as appending the `OrderPlaced` event to the processing output list. A `writeFile` command can return a new state along with a file-write effect, rather than performing direct I/O inside the mathematical function.

Representing effects explicitly makes semantics easier to reason about. It also separates pure computation from externally impactful execution. The runtime is then responsible for interpreting effects in the concrete environment.

## 13. Denotational Semantics and Other Semantic Approaches

Three approaches are commonly introduced in programming language theory: denotational semantics, operational semantics, and axiomatic semantics.

### 13.1. Denotational Semantics

Defines meaning by mapping language constructs to mathematical objects such as values, functions, states, or graphs. The focus is the abstract meaning of the program.

### 13.2. Operational Semantics

Defines meaning via state transition steps or execution configurations. For example, the transition rule:

\[
\langle x := x + 1,\ \sigma \rangle
\rightarrow
\langle skip,\ \sigma[x \mapsto \sigma(x)+1] \rangle
\]

shows how an assignment statement executes on the state. This approach is close to an abstract machine model and useful for specifying evaluation order or step-by-step behavior.

### 13.3. Axiomatic Semantics

Defines meaning through logical assertions about pre- and postconditions. A common form is the Hoare triple:

\[
\{P\}\ C\ \{Q\}
\]

It states that if precondition \(P\) holds and statement \(C\) terminates, then postcondition \(Q\) holds.

| Approach | How Meaning Is Described | Primary Focus |
|---|---|---|
| Denotational | Mapping to a mathematical domain | Abstract outcome or meaning |
| Operational | State transition rules | Execution steps |
| Axiomatic | Logical assertions and inference rules | Program correctness |

These approaches complement each other. A DSL can be defined using denotational semantics to clarify meaning, operational semantics to model the runtime, and Hoare logic to prove safety properties.

## 14. Denotational Semantics in DSL Design

When designing a DSL, it is not necessary to write a full mathematical definition for every construct from the start. However, denotational thinking helps the team clarify declaration meanings and avoid letting behavior depend on implementation details.

A workflow can include:

1. **Define abstract syntax**: list the nodes or declaration kinds the DSL supports.
2. **Define semantic domains**: which values, states, resources, events, or models represent meaning.
3. **Define context**: which environment, state, or parameters influence interpretation.
4. **Define semantic functions**: which value or function each syntactic construct maps to.
5. **Define edge cases**: errors, missing values, invalid references, effects, and non-termination.
6. **Verify compositionality**: can the meaning of a larger construct be derived from its subcomponents?
7. **Cross-check against implementation**: does the interpreter or compiler realize the defined denotation?
8. **Write examples and properties**: provide sample programs, expected results, and verifiable rules.

For a configuration DSL, one can begin by defining a mapping function from source model to configuration model. For a workflow DSL, define the denotation as a graph of steps and dependencies. For an expression DSL, define value domains, environments, and evaluation functions.

## 15. Semantic Equivalence and Optimization

Two programs can differ in syntax yet have the same meaning. We say they are **semantically equivalent** if their denotations are equal across all contexts under consideration.

\[
P_1 \equiv P_2
\quad \text{if} \quad
\llbracket P_1 \rrbracket = \llbracket P_2 \rrbracket
\]

For example, if a DSL specifies pure integer addition with no effects, `x + 0` may be equivalent to `x`:

\[
\llbracket x + 0 \rrbracket(\rho)
= \llbracket x \rrbracket(\rho)
\]

Compilers can use this property to optimize expressions. However, the transformation is valid only when domain assumptions hold. If the expression can error, variable reads can have effects, or arithmetic has special overflow rules, those observable behaviors must be taken into account.

In a workflow, for instance, two declarations can yield the same dependency graph even if written in different source orders. If source order carries no meaning, the compiler can normalize or sort the model. If declaration order determines execution order, reordering can alter the denotation and is disallowed.

Denotational semantics provides a standard for judging optimizations: does the transformation preserve the defined meaning?

## 16. Semantic Preservation During Compilation

When a DSL is compiled to another language or platform, the target program must exhibit the same meaning as the source program. Let:

- \(\llbracket P \rrbracket_S\) be the meaning of the source DSL program.
- \(Compile(P)\) be the generated target program.
- \(\llbracket Compile(P) \rrbracket_T\) be the meaning of the target program.

The semantic preservation goal can be written:

\[
\llbracket P \rrbracket_S
= \llbracket Compile(P) \rrbracket_T
\]

In real systems, an equivalence relation or mapping between source and target result domains may be required rather than demanding identical domains.

For example, a workflow DSL is compiled into a CI configuration. If the DSL specifies that `test` only runs after `compile` succeeds, the target configuration must preserve that condition. Merely generating two jobs with the same names is insufficient; dependency relationships and failure policies must also correspond.

## 17. Common Pitfalls When Defining Denotational Semantics

| Issue | Consequence | Remedy |
|---|---|---|
| Omitting value domain definitions | Unclear what types expressions can return | Define semantic domains and data types |
| Semantic function omits environment | Cannot interpret variables or name scope | Include environment in function signature where needed |
| Mixing environment with mutable state | Update and lookup rules become confusing | Separate environment and store |
| Defining only success cases | Error or missing-value behavior becomes ambiguous | Extend result domain to describe errors/undefined |
| Leaving evaluation order unspecified | Effectful expressions may yield different results | Define evaluation order and effects |
| Defining large constructs independently of subconstructs | Loses compositionality, hard to extend | Define via denotations of components |
| Using notation without explaining symbols | Implementers interpret differently | Define every domain, function, and assumption |
| Optimizing on unstated assumptions | Compiler may alter program behavior | Prove or test semantic preservation |
| Defining loops without non-termination | Model cannot represent all behaviors | Use domains with bottom or fixed-point semantics when needed |

## 18. Verification and Testing Based on Semantics

Denotational semantics can serve as a reference specification for implementations. Verification techniques include:

- **Hand-worked examples**: choose concrete environments and compute denotations of expressions or programs.
- **Semantic-table testing**: for each AST node, construct inputs and expected outputs.
- **Compositionality testing**: verify the denotation of a larger construct by composing the denotations of its parts.
- **Differential testing**: compare results of a reference interpreter with an optimizing compiler or runtime.
- **Equivalence checking**: verify transformations claimed to be meaning-preserving under specified conditions.
- **Property-based testing**: generate diverse ASTs and environments, checking properties like `x + 0` equivalent to `x` when assumptions hold.

For instance, if `Add` is defined over overflow-free integers, one can verify commutativity:

\[
\mathcal{E}(Add(e_1,e_2))(\rho)
= \mathcal{E}(Add(e_2,e_1))(\rho)
\]

However, if the DSL supports strings and `+` means string concatenation, or operand evaluation has effects, the property above may not hold. Every tested property must align with the exact domain and semantic assumptions defined.

## 19. Comprehensive Example: Defining Semantics for an Order-Pricing DSL

Suppose a DSL allows declarations:

```text
price = unitPrice * quantity
discountedPrice = price * (1 - discountRate)
eligible = quantity > 0 and customerActive
```

The abstract model might consist of:

```text
Expr ::= Number(value)
       | Name(identifier)
       | Add(left, right)
       | Multiply(left, right)
       | Subtract(left, right)
       | GreaterThan(left, right)
       | And(left, right)

Declaration ::= Let(name, expression)
```

Value domain:

\[
Value = Decimal + Integer + Boolean
\]

Environment:

\[
Env = Identifier \rightarrow Value
\]

Numeric evaluation functions:

\[
\mathcal{E}(Number(n))(\rho)=n
\]

\[
\mathcal{E}(Name(x))(\rho)=\rho(x)
\]

\[
\mathcal{E}(Multiply(a,b))(\rho)
=\mathcal{E}(a)(\rho)\times\mathcal{E}(b)(\rho)
\]

\[
\mathcal{E}(Subtract(a,b))(\rho)
=\mathcal{E}(a)(\rho)-\mathcal{E}(b)(\rho)
\]

Comparison evaluation function:

\[
\mathcal{B}(GreaterThan(a,b))(\rho)
=\mathcal{E}(a)(\rho)>\mathcal{E}(b)(\rho)
\]

Declaration processing function:

\[
\mathcal{D}(Let(x,e))(\rho)
=\rho[x\mapsto\mathcal{E}(e)(\rho)]
\]

Given input environment:

\[
\rho_0 = \{
unitPrice\mapsto 120000,
quantity\mapsto 2,
discountRate\mapsto 0.1,
customerActive\mapsto true
\}
\]

We obtain:

\[
price = 120000\times 2 = 240000
\]

\[
discountedPrice = 240000\times(1-0.1)=216000
\]

And:

\[
eligible = (2>0)\land true = true
\]

This example demonstrates how a DSL can be defined using small mathematical functions and then composed to specify the meaning of an entire set of declarations. In a real implementation, one must also specify decimal types, precision, rounding, currency units, missing values, and type errors.

## 20. Conclusion

Denotational semantics describes the meaning of a DSL by mapping syntactic constructs to mathematical domains such as values, functions, states, graphs, or business decisions. This approach emphasizes compositionality: the meaning of a larger construct is built from the meanings of smaller components together with combination rules.

For a sound definition, clearly specify abstract syntax, value domains, environments, stores, and semantic functions. Error cases, effects, loops, and non-termination must also be modeled when they fall within the DSL's scope. With a clear semantic definition, development teams can build consistent interpreters or compilers, validate optimizations, and communicate accurately about language behavior.
