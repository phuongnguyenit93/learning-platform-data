# Comparing Expressiveness

## Internal DSLs and External DSLs

In domain-specific language (DSL) design, there are two common organizational approaches: building a language directly inside an existing programming language or creating a language with its own syntax. The first approach is usually called an **internal DSL** (embedded DSL); the second is an **external DSL**.

Both approaches aim to help users express concepts and rules of a problem domain. The difference lies in where syntax is defined, how programs are parsed, and how much freedom there is when designing expressions. An internal DSL relies on the syntax, data types, and tooling of a host language. An external DSL can define syntax and semantics independently of the implementation language.

When comparing them, **expressiveness** must be understood broadly. Expressiveness is not merely how many things a language can compute or how many statements it has. In a DSL, expressiveness also shows in whether users can describe domain concepts accurately, write necessary rules, state intent clearly, guard against invalid cases, and maintain expressions as requirements change.

Therefore, there is no universal conclusion that internal DSLs are always stronger because they inherit a host language, or that external DSLs are always better because they have dedicated syntax. You must evaluate based on the domain, users, task types, deployment environment, and the development team's capabilities.

## What Aspects Does Expressiveness Include?

Before contrasting the two types of DSLs, expressiveness should be broken down into observable aspects.

### Accurately Expressing Domain Concepts

A DSL is expressive when its vocabulary and structures reflect the concepts people working in the domain actually use. In a sales system, concepts such as order, customer, line item, payment, and refund may be central. In an infrastructure DSL, resources, networks, permissions, and desired state may matter more.

If users must continually translate a domain concept into multiple obscure technical constructs, the language may be computationally expressive yet poorly expressive for the domain. Conversely, syntax close to business language can make intent clearer even if it does not provide many general-purpose control structures.

### Conciseness and Directness

A concise expression can highlight intent by omitting repetitive boilerplate. For example, a query statement declaring filter conditions and grouping is usually more direct than a loop manually managing a result set. However, excessive brevity can hide default rules, execution order, or side effects.

Conciseness is useful when readers can still infer exact behavior. You should evaluate how many concepts users must memorize, how much information is hidden, and the ability to trace causes when errors occur.

### Composability and Extensibility

A language with good composability allows combining small expressions into larger expressions while preserving meaning. A DSL also needs ways to extend—adding terms, operations, rule types, or library integrations—without making syntax cluttered.

Internal DSLs typically leverage functions, classes, generics, lambdas, and modules of the host language to compose expressions. External DSLs can design custom composition structures, such as nested expressions, modules, imports, or extension points. Each approach has its own limits and costs.

### Expressing Constraints and Invalid Cases

Expressiveness also includes expressing what is *not allowed*. For example, an operation applies only to a Money type, an action is only valid when an order is in a confirmed state, or a role lacks permission to approve a transaction.

If a DSL helps catch invalid cases before execution, users can learn domain rules while writing. Both internal and external DSLs can support type checking or semantic checking, though the mechanisms and degree of automation depend on design.

### Readability, Learnability, and Verifiability of Intent

Authors and readers may be different groups. A DSL aimed at programmers may prioritize IDE integration and the host language's type system. A DSL for business experts may prioritize writing close to work terminology.

Readable expressions should help others identify conditions, actions, scope, and outcomes. Good expressiveness is not just for the person writing the program; it must also help reviewers understand and verify that the program matches intent.

## Internal DSLs: Expressing Through a Host Language

An internal DSL is built as an API or set of constructs used like a separate language, yet actually adhering to the syntax of a host language. Users write DSL expressions using features already present in that language.

Common techniques include:

- Fluent APIs with chained method calls.
- Builder patterns to construct complex structures step by step.
- Lambdas or closures to represent code blocks and scopes.
- Generics and the type system to constrain data types.
- Higher-order functions to combine conditions, transformations, and actions.
- Annotations or metadata to describe configuration.
- Operator overloading if permitted by the host language.

For example, a Java library can provide an API to describe promotional rules:

```java
Rule vipShipping = rule("VIP shipping")
    .when(allOf(
        orderTotal().atLeast(money(1_000_000, "VND")),
        customerSegment().is("VIP")
    ))
    .then(set(shipmentFee(), money(0, "VND")));
```

This is a hypothetical example of a fluent API. Functions like `rule`, `allOf`, `orderTotal`, and `set` must be provided by the DSL library. The syntax is still Java syntax: expressions are formed from function calls, dots, parentheses, and lambdas if needed.

