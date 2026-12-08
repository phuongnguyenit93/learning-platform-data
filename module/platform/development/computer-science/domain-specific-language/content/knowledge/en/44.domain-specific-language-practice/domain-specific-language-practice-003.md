# Defining Canonical Examples

In a Domain-Specific Language (DSL) practice project, examples are the bridge between language design and how users actually write, read, test, and deploy programs. A good set of examples shows which problems the DSL can express, how syntax is used, what results to expect, and which limitations to watch out for. **Defining canonical examples** is the process of selecting, designing, describing, and managing a representative set of examples to serve as reference documentation, tests, and alignment criteria for the project.

Canonical examples are not just a few illustrative code snippets. They need to represent real use cases, demonstrate core features, remain small enough to understand easily, have verifiable results, and be maintained alongside the DSL version. In a practice project, canonical examples also help the team align on scope, divide modules, verify the compiler/runtime, and evaluate whether the language design solves the original problem.

## 1. What is a canonical example?

A canonical/reference example is an example chosen as the official sample for a concept, feature, or usage flow of the DSL. It demonstrates recommended style and the behavior users can expect.

A canonical example typically includes:

- A clear objective or use case.
- Valid DSL source that can be executed or analyzed.
- Explanations of syntax and domain concepts.
- Expected results or verifiable output.
- Supported DSL/toolchain versions.
- Dependencies and instructions to run.
- Automated tests to detect outdated examples.
- An owner or management location for updates.

A simple example:

~~~text
entity Customer {
    id: CustomerId
    name: String
    email: EmailAddress
}

rule validCustomer {
    require notBlank(name)
    require validEmail(email)
}
~~~

This example can serve as a canonical sample for entity declarations and validation rules. It should be accompanied by explanations of entities, field types, rule scope, and how the validator reports errors on invalid data.

### 1.1. Canonical example vs. arbitrary snippet

A snippet may illustrate a single line of syntax without enough context to run. A canonical example needs sufficient context for readers to understand and, if required by the goal, copy into a project and run.

### 1.2. Canonical example vs. pure test fixture

A test fixture may intentionally contain unusual syntax or minimal data to probe edge cases. A canonical example targets users and demonstrates recommended usage. A fixture can become a canonical example if it has proper context, explanation, and expected behavior.

### 1.3. A canonical example need not be the most complex

A small, clear, representative example is usually more useful than a large project packed with too many features. Complexity should grow according to learning objectives.

## 2. Why define canonical examples?

A DSL project may involve multiple people designing the grammar, compiler, runtime, and documentation. Without a unified set of examples, each person may interpret syntax or semantics differently.

Canonical examples help:

- Clarify which problems the DSL is designed to solve.
- Standardize syntax and writing style.
- Serve as a baseline for parser, validator, and generator tests.
- Guide newcomers from simple to complete examples.
- Uncover gaps in the grammar and semantic model.
- Compare behavior before and after compiler changes.
- Evaluate readability and maintainability of the DSL.
- Provide sample data for IDEs, documentation, and workshops.
- Prevent examples in documentation from going stale.
- Establish completion criteria for the practice project.

### 2.1. Examples are part of language design

When writing examples, the team notices whether syntax feels natural, names are clear, structures repeat excessively, and users can express real use cases. Examples can reveal design issues before the grammar is fully implemented.

### 2.2. Examples are behavioral contracts

If an example is marked canonical and included in the test suite, a change that stops it from parsing or alters its output may be a breaking change or at least warrants review.

### 2.3. Examples create a shared language across the team

Product owners can use examples to confirm requirements; compiler developers use them to check the parser; documentation writers use them for illustration; operators use them to verify deployment. A single artifact reduces divergent interpretations.

## 3. Categorizing examples

Do not use a single example for every purpose. Build a catalog by category.

| Example type | Goal | Scale |
|---|---|---|
| Minimal syntax example | Introduce one construct | A few lines |
| Concept example | Explain a domain concept | Small |
| Feature example | Illustrate one DSL feature | Small to medium |
| End-to-end example | Show the flow from source to output | Medium |
| Project example | Show repository/module structure | Medium to large |
| Error example | Illustrate diagnostics and fixes | Small |
| Integration example | Connect DSL to API/database/service | Medium |
| Migration example | Convert source across versions | Small to medium |
| Performance example | Illustrate workload and measurement | Potentially large |
| Security example | Illustrate policies and permissions | Small to medium |

