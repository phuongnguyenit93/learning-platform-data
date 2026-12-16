# What Problem Scope Does a Domain-Specific Language (DSL) Solve?

A Domain-Specific Language (DSL) is a language designed to describe and solve a class of problems within a specific domain. Instead of providing every capability like a general-purpose programming language, a DSL focuses on the concepts, rules, and operations that people working in that domain commonly use.

SQL focuses on querying and transforming relational data. Regular expressions focus on describing string patterns. CSS describes how user interfaces are styled and laid out. A routing DSL can describe request conditions and destinations; a workflow DSL can describe states, events, and transitions; a build DSL can describe tasks, dependencies, inputs, and outputs.

DSLs work well for problems that have a relatively stable vocabulary and set of rules, repeat in many places, need to be read or reviewed by multiple roles, and can be transformed into a model that an engine understands. They are especially useful when a team wants to express business intent without forcing everyone to rewrite execution algorithms.

However, a DSL does not automatically make a problem simpler. A DSL is only valuable when the benefits of a focused language, safety, testability, and reusability outweigh the costs of designing syntax, semantics, tooling, documentation, and maintenance. If the problem domain changes constantly or only involves a few simple operations, a regular API or standard configuration may be more appropriate.

## 1. What Is a DSL?

A DSL provides an expressive form optimized for a domain:

- **Domain:** the problem scope that the language serves.
- **Vocabulary:** the concepts and terms familiar within the domain.
- **Syntax:** how concepts are written as expressions or structures.
- **Semantics:** the meaning and rules of each construct.
- **Execution model:** how that description is interpreted, validated, compiled, or applied.

For example, in the data querying domain, concepts such as tables, columns, joins, filter conditions, grouping, and sorting form a natural vocabulary. SQL provides the syntax to combine them and an engine that executes the query.

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total) > 1000000
ORDER BY revenue DESC;
~~~

The author describes the desired result set. The database engine decides the execution plan, chooses indexes, determines join order, and allocates work. SQL does not require the author to specify each step of reading records or loop constructs.

### A DSL Does Not Have to Be a Standalone Language

A DSL can be:

- A textual language with its own grammar.
- A set of structures in YAML, JSON, or XML.
- A fluent API built on top of a general-purpose language.
- A set of annotations or macros carrying meaning within a framework.
- A small expression embedded inside another language.

The deciding factor is not whether a file has its own extension or a custom parser. What decides it is whether the expressive form focuses on a domain, with well-defined semantics and a defined processing mechanism.

### A DSL Does Not Have to Be Declarative

A DSL can be declarative or imperative:

- SQL typically declares query results.
- Regular expressions declare patterns to match.
- A workflow DSL may declare states and transitions.
- An automation DSL may describe a sequence of actions in order.

Therefore, DSL and declarative programming are two different concepts. DSL refers to the scope of the language; declarative refers to how work is described. A DSL can use a declarative style, an imperative style, or a combination of both.

## 2. What Problems Does a DSL Solve?

A DSL adds value when the general expression mechanisms of a general-purpose language are too broad or too low-level for the work in the domain.

### Bridging the Gap Between Business and Implementation

Suppose an operations team needs to describe a routing policy:

- Requests with the `X-Region` header equal to `VN` are routed to the domestic cluster.
- Requests of type `premium` are prioritized.
- Unauthenticated requests may only call public routes.

If written entirely in Java code, the reader must understand the framework, classes, objects, and control flow. A small DSL can express the rule using routing vocabulary:

~~~text
route "customer-read"
  when region == "VN"
   and authenticated
  send to "customer-service-vn"
  timeout 2s
~~~

This DSL is only useful if operators and developers share the exact same understanding of concepts like `region`, `authenticated`, `timeout`, and `route`. If the semantics are ambiguous, the DSL merely hides complexity rather than solving it.

### Reducing Rule Duplication

An organization may have hundreds of routes, policies, workflows, or build tasks. If every rule is written in general-purpose code, teams may duplicate the same boilerplate and easily diverge from one another.

A DSL provides a standard representation. A shared engine or library interprets the rules, while each team only supplies the data specific to its own domain.

### Restricting What Users Are Allowed to Express

A DSL can allow only safe operations. For example, a reporting query DSL only supports `SELECT`, filtering, aggregation, and time limits; it does not allow modifying data or making arbitrary filesystem calls.

