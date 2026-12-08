# Introductory Guide to Computer Science Domain-Specific Language

## Learning Objectives

After this lesson, learners will be able to:

- Explain what a DSL is, why a specialized language is created, and how it differs from a general-purpose programming language.
- Identify the basic components of a DSL: lexical structure, syntax, data types, semantics, libraries, and runtime.
- Read language documentation, examples, and error messages systematically.
- Prepare a learning environment and identify the tools needed to write, check, and run DSL programs.
- Write, run, and explain a first program using illustrative syntax.
- Understand variables, data types, expressions, conditionals, loops, functions, and data structures.
- Distinguish between syntax errors, type errors, semantic errors, and runtime errors.
- Apply a workflow of experimenting, debugging, and refining programs.
- Organize exercises by difficulty level and build an effective DSL learning path.
- Recognize how a DSL connects to applications, data, workflows, and external systems.

## 1. What Is a Computer Science DSL?

DSL stands for Domain-Specific Language, meaning a language specialized for a particular problem domain. A DSL is designed to express a specific set of tasks using concepts close to that domain.

Examples:
- SQL focuses on querying and manipulating data.
- Regular expressions focus on describing string patterns.
- CSS focuses on UI presentation.
- A workflow DSL focuses on process steps, conditions, branches, and events.
- A rule DSL focuses on rule conditions and actions.
- A query DSL focuses on filtering, joining, and aggregating data.

In the Computer Science Domain-Specific Language curriculum, learners explore how to describe computer science concepts using purpose-built languages. Topics can include syntax, data types, expressions, queries, rules, workflows, APIs, integrations, performance, and developer tooling.

A DSL is usually not intended to replace all programming languages. It provides a more concise and suitable way to express a particular kind of work. The rest of the application can still be written in a general-purpose language such as Java, Kotlin, Python, C#, or TypeScript.

### 1.1. DSL vs. General-Purpose Language

| Criterion | DSL | General-Purpose Language |
|---|---|---|
| Scope | A specific domain or group of tasks | Many types of applications |
| Vocabulary | Close to domain concepts | More general |
| Structure | Optimized for certain forms of expression | Flexible for many structures |
| Users | Domain experts, developers, or both | Primarily software developers |
| Runtime | May require a dedicated engine or compiler | Usually has a broad runtime ecosystem |
| Examples | SQL, CSS, workflow DSL | Java, Python, C# |

### 1.2. DSL vs. Configuration

A configuration file may also look like a language, but not every configuration file is a DSL. Configuration typically declares values or options. A DSL can describe expressions, relationships, rules, control flow, or executable behavior.

The boundary is not always absolute. A configuration with conditions and expressions can gradually become a DSL.

### 1.3. Internal DSL vs. External DSL

- **External DSL:** has its own syntax and parser, for example a query language written in a separate file.
- **Internal DSL:** built on top of the syntax of a host language, typically using APIs, builders, or function chaining.

An external DSL can be closer to business language but requires a dedicated compiler/parser. An internal DSL reuses the host language's toolchain but is constrained by that language's syntax.

## 2. Why Learn DSLs?

A DSL helps express a task using concepts suited to that task. Users do not need to know every detail of the underlying system to describe what they want.

A good DSL can:
- Make the program's intent clearer.
- Reduce boilerplate code.
- Restrict allowed operations.
- Enable error checking before execution.
- Create optimization opportunities based on domain meaning.
- Allow domain experts to participate in building rules.
- Generate code, query plans, or workflows from a structured description.

For example, instead of manually writing a loop and processing each record:

~~~text
for each order in orders:
    if order.status == "PAID":
        total = total + order.amount
~~~

A query DSL can express:

~~~text
orders
    .filter(status == "PAID")
    .sum(amount)
~~~

The second form expresses the intent of filtering and aggregating. The engine can choose an appropriate execution strategy, such as running in memory or pushing the computation down to the database.

### 2.1. A DSL Does Not Automatically Make a Program Better

A poorly designed DSL can be harder to read than a general-purpose language. A short expression does not guarantee high performance. Learners still need to understand data, types, errors, runtime limits, and the impact of operations.

### 2.2. Understand the Domain Before Learning the Syntax

When encountering a new DSL, identify:
- What problem does the DSL solve?
- Who are the primary users?
- What is the input data?
- What is the output result?
- How does the system execute that description?
- What behaviors are prohibited or restricted?

These questions help guide purposeful reading of documentation instead of merely memorizing keywords.

## 3. Basic Components of a DSL

A DSL can be understood across multiple layers.

~~~text
Source Text
    |
    v
Lexical Structure
    |
    v
Syntax / Grammar
    |
    v
Parsing
    |
    v
