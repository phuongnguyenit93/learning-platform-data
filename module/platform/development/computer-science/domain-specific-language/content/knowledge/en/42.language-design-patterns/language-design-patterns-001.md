# Small and Focused Languages in DSL Design

## Learning Objectives

After this lesson, learners can:

- Explain the meaning of a small and focused language in Domain-Specific Language (DSL) design.
- Identify domain boundaries and the set of problems the language needs to express.
- Choose a set of concepts, keywords, data types, and operations that are just sufficient for the goal.
- Design a minimal, consistent, and easy-to-learn grammar.
- Distinguish a small language from a language lacking expressive power.
- Define the semantic core and build composable abstractions.
- Choose between an external DSL, an internal DSL, declarative configuration, and a general-purpose API.
- Keep dangerous or out-of-domain capabilities behind clear boundaries.
- Extend a DSL without turning it into an uncontrollable general-purpose language.
- Test the learnability, correctness, composability, and maintainability of a DSL.

## 1. What Is a Small and Focused Language?

A good DSL typically has a narrow scope and focuses on a meaningful group of tasks. It provides a small number of highly expressive concepts, rather than trying to emulate every capability of a general-purpose programming language.

A small language has just enough grammar, keywords, types, and execution model to describe problems within the chosen scope. A focused language has concepts tightly aligned with a specific domain and avoids introducing features that do not serve that goal.

For example, a DSL for defining discount rules might only need:

~~~text
rule "discount_for_members" {
    when customer.isMember and order.total >= 1000000
    then discount = order.total * 0.1
}
~~~

Users can describe rule conditions and actions without writing classes, loops, threads, sockets, or memory management operations themselves.

A small language does not necessarily have fewer lines of code in every situation. What matters is that the set of concepts, grammar, and semantics are clearly bounded. A DSL can have many built-in operations and still remain focused if all of them serve the same domain and follow a unified model.

### 1.1. Small Does Not Mean Oversimplified

If the language lacks necessary concepts, users will have to create workarounds, duplicate logic, or embed snippets of host-language code. When that happens, a small DSL can become harder to use than a DSL with appropriate abstractions.

### 1.2. Focused Does Not Mean Single-Function Only

A DSL can support many operations as long as they belong to the same domain and compose naturally. A query DSL can support filtering, projection, joining, grouping, sorting, and aggregation; all of them serve data querying.

### 1.3. Narrow Scope Reduces Assumptions

When a DSL only handles one domain, the design can clearly specify data types, permissions, execution order, errors, and limits. Users have to guess behavior far less often.

## 2. Why Design a Small and Focused DSL?

A specialized DSL is often used by many people with varying levels of programming knowledge. A small language helps users learn quickly and helps the system control behavior.

Main benefits:

- **Easy to learn:** fewer keywords, rules, and data types to memorize.
- **Easy to read:** source directly expresses domain intent.
- **Easy to verify:** grammar and semantics have a smaller scope.
- **Safer:** only provides permitted capabilities.
- **Easy to optimize:** the compiler understands the structure and meaning of operations.
- **Easy to document:** examples can cover most usage patterns.
- **Easy to evolve:** changes can be evaluated within a clear scope.
- **Easy to integrate:** the DSL can generate queries, workflows, API calls, or structured configurations.

### 2.1. Reducing Cognitive Load

Users need to understand fewer concepts to complete a task. For example, an alert configuration DSL might only need condition, threshold, window, and action. Users do not need to learn the entire API of the scheduling system if they do not use it directly.

### 2.2. Reducing Accidental Complexity

Accidental complexity is complexity that does not belong to the essence of the problem, arising instead from implementation details. A DSL can hide boilerplate, resource management, and protocol details so users can focus on business decisions.

### 2.3. Restricting Capabilities

If users are only allowed to declare read queries, the DSL does not need to provide arbitrary file-writing operations or shell command execution. Language scope can become part of the security boundary, provided the runtime also enforces that limit.

### 2.4. Increasing Verifiability

A small DSL can define clear invariants, perform more static checks, and create a test suite covering important cases.

## 3. Starting from the Problem Domain

Language design should not start with a list of keywords. Start by understanding the work users need to describe.

### 3.1. Identifying Users