### 3.1. Minimal examples

A minimal example contains only the structure needed to explain a single syntax construct. It fits reference pages and unit tests.

### 3.2. Conceptual examples

A concept example explains domain meaning, such as an entity, workflow state, or policy. Pseudocode may be used if execution is not needed yet.

### 3.3. Feature examples

A feature example focuses on one capability like imports, generics, event subscriptions, or query pagination. It must show related inputs and behavior.

### 3.4. End-to-end examples

An end-to-end example connects multiple components: DSL source, parser, semantic validation, generated artifacts, and runtime behavior. This is a key template for practice projects.

### 3.5. Negative examples

A negative example is intentionally invalid to explain diagnostics. Clearly label it as invalid input and provide the expected error or fix.

## 4. Criteria for selecting canonical examples

A chosen example should meet criteria matching its purpose.

### 4.1. Representativeness

Examples should reflect realistic use cases or core concepts. Avoid examples that look syntactically pretty yet are unrelated to the DSL's domain.

### 4.2. Minimalism

Remove parts that do not serve the objective. When teaching imports, do not add concurrency, retries, and code generation unless directly relevant.

### 4.3. Completeness

Examples need enough context to understand. If using a type, declare it or link clearly to where it is defined. If dependencies are required, state how to obtain them.

### 4.4. Runnability

For executable examples, provide run commands, inputs, and expected output. Do not publish an example as runnable if it is only pseudocode.

### 4.5. Determinism

Results should be stable across runs. Avoid depending on timestamps, random values, external networks, or production data without control.

### 4.6. Readability

Module, variable, and domain names should be meaningful. Examples must be consistently formatted and avoid unexplained abbreviations.

### 4.7. Extensibility

Examples can be expanded into hands-on exercises or larger projects. Choose a domain that lets features be added without rewriting everything.

### 4.8. Safety

Do not use real secrets, personal data, production endpoints, or destructive operations in examples. Examples with side effects must use a sandbox or mock.

### 4.9. Testability

There should be a way to test examples automatically: parser tests, semantic validation, golden outputs, or integration tests. If automation is not possible, state manual verification steps.

## 5. Choosing a cross-cutting domain for the practice project

A practice project should choose a domain familiar enough for learners to grasp, yet rich enough to demonstrate DSL features.

Some suitable domains:

| Domain | Expressible concepts |
|---|---|
| Order management | Entity, validation, workflow, event, query |
| Booking | Resource, time, conflict, state transition |
| Inventory | Quantity, reservation, event, policy |
| Billing | Money, invoice, tax, payment |
| Workflow approval | Role, transition, timeout, audit |
| Configuration | Profile, environment, override, schema |
| API description | Resource, operation, schema, security |

### 5.1. Choose a well-bounded domain

Avoid overly broad domains like enterprise management. A specific domain like order processing allows clearer definition of entities, workflows, and outcomes.

### 5.2. Avoid overly organization-specific examples

If an example requires internal data or proprietary terms, external learners struggle to follow. Use common domains and simulated data.

### 5.3. Choose a domain extensible across chapters

Initial examples can declare entities, then add validation, queries, workflows, events, APIs, and deployment. A cross-cutting domain helps learners see how DSL parts connect.

### 5.4. Do not force every feature into one domain

Some features like grammar composition or metamodel reuse may need separate examples. A canonical example suite should balance a cross-cutting narrative with focused examples.

## 6. Building a feature coverage matrix

Before writing batches of examples, create a feature matrix to see which canonical sample represents each construct.

Example:

| DSL Feature | Canonical example | Verification |
|---|---|---|
| Entity declaration | customer-model.dsl | Parse and AST |
| Type reference | order-types.dsl | Linking |
| Validation rule | customer-validation.dsl | Semantic diagnostics |
| Query/filter | open-orders.dsl | Query result |
| Sorting/pagination | order-pages.dsl | Stable page results |
| Workflow | fulfill-order.dsl | State transitions |
| Event subscription | payment-events.dsl | Correlation/resume |
| API operation | order-api.dsl | Contract generation |
| Environment profile | staging-profile.dsl | Effective config |
| Code generation | generated-order-app | Target compilation |

