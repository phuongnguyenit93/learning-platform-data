# Declaring Contract Names, Descriptions, and Groups

## 1. Learning Objectives

When a project has only three HTTP contracts, readers can open each file to guess which contract tests which scenario. But when a provider has dozens of endpoints, multiple consumers, and hundreds of success/error scenarios, a file named `contract-17.groovy` is no longer helpful. Tests fail yet reports only show hard-to-read auto-generated method names; stubs are published without clear ownership of which consumer or business flow they belong to; reviewers do not know why a response contains a certain field.

Therefore, in **HTTP Contract DSL**, choosing a **name**, writing a **description**, and organizing **contract groups** are part of test design, not decoration. This information helps answer:

- Which behavior does the contract protect?
- Which consumer or business flow uses that behavior?
- Where are success, missing data, authentication error, or conflict scenarios placed?
- When a contract-generated test fails, how do we locate the exact source file and responsible owner?
- When publishing stubs or migrating versions, how do we know which group of contracts is affected?

This lesson belongs to the **HTTP Contract DSL** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module scope is practicing contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract (SCC), covering consumer tests, provider verification, stub generation, version management, data isolation, and CI/CD.

The focus of this lesson is **Spring Cloud Contract Groovy HTTP DSL**: the `name` field, the `description` field, and how contract files are grouped. It also compares this with writing interaction descriptions in Pact to avoid confusing contract names with consumer/provider identity.

After studying, you will be able to:

1. Name contracts stably, expressing behavior and expected outcomes.
2. Write descriptions reflecting consumer needs, preconditions, and response rules.
3. Distinguish file names, DSL names, interaction descriptions, and participant identities.
4. Group HTTP contracts by consumer, feature, or endpoint without misrepresenting ownership.
5. Understand the role of name/description in generated tests, stubs, and reviews.
6. Maintain contract groups across Java/Spring versions and in CI/CD.

## 2. Four Easily Confused Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Contract name** | Identifier for a specific scenario in the DSL. | `getStockWhenSkuExists` |
| **Contract description** | Sentence explaining behavior in business language. | When SKU exists, return stock count and HTTP 200. |
| **Contract group** | Way of organizing multiple files/scenarios along meaningful boundaries. | `contracts/checkout-service/stock` |
| **Application identity** | Real consumer/provider names participating in integration. | `checkout-service` and `inventory-service` |

Two contract names can belong to the same provider and the same group. Two different providers can both have a scenario meaning "getById", without thereby sharing the same identity. Conversely, two separate consumers must not be merged into one pacticipant just because they share the feature name "stock".

In Spring Cloud Contract, declaring `name` and `description` **does not automatically create a participant in Pact Broker**. Pacticipant is a Pact concept determined from a pact's consumer/provider names. SCC typically manages contract sources and stub artifacts per project/provider, and does not by default publish Pact interactions to a Broker.

## 3. Running Problem Example: inventory-service

Suppose `inventory-service` provides the API:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

When the product exists:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "warehouseId": "WH-01"
}
~~~

When the SKU does not exist:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "STOCK_NOT_FOUND",
  "message": "Stock item does not exist"
}
~~~

`checkout-service` needs the `available` quantity to place orders; `warehouse-ui` needs `warehouseId` for display. The provider should have clearly distinguishable contracts such as:

- `getStockAvailableForCheckout`
- `getStockNotFoundForCheckout`
- `getStockWithWarehouseForUi`

Which name is used also depends on how contracts are organized: if responses and expectations are completely shared across multiple consumers, a neutral name like `getStockAvailable` grouped by feature can be used. If individual consumers have genuinely distinct requirements, separating names and grouping by consumer can be clearer.

## 4. Declaring Name and Description in SCC Groovy DSL

With Spring Cloud Contract, a Groovy file typically returns a Contract:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "getStockWhenSkuExists"
    description "When SKU-123 exists, return stock quantity and HTTP 200"

    request {
        method GET()
        urlPath("/api/stocks/SKU-123")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            available: 7
        )
    }
}
~~~

Meaning of the components:

- **name** sets a short, stable name for the contract scenario.
- **description** explains behavior at the level a consumer can rely on.
- **request** defines the request that triggers the interaction.
- **response** defines the conditions the provider side must satisfy.

