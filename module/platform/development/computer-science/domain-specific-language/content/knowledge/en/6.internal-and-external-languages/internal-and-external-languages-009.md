# When Should You Choose Which Approach?

## 1. Internal and External Are Two Ways to Build a DSL

A Domain-Specific Language (DSL) can be built along two main paths: **internal DSL** and **external DSL**.

An internal DSL is built inside an existing programming language. Users write domain descriptions using the host language's syntax and an API designed so statements read closely to business expressions. This approach is commonly called an embedded DSL.

An external DSL has its own syntax and grammar, independent of the syntax of a host programming language. Users write descriptions in files or text regions in that language; the system uses a lexer, parser, and subsequent analysis steps to understand the content.

For example, an internal DSL might use a fluent Java API:

~~~java
Policy policy = policy("Member discount")
    .when(customer().tier().atLeast(GOLD))
    .and(order().total().atLeast(money(2_000_000, VND)))
    .then(applyDiscount(percent(10)));
~~~

An external DSL might express the same idea using dedicated syntax:

~~~text
policy "Member discount"
  when customer.tier >= GOLD
   and order.total >= 2000000 VND
  then discount 10 percent
~~~

The two snippets above only illustrate expression style; they do not fully specify currency rules, how order total is calculated, or when membership tier is evaluated. The primary difference lies in where syntax is defined and which tool is responsible for parsing it.

Neither choice is always better. The decision depends on who will write the DSL, domain complexity, syntactic requirements, development tooling, deployment model, and maintenance cost.

## 2. How Does an Internal DSL Work?

An internal DSL uses valid syntax of the host language, typically through functions, method chaining, builders, lambdas, annotations, or specialized data types. The host language's compiler still parses the syntax; the DSL API defines which operations carry meaning in the domain.

Java example with builders:

~~~java
Rule rule = rule("Eligible customer")
    .condition(customerTier().isAtLeast(GOLD))
    .condition(orderTotal().isGreaterThanOrEqualTo(
        Money.of(2_000_000, Currency.VND)
    ))
    .action(discountPercent(10));
~~~

Calls such as `rule`, `condition`, `customerTier`, and `discountPercent` are APIs provided by the application. Users do not create an independent grammar; they compose elements permitted by the host language.

### 2.1 Common Techniques

- **Fluent API:** designing function names and call chains so expressions read close to business sentences.
- **Builder:** constructing multi-part structures step by step, often with validation for required data.
- **Lambda:** allowing a block of expressions or actions to be passed to describe conditions and handling.
- **Domain data types:** creating types such as `Money`, `CustomerTier`, `Duration`, or `OrderStatus` to restrict valid values.
- **Annotations or metadata:** adding declarative information that a framework can read and process.
- **Operator overloading:** in languages that support it, using familiar operators to express domain operations. Be careful, as meaning can be hard to recognize if it diverges too far from convention.

Not every internal DSL needs all of these techniques. A small API with clear data types is usually easier to learn and maintain than a DSL with too many abstraction layers.

### 2.2 Advantages

**Leverages the host language's compiler and ecosystem.** Users can use existing IDEs, type checking, autocompletion, code navigation, refactoring, and debugging tools.

**Direct integration with the program.** The DSL can use application objects, libraries, dependency injection, transactions, or APIs without creating a new integration protocol.

**Easy to start for a development team familiar with the host language.** No need to build a dedicated lexer, parser, grammar, and error system if existing syntax meets requirements.

**Can catch many errors early.** The host language's type system and compiler detect syntax errors, function names, argument types, and certain structural errors at build time.

**Easy to reuse existing components.** Host language libraries can handle collections, dates/times, arithmetic, or system connectivity.

### 2.3 Limitations

**Syntax is constrained by the host language.** If the host language requires parentheses, semicolons, or expression structures unlike how business experts speak, the DSL may still look like programming code.

**Users need to know the host language.** A business expert unfamiliar with Java, Kotlin, or Python may struggle to read and edit an internal DSL even if the API is named warmly.

**Risk of leaking technical details.** If the API requires users to instantiate objects, pass callbacks, or understand generic types, business descriptions can get mixed with implementation details.

**Difficult to restrict some host-language behaviors.** Users may invoke arbitrary functions, write loops, or access unintended resources if the API does not restrict scope.

