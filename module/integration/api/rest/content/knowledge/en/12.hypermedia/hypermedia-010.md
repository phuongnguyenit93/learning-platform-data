# Testing Navigation and Hypermedia Limits in Common Tools

> **Chapter:** Hypermedia  
> **Module:** `INTEGRATION_API_REST` — learning to design REST APIs based on resources, URIs, HTTP methods, and status codes with clear data contracts; practicing pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.

A REST API may expose working endpoints yet still force clients to **assemble paths manually, track state themselves, and guess the next action**. Hypermedia offers an alternative: responses return not just data, but also **links** and sometimes **forms/actions (affordances)** usable from the current state.

For instance, after reading an order in `DRAFT`, the client can look up the `confirm` relation to find the confirmation target. Once the order transitions to `CONFIRMED`, `confirm` disappears. However, having `_links` in a response does not automatically tell Postman, curl, Swagger UI, or a browser **which HTTP method to send or how to test the whole flow**.

This lesson focuses on **testing link-relation-based navigation** and the practical limits of common tools. Examples use **HAL** (`application/hal+json`) alongside comparisons with other formats and tools. All URIs, relation names, and workflows are **illustrative API contracts**, not mandatory standards for every REST app.

## Learning Objectives

After this lesson, you can:

1. Distinguish **link**, **relation (rel)**, **URI template**, **affordance**, and **state transition**.
2. Design a test scenario starting from a root resource, discovering rels, and following links without hardcoding target URIs.
3. Test HAL responses, pagination links, state-dependent links, and negative cases with curl/HTTPie/Postman.
4. Write Java integration tests with REST Assured and test representations via Spring MockMvc/Spring HATEOAS.
5. Explain the boundary between **OpenAPI/Swagger UI** and runtime hypermedia navigation.
6. Verify security, authorization, link freshness, errors on state change, and cache/proxy pitfalls.
7. Choose the right level of hypermedia for product needs instead of assuming every client auto-navigates.

## 1. How Does Hypermedia Change Testing?

With an API exposing only static URLs, a typical client test reads:

```text
1. GET  /api/orders/314
2. POST /api/orders/314/confirm
3. GET  /api/orders/314
```

Paths and actions are **hardcoded**. Changing `/confirm` to another URI risks breaking the client.

With a hypermedia-oriented API, a test can read:

```text
1. GET order resource.
2. Find link with rel = "confirm" in the response.
3. Verify the "confirm" rel contract specifies POST and payload shape.
4. POST to the returned href.
5. Re-GET the order via rel "self"; verify updated status and links.
```

The difference is not that the application knows zero things about the server beforehand. Clients still need an **entry point**, authentication rules, media types, **rel semantics**, permitted actions, and input contracts. What shrinks is dependence on **clients guessing follow-up URLs**.

### Foundational Terms

| Concept | Meaning | Example |
| --- | --- | --- |
| **Entry point** | Known starting URI for navigation. | `GET /api` or `GET /api/orders/314` in fixture-based tests. |
| **Link** | From current representation to another resource or navigation target. | `{"href":"/api/orders/314"}`. |
| **Link relation (`rel`)** | Describes the **relationship/semantics** of the link. | `self`, `next`, `confirm`. |
| **URI template** | Parameterized URI requiring variable expansion. | `/api/orders{?status,page,size}`. |
| **Affordance** | Information about **executable actions**, including method/inputs when supported. | `confirm` action is `POST` with contracted body. |
| **State transition** | Resource/workflow changes state. | `DRAFT → CONFIRMED`. |
| **Traversal** | Client picks and follows a rel/href to move to another resource/action. | Following `next` to the next results page. |

**Important:** a HAL link carrying `rel` and `href` **does not specify the HTTP method or body for a state-changing operation**. Here, the `POST` method for rel `confirm` comes from the relation profile / API docs. To embed method descriptions directly in representations, consider **HAL-FORMS** or **Siren**.

## 2. End-to-End Example Contract: Multi-State Order

We test an order management API with these states:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create order
    DRAFT --> CONFIRMED: POST rel=confirm
    DRAFT --> CANCELLED: POST rel=cancel
    CONFIRMED --> SHIPPED: POST rel=ship (if authorized)
    CONFIRMED --> CANCELLED: POST rel=cancel (when eligible)
    SHIPPED --> [*]
    CANCELLED --> [*]
```

This is an **illustrative** state machine. Real products may have `PENDING_PAYMENT`, `PAID`, `RETURNED`, or others; do not treat this diagram as a universal order standard.

### Response When Order Is in DRAFT

```http
GET /api/orders/314 HTTP/1.1
Accept: application/hal+json
Authorization: Bearer <token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
ETag: "order-314-v3"
Cache-Control: private, no-store

{
  "id": 314,
  "status": "DRAFT",
  "totalMinor": 250000,
  "_links": {
    "self":    { "href": "/api/orders/314" },
    "items":   { "href": "/api/orders/314/items" },
    "confirm": { "href": "/api/orders/314/confirm" },
    "cancel":  { "href": "/api/orders/314/cancel" }
  }
}
```

In this lesson's contract:

- `self` is the self-referencing relation clients use to reload the resource.
- `items` points to the order's items collection.
- `confirm` is documented as **`POST` with no body required** for authorized callers.
- `cancel` is documented as **`POST` with a cancellation reason matching a separate schema**.
- When a caller lacks permission for an action, the server may hide the link for UX; **this never replaces authorization checks at the target endpoint**.

### Response After Confirming

```http
POST /api/orders/314/confirm HTTP/1.1
Accept: application/hal+json
Authorization: Bearer <token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
ETag: "order-314-v4"