Primary users may be:
- Domain experts.
- Developers.
- Data analysts.
- System operators.
- Business analysts.
- Process configurators.
- Another tool or service that generates DSL automatically.

Each group has different knowledge, goals, and constraints. A DSL for domain experts needs vocabulary close to the business domain; a DSL for developers can allow more technical abstractions.

### 3.2. Identifying Common Tasks

Collect real-world examples:
- Most frequently performed tasks.
- Most frequently changed rules.
- Common mistakes users make.
- Common inputs and outputs.
- Important exceptions.
- Decisions requiring control or auditing.

Repetitive tasks are usually good candidates for a DSL.

### 3.3. Defining Domain Boundaries

Ask clearly where the DSL's responsibility ends. A workflow DSL might describe step order, branching, retries, and compensation, while executing HTTP requests can belong to a separate connector.

Good boundaries help prevent a DSL from cramming scheduling, persistence, security, networking, and user interface into a single grammar.

### 3.4. Defining Non-Goals

List what the DSL is not intended to solve. For example, a policy definition DSL might not support UI creation or arbitrary filesystem access.

Non-goals help reject unsuitable features with solid justification.

### 3.5. Collecting Domain Language

Record the nouns, verbs, states, and relationships that domain experts use. For example, in order management: order, item, reserve, authorize, ship, cancel, and refund.

This vocabulary can become type, operation, and event names in the DSL.

## 4. Choosing the Right Level of Specialization

Not every problem needs a new DSL. You can choose among a general-purpose API, configuration, an internal DSL, and an external DSL.

| Approach | Suitable When | Points to Consider |
|---|---|---|
| Host-language API | Users are primarily developers | Syntax depends on the host language |
| Configuration format | Primarily declaring values and choices | Unsuitable for complex logic |
| Internal DSL | Want to leverage existing type system and toolchain | Grammar is constrained by the host language |
| External DSL | Need custom syntax close to the domain language | Requires parser, compiler, and tooling |
| General-purpose language | Broad problem with unpredictable changes | More capabilities than the domain requires |

### 4.1. When Configuration Is Enough

If users only need to select an endpoint, timeout, and retry count, YAML or JSON may already be sufficient. There is no need to build a new parser just to declare a few values.

### 4.2. When Expressions Are Needed

If users need to combine conditions, perform calculations, and choose branches, an expression DSL may fit better than a plain configuration file.

### 4.3. When Workflows Are Needed

If there are steps, dependencies, parallel branches, timeouts, and compensation, a workflow DSL can express them more clearly than a flat configuration.

### 4.4. When Arbitrary Logic Is Needed

If users need unpredictable algorithms or interactions with many general-purpose APIs, a general-purpose language may be more suitable. The DSL can still invoke controlled extensions.

## 5. Defining the Semantic Core

The semantic core is the foundational set of concepts and rules that determine how the DSL works. Other features should be built on top of this core.

For example, a query DSL might have the core:
- Source.
- Expression.
- Predicate.
- Projection.
- Join.
- Aggregation.
- Ordering.

A workflow DSL might have the core:
- Workflow.
- Step.
- Transition.
- State.
- Branch.
- Event.
- Failure policy.

### 5.1. Small but Expressive Core

The core should have few primitives, yet those primitives must compose to express many use cases in the domain.

### 5.2. Avoid Duplicating Semantics

If two keywords behave almost identically, consider whether both are truly necessary. Two ways to write the same operation can complicate documentation and tooling.

### 5.3. Distinguishing Primitives from Convenience Syntax

A primitive is a foundational operation that the runtime understands directly. Convenience syntax is a shorter form that lowers to primitives.

For example, a `sortBy` operation can be syntactic sugar for an ordering expression and a sort operator.

### 5.4. Defining Semantics Before Syntax

Before choosing brackets or keyword names, describe:
- Inputs and outputs.
- Execution preconditions.
- Side effects.
- Error behavior.
- Evaluation order.
- Null behavior.
- Resource limits.

When semantics are clear, the grammar is easier to design consistently.

## 6. Designing a Minimal Grammar

The grammar specifies valid statements and expressions. A small DSL grammar should have an easy-to-learn structure and avoid excessive exceptions.

### 6.1. Using Consistent Blocks

For example:

~~~text
rule "high_value_order" {
    when order.total >= 1000000
    then markForReview(order)
}
~~~