DSL syntax may have minor differences depending on SCC version and generator configuration; the illustrative example uses common Groovy HTTP syntax. Choose consistent dependency/plugin versions across the project. Do not treat illustrative snippets as a substitute for verifying the real API at a later QA step.

### Names Do Not Replace Request/Response

Naming a contract `getStockReturns404` does not make the verifier automatically check HTTP 404. The DSL must declare the actual status:

~~~groovy
response {
    status NOT_FOUND()
}
~~~

Similarly, a description stating "returns exact quantity" does not create a matcher for quantity. HTTP and JSON constraints must be expressed in the corresponding request/response blocks and matching rules.

## 5. Contract Naming Conventions

A good name typically takes the form:

~~~text
<action><target><condition or special outcome>
~~~

Examples:

| Name | Clear? | Note |
| --- | --- | --- |
| `getStockWhenSkuExists` | Good | States action and condition. |
| `getStockWhenSkuMissing` | Good | Distinguishes the 404 branch. |
| `createReservationWhenStockAvailable` | Good | Distinguishes reservation creation branch. |
| `rejectReservationWhenQuantityExceedsStock` | Good | Expresses business rule. |
| `contract001` | Poor | No business meaning. |
| `getStuff` | Poor | Unclear object and condition. |
| `testcaseForFixIssue4321` | Poor | Tightly coupled to a ticket; does not express the contract. |
| `shouldWork` | Poor | Does not indicate any outcome. |

Use unaccented Latin characters and a consistent style such as camelCase for the `name` field and snake_case for file names. Avoid spaces, special characters, build timestamps, or random UUIDs in `name` so names remain durable when used as the basis for generated identifiers.

A contract name does not need to hold every detail. A name can be short while `description` explains the exact case. Do not create names so long that you copy the entire body into the name.

## 6. File Name and DSL Name: Related but Not Identical

Example file:

~~~text
src/test/resources/contracts/
  stock/
    get_stock_when_sku_exists.groovy
~~~

File content:

~~~groovy
Contract.make {
    name "getStockWhenSkuExists"
    description "SKU exists; provider returns 200 with available field"
    // request and response defined below
}
~~~

The file name helps humans locate and review the contract. The `name` field in the DSL is the scenario name that the tool may use when generating tests/identifiers, depending on version and generator. **They do not have to match character for character**, but they should share the same meaning.

If the file is named `get_stock_when_sku_exists.groovy` yet `name` is `createReservationFailure`, reviewers will suspect an erroneous copy-paste.

### Stability Principles

- Do not rename files or `name` every time an example value like SKU or quantity changes.
- Rename when behavioral scope genuinely changes or the old name is misleading.
- Do not rely on random script-generated file names.
- In a pull request, if renaming, explain why so reviewers can separate organizational changes from contract changes.

## 7. Writing Descriptions Consumers Can Understand

A good description should answer three questions:

1. **Context:** when does the request arrive or what state is the data in?
2. **Behavior:** what will the provider return?
3. **Significance:** what part does the consumer need to rely on?

Good description examples:

~~~text
When checkout queries a SKU that is in stock,
inventory returns HTTP 200 with SKU and available as an integer.
~~~

Or:

~~~text
When the SKU does not exist yet, inventory returns HTTP 404
with error code STOCK_NOT_FOUND so checkout stops placing the order.
~~~

Poor descriptions:

~~~text
Test GET stock.
~~~

Or:

~~~text
Verify controller calls service and repository exactly three times.
~~~

The second example describes internal implementation, not an HTTP contract between two systems. Contracts should protect requirements visible at the boundary, not freeze class structures, repository names, or internal method call counts.

## 8. Distinguishing Description from Provider State and Sample Data

In Pact, a provider state such as "SKU-123 exists" is a precondition so provider verification can build fixtures. In SCC HTTP DSL, many contracts are written based on sample request/response and generated tests; test data must be designed so the provider returns the right result.

Writing "SKU exists" in `description` does not automatically insert a SKU row into the database. Fixture setup is implemented in test setup/base classes, Testcontainers, repository setup, or other isolation mechanisms. Do not expect a contract's name or description to create data.

Example:

~~~text
description:
  "SKU-123 exists and has available=7"

fixture:
  SKU-123 -> available=7 in test DB