{
  "id": 314,
  "status": "CONFIRMED",
  "_links": {
    "self":   { "href": "/api/orders/314" },
    "items":  { "href": "/api/orders/314/items" },
    "cancel": { "href": "/api/orders/314/cancel" }
  }
}
```

The `confirm` link vanished because the state no longer allows it. `ship` is absent because the token used **lacks a warehouse role**; authorized warehouse staff can see `ship` when permitted by business rules.

If `POST /api/orders/314/confirm` is sent again once status is `CONFIRMED`, the example contract returns **`409 Conflict`** with a Problem Details body describing the state conflict. Another API might choose to make confirmation idempotent and succeed on replay; tests must match the **published contract**, never guessing from `POST`.

### Link Matrix to Test

| State / Role | `self` | `items` | `confirm` | `cancel` | `ship` |
| --- | --- | --- | --- | --- | --- |
| `DRAFT`, owner permitted to edit | Yes | Yes | Yes | Yes | No |
| `CONFIRMED`, owner still allowed to cancel | Yes | Yes | No | Yes | No |
| `CONFIRMED`, authorized warehouse staff | Yes | Yes | No | Per policy | Yes |
| `SHIPPED`, authorized reader | Yes | Yes | No | No | No |
| `CANCELLED`, authorized reader | Yes | Yes | No | No | No |
| Unauthorized to view order | Not readable by default | — | — | — | — |

This table is the test **oracle**. Asserting link counts without checking state and role misses critical defects.

## 3. What to Test: Representation, Navigation, Action, and Outcome

A solid hypermedia test suite covers at least four layers:

1. **Representation contract:** valid media type; well-formed `_links`; required rels present; valid URI/URI-reference `href` values; body conforms to schema.
2. **Navigation/traversal:** client extracts `href` by rel, resolves relative URIs, and uses it to reach the next resource without hardcoding target URLs.
3. **Affordance/action contract:** rel specifies which action, where method/body specs come from; execution yields proper status and updates resource state.
4. **State/security correctness:** links update after transitions, unauthorized actions stay omitted, and **calling guessed target URLs directly still fails authorization**.

```mermaid
flowchart TD
    A["GET entry point"] --> B["Read response<br/>verify media type"]
    B --> C{"Find required rel<br/>in _links"}
    C -- "Absent" --> D["Assert absence is valid<br/>or contract bug?"]
    C -- "Present" --> E["Validate href / template<br/>and resolve URI"]
    E --> F{"GET link or operation<br/>defined by contract?"}
    F -- "GET" --> G["GET href, verify<br/>next representation"]
    F -- "Unsafe method" --> H["Verify permissions, payload,<br/>preconditions/idempotency"]
    H --> I["Invoke matching method + href"]
    I --> J["Verify status,<br/>new state and links"]
    G --> J
    J --> K["Continue traversal<br/>or finish scenario"]
```

**A test containing only `assertThat(body._links.self).exists()` is not a traversal test.** It confirms a field exists in JSON, not that the link works, honors permissions, leads to the right resource, or tracks the state machine accurately.

### Do Not Freeze URLs If Reducing Coupling Is the Goal

An overly brittle assertion:

```text
assert confirm.href == "/api/orders/314/confirm"
```

breaks on a valid refactor moving the action URI while honoring the relation contract. A sturdier assertion:

```text
assert order._links.confirm.href is a valid URI reference
follow rel "confirm" with documented POST
assert order becomes CONFIRMED and rel "confirm" disappears
```

Still, **never skip all URL checks**: verify permitted schemes/hosts, ensure no internal hosts leak, confirm the URI resolves and works, stays within the caller's tenant, and contains no secrets.

## 4. Testing with curl: Inspecting Links Without Auto-Following Rels

`curl` is great for inspecting HTTP statuses, headers, and payloads, yet **does not parse `_links` or follow rels**. It follows HTTP redirects with `-L`; that handles **3xx redirects**, **not** JSON link relations.

### Reading Responses and Checking Media Types

```bash
curl -i \
  -H 'Accept: application/hal+json' \
  -H "Authorization: Bearer $TOKEN" \
  'https://api.example.test/api/orders/314'
```

Verify:

- HTTP `200 OK`.
- `Content-Type: application/hal+json` (optionally with valid parameters).
- Body contains `_links.self.href` and `_links.confirm.href` when in `DRAFT`.
- Disallowed rels are absent, such as `ship` for an owner without warehouse permissions.

### Extracting Links with jq

If `jq` is installed:

```bash
curl -fsS \
  -H 'Accept: application/hal+json' \
  -H "Authorization: Bearer $TOKEN" \
  'https://api.example.test/api/orders/314' \
  | jq -r '._links.confirm.href'
```

This **only prints the path**. If extraction yields `null`, treat it as a failure or unavailable action—never run `POST null`. For relative URIs like `/api/orders/314/confirm`, resolve them against the response URI rather than assuming naive string concatenation always works.

### Executing Documented Actions

In a test where **rel `confirm` is known to use POST**:

```bash
curl -i -X POST \
  -H 'Accept: application/hal+json' \
  -H "Authorization: Bearer $TOKEN" \
  'https://api.example.test/api/orders/314/confirm'
```

The second command writes the method explicitly to illustrate execution. In an actual traversal script, **the target URL comes from the `href` extracted in the prior step**, checked for safety and properly resolved—never hardcoding `/confirm` again. Run side-effecting calls strictly in fixture/test environments or when authorized.

**Limits of curl:** no schema awareness, no rel semantics, no state-machine tracking, cannot know whether `POST`/`PATCH` or payloads are needed, and cannot handle `409`/`412` recovery. Scripts or test harnesses handle those.

## 5. HTTPie and Browsers: Handy for Manual Inspection, Not Hypermedia Agents

A similar HTTPie request:

```bash
http GET 'https://api.example.test/api/orders/314' \
  Accept:application/hal+json \
  "Authorization:Bearer $TOKEN"