Blocks can use the same opening and closing rules, helping readers recognize structure.

### 6.2. Avoiding Synonymous Keywords

If the DSL already uses `when` for conditions, do not add `if`, `where`, and `condition` just to express the same idea without semantic differences.

### 6.3. Keeping Precedence Simple

A grammar with many precedence levels and operator overloads can be hard to learn. Provide consistent rules and encourage parentheses for complex expressions.

### 6.4. Prioritizing Readable Structure

A DSL does not need to minimize character count. Clear names and explicit blocks are usually more helpful than overly terse syntax.

### 6.5. Defining Comments and Formatting

Comments, indentation, quote styles, and line continuation need to be specified. An automatic formatter keeps source files consistent.

### 6.6. Error Recovery

The parser should report errors near the mistake and attempt to continue parsing to display multiple helpful diagnostics. It should not generate a cascade of noisy secondary errors.

## 7. Keeping Vocabulary Close to the Domain

Type and operation names should reflect the language domain users already understand.

For example, in a scheduling DSL:

~~~text
schedule "daily_report" {
    at = "08:00"
    on = weekdays
    run generateReport()
}
~~~

Users can understand `schedule`, `at`, `weekdays`, and `run` without needing to know how a thread scheduler works.

### 7.1. Using Nouns for Resources

Names such as `Customer`, `Order`, `Invoice`, or `Dataset` help identify objects.

### 7.2. Using Verbs for Operations

Names such as `reserve`, `approve`, `publish`, or `archive` describe actions.

### 7.3. Using Meaningful States

Enums such as `PENDING`, `APPROVED`, `REJECTED`, and `COMPLETED` express the lifecycle. Avoid free-form strings when the set of states is already defined.

### 7.4. Avoiding Vague Terms

Names like `process`, `handle`, or `execute` can be too generic. When possible, choose names that describe the actual effect.

### 7.5. Language Consistency

Do not mix multiple naming conventions or arbitrary abbreviations. Documentation should specify naming rules and official vocabulary.

## 8. Data Types and a Small Type System

A focused DSL usually does not need hundreds of types. It needs types suited to the domain with clear semantics.

### 8.1. Primitive Types

May include:
- Boolean.
- Integer.
- Decimal.
- String.
- Date.
- Instant.
- Duration.

### 8.2. Domain Types

Domain types represent domain concepts:
- Money.
- CustomerId.
- OrderStatus.
- EmailAddress.
- Percentage.
- DatasetRef.

Using domain types helps the compiler detect mix-ups between values that share a representation but differ in meaning.

### 8.3. Collections

`List`, `Set`, and `Map` may be sufficient for many DSLs. Only add other collection types when there is a concrete use case.

### 8.4. Optional and Nullable

Distinguish between a field that may be absent and a field that may hold `null`. If the DSL does not need nullability, removing this complexity can simplify semantics.

### 8.5. Type Inference

Type inference reduces declaration syntax, but diagnostics should show the type the compiler inferred. For important contracts, explicit type annotations can be useful.

### 8.6. Conversion

Only allow implicit conversions when they cause no surprises. Conversions that may lose precision or change timezones should usually be explicit.

## 9. Limiting Expressions and Control Flow

A small DSL does not need to replicate all control flow from general-purpose languages.

### 9.1. Expressions

May support:
- Literals.
- Field access.
- Arithmetic.
- Comparison.
- Boolean logic.
- Function calls.
- Conditional expressions.
- Collection expressions.

### 9.2. Bounded Control Flow

A rule DSL may only need `when`/`then`. A workflow DSL may need sequence, branch, parallel, and join. It is not always necessary to support arbitrary loops or recursion if the domain does not need them.

### 9.3. Ensuring Termination

For policy or rule engines, limiting loops or recursion helps prevent non-terminating programs. If loops are not needed, keep them out of the core.

### 9.4. Explicit Side Effects

Separate pure expressions from side-effecting actions. This helps both the compiler and users know which expressions can be precomputed, cached, or re-evaluated.

### 9.5. Evaluation Order

Specify short-circuiting, argument order, action order, and behavior when exceptions occur. Small rules like these have a major impact on correctness.

## 10. Composability: Combining Primitives for Use Cases