### Internal DSLs Leverage Host-Language Capabilities

A key advantage is that the DSL can directly use mechanisms already supported by the host language. If the host language is statically typed, the compiler can catch some type errors at compile time. If it has generics, the DSL can restrict input and output types. If it has lambdas, users can describe behavior or scope using familiar expression blocks.

For example, a Java API can design types so conditions only yield Boolean results and actions only accept mutable objects:

```java
Condition<Order> condition = order ->
    order.total().compareTo(minimumTotal) >= 0;

Action<Order> action = order ->
    order.setPriority(Priority.HIGH);
```

Java's type system can catch errors such as passing a `Customer` where an `Order` is required. However, static types do not automatically verify every domain rule. A condition like “priority may only be changed when the order has not shipped” still needs to be modeled and validated separately.

### Syntactic Limitations of Internal DSLs

An internal DSL must follow the host language's grammar. Designers can create readable APIs, but cannot freely add arbitrary keywords, delimiters, or syntactic structures.

For example, in Java, users cannot define a new statement such as:

```text
WHEN order.total >= 1000000 VND
THEN shipment.fee = 0 VND
```

unless that statement is written inside a string and parsed by a separate parser, in which case the string syntax has effectively become an external DSL. Internal APIs usually must express the same idea using methods, objects, lambdas, or builders.

The host language can make an internal DSL more verbose or less natural for people unfamiliar with programming. For instance, parentheses, semicolons, generics, and parameter types may be details unrelated to business logic that still appear in expressions.

### Expressiveness of Internal DSLs

Internal DSLs are often highly expressive when users need to combine general-purpose logic with domain concepts. Designers can leverage control structures, functions, types, modules, and libraries of the host language instead of rebuilding everything.

However, domain expressiveness is affected by syntactic limits of the host language. Some concepts can be awkward to express directly or force creating many builder classes and methods. Syntax can become deeply nested, filled with parentheses, or hard to read if the API is not carefully designed.

## External DSLs: Expressing with Dedicated Syntax

An external DSL has a grammar and writing style independent of the implementation language. Users write programs in the DSL's syntax; a front end reads content, parses it, and converts it into an AST or IR. A back end can interpret, generate code, or translate content for another system.

For example, an external DSL for promotional rules might use the syntax:

```text
RULE "VIP shipping"
WHEN order.total >= 1000000 VND
  AND customer.segment IS "VIP"
THEN shipment.fee = 0 VND
```

This is illustrative syntax defined by a hypothetical language. Designers can choose keywords, operators, measurement units, delimiters, and block structures to fit the domain. The parser validates text against that grammar.

### Freedom to Design Vocabulary and Structure

Because it does not have to conform to a host language's grammar, an external DSL can produce syntax close to how domain experts describe problems. You can define keywords such as `WHEN`, `THEN`, `MATCH`, `RESOURCE`, `POLICY`, or declarative syntax based on blocks, tables, or expressions.

The language can also support domain-specific data types and literals, such as `1000000 VND`, `5 days`, `3 meters`, or `2026-11-15`. These notations make meaning clearer when precisely specified and unit-checked.

That freedom comes with responsibility. The development team must design the lexer, parser, grammar, semantic checks, error messages, documentation, and supporting tools. Custom syntax does not automatically make a language easy to learn; if keywords are ambiguous or rules inconsistent, users will struggle to use it.

### Expressiveness of External DSLs

An external DSL can focus on a specific domain model and omit unnecessary constructs. This enables declarative expressions close to business language with easily controlled scope.

For example, a query DSL can let users describe filter and grouping conditions without writing loops. An infrastructure DSL can describe desired resource state without requiring users to specify the step-by-step order of resource creation commands.

However, an external DSL usually provides only the constructs designers intentionally include. If users need a calculation or control flow not yet supported, they may have to wait for a language extension or invoke a provided extension point. This limitation can be an advantage when keeping the DSL safe, simple, and easy to validate.

## Direct Comparison of Expressiveness

The following table contrasts the two approaches across key dimensions when building a DSL:

| Aspect | Internal DSL | External DSL |
|---|---|---|
| Source of syntax | Inherits host language syntax | Has its own grammar |
| Domain vocabulary | Expressed through function, class, property, and method names | Can define domain-specific keywords and constructs |
| Naturalness for programmers | Usually high if familiar with the host language | Depends on design and tooling; requires learning dedicated syntax |
| Naturalness for non-programmer experts | Can be low if the API carries many host-language details | Can be high if syntax stays close to business terminology |
| Conciseness | Constrained by host-language syntax | Can be optimized specifically for domain tasks |
| General-purpose logic | Easy to leverage host functions, loops, conditionals, and libraries | Available only within constructs defined by the DSL or via extensions |
| Data types | Can leverage the host language's type system | Must design a custom type system and checks, or map to backend types |
| Domain semantic checking | Can combine host compiler with library checks | Can build specialized analyzers and checks |
| Extensibility | Add APIs, types, modules, and libraries | Extend grammar, AST, semantics, and tooling |
| IDE and debugging | Usually leverages the host language's IDE; may need extra domain info | Requires investment in language server, formatter, debugger, or plugins |
| Application integration | Favorable when sharing ecosystem and runtime | Requires a bridge between the DSL and application or implementation language |
| Decoupling from implementation technology | Lower because it is tied to the host language | Higher if the specification is backend-independent |
| Initial cost | Usually lower when libraries and tools already exist | Usually higher due to needing a dedicated front end and ecosystem |
| Scope control capability | Depends on access to host APIs and constructs | Can precisely restrict what the DSL permits |

The remarks in the table reflect common trends, not guarantees. An internal DSL can have a very readable API and strict checking; an external DSL can have confusing syntax and poor tooling. Actual quality depends on specific design.

## The Same Requirement Across Two DSL Styles

To compare more clearly, consider the requirement: if the order total reaches a threshold and the customer belongs to the VIP group, waive the shipping fee.

### Expressed as an Internal DSL in Java

```java
Rule freeShipping = rule("Free shipping")
    .when(allOf(
        orderTotal().atLeast(money(1_000_000, VND)),
        customerSegment().is(VIP)
    ))
    .then(set(shipmentFee(), money(0, VND)));
```

The expression uses API calls and constants defined by the library. A Java programmer can use the IDE to inspect parameter types, jump to method definitions, and reuse functions. The compiler can catch certain type errors before running.

The limitation is that readers must know Java and how to use the API. If business experts are unfamiliar with function calls, generic types, and builder structures, they may find it hard to write or confirm rules themselves.

### Expressed as an External DSL

```text
RULE "Free shipping"
WHEN order.total >= 1000000 VND
  AND customer.segment IS VIP
THEN shipment.fee = 0 VND
```

The expression can be closer to business descriptions. The DSL designer can define `VND` as a currency unit, `VIP` as a value of type CustomerSegment, and `AND` as a Boolean conjunction. The parser and semantic analyzer validate structure, types, and domain rules.

In return, the team must build and maintain the grammar, front end, error messages, and tooling. To integrate with Java, the system needs to translate the AST or IR into domain objects or corresponding executable code.

### Comparing Meaning, Not Just Line Count

Both expressions can convey the same requirement. To determine which is more suitable, ask:

- Can target users read the expression without learning many additional technical concepts?
- Can it clearly specify whether the threshold applies before or after discounts, and whether tax is included?
- Are currency types and units checked?
- Can the VIP condition be reused across multiple rules?
- Can conflicts be detected when multiple rules apply simultaneously?
- When an error occurs, do users receive an understandable location and reason?

Good expressiveness is reflected in how well the language helps users write their true intent and helps the system verify that intent, not simply in making expressions look shorter.

## Role of the Type System in Expressiveness

The type system significantly affects which errors a DSL can detect before execution. An internal DSL can leverage the host language's types; an external DSL can define its own types or map to runtime types.

### Host Language Types

In a Java internal DSL, generics and interfaces can constrain input data:

```java
interface Condition<T> {
    boolean test(T value);
}

Condition<Order> hasMinimumTotal = order ->
    order.total().compareTo(minimumTotal) >= 0;
```

The compiler can verify that `Condition<Order>` is used where a condition for `Order` is expected. These types also help the IDE show suggestions and API documentation.

However, the host type system may not fully describe domain rules. For example, Java can know that `order.status()` returns `OrderStatus`, yet not automatically know that a refund action is only valid when status is `PAID` and the remaining balance is sufficient. The DSL library needs to add such checks.

### Custom Type System of an External DSL

An external DSL can define types such as `Money`, `Percentage`, `Duration`, `Customer`, `Order`, and `Shipment`. It can specify valid operations, unit conversions, and result types.