AST
    |
    v
Semantic Analysis
    |
    v
Execution / Compilation
    |
    v
Result
~~~

### 3.1. Lexical Structure

Lexical structure defines the smallest units recognized by the parser:
- Keyword.
- Identifier.
- Literal.
- Operator.
- Punctuation.
- Comment.
- Whitespace.

Example:

~~~text
let quantity = 3 + 2
~~~

Can be split into the tokens let, quantity, =, 3, +, 2.

### 3.2. Syntax

Syntax specifies how tokens combine into valid expressions or statements.

For example, the grammar might require variable declarations to follow the form:

~~~text
let <identifier> = <expression>
~~~

When a learner omits the variable name or the equals sign, the parser can report a syntax error.

### 3.3. Semantics

Semantics explains what a program means when executed. The same syntax can have different semantics in different DSLs.

For example, a + b could be numeric addition, string concatenation, or a vector operation depending on the types of the two operands.

### 3.4. Data Types

The type system specifies what kinds of values an expression can produce and which operations are permitted.

### 3.5. Standard Library and Built-ins

A DSL may provide built-in functions, operators, types, and modules, for example:
- String functions.
- Date/time functions.
- Collection operations.
- Math functions.
- Query operators.
- Workflow actions.

### 3.6. Runtime or Execution Engine

The runtime executes the DSL program or compiled program. It can manage memory, state, I/O, transactions, scheduling, and error handling.

### 3.7. Tooling

Tooling includes editor support, syntax highlighting, formatter, linter, validator, debugger, language server, compiler, and documentation.

## 4. In What Order Should You Read DSL Documentation?

When starting a new language, do not read every page from beginning to end without a goal. Look for the sections that help you write and run a small program first.

A useful order:

1. Overview: what problem does the language solve?
2. Installation or setup: which tools need to be installed?
3. Quick start: the smallest runnable program.
4. Syntax: how to write declarations and expressions.
5. Types: data types and conversions.
6. Expressions and control flow: computation and control.
7. Built-in operations: libraries and functions.
8. Errors: how to understand error messages.
9. Examples: representative programs.
10. Reference: detailed lookup when needed.

### 4.1. Distinguishing Tutorials and References

- A tutorial guides the learner through a workflow.
- A reference lists syntax, types, functions, and options.
- A concept guide explains the mindset or model of the DSL.
- An example project shows how components work together in a realistic problem.

Beginners usually need a tutorial first, then use the reference like a dictionary.

### 4.2. Reading Examples Actively

For each example:
- Identify the input.
- Predict the output before running.
- Underline keywords and identifiers.
- Try changing a value.
- Observe the error when deleting a component.
- Explain why the result changes.

Active reading helps build an understanding of semantics rather than just copying syntax.

### 4.3. Note Confusing Rules

Take separate notes on:
- Operator precedence.
- Null behavior.
- Default types of literals.
- Scope rules.
- Evaluation order.
- Default values.
- Error and retry rules.

These are the details that commonly cause bugs as a program grows.

## 5. Preparing the Learning Environment

The specific environment depends on the DSL and toolchain. Before writing programs, identify the required components.

### 5.1. Common Components

- Editor or IDE.
- Runtime or compiler.
- SDK if the DSL depends on a platform.
- CLI to validate, compile, or execute.
- Syntax highlighting plugin.
- Formatter or linter.
- Sample project.
- Test suite or playground.

### 5.2. Checking the Installation

A toolchain usually provides commands to check the version or help:

~~~bash
dsl --version
dsl --help
~~~

These are hypothetical command names for illustration. Use the CLI name from the documentation of the DSL you are learning.

### 5.3. Directory Organization

A simple learning project can have the structure:

~~~text
dsl-learning/
├── README.md
├── examples/
│   ├── hello.dsl
│   ├── expressions.dsl
│   └── conditions.dsl
├── exercises/
│   ├── exercise-01.dsl
│   └── exercise-02.dsl
└── notes/
    └── concepts.md
~~~

Keeping examples small and naming them to reflect their content makes them easy to find later.

### 5.4. Separating Learning and Production Environments

Do not use production credentials or real customer data in exercises. If the DSL can call real APIs, databases, or workflows, use a sandbox, mock service, or synthetic data.

### 5.5. Recording Versions

Record the compiler/runtime version and configuration used for exercises. An example can change behavior when the DSL or runtime is upgraded.

## 6. First Program

The following example uses hypothetical syntax to illustrate a declarative DSL.

~~~text
program "hello" {
    print("Hello, DSL!")
}
~~~

The program has:
- program: declares a program.
- "hello": the program name.
- print: an output operation.
- String literal: the content printed out.

Expected output:

~~~text
Hello, DSL!
~~~

The actual syntax of the DSL you are learning may differ. What matters is understanding how to declare a program unit, invoke an operation, and observe the result.

### 6.1. Modifying the Program

Try changing the string to:

~~~text
print("My first program")
~~~

Run it again and observe the output. Then try:
- Removing the closing parenthesis.
- Removing the quotation marks.
- Changing print to a nonexistent name.
- Passing two arguments instead of one.

Each change can produce a different kind of error.

### 6.2. Reading Output and Exit Status

A CLI typically displays results or errors and returns an exit code. Exit code 0 usually indicates success; a non-zero code usually indicates an error. However, exact conventions depend on the toolchain.

### 6.3. Running and Checking

A basic workflow:
1. Save the file.
2. Run the validator or compiler.
3. Read errors if any.
4. Fix one error at a time.
5. Run again.
6. Record expected and actual results.

## 7. Variables and Values

A variable is a name used to refer to a value.

~~~text
let language = "DSL"
let year = 2026
let isReady = true

print(language)
print(year)
print(isReady)
~~~

Some DSLs use let, var, set, or another declaration syntax.

### 7.1. Immutable and Mutable

- An immutable binding cannot be reassigned after creation.
- A mutable binding can change its value within the allowed scope.

Hypothetical example:

~~~text
let taxRate = 0.1
var quantity = 2

quantity = quantity + 1
~~~

Preferring immutable values when updates are not needed makes programs easier to reason about.

### 7.2. Scope

Scope determines where a name can be used:
- Global scope.
- Module scope.
- Function scope.
- Block scope.
- Local scope.

A variable declared inside a block may not exist outside that block.

### 7.3. Naming

Variable names should reflect meaning. customerCount is usually clearer than x when storing the number of customers. Avoid overly long names or names containing irrelevant information.

### 7.4. Literals

A literal is a value written directly in source:
- 42: integer literal.
- 3.14: decimal or floating literal depending on the DSL.
- "hello": string.
- true: Boolean.
- null: absent value if supported by the DSL.

## 8. Common Data Types

| Type | Description | Example |
|---|---|---|
| Integer | Whole number | 42 |
| Decimal / Float | Number with fractional part | 12.5 |
| Boolean | True or false | true |
| String | Character sequence | "hello" |
| Date | Calendar date | 2026-11-15 |
| DateTime / Instant | Point in time | 2026-11-15T10:30:00Z |
| Enum | Named set of values | PENDING |
| List / Array | Ordered collection of values | [1, 2, 3] |
| Map / Object | Collection of key-value pairs | {name: "An"} |
| Optional / Nullable | Value that may not exist | null or None |

### 8.1. Static and Dynamic Typing

- Static typing checks types before running or before code generation.
- Dynamic typing determines or checks types at runtime.

Some DSLs combine both approaches: static schemas for core data and dynamic values for certain extensions.

### 8.2. Type Inference

The compiler may infer types from expressions:

~~~text
let count = 10
~~~

If the DSL infers count as integer, the user does not need to declare the type explicitly. However, in important APIs or schemas, explicit type declarations can improve documentation and validation.

### 8.3. Type Conversion

Type conversion can be:
- Implicit: performed automatically by the compiler.
- Explicit: explicitly requested by the user.
- Safe conversion: no loss of information according to type rules.
- Narrowing conversion: may lose range or precision.

Do not assume every numeric type can be converted safely.

### 8.4. Null and Optional

Optional and nullable are not the same. Optional means a field may be absent; nullable means a field may hold the value null. Read the DSL's semantics before using them.

## 9. Expressions and Operators

An expression evaluates to a value. Operators combine operands to form new expressions.

### 9.1. Arithmetic

~~~text
let subtotal = unitPrice * quantity
let total = subtotal + shippingFee
let average = total / itemCount
~~~

Common operators: +, -, *, /, %.

### 9.2. Comparison

~~~text
age >= 18
status == "ACTIVE"
balance != 0
~~~

The result is usually Boolean, though a DSL may support three-valued logic when null is present.

### 9.3. Logical

~~~text
isActive and hasPermission
isAdmin or isOwner
not isBlocked
~~~

Some DSLs use &&, ||, ! instead of and, or, not.

### 9.4. Precedence

Precedence determines which operator is evaluated first:

~~~text
a + b * c
~~~

Typically multiplication is performed before addition. Use parentheses to make intent clear:

~~~text
(a + b) * c
~~~

### 9.5. Short-Circuit

With short-circuit AND or OR expressions, the second operand may not be evaluated if the result is already determined. Do not place side effects inside expressions without understanding this rule.

### 9.6. String Expressions

A DSL may support string concatenation, templates, or interpolation:

~~~text
message = "Hello, " + customer.name
~~~

Pay attention to escaping, Unicode, and null handling.

## 10. Control Structures

Control structures decide which statements are executed.

### 10.1. if/else Conditionals

~~~text
if score >= 80 {
    result = "PASS"
} else {
    result = "REVIEW"
}
~~~

The condition must have an appropriate type, usually Boolean.

### 10.2. Multi-Way Branching

~~~text
match order.status {
    PENDING -> processPending(order)
    PAID -> prepareShipment(order)
    CANCELLED -> archiveOrder(order)
    otherwise -> reportUnknownStatus(order)
}
~~~

Pattern matching can make handling enums or data structures clearer than long if/else chains.

### 10.3. Loops

~~~text
for item in items {
    print(item.name)
}
~~~

Some DSLs support while, repeat, or range-based loops. Understand termination conditions and the risk of creating infinite loops.

### 10.4. Break and Continue

- break exits the current loop.
- continue moves to the next iteration.

If the DSL does not support these two keywords, filters or other structures can be used.

### 10.5. Recursion

Recursion is a function calling itself. It requires a base case to stop and a depth limit if the runtime does not optimize tail calls.

## 11. Functions and Logic Reuse

A function groups a piece of logic into a named unit with inputs and output.

~~~text
function calculateTotal(unitPrice: Decimal, quantity: Integer): Decimal {
    return unitPrice * quantity
}

let total = calculateTotal(125000, 2)
~~~

### 11.1. Parameters and Return Values

Parameters are data passed into a function. The return value is the result returned by the function. Some DSLs have procedures or actions that do not return a value.

### 11.2. Pure Functions

A pure function produces the same output for the same input and causes no side effects. Pure functions are easier to test, cache, and optimize.

### 11.3. Side Effects

Side effects may include:
- Writing data.
- Sending messages.
- Calling APIs.
- Printing logs.
- Mutating state.
- Reading the current time.

Side effects must be identified to know which functions can be re-run or optimized.

### 11.4. Reuse and Abstraction

Extracting repeated logic into a function helps avoid copy-paste. However, do not create too many tiny abstractions that force readers to jump across multiple definitions to understand a simple operation.

## 12. Data Structures and Collections

DSLs typically provide lists, maps, records, objects, or tables.

### 12.1. Lists

~~~text
let scores = [75, 90, 82]
let firstScore = scores[0]
~~~

Check whether indexing starts at 0 or 1 and what happens when accessing out of bounds.

### 12.2. Maps

~~~text
let customer = {
    id: "CUS-1042",
    name: "Nguyen An",
    active: true
}
~~~

Maps typically associate keys with values. Records or objects may have fixed schemas and field types.

### 12.3. Collection Operations

Common operations:
- map: transforms each element.
- filter: keeps elements matching a condition.
- reduce: aggregates a collection into a single value.
- find: finds the first matching element.
- any: checks whether at least one element matches.
- all: checks whether all elements match.

Example:

~~~text
let activeNames =
    customers
        .filter(customer.active)
        .map(customer.name)
~~~

### 12.4. Mutation and Immutability

An operation may create a new collection or modify the existing collection. Understand this to avoid accidentally mutating shared data.

### 12.5. Lazy and Eager Evaluation

Eager evaluation computes collection results immediately. Lazy evaluation defers computation until needed. Lazy evaluation can save memory but may cause an expression to execute multiple times if not cached.

## 13. Common DSL Families in Computer Science

There is no single syntax shared by all DSLs. However, many DSLs can be grouped by purpose.

### 13.1. Query DSL

A query DSL describes how to find, filter, join, and aggregate data.

~~~text
orders
    .filter(status == "PAID")
    .groupBy(customerId)
    .sum(total)
~~~

Understand schemas, predicates, null logic, joins, and pagination.

### 13.2. Rule DSL

A rule DSL describes conditions and actions:

~~~text
rule "adult_customer" {
    when customer.age >= 18
    then markEligible(customer)
}
~~~

Understand activation, priority, conflict resolution, and side effects.

### 13.3. Workflow DSL

A workflow DSL describes steps and execution relationships:

~~~text
workflow "onboard_customer" {
    step verifyIdentity
    step createAccount
    step sendWelcomeMessage
}
~~~

Understand states, transitions, branches, retries, timeouts, and compensation.

### 13.4. API DSL

An API DSL describes endpoints, schemas, requests, and responses:

~~~text
operation getCustomer {
    method = GET
    path = "/customers/{customerId}"
    response 200: Customer
}
~~~

Understand contracts, versioning, validation, and authentication.

### 13.5. Integration DSL

An integration DSL describes how to connect services or applications:

~~~text
connector "billing" {
    endpoint = config.billingUrl
    timeout = 5 seconds
    call billing.createInvoice(order)
}
~~~

Understand protocols, credentials, retries, idempotency, and error mapping.

### 13.6. Configuration and Build DSL

These DSLs describe dependencies, build steps, deployments, or configuration. Learners need to distinguish declarative configuration from executable logic.

## 14. From Source to Result: Parser, AST, and Runtime

When a DSL is executed, source text typically passes through multiple stages.

### 14.1. Parsing

The parser checks whether the source conforms to the grammar and builds an internal structure.

### 14.2. Abstract Syntax Tree

An AST represents program structure. For example:

~~~text
let total = price * quantity
~~~

Can be conceptually represented as:

~~~text
VariableDeclaration
  name: total
  initializer:
    Multiply
      Identifier: price
      Identifier: quantity
~~~

### 14.3. Semantic Analysis

The compiler checks:
- Are names declared?
- Are the types of the two operands compatible?
- Does the function exist?
- Is there permission to call that operation?
- Is control flow valid?

### 14.4. Intermediate Representation

IR represents the program in a form that is easier to analyze and optimize than source syntax.

### 14.5. Interpretation and Compilation

- An interpreter reads the DSL structure and executes it directly.
- A compiler transforms the DSL into code or bytecode, which the runtime then executes.

A system may combine both, such as compiling certain expressions and interpreting the remaining parts.

### 14.6. Generated Code

Generated code may be Java, bytecode, SQL, JavaScript, native code, or custom instructions. DSL users usually do not need to edit generated code directly, but should know how to inspect it when debugging or optimizing.

## 15. Run, Check, and Iterate

An effective learning workflow is a tight feedback loop:

~~~text
Write a small change
        |
        v
Validate / Compile
        |
        v
Run the program
        |
        v
Observe the result
        |
        v
Compare with prediction
        |
        v
Fix and try again
~~~

### 15.1. Validate Before Running

If the toolchain includes a validator, run it to catch syntax, type, and contract errors before runtime.

### 15.2. Use Small Inputs

Start with one or two records. Small inputs make it easy to predict outputs and identify causes when results are wrong.

### 15.3. Change One Factor at a Time

When experimenting, change only one expression or one value. Changing multiple things at once makes it hard to tell which change caused the result.

### 15.4. Record Expected and Actual Output

Write down the expected result before running. Then compare it with the actual output. This is a simple way to catch misunderstandings of semantics.

### 15.5. Save Minimal Examples

When encountering a bug, create the smallest example that still reproduces the error. A minimal reproduction speeds up debugging and can become a regression test.

## 16. Recognizing Error Types

Not every error has the same cause or fix.

| Error Type | Typical Stage | Example |
|---|---|---|
| Lexical error | Tokenization | Invalid character |
| Syntax error | Parsing | Missing parenthesis |
| Name resolution error | Name resolution | Using an undeclared variable |
| Type error | Type checking | Adding a number and an unsupported object |
| Semantic error | Semantic checking | Using an operation in an invalid state |
| Runtime error | Execution | Division by zero, timeout |
| Integration error | Calling external system | API returns 503 |
| Logic error | Wrong result though program runs | Inverted business condition |

### 16.1. Reading Error Messages

When receiving an error, look for:
- Error code.
- Message.
- File or module.
- Line and column.
- Source span.
- Expected token or type.
- Cause chain.
- Correlation ID for runtime/integration errors.

### 16.2. Fix Errors from the First Root Cause

One parser error can trigger many cascading errors. Fix the first or root error and re-run, rather than trying to fix all messages at once.

### 16.3. Distinguish Compiler Errors and Program Errors

A compiler reporting a type mismatch differs from a program running successfully yet computing the wrong result. One case requires fixing source or schema; the other requires checking logic.

## 17. Debugging a DSL Program

Debugging is the process of identifying the state and step that cause a program to behave unexpectedly.

### 17.1. Start from a Reproducible Example

Record the DSL source, input, configuration, runtime version, expected output, actual output, and error or trace.

### 17.2. Inspect Layer by Layer

If the program has a compiler:
1. Inspect source.
2. Inspect AST or diagnostics.
3. Inspect IR if available.
4. Inspect generated code if needed.
5. Observe runtime behavior.

You do not need to inspect every layer for every error. Start where the error points.

### 17.3. Logging

Logs record execution milestones. Log enough data to investigate, but do not record secrets or unnecessary sensitive data.

### 17.4. Breakpoints and Stepping

If the debugger supports DSL source mapping, place breakpoints on DSL lines and step through. If debugging only generated code, use source maps or metadata to map back to the DSL.

### 17.5. Inspect State

