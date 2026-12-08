# What is an Internal DSL?

An **Internal Domain-Specific Language (Internal DSL)** is a domain-specific language built inside a host programming language. It uses the syntax, constructs, and mechanisms already available in the host language to create an expressive style suited to a specific domain. Therefore, an internal DSL is also commonly referred to as an **embedded DSL**.

For example, a test program may use constructs such as `describe`, `context`, `it`, and `expect` to describe the behavior to be tested. A build configuration file may use `plugins`, `dependencies`, and `tasks` to declare how software is built. The author is still using a host language, but a set of APIs and conventions is designed to express specialized work.

In the topic of distinguishing internal DSLs and external DSLs, the core point is how the specialized language is integrated and parsed. An internal DSL relies on the host language; an external DSL has its own syntax and usually requires its own parser. Both approaches can address the same business domain, but they provide different experiences for writing, checking, and maintenance.

## 1. Concept of an Internal DSL

An internal DSL is a specialized abstraction layer expressed using the components of an existing programming language. The host language provides foundational syntax such as function calls, expressions, code blocks, lambdas, operators, data types, and module mechanisms. The DSL library combines those components to create a writing style close to the domain's concepts.

For example, instead of writing many conditional statements to describe a rule, an application can provide a DSL-style API:

```kotlin
rule("free-shipping") {
    whenOrder { total >= 1_000_000 }
    then { shippingFee = 0 }
}
```

This is illustrative syntax for an internal DSL in Kotlin, not a built-in library. The reader sees the rule name, condition, and action in domain terms. The words `rule`, `whenOrder`, and `then` are actually provided by functions and types in the host program. The DSL processor defines what they mean.

An internal DSL usually does not have a completely independent grammar. The host language's compiler or interpreter parses the underlying syntax first; the DSL's functions and objects then process the structure created by the author.

## 2. Why is it called “internal” or “embedded”?

The word “internal” refers to the fact that the DSL is built inside the syntax and environment of a host language. It does **not** mean that the DSL is only used internally within a company, is non-public, or is not used by external users.

Similarly, “embedded” does not necessarily mean a code snippet is textually inserted in the middle of a program. The DSL is embedded at the language level: domain-specific expressions are valid expressions of the host language, typically implemented through a library.

The relationship can be visualized as follows:

```text
Host language (Kotlin, Ruby, Scala, Java, ...)
    |
    +-- Foundational syntax and mechanisms
    |     - functions and methods
    |     - lambdas / blocks
    |     - data types and objects
    |     - operators and expressions
    |
    +-- Internal DSL library
          - domain vocabulary
          - expressive constructs
          - rules and semantics
          - validation and execution
```

The DSL author uses constructs of the host language to describe the problem. The DSL library receives those calls and translates them into appropriate actions, data structures, or intermediate representations.

## 3. Common Characteristics

### 3.1. Based on the Host Language's Syntax

An internal DSL cannot arbitrarily invent every symbol or grammar rule like an independent language. It must follow what the host language allows. For example, an embedded DSL in Java typically uses method calls, interfaces, lambdas, and method chaining; a DSL in Ruby can leverage blocks and flexible method call syntax.

This constraint lets the DSL reuse the parser, compiler, type system, and development tools of the host language. In return, the designer must be creative within the bounds of the available syntax.

### 3.2. Using APIs to Create Domain Vocabulary

Function, method, type, and property names become the vocabulary of the DSL. For example, a query DSL might have `select`, `from`, `where`, `groupBy`, and `orderBy`. A routing DSL might have `route`, `path`, `get`, and `authenticate`.

The quality of a DSL depends heavily on naming. An API with obscure technical names does not become a readable DSL simply because it uses method chaining.

### 3.3. Combining Function Calls, Method Chaining, and Lambdas

Common patterns include:

- **Fluent API:** chaining multiple method calls to express an operation sequentially.
- **Builder:** using a builder object to describe a complex structure through declarative steps.
- **Lambda or block:** grouping related expressions into a contextual block.
- **Extension function or extension method:** adding convenient expressions without modifying the original type, if the language supports it.
- **Operator overloading:** defining domain meaning for certain operators when using them makes expressions easier to understand.
- **Specialized data types:** representing domain concepts and constraining values using the host language's type system.

