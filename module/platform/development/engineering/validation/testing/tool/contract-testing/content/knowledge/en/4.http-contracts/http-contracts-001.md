# HTTP Methods, Paths, and Path Parameters

## 1. Three Components Forming the Identity of an HTTP Interaction

In contract testing, the consumer and provider must agree on **which operation the consumer calls, at which path, and with which resource identifier**. The HTTP method, path, and path parameter are usually the first parts of a request that need to be described in a contract.

Suppose `order-service` (consumer) needs to look up inventory quantity from `inventory-service` (provider):

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Host: inventory.internal
Accept: application/json
~~~

This request has three notable elements:

1. **The method** `GET` expresses the read operation the consumer is requesting.
2. **The path** `/v1/inventory/SKU-42` identifies the resource or capability exposed by the provider.
3. **The path parameter** `SKU-42` is the actual value of the variable `{sku}` in the route `/v1/inventory/{sku}`.

If the provider only supports `POST /v1/inventory/SKU-42` or switches to `GET /v2/inventory/SKU-42` while the consumer still sends the old request, the two sides are no longer compatible. Having both the consumer and provider pass their own unit tests does not guarantee such a request still works. Contract tests bring that exact interaction into an executable check, helping detect interface-breaking changes before release.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, examples use Java/Spring, Pact, Pact Broker, and Spring Cloud Contract. The goal of this lesson is to properly design the **request routing** part of a contract so that the consumer sends the right method, the right path, and the right variable values, while the provider verifies those expectations.

## 2. HTTP Methods Are Part of the Contract

The same path does not mean the same operation. The HTTP method specifies the requested action and carries standard semantics that clients, servers, caches, proxies, and intermediaries can rely on.

| Method | Common meaning | Example in an order system | Key considerations when designing contracts |
|---|---|---|---|
| `GET` | Retrieve a resource representation | `GET /v1/inventory/SKU-42` | Verify the exact path; the request should not cause intended state-mutating side effects |
| `HEAD` | Retrieve metadata similar to `GET` without returning a response body | `HEAD /v1/products/SKU-42` | If the consumer uses `HEAD`, describe the method explicitly; do not assume every API supports it |
| `POST` | Submit data for the provider to process or create a resource per the interface | `POST /v1/reservations` | Body, creation outcome, and deduplication mechanisms may matter |
| `PUT` | Create or replace resource state at the specified URI by convention | `PUT /v1/reservations/RSV-101` | Agree on update semantics and identifier; idempotency at the effect level is required |
| `PATCH` | Apply a partial modification | `PATCH /v1/reservations/RSV-101` | Patch format and body must be agreed upon; not idempotent by default |
| `DELETE` | Request removal of an existing resource or association | `DELETE /v1/reservations/RSV-101` | Check exact URI; target effect is idempotent even if response status codes across calls may differ |
| `OPTIONS` | Query supported communication options | `OPTIONS /v1/inventory/SKU-42` | Include in the contract only when the consumer truly depends on it, such as specific CORS interactions |

**Safe** and **idempotent** are two distinct concepts:

- *Safe* means the method is defined **not to request a state change** on the resource; `GET`, `HEAD`, and `OPTIONS` are common examples. Logging or recording metrics during a read does not turn them into business state-mutating operations.
- *Idempotent* means sending the same request multiple times has the **same intended effect on server state as sending it once**. `GET`, `PUT`, and `DELETE` carry this property under HTTP semantics; `POST` and `PATCH` are not guaranteed to be idempotent by default.
- Idempotent does **not** mean the response of the first and repeated requests must have the same status. For example, deleting a resource the first time might return `204`, and subsequent calls `404`, depending on the API contract, while the final state remains that the resource no longer exists.

Contract tests focus on **the method the consumer actually sends and the response the provider commits to**. They do not prove every idempotency property of an API with a single interaction. Properties that require testing across a sequence of multiple requests or concurrency may need separate integration tests.

