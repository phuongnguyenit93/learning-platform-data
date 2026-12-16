# Identifying the Communication Surface Consumer Code Actually Uses

A system may expose an API with dozens of endpoints and hundreds of data fields, yet a specific consumer typically depends on only a few interactions. When designing a **consumer-driven contract** (CDC), the first question is not "what is the provider returning?", but **"what does the consumer's code actually send, read, and rely on to make decisions?"**.

Within the scope of `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, this is the foundational step before writing Pact interactions, verifying a provider with Java/Spring, or creating contracts and stubs with Spring Cloud Contract. If the communication scope is identified incorrectly, tests can both miss integration-breaking changes and fail due to changes that do not affect the consumer.

This lesson belongs to the **Contract Design** chapter and walks through tracing from HTTP call sites, DTOs, and business logic to a verifiable list of requirements for contract testing. The focus is on *discovering and selecting the right consumer expectations*; examples with Pact, provider states, and CI/CD are used to connect design decisions with practical implementation.

## 1. What Is the "Actually Used Communication Surface"?

The actually used communication surface is the set of behaviors at the boundary between consumer and provider that the consumer depends on to operate correctly. For an HTTP API, it can be divided into four groups:

| Group | What to look for in consumer code | Example |
|---|---|---|
| Outgoing request | HTTP method, path, query, meaningful headers, request body | `GET /api/products/SKU-42`, `Accept: application/json` |
| Incoming data read | Fields, data types, nested structures, required values/formats | `price.amount` is a number; `price.currency` equals `VND` |
| Status-driven behavior | Status codes, error branches, retries, fallbacks, empty handling | `404` is mapped to a "product not found" error |
| Interaction preconditions | Data state required for the behavior to occur | Product SKU-42 has an active price |

**Do not equate "what the provider supplies" with "what the consumer uses".** A response containing `name`, `category`, `stock`, and `lastUpdatedAt` fields does not mean every field must appear in the consumer's contract.

On the other hand, "using" also includes indirect dependencies: a field deserialized by a framework into a DTO, a value checked in a validator, a status code triggering an error branch, or a header added to requests by an interceptor. Simply searching for `getX()` calls in a single method is not enough.

### Why Is Choosing the Right Scope Important?

- **Overly broad contract:** the consumer does not use the `displayName` field, yet the contract requires it to be present. The provider renames the field, and verification fails even though the consumer is unaffected.
- **Overly narrow contract:** the consumer requires `price.currency == "VND"`, yet the contract only checks that `currency` is a string. The provider returns `USD`, verification stays green, while the consumer cannot calculate pricing under its current business rules.
- **Contract detached from real code:** someone writes a Pact manually for the right endpoint, but the actual application sends query parameters or handles errors differently. The pact file may stay green while the application's real integration path is broken.

The goal is **just enough strictness**: protecting identified dependencies while allowing the provider to evolve in areas that do not affect the consumer.

## 2. Running Example: Checkout Fetching Price from Catalog

Suppose `checkout-service` is the consumer and `catalog-service` is the provider. When a user places an order, checkout must fetch the current price of an SKU to calculate the total amount. The provider currently returns a relatively large JSON payload:

```http
GET /api/products/SKU-42
Accept: application/json
```

```json
{
  "sku": "SKU-42",
  "name": "Cà phê rang",
  "category": "beverage",
  "price": {
    "amount": 129000.00,
    "currency": "VND"
  },
  "stock": {
    "available": true,
    "quantity": 41
  },
  "lastUpdatedAt": "2026-11-20T08:30:00Z"
}
```

If you look at the JSON and copy all of it into a pact, the contract will lock down details that checkout might not even care about. We need to read the application flow.

### 2.1. Start from the Consumer's HTTP Adapter

Consider an adapter using `RestClient` from Spring Framework 6.1+/Spring Boot 3.2+:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
record PriceDto(BigDecimal amount, String currency) {}

@JsonIgnoreProperties(ignoreUnknown = true)
record ProductDto(PriceDto price) {}

record Money(BigDecimal amount, String currency) {}

final class CatalogPriceClient {
    private final RestClient http;

    CatalogPriceClient(RestClient http) {
        this.http = http;
    }

    Money priceFor(String sku) {
        ProductDto payload = http.get()
            .uri("/api/products/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .onStatus(
                code -> code.value() == 404,
                (request, response) -> {
                    throw new ProductNotFoundException(sku);
                }
            )
            .body(ProductDto.class);

        if (payload == null
                || payload.price() == null
                || payload.price().amount() == null
                || payload.price().currency() == null) {
            throw new InvalidCatalogResponseException();
        }

        return new Money(
            payload.price().amount(),
            payload.price().currency()
        );
    }
}
```