Not every DSL needs all of these techniques. They are tools for creating an expressive experience and should be chosen based on domain needs and host language characteristics.

### 3.4. Leveraging Host Language Tooling

Because the DSL is valid code in the host language, developers can usually use existing IDEs, formatters, debuggers, package management systems, type checking, and testing tools. The exact level of support depends on the language and library design.

## 4. Familiar Examples of Internal DSLs

### 4.1. Gradle Kotlin DSL

Gradle supports writing build configurations using Kotlin DSL. Part of a configuration might look like this:

```kotlin
plugins {
    kotlin("jvm") version "2.0.0"
}

dependencies {
    implementation("org.example:library:1.0")
    testImplementation("org.example:test-library:1.0")
}

tasks.test {
    useJUnitPlatform()
}
```

The snippet uses Kotlin syntax while providing specialized blocks and functions such as `plugins`, `dependencies`, and `tasks.test`. The author describes plugins, library dependencies, and task configuration. Gradle provides the API along with the semantics to process those declarations.

### 4.2. RSpec in Ruby

RSpec is a Ruby testing framework with a DSL syntax for describing behavior:

```ruby
describe "Order" do
  context "when the order is paid" do
    it "can be shipped" do
      expect(order).to be_shippable
    end
  end
end
```

The words `describe`, `context`, `it`, and `expect` form a vocabulary close to how testers describe requirements. They are Ruby methods and block mechanisms organized by RSpec into a DSL.

### 4.3. HTML DSL in Kotlin

Kotlin allows creating builder-style DSLs using lambdas with receivers. A UI library can provide nested syntax like the following:

```kotlin
html {
    head {
        title { +"Home Page" }
    }
    body {
        h1 { +"Hello" }
        p { +"This is the page content." }
    }
}
```

This is an illustrative example of the Kotlin HTML DSL style. The functions `html`, `head`, `body`, `h1`, and `p` can build a tree of HTML elements. Lambdas with receivers allow nested functions to be called within the appropriate builder context. The `+` operator can be defined by the library to add text content to the current node.

### 4.4. Fluent API in Java

Java does not have flexible customizable block syntax like Ruby, but it can still create internal DSLs using method call chaining:

```java
Query query = Query.from("orders")
    .select("customer_id", "total")
    .where(eq("status", "PAID"))
    .orderBy(desc("total"));
```

This is a hypothetical API example. The methods `from`, `select`, `where`, and `orderBy` form a chain describing a query. The builder can store the query structure as an intermediate object, then translate it into SQL or execute it with another engine.

The examples above show that internal DSLs are not tied to a single specific language. Any language with suitable mechanisms for building specialized APIs can support some form of embedded DSL.

## 5. How Does an Internal DSL Work?

An internal DSL is typically implemented as a library. The library defines the functions, methods, types, and objects that the author uses to describe the domain. When the program runs or is compiled, the host language processes the syntax and invokes the library's components.

General workflow:

1. **The author creates DSL expressions:** calls functions, creates builders, passes lambdas, or chains methods.
2. **The host language parses the code:** the parser of Kotlin, Ruby, Java, or the respective language determines the program structure.
3. **Host language checks:** the compiler or runtime environment checks syntax, names, types, and rules of the host language.
4. **The DSL library receives calls:** DSL functions and objects record the structure or execute logic.
5. **The DSL processes the model:** the library may build an AST/intermediate object, validate rules, generate code, build queries, or execute actions.
6. **The result is used:** the program receives the result, generates configuration, runs a workflow, or passes expressions to another system.

For example, a query DSL might not execute the query immediately when `where` is called. Instead, it builds an expression tree containing tables, conditions, and sort order. A later step checks types and translates that tree into SQL.

### 5.1. Immediate-Execution DSLs and Model-Building DSLs

There are two common implementation approaches:

- **Direct execution:** DSL calls perform actions immediately when invoked. For example, an automation DSL might call an API or update configuration at runtime.
- **Build a model first:** DSL calls create a data structure describing intent; the program validates, optimizes, or transforms that structure before executing. Query builders commonly use this approach.