actual DSL:
  GET /api/stocks/SKU-123
  expected HTTP 200
  expected JSON fields sku, available
~~~

All three parts must align. If the fixture creates `available=0` while the contract expects `7` by equality, the generated provider test may fail regardless of how well the description is written.

## 9. One Feature Often Needs Multiple Distinctly Named Contracts

Just one endpoint `GET /api/stocks/{sku}` already has several branches:

| Scenario name | Request/condition | Expected result |
| --- | --- | --- |
| `getStockWhenSkuExists` | Valid SKU, data present | 200 + stock body |
| `getStockWhenSkuMissing` | Valid SKU, no data | 404 + error code |
| `getStockWhenSkuInvalid` | Malformed SKU | 400 + validation error |
| `getStockWhenCallerUnauthorized` | Missing or invalid credentials | 401 or actual auth policy |
| `getStockWhenProviderUnavailable` | External dependency unavailable | 503 per committed public contract |

It is not strictly necessary to write a Pact/SCC contract for every error that no consumer uses. However, scenarios that consumers must handle differently should have separate names and descriptions, avoiding collapsing everything into `oneGetStockContract` with a complex body.

### One File, One Scenario

One file per contract is usually easy to read and review:

~~~text
get_stock_exists.groovy
get_stock_missing.groovy
get_stock_invalid.groovy
~~~

SCC allows other contract representations depending on DSL/version, but splitting small scenarios makes diffs, generated tests, and ownership easier to track. Do not bundle unrelated branches together just to reduce file count.

## 10. HTTP Contract Groups: Do Not Confuse with the `name` Field

**Group** is an organizational way for humans and pipelines to find related contracts. In SCC HTTP Groovy DSL, you should not assume a standard, universal `group` field exists inside `Contract.make` to automatically group tests/stubs. The most common and clearest grouping approach is **directory structure under contracts**, combined with naming conventions and build configuration when needed.

Example grouping by feature:

~~~text
src/test/resources/contracts/
  stock/
    get_stock_exists.groovy
    get_stock_missing.groovy
  reservation/
    create_reservation.groovy
    reject_reservation.groovy
~~~

Or grouping by consumer first, then feature:

~~~text
src/test/resources/contracts/
  checkout-service/
    stock/
      get_stock_for_checkout.groovy
    reservation/
      create_reservation.groovy
  warehouse-ui/
    stock/
      get_stock_with_warehouse.groovy
~~~

This structure is a **source organization convention**. What paths mean for generated packages, mappings, or stub packaging may depend on SCC version and plugin configuration. Do not treat folder names as a Pact participant or an automatic Broker tag.

## 11. Choosing Grouping Criteria Based on Team Needs

### Grouping by Endpoint or Bounded Context

Suitable when the provider owns shared contracts for multiple consumers:

~~~text
contracts/
  stock/
  reservation/
  warehouse/
~~~

Advantages: easy to find all cases for an API/domain; avoids unnecessary duplication. Limitation: harder to tell which consumer depends on a scenario without other metadata/communication processes.

### Grouping by Consumer Then Feature

Suitable when the provider serves interactions with differing needs across multiple consumers:

~~~text
contracts/
  checkout-service/stock/
  warehouse-ui/stock/
~~~

Advantages: each consumer's requirement boundary is clearer, convenient when using conventions to split stub/test resources. Limitation: if two consumers use identical contracts, duplication or drift during updates can occur.

### Grouping by Outcome Type

~~~text
contracts/
  stock/
    success/
    validation-error/
    not-found/
~~~

Suitable if a single endpoint has very many variants. For small projects, this can make the directory tree unnecessarily deep.

### Selection Rule

Pick **one primary axis** (feature or consumer), then use file names to express the remaining behavior. Keep the structure shallow enough to browse easily; do not create five- or six-level directory trees just to encode every piece of metadata in paths.

## 12. Illustrative Directory Tree for the Inventory Provider

~~~text
inventory-service/
  src/
    test/
      resources/
        contracts/
          checkout-service/
            stock/
              get_stock_available.groovy
              get_stock_not_found.groovy
            reservation/
              create_reservation.groovy
              reject_insufficient_stock.groovy
          warehouse-ui/
            stock/
              get_stock_with_warehouse.groovy
  pom.xml
~~~

The file list reads cleanly in two dimensions:

- `checkout-service` needs stock lookups and reservations.
- `warehouse-ui` needs to display warehouse information.

Each file still has its own `name` and `description`. If checkout switches to another API, the checkout group can change without disturbing `warehouse-ui`, provided the contracts genuinely differ.

If a consumer name changes in the organization, that is not necessarily an HTTP contract change, though it can affect paths and stub selection workflows; evaluate the pipeline before performing bulk moves.

## 13. Two Complete Contracts in the Same Group

### Success Contract

Path:

~~~text
src/test/resources/contracts/checkout-service/stock/get_stock_available.groovy
~~~

Content:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "getStockAvailable"
    description "Checkout receives SKU and available stock count when product exists"

    request {
        method GET()
        urlPath("/api/stocks/SKU-123")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            available: 7
        )
    }
}
~~~

### 404 Contract

Path:

~~~text
src/test/resources/contracts/checkout-service/stock/get_stock_not_found.groovy
~~~

Content:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "getStockNotFound"
    description "Checkout receives 404 and error code when SKU does not exist"

    request {
        method GET()
        urlPath("/api/stocks/SKU-NOT-FOUND")
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "STOCK_NOT_FOUND",
            message: "Stock item does not exist"
        )
    }
}
~~~

Both contracts are in the same `stock` group but have different `name` and `description` values. Provider-side test fixtures must create `SKU-123` and ensure `SKU-NOT-FOUND` does not exist. Stable test data makes generated verification reproducible; names and descriptions help readers understand both protected behaviors.

## 14. Naming and Describing Validation Cases

HTTP 400 for an invalid request differs semantically from 404. Example:

~~~groovy
Contract.make {
    name "getStockRejectsInvalidSku"
    description "Malformed SKU returns 400 so consumer displays input error"

    request {
        method GET()
        urlPath("/api/stocks/INVALID%20SKU")
    }

    response {
        status BAD_REQUEST()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "INVALID_SKU",
            message: "SKU format is invalid"
        )
    }
}
~~~

Percent-encoded paths and URL decoding behavior must align with the real framework/router. If this path does not trigger validation in the application, replace it with an example input that the provider genuinely considers invalid. What matters is naming after **externally visible HTTP behavior**, not internal exception classes.

For example, `getStockThrowsIllegalArgumentException` is worse than `getStockRejectsInvalidSku`: the internal exception can change while the HTTP contract remains 400 + error body.

## 15. How Do Name and Description Connect to Generated Tests and Stubs?

Spring Cloud Contract reads contract sources and can generate:

1. **Provider-side tests** verifying the implementation satisfies request/response.
2. **Stub mappings** so consumers can run against stubs instead of the real provider.

The contract name may be used during test naming/generated identifier creation depending on DSL and generator; file path and package/group structure aid artifact traceability. Exactly how `name` appears in generated class/method names depends on SCC version and plugin configuration. **Do not assume every SCC version always generates a method named 100% identically to `name`.**

Error report example:

~~~text
Generated contract test failed:
  expected HTTP 404
  actual HTTP 200

Source contract:
  checkout-service/stock/get_stock_not_found.groovy

DSL name:
  getStockNotFound

Description:
  Checkout receives 404 and error code when SKU does not exist
~~~

Being able to trace back to the source file and intent makes debugging faster than an undescribed `contract002.groovy` file.

### Do Not Treat Names as Proof of Behavior

A generated test named `getStockNotFound` can still pass with wrong logic if the DSL describes the body too loosely or the fixture is wrong. Verification depends on request/response definitions, test setup, and real provider code; naming only aids identification and maintenance.

## 16. Maven Configuration to Process Contract Sets

Example of a provider using the Spring Cloud Contract Maven plugin:

~~~xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>4.2.0</version>
    <extensions>true</extensions>
    <configuration>
        <testFramework>JUNIT5</testFramework>
        <baseClassForTests>
            com.example.inventory.contract.InventoryContractBase
        </baseClassForTests>
    </configuration>
</plugin>
~~~

The example only illustrates the plugin and base class selection mechanism; versions must match the Spring Cloud release train supported by the project. By convention, contract files usually reside in `resources/contracts` of the respective module. If changing this location, configure the source contract path per actual plugin/version and verify the build still discovers contracts.