**Compatibility is tied to language and library versions.** Compiler upgrades or API changes can prevent old descriptions from compiling.

## 3. How Does an External DSL Work?

An external DSL defines its own syntax. The system typically reads source text, breaks it into tokens, builds a syntax tree, checks semantics, and translates it into a model or actions.

Example of a policy file:

~~~text
policy "Member discount" {
  eligibility:
    customer.tier >= GOLD
    and order.total >= 2000000 VND

  benefit:
    discount 10 percent
}
~~~

Authors only need to learn the vocabulary and rules of this language. They do not need to know Java class or method structures. In return, the development team must define the grammar, parser, semantic model, error reporting tools, and connection to the execution system.

### 3.1 Common Components

1. **Syntax specification:** describes tokens, keywords, expressions, and valid structures.
2. **Lexer:** splits text into tokens such as identifiers, strings, numbers, keywords, and operators.
3. **Parser:** validates token order and builds an AST.
4. **Semantic analysis:** checks names, types, scopes, references, and domain rules.
5. **Intermediate representation or domain model:** stores the understood structure so it can be validated, interpreted, or transformed into output.
6. **Backend or interpreter:** converts the model into behavior or target formats.
7. **Diagnostics:** reports errors, warnings, and locations in source files.
8. **Tooling:** supports editor features, formatting, validation, completion, or documentation for DSL authors.

A small DSL can use a simple parser or parser generator. When the grammar is complex, spans multiple versions, or needs a rich editor experience, greater investment in tooling and specifications is required.

### 3.2 Advantages

**Freedom to design syntax.** Structures can be crafted close to business language, unconstrained by the punctuation or rules of a general-purpose programming language.

**Suitable for non-programmers.** When vocabulary and structures are clear, business experts can read or edit descriptions without understanding Java or Python.

**Controlling expressive scope.** The grammar permits only the designed structures. This helps limit arbitrary execution and creates a verifiable declarative interface.

**Can be independent of implementation technology.** The same source language can be interpreted inside an application, compiled to Java, compiled to SQL, or exported as configuration if semantics are designed properly.

**Can be stored and exchanged as documents.** DSL files can be version-controlled, reviewed, diffed, and transferred across systems.

### 3.3 Limitations

**Higher build and maintenance cost.** The team must design the grammar, parser, semantic analyzer, error messages, and often editor tooling.

**Must build the developer experience yourself.** Autocompletion, go-to-definition, symbol renaming, formatting, and debugging do not appear automatically as in a host language.

**Errors can be hard to explain.** A statement can be syntactically valid yet semantically wrong; location and reason must be clearly indicated so users can fix it.

**Need to manage language versions.** Changes to grammar or meaning can render old DSL files invalid or yield different outcomes.

**Runtime integration requires clear design.** The DSL usually needs access to application data, services, or permissions. APIs and safety limits must be defined instead of letting DSL files access things arbitrarily.

## 4. Comparing the Two Approaches

| Criterion | Internal DSL | External DSL |
|---|---|---|
| Syntax | Based on host language | Dedicated grammar |
| Analysis tools | Host language compiler | Custom lexer/parser and semantic analyzer |
| Suitable authors | Programmers or those who know the host language | Users trained in domain syntax, including business experts |
| IDE | Leverages existing tooling | Requires custom plugins or tooling for a rich experience |
| Code integration | Direct with application APIs and types | Via model, IR, interpreter, or backend |
| Ability to restrict expressiveness | Depends on API and host language capabilities | Can restrict via grammar and semantic rules |
| Language design freedom | Constrained by host syntax | Higher |
| Initial cost | Usually lower | Usually higher |
| Version control | Tied to host compiler and APIs | Can manage DSL versions independently |
| Portability | Usually tied to host language ecosystem | Can be more independent if definitions and runtime are stable |
| Approachability for business users | Depends on familiarity with host language | Can be better if the language is designed appropriately |

Do not judge solely on syntactic brevity. An external DSL can look very readable yet be difficult to implement, debug, and maintain. An internal DSL can be longer yet provide type checking and smooth integration. You must evaluate authors, readers, operators, and the people responsible for development.

## 5. When Should You Choose an Internal DSL?

