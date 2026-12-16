# Choosing Groovy DSL, YAML, or Java DSL Based on Tooling Support

## Learning Objectives

When building contract testing for Java/Spring services, choosing Groovy DSL, YAML, or Java DSL is not merely choosing an easy-to-write syntax. Each format is tied to **a specific toolchain**: which tool reads the source, generates tests, creates stubs, publishes artifacts, and verifies the provider. A syntactically valid YAML document is not necessarily a valid Spring Cloud Contract; a Java class creating a Pact is not automatically a Spring Cloud Contract Java DSL.

This lesson belongs to the **HTTP Contract DSL** chapter in the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module, focusing on Pact, Pact Broker, Spring Cloud Contract, Java/Spring, and CI/CD. Learning objectives after this lesson:

- Distinguish **authoring DSL**, **contract artifact**, and **execution tooling**.
- Choose Groovy DSL or YAML DSL when using Spring Cloud Contract.
- Recognize that Pact JVM Java DSL and Java DSLs of other tools are not identical.
- Author an equivalent HTTP interaction in Groovy, YAML, and Pact JVM Java.
- Choose exact matchers, type matchers, regex, or optional behavior according to consumer needs.
- Understand how Spring Cloud Contract generated tests/stubs differ from Pact JSON/Broker verification.
- Evaluate tooling support by version, Maven/Gradle plugin, and artifact management approach.
- Design CI so that there are no false greens caused by plugins skipping contracts or tests not running.

## 1. Do Not Choose the File Extension Before Choosing the Workflow

Suppose Checkout is the consumer and Pricing is the Spring Boot provider. Checkout calls:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

Pricing returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND",
  "available": true
}
~~~

What Checkout may depend on are the path, method, status, content type, and three/four JSON fields. There are at least two common workflows:

**Consumer-driven Pact:** Checkout writes a consumer Pact test using the Pact JVM API, runs the real client against the Pact mock server, generates Pact JSON, and publishes it to the Pact Broker; Pricing runs provider verification against the corresponding Pact.

**Spring Cloud Contract:** The team stores contract sources in a format supported by Spring Cloud Contract, uses the plugin to generate provider-side tests and stub artifacts; the consumer uses the stub according to the project's workflow.

Therefore, the right first question is: **Who owns the expectations, which tool consumes the contract, and what is the final output?**

## 2. Three Distinct Layers: Authoring, Artifact, Execution

| Layer | Meaning | Example |
| --- | --- | --- |
| Authoring | What does the developer write expectations in? | Groovy DSL, SCC YAML DSL, Pact JVM Java DSL |
| Artifact | What does the tool generate/store the contract as? | Pact Specification JSON, SCC source file, versioned stub JAR |
| Execution | What checks the contract? | Pact consumer mock server, Pact provider verification, SCC-generated tests |

~~~mermaid
flowchart TD
    A["Choose workflow"] --> B{"Toolchain?"}
    B -- "Pact JVM + Broker" --> C["Java consumer Pact tests"]
    C --> D["Generated Pact JSON"]
    D --> E["Pact Broker"]
    E --> F["Provider verification"]
    B -- "Spring Cloud Contract" --> G["Groovy DSL / YAML DSL"]
    G --> H["SCC generator/plugin"]
    H --> I["Generated provider tests"]
    H --> J["Versioned stubs"]
    I --> K["Verify provider implementation"]
    J --> L["Consumer adapter tests"]
~~~

A few important distinctions:

1. **Pact JSON** is an artifact conforming to the Pact Specification, not a Spring Cloud Contract YAML contract.
2. **Spring Cloud Contract Groovy/YAML source** is input to the contract generator, not automatically Pact JSON.
3. **Stubs** used for consumer tests do not replace evidence that the provider implementation has been verified.
4. **Pact Broker** stores relationships, versions, and verification results; stub repositories/Maven repositories manage artifacts under a different workflow.
5. Both consumer-driven and provider-owned approaches require clarifying sample data, matching rules, and compatibility policies.

## 3. DSL Selection Matrix by Tooling

