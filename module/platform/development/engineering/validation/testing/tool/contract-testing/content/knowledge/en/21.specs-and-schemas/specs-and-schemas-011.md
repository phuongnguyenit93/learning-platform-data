# Distinguishing Schema Compatibility from Actual Integration Compatibility

## 1. A Valid Schema Does Not Prove Two Applications Can Integrate

In a Java/Spring system, a provider may publish a valid OpenAPI or JSON Schema, a consumer may generate DTOs from the specification, and every structural check may pass green. Yet when the two applications run together, requests can still be rejected, data can be misinterpreted, or business flows can fail.

The reason is that **schema compatibility** and **integration compatibility** answer two different questions:

- Schema compatibility examines whether the data structure and rules of one version can be read/written by another version: fields, data types, required/optional flags, enums, formats, bounds, and nested structures.
- Integration compatibility examines whether two specific applications can communicate and complete agreed behavior: HTTP methods/paths, headers, authentication, statuses, actual bodies, call timing, data state, error handling, and business meaning.

A schema may allow an optional field addition, yet the new provider may still return `401` due to an authentication change. A response may match the schema, yet `available` may always be `false` because of faulty inventory calculation. Conversely, two applications may integrate smoothly using a sample response even while the documented schema has grown stale and no longer reflects real responses.

In this **contract testing in Java/Spring** module, we use two applications:

- `checkout-consumer`: calls an API to fetch product details for order processing.
- `product-provider`: provides the product API and publishes schemas/specifications for consumers.

This lesson belongs to the **Specs and Schemas** chapter. Its goal is to understand the limits of OpenAPI/JSON Schema, determine compatibility directions, combine schema validation with Pact/Spring Cloud Contract, and verify integration on real applications before deployment.

After this lesson, you will be able to:

1. Distinguish JSON structural validation from interaction checks and end-to-end behavior.
2. Evaluate a schema change from both the writer (provider) and reader (consumer) sides.
3. Identify changes prone to cause failures even when schema validators pass.
4. Design test suites combining schema validation, contract testing, and integration testing.
5. Feed compatibility evidence into CI/CD and make deployment decisions based on exact application versions.

## 2. What Does Schema Compatibility Check?