The second approach helps validate the entire model before causing side effects, and makes it easier to generate documentation or target multiple backends. The first approach can be simpler and more direct, but pausing, inspecting, or transforming the entire expression can be harder.

## 6. Techniques for Designing Internal DSLs

### 6.1. Fluent API and Method Chaining

A fluent API allows chaining multiple methods, where each method returns an object that continues to support subsequent operations.

```java
Report report = Report.builder()
    .forPeriod(startDate, endDate)
    .groupBy("region")
    .include("revenue")
    .sortDescending("revenue")
    .build();
```

This example describes building a report through a sequence of steps. Method names should reflect business meaning, and return types can restrict which operations are valid at each stage. For instance, after `build()`, configuration methods should no longer be callable.

### 6.2. Builders and Nested Structures

Builders are suitable when a DSL needs to describe a structure composed of many parts. Nested functions clearly express parent-child relationships:

```kotlin
pipeline {
    stage("build") {
        step("compile")
        step("package")
    }
    stage("test") {
        step("unit-tests")
    }
}
```

This is illustrative syntax. `pipeline`, `stage`, and `step` can build a configuration tree for a workflow. The nested structure helps readers see which stages and steps belong together.

### 6.3. Lambdas with Receivers

In Kotlin, a function type like `Order.() -> Boolean` describes a lambda executed in the context of an `Order`. Inside the lambda, properties of the receiver object can be accessed without writing the variable name each time:

```kotlin
fun eligible(order: Order): Boolean = with(order) {
    total >= 1_000_000 && status == OrderStatus.PAID
}
```

When a DSL library defines a function accepting a lambda with a receiver, it can provide concise syntax such as `whenOrder { total >= 1_000_000 }`. This mechanism brings expressions closer to domain language, though readers need to understand which object is the current receiver.

### 6.4. Data Types and Static Checking

Dedicated types can be created to avoid confusion between values that share the same storage type. For example, `CustomerId` and `OrderId` may both be represented as strings, but should not be accidentally passed in place of one another. Domain types, generics, interfaces, and overloads can help the compiler catch certain errors before runtime.

Not all business conditions can be checked statically. Conditions that depend on actual data, user permissions, or system state usually require runtime validation.

### 6.5. Operators and Domain-Near Syntax

Some languages allow redefining the meaning of operators or provide infix syntax. This can make expressions more natural, such as `price is greaterThan threshold` or combining conditions with logical operators.

However, operator overloading should not be overused. If the `+` operator is used to add money, concatenate strings, and also add conditions to a query tree, readers will struggle to predict its meaning. Use special syntax only when the meaning is consistent and familiar.

## 7. Advantages of Internal DSLs

### 7.1. Leveraging the Existing Ecosystem

An internal DSL reuses the compiler, parser, IDE, formatter, testing tools, and libraries of the host language. The development team does not necessarily have to build the entire language toolchain from scratch.

### 7.2. Easy Integration with Existing Programs

Because the DSL is implemented in the same language as the application, it can directly access the program's data types, modules, functions, and libraries. It is not necessarily required to create a separate parser process or an intermediate format across system boundaries.

### 7.3. Leveraging Type Checking

When the host language has a static type system, some errors such as calling the wrong method, passing the wrong type, or missing parameters can be caught during compilation. This depends on how the DSL is designed and does not replace runtime validation of business rules.

### 7.4. Easier to Learn for Those Who Know the Host Language

Developers familiar with Kotlin can learn a Kotlin DSL faster because they already know lambdas, extension functions, and data types. Similarly, Ruby users can recognize blocks and method calls in RSpec.

### 7.5. Easy to Reuse and Test

Internal DSLs are typically packaged as libraries, which can be modularized, unit tested, and reused across multiple projects. If the DSL produces an intermediate model before execution, the model structure can be tested independently of external systems.

## 8. Limitations and Costs of Internal DSLs

### 8.1. Constrained by Host Language Syntax

Designers cannot freely invent a completely new grammar. The syntax may be verbose or contain parentheses, dots, and function names unfamiliar to domain experts. A desired expression may not be naturally expressible in the host language.