Example:

```text
1000000 VND + 50000 VND       // Money + Money -> Money
10% * order.total             // Percentage * Money -> Money
order.total + 3 days          // type invalid
```

The comments merely indicate the intent of a hypothetical type system. The specification must define rounding, precision, currency units, conversions, and missing-value handling. A dedicated type system achieves high alignment with the domain, though it also must be designed, implemented, and maintained.

### Static Types and Runtime Checks

Static checking detects errors before a program is executed or deployed. Runtime checking verifies conditions against actual data. Both may be necessary.

For example, a DSL can statically check that `order.total` has type Money and `shipment.fee` expects Money. Yet whether a customer actually holds VIP tier depends on data at runtime. Good design distinguishes structural or type errors detectable early from business conditions known only when live data arrives.

## Composability and Reusability

A DSL must let users build large rules out of smaller components. Composability affects expressiveness as the domain grows.

### Composition in Internal DSLs

An internal DSL can use higher-order functions and abstractions of the host language:

```java
Condition<Order> eligibleForFreeShipping = allOf(
    orderTotal().atLeast(minimumTotal),
    customerSegment().is(VIP),
    destination().isWithin(supportedRegion)
);

Rule rule = rule("Free shipping")
    .when(eligibleForFreeShipping)
    .then(set(shipmentFee(), money(0, VND)));
```

Conditions can be named, reused, passed into functions, and tested with Java tooling. Users can also use standard libraries to handle dates, collections, or data.

Drawbacks can arise when the API allows too many invalid combinations or when expressions depend on mutable object state. Types and builders must be designed so the resulting structure accurately reflects semantics.

### Composition in External DSLs

An external DSL can support declaring shared conditions:

```text
condition eligibleForFreeShipping =
    order.total >= 1000000 VND
    AND customer.segment IS VIP
    AND destination.region IN supportedRegions

RULE "Free shipping"
WHEN eligibleForFreeShipping
THEN shipment.fee = 0 VND
```

The language must define declaration syntax, scopes, references, and reuse rules. With modules, imports, and namespaces, users can organize rules by domain area or responsibility group.

An external DSL can restrict composition to stay declarative. That is an advantage if the goal is checking and optimizing rules, though it can feel inconvenient if users need a general transformation not yet supported by the language.

## Program Controllability and Analyzability

Another key factor is how deeply tools can understand a program structurally. Analyzability enables detecting conflicts, validating policies, optimizing, or generating documentation.

### Analyzing Internal DSLs

Because an internal DSL is typically a host-language program, the host compiler sees structure according to that language's model. If DSL expressions only invoke object-building functions and do not execute arbitrary logic, the library can build an AST or rule model for further analysis.

However, if an internal DSL allows calling any Java function, creating loops, or running arbitrary code, DSL tools struggle to determine full behavior from API calls alone. A program may have side effects or depend on external state. For deep static analysis, the team must restrict the API surface and represent logic with structured data objects.

### Analyzing External DSLs

Because syntax and semantics are controlled by the DSL, the front end can produce a clearly structured AST. This facilitates:

- Detecting two conflicting rules.
- Identifying unreachable conditions.
- Checking for non-existent resources or properties.
- Analyzing permissions and blast radius.
- Generating documentation or diagrams from rules.
- Optimizing evaluation order when semantics permit.

This capability does not emerge automatically just because a DSL has its own parser. Semantics must be designed to be sufficiently declarative and tools must include the appropriate analyzers.

## Safety and Permission Scope

The broader the expressiveness, the more kinds of actions users can perform. In a DSL allowing configurations or rules written by many people, the team must balance power with control.

An internal DSL can inherit host-language capabilities, including access to libraries, files, networks, or the system. If DSL authors are effectively writing arbitrary Java code, restricting permissions must be enforced via sandboxing, deployment rules, or suitable execution architecture; merely wrapping calls in an API does not create a security boundary.

An external DSL can expose only permitted operations, such as declaring conditions and modifying a specific set of properties. The back end can enforce permissions per action. Still, an external DSL can have major impact if the back end executes dangerous commands or accesses sensitive data. Permissions must be enforced at the execution and data layers, not solely through syntax.

In high-risk domains, a restricted language can be more advantageous than a general-purpose language. Users can express the exact permitted set of requirements without having access to out-of-scope operations.

## Impact on Tooling and Developer Experience