An internal DSL is usually appropriate in the following situations.

### 5.1 Primary Users Are Programmers

If DSL authors are the development team already familiar with the host language, asking them to use a declarative API rarely creates significant friction.

For example, a Java framework lets programmers declare a validation pipeline:

~~~java
Pipeline pipeline = pipeline()
    .step(validateInput())
    .step(checkPermission())
    .step(calculatePrice())
    .step(persistResult());
~~~

The elements are still Java APIs, yet the call structure clearly expresses a pipeline in the domain.

### 5.2 The DSL Needs Deep Integration with the Application

If descriptions frequently use existing objects, services, transactions, or libraries, an internal DSL allows calling those components directly.

For example, a test configuration DSL can use fixtures, mocks, and assertions from the current framework. Building a custom parser just to translate those statements into API calls may raise costs without clear benefit.

### 5.3 Host Language Syntax Is Sufficiently Expressive

If the problem is mainly combining conditions, configuring pipelines, or declaring builders, the syntax of Java, Kotlin, Python, or another host language may already be clear enough.

In that case, an API with good domain names and strict data types can meet needs without a custom grammar.

### 5.4 Need to Leverage Existing Tooling

When type checking, refactoring, autocompletion, and debugging are key requirements, an internal DSL has an advantage because the IDE directly understands the host language.

This is especially useful when the DSL evolves alongside source code and is reviewed in the same build pipeline.

### 5.5 Small and Stable DSL Scope

If there are only a few declarative constructs, few changes, and all users are programmers, building a custom parser and tooling may not justify maintenance costs.

An internal DSL also fits when the API can evolve alongside the application and does not need to be exchanged independently with other systems.

## 6. When Should You Choose an External DSL?

An external DSL is usually appropriate in the following situations.

### 6.1 Authors Should Not Have to Know the Host Programming Language

If primary users are operations specialists, business experts, analysts, or policy administrators, requiring them to write Java or Python may be unsuitable.

A dedicated language with business vocabulary, clear error messages, and restricted syntax can help them manage descriptions themselves.

### 6.2 Need Syntax Close to Business Language

Some domains have very specialized terminology and expression structures. If host-language syntax forces users to write many wrappers or hard-to-read expressions, a custom grammar can express intent more clearly.

For example, policy specialists may need to describe:

~~~text
approve request when
  applicant is verified
  and requested_amount is within daily_limit
otherwise require manual_review
~~~

Users can understand this sentence in business terms without knowing classes or lambdas.

### 6.3 Need to Restrict What Users Are Permitted to Do

If configuration or policy files are created by many people, it should not be assumed by default that they are allowed to execute arbitrary code. An external DSL can permit only an approved set of expressions, functions, and operations.

However, a custom grammar does not automatically guarantee safety. The interpreter and backend still must check permissions, resource limits, data access, and permitted actions.

### 6.4 Descriptions Must Be Independent of Programming Languages

If DSL files need to be used across multiple applications or technologies, an independent format can provide a more stable contract than an API tied to Java or Python.

For example, a policy can be written once, then interpreted by a Java application, exported as reports by an auditing tool, and translated into configurations for an execution system by another backend.

### 6.5 Need to Manage Files as Business Assets

When descriptions must be stored, reviewed, approved, version-compared, or handed off between teams, standalone DSL files can be more convenient than code embedded in the application.

Teams can organize directories, access permissions, approval workflows, and change history per policy or process.

### 6.6 Grammar and Semantics Are a Key Part of the Product

If syntax, vocabulary, versioning, and the editing experience are part of the value the product delivers, investing in an external DSL can be justified. In that case, the parser and tooling are not merely overhead costs but product components.

## 7. Criteria to Consider Before Deciding

Do not choose based on the technical team's personal preference. Gather evidence on how the DSL will be used.

### 7.1 Users and Skills

Determine:

- Who creates descriptions?
- Who reads, reviews, and approves them?
- Do users know the host language?
- Do they need to edit directly inside an IDE?
- How many teams or roles will use the DSL?

If users are mainly programmers, an internal DSL is usually approachable. If many business experts must edit rules themselves, an external DSL deserves consideration.

### 7.2 Domain Complexity