A general-purpose language can express nearly any program action. A DSL can narrow the set of capabilities, thereby helping to:

- Validate before execution.
- Enforce permissions by operation type.
- Limit resource usage.
- Generate safe execution plans.
- Explain why a rule was accepted or rejected.

### Separating Intent from Execution

A DSL can keep the description unchanged while the engine changes how it runs. For example, the same query DSL can be executed against a local database, a data warehouse, or a distributed query engine if those engines support the required semantics.

This separation is valuable when execution mechanisms change frequently while the domain contract remains relatively stable.

## 3. Domain Scope Must Be Sufficiently Clear

A DSL needs boundaries. Without clearly defining which problems belong to the domain, the language will gradually turn into an incomplete general-purpose language.

### Identifying Users and Tasks

Before designing syntax, determine:

- Who writes the descriptions: developers, analysts, operators, administrators, or domain experts?
- Who reads and reviews them?
- Who is responsible when a rule is wrong?
- Are descriptions created at build time, deploy time, startup, or runtime?
- How frequently do rules change?
- What level of precision and explainability is required?

For example, a pricing DSL may be written by business specialists, while the pricing engine is implemented by developers. In that case, the language needs to represent concepts such as price, currency, time periods, customer segments, and rule precedence.

### Identifying the Core Vocabulary

A pricing domain might include:

| Concept | Meaning |
|---|---|
| Product | The product being priced |
| Customer segment | Customer group |
| Base price | Original price |
| Discount | Reduction amount |
| Tax | Tax |
| Validity period | Time window during which the rule applies |
| Priority | Precedence order among rules |

If two people in the domain understand `discount` or `base price` differently, naming them in the DSL will not solve the problem. The domain model must be standardized before defining the syntax.

### Identifying What Lies Outside the Domain

A pricing DSL can describe how rules are selected and how prices are calculated. It does not necessarily need to describe:

- Login UI.
- Database connections.
- Credential management.
- Sending emails.
- Container deployment.

These concerns belong to the surrounding system. Keeping the scope narrow makes the language easier to learn and the engine easier to test.

### Domain Boundaries Can Intersect

A workflow may call a pricing service, an inventory service, and a payment service. The workflow DSL describes orchestration order or conditions; the pricing DSL describes price calculation rules. The two domains can integrate through stable interfaces without merging into a single giant language.

## 4. DSL vs. General-Purpose Programming Languages

A General-Purpose Language (GPL) is designed to solve many kinds of problems. Java, Kotlin, Python, C#, and JavaScript can model many different domains.

A DSL focuses on one domain and can omit unnecessary capabilities.

| Criterion | GPL | DSL |
|---|---|---|
| Scope | Many kinds of problems | A narrow domain or group of tasks |
| Vocabulary | General computing concepts | Domain terminology |
| Abstraction | Variables, functions, objects, control flow | Rules, queries, routes, schemas, transitions... |
| Expressive freedom | Broad | Intentionally restricted |
| Tooling | Compilers, debuggers, broad ecosystem | Depends on investment in the DSL |
| Users | Usually requires programming skills | Can include domain experts if syntax fits |
| Execution | GPL runtime/compiler | Dedicated interpreter/compiler/engine or host runtime |

### DSLs Do Not Replace GPLs

DSLs are usually implemented using a GPL. Parsers, validators, interpreters, and engines are ordinary code. The DSL describes the domain-specific work; the GPL builds and operates the system supporting it.

For example:

- Java implements the parser for the pricing DSL.
- The pricing DSL describes discount rules.
- The pricing engine interprets rules and calls domain services.

There is no need to rewrite an entire system in a DSL just because you want to use a DSL for one business area.

## 5. Internal DSLs and External DSLs

### Internal DSL

An internal DSL is expressed using the syntax of a host language, typically leveraging functions, method chaining, lambdas, extension functions, or builders.

Kotlin example:

~~~kotlin
val policy = policy {
    allow("read-customer") {
        subject hasRole "support"
        resource startsWith "/customers/"
    }

    deny("delete-customer") {
        environment eq "production"
        subject lacksRole "admin"
    }
}
~~~

This is a syntax illustration. The corresponding functions, infix operations, and types must be defined by the library.

Advantages:

- Leverages the host language's compiler, IDE, refactoring, and type system.
- Does not necessarily require writing a custom parser.
- Easy to combine with existing code and libraries.
- Can catch many errors at compile time.

Limitations:

- Users must know the host language.
- Syntax is constrained by the host's grammar and rules.
- Some expressions may look like a DSL while actually being arbitrary code, reducing sandboxing or static analysis capabilities.

### External DSL

An external DSL has its own syntax, typically stored in configuration files or documents:

~~~text
policy "customer-read" {
  allow when {
    role == "support"
    resource.path startsWith "/customers/"
  }
}
~~~

Advantages:

- Syntax can be designed around the domain vocabulary.
- People who do not know the host language can still read or edit it if the language is simple enough.
- Grammar and expressive power can be restricted.
- Can be versioned and reviewed as a separate artifact.

Limitations:

- Requires a parser, diagnostics, formatter, and tooling.
- Must design type checking, error recovery, and compatibility.
- Debugging often requires source maps or traces from the DSL to the engine.
- Must maintain a separate ecosystem.

### Which One to Choose?

An internal DSL fits when users are primarily developers, the host language is already familiar, and the compiler can validate most rules.

An external DSL fits when the language needs to be edited independently of application code, has many users outside the development team, or needs strict restrictions on allowed operations.

Neither type is universally better in every situation. Tooling cost and user skills are usually the deciding factors.

## 6. Declarative DSLs and Imperative DSLs

A DSL can express intent or express a sequence of steps.

### Declarative DSL

A declarative DSL describes results, relationships, or constraints:

~~~text
table "orders"
  select customer_id, sum(total)
  where status == "PAID"
  group by customer_id
~~~

The user describes the data needed; the query engine chooses the execution plan.

### Imperative DSL

An imperative DSL describes steps:

~~~text
open "orders.csv"
read each row
if row.status == "PAID"
  add row.total to current_customer_total
write report
~~~

The user describes the processing sequence. The engine or interpreter executes in that order.

### Hybrid DSL

Some DSLs describe configuration and relationships, yet allow ordered actions:

~~~text
workflow "fulfill-order"
  on OrderAccepted
  reserve inventory
  if inventory.available
    authorize payment
    ship order
  else
    release reservation
    notify customer
~~~

The workflow describes events, steps, and branches. The engine manages state and executes actions. This is a domain-specific DSL, though not purely declarative.

### Why Does the Distinction Matter?

When semantics are declarative, the engine may have the freedom to choose execution order, optimize, or parallelize within contract boundaries. When semantics are imperative, step order is usually part of the meaning and cannot be arbitrarily reordered.

A DSL should not be called declarative merely because it lives in a YAML file. You need to look at whether the author describes outcomes or controls individual steps.

## 7. DSL vs. Plain Configuration

Configuration typically supplies values to an existing program:

~~~yaml
server:
  port: 8080
  timeout: 2s
  retries: 3
~~~

The application reads these values and applies them to behavior already defined in code. This may simply be configuration data.

A DSL can go further by representing rules, expressions, relationships, and composition:

~~~yaml
routes:
  - name: customer-read
    when:
      all:
        - claim: authenticated
        - header: X-Region
          equals: VN
    destination: customer-service-vn
    timeout: 2s
~~~

This example has the structure and semantics of a small language: conditions have operators, rules have names, and routes have destinations and timeouts. The engine must validate structure, data types, and how conditions are evaluated.

The boundary between configuration and DSL is not absolute. Configuration can become a DSL when it has sufficiently clear grammar, semantics, and composition. What matters is understanding the engine's responsibilities and the permitted level of expressiveness.

## 8. DSL vs. Schema

A schema typically describes data shape and constraints: which fields are present, what types they have, which values are valid, and which relationships are allowed. A DSL can describe operations or rules built upon that data.

For example:

- JSON Schema describes a payload with a `customerId` string field and a `total` number field.
- A pricing DSL describes how to calculate prices by segment, time period, and discount.
- The pricing engine validates and executes the rules.

A schema can be part of a DSL or serve as an input contract for a DSL. A JSON/YAML document does not automatically become a DSL just because it has structure.