*This is illustrative code; exception classes, imports, and bean configurations are omitted. `RestClient` needs the catalog's `baseUrl` configured in a real application.*

From this adapter, we extract facts **observable from the code**:

1. The consumer sends `GET` to `/api/products/{sku}`; `sku` is a path variable.
2. The consumer sends `Accept: application/json`.
3. The consumer reads the JSON into `ProductDto`, but the DTO only declares `price` containing `amount` and `currency`.
4. Other JSON fields are allowed to be ignored thanks to `@JsonIgnoreProperties(ignoreUnknown = true)`.
5. Missing `price`, `amount`, or `currency` will produce an error in the consumer.
6. `404` is a specially handled case: it is converted into `ProductNotFoundException`.

Still, one question remains: how does the consumer **use** `Money`? We need to read the caller.

### 2.2. Trace Further into Business Logic

```java
final class CheckoutPricingService {
    private final CatalogPriceClient catalog;

    CheckoutPricingService(CatalogPriceClient catalog) {
        this.catalog = catalog;
    }

    BigDecimal subtotal(String sku, int quantity) {
        Money money = catalog.priceFor(sku);

        if (!"VND".equals(money.currency())) {
            throw new UnsupportedCurrencyException();
        }
        return money.amount().multiply(
            BigDecimal.valueOf(quantity));
    }
}
```

By looking further at the caller, we uncover a dependency that reading the DTO alone could miss: `currency` **must be `VND`**, not just any arbitrary string. Conversely, `sku`, `name`, `stock`, and `lastUpdatedAt` in the current response are not read by this code path.

From this, checkout's success contract with catalog needs to protect:

- Request `GET /api/products/SKU-42` and header `Accept: application/json`.
- Response with status `200`, JSON body containing the `price` object.
- `price.amount` is a number in a format that Jackson can read as `BigDecimal`.
- `price.currency` has the value `VND` for this checkout flow.
- Missing or `null` fields at required locations must not be accepted.

The contract does not need to require the provider to return the product name, stock information, category, or timestamp if the checkout flow does not depend on them.

## 3. Process for Tracing from Source Code to Contract Requirements

### Step 1 — Identify the Boundary, Names, and Communication Direction

First, determine who **sends the request** and who **supplies the result**. Do not infer roles solely from repository names: a service can be a consumer when calling catalog while also being a provider to the frontend.

State clearly:

- Consumer: `checkout-service`.
- Provider: `catalog-service`.
- Scenario: calculating the price for a line item during checkout.
- Call site: `CheckoutPricingService.subtotal()` → `CatalogPriceClient.priceFor()`.
- Mechanism: HTTP request/response.

In multi-layered systems, trace the call chain from business logic down to the final client sending over the network. Common places worth inspecting include `RestClient`, `WebClient`, `RestTemplate`, OpenFeign (`@FeignClient`), HTTP interfaces (`@GetExchange`), custom adapters/gateways, and related filters/interceptors.

### Step 2 — Inspect the Request Built **at Runtime**

Identify everything the client sends, including parts outside the calling method:

| Component | How to trace | When to include in the contract |
|---|---|---|
| Method and path | `get()`, `post()`, `@GetMapping`, `@GetExchange`, URI builders | Almost always needed because it identifies the interaction |
| Path/query parameters | Variables passed into URI templates, default parameters, and query-building conditions | When the consumer actually sends or depends on them |
| Request body | Outbound DTO and Jackson/serializer configuration | Fields the provider needs to process the request |
| Business headers | `Accept`, `Content-Type`, locale, tenant, API version, access conditions | When they affect the response or request validity |
| Infrastructure headers | Trace ID, correlation ID that change on every call | Usually do not lock fixed values; check only if meaningful to communication |

For instance, the URI `/api/products/{sku}` contains a path variable, yet when tested with SKU-42, Pact will describe the observed request as `/api/products/SKU-42`. Another interaction might require a query parameter such as `?market=VN` if the market itself changes the price or processing behavior.