Assess the number of concepts, rules, expressions, nested structures, data types, and exceptions.

A DSL that only describes a few conditions can use a builder API. A DSL with many business constructs, custom syntax, references, and scoping rules may need an independent grammar and semantic analyzer.

High complexity does not automatically mean an external DSL. An internal API can still work if users are programmers and the host language expresses it well. Likewise, a small external DSL can still be useful if users do not know the host language.

### 7.3 Syntax and Authoring Experience Requirements

Ask whether users need:

- Statements close to natural language or concise declarative structures?
- Autocompletion and real-time checking while typing?
- Error messages in business terminology?
- Comments, formatting, and in-file documentation?
- Ability to write multiple expressions and reuse components?

If very specialized syntax is needed, an external DSL has the edge. If existing syntax is already clear and IDE support is strong, an internal DSL may be simpler.

### 7.4 Integration and Runtime Environment

Determine whether the DSL needs direct access to application objects and services, or only needs an independent description sent via an API or IR.

Deep integration with one application typically favors an internal DSL. Exchanging across multiple systems or targeting multiple outputs makes an external DSL more attractive, though an internal API can still serve as another front end to the same model.

### 7.5 Security and Permissions

If users are not allowed to run arbitrary code, examine how actions will be restricted.

An internal DSL can unintentionally expose the full capabilities of the host language if the API exposes arbitrary objects or callbacks. An external DSL can restrict the grammar, yet still must control the interpreter, backend, and accessed data.

Define:

- The allowlist of permitted functions and operations.
- Data access permissions by user.
- Whether network, file, or external system access is permitted.
- Limits on time, memory, and invocation counts.
- How actions are audited and traced.

### 7.6 Development and Maintenance Costs

Compare full-lifecycle costs:

- Designing the API or grammar.
- Building a parser and semantic analyzer if needed.
- IDE integration, formatting, and diagnostics.
- Writing documentation and training.
- Managing versioning and migration.
- Supporting users and troubleshooting errors.
- Build, deploy, and runtime integration.

Internal DSLs usually lower initial cost by leveraging the host language. External DSLs require greater investment, yet can lower operational costs when business users can manage policies themselves without asking programmers to edit code for every change.

### 7.7 Stability and Frequency of Change

If descriptions change on the same cycle as software releases, an internal DSL can fit well. If policies change frequently and must be reloaded without deploying the application, an external DSL paired with a suitable interpreter or backend can be convenient.

However, dynamic mutability depends on runtime architecture, not solely on syntax type. An internal DSL can also produce structures stored as configuration and loaded dynamically; an external DSL may also require recompilation and redeployment.

### 7.8 Portability and Multiple Targets

If the same description must run on multiple platforms, a target-independent language helps preserve a shared contract. Consider the IR and backends to prevent each target from interpreting semantics differently.

If it runs inside a single application and depends tightly on that application's API, an internal DSL may feel more natural.

## 8. Decision Guidance Table

The following table is meant to guide discussion, not serve as an absolute scoring formula:

| Context | Often More Suitable Choice | Reason |
|---|---|---|
| Only programmers write and read descriptions | Internal | Leverages existing language and IDE |
| Business specialists must edit policies themselves | External | Can use custom syntax and terminology |
| Descriptions call deeply into application APIs | Internal | Direct integration with types and objects |
| Standalone files needed for review and exchange | External | Has an independent format and lifecycle |
| Structure consists of just a few declarative steps | Internal | Builder API may suffice |
| Rich grammar and custom syntax needed | External | Full control over syntax design |
| Must restrict the set of user actions | External often advantageous | Grammar can permit only defined constructs |
| Need to leverage host compiler and tooling | Internal | Reduces tool-building effort |
| Same description needs multiple backends | External often advantageous | Can use one independent source and multiple backends |
| Frequent changes managed by business users | External often advantageous | Decouples policy files from application source code |

The words “often more suitable” are important. Every project must verify against actual users, real scenarios, and small prototypes.

## 9. Decision Process

The following process can be used to choose a design direction.

### Step 1: Identify Creators and Readers

Document roles, skills, and usage frequency. If users do not know the host language, do not assume they can learn an internal API just because that API is easy for programmers to write.

### Step 2: Gather Real Description Examples