A schema describes the shape of data a component accepts or emits. Example condensed JSON Schema for a product response:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" },
    "available": { "type": "boolean" },
    "unitPrice": { "type": "number" }
  },
  "required": ["id", "name", "available"]
}
```

Under this schema, the object must contain `id`, `name`, and `available`; `unitPrice` is allowed to be absent. The schema also specifies the data type of each field. A validator can check whether a JSON document satisfies these constraints.

OpenAPI often combines schemas with descriptions of operations, paths, parameters, request bodies, response statuses, and security schemes. Thus OpenAPI covers more than a standalone JSON Schema, yet an OpenAPI file remains a **declarative model**. It does not by itself prove that the running server implements that model.

### What Questions Does Schema Validation Answer?

- Is the JSON an object/array/string/number/boolean as required?
- Are required fields present?
- Do values fall within `minimum`, `maximum`, `minLength`, `maxLength` bounds?
- Do enums contain permitted values?
- Are nested structures accurate?
- Do strings satisfy declared patterns/formats?
- Are extra fields allowed or forbidden?

### What Questions Does Schema Validation Not Answer Automatically?

- Did the consumer invoke the right URL, method, headers, and authentication?
- Does the provider actually return the right status code under real data conditions?
- Does `available` carry the inventory meaning the consumer expects?
- Can the consumer deserialize using the application's Jackson configuration?
- Do the database, cache, and dependent services produce consistent responses?
- Are two specific application versions compatible in the target deployment environment?

Therefore, schemas are a necessary validation layer, not complete proof of integration.

## 3. Compatibility Direction: Writer and Reader

When evaluating a schema change, first identify:

- **Writer/producer:** the component creating data, here `product-provider`.
- **Reader/consumer:** the component receiving and interpreting data, here `checkout-consumer`.

A change may be compatible in one direction yet incompatible in the reverse direction. For example, adding an optional field usually lets new readers read old data, yet old readers may reject new data if configured strictly against unknown fields.

| Schema change | Can old reader read new data? | Can new reader read old data? | Notes |
|---|---|---|---|
| Add optional field | Usually yes, if unknown fields allowed | Yes if new field is not required | Check unknown-field policy |
| Add required field | Possibly not if old writer omits it | No if old data lacks field | Usually high-risk change |
| Remove optional field | Old reader may fail if still needed | New reader reads old data if field no longer required | Depends on whether consumers still read field |
| Remove required field | Old reader may miss needed data | New reader can read if new schema drops `required` | Breaking for dependent readers |
| Change string to number | Usually no | Usually no | JSON type changes |
| Expand enum | May fail if old reader accepts only known values | Usually reads old values | Depends on enum deserializer and default handling |
| Narrow enum | New reader may reject values old writer still sends | Not guaranteed | Can break existing data |
| Narrow range | Old data may fall outside new bounds | Old reader may accept new data | Must check real data |
| Change timestamp format | Old parser may fail or misread timezone | New reader may not parse old timestamps | Same string type, different semantics |

Observations in the table are guiding principles, not automatic conclusions for every schema language. Consider reader configuration, DTO generation, real data, and rollout order.

### Example: Adding an Optional Field

The provider wants to add `unitPrice`:

```json
{
  "id": "sku-42",
  "name": "Keyboard",
  "available": true,
  "unitPrice": 49.90
}
```

If the new schema omits `unitPrice` from `required`, old data lacking the field remains valid. New readers must handle the field being absent; old readers must ignore unknown fields or apply an appropriate policy. With Jackson, an older DTO can read the expanded payload when the mapper permits unknown properties; if `FAIL_ON_UNKNOWN_PROPERTIES` is enabled, adding the field can break deserialization.

Thus, saying "adding an optional field is backward-compatible" holds true only when relevant readers accept the new field and the provider alters no other behavior.

### Example: Adding a Required Field

If the new schema requires `currency`:

```json
{
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" },
    "currency": { "type": "string" }
  },
  "required": ["id", "name", "currency"]
}
```

Old providers or old records containing only `id` and `name` are no longer valid under the new schema. If a new consumer deploys ahead of the new provider, it may encounter data lacking `currency`. If a new provider requires consumers to send `currency` in requests, older consumers may be rejected.

A `required` change needs a migration plan: add compatible read/write support first, update dependent parties, confirm legacy data is handled, and only then tighten constraints.

## 4. Why Can Schema-Compatible Changes Still Break Integration?

Many communication layers sit outside JSON structure. Typical scenarios follow.

### 4.1. HTTP Operation or Routing Changes

The response schema stays unchanged, yet the provider changes `GET /products/{id}` to `POST /products/search`. The JSON body may match identically, yet consumers still call `GET` on the old path and receive `404`.

OpenAPI can describe paths and methods if updated accurately. A validator checking only JSON responses will not catch mismatched request routing.

### 4.2. Authentication and Authorization Changes

The provider preserves the schema yet requires a new `products:read` scope or changes the token audience. The consumer sends a valid request/body yet gets `401`/`403`. Schemas do not verify tokens, scopes, TLS, or access permissions.

### 4.3. HTTP Status and Error Semantics Changes

A provider may return structurally valid JSON using status `200` for an error case, or return `204` when the consumer expects a body. A success-body schema is insufficient to verify statuses and consumer error handling.

### 4.4. Business Meaning Changes While Type Stays Valid

The `available` field stays a boolean, yet the provider changes its calculation from "in stock for sale" to "at least one warehouse record exists". The JSON still satisfies the schema, yet consumers may allow orders on items blocked from sale.

Schemas check data types, not complete business semantics. Document rules in contract/acceptance tests and test real logic.

### 4.5. Time, Currency, and Units of Measure

`unitPrice` stays a number while the provider switches units from USD to cents. Or `updatedAt` stays a string while switching from UTC timestamps to local time without an offset. Schemas remain valid while consumers display wrong prices or miscalculate timestamps.

To reduce ambiguity, contracts should specify units, currency codes, formats, and timezones; tests should use boundary/representative values to prove interpretation.

### 4.6. Null, Absent, and Default Fields

JSON `"unitPrice": null` differs from omitting the `unitPrice` key. Schemas may permit `null` while Java DTOs use primitives or mapping logic unable to handle it. Conversely, an absent optional field may default to `0`, leading consumers to misinterpret free pricing.

For DTOs, distinguish:

- Required fields always carrying a value.
- Optional fields allowed to be absent.
- Fields present with value `null`.
- Fields receiving a default when omitted.

### 4.7. Ordering, Timing, and Consistency

Schemas do not guarantee responses reflect immediate write updates. A provider can return a valid structure carrying stale cached data, or two consecutive requests may observe inconsistent state. These are integration/runtime concerns requiring real flow tests and consistency rules.

## 5. What Roles Do OpenAPI, JSON Schema, Pact, and Spring Cloud Contract Play?

These tools complement one another; do not treat them as different names for the same check.

| Tool/approach | Focus | Evidence produced | Main limitation |
|---|---|---|---|
| JSON Schema validation | JSON data structure and constraints | Document conforms/fails schema | Does not test HTTP interactions or business behavior |
| OpenAPI | API description: operations, parameters, requests/responses, security, schemas | API spec usable for clients/docs/validators | Spec can drift from implementation |
| Pact | Consumer-driven interactions actually needed | Consumer Pact and provider verification results | Tests only described interactions |
| Spring Cloud Contract | Producer-managed contracts generating provider tests and stubs | Generated provider tests, stub mappings/artifacts | Does not guarantee all real consumers are checked |
| Integration test | Components running together in test config | Evidence communication flow executes | Scope can be large, slow, and environment-dependent |
| End-to-end test | Business flows spanning multiple systems | Evidence of an actual journey | High cost, hard to pinpoint failures, cannot cover all combinations |

### A Sound Combined Workflow

1. Use OpenAPI/JSON Schema to publish API structures and constraints.
2. Validate sample requests/responses or test data against schemas to catch type/field errors.
3. Use Pact or Spring Cloud Contract to describe interactions needing protection between consumer and provider.
4. Run provider verification against real controllers/HTTP converters, and consumer tests against real clients/DTOs.
5. Run integration/end-to-end tests for business rules and configuration not expressed by schemas/contracts.
6. Before deployment, verify application versions and compatibility evidence in Pact Broker or an equivalent release gate.

Schema validation catches bugs early and fast. Contract testing proves applications agree on interactions. Integration testing confirms components work together. No single layer fully replaces the others.

## 6. Example Schema Checking in a Spring Application

Suppose the provider publishes a JSON Schema for the `Product` response. A unit test can load the schema and validate sample JSON using a validator compatible with the active draft. Java pseudocode:

```java
class ProductSchemaTest {
    @Test
    void responseMatchesPublishedSchema() {
        String responseJson = """
            {
              "id": "sku-42",
              "name": "Mechanical Keyboard",
              "available": true,
              "unitPrice": 49.90
            }
            """;

        // Load the versioned JSON Schema.
        // Parse responseJson and validate against that schema.
        // Fail assertion if required fields are missing or types mismatch.
    }
}
```

This is pseudocode illustrating where validation sits; loading schemas, selecting the JSON Schema draft, and validator APIs depend on the library used. Pin validator and draft versions so the same document is never interpreted differently locally vs. in CI.

### Testing Deserialization with Spring's `ObjectMapper`

A valid schema does not prove real DTOs can read the JSON. The consumer can add a test using the Spring context's mapper:

```java
@SpringBootTest
class ProductMappingTest {
    @Autowired
    ObjectMapper objectMapper;