Watch out for configuration classes: a `RestClient` interceptor might add `X-Tenant-Id`; a Feign configuration might add a locale; `Content-Type` is sometimes set by the serializer. If you only read one method, you may miss actual headers or body details.

### Step 3 — Follow the Response Data Flow to Its Point of Use

Start from the response DTO, then trace getters, mappings, validations, and business decisions.

| Field in response | What does the consumer do? | What needs protection |
|---|---|---|
| `sku` | Not read from the response | Not required in this flow's pact |
| `name` | Not read | Not required |
| `price.amount` | `BigDecimal` multiplied by quantity | Present, non-`null`, JSON number |
| `price.currency` | Compared for equality with `"VND"` | Present and exact match `VND` |
| `stock.quantity` | Not read | Not required |
| `lastUpdatedAt` | Not read | Not required |

To evaluate a field, answer three questions together:

1. **Is it read?** This may be direct reading, or via a mapper, validator, or library.
2. **What happens if it changes or is missing?** Parse error, exception, incorrect calculation, or no impact at all?
3. **Which property matters?** Presence, type, exact value, format, element count, order, or relationship with another field?

Deserialization configuration must be checked. If a DTO is configured to reject unknown fields, even an unused `name` field can affect how the response is parsed. In this example, the `@JsonIgnoreProperties(ignoreUnknown = true)` annotation confirms that extra fields can be ignored.

**Distinguish data present in a DTO from data used by business logic.** A DTO may contain many fields due to reuse or upfront design; a good contract reflects actual dependencies and parser behavior rather than copying every property of the class.

### Step 4 — Identify Status and Error Branches Handled by the Consumer

The success flow is not enough if the consumer has dedicated handling for failures.

In the example:

- `200`: receives data and calculates the price.
- `404`: maps to `ProductNotFoundException` so checkout reports an invalid line item.
- Response missing `price` or required fields: throws `InvalidCatalogResponseException`.

Therefore, in addition to the `200` interaction, consider a `404` interaction to verify the behavior the consumer actually relies on. If the code does not branch on the contents of the `404` body, do not force the provider to send a fixed error message.

For `401`, `409`, `429`, `503`, or timeouts, only add interactions when the consumer has important behavior to protect—such as retrying according to `Retry-After`, classifying business errors, or falling back. Not every infrastructure error is easily represented by an HTTP Pact interaction; timeouts and circuit breakers still need separate consumer tests.

### Step 5 — Turn Evidence into an Interaction List

An inventory table before writing Pact helps the team cross-check code paths against the contract:

| ID | Scenario | Request | Minimal response | Consumer behavior |
|---|---|---|---|---|
| C1 | SKU-42 has a VND price | `GET /api/products/SKU-42` | `200` + numeric `price.amount` + `price.currency="VND"` | Calculates subtotal |
| C2 | SKU does not exist | `GET /api/products/SKU-NOPE` | `404` | Maps to `ProductNotFoundException` |
| C3 *(if applicable)* | Market-scoped API variant | Request includes query `market=VN` | Market-specific body | Selects handling by market |

C3 should only be created if a client actually sends the query and business logic needs that interaction. This is an essential principle: **every interaction must have evidence from real consumer behavior**.

An interaction is a request/response expectation pair for one scenario; each endpoint does not necessarily have only one interaction. The same endpoint can have multiple cases due to different statuses, data types, or business states.

## 4. Turning Identified Usage into a Consumer Pact