Select several policies or workflows that need to be expressed. Try writing them in the current host language and observe whether statements are clear, concise, checkable, and easy to review.

If an internal API requires many wrapper classes, nested lambdas, or confusing syntax, that is a signal to consider a custom grammar.

### Step 3: Assess Independence Requirements

Ask whether description files need to be stored, exchanged, approved, or executed outside the host application. If so, consider an external DSL or a dedicated declarative format.

### Step 4: Assess Control and Safety Level

Determine which actions users are permitted to declare. If they only need to choose from a limited set of rules, design the language or API to disallow arbitrary access.

### Step 5: Estimate Full-Lifecycle Cost

Include parser, tooling, documentation, training, migration, and support. For internal DSLs, include the cost of business users having to ask programmers to edit descriptions.

### Step 6: Build a Small Prototype

Pick a representative scenario and implement a minimal version in the most promising direction. If still undecided, try both directions on the same examples to compare readability, authoring, checking, and integration.

### Step 7: Evaluate with Real Users

Have the people who will write and review the DSL try completing tasks. Record time, errors, questions, comprehension, and ability to self-correct. Do not merely ask which syntax they prefer; observe whether they complete tasks accurately.

### Step 8: Finalize the Decision and Re-evaluation Conditions

Record the rationale, assumptions, risks, and changes that would trigger re-evaluating the decision. For example, if business specialists later need to manage policies themselves, an internal API may no longer suffice.

## 10. Decision Examples in Three Contexts

### 10.1 Test Pipeline in a Development Team

A Java team wants to describe steps for preparing data, calling APIs, and verifying results. All authors are programmers; the pipeline needs direct access to framework fixtures, HTTP clients, and assertions.

An internal DSL is usually a sensible choice:

~~~java
scenario("Create customer")
    .given(customerPayload())
    .when(post("/customers"))
    .then(statusIs(201))
    .and(responseHas("id"));
~~~

Java and the IDE support checking function names, data types, and refactoring. An external grammar might add parser and tooling overhead without commensurate benefits.

### 10.2 Approval Policies Managed by Operations Specialists

An organization has many operations specialists who need to adjust approval thresholds by request type. They do not write code and need to review policy files before activation.

An external DSL may be suitable:

~~~text
approval "Standard request"
  when amount <= 5000000 VND
  require applicant.status == ACTIVE
  decision approve

approval "High value request"
  when amount > 5000000 VND
  decision require_manager
~~~

The system can parse files, check types and permissions, let authorized reviewers inspect them, and then activate them. Policy ordering, fallback when no rule matches, and tie-breaking when two rules match simultaneously must be clearly specified.

### 10.3 Query Library for Multiple Applications

A development team needs reusable data-filtering conditions across multiple Java services. If users are all programmers and need to combine conditions with the application's object model, an internal DSL can be advantageous:

~~~java
Predicate<Customer> eligible =
    customer -> customer.isActive()
        && customer.getTier().atLeast(GOLD);
~~~

If conditions later need to be edited by administrators or translated into queries across multiple database management systems, the team can decouple the condition model into an intermediate representation and add another front end or back end. It is not necessary to build an external DSL from day one before that need arises.

## 11. Can Internal and External DSLs Be Combined?

Yes. The two approaches are not mutually exclusive. A system can offer multiple ways to enter descriptions while translating them into the same domain model or IR.

Example:

~~~text
Java internal DSL ------+
                        |
External DSL -----------+--> Domain Model / IR
                        |          |
Builder API ------------+          +--> Interpreter
                                   +--> Java backend
                                   +--> SQL backend
~~~

An internal front end can serve programmers; an external front end serves business specialists. Both share the semantic analyzer and back end if they share the same semantics.

### 11.1 When Is Combining Helpful?

- There are multiple user groups with different skill sets.
- Both a programmatic API for automated generation and DSL files for manual editing are needed.
- Gradually migrating from legacy configuration to a new language.
- A shared model is needed to support multiple targets.
- Embedding inside an application is desired while still exchanging independent descriptions.

### 11.2 Conditions to Keep Combination from Becoming Complex

Both front ends must agree on:

- Vocabulary and concept definitions.
- Data types and conversion rules.
- Meaning of expressions and operators.
- Error rules and undefined values.
- Semantic version.
- Validation and authorization rules.