Composability is the ability to combine small components into larger structures while maintaining consistent semantics.

Query DSL example:

~~~text
orders
    .filter(status == PAID)
    .filter(createdAt >= startOfMonth())
    .groupBy(customerId)
    .sum(total)
~~~

Each operation does one thing:
- `filter` selects records.
- `groupBy` creates groups.
- `sum` aggregates values.

Operations can be combined without inventing a new keyword for every query.

### 10.1. Function Composition

The result of one operation can be the input of the next operation if types are compatible.

### 10.2. Reusing Abstractions

A predicate can be named and reused:

~~~text
let isActiveCustomer = customer.active and customer.verified

customers.filter(isActiveCustomer)
~~~

### 10.3. Pipelines

Pipelines clarify the data flow from source through transformations to result.

### 10.4. Composition Requires Type Compatibility

Not any two operations can be combined. The type system must determine whether the output of the preceding operation fits the input of the following one.

### 10.5. Avoiding Combinatorial Syntax

If every combination gets its own keyword, the grammar grows rapidly. Build a small set of composable primitives instead of adding syntax for every case.

## 11. Abstractions and Escape Hatches

A DSL needs high enough abstractions to simplify work, yet users sometimes need access to lower-level capabilities.

### 11.1. Abstractions

Abstractions hide implementation details and present meaningful domain concepts. For example, `reserveInventory` instead of writing SQL updates and locking records manually.

### 11.2. Escape Hatches

An escape hatch is a way to access capabilities outside the core DSL, such as calling a function written in the host language.

~~~text
rule "custom_check" {
    when extension("risk-engine").evaluate(customer, order)
    then approveIfSafe(order)
}
~~~

### 11.3. Controlling Extensions

Extensions need contracts, types, permissions, timeouts, and error mapping. Arbitrary source code should not be allowed to run with full host process privileges.

### 11.4. Never Let the Escape Hatch Become the Main Path

If most programs must call host code for basic tasks, the DSL may be missing an important abstraction or may have chosen the wrong domain boundary.

### 11.5. Versioning Extensions

Extension APIs need versioning and a compatibility policy. The DSL runtime should detect incompatible extensions before running a workflow.

## 12. Safety Scope and Capabilities

A focused DSL can restrict what programs are allowed to do.

### 12.1. Capability-Based Design

Instead of granting a program access to the entire system, the runtime grants specific capabilities such as:
- ReadCustomer.
- WriteOrder.
- PublishEvent.
- QueryDataset.
- CallApprovedConnector.

### 12.2. Least Privilege

A rule that only needs to read customer data and compute a score does not need permission to submit payments. Restricting capabilities reduces impact if a rule is wrong or abused.

### 12.3. Resource Budgets

A DSL can limit:
- Execution time.
- Number of records read.
- Number of connector calls.
- Memory.
- Number of steps.
- Expression depth.
- Number of parallel branches.

### 12.4. Do Not Rely on Grammar as the Sole Security Mechanism

Even if the grammar lacks a file-read statement, an extension or runtime might still do it. Security boundaries must be enforced at the runtime and operating system levels.

### 12.5. Auditing

Actions with side effects should record identity, operation, resource, timestamp, and outcome according to audit policy.

## 13. Semantic Core and Interpreter/Compiler

A small language can have a simple interpreter or a dedicated compiler. The choice depends on performance, tooling, and deployment goals.

### 13.1. Interpreter

An interpreter reads an AST or IR and executes operations. It is usually easier to build initially and fits when:
- The DSL is small.
- Programs change frequently.
- Compile-time optimizations are not yet necessary.
- Interactive execution or node-by-node debugging is needed.

### 13.2. Compiler

A compiler transforms DSL source into code or bytecode. It can be suitable when:
- The same program is executed many times.
- Aggressive optimization is needed.
- A specific target is required.
- Static checks before runtime are desired.

### 13.3. Shared IR

A semantic core can be represented as an IR and then executed by an interpreter or compiled for multiple targets.

~~~text
DSL Source
    |
    v
Parser
    |
    v
Typed AST / IR
    |             |
    v             v
Interpreter   Code Generator
    |             |
    v             v
Execution     Target Runtime
~~~

### 13.4. Keeping the Core Backend-Independent