| Criterion | Spring Cloud Contract Groovy DSL | Spring Cloud Contract YAML DSL | Pact JVM Java DSL |
| --- | --- | --- | --- |
| Primary toolchain | Spring Cloud Contract | Spring Cloud Contract | Pact JVM |
| Authoring | Groovy closures/method DSL | Declarative YAML | Java builders and annotations |
| Typical source location | Contract sources | Contract sources | Consumer JUnit test |
| Generated artifact | Provider tests, stub artifact | Provider tests, stub artifact | Pact JSON |
| Provider check | Generated tests | Generated tests | Pact verifier with Pact JSON |
| Common registry | Maven/stub artifacts | Maven/stub artifacts | Pact Broker |
| Strengths | Expressive matchers/values | Easy to read/review when syntax is supported | Tied directly to real consumer code |
| Risks | DSL version dependence and overly complex helpers | Wrong schema/indentation/matchers | Confusing Java source with contract artifact |

**Spring Cloud Contract Java DSL** is a separate case and must be verified specifically against the concrete version/framework. You should not see the word Java and assume Pact JVM APIs will be recognized by the Spring Cloud Contract plugin.

### 3.1. A Practical Selection Rule

- Already chose **Pact Broker and consumer-driven workflow**: prefer Pact JVM Java DSL in Java consumer tests.
- Already chose **Spring Cloud Contract generating tests/stubs**: choose Groovy DSL or YAML DSL supported by the current plugin.
- Want to use **Java DSL** for a toolchain: verify the exact library, builder API, source location, version, and artifact producer.
- Need to share contracts with non-JVM teams: YAML can be easier to review, but the tool must support all required semantics.

## 4. Writing an HTTP Contract with Spring Cloud Contract Groovy DSL

For example, Pricing returns the price of a SKU. The Groovy contract source can be described as:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description("Return current price for a valid SKU")

    request {
        method GET()
        urlPath("/api/v1/prices/sku-42")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            priceMinor: 199000,
            currency: "VND",
            available: true
        )
    }
}
~~~

This is an illustrative example; check the syntax/DSL APIs for the Spring Cloud Contract version chosen by the project. Concepts:

- **request**: method, path, headers, and request body if present.
- **response**: status, headers, and body.
- **description**: interaction intent for review.
- The plugin uses the contract source to generate generated tests and stubs.

### 4.1. Matchers with Groovy DSL

If Checkout only cares that the price is a number instead of always being exactly 199000, a body matcher can be added:

~~~groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }
    body(
        sku: "sku-42",
        priceMinor: 199000,
        currency: "VND"
    )
    bodyMatchers {
        jsonPath('$.priceMinor', byType())
    }
}
~~~

In the example above, the **body example** is a specific number, while the **matching rule** allows type-compatible values. Do not assume a type matcher automatically checks that the value is positive or calculates the real price. Those rules require business/integration tests or specific expectations.

### 4.2. When Should You Use Groovy DSL?

Groovy is advantageous when:

- The provider is using Spring Cloud Contract and the team is familiar with the DSL.
- The contract has matchers/generators or consumer-producer values conveniently supported by the DSL.
- Generated provider tests and stubs are already integrated with Maven/Gradle.
- Reviewers understand how to read the DSL and there is a process for reviewing contract changes.

Limitation: Groovy allows code and helpers, but a contract should not become a second implementation logic. A readable, stable contract describing behavior is easier to review than a closure performing many hidden operations.

## 5. Writing the Same Interaction with Spring Cloud Contract YAML DSL

Corresponding YAML contract example:

~~~yaml
description: Return current price for a valid SKU
request:
  method: GET
  url: /api/v1/prices/sku-42
  headers:
    Accept: application/json
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    sku: sku-42
    priceMinor: 199000
    currency: VND
    available: true
~~~

YAML has the advantage that request/response are presented as data. However, **parseable YAML** does not prove the contract compiler understands it: the right keys, nesting, matcher types, and source discovery are what matter.

### 5.1. Matchers in YAML

Some versions of Spring Cloud Contract YAML DSL allow body matchers like:

~~~yaml
response:
  status: 200
  body:
    sku: sku-42
    priceMinor: 199000
    currency: VND
  matchers:
    body:
      - path: $.priceMinor
        type: by_type
~~~

The structure above expresses the idea "match priceMinor by type", but the exact syntax and supported matcher types depend on the DSL/schema version. You cannot conclude that every Groovy matcher translates 1:1 to YAML.

### 5.2. Easily Confused YAML Data Types

~~~yaml
body:
  sku: "sku-42"
  priceMinor: 199000
  available: true
  description: null
~~~

Must distinguish:

- `priceMinor: 199000` is a number, whereas `priceMinor: "199000"` is a string.
- `available: true` is a boolean, whereas `available: "true"` is a string.
- `description: null` differs from omitting the `description` field altogether.
- Incorrect indentation can place `matchers` outside `response`.
- Strings with special characters or dates/times may need quoting to avoid misinterpretation.

When converting DSLs, compare **generated test/stub behavior**, not just two texts that look similar.

### 5.3. When Is YAML Appropriate?

- Spring Cloud Contract is already chosen and the plugin supports YAML DSL.
- HTTP contracts are relatively declarative: method, path, query, headers, status, body.
- The team wants multiple roles to review contracts without needing Groovy.
- CI ensures contracts are discovered, compiled, and produce tests/stubs.
- Important matchers are fully supported by the YAML schema version in use.

If a capability is needed that YAML does not provide, keep Groovy for that scenario or change the contract design. Do not invent keys assuming the generator will understand them.

## 6. Pact JVM Java DSL: Writing Expectations from the Consumer

In consumer-driven contract testing, Checkout writes a Pact Java test to generate an interaction. Example:

~~~java
@Pact(consumer = "checkout-web", provider = "pricing-service")
RequestResponsePact readsPrice(PactDslWithProvider builder) {
    return builder
        .given("sku-42 has a VND price")
        .uponReceiving("checkout requests a price")
        .path("/api/v1/prices/sku-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "sku-42")
            .numberType("priceMinor", 199000)
            .stringValue("currency", "VND")
            .booleanValue("available", true))
        .toPact();
}
~~~

This is an illustrative Pact JVM Java DSL snippet; imports, dependencies, JUnit runner/extension, and exact DSL overloads matching the project's version are required.

Actual flow:

1. Consumer test starts the Pact mock server.
2. Real Checkout HTTP client sends the request to the mock server.
3. Mock server matches the request against the expected interaction and returns the response.
4. Consumer test verifies response handling.
5. Pact JVM generates **Pact JSON**.
6. CI publishes Pact JSON to the Broker with an immutable consumer version.
7. Pricing uses Pact provider verification to check the real API and publishes the result.

**Do not hand-write Pact JSON files to replace consumer tests**, because doing so does not prove the consumer actually sends requests according to the contract.

### 6.1. Java DSL for Pact Is Not Java DSL for SCC

The name "Java DSL" does not sufficiently identify which tool you are using.

| Term | Meaning to confirm |
| --- | --- |
| Pact JVM Java DSL | Java API creating Pact interactions in consumer tests |
| Spring Cloud Contract Java DSL/API | Way of writing contracts in Java if supported by the chosen version/toolchain |
| Java HTTP client API | Just request-sending code, not necessarily a contract tool |
| Java test assertion | Application testing, does not automatically emit a contract artifact |

If a project uses Spring Cloud Contract but wants Java authoring, check:

- Does the version have an appropriate Java contract API/builder?
- By what mechanism does the plugin scan sources and compile contracts?
- Does it generate provider tests and stubs properly?
- Are body matchers, headers, and dynamic values sufficient?
- Can generated output be published by version?

Do not place a Java class annotated with `@Pact` inside the SCC contracts folder expecting the plugin to understand it and generate a stub JAR. Conversely, Pact Broker does not automatically understand SCC Groovy/YAML as a Pact Specification artifact.

## 7. Matching Rules Matter More Than Surface Syntax

A contract is only meaningful when the constraint level reflects what the consumer depends on.

| Need | Constraint level to consider | Note |
| --- | --- | --- |
| Specific SKU in scenario | Exact value | Changing ID could be an error |
| Price must be a number | Number/type matcher | Does not check price is always positive |
| Currency VND in scenario | Exact value | Type-only does not protect currency code |
| Dynamic correlation ID | Regex/format matcher | Do not lock to one sample ID |
| Timestamp with offset | Date-time/regex matcher | Do not exact-match against current clock |
| Order items array | Element structure + size | Do not inspect only one item |
| Optional field | Optional/null behavior | Omitted differs from null |
| HTTP status | Exact status | Correct body with wrong status still breaks client |

Example:

~~~json
{
  "quantity": 2,
  "unitPriceMinor": 199000,
  "lineTotalMinor": 398000
}
~~~

Using only type matchers on all three fields does not prove `lineTotalMinor = quantity × unitPriceMinor`. This relationship needs business logic tests or appropriate expectations.