### What errors can a wrong method cause?

Suppose the provider declares `GET /v1/inventory/{sku}` but the consumer sends `POST /v1/inventory/SKU-42`. Depending on the provider's routing and configuration, the call might receive `405 Method Not Allowed`, `404 Not Found`, or another response. You should not write a contract relying only on predicting a fixed error code across all frameworks. The core expectation is that **the consumer sends `GET`**, and the provider can accept that exact request.

If an API replaces `POST` with `PUT` for creating a reservation, keeping the path name unchanged does not make the two versions compatible. The contract must treat a method change as an interface change and verify consumers still using the older version.

## 3. Paths: Distinguishing the URI from the Path Component

A full URL can include a scheme, host, port, path, query string, and fragment:

~~~text
https://inventory.example.test:8443/v1/inventory/SKU-42?warehouse=HN#detail
|---- scheme ----|host|port|---- path ---------|-- query --|fragment
~~~

For an HTTP request contract:

- **Host, scheme, and port** are usually environment configuration or a base URL. In a Pact mock test, this address is typically replaced by the mock server URL; provider verification points to the test server.
- **The path** in the example is `/v1/inventory/SKU-42`. For routing, fixed segments and variable positions are what matter.
- **The query string** `warehouse=HN` is another part of the request and must be declared separately if the consumer uses it. A query parameter is **not** a path parameter.
- **The fragment** `#detail` is a client-side reference and is normally not sent in an HTTP request to the server; do not treat the fragment as a route the provider receives.

For example:

| Request | Path | Query parameters |
|---|---|---|
| `GET /v1/inventory/SKU-42` | `/v1/inventory/SKU-42` | None |
| `GET /v1/inventory/SKU-42?warehouse=HN` | `/v1/inventory/SKU-42` | `warehouse=HN` |
| `GET /v1/inventory?sku=SKU-42` | `/v1/inventory` | `sku=SKU-42` |

The last two requests may refer to the same SKU, but they are **two different interfaces**. If the consumer is sending `/v1/inventory/SKU-42`, having the provider support only `/v1/inventory?sku=SKU-42` is an integration-breaking path change unless the provider supports both simultaneously.

### Path parts that need explicit agreement

- Prefixes like `/api` or `/v1`: switching from `/v1/...` to `/v2/...` is an observable interface change.
- Fixed segments like `inventory` or `reservations`: renaming from singular to plural can cause the old route to stop existing.
- Number and order of segments: `/v1/warehouses/HN/inventory/SKU-42` differs from `/v1/inventory/SKU-42/warehouses/HN`.
- Letter casing: paths may be handled differently across frameworks, servers, and proxies. Do not assume `/Inventory` and `/inventory` are equivalent.
- Trailing slash: `/v1/inventory/SKU-42` and `/v1/inventory/SKU-42/` may be routed differently. Use a clear convention and test the request the consumer sends.

For an API behind a gateway or reverse proxy, the team needs to agree on **the path visible from the consumer**. For instance, a gateway might receive `/api/v1/inventory/SKU-42` and forward it to an internal Spring provider at `/v1/inventory/SKU-42`. A contract test must verify the exact boundary it claims to protect; verifying directly against the provider does not automatically prove the gateway's rewrite rules work.

## 4. Path Parameters: Route Templates and Concrete Values

A route template is a routing pattern containing variable placeholders. For example:

~~~text
Route:     /v1/inventory/{sku}
Request:   /v1/inventory/SKU-42
                         └─ sku = "SKU-42"
~~~

The `{sku}` notation in a Spring definition is a **variable name**. It is not a literal string the consumer sends to the server. A contract test for an interaction needs a **concrete request** with a specific value, or a matching rule capable of generating a valid sample request.

Characteristics that need to be designed include:

| Aspect | Question to answer | Example |
|---|---|---|
| Variable position | Which segment does the variable occupy? | `/v1/warehouses/{warehouseId}/inventory/{sku}` |
| Valid values | What strings, numbers, UUIDs, or character sets are allowed? | `SKU-42` or a UUID |
| Syntax constraints | Are spaces, lowercase letters, or `/` allowed? | SKU allows only alphanumeric characters and `-` |
| Business relationship | Which resource does this value identify? | `sku` identifies the product, `warehouseId` identifies the warehouse |
| Not-found response format | How does the consumer handle a valid path with no matching resource? | `404` with an agreed error code |
| Encoding | How are special values encoded before being placed in the URL? | Spaces in a segment encoded as `%20` |

**A syntactically valid value does not imply the resource exists.** `SKU-999` may be a validly formatted SKU that is not yet in the database, leading to `404` per the API agreement. Conversely, `SKU/999` containing `/` may accidentally become two path segments if not handled properly; this is a request-structure issue even before the data lookup step.

### Two parameters in one path

Suppose you need to look up inventory by warehouse:

~~~http
GET /v1/warehouses/WH-HN/inventory/SKU-42 HTTP/1.1
Accept: application/json
~~~

The route template is `/v1/warehouses/{warehouseId}/inventory/{sku}`. In Spring, `warehouseId` receives `WH-HN` and `sku` receives `SKU-42`. If the consumer swaps the two values or changes segment order, the provider may process the wrong resource or return an error.

When writing a contract, choose a concrete, reproducible example that clearly specifies **variable values corresponding to provider state data**. Do not let both variables use the same string like `123` across all interactions, because a position-swap bug might go undetected in consumer tests.

## 5. How Spring Boot Routes Methods and Paths

In Spring MVC, controllers typically declare methods and routes via annotations. Example for the `inventory-service` provider:

~~~java
@RestController
@RequestMapping("/v1/inventory")
class InventoryController {
    private final InventoryService inventoryService;