Do not embed JVM-specific or database-specific details into the DSL semantics if the language needs to support multiple targets. Backends may have distinct capabilities, but they must adhere to a shared contract.

## 14. Separating the Language from the Host Application

A DSL is often embedded within a larger application. The responsibilities of the DSL and the host must be clearly separated.

### 14.1. DSL Responsibilities

For example:
- Expressing policies.
- Choosing branches.
- Describing queries.
- Defining workflows.
- Specifying operation inputs/outputs.

### 14.2. Host Responsibilities

The host may manage:
- Authentication.
- Secrets.
- Connection pools.
- Database transactions.
- Scheduling.
- Persistence.
- Observability.
- Runtime resource limits.

### 14.3. Boundary Contract

The DSL should only see operations and types exposed by the host. The host is responsible for execution and capability enforcement.

### 14.4. Reducing Coupling

Do not let DSL source depend on internal classes or unstable package names of the host application. Use versioned API contracts or extension interfaces.

## 15. Learnability and Discoverability

A small DSL needs to help users predict how to use it from what they already know.

### 15.1. Principle of Least Surprise

The same construct should behave consistently. If the equals sign inside a block means assignment, do not reuse the same symbol with different semantics without a clear reason.

### 15.2. Discoverability

An editor can suggest:
- Valid keywords.
- Fields and types.
- Callable functions.
- Argument names.
- Enum values.
- Error explanations.

### 15.3. Helpful Diagnostics

Error messages should clearly indicate:
- Error location.
- Expected construct.
- Actual type and expected type.
- Suggested fix if available.
- Link to relevant documentation.

### 15.4. Quick Start

A quick start should let newcomers write and run a small example in a short time, then gradually expand to other concepts.

### 15.5. Consistent Examples

Documentation examples should use the same type, field, and status names so learners do not have to infer multiple sets of terminology.

## 16. Extending a DSL Without Losing Focus

A DSL can evolve over time. Each new feature must be evaluated for its benefit, complexity, and impact on the semantic core.

### 16.1. Feature Requests

For each request, ask:
- Is it a common use case in the domain?
- Can it be expressed with existing primitives?
- Does the feature introduce new semantics?
- Does it make the grammar harder to learn?
- Does it affect security or runtime?
- Is there a way to implement it in a library or extension?

### 16.2. Library Before New Syntax

If an operation can be provided as a function or library without making syntax awkward, consider a library before adding keywords.

### 16.3. Bounded Syntactic Sugar

Syntactic sugar makes source easier to write, but there should not be too many equivalent ways to write the same thing. Each new form increases the burden on the parser, formatter, documentation, and tooling.

### 16.4. Experimental Features

Experimental features can be placed under a namespace or version flag to gather feedback without long-term commitment.

### 16.5. Deprecation

When replacing a feature, provide warnings, a migration guide, and a transition period. Do not remove syntax currently in use without a clear versioning policy.

### 16.6. Complexity Budget

Maintain a qualitative complexity budget: number of keywords, number of block types, number of ways to declare the same concept, number of grammar exceptions, and number of context-dependent behaviors. New features must justify proportional value.

## 17. Design Example: Small DSL for Access Policies

Suppose you need to describe policies for an internal application. The goal is to decide whether a user can read a resource.

### 17.1. Scope

The DSL only describes:
- Subject.
- Resource.
- Action.
- Condition.
- Effect.

The DSL does not manage the identity provider or database itself.

### 17.2. Illustrative Grammar

~~~text
policy "read_own_profile" {
    subject = user
    action = READ
    resource = CustomerProfile

    when resource.ownerId == user.id

    effect = ALLOW
}
~~~

### 17.3. Semantic Core

The core only needs:
- Policy declaration.
- Subject reference.
- Resource reference.
- Action enum.
- Boolean expression.
- `ALLOW` or `DENY` effect.

### 17.4. Second Example

~~~text
policy "admin_read_all_profiles" {
    subject = user
    action = READ
    resource = CustomerProfile

    when user.role == ADMIN

    effect = ALLOW
}
~~~

Both policies share the same types and expressions. No separate keyword is needed per role.

### 17.5. Runtime Contract

The runtime supplies subject and resource context, evaluates policies, and returns a decision. The runtime is responsible for obtaining a trusted identity and enforcing the decision at the endpoint.

### 17.6. Conflict Checking