| Question | Schema | DSL |
|---|---|---|
| What shape does the data have? | Core focus | May exist, not mandatory |
| Which values are valid? | Data constraints | Can add domain constraints |
| How are rules combined? | Limited to the schema language | Can describe composition |
| What does the engine do with the description? | Validate / deserialize / generate | Interpret / compile / execute / plan |
| Can it have control flow? | Usually not the focus | Possible, depending on the DSL |

## 9. Familiar DSL Examples

### SQL: Querying Relational Data

SQL provides vocabulary for tables, columns, joins, filters, grouping, and transactions. The query engine parses the query, validates names and types, optimizes the execution plan, and executes it.

### Regular Expressions: Describing String Patterns

~~~regex
^[A-Z]{2}-[0-9]{6}$
~~~

The expression describes a string consisting of two uppercase letters, a hyphen, and six digits. The regex engine interprets the pattern. An overly complex expression can cause expensive backtracking, so even a small DSL still needs performance bounds.

### CSS: Describing Presentation Rules

~~~css
.notice {
  color: #7a3e00;
  padding: 0.75rem;
  border-radius: 0.25rem;
}
~~~

CSS describes selectors and declarations. The browser cascades rules, computes specificity, and calculates styles to apply to elements.

### Terraform HCL: Describing Desired Infrastructure

~~~hcl
resource "example_instance" "api" {
  name  = "customer-api"
  count = 2
}
~~~

HCL combines declarative structure with expressions. Providers and the Terraform engine plan changes to bring infrastructure to the described state.

### Build DSL

A build DSL might describe:

~~~text
task "package"
  consumes compile.output
  consumes resources
  produces "app.jar"
~~~

The build engine understands task and artifact relationships to build a dependency graph. The JAR compression algorithm resides in the task implementation or an invoked tool.

### Routing DSL

A routing DSL might describe routes by conditions and targets:

~~~text
route "invoice-query"
  when method == GET
   and path startsWith "/invoices/"
  authorize "invoice:read"
  forward to "invoice-service"
~~~

The engine can parse, check for route conflicts, validate authorities, and generate router configuration. The order of authorization and forwarding must be clearly defined; rule precedence must not be ambiguous.

## 10. When Does a DSL Deliver High Value?

A DSL is usually a good fit when there are many rules of the same form, users need to read/write them frequently, and the engine can provide unified semantics.

Positive signals:

- A domain has a stable vocabulary.
- Multiple teams repeat the same structure.
- Domain users need to make edits without changing underlying code.
- Capabilities need to be restricted to improve safety.
- Rules need validation before being applied.
- Decisions need to be explained or audited.
- Multiple backends/engines want to share a common contract.
- Rules can be versioned and managed independently.

Good examples:

- Pricing rules updated frequently while the pricing calculation engine stays stable.
- Business workflows with clear states, events, and transitions.
- Authorization policies requiring review by the security team.
- Query/report DSLs for analysts restricted to authorized data.
- Build conventions shared across multiple modules.

## 11. When Should You Not Create a DSL?

A DSL carries long-term costs. Do not create one just to make syntax look shorter.

### Small and Infrequently Repeated Problems

If there are only a few static configurations, a clear YAML file may suffice. Building a custom grammar, parser, and compiler may cost more than the benefit gained.

### Unstable Domain

If business terms and rules change every week, a DSL can constantly break syntax and semantics. Stabilize the domain model first, or start with a simple structured API or configuration.

### GPL Already Solves the Problem Well

If the users are experienced developers, a type-safe library or fluent API can meet the need without creating a new language.

### No Owner for the Engine

A DSL without a team responsible for its parser, validator, runtime, security, and versioning will quickly become an obscure format nobody dares to change.

### Inability to Restrict Impact

If the DSL allows arbitrary Java method calls, file access, network access, or reflection, it may carry nearly GPL-level power while lacking GPL tooling and safety guarantees. In that case, the DSL does not establish a meaningful protective boundary.

## 12. DSL Design Starts from the Domain Model

Do not start by choosing brackets, keywords, or YAML. Start with the domain concepts and invariants.

### Step 1: Describe the Concepts

For a policy DSL:

- Subject: who performs the action.
- Resource: the object being accessed.
- Action: the operation to be performed.
- Condition: when the rule applies.
- Effect: allow or deny.
- Priority: how competing rules are resolved.

### Step 2: Define Invariants

For example:

- Every rule must have a unique name.
- Every rule must have an effect.
- Resource matchers must have a valid type.
- A policy must have a default decision.
- How deny rules take precedence must be defined.