    InventoryController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @GetMapping("/{sku}")
    ResponseEntity<InventoryResponse> getInventory(
            @PathVariable("sku") String sku) {
        return inventoryService.find(sku)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

The code above illustrates **method + path + path parameter**: `@GetMapping("/{sku}")` combined with `@RequestMapping("/v1/inventory")` creates the route `GET /v1/inventory/{sku}`. `@PathVariable("sku")` extracts the corresponding segment for lookup logic. An empty response for the `404` case is an illustrative convention; if the consumer expects an error body, the controller must provide an appropriate body.

A small change in the provider:

~~~java
// Before: current consumer sends GET /v1/inventory/SKU-42
@GetMapping("/{sku}")

// After: only GET /v1/inventory/by-sku/SKU-42 remains
@GetMapping("/by-sku/{sku}")
~~~

If the mapping is simply replaced without keeping the old route, a consumer still sending `/v1/inventory/SKU-42` will no longer match. Internal service unit tests may still pass. Provider verification against the old contract is what detects this change.

### How do variable names and segment names differ?

Renaming the internal variable `@PathVariable("sku")` to `@PathVariable("productCode")` **does not necessarily break the contract** if the URI structure seen by the consumer remains `/v1/inventory/SKU-42` and the data semantics are unchanged. Conversely, adding a literal segment `by-sku` to the URL is an observable change. Contract testing protects the **external interface**, not internal Java variable names inside the controller.

## 6. Describing Method and Path in a Pact Interaction

In Pact JVM, the consumer defines interactions against a mock provider. The following example describes an SKU lookup request:

~~~java
@Pact(consumer = "order-service")
RequestResponsePact inventoryIsAvailable(PactDslWithProvider builder) {
    return builder
        .given("inventory SKU-42 is available")
        .uponReceiving("a GET request for inventory SKU-42")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body("""
            {"sku":"SKU-42","available":true,"quantity":5}
            """)
        .toPact();
}
~~~

This is the **interaction declaration**; a real project needs the appropriate Pact/JUnit classes and matching dependency versions. The test method must call the **actual HTTP client that `order-service` uses**, point the base URL to the Pact mock server, and verify how the client handles the response. Generating a pact from the DSL without calling consumer code does not prove the consumer constructs the URL correctly.

Elements directly related to this topic:

- `.method("GET")` constrains the method the mock provider expects.
- `.path("/v1/inventory/SKU-42")` constrains the interaction's path with a concrete path parameter value.
- `.given(...)` defines the provider state that must be prepared when verifying against the real provider; the state name is not sent as part of the HTTP request.
- `.uponReceiving(...)` names the interaction so report readers can identify it.
- `.willRespondWith()` describes the minimal status/body needed for the consumer to continue verifying behavior; in this lesson the focus remains on method and path.

If the client sends `GET /v1/inventory/SKU-43` or `POST /v1/inventory/SKU-42` when the pact expects the request above, the mock server has no matching interaction. That is a mismatch signal on the consumer side. On the provider side, verification replays the published request and checks the response against the contract.

### Why use a concrete path before expanding to matchers?

An interaction can use **an example value** for `{sku}`. The value `SKU-42` should be chosen so the provider state can create and verify it clearly. If you want to test multiple SKUs of the same format, you can use a path matcher (depending on the Pact DSL/version), while ensuring:

1. The matcher accepts only the intended path structure, such as the route `/v1/inventory/{sku}`.
2. There is a sample value the real provider can process during verification.
3. The matcher does not skip important segments or accidentally match another endpoint.
4. Different behaviors such as "SKU exists" and "SKU does not exist" remain separate interactions/provider states if the consumer handles them differently.

An overly broad regex like `.*/.*` can accept the wrong path and hide route changes. If SKUs consist of uppercase letters, digits, and hyphens, you can start from a directional pattern like `^/v1/inventory/[A-Z0-9-]+$` and adjust it to match the **actual ID rules**. Do not claim such a regex applies to every system: SKUs may contain other characters, so the rule must be agreed upon between consumer and provider.

## 7. Expressing the Same Interaction with Spring Cloud Contract

Spring Cloud Contract supports describing provider-side contracts using a DSL; the plugin can generate provider tests and stubs for the consumer. A YAML contract illustrating a request with a specific method and path:

~~~yaml
name: inventory-available
request:
  method: GET
  url: /v1/inventory/SKU-42
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    sku: SKU-42
    available: true
    quantity: 5
~~~

The snippet above emphasizes **`method: GET`** and **`url: /v1/inventory/SKU-42`**. In a real project, contract locations, plugins, base classes, and test data setup mechanisms must be configured according to the Spring Cloud Contract version in use. If you want to dynamically match multiple paths, choose a supported matcher/DSL and ensure the example URL used for provider tests is valid; an unconditional wildcard does not replace defining the consumer's route.

When the consumer tests against the stub generated from the contract, calling the wrong method/path must be detected. When the provider runs the generated tests, the real mapping must return a response matching the contracted request. Contract ownership differs from Pact, but the principle remains that **the external interface determines expectations**.

| Aspect | Pact | Spring Cloud Contract |
|---|---|---|
| Where interactions are usually defined | Consumer describes what it needs | Provider or collaborating team stores the contract DSL |
| Consumer-side check | Real client tested against Pact mock provider | Client tested against stub generated from the contract |
| Provider-side check | Provider verification replays interactions | Provider tests generated from the contract |
| Method/path | Declared in the Pact interaction | Declared in the request section of the contract DSL |
| Sharing/versioning | Pact Broker and build versions/branches | Artifacts/repositories holding versioned contracts and stubs |

For a given boundary, the team should clarify which contract source is considered authoritative and how changes are handled to avoid maintaining out-of-sync expectations.

## 8. Path Parameters: Values, URL Encoding, and Boundary Bugs

A path parameter is not just a string interpolated into a URL. If the consumer receives IDs from user input or external sources, URI construction must follow **path segment** encoding rules.

### Do not concatenate URLs with unchecked strings

Suppose a product code contains a space: `SKU 42`. The request may require the encoded form:

~~~text
Identifier value:    SKU 42
URI path segment:    SKU%2042
Request path:        /v1/inventory/SKU%2042
~~~

In Java/Spring, prefer using a URI-building API that supports path variables and proper encoding instead of arbitrary string concatenation. Conceptual example with Spring `UriComponentsBuilder`:

~~~java
URI target = UriComponentsBuilder
    .fromPath("/v1/inventory/{sku}")
    .encode()
    .buildAndExpand("SKU 42")
    .toUri();
// Intent: represent an SKU containing a space as an encoded path segment.
~~~

Use a URI-building approach consistent with your project's HTTP client and Spring version. If identifiers are allowed to contain special characters, test the actual encode/decode pipeline at the gateway and provider, especially for `/` encoded as `%2F`: some proxies or web servers may decode, reject, or route it differently. For internal IDs, using a segment-safe character set and defining clear ID rules usually reduces risk.

Cases to consider when designing tests:

| Data | Risk | What to agree on |
|---|---|---|
| `SKU-42` | Normal case | Consumer builds the right segment, provider binds `sku` correctly |
| `sku-42` | Case difference | Are IDs case-sensitive? |
| `SKU 42` | Space in path | How it is encoded, decoded, and identifier constraints |
| `SKU/42` | `/` may create an extra segment | Is it allowed in IDs, and how do gateway/provider handle it? |
| Empty string | Missing trailing segment | Does consumer block before calling, or does provider handle routing/validation? |
| Malformed UUID | Syntactically invalid variable | Under what policy does the API return errors, and which interaction does the consumer actually handle? |

In contract testing, test boundary cases **that affect consumer behavior**. Fuzzing and complex URL security checks belong in component/integration/security testing. There is no need to turn a contract into a test suite for every conceivable string.

## 9. Distinguishing Path Parameters, Query Parameters, Headers, and Body

An ordering example may use all four kinds of data:

~~~http
POST /v1/warehouses/WH-HN/reservations?dryRun=true HTTP/1.1
Content-Type: application/json
X-Request-Id: req-2026-001

{
  "sku": "SKU-42",
  "quantity": 2
}
~~~

| Data location | Example | Role |
|---|---|---|
| HTTP method | `POST` | Requested operation |
| Fixed path | `/v1/warehouses/`, `/reservations` | Route structure |
| Path parameter | `WH-HN` in `{warehouseId}` | Identifies the target warehouse |
| Query parameter | `dryRun=true` | Execution option |
| Header | `X-Request-Id` | Request metadata |
| Request body | `sku` and `quantity` | Business data to create a reservation |

Importantly, do not "fix" a mismatch in one location by declaring it in another. If the API expects `/v1/warehouses/{warehouseId}/reservations`, a consumer sending `/v1/reservations?warehouseId=WH-HN` is making a request that **violates the contract**, even if the data represents the same warehouse.

## 10. Building a Method and Path Test Matrix for a Boundary

An interaction set for `order-service` → `inventory-service` can be designed as follows:

| Scenario | Method + path sent | Provider state | What the consumer needs to recognize |
|---|---|---|---|
| SKU in stock | `GET /v1/inventory/SKU-42` | SKU exists and is in stock | Success response, decoded data |
| SKU does not exist | `GET /v1/inventory/UNKNOWN` | SKU is absent from test data | Not-found response per convention |
| Check stock by warehouse | `GET /v1/warehouses/WH-HN/inventory/SKU-42` | Warehouse and SKU exist | Both path variables are in the right positions |
| Create hold request | `POST /v1/reservations` | Sufficient stock to reserve | Consumer uses `POST` on the right endpoint with required body |
| Cancel reservation | `DELETE /v1/reservations/RSV-101` | Reservation exists | Consumer sends right method and reservation ID |

Not every row in the table has to belong to a pilot. Pick interactions the consumer actually uses and that correspond to business decisions. Additionally, there should be tests to catch common mistakes:

- Client accidentally changes `GET` to `POST` while refactoring an HTTP wrapper.
- Path loses the `/v1` prefix after changing the base URL.
- Client adds or drops a `/` in a place not accepted by the contract.
- `warehouseId` and `sku` are swapped when using a two-variable template.
- Client sends literal `{sku}` because it forgot to expand the variable.
- Values containing spaces or special characters are concatenated into the URL without encoding.

Some mistakes are checked via consumer tests with mocks/stubs; provider routing changes are caught via provider verification. **Do not expect provider verification to automatically catch all consumer URL-building bugs if consumer tests do not invoke the real client.**

### Example of a breaking change

A new provider version changes:

~~~text
Before: GET /v1/inventory/{sku}
After:  GET /v1/inventory/by-sku/{sku}
~~~

If the provider removes the old route, consumers that have not upgraded will be affected. One transition approach is to **support both routes simultaneously** during the version transition, verify all still-relevant contracts, and only retire the old route after confirming no consumer still needs it. Pact Broker can help track version relationships and verification results; evaluating deployability requires complete published version and deployment data.

Do not simply edit the contract to the new route to make CI green without verifying that active consumer code has moved to that route.

## 11. Provider State and Test Independence

Paths with concrete parameter values are often tied to data in the provider. If a contract requires `GET /v1/inventory/SKU-42` to return inventory data, the provider must have the corresponding SKU before verification.

With Pact:

~~~java
@State("inventory SKU-42 is available")
void inventoryAvailable() {
    // Prepare the SKU-42 record in the test database with an appropriate quantity.
}
~~~

This handler illustrates the idea of state preparation; a real project needs to configure the verifier and an appropriate data-seeding mechanism. With Spring Cloud Contract, you can use a base class, fixtures, or repository setup for generated tests. Tests should:

1. Create test data before each interaction, without relying on execution order.
2. Use distinct IDs for different scenarios and parallel runs.
3. Clean up or reset data after tests.
4. Distinguish **a valid path where the resource does not exist** from **a syntactically invalid path**.
5. Avoid calling production environments or using shared data that changes uncontrollably.

A provider verification failure may stem from a changed route, wrong method, mismatched response, **or** improperly prepared provider state data. When investigating, inspect the interaction and test state rather than immediately modifying contract expectations.

## 12. Integrating Method/Path Interactions into CI/CD

A suggested Pact workflow:

~~~mermaid
flowchart TD
    A[Consumer modifies HTTP client] --> B[Consumer contract test runs against mock]
    B --> C{Method and path match interaction?}
    C -->|No| D[CI reports request mismatch]
    C -->|Yes| E[Publish pact with version]
    E --> F[Provider fetches relevant contracts]
    F --> G[Start Spring provider and prepare state]
    G --> H[Provider verification]
    H --> I{Provider supports method/path and response?}
    I -->|No| J[CI reports broken interaction]
    I -->|Yes| K[Record verification result]
~~~

The consumer should run tests whenever the HTTP client, endpoint mapping, serializer, or API call configuration changes. The provider should run verification whenever controllers, API gateway mappings, path prefixes, or API versions change. Contracts are tied to specific versions; do not reuse a single version identifier for two builds with different contents.

With Spring Cloud Contract, contracts are used to generate provider tests and stubs. The consumer tests against the exact versioned stub; the provider runs the generated tests during its build. If the system has separate gateway rewrites or ingress routes, add tests at the corresponding boundary; verifying the controller directly does not guarantee all external network configurations are correct.

## 13. Common Pitfalls

**Checking only the response body while ignoring request method and path.** Both sides may use the same JSON, yet the consumer calls an endpoint that is no longer supported. Every interaction must have an explicit request.

**Using overly broad path matchers.** A regex accepting any path can hide route changes or wrong resources. Anchor fixed segments and constrain only the variable positions.

**Confusing path parameters with query parameters.** `/v1/inventory/SKU-42` differs from `/v1/inventory?sku=SKU-42`. If the consumer changes how it calls the endpoint, the contract must reflect the new interface.

**Locking down unobservable internal details.** Java variable names or controller method names do not necessarily belong in the contract. Tests should verify public requests and responses.

**Forgetting URL encoding.** Directly concatenating IDs from input can produce an unintended path. Clear ID rules and an appropriate URI builder are required.

**Sharing non-reproducible data.** A contract with a specific SKU can become flaky if the database changes unexpectedly.

**Testing only the provider without running consumer code.** A provider may support `GET /v1/inventory/SKU-42`, while the actual client accidentally sends `GET /inventory/SKU-42`. Both sides must be tested.

**Updating the contract together with the provider while ignoring older consumer versions.** A green new contract does not prove currently running consumers remain compatible. Version management and verification results are essential for independent deployment.

## 14. Practice: Designing a Contract for Multi-Variable Routing

Given an API providing inventory by warehouse:

~~~http
GET /v1/warehouses/WH-DN/inventory/SKU-42 HTTP/1.1
Accept: application/json
~~~

The Spring provider declares route `/v1/warehouses/{warehouseId}/inventory/{sku}`. The consumer uses different warehouse and SKU identifier pairs when creating orders.

Determine on your own:

1. Which part of the request is the method; which segments are literals and which are path parameters?
2. If the client swaps `WH-DN` and `SKU-42`, does the mock provider accept the defined interaction? How should examples be chosen to make this mistake easy to detect?
3. If the provider changes the path to `/v2/warehouses/{warehouseId}/inventory/{sku}`, what happens to a consumer still sending `/v1/...`?
4. If the SKU does not exist but its format is valid, how do the provider state and response differ from an SKU containing an unsupported `/` character?
5. If a gateway adds an `/api` prefix externally, which boundary must be tested to protect the URI the consumer actually calls?
6. In Pact or Spring Cloud Contract, identify where method/path are declared, where provider state is created, and which step verifies the real provider.

A sample solution for the first objective:

| Component | Value |
|---|---|
| Method | `GET` |
| Fixed segments | `v1`, `warehouses`, `inventory` |
| `warehouseId` | `WH-DN` |
| `sku` | `SKU-42` |
| Route template | `/v1/warehouses/{warehouseId}/inventory/{sku}` |

Use at least two **distinctly shaped** parameter values when designing interactions so tests do not accidentally still match if the client swaps positions. When the provider implements a route change, try an intentional change on a test branch and observe provider verification failing before considering release.

## 15. Takeaways

- **Method, path, and path parameters are the parts of the HTTP interface observable by the consumer.** A small change to any part can break integration.
- **A path template is not a literal request.** `{sku}` is replaced by a value such as `SKU-42`; contracts must describe interactions with concrete requests or matchers carrying suitable example values.
- **Query parameters differ from path parameters.** Do not switch representation from path to query without coordinating with the consumer.
- **Matchers must be tight enough to protect the route.** Avoid wildcards that allow requests to the wrong endpoint to still pass.
- **Encoding and ID formatting can affect routing.** Use proper URI-building APIs and agree on identifier rules.
- **Consumer tests and provider verification complement each other.** Mocks/stubs verify the request the client sends; provider verification checks whether the real application fulfills that interaction.
- **Versioning and CI/CD keep contracts useful across deployments.** Pact Broker or Spring Cloud Contract artifacts help share expectations and results, but they must be tied to exact versions.

Well-designed HTTP methods, paths, and path parameters enable contract tests to accurately detect routing changes while keeping contracts focused on what the consumer actually calls. This provides the foundation for describing queries, headers, bodies, states, and matching rules in complete HTTP interactions.