If an `ALLOW` policy and a `DENY` policy both match, the DSL must define precedence or a combining algorithm. File order should never accidentally determine access permissions.

### 17.7. Safety Limits

Do not provide arbitrary functions with side effects inside policy conditions. Conditions should be pure and have a resource budget so authorization requests cannot hang.

## 18. Design Example: Small DSL for Data Pipelines

A pipeline DSL can describe data sources and transformations.

~~~text
pipeline "monthly_sales" {
    source orders

    filter status == PAID
    filter createdAt in currentMonth()

    group by customerId
    aggregate totalSales = sum(total)

    sort totalSales descending
    output monthly_customer_sales
}
~~~

### 18.1. Domain Concepts

- Source.
- Filter.
- Group.
- Aggregate.
- Sort.
- Output.

This is a small semantic core yet expressive enough for a common set of analytical tasks.

### 18.2. Type Checking

The compiler checks:
- Source `orders` exists.
- `status` is a valid field.
- `total` has a numeric type.
- `customerId` can be used as a group key.
- Output schema matches the aggregation.

### 18.3. Optimization

The engine can push filters down to the database, read only needed fields, and perform aggregation close to where data is stored.

### 18.4. Limits

If users need a specialized statistical algorithm, they can call a registered extension instead of adding an entire math library to the grammar.

## 19. Design Example: Small DSL for Workflows

A workflow DSL can describe bounded sequences and branches.

~~~text
workflow "publish_article" {
    step validateContent

    if content.isApproved {
        step publishArticle
        step notifySubscribers
    } else {
        step requestChanges
    }
}
~~~

### 19.1. Core

- Workflow.
- Step.
- Condition.
- Sequence.
- Branch.

If retries, timeouts, or compensation are needed, they can be attached as policies on steps.

### 19.2. Do Not Embed All Runtime Details

Source code does not need to describe thread pools, database connections, or message broker internals. The runtime manages these details.

### 19.3. State and Resume

If a workflow needs to run for a long time, the runtime persists state and step completions. The DSL only describes transitions and policies meaningful to process designers.

### 19.4. Side-Effect Boundary

Actions like `publishArticle` have side effects. The runtime needs to record state and define retry/idempotency to prevent duplicate publishing when a process crashes.

## 20. Testing a Small and Focused DSL

Even a small DSL needs testing across multiple layers.

### 20.1. Grammar Tests

Test valid and invalid source inputs. Ensure the parser constructs the expected AST structure.

### 20.2. Semantic Tests

Test types, scope, precedence, null behavior, and evaluation order.

### 20.3. Interpreter/Compiler Equivalence

If both an interpreter and a compiler exist, run the same programs and inputs and compare results as well as side effects.

### 20.4. Composition Tests

Verify that primitives compose as expected. For example, `filter` followed by `groupBy` followed by `aggregate` must yield valid types and output.

### 20.5. Negative Tests

Test out-of-domain operations, non-existent fields, wrong types, missing capabilities, and exceeded resource limits.

### 20.6. Usability Tests

Give the DSL to target users and ask them to complete a task. Observe:
- Do they understand the vocabulary?
- Can they predict the structure?
- Do they make repeated mistakes?
- Do error messages help them fix issues?
- Do they need host code for common tasks?

### 20.7. Evolution Tests

When adding features, test old grammars, migrations, formatting, editor support, and backward compatibility.

## 21. Evaluating How Focused a DSL Is

Use the following questions to evaluate the design:

- Do most features serve the same domain?
- Can users complete common tasks without escaping the DSL?
- Are there many redundant keywords or syntaxes with the same meaning?
- Are there too many special cases in the grammar?
- Do users need to know implementation details?
- Can the core be described with a small set of concepts?
- Is the security boundary clear?
- Can source be validated before execution?
- Can new features be added via libraries instead of syntax?
- Can all semantics be explained to newcomers with structured documentation?

A DSL does not need to hit the lowest possible keyword count. The goal is a good ratio between expressive power and the complexity users must understand.

## 22. Signs a DSL Is Losing Focus

### 22.1. Every Use Case Needs a New Keyword

If every new business rule requires its own keyword, the semantic core may not be general enough or abstractions may be overly specific.

### 22.2. Many Ways to Write the Same Thing