Observe variables, context, current workflow step, or query results at each point. Verify assumptions about input before concluding the compiler is wrong.

### 17.6. Debugging Integrations

When a DSL calls an external service, record correlation ID, request ID, operation, duration, and error code. Distinguish errors from the DSL, adapter, network, and provider.

## 18. Writing Small Programs Step by Step

A good way to learn is to start from a concrete problem and expand gradually.

Suppose we need to classify orders by total amount.

### Step 1: Identify Input

~~~text
order.total: Decimal
~~~

### Step 2: Identify Rules

- Total amount of 1,000,000 or more: HIGH_VALUE group.
- Otherwise: STANDARD group.

### Step 3: Write the Expression

~~~text
if order.total >= 1000000 {
    category = "HIGH_VALUE"
} else {
    category = "STANDARD"
}
~~~

### Step 4: Test Boundary Data

| Input | Expected |
|---:|---|
| 0 | STANDARD |
| 999999 | STANDARD |
| 1000000 | HIGH_VALUE |
| 1000001 | HIGH_VALUE |

### Step 5: Test Invalid Data

If order.total is null or negative, how does the program handle it? Add validation or rules appropriate to the domain.

### Step 6: Extract into a Function

~~~text
function classifyOrder(total: Decimal): String {
    if total >= 1000000 {
        return "HIGH_VALUE"
    }
    return "STANDARD"
}
~~~

### Step 7: Test

Call the function with boundary values and verify the results. Then try calling it from a workflow or API operation if the DSL supports it.

## 19. Design Mindset: Describe Intent Before Choosing Syntax

A DSL is designed to express intent. When learning, state the problem in natural language first.

Example: "Retrieve paid orders in the month, group by customer, and calculate total amount."

Then identify:
- Data source: orders.
- Condition: status = PAID.
- Time range: within the month.
- Grouping: customerId.
- Aggregation: sum(total).

Only then write the DSL:

~~~text
orders
    .filter(status == "PAID")
    .filter(createdAt in currentMonth())
    .groupBy(customerId)
    .sum(total)
~~~

This approach helps avoid choosing syntax before understanding the problem.

### 19.1. Identify Input and Output

Every program should have clear input and output. Without knowing the expected output, it is very hard to determine whether the program is right or wrong.

### 19.2. Identify Invariants

An invariant is a condition that must always hold, for example quantity must be greater than 0 or a completed order cannot return to the NEW state.

### 19.3. Identify Side Effects

Document which operations only compute and which modify the system. This matters for retries, testing, and optimization.

### 19.4. Identify Errors

State upfront what happens when data is missing, types mismatch, resources do not exist, or external services fail to respond.

## 20. Practice and Building Study Habits

Learning a DSL requires short, consistent practice with feedback.

### 20.1. From Examples to Variations

For each example:
1. Run as-is.
2. Change a literal.
3. Add a condition.
4. Add a data field.
5. Intentionally introduce an error.
6. Explain the difference.

### 20.2. Exercises by Difficulty Level

- Level 1: read and predict output.
- Level 2: modify an expression.
- Level 3: write a function or query.
- Level 4: combine multiple constructs.
- Level 5: handle errors and boundary data.
- Level 6: optimize, test, and explain trade-offs.

### 20.3. Self-Explanation

After completing an exercise, write a few sentences:
- What problem needs to be solved?
- How does the DSL express the problem?
- Why was that construct chosen?
- What special inputs need to be tested?
- What limitations or assumptions remain?

### 20.4. Reviewing Past Errors

Record errors, causes, and fixes. After a while, group errors by syntax, type, logic, runtime, and integration to recognize patterns.

### 20.5. Build a Small Portfolio

Save several programs:
- Data query.
- Classification rule.
- Simple workflow.
- API contract.
- Integration with retry.
- Example with tests.

A small portfolio demonstrates the ability to apply DSLs across multiple contexts.

## 21. Working Safely with Examples and Data

Exercises should use synthetic data.

### 21.1. Sample Data

~~~text
customers = [
    {id: "C-1", name: "An", active: true},
    {id: "C-2", name: "Binh", active: false},
    {id: "C-3", name: "Chi", active: true}
]
~~~

### 21.2. Do Not Use Real Data

Do not put passwords, tokens, card numbers, personal data, or production content into exercises and logs.

### 21.3. Check Side Effects

If a DSL can send emails, create transactions, or write to a database, use a mock or sandbox. Read operations carefully before running in a real environment.

### 21.4. Managing Secrets

Secrets should be supplied through the environment's credential management mechanism. Do not hardcode them in source or commit them to a repository.

## 22. Teamwork and Managing DSL Source

A DSL program also needs to be managed like source code.