### Role of the Base Class

The base class can contain:

- MockMvc or HTTP test environment setup.
- Database fixtures for stock and reservation.
- Spring test configuration, fixed Clock, intentional dependency mocks.
- State reset logic before tests to avoid execution-order coupling.

Do not confuse `baseClassForTests` with a group name. The base class is the execution foundation for generated tests; groups are organized by path/scenario and may need mapping to appropriate base classes.

## 17. When Multiple Groups Need Different Base Classes

A provider may have two contract sets:

~~~text
contracts/
  stock/
    get_stock_available.groovy
  reservation/
    create_reservation.groovy
~~~

The `stock` group has its own inventory fixtures; the `reservation` group needs to initialize reservation orders, stock locks, and other repositories. In SCC, there are mechanisms to configure multiple base classes, such as `baseClassMappings` in the Maven plugin with regex mapping contract paths/packages to base classes.

Illustrative mapping structure example:

~~~xml
<baseClassMappings>
    <baseClassMapping>
        <contractPackageRegex>.*stock.*</contractPackageRegex>
        <baseClassFQN>com.example.inventory.contract.StockBase</baseClassFQN>
    </baseClassMapping>
    <baseClassMapping>
        <contractPackageRegex>.*reservation.*</contractPackageRegex>
        <baseClassFQN>com.example.inventory.contract.ReservationBase</baseClassFQN>
    </baseClassMapping>
</baseClassMappings>
~~~

Regexes and matching behavior must be verified against the packages/paths produced by your project's SCC generator version; do not assume any arbitrary folder name always maps without verification. If two regexes overlap, base class selection policy can become unpredictable or wrong. Use clear group names, unambiguous regexes, and base classes that do not interfere with another group's data.

## 18. Grouping Does Not Mean Automatic Group Test Execution

Simply creating a `stock/` folder does not automatically make `mvn test -Dgroups=stock` or JUnit `@Tag("stock")` run that exact set of generated tests. File grouping, class/package naming, and test runner filtering are **different layers**.

If you need to run contracts by group in CI:

1. Define an identifiable contract tree and generated tests.
2. Determine how the SCC plugin creates classes/packages or output files in the active version.
3. Configure Surefire/Failsafe/Gradle Test to select the exact generated tests by class, package, or tag actually supported by the pipeline.
4. Verify no required contracts are missed during provider verification.

A CI stage running only the `stock` group can be useful for fast feedback, but the final gate for the provider must protect **the full set of supported contracts**, not just one convenient folder.

## 19. Should You Use `label` to Group HTTP Contracts?

SCC DSL has a `label` concept, especially useful in messaging workflows to trigger or identify a message contract. **`label` is not a universal HTTP grouping mechanism** that can replace file names, directories, or CI selectors.

For example, a label name like `stock-events` can make sense in a message-driven workflow, but you should not assume:

- a label on an HTTP contract automatically creates a `stock-events` stub folder,
- a label automatically configures a JUnit tag,
- a label automatically creates a Pact participant,
- a label automatically ensures the Broker selects the right consumer versions.

If the project wants custom group metadata, you must define the metadata processor and how code/CI uses it; adding a descriptive field does not mean tools understand it by default.

## 20. Relationship to Pact Consumer DSL

Pact JVM describes an interaction from the consumer side using fields like:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 exists and has 7 items")
        .uponReceiving("Checkout fetches stock for a SKU")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7))
        .toPact();
}
~~~

This is **Pact**, not SCC Groovy DSL. Conceptual correspondences:

| Purpose | SCC HTTP DSL | Pact HTTP DSL |
| --- | --- | --- |
| Identify contract/scenario | `name`, file name | `uponReceiving` interaction description |
| Explain need | `description` | interaction description, test name |
| Describe data precondition | Fixture/base test setup | `given` provider state |
| Consumer name | Not determined by `name` | `consumer` in `@Pact` |
| Provider name | Not determined by `name` | `provider` in `@Pact` |
| Grouping to locate source | Contracts tree and file convention | Package/test class, pact file per consumer/provider pair |
| Verify implementation | SCC-generated provider tests | Pact provider verification |

In Pact, the interaction description is not the consumer name, and the provider state is not a group name. These concepts perform different jobs.

### Interaction Descriptions Should Express the Request-Receiving Event