Invariants are the core of semantics. Without defining them, pretty syntax will not make a DSL reliable.

### Step 3: Choose Units of Composition

Rules can be combined using:

- `AND`: all conditions are true.
- `OR`: at least one condition is true.
- `NOT`: negates a condition.
- `Priority`: which rule is evaluated first.
- `Override`: which rule can supersede an earlier result.

Do not use these terms if their meaning is unclear. In particular, rule order and default behavior must be explicitly documented.

### Step 4: Define Semantics for Missing Values or Errors

For example:

- If no rule matches, is it deny or allow?
- If two rules conflict, which one wins?
- If a field name is unknown, is it rejected or ignored?
- Does `null` mean missing, empty, or `false`?
- Does an unresolved reference fail at build time or runtime?

Safe defaults must be chosen according to the domain. For authorization, deny-by-default is usually appropriate; for queries/reports, returning a validation error may be better than producing an empty query.

## 13. Components of a Complete DSL

A production DSL typically includes far more components than just syntax:

~~~mermaid
flowchart TD
    A[DSL source] --> B[Parser]
    B --> C[AST or intermediate model]
    C --> D[Name and reference resolution]
    D --> E[Type and semantic validation]
    E --> F[Plan or compiled representation]
    F --> G[Interpreter or execution engine]
    G --> H[Result and diagnostics]
    C --> I[Formatter / IDE support]
    E --> J[Static analysis]
~~~

### Parser

The parser transforms input text or structure into an AST (Abstract Syntax Tree) or equivalent model. The parser must detect syntax errors and indicate locations so users can fix them.

### Name/Reference Resolution

The resolver looks up referenced names, components, functions, resources, or schemas. It must determine namespaces, scopes, imports, and versions.

### Type Checking

The type checker verifies whether expressions use compatible types. For instance, you cannot compare a `duration` with a `currency`, or pass a `resource` where a `principal` is expected unless the DSL defines a valid conversion.

### Semantic Validation

Semantic validation checks rules beyond grammar:

- Are rule names unique?
- Are any routes unreachable?
- Do two policies contradict each other?
- Are there forbidden circular references?
- Is an action disallowed in the current environment?

### Execution Engine

The engine interprets the AST, compiles it into bytecode/queries/plans, or translates it into configuration for another system. The engine must faithfully implement the documented semantics.

### Diagnostics and Tooling

A usable DSL needs:

- Error messages with file, line, column, and cause.
- A formatter to standardize style.
- Syntax highlighting.
- Completion and navigation if IDE support exists.
- Lint rules.
- Documentation and examples.
- Version-aware migration tools when syntax changes.

## 14. Readable Yet Unambiguous Syntax

Good syntax helps users express their exact intent without having to understand the parser implementation.

### Use Domain Vocabulary

Names like `reserveInventory`, `validUntil`, and `customerSegment` are easier to understand than `step1`, `flagA`, or `x2`, provided they reflect real domain concepts.

### Avoid Multi-Meaning Keywords

A word like `priority` could mean rule evaluation order, urgency level, or resource priority. If the same DSL needs multiple meanings, use clearer names such as `evaluationOrder` and `urgency`.

### Specify Precedence and Associativity

If expressions contain `AND`, `OR`, and `NOT`, you must define precedence or require parentheses:

~~~text
allow when (role == "admin" or role == "auditor")
       and resource.region == "VN"
~~~

Do not allow two parsers or two engine versions to interpret expressions in different orders.

### Do Not Make Syntax Too Terse

Abbreviations can shorten files but increase decoding effort. A DSL used across multiple roles should generally prioritize clarity, consistency, and good diagnostics over character count.

## 15. Semantics: More Important Than Syntax

Two DSLs with identical syntax can still have different semantics. One policy DSL may use first-match; another may combine all rules; another may use deny-overrides.

The semantic contract should describe:

- Evaluation order.
- Default behavior.
- Null/missing rules.
- Data types and coercion.
- Error handling.
- Permitted side effects.
- Concurrency and isolation.
- Determinism.
- Resource limits.

### Policy Conflict Example

~~~text
rule "support-read"
  allow when role == "support"

rule "sensitive-deny"
  deny when resource.sensitive == true
~~~

If a support user accesses a sensitive resource, the outcome depends on policy composition:

- First-match: depends on rule order.
- Deny-overrides: deny wins.
- Allow-overrides: allow wins.
- Explicit priority: the rule with higher priority wins.

No single option is right for every domain. However, the DSL must choose one semantics, publish it, and test it.

### Determinism

Given the same input and policy version, results should be stable if the domain requires reproducibility. If the engine depends on time, randomness, or remote state, those factors must be captured in the execution context and audited.

## 16. Safety and Limiting DSL Capabilities

DSLs are often used to let non-programmers modify system behavior. This makes the security boundary a core part of the design.

### Limit Capabilities

Provide only the capabilities the domain needs:

- A query DSL only reads from authorized datasets.
- A policy DSL only inspects context, without making arbitrary network calls.
- A workflow DSL only invokes registered actions.
- A build DSL only reads/writes declared inputs and outputs.

Do not expose reflection, arbitrary code execution, or filesystem access unless needed.

### Limit Resources

An expression can be syntactically valid yet consume excessive resources:

- Regexes with heavy backtracking.
- Unbounded queries scanning entire datasets.
- Workflows creating infinite loops.
- Deeply recursive rules.
- Expressions with an excessive number of nodes.

The engine needs appropriate timeouts and limits on depth, step count, memory, query cost, or reference count.

### Do Not Treat a DSL as an Automatic Sandbox

A DSL is only safe when the parser, resolver, and engine genuinely enforce capability limits. If the DSL can call arbitrary functions or the engine executes user-supplied code, it requires a threat model, sandboxing, and permission controls just like running code.

## 17. Testing a DSL

A DSL needs testing across multiple layers:

### Parser Tests

- Valid syntax.
- Invalid syntax.
- Nested expressions.
- Escaping, comments, and Unicode.
- Accurate error locations.

### Type/Semantic Tests

- Non-existent names.
- Type mismatches.
- Duplicate identifiers.
- Unresolved references.
- Rule conflicts.
- Invalid cycles.
- Unsupported versions.

### Engine Tests

- Correct results for each rule.
- Default behavior.
- Precedence and composition.
- Side effects occurring only when permitted.
- Timeouts and resource limits.
- Deterministic results.

### Compatibility Tests

- Older DSL versions parse correctly.
- Newer engines preserve legacy semantics as promised.
- Migration tools convert sources accurately.
- Snapshots/fixtures from production systems remain valid.

### Property-Based Tests

If invariants exist, generate diverse inputs to verify:

- Deny rules are not overridden by lower-priority allow rules under deny-overrides.
- Query DSLs cannot construct data-modifying statements.
- Workflows cannot enter a terminal state and continue executing actions.
- Parser and formatter preserve semantics across round-trips.

## 18. DSL Versioning and Evolution

A DSL is a language with existing users and documents. Changing syntax or semantics can break large numbers of rules.

Distinguish between:

- **Syntax change:** how rules are written changes.
- **Semantic change:** the same source produces a different execution outcome.
- **Vocabulary change:** adding or renaming domain concepts.
- **Capability change:** users are permitted to do more or restricted from doing things.

Semantic changes are usually more dangerous than syntax changes because the source still parses while behavior changes.

### Versioning Strategy

- Attach the language version to documents or packages.
- Maintain versioned parsers during transition periods.
- Emit warnings before removing keywords.
- Provide migration tools for renames or syntax changes.
- Use golden tests to verify semantics.
- Record engine and DSL versions in audits/logs.

Do not automatically upgrade every file to new semantics if the change could alter business decisions.

## 19. Process for Introducing a DSL into a System

A practical roadmap:

1. Identify the domain, users, and repetitive tasks.
2. Write the domain model and glossary.
3. Define invariants and default behavior.
4. Choose an internal or external DSL.
5. Design the smallest syntax sufficient to express the use cases.
6. Build the parser/model and semantic validator.
7. Build the engine with clear capability and resource limits.
8. Create diagnostics, formatter, examples, and documentation.
9. Run a pilot with real rules.
10. Measure reductions in boilerplate, configuration errors, and review time.
11. Version the language and establish a compatibility policy.
12. Expand vocabulary only when validated needs arise.

Do not design a large DSL from a few idealized examples. Collect real-world cases—including error cases, exceptions, and conflicts—to know what the language must express.