### 8.2. Users Need to Know the Host Language

Internal DSLs are usually best suited for programmers or people familiar with the host language environment. Business experts who do not know Kotlin, Ruby, or Java may find it difficult to read and modify expressions, even if function names use domain terminology.

### 8.3. Difficult to Separate DSL Syntax from Program Code

Because the DSL is host-language code, an expression may call functions or operations outside the intended scope if the library does not strictly control access. It can also be hard to tell whether a code block is declarative configuration or arbitrary logic.

### 8.4. Risk of Creating Overly Complex APIs

If a DSL has too many overloads, extensions, generics, operators, and builder types, error messages can become cryptic. Users have to understand implementation details to see why an expression fails to compile.

### 8.5. Tightly Coupled to the Platform

DSL expressions may depend on a specific version of the host language, library, or framework. If an application migrates from one language to another, the DSL and existing expressions may have to be rewritten.

### 8.6. Not Automatically Secure

An internal DSL runs inside the host language environment and can inherit the program's access privileges. If untrusted users can provide DSL code, sandboxing, API restrictions, permission checks, and resource limits must be considered. Calling an API a DSL does not automatically create a security boundary.

## 9. Comparing Internal DSLs and External DSLs

| Criterion | Internal (Embedded) DSL | External DSL |
|---|---|---|
| Syntax | Based on host language syntax | Has its own grammar |
| Parsing | Uses the host language's parser | Usually requires a custom parser or parser generator |
| Tooling | Can reuse the host language's IDE, debugger, and type system | Needs dedicated tooling or additional IDE integration |
| Users | Usually programmers who know the host language | Can be designed for domain experts who do not know the host language |
| Syntactic freedom | Constrained by the host language | More independent control over syntax |
| Integration | Direct with application code and types | Usually requires translation via AST, data, or protocols |
| Maintenance | Depends on the DSL library and host language version | Depends on the DSL's parser, runtime, and tooling |
| Examples | RSpec, Gradle Kotlin DSL, builder DSLs in Kotlin | SQL, regex, configuration languages with dedicated grammars |

Neither kind is always better. An internal DSL is advantageous when users are primarily programmers, the host language is suitable, and application integration is important. An external DSL is better suited when independent syntax is needed, expression capabilities must be tightly restricted, or users should not need to know a host programming language.

## 10. When Should You Choose an Internal DSL?

An internal DSL is usually a reasonable choice when:

- The development team already uses a stable host language.
- DSL authors are mainly programmers or people who can learn the host language.
- Tight integration with existing data types, libraries, and modules is required.
- The host language's syntax is flexible enough to express domain concepts.
- You want to leverage the existing type system, IDE, debugger, and testing tools.
- The DSL scope is relatively small and can be provided as a library API.

An internal DSL may not be suitable if business experts need to write rules themselves without knowing the host language, if the specialized syntax must differ greatly from the host language syntax, or if an independent format is needed that can be exchanged across multiple platforms.

### Questions to Support the Decision

1. Who will read and write the expressions: programmers, business experts, or both?
2. How familiar are the users with the host language?
3. Can the host syntax clearly express domain concepts?
4. Does the DSL need immediate execution, or does it need to be stored and exchanged as an independent document?
5. Which operations must expressions be strictly restricted to?
6. Is the level of dependency on the framework or host language version acceptable?
7. Does the cost of building a custom parser for an external DSL outweigh the benefits of independent syntax?

## 11. Principles for Designing a Usable Internal DSL

### 11.1. Start from the Domain Language

Gather the concepts, actions, and rules that people in the domain commonly use. Name APIs after those concepts, while keeping meanings consistent. Do not start by showing off advanced features of the host language.

### 11.2. Keep Syntax Small and Consistent

Provide only the constructs needed for common scenarios. If two functions have similar meanings, state the difference clearly. Avoid multiple different ways of writing the same behavior without good reason.

### 11.3. Use Types to Eliminate Invalid States

Design builders in stages so that only valid operations can be called. For example, a query builder only allows calling `where` after a data source has been selected. Data types can help restrict the order of operations and catch errors early.