### 6.1. Coverage by construct

Each important parser rule or semantic feature should have at least one valid fixture. Cases with multiple branches need more examples.

### 6.2. Coverage by user journey

Beyond individual constructs, at least one end-to-end flow is needed to prove components work together.

### 6.3. Coverage by error

Each major validation group should have an error example and expected diagnostic. Users learn both how to write correctly and how to recognize mistakes.

### 6.4. Coverage is not example count

Having many files does not equate to good coverage. Duplicate examples add no value. Measure by features, use cases, and tested behaviors.

## 7. Structure of a canonical example

An example in the catalog can follow this structure:

1. Title and objective.
2. Level or prerequisites.
3. Use case.
4. DSL source.
5. Dependencies and file layout.
6. How to run.
7. Expected output or behavior.
8. Explanation of key parts.
9. Variants or edge cases.
10. Links to related features/references.
11. Version and owner.

### 7.1. Metadata

Metadata can be stored in a manifest:

~~~yaml
id: workflow-order-approval
title: Order approval workflow
level: intermediate
features:
  - workflow
  - event
  - timeout
files:
  - workflow/order-approval.dsl
expected:
  - workflow-completes-after-approval
dslVersion: "2.x"
~~~

Metadata helps the documentation site and test harness locate examples by feature.

### 7.2. Learning objectives

State clearly what readers will learn. For example: "After this example, readers can declare a workflow, wait for an approval event, and handle timeouts."

### 7.3. Prerequisites

Specify compiler/runtime versions, required imports, and prior knowledge. Avoid making readers guess the environment.

### 7.4. Expected result

If the example generates files, list expected files or digest/summary. If executing a workflow, describe state transitions and event sequences.

### 7.5. Cleanup

For examples that create resources or run services, explain how to clean up test data and stop processes. Do not let examples alter the environment unintentionally.

## 8. Canonical examples for basic syntax

A DSL suite needs to start with basic constructs: modules, declarations, types, and literals.

Example:

~~~text
module shop.catalog

type ProductId = Identifier

entity Product {
    id: ProductId
    name: String
    price: Money
    active: Boolean = true
}
~~~

This example can serve as the canonical sample for:

- Module declarations.
- Type aliases.
- Entity declarations.
- Field declarations.
- Primitive/domain types.
- Default values.

### 8.1. Keep examples focused

Do not add imports, inheritance, or validation to the first example if the goal is introducing entities.

### 8.2. Explain defaults

If a field has a default, explain whether the default is applied at parse time, model construction, or runtime. These semantics affect users and must be clear.

### 8.3. Expected AST

A simplified AST diagram can accompany it to show what model the parser creates. There is no need to print all internal node metadata if it does not help the reader.

## 9. Canonical examples for validation and diagnostics

A validation example should include both valid source and invalid source.

Source:

~~~text
entity Customer {
    email: EmailAddress
    age: Integer
}

rule validCustomer {
    require age >= 0
    require validEmail(email)
}
~~~

Invalid input:

~~~text
Customer {
    email = "not-an-email"
    age = -3
}
~~~

Expected diagnostics:

~~~text
ERROR INVALID_EMAIL at email
ERROR NEGATIVE_AGE at age
~~~

### 9.1. Diagnostic codes

If the compiler has stable error codes, use those codes in examples. Messages may change across versions or locales.

### 9.2. Source location

Indicate the error location and expected highlight range. This is helpful for editor integration.

### 9.3. Fix suggestions

Corrected source can be shown along with why it is valid. Do not offer a quick fix if an automated edit might alter business meaning.

## 10. Canonical examples for a query DSL

Query examples need a small dataset and expected rows so readers can verify results by hand.

Source:

~~~text
query openOrders {
    from Order
    where status in [PENDING, PAID]
    orderBy createdAt descending, id ascending
    limit 20
}
~~~

Dataset fixture:

| id | status | createdAt |
|---|---|---|
| o-101 | PENDING | 2026-01-10 |
| o-102 | PAID | 2026-01-12 |
| o-103 | SHIPPED | 2026-01-13 |
| o-104 | PENDING | 2026-01-12 |