```

HTTPie formats headers and bodies nicely, yet still does not turn `rel=confirm` into a business `POST`. Browsers render JSON or support extensions, yet HTML anchors trigger **GET**; never attach state-changing URLs to links browsers follow via GET.

Quick comparison:

| Tool | Does Well | Does Not Handle Automatically |
| --- | --- | --- |
| **curl** | HTTP status/headers/body, shell scripts, explicit URL calls. | Parsing HAL rels, understanding actions/transitions. |
| **HTTPie** | Manual requests, readable JSON inspection. | Building rel-driven flows automatically. |
| **Browser** | Following HTML/GET hyperlinks, inspecting network, CORS, and UI. | Executing JSON affordances with arbitrary methods/bodies. |
| **Postman** | Collections, variables, assertions, chained requests. | Automatically discovering and testing whole HAL state graphs. |
| **Swagger UI** | Interactive UI for OpenAPI-described endpoints. | Interpreting runtime `_links` and walking state machines. |
| **REST Assured / MockMvc** | Assertions, integration tests, scripted flows. | Understanding domain rel semantics without test code. |

None of these tools is "wrong" for not auto-navigating hypermedia; they are built for different jobs.

## 6. Postman: Separating Discovery Requests from Execution Requests

Postman works well for **carrying state across chained requests** via collection/environment variables. A test collection can include:

1. `GET order (discover)`: fetch order and save `confirmPath` from `_links.confirm.href`.
2. `POST discovered confirm`: use `confirmPath` extracted from the response with the contracted method.
3. `GET order after confirmation`: verify new status and updated links.
4. `POST confirm again`: test state conflict per contract.
5. Additional cases for roles, states, and pagination.

### 6.1 Post-Response Script for GET Order

In **Scripts → Post-response** (tab names may vary by Postman version), illustrative JavaScript:

```javascript
const body = pm.response.json();

pm.test("Returns HAL in DRAFT status", () => {
  pm.response.to.have.status(200);
  pm.expect(pm.response.headers.get("Content-Type"))
    .to.include("application/hal+json");
  pm.expect(body.status).to.equal("DRAFT");
});

pm.test("Includes self and confirm rels when permitted", () => {
  pm.expect(body._links).to.be.an("object");
  pm.expect(body._links.self.href).to.be.a("string").and.not.empty;
  pm.expect(body._links.confirm.href).to.be.a("string").and.not.empty;
});

const href = body._links && body._links.confirm
  ? body._links.confirm.href : null;

// This test accepts only same-origin API paths; never POST arbitrary URLs.
if (typeof href === "string" && href.startsWith("/api/")) {
  pm.collectionVariables.set("confirmPath", href);
} else {
  pm.collectionVariables.unset("confirmPath");
}
```

The follow-up request uses **POST** and URL:

```text
{{baseUrl}}{{confirmPath}}
```

This assumes `baseUrl=https://api.example.test` and `confirmPath=/api/orders/314/confirm`. **Do not** concatenate this way if links are absolute URLs or relative paths lacking a leading `/`; handle those with proper URI resolution and origin checks. The prefix check here is a **test-scoped safeguard**, not a general URI resolver.

### 6.2 Testing After Confirmation

After `POST`, verify the body and confirm the action disappeared:

```javascript
const body = pm.response.json();

pm.test("Order transitions to CONFIRMED", () => {
  pm.response.to.have.status(200);
  pm.expect(body.status).to.equal("CONFIRMED");
});

pm.test("confirm link no longer appears", () => {
  pm.expect(body._links.self.href).to.be.a("string");
  pm.expect(body._links.confirm).to.be.undefined;
});
```

Reset **fixtures before every run** (or create fresh orders) since confirmation mutates state. Re-running the collection against an already `CONFIRMED` order rightly fails the "DRAFT status" assertion.

### 6.3 Testing Paths and Pagination

For `GET /api/orders?page=1&size=2`, post-response script:

```javascript
const body = pm.response.json();

pm.test("Has next link if hasNext=true", () => {
  pm.expect(body._links.self.href).to.be.a("string");
  if (body.page && body.page.hasNext === true) {
    pm.expect(body._links.next.href).to.be.a("string").and.not.empty;
  }
});

const next = body._links && body._links.next
  ? body._links.next.href : null;

if (typeof next === "string" && next.startsWith("/api/")) {
  pm.collectionVariables.set("nextPath", next);
} else {
  pm.collectionVariables.unset("nextPath");
}
```

This is a skeleton; `page.hasNext` is **this example's contract choice**, not a mandatory HAL property. Before calling response URLs in real workflows, verify syntax, origin, allowed paths, and permissions. Postman **does not infer** page counts, ordering, or `next` semantics without explicit test script logic.

### Limits of Postman

- Collection Runner executes **predefined requests** rather than turning arbitrary discovered rels into requests dynamically.
- Scripts must encode each rel's method, payload, permissions, and expected status.
- Collection variables can persist across runs if not cleared; **stale URLs** invalidate tests.
- Automatically invoking side-effecting links mutates data; never blindly "follow all links."
- Absolute links, relative paths, URI templates, redirects, and CORS each need explicit handling.

## 7. REST Assured: Dynamic Navigation Integration Tests in Java

For automated CI runs, REST Assured handles HTTP requests, JSON extraction, and assertions cleanly. Example using **JUnit 5 + Spring Boot Test + REST Assured + AssertJ** on a random server port.

Assume each test sets up its own `DRAFT` order fixture and endpoints accept appropriate test auth headers (omitted here to spotlight traversal). Production test suites must include auth and isolated setup/teardown instead of sharing a fixed ID 314.