When converting Groovy to YAML, preserve the exact matcher semantics. When migrating to Pact JVM, **rewrite the interaction using Pact DSL** instead of mechanically renaming keys.

### 7.1. Groovy Consumer/Producer Values Differ from Pact Participant Roles

Spring Cloud Contract allows distinguishing values/matchers by consumer and producer perspective within a contract. This serves generating provider-side tests and consumer stubs with appropriate behavior.

Pact has participants and consumer/provider relationships. The two uses of the words consumer/provider are related but operate at different layers. Do not assume SCC consumer/producer values automatically correspond to Pact Broker participants or Pact matching rules.

## 8. Choosing a DSL When Contracts Include Error and Boundary Cases

A serious HTTP contract does not have only status 200.

| Scenario | Request | Expected behavior |
| --- | --- | --- |
| SKU has price | GET /api/v1/prices/sku-42 | 200 + body |
| SKU does not exist | GET /api/v1/prices/sku-missing | 404 + error code |
| Malformed input | GET /api/v1/prices/invalid-id | 400 + validation error |
| Missing authentication | GET without credentials | 401 or per policy |
| Insufficient permissions | GET with unauthorized credentials | 403 |
| Downstream unavailable | GET when Pricing dependency fails | 5xx/fallback per policy |

The chosen format must be able to express the status, headers, body, matchers, and request variations that the consumer needs.

Error response example:

~~~json
{
  "code": "PRICE_NOT_FOUND",
  "message": "Price is unavailable",
  "requestId": "req-test-42"
}
~~~

If the consumer branches on `code`, that field needs an appropriate expectation. If `requestId` is dynamically generated, an exact matcher on one sample ID can make the test too brittle.

Do not use production credentials in contract examples. Artifacts may be published to a Broker or repository and stored long-term.

## 9. Generated Artifacts and Source of Truth

With Spring Cloud Contract:

~~~text
pricing-service/
  src/test/resources/contracts/
    prices/
      price-found.groovy
      price-not-found.yml
  pom.xml
  src/test/java/...
  target/
    generated-test-sources/...
    stubs/...
~~~

Actual locations, file extensions, and outputs depend on plugin configuration. Do not assume every plugin version automatically supports mixing Groovy/YAML in the same project.

With Pact JVM:

~~~text
checkout-client/
  src/test/java/
    .../PricingConsumerPactTest.java
  target/pacts/
    checkout-web-pricing-service.json
~~~

`target/pacts` is a common output path and can be reconfigured.

**Source of truth** must be clear:

- SCC: Groovy/YAML contract sources are reviewed; generated tests/stubs are build outputs.
- Pact: Java consumer test produces the interaction; Pact JSON is the generated artifact.
- Do not hand-edit generated files and skip the test step.
- Do not maintain two hand-written contract sets for the same boundary without a reason and synchronization process.

## 10. Verifying the Toolchain Truly Supports the DSL

Do not stop at "this tool supports YAML". Verify against the project version:

1. **Discovery:** in which directories and extensions does the plugin find source files?
2. **Parsing:** are Groovy/YAML/Java sources parsed properly?
3. **Matchers:** are optional fields, regex, arrays, date-time, and response bodies expressive enough?
4. **Generated tests:** are tests actually generated and executed against the implementation?
5. **Stubs:** are usable artifacts generated for consumer tests?
6. **Versioning:** are artifacts tagged with the right build/commit?
7. **Publication:** does Pact Broker or Maven/stub repository receive the artifact?
8. **Verification:** do failing tests fail CI?
9. **No-test detection:** if the plugin finds zero contracts, does CI fail when contracts are expected?
10. **Upgrade:** after upgrading the plugin version, did any semantics change?

A format documented for another version is not guaranteed to be supported in the current build. Identical DSL names do not guarantee identical matcher options.

## 11. CI/CD According to the Chosen Tooling

### 11.1. Pact JVM + Pact Broker Workflow

~~~text
Checkout CI
  | Run consumer Pact Java tests
  | Produce Pact JSON
  | Publish Pact after tests PASS
  v
Pact Broker
  | Select relevant Pact versions
  v
Pricing CI
  | Provider state setup
  | Verify Pricing implementation
  | Publish verification result
  v
Release gate
  | can-i-deploy for target environment
  | Deploy exact candidate
  | record-deployment after success
~~~

Notes:

- Consumer version and provider version should be immutable build/commit identifiers.
- Branch is stored as additional metadata, not as a replacement for version.
- Provider verification must fetch consumer Pact versions that are still deployed or supported according to policy.
- `can-i-deploy` PASS does not deploy by itself; `record-deployment` does not verify by itself.

### 11.2. Spring Cloud Contract Workflow

~~~text
SCC Groovy/YAML contract source
   |
   v
SCC generator/plugin
   |
   +--> Generated provider tests
   |         |
   |         v
   |      Run against real provider
   |
   +--> Generated stubs
             |
             v
      Publish versioned stub artifact
             |
             v
      Consumer tests with Stub Runner
~~~

If generated stubs pass but provider-generated tests have not run, evidence that the provider actually satisfies the contract is still missing.

### 11.3. Do Not Confuse Maven Deploy with Application Deployment

`mvn deploy` publishes Maven artifacts to a remote repository. It does not prove Pricing Spring Boot has been deployed to production.

Pact Broker `record-deployment` should only run after application rollout succeeds; it is not equivalent to publishing a stub JAR.

## 12. Converting Groovy ↔ YAML Without Drifting the Contract

If the team wants to switch authoring format from Groovy to YAML, build a comparison table:

| Item to preserve | Groovy example | YAML example | What must be equivalent |
| --- | --- | --- | --- |
| Method | GET | GET | Do not change method |
| Path | /api/v1/prices/sku-42 | Same path | Do not lose path segments |
| Request header | Accept JSON | Same header | Preserve negotiation |
| Response status | OK/200 | 200 | Exact status |
| Content type | application/json | application/json | JSON |
| sku | sku-42 | sku-42 | Exact if consumer requires it |
| priceMinor | Type matcher | Type matcher | Do not turn into exact |
| currency | VND | VND | Do not unintentionally loosen matcher |
| Generated test | Checks provider | Checks provider | Same behavior |
| Generated stub | Response example | Response example | Same behavior |

Do not just look at two sources having the same example values and declare them equivalent. If one side uses a type matcher and the other uses an exact matcher, verification results will differ.

A counterexample case:

~~~json
{
  "sku": "sku-42",
  "priceMinor": "199000",
  "currency": "VND"
}
~~~

If the contract requires `priceMinor` to be a number, a numeric string like the above must be rejected by the corresponding rule. If one DSL gives PASS while the other FAILS, the matcher portion has not been converted equivalently.

And if the provider omits `currency` that the consumer requires, generated tests/provider verification must catch it according to the chosen contract.

## 13. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Valid YAML generates no tests | Wrong SCC DSL schema, extension, or source path | Check plugin discovery |
| Groovy contract fails to compile | Wrong DSL method/import or version | Align plugin version |
| Java consumer Pact test passes but no file produced | Pact test did not execute interaction or wrong output config | Check Pact runner/output |
| Pact Broker does not show contract | Wrong publish path, credentials, or consumer version | Check artifact identity |
| Stub test passes but real provider fails | Only ran stub, skipped generated provider test | Add provider-side verification |
| YAML turns matcher into exact | DSL migration missed matcher mapping | Compare generated tests |
| Number parsed as string | Wrong YAML quoting | Check types and body |
| Optional field treated as required | DSL semantics not expressed properly | Define optional/null clearly |
| Negative scenarios omitted | Only wrote GET 200 | Add 404/400/auth per consumer needs |
| Build green because no contracts found | Plugin not bound or wrong source path | Monitor generated test count |
| Java DSL not recognized by toolchain | Confused Pact JVM with SCC Java API | Choose the right framework |
| Contract published but provider result missing | Skipped provider verification/publish | Check Broker Matrix |
| Team writes two conflicting DSLs | Unclear source of truth | Lock ownership and single artifact flow |
| Secret appears in contract | Copied production payload | Use synthetic fixtures |

## 14. DSL Decision Process for a Project

1. Draw the consumer–provider boundary and identify HTTP interactions to protect.
2. Decide between consumer-driven Pact or provider-owned Spring Cloud Contract.
3. Choose concrete tooling and versions supported in Maven/Gradle.
4. List required capabilities: headers, path/query, status, body, matchers, arrays, optional fields, and negative cases.
5. Define output artifacts: Pact JSON, generated tests, or stub JAR.
6. Author a minimal happy-path contract.
7. Add a not-found/error interaction to test DSL capabilities.
8. Confirm generated outputs and that the runner actually executes the interaction.
9. Lock paths, naming, reviewers, and ownership policy.
10. Create CI gates: tests before publication, provider verification, immutable versions.
11. Define a process for migrating DSLs or upgrading provider versions.
12. Record the decision in project guidelines so every team knows the source of truth.