    @Test
    void mapsProductResponseToDto() throws Exception {
        String json = """
            {
              "id": "sku-42",
              "name": "Keyboard",
              "available": true,
              "unitPrice": 49.90
            }
            """;

        ProductDto dto = objectMapper.readValue(json, ProductDto.class);

        assertEquals("sku-42", dto.id());
        assertEquals("Keyboard", dto.name());
        assertTrue(dto.available());
    }
}
```

This test checks Jackson mapping within the application context, yet still does not call the provider over HTTP. When the client configures interceptors, base URLs, timeouts, or error handling, test through the consumer's actual gateway/HTTP client.

## 7. How Does Pact Test Integration Contracts?

Pact describes interactions a consumer genuinely needs. For example, the consumer needs to `GET` a product and read three fields:

```java
@Pact(consumer = "checkout-consumer")
RequestResponsePact productAvailable(PactDslWithProvider pact) {
    return pact
            .given("product sku-42 exists and is available")
            .uponReceiving("a request for product sku-42")
            .path("/products/sku-42")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                    .stringValue("id", "sku-42")
                    .stringType("name")
                    .booleanType("available"))
            .toPact();
}
```

Consumer tests must invoke the production HTTP client against the Pact mock server and verify DTOs. Once the Pact is published to the Broker, the provider fetches this interaction and verifies it against the running Spring application.

Pact adds key information beyond schemas:

- Request method, path, query, and headers.
- Response HTTP status and headers.
- Request/response bodies via matchers.
- Provider states describing required data setup.
- Relationships between consumer/provider participants and application versions.

Yet Pact also has limits: if a consumer omits an error case, Pact does not automatically detect the provider breaking that error case. If matchers are too loose, discrepancies slip through. If provider states use unisolated data, results flake. Contracts must represent real needs accurately.

## 8. Spring Cloud Contract: Schemas and Interactions in Producer-Driven Workflows

Spring Cloud Contract lets providers store contract DSLs alongside their repository, generating provider tests and consumer stubs. Contracts can describe concrete requests/responses and matchers. Example:

```groovy
Contract.make {
    description "Return product details"
    request {
        method GET()
        urlPath("/products/sku-42")
        headers {
            accept(applicationJson())
        }
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            id: "sku-42",
            name: "Keyboard",
            available: true
        ])
    }
}
```

From the contract, the plugin generates tests running against the provider and stub mappings for consumers. Provider tests verify real responses; consumer stub tests check how the client handles simulated responses. When OpenAPI/JSON Schema serves as primary API documentation, teams can pair them with contract DSLs, provided rules keep the two sources from drifting apart.

For example, OpenAPI permits `unitPrice` while the SCC contract does not yet list it; new consumers may generate client DTOs containing `unitPrice`, yet provider tests never verify the implementation actually returns it. Conversely, an SCC contract has response field `shippingClass` omitted from OpenAPI; API docs and generated clients may lack a field consumers need. When maintaining two forms of specification, review them in sync or specify which document is the source of truth for each purpose.

## 9. Matrix for Evaluating a Schema Change

Suppose the provider wants to modify the `Product` response:

| Change | Schema validation | Contract test | Integration test focus |
|---|---|---|---|
| Add optional `description` | Verify new schema allows field without requiring it | Confirm old consumers still read response; new consumers require only if used | Jackson unknown-field policy, client mapping |
| Add required `currency` | Old data missing field fails new schema | New consumer Pact/SCC requires `currency`; provider must comply | Rollout order, legacy data, defaults |
| Change `available` boolean to string | Fails if schema still requires boolean | Provider verification catches type mismatch if contract constrains type | Jackson coercion, business logic |
| Change meaning of `available` while keeping boolean | Still PASSES schema | May PASS if contract checks only type | Business tests, boundary fixtures, acceptance |
| Change `GET` to `POST` | Body schema may remain valid | Interaction method/path catches discrepancy | Routing, auth, caching, idempotency |
| Add security scope | Schema unchanged | Must describe/check request headers if contract covers them | Security integration tests, token claims |
| Change timezone of timestamp string | String schema may PASS | Format matchers may catch some differences | Timezone parsing and actual timestamp value |
| Change `404` to `200` with error body | Body schema may validate | Status/interaction contract catches if modeled | Consumer error handling and retry policy |

This matrix raises questions for each test layer. Not every change demands an entire new end-to-end test; select test layers matching risk and ensure combined evidence suffices for decisions.

## 10. Data and Boundary Examples: Where Schemas and Integration Commonly Diverge

A schema can require `unitPrice` to be a number `>= 0`. Yet integration can still fail if the provider returns:

- `-0.01` due to a currency conversion bug.
- A price exceeding business limits that consumers cannot display.
- Precision exceeding what consumers round accurately.
- A price in another currency while `currency` is omitted.
- A stale cached price after the product updated.

Schemas can specify `minimum`, `maximum`, and `number` types, yet cannot always capture full currency rules, precision, or freshness.

For dates and times, a schema may declare `format: date-time`. That does not ensure consumers share the same timezone, precision, or semantic meaning of the timestamp. Use UTC examples with explicit offsets, test parsing into `Instant`, and verify actual values.

For enums, adding `BACKORDER` may validate under the new schema yet break older Java consumers with strict enum deserialization. Fallback/unknown enum handling can be used when appropriate, yet it must be an intentional decision rather than forcing Jackson to swallow errors just to turn tests green.

## 11. Designing a Multi-Layered Verification Pipeline

A provider pipeline can:

1. Validate OpenAPI/JSON Schemas and check request/response samples.
2. Build the Spring application and run unit/component tests.
3. Generate and run Spring Cloud Contract generated tests or Pact provider verification.
4. Publish verification results and versioned artifacts/contracts.
5. Check compatibility with active consumer versions.
6. Before deployment, run gates by version/environment and deploy only the verified artifact.

A consumer pipeline can:

1. Validate payloads/schemas if the consumer is responsible for checking received data.
2. Run DTO/Jackson mapping tests.
3. Run Pact consumer tests with the real HTTP client or Spring Cloud Contract stubs.
4. Publish Pacts or consume reviewed versioned stub artifacts.
5. Verify compatibility before deploying the new consumer.

```mermaid
flowchart TD
    A[OpenAPI / JSON Schema] --> B[Schema validation]
    B --> C[Spring build and component tests]
    C --> D[Contract tests: Pact or Spring Cloud Contract]
    D --> E[Provider verification / consumer stub tests]
    E --> F[Publish versioned evidence]
    F --> G[Compatibility check for target environment]
    G --> H{Evidence sufficient?}
    H -->|Yes| I[Deploy exact tested artifact]
    H -->|No| J[Block and investigate missing or failed evidence]