Expected result should contain only o-102, o-104, and o-101 in the declared ordering, with a tie-breaker when timestamps match.

### 10.1. Small and purposeful data

The dataset should be small enough for readers to compute results manually. If there are nulls, duplicates, or boundaries, note the purpose of each record.

### 10.2. Expected result

Do not merely write "returns a list of orders." List record order, page metadata, or JSON output.

### 10.3. Deterministic queries

Use a total ordering when pagination must be stable. Do not rely on default database ordering.

## 11. Canonical examples for workflows and events

A workflow example should show states, transitions, events, timeouts, and final outcomes.

~~~text
workflow fulfillOrder(orderId: OrderId) {
    let order = loadOrder(orderId)
    requestPayment(order)

    wait for PaymentCaptured
        where event.orderId == orderId
        timeout 15m
        as payment

    reserveInventory(order, payment)
    markOrderReady(order)
}
~~~

### 11.1. Event fixtures

Provide sample event payloads and correlation IDs to test resuming the right workflow instance.

### 11.2. State timeline

A timeline can be presented:

~~~text
Created
  -> AwaitingPayment
  -> PaymentCaptured
  -> InventoryReserved
  -> Ready
~~~

### 11.3. Timeout branches

Include separate examples for timeouts or declined payments. With only the happy path, readers will not know how the workflow handles errors.

### 11.4. Side effects

If an example sends email, charges money, or creates a shipment, use a fake service or sandbox. State explicitly that the run command does not touch production.

## 12. Canonical examples for APIs and data

An API example should include the contract, request, response, and errors.

~~~text
service OrderApi {
    operation createOrder {
        method POST
        path "/v1/orders"
        request CreateOrderRequest
        response 201 Order
        errors [400, 401, 409, 422]
    }
}
~~~

Request:

~~~json
{
  "customerId": "cus-10",
  "items": [
    {"productId": "prd-3", "quantity": 2}
  ]
}
~~~

Expected response:

~~~json
{
  "id": "ord-42",
  "status": "PENDING"
}
~~~

### 12.1. Contract generation

If the DSL generates OpenAPI or schemas, the example should include the generated artifact or link to a fixture for verification.

### 12.2. Security

Use fake tokens and sandbox endpoints. Never place real credentials in examples or screenshots.

### 12.3. Error responses

Include at least one validation/authentication error example so consumers know the error format.

## 13. Canonical examples for profiles and configuration

Configuration DSL examples should demonstrate base profiles, overrides, and effective configuration.

~~~text
config service {
    port = 8080
    logging.level = INFO
}

profile development {
    logging.level = DEBUG
}

profile production {
    logging.level = WARN
    database.url = env("DATABASE_URL", required = true)
}
~~~

### 13.1. Separating secrets

Use only secret references or placeholders. Never store real passwords in samples.

### 13.2. Effective configuration

Display the merged result so readers understand precedence. Redact any secret values.

### 13.3. Validation

Include an invalid profile to illustrate required parameters or cross-field constraints.

## 14. Canonical examples for imports and model reuse

Reuse examples should have at least two modules to show dependencies clearly.

~~~text
module common.money {
    type Money {
        amount: Decimal
        currency: CurrencyCode
    }
}
~~~

~~~text
module sales.order {
    import common.money.Money

    entity Order {
        total: Money
    }
}
~~~

### 14.1. File layout

Specify which file contains the common module and which file imports it.

### 14.2. Build order

If the compiler requires dependency resolution, state how to load or build packages.

### 14.3. Version compatibility

If the common module is versioned, record the version used by the example. Do not use unspecified dynamic versions.

## 15. Canonical examples for code generation

Code generation examples must show the relationship between DSL source and output.

~~~text
entity Customer {
    id: CustomerId
    name: String
}
~~~

Generated output can be a target class or schema. Example:

~~~java
public final class Customer {
    private CustomerId id;
    private String name;
}
~~~

### 15.1. Generated files

Specify the output directory, created files, and how to regenerate.

### 15.2. Do not hand-edit output

If the output is a generated artifact, instructions should not ask learners to edit generated files. Changes must stay in the DSL or generator templates.

### 15.3. Deterministic output

Golden output should be stable, without unnecessary absolute paths or timestamps.

### 15.4. Compile/run