Expressiveness on paper is not enough to evaluate a DSL. The experience of writing, reading, debugging, and testing also affects practical usability.

### Tooling for Internal DSLs

Internal DSLs typically benefit from the host language's IDE: autocompletion, symbol navigation, refactoring, debugger, formatter, and build system. Library documentation and type checking can be integrated out of the box.

However, the IDE usually understands expressions in Java or host-language semantics, not necessarily domain concepts. If an API has many chained methods, autocomplete may show method names without explaining business conditions or rule impacts. The team may need plugins or dedicated tools to add domain support.

### Tooling for External DSLs

External DSLs require a front end and often need a formatter, syntax highlighting, language server, debugger, or AST viewer. This is a significant cost, yet the team can design an experience tailored specifically to DSL users.

For example, an editor can suggest valid properties of `order`, show the currency type of `order.total`, warn that a state does not allow refunds, and link to term definitions. These features require semantic data and source locations from the front end.

### Debuggability

For internal DSLs, errors can occur at host compile time, inside the DSL library, or at application runtime. API errors must be distinguished from domain rule errors.

For external DSLs, the parser and semantic analyzer can report errors by line/column of the DSL file. If includes or macros exist, source maps must be maintained so errors still point to where the user wrote them. If the back end generates code, runtime errors must be mapped back to source expressions.

A well-expressive DSL must make errors understandable and fixable. A concise language lacking good diagnostics can incur high operational costs.

## Development and Maintenance Costs

Initial costs and long-term costs can differ substantially.

An internal DSL can often start as a small library: an object model, fluent API, and expression builders. Teams can leverage existing compilers, build systems, libraries, and test workflows. However, the API must stay compatible with host-language versions and can be affected by how application code is structured.

An external DSL requires investing in grammar, lexer/parser, AST, semantic analysis, diagnostics, documentation, and tooling. When the language evolves, the team must manage syntax compatibility and versioning. In return, the DSL specification can remain stable independently of backend languages if properly designed.

Cost calculations must include users as well. An internal DSL may be cheap for a Java team yet expensive if business specialists are expected to write rules themselves. An external DSL may require upfront tooling investment yet lower communication and editing overhead when shared across multiple business groups.

## Choosing an Approach by Context

### When an Internal DSL Fits

An internal DSL is usually suitable when:

- DSL authors are primarily programmers already familiar with the host language.
- Domain tasks require combining substantial general-purpose logic and existing libraries.
- The team wants to prototype a model or API quickly before investing in a dedicated front end.
- The DSL is a small part of an application and needs direct integration with application objects, types, and services.
- Host-language syntax suffices to express domain operations without causing confusion.
- Host-language IDE, build, and testing tools deliver significant value.

For example, a Java library for describing test configurations or building internal queries can fit an embedded DSL well because the primary users are software engineers.

### When an External DSL Fits

An external DSL is usually suitable when:

- Syntax close to business terminology or how specialists describe work is needed.
- Authors are not necessarily programmers of the backend language.
- The host language lacks suitable constructs to naturally express domain concepts.
- Permitted operations must be strictly limited and programs validated before execution.
- The same DSL needs to be used by multiple backends or multiple applications.
- The language specification must remain independent of implementation platforms long-term.
- Structural analysis, visualization, or optimization of rules is needed.

For example, a DSL for access policies, pricing rules, or infrastructure configuration may require custom syntax so users focus on declarations and the business domain.

### When to Defer Creating a Custom Language

Not every API with multiple method calls needs to become an external DSL. If there are only a few settings, a YAML/JSON file with a clear schema or an ordinary API may satisfy requirements. If business syntax is not yet stable, validate the model and terminology before investing in a parser.

A practical approach is to start with an internal API or simple declarative model, observe how users work with it, and build an external DSL only when there is evidence that host-language syntax hinders expressiveness or a clear separation is needed.

## Can Internal and External DSLs Be Combined?

The two approaches are not mutually exclusive. A system can provide an external DSL for users, after which the front end converts it into an AST or IR. The back end is implemented in Java and may use an internal API to build or execute nodes.

Example architecture:

```text
Business users
        |
        v
External DSL (rule files)
        |
        v
Lexer / Parser / Semantic Analyzer
        |
        v
AST or IR
        |
        v
Java API / Runtime
        |
        v
Application and domain services
```

In this model, the external DSL optimizes expression for authors; the Java API supplies types, services, and integration capabilities for the runtime. A clear boundary must be maintained between the DSL specification and implementation classes so backend changes do not alter program meaning.