Too many aliases and syntactic sugar make it hard for learners to know which form to use.

### 22.3. Syntax Starts Looking Like a General-Purpose Language

If the DSL adds classes, inheritance, threads, pointers, arbitrary file I/O, and dynamic code execution without serving a specific domain, it may have exceeded its scope.

### 22.4. Users Frequently Escape to Host Code

This can indicate the DSL lacks an important primitive. Analyze usage patterns before adding features.

### 22.5. Documentation and Diagnostics Rapidly Grow Complex

If every feature introduces multiple exceptions and hard-to-explain interactions, complexity is growing faster than value.

### 22.6. Unclear Ownership of Semantics

If the DSL, host application, and plugins each define behavior for an operation, users cannot easily tell which contract is authoritative.

## 23. Process for Designing a Small Language

A process can follow these steps:

1. Choose a clear domain and target user group.
2. Collect real tasks and domain terminology.
3. Define non-goals and host application boundaries.
4. List core domain concepts.
5. Choose the smallest semantic core sufficient for the use cases.
6. Define types, expressions, and side effects.
7. Write a consistent grammar.
8. Build an interpreter or compiler prototype.
9. Write examples for common tasks and error cases.
10. Test composition and semantics.
11. Trial with target users.
12. Remove duplicate syntax or unnecessary abstractions.
13. Add controlled extension points.
14. Version the language and build a migration policy.
15. Monitor real-world usage before adding major features.

## 24. Trade-Offs to Consider

| Decision | Benefit | Cost or Risk |
|---|---|---|
| Very small grammar | Easy to learn and parse | May lack expressive power |
| Lots of syntactic sugar | Shorter source code | Increases grammar and documentation size |
| Strong type system | Catches errors early | Increases compiler complexity |
| Broad escape hatch | Flexible | Reduces control |
| External DSL | Syntax tailored to domain | Requires dedicated parser and tooling |
| Internal DSL | Leverages host language | Constrained by host syntax |
| Interpreter | Easy to prototype | Can be slow under heavy execution |
| Compiler | Deep optimization and checking | High build cost |
| Few primitives | Compact semantic core | Requires good composability |
| Many extensions | Easy to expand | Hard to manage compatibility and security |

There is no single best choice for every DSL. Prioritize your specific goals and users.

## 25. Self-Check Exercises

### Exercise 1: Defining the Domain

Choose a problem such as order classification, data querying, or scheduling. Identify the users, inputs, outputs, and non-goals of the DSL.

### Exercise 2: Core Concepts

List five to seven core concepts for the chosen domain. Explain why each concept is necessary.

### Exercise 3: Grammar

Design a small grammar for one operation. Point out keywords, identifiers, literals, and blocks.

### Exercise 4: Primitives and Syntactic Sugar

Choose one convenience syntax and describe how it lowers to primitives. State the benefits of keeping primitives simple.

### Exercise 5: Type System

Identify the necessary types and one type error that the compiler should catch before runtime.

### Exercise 6: Composability

Combine three primitives to solve a new use case without adding keywords. Explain the types between steps.

### Exercise 7: Escape Hatch

Propose an extension point for capabilities outside the core. Specify permissions, input/output contracts, and timeouts.

### Exercise 8: Security Boundary

Design capabilities for a policy DSL allowed only to read a specific group of data. State how the runtime enforces the limit.

### Exercise 9: Usability Test

Design a test with target users to evaluate whether they can write a small program without assistance.

### Exercise 10: Feature Review

There is a proposal to add loops, classes, and arbitrary file I/O to a rule DSL. Use domain fit, complexity, and security criteria to decide which features should be added.

## Conclusion

A small and focused language is a key DSL design pattern: restrict scope to a clear domain, choose a compact semantic core, and provide composable primitives to solve related tasks. Good design starts from users, tasks, and domain boundaries, and only then decides vocabulary, grammar, type system, runtime, and extension points. The language must be expressive enough for common use cases without carrying capabilities and syntax that do not serve the goal. When an escape hatch exists, it must be controlled through contracts, permissions, and resource limits. Testing grammar, semantics, composition, and usability verifies that the DSL is truly easy to learn and use. Across versions, libraries, syntactic sugar, and new features must be evaluated on real value so the DSL continues to evolve while staying focused and consistent.