## 20. Criteria for Deciding Whether to Create a DSL

| Criterion | Creating a DSL may fit when | Consider a simpler solution when |
|---|---|---|
| Frequency | Rules are written/edited frequently | Only a few static configurations exist |
| Repetition | Many structures share the same pattern | Every case is very different |
| Vocabulary | Domain terms are stable | Terminology is still contested |
| Users | Teams need to read/write independently of code | Only developers use it |
| Validation | Can be checked before running | No clear semantics exist to validate |
| Safety | Capabilities must be restricted | Full power of a GPL is required |
| Reuse | Shared across multiple modules/engines | Used in only one place |
| Ownership | A team maintains the parser and engine | Nobody is accountable |
| Evolution | Versions and migrations can be managed | Domain changes constantly with no compatibility plan |

### How to Estimate Value

~~~text
DSL Value =
  reduced duplication
  + fewer expression errors
  + better reviewability/validation
  + higher reusability
  - cost of parser/engine/tooling
  - learning and migration costs
  - risk of wrong domain abstraction
~~~

This is not an exact financial formula. It reminds the team to account for long-term ownership costs, not just the initial time spent writing syntax.

## 21. Synthesis Example: A Rule DSL for Pricing

Suppose a system needs to apply discounts by customer segment and time period.

~~~text
pricing-policy "holiday-2026" version 1 {
  applies-to product.category == "books"
  applies-to customer.segment in ["member", "premium"]

  valid-from "2026-12-01"
  valid-until "2027-01-05"

  discount percent 10
  priority 20
}
~~~

A design might consist of:

- A parser creating an AST for the policy.
- A type checker verifying `category`, `segment`, `date`, and `percent` have valid types.
- A semantic validator checking that `valid-until` is after `valid-from`, `discount` is within the allowed range, and the policy name is unique.
- A resolver mapping `product/category` and `customer segment` to the domain model.
- An engine matching applicable policies, applying precedence, and calculating the outcome.
- Auditing recording the policy version and the rules that affected the price.

If two policies match simultaneously, semantics must specify whether to stack them, select the highest priority, or stop at the first rule. Results must never depend on file loading order.

The example above only illustrates language structure. In a real system, dates need explicit timezones, money needs currency and rounding policies, and final prices must be calculated using tested domain algorithms.

## 22. Common Misconceptions

**"A DSL is a brand-new full programming language."** Not necessarily. A DSL can simply be a small expression set or a fluent API.

**"A DSL is always declarative."** False. A DSL can describe sequences and actions.

**"A YAML file is a DSL."** Not automatically. YAML is merely a serialization syntax; the semantics of its contents determine whether it constitutes a DSL.

**"A DSL replaces general-purpose languages."** False. A DSL is typically implemented in a GPL and only handles work belonging to its domain.

**"Short syntax means easy to use."** False. Syntax needs clear meaning, diagnostics, and stable semantics.

**"A DSL is safe because users don't write code."** False. The engine might still allow dangerous capabilities; permissions and resource limits are still needed.

**"Having a parser means you have a complete DSL."** False. You still need name resolution, type/semantic validation, an execution model, tooling, and versioning.

**"Adding keywords doesn't break compatibility."** It can break semantics or cause ambiguity. Versions and consumers must be checked.

## 23. Self-Check Questions

1. What is a DSL, and how does its scope differ from a GPL?
2. Why is a DSL not necessarily a declarative language?
3. Distinguish between an internal DSL and an external DSL.
4. When does a YAML configuration become a DSL?
5. How does a DSL differ from a schema in purpose and execution?
6. What signals indicate a domain is suitable for a DSL?
7. When is a fluent API more suitable than an external DSL?
8. Why are semantics more important than syntax?
9. What components does a production DSL need besides a parser?
10. How should capabilities and resources be constrained?
11. Why can semantic changes be more dangerous than syntax changes?
12. What long-term costs must be considered before creating a DSL?

A DSL works well for a domain with a stable vocabulary, repetitive rules, and a need for shared expression across multiple roles. It creates value when capabilities are bounded, semantics are explicit, and an engine can consistently validate or execute descriptions. Start from the domain model and invariants, choose internal or external syntax based on your users, and invest in validation, tooling, security, and versioning. If the domain is unclear or the benefits do not outweigh ownership costs, a simple API or configuration remains a sensible choice.