Example decision for Pact:

~~~text
Boundary: checkout-web -> pricing-service
Workflow: Pact JVM + Pact Broker
Authoring: Java consumer Pact tests
Artifact: generated Pact JSON
Verification: Pricing provider Pact verifier
Versioning: immutable commit/build ID
Why: consumer owns the expectations it depends on
~~~

Example decision for Spring Cloud Contract:

~~~text
Boundary: Pricing HTTP API
Workflow: Spring Cloud Contract
Authoring: YAML DSL
Artifact: generated provider tests and versioned stub
Verification: generated tests against Pricing implementation
Why: declarative source, supported matcher set, cross-team review
~~~

## 15. Practice Exercises

You are assigned the service pair Checkout and Pricing, with public `GET /api/v1/prices/sku-42` and a response containing `sku`, `priceMinor`, `currency`, `available`.

### Part A — Toolchain Identification

1. Distinguish authoring source from generated contract artifact.
2. Choose Pact or SCC for the project, stating ownership clearly.
3. State three reasons SCC YAML cannot be published directly as Pact JSON.
4. List five matchers/statuses/headers that the consumer needs.
5. Identify where provider verification or generated tests run.

### Part B — Authoring Interactions

6. Write the contract in SCC Groovy DSL for the happy path.
7. Write the corresponding contract in SCC YAML DSL.
8. Write a Pact JVM Java interaction for the consumer.
9. Use a type matcher for `priceMinor` and exact value for `currency` where appropriate.
10. Write a 404 interaction for a non-existent SKU.
11. Add an array field or optional field and determine whether the DSL supports those semantics.
12. Compare generated tests/stubs, not just source text.

### Part C — CI/CD Integration

13. Describe how a Pact consumer test produces Pact JSON and publishes it to the Broker.
14. Describe how Spring Cloud Contract generates provider tests and the stub JAR.
15. Lock immutable versions for consumer/provider/stub.
16. Explain how to detect when CI finds no contracts or fails to run generated tests.
17. Test a wrong-type response for `priceMinor` and explain which matcher must fail.
18. Propose a process for migrating Groovy to YAML without drifting matching rules.

**Passing criteria:** choose the right DSL for the tooling, preserve HTTP and matcher semantics, distinguish Pact JVM Java DSL from SCC Groovy/YAML, and accurately describe the flow from source to test/verification and artifact publication.

## 16. Checklist Before Standardizing a DSL

- [ ] Consumer, provider, and contract boundary identified.
- [ ] Primary toolchain chosen, not just a file extension.
- [ ] Source DSL, generated artifact, and execution clearly distinguished.
- [ ] Pact JVM Java DSL not confused with SCC Java API.
- [ ] Framework/plugin versions pinned per project policy.
- [ ] DSL supports required path, headers, query, body, matchers, and error cases.
- [ ] Exact/type/regex matchers chosen according to consumer needs.
- [ ] Generated tests/stubs or Pact JSON produced from valid sources.
- [ ] Consumer test invokes the real client adapter.
- [ ] Provider verification runs the implementation at the contract boundary.
- [ ] CI detects when no contracts/tests are generated per policy.
- [ ] Publication happens only after relevant tests PASS.
- [ ] Artifacts have immutable versions and clear ownership.
- [ ] No real credentials or personal data in examples.
- [ ] If migrating Groovy ↔ YAML, matching rules and generated behavior are preserved.
- [ ] Release compatibility checked against deployed/supported consumer versions.

## Summary

**Choose Groovy DSL, YAML, or Java DSL based on toolchain, ownership, and contract generation/verification capabilities — not syntax preference.** With Spring Cloud Contract, Groovy and YAML are typically contract sources to generate provider tests/stubs, though exact features depend on plugin version. With Pact JVM, the Java DSL typically lives in consumer tests and generates Pact JSON for Pact Broker/provider verification. A Java DSL belonging to another framework must be evaluated as its own API; you cannot substitute Pact or SCC by changing a file extension. By keeping the three layers authoring–artifact–execution clear and integrating them properly in CI/CD, teams can evolve Java/Spring APIs more safely and detect breaking changes earlier.