Only after knowing what the code uses do we write the expectations. The Pact JVM/JUnit 5 example below illustrates interaction `C1`; imports and dependency configuration are omitted to highlight the contract structure.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-service")
class CatalogPriceContractTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider pact) {
        return pact
            .given("SKU-42 has an active VND price")
            .uponReceiving("checkout requests SKU-42 price")
            .path("/api/products/SKU-42")
            .method("GET")
            .headers("Accept", "application/json")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(
                new PactDslJsonBody()
                    .object("price")
                        .decimalType("amount", 129000.00)
                        .stringValue("currency", "VND")
                    .closeObject()
            )
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "pricedProduct")
    void readsPriceThroughProductionAdapter(MockServer server) {
        RestClient http = RestClient.builder()
            .baseUrl(server.getUrl())
            .build();

        CatalogPriceClient client = new CatalogPriceClient(http);
        Money actual = client.priceFor("SKU-42");

        assertEquals(
            0,
            actual.amount().compareTo(new BigDecimal("129000"))
        );
        assertEquals("VND", actual.currency());
    }
}
```

This is an example that needs imports, APIs matching your Pact JVM version, and project-specific bean initialization. Key design points:

- The test invokes `CatalogPriceClient.priceFor()` — the exact adapter used in production — to verify the request actually built and the response actually read.
- The Pact mock server records the interaction according to the contract and returns the declared JSON.
- `decimalType("amount", ...)` describes a decimal type requirement; it does not force the provider to always return the exact example price if prices can change.
- `stringValue("currency", "VND")` matches the business branch that only accepts VND.
- There is no `name`, `category`, `stock`, or `lastUpdatedAt` in the pact body because the consumer does not need them.

**Do not confuse sample data with matching rules.** The value `129000.00` in `decimalType` is an example used to generate the mock response, whereas the rule checks the data type. Conversely, `VND` is an exact value that the current business logic depends on. If the consumer later supports multiple currencies, the logic and matcher must be revisited accordingly.

### 4.1. Verifying the Product-Not-Found Branch

Interaction `C2` can be written separately:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact missingProduct(PactDslWithProvider pact) {
    return pact
        .given("SKU-NOPE does not exist")
        .uponReceiving("checkout requests an unknown SKU")
        .path("/api/products/SKU-NOPE")
        .method("GET")
        .headers("Accept", "application/json")
        .willRespondWith()
        .status(404)
        .toPact();
}

@Test
@PactTestFor(pactMethod = "missingProduct")
void mapsNotFoundToDomainException(MockServer server) {
    RestClient http = RestClient.builder()
        .baseUrl(server.getUrl())
        .build();

    CatalogPriceClient client = new CatalogPriceClient(http);

    assertThrows(
        ProductNotFoundException.class,
        () -> client.priceFor("SKU-NOPE")
    );
}
```

These two methods are placed **in the same illustrative test class** with the Pact configuration from the previous section. They intentionally do not require an error body because the adapter only needs the `404` status. If the consumer later displays `error.code` or `error.message` from the provider, the contract should then be expanded to cover the newly used data.

### 4.2. Why You Should Not Only Make Manual HTTP Calls in Pact Tests

A test that constructs a `GET` request directly with `HttpClient` and asserts on raw JSON can generate a valid pact, yet it does not prove that checkout's adapter is actually compatible. For example, if the adapter changed its path to `/api/v2/products/{sku}` while the Pact test still called `/api/products/{sku}`, the consumer test would continue passing with false expectations.

Therefore, call the **real integration code** via the adapter, Feign client, or HTTP interface used by the application. Isolate only the endpoint by pointing the client's base URL to the Pact mock server; request building, response parsing, and exception mapping should still go through production code.

## 5. Choosing Matchers: Specific Enough to Catch Bugs, Flexible Enough Not to Break Contracts Needlessly

There is no single optimal matching level for every field. Decisions are based on the impact of changes on the consumer.

| Dependency form | How to express it | Example |
|---|---|---|
| Meaningful fixed value | Exact value match | `currency == "VND"` if the consumer only supports VND |
| Data type matters | Type matcher | `price.amount` is a number |
| Format convention | Regex or agreed format | Postal code, ISO date if the parser depends on the format |
| Required presence | Field present in contract structure | `price`, `price.amount`, `price.currency` |
| Optional with handling branch | Interactions for both present and absent cases if needed | Optional `discountCode` |
| Meaningful list | Element matcher and reasonable length constraints | At least one item if consumer code requires it |
| Meaningful order | Order check when the consumer depends on it | Priority list used directly by the consumer |

For example, a consumer calling `products.get(0)` to pick a priority product depends on the list being **non-empty** and may depend on ordering. A consumer that merely iterates through every element and sums values might not need to lock ordering.

For date/time fields, a consumer merely displaying a string differs from a consumer parsing it with a strict formatter. Matchers must reflect that behavior. For enums, if a consumer has a `switch` accepting only `ACTIVE` and `INACTIVE`, do not use a matcher that allows any arbitrary string.

**Do not replace every fixed value with a type matcher.** Doing so makes tests fail less often, but it can forfeit the ability to detect business-breaking changes.

## 6. Distinguishing Required Requests from Incidental Details

Sometimes a request contains information needed for provider behavior that is populated automatically at the infrastructure layer. Each category should be examined:

**Authentication and authorization headers.** If the client sends `Authorization`, the contract should record the actual access condition, without copying secret or expiring tokens into the pact. During provider verification, a valid test token or team-agreed auth test mechanism can be used.

**Tenant or locale headers.** If `X-Tenant-Id` or `Accept-Language` alters the returned data, it is part of the communication. Meaningful values or patterns should be protected.

**Trace IDs and request IDs.** If used solely for observability, values usually change per request and rarely need to be fixed in a pact. Only check format or existence when consumer/provider truly rely on them.

**Default query parameters.** A client might always send `?includeInactive=false` through a shared builder. Record the request as the client actually sends it, then evaluate whether the query matters for the provider to accept the request. Do not assume from API docs that a parameter "can be omitted" while code is actively sending it.

**Optional body fields and `null`.** An absent field is not automatically equivalent to a field with a `null` value. Jackson, validation, and the provider may distinguish the two cases. Put the case actually sent or handled into the appropriate interaction.

## 7. Cross-Checking Consumer Behavior Against Provider Changes

Once the contract is narrowed down, change risks can be predicted more accurately. For `checkout-service` in the example:

| Provider change | Current contract | Expected outcome |
|---|---|---|
| Rename `name` to `displayName` | Does not depend on name | Success contract can still pass |
| Remove `stock.quantity` | Does not use stock info | Success contract can still pass |
| Change `price.amount` to string `"129000"` | Consumer uses `BigDecimal` from JSON number; pact requires numeric type | Provider verification fails on matcher |
| Rename `price` to `pricing` | Consumer reads `price` | Provider verification fails due to missing structure |
| Return `USD` instead of `VND` | Checkout logic rejects other currencies | Provider verification fails if constrained to exact `VND` |
| Change missing SKU from `404` to `200` with error body | Consumer handles `404` specifically | Interaction `C2` fails |
| Add `promotion` field | Consumer ignores unknown fields | No need to change this flow's pact |

The table above is deduced from the consumer code **that was read** and the pact rules **that were chosen**. Another consumer, such as `product-page-service`, may read `name` and `stock`; it needs its own contract with the provider even when calling the same endpoint.

This is also why contracts should be tied to a **specific consumer name and version**. Synthesizing a single idealized response for the entire system cannot replace describing each consumer's needs.

## 8. A Minimal Contract Does Not Mean Omitting Important Behavior

When trying to trim scope, an author might cut too much. The following three questions help prevent omissions:

### Are There Business Conditions Not Inferable from Types?

In the example, `currency` is a string, yet the consumer only accepts VND. A type matcher is too broad. For a `status` field, `"PAID"` and `"CANCELLED"` are both strings yet trigger very different behavior.

### Is Any Data Used via a Mapper or Validator?

A DTO may be passed through MapStruct, checked with `@NotNull`, computed with streams, or converted into another object before reaching business logic. Trace all the way to where the final decision is made; do not conclude a field is "unused" simply because it is not read directly in the HTTP client.

### Are There Interaction Branches That Are Part of the Feature?

If the code distinguishes `200`, `404`, and `409`, a contract containing only `200` does not adequately represent the integration behavior. However, there is no need to create every status code listed in provider docs if the consumer has no corresponding handling path.

Additionally, contract tests do not automatically verify all business invariants. For example, `amount` needing to be greater than or equal to 0 can be verified by separate validation/unit tests or by an appropriate contract rule if it is truly a communication condition. Do not use a simple HTTP pact to replace all business testing.

## 9. Working with the Provider Team and Integrating into the Change Lifecycle

Identifying the communication surface starts from the consumer, but it must be communicated to the provider to align expectations and prepare verification data.

For each interaction, agree on:

1. **Provider state name:** such as `SKU-42 has an active VND price` or `SKU-NOPE does not exist`. The name describes the state; the provider is responsible for implementing data setup.
2. **Verifiable outcome:** the provider test runs the real Spring application, sends requests from the pact, and checks responses against matchers.
3. **Independent data source:** provider states create appropriate data per interaction, independent of test ordering and without using production data.
4. **Versioning convention:** pacts are published with a consumer version and verifications with a provider version traceable back to a build/commit.
5. **Deployment decision:** the pipeline can use a Pact Broker and `can-i-deploy` to check whether versions about to be deployed have compatibility evidence.