Prefer writing:

~~~text
Checkout fetches stock for a SKU
~~~

Avoid:

~~~text
Executes Repository.findBySku method in StockService
~~~

Like SCC, the description should attach to contract behavior at the boundary, not implementation details.

## 21. Java Test Groups Are Not Pact Participant Groups

With JUnit 5, teams can use `@Tag` to select test groups:

~~~java
@Tag("contract")
class CheckoutConsumerContractTest {
    // Consumer interactions for inventory-service.
}
~~~

Or:

~~~java
@Tag("provider-verification")
class InventoryProviderPactTest {
    // Verify pacts selected from Broker.
}
~~~

A tag is test runner metadata; it does not change consumer/provider names. In Spring Cloud Contract, generated tests do not naturally inherit tags from a folder or description field unless the pipeline/generator is configured to do so.

Do not use `@Tag("inventory-service")` to replace declaring the provider name in the Pact verifier. Application names and test execution groups may match as strings yet carry completely different meanings.

## 22. Relationship Between Grouping, Versioning, and Pact Broker

In Pact, each pact describes a consumer/provider relationship and is published tagged with consumer version, branch, or tag metadata per workflow. Provider verification publishes results tagged with provider version. The Broker uses this data to evaluate compatibility, not SCC folders or JUnit method names.

Example:

~~~text
checkout-service version 4.8
   |
   +-- pact with inventory-service
   |      +-- GET stock exists
   |      +-- GET stock missing
   |
inventory-service version 7.3
   |
   +-- provider verification result
~~~

Renaming an interaction just to make it prettier can alter the pact artifact/diff depending on interaction structure. Do not rename arbitrarily right before release. Conversely, renaming an SCC source file does not change Pact Broker identity. The two workflows must be tracked separately.

### Items to Keep Stable

- Consumer/provider names reflect deployable applications.
- Consumer and provider versions reflect immutable builds.
- Contract names reflect meaningful scenarios.
- Group folders reflect domain/consumer ownership.
- Descriptions explain behavior, without build versions or timestamps.

## 23. Naming and Review as Contracts Evolve

Suppose the initial contract is:

~~~text
name: getStockAvailable
description: Return HTTP 200 with sku and available
~~~

The provider adds `warehouseId` to the response for `warehouse-ui`. There are two situations:

**Situation A — `checkout` consumer does not need the new field.** Keep the checkout contract as-is if checkout still only needs `sku` and `available`. Create a separate contract for `warehouse-ui` when requirements differ. Do not necessarily rename `getStockAvailable` to `getStockAvailableWithWarehouseId` for every consumer.

**Situation B — `checkout` itself now needs `warehouseId`.** Update request/response expectations and description for checkout, and consider a new name if the old `name` no longer adequately describes the behavior. Reviewers need to see what changed in the contract body, not just the name.

### Distinguishing Name Refactors from Breaking Changes

| Change | Primary risk |
| --- | --- |
| Rename file while DSL request/response stay unchanged | Affects file discovery, generated identifiers, review history. |
| Change description only | Metadata diff or generated reports; does not alter HTTP behavior. |
| Change `name` | May alter generated test identity and artifact diff; check generator. |
| Change path/method/status/body | Potential real contract change requiring consumer/provider verification. |
| Move folder group | May affect base class selection, stubs, and pipeline. |
| Merge two consumers under one participant in Pact | Wrong identity and version lifecycle, severe Broker impact. |

## 24. Managing Consistent Descriptions Across Multiple Teams

In a large organization, descriptions should follow the same format so reviewers understand easily, while avoiding verbatim copy-pasting that no longer fits the scenario.

A reference template:

~~~text
When <business condition>,
provider <HTTP behavior>,
consumer relies on <key status/field/semantics>.
~~~

Example:

~~~text
When checkout requests quantity exceeding available stock,
inventory returns HTTP 409 with code INSUFFICIENT_STOCK,
so checkout does not confirm the order.
~~~

There is no need to mention every header if it is not essential to understanding the scenario. Security and error-mapping cases should explicitly note the status/code the consumer branches on.

### Avoiding Descriptions That Contradict the DSL

If `description` says 404 yet `response.status` is OK, that is a review signal needing clarification. Executable content of the generated test comes from the DSL, not the description prose.