```

Never make a passing schema validation the sole gate for release. Nor should you drop schema validation simply because Pact exists: schemas help with general data checking, client generation, and documentation, while Pact protects interactions specific consumers rely on.

## 12. Integration and Deployment: Why Real Environments Can Still Fail

Even when both schema and contract tests pass green, environment differences can cause failures:

- Base URLs or DNS differ between staging and production.
- Tokens/secrets lack scopes or expire.
- TLS certificates, proxies, gateways, or firewalls change.
- Database migrations have not run or legacy data violates new constraints.
- Feature flags are enabled in production yet disabled in tests.
- Caches were not invalidated after deployment.
- Consumer and provider roll out in incompatible order.
- An older version still receives traffic during rolling deployments.

Contract testing does not verify all of these operational conditions. Before deployment, combine compatibility gates with environment configuration checks, smoke tests, and post-deploy monitoring. If a new consumer requires a new field, the provider must support that field in the target environment before the consumer shifts traffic.

### Expand–Migrate–Contract

When a schema change carries breaking potential, roll out in phases:

1. **Expand:** provider adds new fields/operations while preserving legacy behavior; old consumers keep working.
2. **Migrate:** consumers update to read/write the new approach; Pact/SCC and integration tests verify both sides.
3. **Observe:** monitor traffic/versions still using legacy fields, confirming consumers switched over.
4. **Contract:** remove legacy fields/operations only once no supported consumer depends on them and release gates confirm compatibility.

Never use a "seemingly compatible" schema change to skip checking active consumer versions. A strict older reader can fail when a provider adds a field; an old mobile app can remain active long after backend teams ship newer versions.

## 13. Common Errors and How to Diagnose Them

| Symptom | How might the schema look? | What to check next |
|---|---|---|
| Valid JSON yet consumer receives `null` | Schema may PASS | Jackson naming strategy, `@JsonProperty`, DTO mapping |
| Consumer gets `401`/`403` | Body schema unrelated | Tokens, scopes, security filters, gateway |
| Provider returns `200` yet consumer errors | Body may be valid | HTTP status semantics, error contract, retry logic |
| Price has valid `number` type yet displays wrongly | Schema PASSES | Currency/units, precision, rounding, stale cache |
| Pact provider verification FAILS despite schema PASS | Schema checks body shape only | Method/path/headers/status/provider state and matchers |
| Stub test PASSES yet real API FAILS | Stub reflects contract, not real implementation | Generated provider tests or provider verification |
| Provider tests PASS yet production fails | Test environment differs from production | Environment config, secrets, data migrations, routing |
| New enum breaks old clients | New schema may be valid | Jackson enum handling and supported consumer versions |

When incidents occur, collect actual requests/responses (with sensitive details redacted), consumer/provider versions, schema versions, and Pacts/contracts used. Identify the first failing layer: structure, HTTP interaction, mapping, business logic, or environment. Never loosen schemas or matchers mechanically just to turn pipelines green.

## 14. Practice Exercise with the Product API

On `product-provider` and `checkout-consumer`, perform:

1. Write a JSON Schema for the `Product` response containing `id`, `name`, `available`; specify which fields are `required`.
2. Validate two sample JSON payloads: one valid and one with wrong type for `available`.
3. Add optional field `unitPrice` to the schema; check whether old responses omitting this field remain valid.
4. Update the consumer DTO with `BigDecimal unitPrice` and test deserialization using the Spring context's `ObjectMapper`.
5. Write a Pact interaction requiring the consumer to receive `unitPrice`; run the consumer test with the real HTTP client.
6. Run provider verification against the Spring HTTP endpoint and observe when the provider does not yet emit the new field.
7. Add the field on the provider, re-run verification, and inspect results.
8. Try changing the HTTP status to `204` or requiring a new scope in the test environment; explain why the response schema can remain valid while integration fails.
9. Wire schema validation, contract verification, and compatibility gates into CI in the proper order.

### Result Table to Record

| Change | Schema validation | Consumer test | Provider verification | Integration/compatibility conclusion |
|---|---|---|---|---|
| Add optional `unitPrice` | Record PASS/FAIL | Record PASS/FAIL | Record PASS/FAIL | Is the field truly supported? |
| Change `available` boolean to string | Record PASS/FAIL per schema | Record PASS/FAIL | Record PASS/FAIL | Does consumer deserialize properly? |
| Change `GET` to `POST` | Body schema may still PASS | Record result | Record result | Is the request interaction still compatible? |
| Missing scope `products:read` | Schema may PASS | May PASS with mock | Depends on verification setup | Does auth integration work in target env? |

Never fill in PASS just because the schema validator ran cleanly. Each column must reflect the executed check and exact application versions.

## 15. Completion Criteria

You have mastered this topic when you can explain:

- Schema compatibility concerns reading/writing data structures per declared rules, whereas integration compatibility encompasses HTTP, security, mapping, state, semantics, and runtime.
- Schema changes must be evaluated by writer/reader direction and still-active versions; adding an optional field is not automatically safe under every Jackson configuration.
- OpenAPI/JSON Schema, Pact, Spring Cloud Contract, and integration tests produce distinct kinds of evidence.
- A green schema validation does not prove the real provider satisfies the interaction; a green contract test also does not cover all configurations, business rules, or environments.
- Releases must combine structural evidence, interaction evidence, version compatibility, and target environment readiness.

**Key takeaway:** schemas describe what shape data has; contracts describe how applications must communicate; integration tests verify components actually collaborate. Combining these layers appropriately helps Java/Spring teams evolve APIs under control, catch breaking changes early, and deploy without equating a valid document with a successfully integrated system.