### 11.4. Clarify Lambda Context

When using lambdas with receivers or nested blocks, authors must know which object an expression is operating on. Clear parameter names, concrete types, and reasonable nesting structures help reduce confusion.

### 11.5. Provide Error Messages in Domain Language

Messages like “No applicable overload found” are often hard for DSL users to understand. Contextual errors can be added, such as “Condition `total` requires a Money value but received Percentage.” Documentation should explain valid structures and provide examples.

### 11.6. Separate Description from Side Effects When Needed

If a DSL describes critical workflows, consider building an intermediate model before execution. This allows validating, previewing, logging, and approving expressions before causing side effects on the system.

### 11.7. Write Tests for Both Syntax and Semantics

Tests should cover valid expressions, invalid expressions, wrong types, edge cases, and execution results. If the DSL produces an AST or configuration, intermediate structures can be tested to catch unintended changes.

## 12. An Example of Designing an Internal DSL from Scratch

Suppose an application needs to describe eligibility conditions for a promotion. The business rule is that the customer must be active and their annual spending must be at least 5,000,000 VND.

### 12.1. Direct Expression in the Host Language

```kotlin
fun isEligible(customer: Customer): Boolean {
    return customer.isActive && customer.yearlySpend >= 5_000_000
}
```

This style is clear to Kotlin programmers, but if there are many similar rules, readers may want a unified expressive structure for conditions and actions.

### 12.2. Proposed DSL Syntax

```kotlin
eligibilityRule("loyal-customer") {
    require { isActive }
    require { yearlySpend >= 5_000_000 }
}
```

This is illustrative syntax. The DSL expresses the rule using `require` blocks, while the name `loyal-customer` identifies the rule. If the library defines `require` to take a lambda with `Customer` as its receiver, each condition can access customer properties directly.

### 12.3. Structure the Library Can Build

Instead of executing immediately, the library can store the two conditions as a list of expressions or check functions:

```text
EligibilityRule
  name: "loyal-customer"
  conditions:
    - customer.isActive == true
    - customer.yearlySpend >= 5_000_000
```

When receiving a customer, the evaluator checks each condition and returns the result. A complete system can also return reasons for ineligibility so the UI can explain them to users.

### 12.4. Things to Determine Before Implementation

- Is `yearlySpend` calculated by calendar year, fiscal year, or the last 12 months?
- Does total spending include cancelled or refunded orders?
- What is the currency unit, and how are foreign-currency transactions handled?
- If spending data is not yet synchronized, is the condition considered false, undetermined, or pending?
- Are the two conditions combined with AND, or can OR be used?
- Who has permission to change rules, and when do new rules take effect?

These questions show that syntax design is only part of a DSL. Domain semantics must be defined first so the library performs exactly what the expression describes.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| An internal DSL is a language used only inside a company | “Internal” refers to the DSL being embedded inside a host language |
| An internal DSL is not a real language | It is a way of organizing syntax and APIs to express a domain; it still relies on a host language |
| Every fluent API is a good DSL | A fluent API is just a technique; a DSL needs clear domain vocabulary and semantics |
| With an internal DSL, there is no need to understand the host language | Authors still have to follow the syntax and rules of the host language |
| Internal DSLs are always easier to read than external DSLs | Readability depends on the users and how it is designed |
| Nested lambdas automatically create a DSL | Lambdas are only a mechanism; domain meaning must be defined by the library |
| Internal DSLs are automatically secure | Permissions and side effects depend on the exposed APIs and the execution environment |

## 14. Conclusion

An internal DSL is a specialized language built using the syntax and mechanisms of a host programming language. It is typically implemented as a library with functions, methods, builders, lambdas, data types, and fluent APIs that carry domain meaning.

Its main advantages are leveraging an existing parser, type system, and development tools while integrating directly with the program. Its main limitations are that syntax is constrained by the host language and authors usually need to understand that language. When choosing an internal DSL, consider who will use it, whether host syntax can express the domain naturally, the required level of integration, and how execution behavior will be controlled.

A good internal DSL does not just make code look different. It creates a consistent expression with clear meaning and helps users describe domain work more effectively.