If using Spring Cloud Contract instead of Pact, the identified expectations remain useful: the contract describes the exact request and response needed, from which provider tests and consumer stubs can be generated. Tool differences do not alter the core principle: **describe communication based on code and actual needs**.

When a consumer stops reading a field, removing the constraint can free the provider to change. Before removing it, however, confirm that all consumer code paths and all still-supported versions have stopped depending on that field. Pact Broker and deployment environment data can help assess changes more safely.

## 10. Common Mistakes When Scoping Communication

**Copying raw JSON from Swagger/OpenAPI into a pact.** An API spec describes what the provider is capable of; it does not show which fields a consumer uses. Start from the consumer's call sites and parsers.

**Reading only the HTTP client interface and ignoring callers.** You can miss conditions like `currency == "VND"`, enums that must be handled, or rules relying on `404`.

**Ignoring serializer and interceptor configurations.** Tests may fail to reflect actual field naming, null handling, base paths, headers, and queries actually sent.

**Writing tests that call the mock server with manual requests differing from production code.** Pact tests produce seemingly reasonable contracts that fail to protect the adapter running in production.

**Setting matchers too loosely.** Using `stringType` for a field that only accepts a few values can let breaking changes slip through.

**Setting matchers too tightly.** Locking down names, timestamps, dynamically generated IDs, or entire arrays when the consumer does not depend on them causes false failures and hinders compatible changes.

**Relying on a single build to determine all consumers.** Still-running versions may still depend on fields removed in a newer release. You must know which versions and environments remain supported.

**Forgetting specially handled error states.** A contract with only `200` does not protect a consumer flow that handles nonexistent products via `404`.

## 11. Practice Exercise: Extracting a Contract from Code

Suppose a provider returns:

```json
{
  "customerId": "CUS-123",
  "fullName": "An",
  "tier": "GOLD",
  "rewardPoints": 500,
  "avatarUrl": "/images/123.png"
}
```

The consumer calls `GET /api/customers/CUS-123` and has this code:

```java
CustomerDto customer = customerClient.get("CUS-123");

if ("GOLD".equals(customer.tier())) {
    shippingFee = BigDecimal.ZERO;
}
```

Assuming the DTO/parser accepts unknown JSON fields, analyze:

1. Which method, path, headers, and status codes does the consumer actually use?
2. Among the response fields, which field must be present?
3. Should `tier` use `stringType` or an exact-value matcher for the free-shipping scenario?
4. If the provider changes `avatarUrl` or `rewardPoints`, is this flow affected?
5. If `get()` handles `404` by cancelling the order, which interaction needs to be added?

**Suggested answer:** the identified method and path are `GET /api/customers/CUS-123`. Headers and status must be checked further in the HTTP client because this call snippet alone does not provide enough evidence. The `tier` field is a direct dependency; the `GOLD` customer scenario must express the value `GOLD` to protect the free-shipping branch. Fields such as `avatarUrl`, `rewardPoints`, and `fullName` have no evidence of use in the given snippet. If `404` triggers a specific business behavior, add the corresponding interaction and verify the consumer handles it through the real client.

## 12. Checklist Before Moving to Writing Contract Tests

- [ ] Correctly identified consumer, provider, business scenario, and call site.
- [ ] Traced through HTTP adapter, request builder, interceptors, serializer, and caller.
- [ ] Recorded method/path/query/headers/body actually sent; eliminated assumptions based solely on API specs.
- [ ] Recorded response fields actually used, including through mappers, validations, and conditional branches.
- [ ] Distinguished required fields, optional fields, `null`, data types, and business-meaningful values.
- [ ] Identified status codes and error branches that the consumer handles specifically.
- [ ] Listed interactions with names, minimal responses, and provider states.
- [ ] Selected matchers based on real dependencies, avoiding overly strict or overly loose rules.
- [ ] Ensured consumer tests will invoke the production adapter rather than duplicating requests in custom test code.
- [ ] Discussed scenarios to verify with the provider and how data will be isolated.
- [ ] Reviewed still-running consumer versions before loosening or removing constraints.

The expected outcome of this design step is **a short, source-code-evidenced list of interactions that the consumer truly needs**. Once that list is turned into Pact or Spring Cloud Contract tests and verified against the provider, contract tests will accurately detect integration-breaking changes while still allowing APIs to evolve independently.