If the generator emits code, run the target compiler or tests to confirm the output is usable.

## 16. Canonical examples for error handling and edge cases

The example suite should not consist solely of happy paths. It needs to demonstrate boundaries where users commonly misunderstand behavior.

Cases to include:

- Empty document.
- Missing required field.
- Unknown identifier.
- Duplicate declaration.
- Ambiguous import.
- Type mismatch.
- Invalid enum value.
- Null handling.
- Invalid date/time format.
- Circular dependency.
- Unsupported feature.
- Resource limit exceeded.
- Permission denied.
- Runtime timeout.

### 16.1. Targeted error examples

Each negative example should state which invariant is violated and which expected diagnostic should appear.

### 16.2. Do not teach wrong usage as best practice

Label "Invalid example" or "Anti-pattern" clearly. Never place invalid code next to canonical code without explanation.

### 16.3. Edge cases can be test-only

Not every edge case belongs in a tutorial. Some can live only in the test corpus and reference for compiler authors.

## 17. Example catalog and directory structure

A project can organize examples as follows:

~~~text
examples/
├── 00-getting-started/
│   ├── hello.dsl
│   └── README.md
├── 10-language-basics/
│   ├── declarations/
│   ├── expressions/
│   └── types/
├── 20-domain-model/
│   ├── customer/
│   └── order/
├── 30-query/
│   ├── filtering/
│   └── pagination/
├── 40-workflow/
│   ├── approval/
│   └── events/
├── 50-integration/
│   ├── api/
│   └── codegen/
├── 90-error-cases/
└── manifest.yml
~~~

### 17.1. Numbering

Numeric prefixes help sort the learning path, yet stable IDs should not depend on ordering. Use slugs or manifest IDs for deep links.

### 17.2. Group by concept

Grouping by concept helps users search quickly. Tags like beginner, intermediate, security, runtime, or migration can be added.

### 17.3. One example, multiple presentations

A single source file can be reused in docs, tests, and workshops. Avoid copying content into multiple independent copies.

### 17.4. Example manifest

The manifest can store title, feature tags, source paths, expected outputs, DSL version, required dependencies, and test command.

## 18. Canonical examples as executable documentation

An example can be executed automatically to confirm documentation is not outdated.

### 18.1. Test harness

The test harness can discover all example manifests, parse sources, and run expected checks.

### 18.2. Golden files

Generated output can be compared against golden files. When output changes intentionally, reviewers inspect the diff and update fixtures.

### 18.3. Smoke tests

Project examples can build/run in CI with simulated dependencies. Avoid calling unstable external services unnecessarily.

### 18.4. Version pinning

Examples need to pin compiler/runtime versions or run across a supported version matrix. Using uncontrolled latest versions can cause examples to break randomly.

### 18.5. Documentation build

CI can check links, snippet references, and metadata. If docs embed source files, the build should confirm the files exist.

### 18.6. Expected output normalization

Normalize line endings, paths, and timestamps before comparing. Do not ignore meaningful differences like record order or error codes.

## 19. Difficulty rating and learning path

Canonical examples should help learners progress gradually from basics to advanced topics.

A possible path:

1. Hello DSL: parse a minimal file.
2. Declarations: create types and entities.
3. Expressions: use operators and functions.
4. Validation: add constraints.
5. Modules: import and reuse models.
6. Query: filter, order, and paginate.
7. Workflow: states, events, and timeouts.
8. API: declare operations and schemas.
9. Code generation: produce target artifacts.
10. Deployment: profiles, builds, and releases.

### 19.1. Prerequisite graph

Some examples require earlier examples. Dependencies can be expressed in the manifest so the portal suggests order.

### 19.2. Progressive complexity

Each example should introduce only a few new concepts. Adding many concepts at once makes it hard for learners to see what caused an error.

### 19.3. Optional challenges

Extension exercises can follow a canonical example, yet expected solutions must be separated from challenges learners attempt on their own.

### 19.4. Learning outcomes

Each example page should state what learners can do after completing it, not merely list used syntax.

## 20. Managing example versions

Examples can be tied to DSL versions or release branches.

### 20.1. Versioned examples

If syntax changes across major versions, store separate examples per version or migration branch. Older users need access to accurate docs.

### 20.2. Compatibility matrix