### 22.1. Version Control

Store DSL files in Git or an equivalent version control system. Commits should describe behavioral changes, not just say update.

### 22.2. Code Review

Reviewers can check:
- Problem and conditions.
- Input/output.
- Types and validation.
- Side effects.
- Error handling.
- Test cases.
- Performance if relevant.

### 22.3. Formatter

A formatter keeps source consistent in indentation, quote style, line breaks, and block layout.

### 22.4. Linter

A linter can detect unused variables, unreachable branches, dangerous expressions, unbounded queries, or configurations missing timeouts.

### 22.5. Documentation

Each module or workflow should describe its purpose, inputs, outputs, dependencies, error behavior, and examples.

## 23. Testing DSL Programs

Tests verify that a program behaves according to its contract.

### 23.1. Unit Tests

Verify an individual expression, function, or rule in isolation.

### 23.2. Boundary Tests

Test values immediately below, equal to, and immediately above thresholds. For example age 17, 18, and 19 when the condition is age >= 18.

### 23.3. Negative Tests

Use inputs with missing fields, wrong types, null, or out-of-range values to test validation.

### 23.4. Integration Tests

Test the DSL with databases, APIs, or message brokers. Use sandboxes or test doubles if calling real systems is unnecessary.

### 23.5. Regression Tests

When changing rules or queries, re-run old cases to ensure behavior has not changed unexpectedly.

### 23.6. Property-Based Tests

Generate many inputs and check invariants, for example the number of elements after filtering never exceeds the number of input elements.

### 23.7. Snapshot Tests

For structured outputs, snapshot tests can detect changes. Review new snapshots carefully to avoid blindly accepting wrong changes.

## 24. Introductory Performance Concepts

Beginners do not need premature optimization, but should understand a few principles.

### 24.1. Measure Before Optimizing

Do not guess bottlenecks from line counts in source. Use benchmarks and profilers when the program has performance requirements.

### 24.2. Avoid Unnecessary Work

- Do not read data multiple times if results can be safely reused.
- Fetch only required fields.
- Use batching when APIs support it.
- Bound collections and query results.
- Avoid loops without termination conditions.

### 24.3. Understand I/O Cost

A network or database call is usually much more expensive than many arithmetic operations. Reducing round trips can have a much bigger impact than optimizing a small expression.

### 24.4. Understand Code Generation

If the DSL compiles to code, learn how to inspect IR or generated code when needed. Do not edit generated artifacts directly if the toolchain will regenerate them.

### 24.5. Keep Programs Understandable

Premature optimization can make source hard to read and maintain. Prioritize correctness, then measure and optimize what actually matters.

## 25. Common Beginner Mistakes

### 25.1. Memorizing Syntax Without Understanding Semantics

Knowing how to write filter is not enough; you need to understand when the predicate is evaluated, how null is handled, and whether results are computed eagerly.

### 25.2. Ignoring Data Types

A value "10" is a string, whereas 10 may be an integer. Comparing or adding these two types may be invalid or produce different results.

### 25.3. Not Reading Error Messages

Error messages usually indicate the file, position, and expected type/token. Read the first part of the error before editing source.

### 25.4. Changing Too Many Things at Once

When errors occur, change one part at a time and re-run to find the cause.

### 25.5. Using Overly Large Data Before Understanding the Program

Start with small inputs. Once results are correct, scale up to check performance and limits.

### 25.6. Failing to Test Boundary Values

Bugs often appear at null, empty lists, zero, negative numbers, maximum values, and date transitions.

### 25.7. Confusing Runtime Errors with Logic Errors

A program running without errors does not mean the result is right. Always have expected outputs or invariants to verify against.

### 25.8. Copying Examples Without Modifying Them

Modify examples and predict the results. If you only copy, it is hard to know whether you actually understand.

### 25.9. Ignoring Versions

Syntax or runtime behavior can change across versions. Check the documentation for the exact version in use.

### 25.10. Not Recording Reproduction Steps

When asking for help, provide minimal source, input, expected output, actual output, and toolchain version. This helps others assist accurately.

## 26. Recommended Learning Roadmap

A roadmap can be divided into stages.

| Stage | Content | Expected Outcome |
|---|---|---|
| 1. Familiarization | DSL, environment, first program | Run basic examples |
| 2. Syntax | Tokens, grammar, variables, expressions | Read and write simple source |
| 3. Data types | Primitives, collections, records, null | Define properly typed inputs/outputs |
| 4. Control flow | Conditionals, loops, functions | Build structured logic |
| 5. Domain modeling | Queries, rules, workflows, or APIs | Express a realistic use case |
| 6. Errors | Validation, runtime, integration errors | Handle abnormal situations |
| 7. Testing | Unit, boundary, integration, regression | Prove behavior |
| 8. Performance | Profiling, query plans, code generation | Find and resolve bottlenecks |
| 9. Project | Combine multiple components | Build a complete small application |