```java
import io.restassured.response.Response;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import java.net.URI;

import static io.restassured.RestAssured.given;
import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHypermediaTraversalIT {
    @LocalServerPort int port;

    @Test
    void followConfirmLink_thenLinkDisappears() {
        long orderId = createDraftOrderFixture(); // provided by test setup
        URI base = URI.create("http://localhost:" + port + "/");

        Response initial = given()
            .accept("application/hal+json")
            .get(base.resolve("/api/orders/" + orderId))
            .then()
            .statusCode(200)
            .extract().response();

        assertThat(initial.contentType()).contains("application/hal+json");
        assertThat(initial.jsonPath().getString("status")).isEqualTo("DRAFT");

        String confirmHref =
            initial.jsonPath().getString("_links.confirm.href");
        assertThat(confirmHref).isNotBlank();

        URI action = base.resolve(confirmHref);
        assertThat(action.getScheme()).isEqualTo("http");
        assertThat(action.getHost()).isEqualTo("localhost");
        assertThat(action.getPort()).isEqualTo(port);

        // Method POST is known from the "confirm" relation contract.
        given()
            .accept("application/hal+json")
            .post(action)
            .then()
            .statusCode(200);

        Response after = given()
            .accept("application/hal+json")
            .get(base.resolve("/api/orders/" + orderId))
            .then()
            .statusCode(200)
            .extract().response();

        assertThat(after.jsonPath().getString("status"))
            .isEqualTo("CONFIRMED");
        assertThat(after.jsonPath().getString("_links.confirm.href"))
            .isNull();
        assertThat(after.jsonPath().getString("_links.self.href"))
            .isNotBlank();
    }

    private long createDraftOrderFixture() {
        // Seed order in fixture or via test API; snippet will not run
        // until wired to the project's data setup.
        throw new UnsupportedOperationException("Provide a test fixture");
    }
}
```

**Value of this test:** the action URL is not hardcoded; it is discovered via `rel=confirm`. The test still supplies **POST semantics** because HAL omits methods. Asserting origin/port prevents tests from POSTing to untrusted URLs; other environments need matching allowlists.

**Limitations to remember:**

- This code **illustrates an integration-test pattern** and requires fixtures, auth, and project dependencies to run.
- Behind proxies with custom domains/ports, test absolute/relative URIs against the real entry point instead of assuming localhost.
- If `confirm` is missing due to token permissions or non-`DRAFT` state, tests must account for context instead of blindly assuming a server bug.
- Clients should follow `self.href` to reload rather than building paths; the snippet used the fixture URI only to bootstrap the test case.
- Links can turn stale after receipt: traversal suites also need concurrency, `409`, `404`, and HTTP precondition tests where supported.

### Testing Pagination via rel next Instead of Incrementing Page

```java
Response first = given().accept("application/hal+json")
    .get(base.resolve("/api/orders?page=1&size=2"))
    .then().statusCode(200).extract().response();

String nextHref = first.jsonPath().getString("_links.next.href");
assertThat(nextHref).isNotBlank();

URI next = base.resolve(nextHref);
assertThat(next.getHost()).isEqualTo("localhost");

Response second = given().accept("application/hal+json")
    .get(next)
    .then().statusCode(200).extract().response();

assertThat(second.jsonPath().getList("_embedded.orders"))
    .isNotNull();
```

Real tests need enough seeded data, verify preserved filters/sorting, check zero duplicate IDs on **static** datasets, and verify final-page handling. `_embedded.orders` is this HAL example's key, not a universal fixed property name.

## 8. Spring MockMvc/Spring HATEOAS: Testing from the Server Side

Full HTTP traversal exercises more network layers; **MockMvc** quickly verifies controllers and JSON responses without opening TCP sockets. Spring HATEOAS helps build `EntityModel`, `CollectionModel`, `PagedModel`, and relation links.

### Controller Returning Navigational Representations

The condensed snippet illustrates the pattern (real apps need Spring wiring, imports, services/domain types, and security):

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.*;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.*;

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    EntityModel<OrderDto> get(@PathVariable long id) {
        OrderDto order = service.getForAuthorizedCaller(id);

        EntityModel<OrderDto> model = EntityModel.of(
            order,
            linkTo(methodOn(OrderController.class).get(id)).withSelfRel()
        );

        model.add(Link.of("/api/orders/" + id + "/items", "items"));

        if (order.status() == OrderStatus.DRAFT
                && service.currentCallerCanConfirm(order)) {
            model.add(
                Link.of("/api/orders/" + id + "/confirm", "confirm")
            );
        }

        if (service.currentCallerCanCancel(order)) {
            model.add(
                Link.of("/api/orders/" + id + "/cancel", "cancel")
            );
        }

        return model;
    }
}
```

Link conditions **surface feasible choices** in responses. `POST /api/orders/{id}/confirm` must still enforce authorization and state **upon receiving requests**, because data or roles can change after GET.

Behind reverse proxies or load balancers, verify self-link generation against host/scheme/forwarded header settings. Misconfigurations can emit `http://internal-host:8080` instead of public URIs, breaking traversal or leaking internal topology. Never trust `Forwarded`/`X-Forwarded-*` headers from untrusted clients.