Record minimum compiler/runtime versions and tested versions.

### 20.3. Deprecation

When an example uses deprecated syntax, replace it with a new example and retain the old one in a migration guide if still needed.

### 20.4. Changelog

Changes to expected output or behavior of a canonical example should include a rationale and link to an issue/PR.

### 20.5. Immutable release examples

Release docs should point to the example snapshot corresponding to the released version. Do not modify old content in ways that prevent users from reproducing historical docs.

## 21. Review and governance for canonical examples

Canonical examples shape how the community understands the DSL, so they require responsible review.

### 21.1. Example owners

Each group of examples can have an owner responsible for source, expected output, and documentation.

### 21.2. Review criteria

Reviewers can evaluate representativeness, readability, behavior, security, version, and test coverage.

### 21.3. Canonical status

Not every sample is canonical. Items can be marked stable/reference, experimental, tutorial-only, or test-only.

### 21.4. Changing a canonical example

If a canonical example changes behavior, review it like a contract change. For formatting or typos, the process can be lighter.

### 21.5. Community feedback

Users can propose additional examples based on real use cases. Maintainers should assess whether the use case is common and aligns with project goals.

## 22. Security and safety in examples

Examples are often copied into real projects, so they must be safe from the start.

Principles:

- Use fake domains and synthetic data.
- Never include API keys, passwords, or private keys.
- Never point to production endpoints.
- Never perform real deletions or payments.
- Use mock services or sandboxes.
- Restrict permissions of sample credentials.
- Clearly document side effects and cleanup.
- Never require disabling TLS or authorization for examples to run.
- Do not use dependencies from unknown sources.
- Never include real personal data in fixtures.

### 22.1. Secure defaults

Configuration examples should use safe defaults. If an insecure configuration must be shown to explain risks, label it clearly and never present it as recommended.

### 22.2. Sandbox isolation

Interactive examples should run in sandboxes with quotas, network policies, and temporary data. Users must know which actions create resources.

### 22.3. Cleanup

If an example creates databases, containers, or cloud resources, provide cleanup commands and auto-cleanup deadlines if applicable.

## 23. Measuring the quality of an example suite

Several metrics can be tracked:

- Percentage of canonical examples that parse/build successfully.
- Number of features with representative examples.
- Number of deprecated examples.
- Number of doc bugs caused by snippets no longer running.
- Time to complete the getting-started task.
- Tutorial completion rate among learners.
- Number of issues resolved via links to examples.
- Percentage of examples with automated tests.

### 23.1. Do not optimize solely for count

The goal is not having as many examples as possible. A small suite with clear structure, coverage, and expected behavior is usually better than a large unmaintained samples folder.

### 23.2. Qualitative feedback

Observing newcomers using examples reveals points of confusion metrics miss. Record recurring questions and improve instructions.

### 23.3. Maintenance cost

Examples depending on many services or packages can be costly to keep working. Weigh learning value against maintenance cost.

## 24. Common mistakes when choosing examples

| Mistake | Consequence | Remedy |
|---|---|---|
| Choosing domain-unrelated examples | Learners struggle to see DSL goals | Use representative use cases |
| Examples too large from the start | Hard to learn and debug | Start from minimal examples |
| Happy path only | Users do not know error handling | Add negative/edge examples |
| No expected output | Unclear if example ran properly | Record verifiable results |
| Using real data or secrets | Info leaks and side-effect risks | Synthetic data and sandboxes |
| Copying snippets in multiple places | Content drifts over time | Single source reused in many places |
| Not versioning | Old examples mistaken for current syntax | Attach DSL/toolchain versions |
| No automated tests | Stale snippets go undetected | Executable documentation |
| Covering only grammar | Missing semantics/runtime behavior | Feature and end-to-end examples |
| No owner | Broken examples left unfixed | Assign ownership |
| Too many edge cases in tutorials | Learning path becomes heavy | Separate reference/test-only examples |
| Silently changing canonical examples | Users cannot reproduce old results | Reviews and changelog |

## 25. Comprehensive example: canonical example suite for an order DSL

A practice project can select the Order Management domain and create an example suite:

~~~text
examples/order-management/
├── 01-domain-model/
│   ├── customer.dsl
│   ├── product.dsl
│   └── order.dsl
├── 02-validation/
│   ├── valid-order.dsl
│   └── invalid-order.dsl
├── 03-query/
│   ├── open-orders.dsl
│   └── order-pagination.dsl
├── 04-workflow/
│   ├── fulfill-order.dsl
│   └── payment-timeout.dsl
├── 05-api/
│   ├── order-api.dsl
│   └── order-events.dsl
├── 06-configuration/
│   ├── base-profile.dsl
│   └── production-profile.dsl
├── 07-codegen/
│   └── generated-order-service/
└── manifest.yml
~~~

### 25.1. Learning flow

Learners start from Customer/Product/Order models, then add validation, queries, workflows, APIs, and profiles. Each step uses previous models to show how DSL features work together.

### 25.2. Expected outputs

Each folder can contain expected AST snapshots, diagnostics, query results, or generated outputs. CI runs all examples to verify.

### 25.3. Negative cases

invalid-order.dsl can illustrate negative quantity or unresolved customer ID. payment-timeout.dsl illustrates an event failing to arrive on time.

### 25.4. End-to-end

The fulfill-order example can use mock payment and inventory services to run the entire workflow without calling real systems.

### 25.5. Canonical status

The manifest can tag examples used in tutorials, examples used in references, and fixtures intended only for compiler tests.

## 26. Sample manifest for an example catalog

A manifest can describe:

~~~yaml
examples:
  - id: order-domain-model
    title: Order domain model
    level: beginner
    status: canonical
    dslVersion: "2.x"
    features:
      - module
      - entity
      - type
    source:
      - 01-domain-model/order.dsl
    checks:
      - parse
      - ast-snapshot
    expected:
      - 01-domain-model/expected/order.ast

  - id: fulfill-order-workflow
    title: Fulfill an order
    level: advanced
    status: canonical
    dslVersion: "2.x"
    features:
      - workflow
      - event
      - timeout
    source:
      - 04-workflow/fulfill-order.dsl
    checks:
      - parse
      - semantic
      - integration
~~~

The manifest helps tools discover sources automatically, select tests, and generate catalog pages. The manifest schema must be versioned so tooling can read it reliably.

## 27. Principles for defining canonical examples

When building an example suite for a DSL project, the following principles apply:

1. **Start from use cases.** Examples must demonstrate real problems the DSL solves.
2. **Categorize by purpose.** Separate minimal, feature, end-to-end, error, and integration examples.
3. **Build a coverage matrix.** Cover grammar, semantics, runtime, tooling, and deployment.
4. **Keep examples small with sufficient context.** Omit details that do not serve the goal.
5. **Include expected behavior.** Readers and CI know what the right result is.
6. **Use an extensible cross-cutting domain.** Helps connect chapters and features.
7. **Include negative cases.** Explain errors and how to fix them.
8. **Maintain executable examples.** Parse/build/run in CI where appropriate.
9. **Attach versions and owners.** Know which release an example belongs to and who is responsible.
10. **Reuse the same source.** Docs, tests, and workshops should not maintain diverging copies.
11. **Ensure safety.** Synthetic data, sandboxes, no secrets, and cleanup.
12. **Review canonical changes.** Evaluate impact on learners and compatibility.
13. **Measure maintenance cost.** Remove examples that no longer add value or cannot be maintained.
14. **Keep the learning path clear.** Increase difficulty step by step and state prerequisites.

## 28. Conclusion

Defining canonical examples means selecting and managing a representative sample set for the DSL's syntax, semantics, and use cases. Canonical examples help the team align on design, guide learners, serve as fixtures for the parser/compiler, and verify product behavior. They need clear goals, valid sources, expected results, versions, dependencies, and verification steps.

A good example suite combines minimal syntax examples, feature examples, negative cases, end-to-end projects, and integration scenarios. A cross-cutting domain helps learners see how DSL parts connect; a coverage matrix ensures important features are not missed. When examples run automatically, are managed like code, and are reviewed alongside releases, documentation does not drift from implementation.

In a practice project, canonical examples also serve as criteria for evaluating language design: can the DSL express use cases naturally, do users understand the results, and do compiler/runtime components work together? Picking the right examples from the outset helps the team build a product that is learnable, testable, and extensible long-term.