If the Java API allows an operation that the external grammar cannot express, decide whether it is a dedicated extension or should be added to the shared model. Never allow two front ends to silently evolve into two different languages despite sharing a domain name.

## 12. Transitioning from One Direction to the Other

Needs can change over time. An initial internal DSL can become hard to use when business users need to edit it themselves; an external DSL can become too costly when only the development team uses it.

### 12.1 From Internal to External

This can follow these steps:

1. Separate the domain model from specific API calls.
2. Identify the set of expressions and constructs that need to be represented.
3. Define an equivalent grammar and semantic rules.
4. Write a parser translating DSL files into the same model or IR.
5. Reuse the existing interpreter or backend if the contract fits.
6. Run in parallel on verified examples and compare results.
7. Guide users and manage file versions.

Do not try to mechanically translate Java line by line into the new syntax. First distinguish which parts are business rules and which parts are programming or integration details.

### 12.2 From External to Internal

If only programmers remain using the DSL, you can:

1. Keep the semantic model or IR intact.
2. Create a builder API corresponding to the constructs actually used.
3. Write an adapter from the API to the same model.
4. Continue reading old files during a transition period if needed.
5. Verify equivalent outcomes before retiring the old front end.

Do not remove old DSL files before determining retention policies, reproducibility, and audit requirements.

## 13. Misconceptions to Avoid

### An Internal DSL Is Just an API with Pretty Function Names

A well-designed API can create an internal DSL experience, yet still needs a clear domain model, rules, and expressive boundaries. Renaming functions without clarifying semantics does not create a useful DSL.

### An External DSL Is Always Easy for Business Users

Custom syntax is not automatically easy to learn. If it uses many symbols, inconsistent terms, or cryptic errors, business users will still need technical assistance.

### An External DSL Is Always Secure

The parser only checks syntax. The interpreter or back end can still execute dangerous operations if permissions and resources are not restricted.

### An Internal DSL Cannot Change Dynamically

An internal DSL can produce data structures or expressions that are stored and loaded dynamically. Mutability depends on runtime and API design, not solely on using a host language.

### You Can Only Pick One Kind for the Entire System

A system can have an internal front end, external DSL files, and multiple back ends sharing an IR. What matters is keeping a consistent semantic contract.

### Performance Directly Determines the DSL Kind

An internal DSL is not inherently faster than an external DSL. The parser, interpreter, code generator, optimizations, and runtime determine most execution costs. Measure on realistic workloads before choosing an architecture for performance.

## 14. Decision Record

When the team settles on a DSL direction, keep a short record so others understand the rationale and conditions of the decision:

| Item | Content |
|---|---|
| Problem to solve | Work or rules that must be described |
| Creators | Roles and skills of authors |
| Readers/reviewers | Roles responsible for understanding and approving |
| Representative examples | Several real descriptions collected |
| Required syntax | Constructs and terminology needed |
| Integration | Related objects, APIs, data, and systems |
| Control level | Permitted and prohibited actions |
| Choice | Internal, external, or hybrid |
| Rationale | Weighted criteria or supporting evidence |
| Costs | Parser, tooling, training, operations, and migration |
| Risks | Usability issues, semantic bugs, or technology dependencies |
| Re-evaluation conditions | What changes would cause the team to revisit the decision |

The record should note unverified assumptions. If it is not yet known who will write the DSL or how often policies change, those are questions to answer before major investment.

## 15. Self-Check Questions

1. Distinguish internal DSLs and external DSLs.
2. Why can an internal DSL leverage the host language's type checking and tooling?
3. What costs must be accounted for when building an external DSL?
4. When primary users are business specialists, what factors should be considered?
5. When a DSL needs to integrate directly with application objects and services, which choice is usually advantageous?
6. Why does a custom grammar not automatically guarantee security?
7. Why should decisions not be based solely on syntactic brevity?
8. When should internal and external front ends be combined?
9. State the main steps when transitioning from an internal DSL to an external DSL.
10. What conditions might cause a team to reconsider its initial choice?

When making a decision, use real examples and test with intended users. Choose the approach that helps them accurately express their work, helps the system validate meaning, and helps the team maintain the language across the product lifecycle.