### MockMvc Test for Conditional Rel Visibility

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderLinksMvcIT {
    @Autowired MockMvc mvc;

    @Test
    void draftOrderExposesConfirmLinkToAuthorizedCaller() throws Exception {
        long id = createAuthorizedDraftFixture();

        mvc.perform(get("/api/orders/{id}", id)
                .accept("application/hal+json"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.parseMediaType("application/hal+json")))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.confirm.href").exists());
    }

    @Test
    void shippedOrderDoesNotExposeCancel() throws Exception {
        long id = createAuthorizedShippedFixture();

        mvc.perform(get("/api/orders/{id}", id)
                .accept("application/hal+json"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.cancel").doesNotExist());
    }

    private long createAuthorizedDraftFixture() {
        throw new UnsupportedOperationException("Connect test fixture");
    }

    private long createAuthorizedShippedFixture() {
        throw new UnsupportedOperationException("Connect test fixture");
    }
}
```

**Note:** the snippet uses `MediaType.parseMediaType("application/hal+json")` to satisfy MockMvc's type expectations. Running it requires real fixtures and authentication setup.

MockMvc integrates with Spring Security test helpers to simulate roles. Still, controller tests never prove links survive gateways or reverse proxies; keep at least one **end-to-end traversal test** in a deployment-like environment.

## 9. Relative URIs, URI Templates, and Pagination Links

Hypermedia tests often fail if they assume every `href` is an absolute URL. Real responses can emit:

| Form | Example | Interpretation |
| --- | --- | --- |
| Absolute URI | `https://api.example.test/api/orders/314` | Explicit scheme and authority. |
| Origin-relative path | `/api/orders/314` | Resolve against base URI's scheme/host. |
| Relative path | `../orders/314` | Resolve relative to current representation URI path. |
| Query-relative reference | `?page=2&size=20` | Keep path and replace query per URI rules. |
| URI template | `/api/orders{?status,page,size}` | **Not yet a callable URI**: expand variables per template syntax first. |

Clients must use compliant URI resolvers and template expanders instead of `baseUrl + href` concatenation everywhere. For example, if a response came from `https://api.example.test/api/orders?page=1`, an href `?page=2` resolves to the **same path** with the new query, not `https://api.example.test?page=2`.

### HAL Templated Link

```json
{
  "_links": {
    "self": { "href": "/api/orders" },
    "search": {
      "href": "/api/orders{?status,page,size}",
      "templated": true
    }
  }
}
```

Clients must know:

- `search` represents search capability; query parameter meanings follow profile/contract.
- `templated: true` signals **URI Template expansion** before calling; never send literal `{? ... }`.
- Disallowed variables or oversized limits must be validated server-side.
- Changing filters/sorting invalidates old cursors/next links; tests must verify tokens/links match the active slice.

### Testing Pagination Based on rel next

Collection response example:

```http
GET /api/orders?status=CONFIRMED&page=1&size=2 HTTP/1.1
Accept: application/hal+json
```

```json
{
  "_embedded": {
    "orders": [
      {"id": 314, "status": "CONFIRMED"},
      {"id": 312, "status": "CONFIRMED"}
    ]
  },
  "_links": {
    "self": {
      "href": "/api/orders?status=CONFIRMED&page=1&size=2"
    },
    "next": {
      "href": "/api/orders?status=CONFIRMED&page=2&size=2"
    }
  },
  "page": {
    "size": 2,
    "number": 1,
    "hasNext": true
  }
}
```

A proper test:

1. Reads `_links.next.href` from the response, **never incrementing page manually** when testing navigation.
2. Resolves the URI and GETs that URL.
3. Confirms every item on the next page still has `status=CONFIRMED` and belongs to the right tenant.
4. Confirms `next` is omitted on the final page per contract.
5. On a **static** dataset, verifies zero duplicate IDs, stable ordering, and item count ≤ `size`.
6. On a **mutating** dataset, notes that offset/page pagination can still skip or duplicate rows despite hypermedia `next`; strong consistency requires cursors/keysets or snapshots.

`next` spares clients from building URLs, yet **does not cure database pagination performance or consistency trade-offs**.

## 10. OpenAPI and Swagger UI: Static Specs vs. Runtime Hypermedia

OpenAPI describes routes, methods, parameters, request/response schemas, and security. **Swagger UI** renders those operations so developers can try endpoints interactively. Hypermedia delivers **links inside actual runtime representations** tailored to state and permissions.

They complement each other without replacing one another:

| Aspect | OpenAPI / Swagger UI | Runtime Hypermedia |
| --- | --- | --- |
| Endpoint, method, schema catalog | Strong | Need not list all operations at once. |
| Discovering links from current resource | Can describe link schemas, yet standard UIs do not auto-walk graphs. | Core goal of link relations. |
| Links appearing/hiding by order state | Can document rules and examples. | Server emits exact links matching current state. |
| Request body types & validation | Documented explicitly via schemas. | Only when affordance formats or profiles support it. |
| Running multi-step flows automatically | Requires collections/test harnesses or extra tooling. | Clients still need traversal code and rel contracts. |
| Versioning / client generation | Supported per spec. | Reduces URL coupling within designed boundaries without eliminating contracts. |

### Is the OpenAPI Links Object the Same as `_links`?

OpenAPI supports a **Links Object** describing design-time links from a response to follow-up operations—such as passing a created order ID to `getOrder`. This is **specification metadata**, not automatically emitted as `_links` in JSON responses, and Swagger UI will not act as a rel-following hypermedia agent.

Illustrative OpenAPI snippet:

```yaml
paths:
  /api/orders:
    post:
      operationId: createOrder
      responses:
        '201':
          description: Order created
          links:
            GetCreatedOrder:
              operationId: getOrder
              parameters:
                id: '$response.body#/id'
  /api/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: integer, format: int64 }
      responses:
        '200':
          description: Order representation
          content:
            application/hal+json:
              schema: { type: object }
```

This is a condensed sample showing operation relationships; production specs need concrete schemas, security, error responses, and rel profiles. For genuine client traversal, **runtime responses** must emit links or clients need another discovery contract.

**Never test hypermedia merely by opening Swagger UI and clicking "Try it out" on known endpoints.** That proves an endpoint responds, not that clients can discover it from an earlier representation.

## 11. Not Every Hypermedia Format Expresses Actions the Same Way

### HAL

HAL uses `_links` and `_embedded` to link/embed resources. Example:

```json
{
  "status": "DRAFT",
  "_links": {
    "self": {"href": "/api/orders/314"},
    "confirm": {"href": "/api/orders/314/confirm"}
  }
}
```

HAL **does not directly specify HTTP methods or request bodies for `confirm`**. Clients need rel contracts or complementary affordances. This is a key limit for automated tools: generic tools cannot safely deduce from `href` alone that `confirm` requires `POST`.

### HAL-FORMS

HAL-FORMS adds form templates describing methods, targets, and input properties. Condensed example:

```json
{
  "_links": {
    "self": {"href": "/api/orders/314"}
  },
  "_templates": {
    "confirm": {
      "method": "POST",
      "target": "/api/orders/314/confirm"
    }
  }
}
```

A HAL-FORMS-aware client gets richer request metadata, yet still needs auth rules, business action semantics, validation, and error handling—and must never run unsafe methods simply because a template exists.

### Siren

Siren defines `entities`, `links`, and `actions`. Minimal example:

```json
{
  "class": ["order"],
  "properties": {"id":314,"status":"DRAFT"},
  "links": [{"rel":["self"],"href":"/api/orders/314"}],
  "actions": [
    {
      "name":"confirm",
      "method":"POST",
      "href":"/api/orders/314/confirm"
    }
  ]
}
```

Siren expresses methods more explicitly than plain HAL. Test harnesses must still understand **Siren schemas** and permission/state rules.

### JSON:API and Link Headers

JSON:API defines `links`, relationships, and resource shapes under its own spec; **never assume** HAL's `_links` structure will appear. HTTP supports Web Linking via headers:

```http
Link: </api/orders/314>; rel="self"
Link: </api/orders/314/items>; rel="items"
```

Link headers and JSON body links may coexist or appear separately per contract. Tests must know **where to locate rels and how to parse each source**.

| Format | Contains Links? | Describes Method/Input in Representation? | Testing Implication |
| --- | --- | --- | --- |
| HAL | Yes, via `_links`. | Not a core capability of HAL links. | Needs action contract/profile. |
| HAL-FORMS | Yes, paired with `_templates`. | Can describe action templates. | Test method, target, fields/required. |
| Siren | Has `links` and `actions`. | Actions include method, fields. | Test state-dependent actions. |
| JSON:API | Has `links` per its own spec. | Does not use HAL-FORMS/Siren action blocks. | Test against JSON:API media type/schema. |
| HTTP Link header | Yes, via headers. | Link relations do not dictate methods/bodies. | Parse headers and follow rel semantics. |

**There is no single shared JSON property across all "REST hypermedia."** Every client and test suite must target a concrete format and version.

## 12. Security Testing: Links Are Not Access Permissions

Hiding `ship` from ordinary users prevents UIs from suggesting invalid operations. Yet any caller can guess or bookmark old URLs. Therefore:

- **Authorization runs at the target endpoint**; never treat "missing link" as sole protection.
- **Authentication/authorization applies to every GET/POST/PATCH/DELETE**, even for previously advertised links.
- Servers must never emit absolute links pointing to internal domains, admin zones, or other tenants' resources outside policy.
- When clients follow untrusted links, prevent **SSRF/open redirects/malicious hosts**. Any test harness sending credentials/POSTs via links must restrict schemes and origin allowlists.
- Avoid placing access tokens, passwords, secrets, or sensitive data in href query strings whenever possible.
- URI template expansion must properly encode and validate inputs; never interpolate raw variables into URLs enabling injection.
- Configure CORS properly for browser policies; **CORS never replaces authorization**.

### Mandatory Test: Link Hidden, Yet Direct URL Still Rejected

```text
Given: ordinary user can view a CONFIRMED order but cannot ship it.
When:  GET order.
Then:  response omits rel "ship".

When:  that user POSTs directly to the known ship URI.
Then:  403 Forbidden (or 404 per concealment policy).
       Order stays CONFIRMED, unshipped.
```

**Only the second test proves access control.** Testing solely that `ship` is absent is insufficient.

### Testing Untrusted-Origin Links

```text
Given: HAL response contains rel "confirm" -> "https://untrusted.test/action".
When:  client/harness processes href.
Then:  reject unsafe action traversal;
       never forward Authorization header/tokens outside origin allowlist.
```

Whether clients follow external links is a product choice (e.g., valid documentation or partner redirects). Even then, **unsafe operations** and credentials demand stricter rules than public read links.

## 13. Stale Links, Concurrency, and Post-Navigation Error Behavior

A client may read a `DRAFT` order at 10:00 and see `confirm`, then another staff member cancels it at 10:01. An issued link **never guarantees the action will still succeed** when invoked.

```mermaid
sequenceDiagram
    participant A as Client A
    participant S as API
    participant B as Client B
    A->>S: GET /orders/314
    S-->>A: DRAFT + confirm rel
    B->>S: POST cancel rel
    S-->>B: CANCELLED
    A->>S: POST href from stale confirm rel
    S-->>A: 409 Conflict (order state)
    A->>S: GET self rel
    S-->>A: CANCELLED, confirm absent
```

**Rule:** servers always re-verify state and permissions at **operation processing time**. Tests must confirm final state and zero unintended side effects.

Scenarios to test:

| Scenario | Expected Outcome per Contract | Verification Point |
| --- | --- | --- |
| Link removed after valid state transition. | Fresh representation omits old action rel. | State and link graph accurate. |
| Client uses stale link after state change. | `409` or domain-appropriate error. | Invalid action not executed. |
| Client sends `If-Match` with stale validator. | `412 Precondition Failed` on HTTP precondition mismatch. | Newer changes not overwritten. |
| Endpoint requires `If-Match` and client omits it. | `428 Precondition Required` per API policy. | Clear guidance on obtaining validator. |
| Resource deleted after link issued. | `404`/`410` or contracted code. | Client has refresh/recovery flow. |
| User permissions revoked after receiving link. | `401`/`403` or `404` per security policy. | No data leak or unauthorized execution. |
| `POST` action retried after timeout. | Matches idempotency contract; no duplicate side effects. | Idempotency keys / transaction boundaries. |

Never conflate **HTTP conditional requests** with "the link still exists." When protecting write actions against lost updates with `If-Match`, align target URIs, validators, and HTTP target semantics rather than blindly copying another resource's ETag onto an action endpoint assuming it works automatically.

## 14. Content Negotiation, Caching, and Proxies Can Break Traversal

Hypermedia relies on the **returned representation**, so media types, gateways, and caches directly affect what links clients see.

### Choosing Media Type

When requesting HAL:

```http
GET /api/orders/314 HTTP/1.1
Accept: application/hal+json
```

The server should return a HAL representation with matching `Content-Type` or handle negotiation per contract. If the server returns flat JSON without `_links` for `Accept: application/json`, traversal tests expecting HAL must send the proper `Accept` header rather than treating missing links on a plain JSON variant as a surprise bug.

### Caching and Permission/State Link Shifts

A cached `DRAFT` response can keep advertising `confirm` after cancellation. Link relations alone cannot fix that; target endpoints must verify state. For private data:

- Apply appropriate `Cache-Control`; `no-store` is the cautious choice for sensitive/volatile examples.
- When caching is enabled, cache keys and validators must reflect user/tenant scope, queries, representation variants, and mutations.
- ETags/conditional GETs save bandwidth yet require validators matching the served representation.
- When emitting absolute URIs, proxies must supply trusted public hosts/schemes; never trust client-spoofed forwarding headers.

### Gateway Verification Checklist

| Check | How to Detect |
| --- | --- |
| Gateway path rewrites corrupt emitted `href`s. | Compare links against external base URL and follow actual links in staging. |
| Responses emit absolute URLs with internal hostnames. | Assert scheme/host against public allowlist; audit forwarded-header config. |
| Proxy strips `Link` or `Location` headers. | Diff headers before and after gateway in controlled environments. |
| Cache serves links from another role/tenant. | Test multiple principals across warm/cold caches; verify `Cache-Control`/`Vary`. |
| `ETag` stays static when state-driven links change. | Exercise conditional GET across state transitions. |
| CDN/proxy rewrites `Content-Type` improperly. | Verify media types at external endpoints, not just MockMvc. |

**Hypermedia does not replace monitoring or internal service discovery.** It expresses choices and resources at HTTP boundaries; transport, security, and consistency still require dedicated engineering and testing.

## 15. Building a Multi-Layer Test Suite and Operational Metrics

A practical test strategy spans multiple layers:

| Test Layer | Typical Tools | Focus |
| --- | --- | --- |
| Unit / assembler | JUnit, Spring HATEOAS models | State/role-to-rel mapping, URI templates, rel naming. |
| MVC integration | Spring MockMvc / WebTestClient | Media types, JSON `_links`/`_templates`, statuses, auth, negative cases. |
| API integration | REST Assured / HTTP clients | Following real rels, action semantics, state updates, errors, pagination. |
| Collection / manual | Postman, curl, HTTPie | Contract exploration and demonstrating links in test environments. |
| Contract / schema | OpenAPI validators, JSON Schema, custom rel assertions | Response shapes, known rels, method/payload contracts, backward compatibility. |
| E2E / staging | HTTP client through public gateway | Proxy URLs, auth, routing, caching, browser CORS if applicable, rate limits. |

### Anti-Flakiness Rules

- Isolate fixtures per test; never share one mutable order across concurrent tests.
- Check initial state before expecting a rel; never assume `confirm` exists on arbitrary orders.
- In pagination tests, keep seed data stable or use snapshots/writer-free fixtures for completeness checks.
- Assert **link semantics** (rel, valid target, successful follow) instead of every literal byte of an href unless that URL is a public fixed contract.
- Never run unsafe actions automatically outside test/staging; use controlled, resettable environments.
- Separate link-graph tests from detailed validation tests so failures pinpoint root causes quickly.
- Attach correlation IDs across multi-step traversal requests to trace exactly where chains fail.

### Operational Metrics Worth Tracking

- Rate of responses missing expected rels by status/state/role.
- Rate of emitted links yielding `404`, `405`, or invalid origins when followed.
- Rate of link-based actions hitting `409`/`412` due to concurrent edits—normal in high-concurrency systems, yet spikes warrant investigation.
- URI template expansion failures, invalid cursors, failed pagination traversals.
- Multi-step journey p95 latency, not solely single-endpoint p95.
- Authorization denials when replaying stale or shared links.
- Client distribution across relation versions during API evolution.

Never put order IDs or user IDs into metric labels; use controlled logs/traces to debug individual requests. Avoid classifying every workflow `4xx` as a server failure; separate expected domain rejections from contract bugs.

## 16. Core Limits and Pragmatic Design Choices

Hypermedia pays off when clients adapt to dynamic states, rich workflows, and evolving URLs. Be candid about its limits:

1. **Does not create domain understanding on its own.** Clients must still understand what `confirm` means and whether the user intends to invoke it.
2. **Links do not necessarily describe methods or bodies.** Plain HAL cannot tell a generic client safely whether to use `GET`, `POST`, `PATCH`, or `DELETE`.
3. **Not every tool is a hypermedia client.** Postman and REST Assured need test scripts/code; Swagger UI targets OpenAPI operations; curl is strictly an HTTP client.
4. **Does not replace schemas, auth, versioning, or idempotency.** A link can be followed and validly rejected due to revoked permissions or changed state.
5. **Does not guarantee performance or consistency.** Multi-step traversal adds round-trips; pagination and caching retain their own constraints.
6. **Does not make stable URIs irrelevant.** Entry points, relation semantics, media types, and contracts remain dependencies to govern.
7. **Has implementation cost.** Servers emit state/role-aware links; clients implement parsing/traversal; tests need fixtures and negative suites.
8. **Should not be forced onto every endpoint.** Simple CRUD or tightly controlled internal clients often work more effectively with OpenAPI + stable URLs.
9. **Link relations need durable contracts.** Renaming `confirm` to `approve` breaks rel-following clients even if URLs stay identical.
10. **Not every link should be followed automatically.** Especially avoid auto-submitting unsafe methods, credentials, or sensitive payloads to unverified hrefs.

### How Much Hypermedia Should You Adopt?

| Context | Pragmatic Choice |
| --- | --- |
| Simple CRUD with few states; one team owns client and server. | Clear OpenAPI + API contracts; optionally `self`/pagination links where helpful. |
| Multi-state workflows with multi-platform clients. | State-driven link relations, traversal tests, rel profiles, and error contracts. |
| Clients needing dynamic form/action generation. | Evaluate HAL-FORMS/Siren or other affordance formats, checking library and toolchain support. |
| Public APIs needing URI evolution with minimal client breakage. | Prioritize stable rels, discoverable entry points, contract tests, and relation versioning. |
| Exports/batches needing consistent full datasets. | Snapshots/export jobs; never assume `next` links guarantee full consistency. |

**The selection criterion is not "more `_links` equals more RESTful."** Design pays off when links help clients complete journeys cleanly, reduce hardcoded navigation, and uphold state, security, and business correctness.

## 17. Practice Exercise: Testing a Hypermedia Workflow

You are tasked with testing a `refund request` API. Resource states:

- `REQUESTED`: customer can cancel; reviewer staff can approve or reject.
- `APPROVED`: payout processing starts; customer can no longer cancel.
- `REJECTED`: no approval actions remain.
- `COMPLETED`: refunded; only read/audit links remain.

Suppose `GET /api/refunds/77` in `REQUESTED` as a reviewer returns:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": 77,
  "status": "REQUESTED",
  "_links": {
    "self": {"href": "/api/refunds/77"},
    "approve": {"href": "/api/refunds/77/approve"},
    "reject": {"href": "/api/refunds/77/reject"}
  }
}
```

**Exercise business contract:** `approve` and `reject` use `POST` with authentication/authorization; after `approve`, the resource becomes `APPROVED` and `approve`/`reject` rels disappear. Callers lacking reviewer permission cannot execute them even if they guess the URIs.

### Part A — Design Test Cases

1. Build a link-visibility table across `REQUESTED`, `APPROVED`, `REJECTED`, `COMPLETED` and across customer vs. reviewer roles.
2. Write a curl command fetching the representation and identify which tool is needed to extract `_links.approve.href`.
3. Write a Postman post-response script saving `approvePath` while refusing to POST to external hosts.
4. Write a REST Assured test reading rel `approve`, sending `POST`, asserting `APPROVED`, and verifying the links vanish.
5. Write a negative test calling the old approve URL after state transition; what status do you expect and why?
6. Write a negative test sending a direct `POST` with an unauthorized token; verify state remains unchanged.
7. If `approve` is only a HAL link, how do clients know it requires `POST`? Name two solutions for expressing actions.
8. An API returns rel `next` while new rows are inserted continuously: what tests distinguish valid URL traversal from result-set completeness?

### Part B — Switching Formats

Switch the representation from HAL to Siren and add an action:

```json
{
  "name": "approve",
  "method": "POST",
  "href": "/api/refunds/77/approve"
}
```

Compare how assertions change: replacing `_links.approve.href` with filtering `actions[]` by `name=approve`, plus asserting `method=POST` in the body. Check whether Postman or Swagger UI **automatically walks this action without custom scripts or code**.

### Part C — Real-World Race Scenario

One reviewer reads a `REQUESTED` refund and sees `approve`; meanwhile, another reviewer calls `reject`. The first reviewer clicks approve in their stale UI. Pick the right response status, refresh strategy, double-execution safeguard, and user message.

### Suggested Answers and Completion Criteria

| Question | Guidance |
| --- | --- |
| Links by state | `REQUESTED` includes approve/reject for reviewers; `APPROVED`/`REJECTED`/`COMPLETED` omit both per contract; `self` remains for authorized readers. |
| curl | `curl -i` inspects response; `jq` or another parser extracts `_links.approve.href`; never infers method. |
| Postman | Script extracts `href`, validates prefix/scheme/origin, saves variable; separate POST request uses that variable. |
| REST Assured | GET → read rel → resolve URI → POST → GET self → assert new state and rel absence. |
| Stale link | `409 Conflict` when state forbids approving, or `412` on HTTP precondition mismatch per contract; never issue an invalid refund. |
| Unauthorized | `403` or `404` per concealment policy; no state mutation. |
| Method | Document relation profile/OpenAPI contract, or use affordance formats like HAL-FORMS/Siren. |
| Pagination | Testing `next` link mechanics differs from testing zero skips/duplicates during concurrent writes; strong requirements need cursors/snapshots. |

A **passing** solution includes at least one traversal test **following a dynamic `href`**, one valid state transition, one negative permission test, and one negative stale-link test. A **strong** solution also distinguishes tool limitations, validates origins, handles URI templates/media types, and explains why link presence/absence never solely determines execution eligibility.

## 18. Final Checklist

- [ ] Entry point, media types, rels, and action semantics are published.
- [ ] Clients distinguish relative URIs, absolute URIs, and URI templates.
- [ ] Representation tests check `_links`/`actions` against the chosen format without confusing HAL with Siren/JSON:API.
- [ ] At least one test **follows a rel** to the next resource/action without hardcoding full target URLs.
- [ ] Unsafe actions specify methods/bodies/idempotency/validators; never auto-POST arbitrary links.
- [ ] State transition tests verify rels appear and disappear with actual state.
- [ ] Security tests exercise **target endpoints** directly even when links are hidden; prevent credential leaks via external hrefs.
- [ ] Tests cover stale links, state conflicts, revoked permissions, and deleted resources.
- [ ] Pagination tests follow `next`, preserve filters/sorts, and separate link traversal from snapshot consistency.
- [ ] Tests through proxies/gateways verify hosts, schemes, headers, media types, and caching.
- [ ] OpenAPI/Swagger UI, Postman, curl, and REST Assured are used according to their real capabilities without claiming automatic graph discovery.
- [ ] CI contract tests use isolated fixtures, negative cases, and sufficient logging for failure tracing.

**Conclusion:** Testing hypermedia does not stop at verifying `_links` is present in responses. Real value comes when clients **discover relations from the current resource, follow links accurately, invoke valid actions, and verify subsequent state and access controls**. Common HTTP tools assist individual parts of this workflow; reliable automated traversal still requires **rel contracts, parsers, test logic, and solid security/domain safeguards**.