An internal review checklist can compare `name`, `description`, request path, response status, and important fields on each contract. That is an author-recommended process; it does not imply SCC automatically runs semantic consistency checks.

## 25. Organizing Contract Groups When Shared by Multiple Java/Spring Projects

A monorepo has three independent providers:

~~~text
platform/
  inventory-service/
    src/test/resources/contracts/stock/
  pricing-service/
    src/test/resources/contracts/price/
  payment-service/
    src/test/resources/contracts/payment/
~~~

Each provider module keeps contract sources for the APIs it owns. A parent Maven POM or Gradle convention plugin can share plugin versions and test defaults, but should not force all providers to share the same output directory or base class.

For example:

- Inventory generated tests need an inventory database fixture.
- Pricing generated tests need currency/rule fixtures.
- Payment generated tests need payment state and sandbox isolation.

Putting all three groups under one shared `contracts` root without clear mapping can cause stub artifacts or generated tests to include wrong endpoints. Use **shared configuration, separate ownership**, similar to keeping pacticipant names separate in Pact.

## 26. CI/CD: Using Names and Groups to Trace Failures

A possible flow:

~~~mermaid
flowchart TD
    A["Add HTTP contract with name + description"] --> B["Place file in logical group"]
    B --> C["Commit and review change"]
    C --> D["SCC generates provider tests / stubs"]
    D --> E["Provider test with isolated fixture"]
    E --> F["Publish stub artifact by provider version"]
    F --> G["Consumer uses exact stub version"]
~~~

With Pact, the workflow is analogous, though contract distribution differs:

~~~text
Consumer test with interaction description
   -> generates Pact for exact consumer/provider
   -> publish with consumer version
   -> provider verifier selects pact versions
   -> publish verification with provider version
   -> can-i-deploy before deployment
~~~

SCC grouping does not replace Pact Broker selectors; Pact participant names do not replace source contract grouping. They complement each other at different layers.

### Useful Information in CI Reports

~~~text
Project: inventory-service
Contract group: checkout-service/stock
File: get_stock_not_found.groovy
Name: getStockNotFound
Description: Checkout receives 404 when SKU does not exist
Expected: HTTP 404
Actual: HTTP 200
~~~

The example shows a desired report presentation, not a claim that the plugin prints all fields in this format by default. CI can link reports back to files and version info so whoever fixes the issue finds the right place.

## 27. Common Anti-Patterns

| Anti-pattern | Problem | Remediation |
| --- | --- | --- |
| Names `test001`, `test002` | Do not convey purpose | Use names describing behavior and outcome. |
| Description only says "GET /stocks" | Does not distinguish 200/404/400 | State condition and key response details. |
| Name contains only a ticket ID | Fragile once ticket closes | Record ticket in issue/commit, use business name. |
| All contracts in one huge directory | Hard to find, easy to duplicate | Group intentionally by feature or consumer. |
| One folder per JSON field | Tree too deep, hard to browse | Group by behavior/endpoint. |
| Confusing `label` with HTTP group | Build fails to run intended group | Use explicit folders and test runner config. |
| Sharing one pacticipant name across consumers | Broker loses real identity | Name consumer/provider after deployable apps. |
| Description references internal repository | Increases unnecessary coupling | Describe HTTP boundary and consumer behavior. |
| Moving folders without updating mappings | Generated tests/stubs may get wrong setup | Check base class mappings and pipeline. |
| Fixing name/description without fixing broken DSL | Test still protects old behavior | Update actual request/response. |
| Names with timestamps/random UUIDs | Noisy diffs | Use names stable across runs. |
| Shared writable contract folder across jobs | Files overwritten or mixed | Isolate outputs by project/build. |

## 28. Exercise: Designing a Contract Suite for inventory-service

Suppose the provider has three endpoints:

~~~text
GET  /api/stocks/{sku}
POST /api/reservations
GET  /api/reservations/{reservationId}
~~~

`checkout-service` needs: stock lookup, missing SKU error, reservation creation, and insufficient stock error. `warehouse-ui` only needs: stock lookup with `warehouseId`.

### Task A — Naming

Suggested:

| Scenario | DSL Name |
| --- | --- |
| Stock exists | `getStockAvailable` |
| Stock does not exist | `getStockNotFound` |
| Create reservation succeeds | `createReservationWhenStockAvailable` |
| Insufficient stock | `rejectReservationWhenStockInsufficient` |
| UI views warehouse info | `getStockWithWarehouseForUi` |

### Task B — Writing Description

Example for `rejectReservationWhenStockInsufficient`:

~~~text
When checkout requests a quantity greater than available stock,
inventory returns 409 with code INSUFFICIENT_STOCK
so checkout does not confirm the reservation.
~~~

### Task C — Proposing Groups

~~~text
contracts/
  checkout-service/
    stock/
      get_stock_available.groovy
      get_stock_not_found.groovy
    reservation/
      create_reservation.groovy
      reject_insufficient_stock.groovy
  warehouse-ui/
    stock/
      get_stock_with_warehouse.groovy
~~~

### Task D — Identifying Three Types of Confusion

1. The `checkout-service` folder is an SCC source group; it does not establish a Pact consumer identity.
2. `name "getStockNotFound"` does not replace `status NOT_FOUND()` in the DSL.
3. `label` or JUnit tags do not replace provider name, test base class, or Broker selectors.

### Self-Check Questions

1. Can `name` replace request/response DSL?
2. Should `description` talk about repository implementation or HTTP behavior?
3. Is there a universal `group` field for every SCC HTTP contract?
4. Why should `warehouse-ui` and `checkout-service` not share the same participant name?
5. Besides code review, what else can moving contract folders affect?
6. Do provider state in Pact and `description` in SCC serve the same function?

**Answers:** (1) No. (2) HTTP behavior and consumer needs. (3) Do not assume so; grouping is commonly done via folders and build config. (4) The two applications have different versions and deployment lifecycles. (5) Generated packages, base class mappings, file discovery, stub pipeline. (6) No; provider state sets up verification preconditions, whereas description is explanatory prose.

## 29. Checklist Before Accepting a New HTTP Contract

- [ ] File placed in the right provider module and `contracts` directory.
- [ ] File name conveys the right behavior and aligns with `name` in the DSL.
- [ ] `name` is short, stable, and distinguishes scenarios.
- [ ] `description` states precondition, behavior, and what the consumer needs.
- [ ] `description` does not contradict request path, method, status, or body.
- [ ] Every success/error situation to protect has its own scenario.
- [ ] Contract does not depend on repository class names or internal implementation details.
- [ ] Grouping convention by feature/consumer is applied consistently.
- [ ] Folders are not treated as Pact participant identity.
- [ ] `label` is not used as a default HTTP group/test tag tool.
- [ ] If `baseClassMappings` exists, new paths/packages still map correctly.
- [ ] Fixtures for generated provider tests are isolated and reproducible.
- [ ] Stub artifact belongs to the right provider project/version.
- [ ] If using Pact, consumer/provider names match real applications and description distinguishes interactions.
- [ ] Version/branch metadata belongs to the right build when publishing.
- [ ] Final CI does not omit any contract group that requires verification.
- [ ] Name/group changes are not confused with HTTP compatibility changes.

## 30. Summary

**Names help identify, descriptions help explain purpose, and groups help manage many contracts.** These three layers matter when Java/Spring projects grow from a few HTTP contracts to many features, consumers, and provider versions.

In Spring Cloud Contract:

~~~text
Contract.make
  name        -> scenario name
  description -> behavior/business meaning
  request     -> what the consumer sends
  response    -> what the provider commits to

contracts/<group>/<file>.groovy
  -> organizes sources, reviews, and can support build mappings
~~~

In Pact:

~~~text
@Pact consumer/provider -> application identity
uponReceiving           -> interaction description
given                   -> provider state
consumer version        -> version used to publish pact
provider version        -> version attached to verification result
~~~

Three principles to remember:

1. **Do not substitute names for behavior.** Request/response DSL and matching rules actually define the contract.
2. **Group intentionally without distorting identity.** Folders, test tags, labels, and Pact participant names are distinct mechanisms.
3. **Maintain traceability.** A contract change should be traceable from scenario and description, through source file, to generated test/stub or Pact verification and build version.

When names, descriptions, and groups are designed consistently, teams can review HTTP contracts faster, pinpoint provider verification failures more accurately, and preserve clear boundaries of responsibility among consumer, provider, contract source, and CI/CD.