### 26.1. Basic Milestone

Learners can:
- Read a DSL example and explain each component.
- Write short programs with variables and expressions.
- Use conditionals and collections.
- Identify syntax and type errors.
- Run simple tests.

### 26.2. Applied Milestone

Learners can build small queries, rules, or workflows, use schemas, handle errors, and write tests.

### 26.3. Advanced Milestone

Learners can read IR or generated code, evaluate optimizations, design integration contracts, and analyze runtime trade-offs.

## 27. Practice Exercises

The exercises below use illustrative syntax. Adapt them to the actual syntax of the DSL you are learning.

### Exercise 1: Hello

Write a program that prints the DSL name and a greeting. Explain the tokens and statements used.

### Exercise 2: Calculation

Declare price and quantity, compute subtotal, and print the result. Try quantity equal to 0 and negative numbers.

### Exercise 3: Classification

Write a conditional classifying a number as negative, zero, or positive. Test boundary values.

### Exercise 4: Collection

Given a list of numbers, filter even numbers and compute the sum. Compare results using a loop versus a collection pipeline.

### Exercise 5: Function

Write a function calculating total with tax. Specify input types, output type, and rounding rules.

### Exercise 6: Record

Create a Customer record with id, name, and active. Write an expression retrieving active customers.

### Exercise 7: Query

From a list of orders, filter paid orders and group by customerId.

### Exercise 8: Rule

Write a rule flagging an order for review if total exceeds a threshold or riskScore is high.

### Exercise 9: Workflow

Describe an order creation flow consisting of validate, reserve inventory, authorize payment, and confirm. Define behavior when payment fails.

### Exercise 10: Error Handling

Create an integration call simulating a timeout. Design bounded retries and a manual review branch when retries are exhausted.

### Exercise 11: Testing

Write tests for normal values, null, empty list, and values near thresholds.

### Exercise 12: Explaining a Program

Choose an example you wrote and explain its input, output, semantics, side effects, possible errors, and how to test it.

## 28. Introductory Glossary

| Term | Meaning |
|---|---|
| DSL | Domain-Specific Language |
| Domain | Field or group of problems being modeled |
| Syntax | Formal rules of source structure |
| Semantics | Meaning and behavior of a program |
| Token | Lexical unit |
| Grammar | Rules for combining tokens |
| Parser | Component that analyzes syntax |
| AST | Abstract Syntax Tree |
| Type system | Rules for data types |
| Runtime | Execution environment |
| Compiler | Translates source into another executable form |
| Interpreter | Executes source or representation directly |
| IR | Intermediate Representation |
| Scope | Region where a name is accessible |
| Literal | Value written directly in source |
| Expression | Construct that evaluates to a value |
| Statement | Command that performs an action |
| Side effect | Observable effect beyond the return value |
| Validation | Checking data or contracts |
| Debugging | Investigating and fixing errors |
| Benchmark | Controlled performance measurement |
| Profiling | Collecting runtime behavior data |
| Optimization | Transformation to improve a target metric |
| Regression test | Test detecting broken existing behavior |

## 29. Self-Study Checklist

Before moving to the next topic, learners can self-check:

- [ ] I can explain what problem the DSL solves.
- [ ] I can distinguish a DSL from general-purpose languages and configuration files.
- [ ] I know how to locate the quick start, syntax reference, and error guide.
- [ ] I have run a small program.
- [ ] I understand variables, literals, types, and expressions.
- [ ] I can use basic conditionals, loops, or functions.
- [ ] I know the inputs and outputs of my program.
- [ ] I can distinguish syntax, type, semantic, and runtime errors.
- [ ] I can create a minimal reproduction example for a bug.
- [ ] I know how to write tests for normal and boundary cases.
- [ ] I use synthetic data and manage secrets safely.
- [ ] I know which compiler/runtime version I am using.

## Conclusion

Learning a Computer Science DSL effectively begins with understanding the problem domain and the purpose of the language, then exploring syntax, data types, semantics, runtime, and supporting tools. Beginners should run a small program, modify one piece at a time, predict outputs, and read errors layer by layer. Once comfortable with variables, expressions, control flow, functions, and collections, they can advance to queries, rules, workflows, APIs, and integrations. Practicing with small inputs, synthetic data, boundary tests, and reproducible examples reinforces understanding. After the program is correct, benchmarks and profiling show where optimization is needed. This step-by-step path builds the foundation to read, write, test, and apply DSLs to real-world computer science problems.