Another option is providing two interfaces to the same rule model: programmers use the Java API, while experts or administrators use external DSL syntax. Both inputs convert into the same IR, then share the validator and back end. This approach reduces the risk of two interfaces having diverging semantics, though it requires designing a sufficiently stable intermediate model.

## Method for Evaluating Expressiveness

To choose on solid grounds, use a representative set of tasks rather than debating syntax in the abstract. Pick real-world scenarios covering normal cases, complex conditions, exceptions, and change requests. Then try expressing each scenario using both approaches.

You can evaluate against these criteria:

| Evaluation Criterion | Guiding Question |
|---|---|
| Completeness | Does it express all requirements within scope? |
| Clarity | Can others understand the intent accurately without author explanation? |
| Domain proximity | Do terminology and structure match how experts think? |
| Conciseness | Does it reduce boilerplate without hiding rules? |
| Composability | Can expressions be reused and combined naturally? |
| Error checking | Are syntax, type, and domain-rule errors caught before running? |
| Extensibility | When new requirements arise, can the language grow without breaking old expressions? |
| Tooling experience | Do IDE, documentation, formatter, and diagnostics provide sufficient support? |
| Safety | Can permissions and program impact be restricted? |
| Cost of ownership | Are build, learning, operational, and maintenance costs reasonable? |

Target users can perform the same set of tasks while recording completion time, number of clarifying questions, misinterpretations, errors caught early, and support needed. These measurements do not replace qualitative assessment, but ground decisions in real experience.

### Example Decision Matrix

Suppose a team builds a rule tool for two groups: Java developers and business analysts. An initial matrix might look like:

| Need | Internal DSL | External DSL |
|---|---|---|
| Java developers writing complex rules | Suitable if API is clear and well integrated | Can work, but requires learning new syntax |
| Business analysts reading and editing rules themselves | Can be difficult if expressions contain many Java constructs | Advantageous if syntax uses business terms |
| Leveraging Java libraries | Direct | Via backend or adapter |
| Using the same rules across multiple runtimes | Requires separating logic from host language | Favorable if IR and semantics are independent |
| Static analysis and operation restriction | Must restrict API and represent logic structurally | Can control via grammar and semantic model |

The matrix is only a starting point. The final outcome must be based on the project's actual tasks and real users.

## Misconceptions When Comparing Expressiveness

### A General-Purpose Language Is Stronger, So Internal DSLs Are Always More Expressive

A host language may be computationally general-purpose, yet that does not mean users can express domain intent concisely or clearly. A Java program can perform every processing step, yet an SQL expression can describe a query more directly.

### External DSLs Have Custom Syntax, So They Are Always Easier to Use

Custom syntax only creates an opportunity to optimize expression. If keywords are hard to remember, grammar rules are inconsistent, or error messages are poor, an external DSL can be harder to use than a well-designed internal API.

### Fewer Lines of Code Means Higher Expressiveness

A short expression may rely on many unseen default rules. Comprehensibility, checkability, and maintainability must be weighed, not just line or character count.

### Having Static Types Means Business Rules Are Checked

The type system catches certain structural and data-type errors. Many domain rules depend on runtime state, data, and permissions, so semantic validation or runtime validation is still needed.

### Internal DSLs Need No Parser, So They Have Zero Language Cost

An internal DSL may not require a custom lexer/parser, yet it still requires API design, an expression model, domain error messages, validation, and documentation. If an internal DSL accepts strings and parses them itself, it already has a front end for that string syntax.

### External DSLs Are Always Backend-Independent

A DSL with its own syntax can still depend deeply on a specific runtime or system. Independence exists only when semantics and the intermediate model are designed separately from implementation details.

## Conclusion

Internal DSLs express a domain through the syntax and ecosystem of a host language. They generally fit programmers, integrate easily, and can leverage existing type systems and tools, though they are constrained by host-language syntax and user familiarity.

External DSLs can define custom vocabulary, constructs, and rules to express the domain more directly, support non-programmer users, and control program scope. In return, teams must invest in a front end, a type system or semantic checks, diagnostics, and development tooling.

Expressiveness should be evaluated by how well a language helps users accurately describe problems, understand intent, compose rules, catch errors, and maintain programs. When deciding between an internal DSL and an external DSL, test both on real tasks and choose the approach suited to your users and long-term cost of ownership.
