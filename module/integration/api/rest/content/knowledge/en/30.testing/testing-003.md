# REST Assured for Testing the HTTP Interface

## 1. Why Test from the HTTP Side?

In the **INTEGRATION_API_REST** module, designing a REST API is not just about returning valid JSON. An endpoint must conform to **resources/URIs, HTTP methods, status codes, headers, data contracts, authentication, authorization, caching, idempotency, pagination, and error handling**. Tests that merely call service methods cannot prove these properties are enforced at the HTTP boundary.

**REST Assured** is a Java library for sending HTTP requests and asserting responses using a behavior-style syntax:

~~~java
given()
    .accept(ContentType.JSON)
.when()
    .get("/api/v1/products/{id}", productId)
.then()
    .statusCode(200)
    .contentType(ContentType.JSON)
    .body("id", equalTo(productId));
~~~

A good test answers: **Given a specific request, identity, and initial data state, what HTTP response must the API emit, and which side effects must or must not occur?**

**Lesson objectives:**

1. Configure REST Assured with **JUnit 5** and a Spring Boot test server running real HTTP.
2. Write tests in **Given–When–Then** style, reusing request/response specifications without leaking state across tests.
3. Verify **status, Content-Type, Location, ETag, Cache-Control, JSON body, schema, pagination, and Problem Details**.
4. Test real authentication/authorization, including **BOLA/IDOR**, multi-tenancy, and mass assignment.
5. Verify HTTP semantics for **POST, PATCH/If-Match, idempotency, 304, 429**, and error requests.
6. Design fixtures, DB isolation, local/CI execution, and distinguish unit, integration, contract, and end-to-end tests.
7. Build a REST test suite covering positive, negative, security, and concurrency cases.

**Scope:** examples use Java 17+, Spring Boot 3, Spring Security, JUnit Jupiter, and REST Assured 5.x. Application classes in examples (repositories, Product DTOs, token fixtures) represent hypothetical contracts for learners to implement, not pre-existing project code. Illustrative dependency versions are not claimed to be the latest releases.

## 2. Where Does REST Assured Fit in a Testing Strategy?

| Testing Level | Boundary | Strengths | Limitations |
| --- | --- | --- | --- |
| **Unit test** | Method/service in JVM | Fast logic checks, easy isolation | Does not test HTTP serialization/filters |
| **MockMvc** | Spring MVC with mock servlet request | Tests routes, validation, filters, handlers | Opens no real TCP socket; tests no ingress/proxy |
| **REST Assured + RANDOM_PORT** | HTTP to embedded Spring server | Tests HTTP stack, status, headers, JSON, and security filters | Does not test production gateway/load balancer |
| **REST Assured against deployed env** | HTTP via gateway/ingress | Tests rewrites, CORS, TLS, auth, and headers on public path | Slower, depends on infrastructure and data |
| **Consumer-driven contract / OpenAPI validation** | Compares contract between client/provider | Catches schema/semantic drift | Does not replace authorization tests on real data |

**REST Assured is an HTTP test client**, not a framework replacing Spring Security or the database. It sends requests like an external client and asserts results. If a test setup uses **mock services returning canned responses**, REST Assured still only proves the HTTP layer in front of the mock, not the real service or DB.

For example, a suite can run under **SpringBootTest(webEnvironment = RANDOM_PORT)** with a test DB and tokens signed by a test issuer, followed by a few REST Assured smoke tests through the staging gateway. The same request spec concept can be reused, but hosts, data, and credentials must be managed separately.

## 3. API Contract Used Throughout the Lesson

Assume a multi-tenant Catalog API with these endpoints:

| Operation | Typical Contract |
| --- | --- |
| **GET /api/v1/products/{id}** | 200 JSON + ETag; 404 when missing or hidden |
| **GET /api/v1/products?limit=20&cursor=...** | 200, items + nextCursor, bounded limit |
| **POST /api/v1/products** | 201 Created + Location, rejects tenantId/client-owned fields |
| **PATCH /api/v1/products/{id}** | Requires If-Match, success 200/204 per contract; stale 412 |
| **GET with If-None-Match** | 304 if current representation matches validator |
| **Request missing token** | 401 + appropriate WWW-Authenticate |
| **Token lacking scope** | 403 or 404 per non-disclosure policy |
| **Validation error** | 400 or 422 per API contract, Problem Details |
| **Quota exceeded** | 429, optionally with Retry-After |

Example successful JSON exchange:

~~~http
GET /api/v1/products/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-v7"
Cache-Control: private, no-store

{
  "id": "11111111-1111-4111-8111-111111111111",
  "sku": "KB-001",
  "name": "Mechanical Keyboard",
  "priceMinor": 2590000,
  "currency": "VND"
}
~~~

**Product ID, ETag, tenant, and price** belong to fixtures; never hardcode a DB-generated random ID if the test does not control it. Decide upfront whether the API uses **404 to hide cross-tenant resources** or **403** when the caller is allowed to know the resource exists.

## 4. Installing Dependencies and Project Structure

Maven example with Spring Boot 3 managing dependency versions via BOM/parent, JUnit 5 from **spring-boot-starter-test**, REST Assured, and JSON schema validator in **test scope**:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>io.rest-assured</groupId>
    <artifactId>rest-assured</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>io.rest-assured</groupId>
    <artifactId>json-schema-validator</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

**If your project's BOM/parent does not manage a given artifact's version**, declare a **compatible** version explicitly or add dependency management rather than copying XML and assuming Maven always resolves it. Keep REST Assured modules aligned on the same version and verify Java/JUnit compatibility against your project runtime. In particular, inspect the dependency tree when multiple Groovy/JSONPath versions exist on the test classpath.

REST Assured primarily uses:

- **io.restassured.RestAssured**: entry point for **given/when/then**.
- **io.restassured.builder.RequestSpecBuilder**: standardizes base URI, port, headers, and filters.
- **io.restassured.builder.ResponseSpecBuilder**: shared assertions across responses.
- **org.hamcrest.Matchers**: **equalTo, hasSize, notNullValue, greaterThan**.
- **io.restassured.path.json.JsonPath**: extracts JSON using path expressions.
- **io.restassured.module.jsv.JsonSchemaValidator**: validates JSON Schema per module capability/version.

**Organizing tests:** separate **test fixtures**, **HTTP specifications**, **positive tests**, **security-negative tests**, **contract/schema tests**, and **performance/load tests**. REST Assured is not a dedicated load-testing tool; use specialized tools for high-throughput testing while reusing test expectations.

## 5. First Test Running Against an Embedded HTTP Server

No separate WAR deployment is needed: **@SpringBootTest(webEnvironment = RANDOM_PORT)** starts the application on a random HTTP port. Tests use **@LocalServerPort** to target that port.

~~~java
import io.restassured.builder.RequestSpecBuilder;
import io.restassured.specification.RequestSpecification;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static io.restassured.RestAssured.given;
import static io.restassured.http.ContentType.JSON;
import static org.hamcrest.Matchers.equalTo;
import static org.springframework.boot.test.context.SpringBootTest.WebEnvironment.RANDOM_PORT;

@SpringBootTest(webEnvironment = RANDOM_PORT)
class ProductHttpIT {

    @LocalServerPort
    int port;

    @Autowired
    TestTokenFactory tokens;

    private RequestSpecification api() {
        return new RequestSpecBuilder()
            .setBaseUri("http://localhost")
            .setPort(port)
            .setBasePath("/api/v1")
            .setAccept(JSON)
            .build();
    }

    @Test
    void getProductReturnsExpectedJson() {
        String productId =
            "11111111-1111-4111-8111-111111111111";
        String token = tokens.forTenantReader("tenant-a");

        given()
            .spec(api())
            .auth().oauth2(token)
        .when()
            .get("/products/{id}", productId)
        .then()
            .statusCode(200)
            .contentType(JSON)
            .body("id", equalTo(productId))
            .body("sku", equalTo("KB-001"))
            .body("currency", equalTo("VND"));
    }
}
~~~

**TestTokenFactory** is an illustrative fixture generating test tokens **properly verified by the test app's Spring Security Resource Server** (issuer, audience, signature, expiry, scopes, and tenant claim). Never attach an arbitrary token and disable authentication filters just to pass tests. The product fixture must be seeded with that ID or created via an authorized setup API.

**Why use RequestSpecBuilder instead of static RestAssured.port?** REST Assured holds global mutable state like baseURI/port, which causes interference when running multiple classes or tests in parallel. Per-test/context specs prevent configuration leaks and work cleanly with random ports. In CI, baseURI must come from **trusted test config**, never full URLs from untrusted test data.

### 5.1. What Does Given–When–Then Mean?

- **given()**: configures the request, e.g., path, token, content type, query, body, headers.
- **when()**: executes a single HTTP call.
- **then()**: asserts response status, headers, content type, and body.
- **extract()**: retrieves IDs, ETags, or response bodies for subsequent steps.

Do not hide side effects inside a reusable spec unknown to other tests—such as user A's token or a shared static Idempotency-Key. HTTP calls can have side effects: POST/PATCH tests must isolate data and never rely on execution order.

## 6. Reading Status, Headers, JSON Bodies, and Extracting Data

REST Assured supports Hamcrest assertions on JSON paths:

~~~java
given().spec(api()).auth().oauth2(readerToken)
.when()
    .get("/products/{id}", productId)
.then()
    .statusCode(200)
    .header("ETag", notNullValue())
    .header("Cache-Control", containsString("no-store"))
    .contentType(JSON)
    .body("name", not(isEmptyOrNullString()))
    .body("priceMinor", greaterThanOrEqualTo(0))
    .body("currency", equalTo("VND"));
~~~

Even if the API publishes **priceMinor** as a large integer, REST Assured may deserialize JSON numbers as **Integer, Long, or another numeric type depending on magnitude/config**. Do not assert the wrong Java type when the requirement is numeric value. For money, compare fixture values exactly using decimal/minor-unit rules rather than approximate floats.

**Controlled response extraction:**

~~~java
Response response =
    given().spec(api()).auth().oauth2(readerToken)
    .when()
        .get("/products/{id}", productId)
    .then()
        .statusCode(200)
        .extract().response();

String etag = response.getHeader("ETag");
String sku = response.jsonPath().getString("sku");

assertNotNull(etag);
assertEquals("KB-001", sku);
~~~

Additional imports needed: **io.restassured.response.Response**, **org.junit.jupiter.api.Assertions**, and matching **org.hamcrest.Matchers**.

### 6.1. JSONPath Tests Should Verify Structure, Not Just One Field

~~~java
given().spec(api()).auth().oauth2(readerToken)
.when()
    .get("/products?limit=2")
.then()
    .statusCode(200)
    .body("items", hasSize(lessThanOrEqualTo(2)))
    .body("items.id", everyItem(notNullValue()));
~~~

JSONPath in REST Assured uses **Groovy GPath-style expressions**. Check field access behavior for arrays, nested objects, or keys with special characters. Avoid asserting exact **JSON object field order**: JSON objects do not guarantee key ordering; check semantic values rather than raw strings.

## 7. RequestSpecification and ResponseSpecification to Reduce Duplication

Split specs by **HTTP invariants** instead of cramming every expectation into a single global spec:

~~~java
RequestSpecification readerSpec(int port, String token) {
    return new RequestSpecBuilder()
        .setBaseUri("http://localhost")
        .setPort(port)
        .setBasePath("/api/v1")
        .setAccept(ContentType.JSON)
        .addHeader("Authorization", "Bearer " + token)
        .build();
}

ResponseSpecification okJson() {
    return new ResponseSpecBuilder()
        .expectStatusCode(200)
        .expectContentType(ContentType.JSON)
        .build();
}
~~~

~~~java
given()
    .spec(readerSpec(port, readerToken))
.when()
    .get("/products/{id}", productId)
.then()
    .spec(okJson())
    .body("id", equalTo(productId));
~~~

**Be careful with response specs:** **201**, **204**, **304**, and **401 Problem Details** responses do not satisfy a generic 200 JSON spec. Define specs matching each contract. Per-test request specs carry tokens per test; avoid hardcoding tokens in shared static specs and avoid leaking them in debug logs. For parallel execution, favor immutable specs and isolated fixture resources.

## 8. Testing POST 201 Created, Location, and the Newly Created Entity

~~~java
@Test
void createProductReturns201AndResolvableLocation() {
    String adminToken = tokens.forTenantAdmin("tenant-a");
    String payload = """
        {
          "sku":"KB-NEW-001",
          "name":"Test Keyboard",
          "priceMinor":2590000,
          "currency":"VND"
        }
        """;

    Response created =
        given().spec(api())
            .auth().oauth2(adminToken)
            .contentType(ContentType.JSON)
            .body(payload)
        .when()
            .post("/products")
        .then()
            .statusCode(201)
            .header("Location", not(isEmptyOrNullString()))
            .extract().response();

    String id = created.jsonPath().getString("id");
    assertNotNull(id);

    String location = created.header("Location");
    assertTrue(location.endsWith("/products/" + id));

    given().spec(api())
        .auth().oauth2(adminToken)
    .when()
        .get("/products/{id}", id)
    .then()
        .statusCode(200)
        .body("sku", equalTo("KB-NEW-001"));
}
~~~

**Location can be a relative or absolute URI** depending on API design. Tests should verify it points to the newly created resource and resolves to the public path through proxies; do not hardcode deployment-specific Host/port values. If the server returns 201 with a body, assert the ID matches between Location and the representation. If creation is asynchronous, **202 Accepted** + a status resource is the right contract; do not force the API to return 201 before creating the entity.

**Test data must be cleaned up or isolated.** Never create a fixed SKU in a shared DB across tests without resetting state before/after; reruns may fail with 409 due to unique constraints.

## 9. Authentication and Authorization: Testing the Real HTTP Path

Authentication and authorization are easily bypassed by tests that call services directly or mock controllers. REST Assured routes requests through the **Spring Security filter chain**, enabling tests of **401, WWW-Authenticate, 403/404, scopes, and tenant/object ACLs**.

### 9.1. Missing Token, Expired Token, Missing Scope

~~~java
@Test
void missingBearerTokenReturns401() {
    given().spec(api())
    .when()
        .get("/products/{id}", seededProductId)
    .then()
        .statusCode(401)
        .header("WWW-Authenticate",
            containsString("Bearer"));
}

@Test
void validTokenWithoutWritePermissionReturns403() {
    String reader = tokens.forTenantReader("tenant-a");

    given().spec(api())
        .auth().oauth2(reader)
        .contentType(ContentType.JSON)
        .body(validCreateProductJson())
    .when()
        .post("/products")
    .then()
        .statusCode(403);
}
~~~

Testing an **expired token** requires a **validly signed token whose exp is in the past**; a random string or bad signature only tests the invalid-token branch, not expiry validation. With OIDC/JWT, also test invalid **issuer, audience, nbf, scope**, and key rotation per security policy.

Do not use **@WithMockUser** as proof that HTTP bearer tokens are verified: that annotation typically populates SecurityContext on the test thread, whereas REST Assured sends requests over a socket handled on a server thread. Use signed token fixtures, a test issuer, or deliberate auth integration setups. Never disable SecurityFilterChain just to get 200 in authentication tests.

### 9.2. BOLA/IDOR and Multi-Tenancy

Suppose product B belongs to tenant B and is not shared with tenant A. Testing only a valid token is not enough; test the **same ID under two different identities**:

~~~java
@Test
void foreignTenantProductIsNotVisible() {
    String tenantAReader = tokens.forTenantReader("tenant-a");

    given().spec(api())
        .auth().oauth2(tenantAReader)
    .when()
        .get("/products/{id}", productOwnedByTenantB)
    .then()
        .statusCode(404);
}
~~~

**404** here is a policy choice to conceal the existence of another tenant's resource. A system choosing **403** can also be valid when callers are permitted to know the object exists; tests must follow the contract. Most importantly: **the response must not contain product B's name, tenantId, ownerId, or data**, and no side effects may occur.

Additional cases: a tenant A token with products:read lacking object edit permission; a client-supplied tenantId in query/body must not override the trusted principal tenant; the API must never alter permissions simply because a request sends an **Origin** or arbitrary role.

### 9.3. Mass Assignment and Non-Writable Attributes

If product creation only permits **sku, name, priceMinor, currency** for a given role, clients must not be able to set **tenantId, ownerId, approved, createdBy**:

~~~java
String maliciousPayload = """
    {
      "sku":"KB-UNTRUSTED",
      "name":"Injected product",
      "priceMinor":10,
      "currency":"VND",
      "tenantId":"tenant-b",
      "approved":true
    }
    """;

given().spec(api())
    .auth().oauth2(adminTenantAToken)
    .contentType(ContentType.JSON)
    .body(maliciousPayload)
.when()
    .post("/products")
.then()
    .statusCode(400);
~~~

**Status 400 is only an example if the contract rejects unknown/forbidden fields.** An API using an allowlist DTO may ignore unknown fields by policy; in that case, the test must verify **the DB still persisted the trusted tenant and did not persist approved=true**. Never observe 201 and assume mass assignment is prevented without inspecting stored state.

## 10. Testing Request Errors and Problem Details

The REST contract must also verify failure paths. For **application/problem+json** per RFC 9457:

~~~java
@Test
void invalidPriceReturnsSafeProblemDetails() {
    String payload = """
        {"sku":"KB-X","name":"Invalid",
         "priceMinor":-1,"currency":"VND"}
        """;

    given().spec(api())
        .auth().oauth2(adminToken)
        .contentType(ContentType.JSON)
        .body(payload)
    .when()
        .post("/products")
    .then()
        .statusCode(400)
        .contentType("application/problem+json")
        .body("type", notNullValue())
        .body("title", not(isEmptyOrNullString()))
        .body("status", equalTo(400))
        .body("code", equalTo("INVALID_PRODUCT"));
}
~~~

**INVALID_PRODUCT** is an illustrative domain code; code names and 400/422 must match the project contract. Avoid relying on English/Vietnamese **detail** wording if messages are localized or change without altering the contract; assert stable **code/type/status/invalidParams** instead.

Basic error matrix:

| Request | Contract Response | What Must Not Happen |
| --- | --- | --- |
| Invalid JSON syntax | **400** | Java stack trace |
| Missing required field | **400/422** | Skipping validation and committing |
| JSON body when endpoint only accepts XML | **415** | Handler runs on bad input |
| Accept incompatible with @Produces | **406** | Response in wrong media type |
| Unsupported HTTP method | **405**, optionally **Allow** | POST handled as GET |
| Resource not found | **404** | Leaking hidden resource's tenant/owner |
| Unauthenticated request | **401** + proper challenge | Bypassing JWT filter |
| Insufficient permissions | **403/404** | Side effect still committed |
| Rate limit reached | **429**, Retry-After if specified | Counter/quota bypassed |

**Content-Type** describes the representation of a request/response body; **Accept** expresses the client's preference for the response. Never assert only the body while ignoring media types. For 204/304, do not expect a JSON body.

## 11. JSON Schema Validation and Contract Tests

Checking a few JSONPath assertions is necessary but insufficient to catch **dropped required fields, wrong types, added sensitive fields, or altered collection shapes**. REST Assured includes **json-schema-validator**; schemas can live in test resources to stay aligned with the provider contract.

Example placing a resource at **src/test/resources/schemas/product.json** in an illustrative project (describing test layout only, not a file to create in this task):

~~~json
{
  "type": "object",
  "required": ["id", "sku", "name", "priceMinor", "currency"],
  "additionalProperties": false,
  "properties": {
    "id": { "type": "string" },
    "sku": { "type": "string", "minLength": 1 },
    "name": { "type": "string", "minLength": 1 },
    "priceMinor": { "type": "integer", "minimum": 0 },
    "currency": { "type": "string" }
  }
}
~~~

Validating against the schema:

~~~java
import static io.restassured.module.jsv.JsonSchemaValidator
    .matchesJsonSchemaInClasspath;

given().spec(api()).auth().oauth2(readerToken)
.when()
    .get("/products/{id}", seededProductId)
.then()
    .statusCode(200)
    .body(matchesJsonSchemaInClasspath(
        "schemas/product.json"));
~~~

**Note:** the JSON Schema validator in your REST Assured version may not support every **OpenAPI 3.1 / JSON Schema 2020-12** keyword. Do not assume passing a JSON Schema check means OpenAPI paths/methods/statuses/security are validated. Pick a supported draft, verify your module version, and use dedicated OpenAPI validators where needed.

**additionalProperties: false** is only appropriate if the response contract forbids extra fields. For APIs practicing additive evolution, clients may need to tolerate unknown response fields; adjust schemas and compatibility policies accordingly. For security-critical request DTOs, however, continue rejecting or ignoring unauthorized fields and verify the DB against mass assignment.

### 11.1. Schemas Cannot Verify Every Invariant

A schema can state **priceMinor is an integer**, yet cannot prove the price came from a trusted source or the product belongs to the right tenant. Tests must combine:

- **HTTP structure:** required fields, Content-Type, schema.
- **Business logic:** money, inventory, state transitions, idempotency.
- **Security:** tenant/owner/field authorization and redacted data.
- **Consistency:** revisions/ETags, transaction side effects.
- **Compatibility:** required fields and statuses/headers do not break contract.

## 12. Pagination, Filtering, Sorting, and Query Limits

A list endpoint can easily return 200 while getting **limit, cursor, sort, ACL, or counts** wrong. Tests must seed enough data to span more than one page and distribute records across multiple tenants.

~~~java
@Test
void paginationDoesNotDuplicateItemsAcrossPages() {
    String cursor = null;
    Set<String> ids = new HashSet<>();
    boolean finished = false;

    for (int pageIndex = 0; pageIndex < 20; pageIndex++) {
        RequestSpecification request = given()
            .spec(api())
            .auth().oauth2(readerToken)
            .queryParam("limit", 5);

        if (cursor != null) {
            request.queryParam("cursor", cursor);
        }

        Response page = request.when()
            .get("/products")
            .then()
            .statusCode(200)
            .extract().response();

        List<String> pageIds =
            page.jsonPath().getList("items.id", String.class);
        assertTrue(pageIds.size() <= 5);
        for (String id : pageIds) {
            assertTrue(ids.add(id), "Duplicate item: " + id);
        }

        cursor = page.jsonPath().getString("nextCursor");
        if (cursor == null) {
            finished = true;
            break;
        }
    }

    assertTrue(finished, "Pagination did not terminate");
}
~~~

**The 20-page cap** guards against infinite loops in tests; fixtures must contain an appropriate number of records. Beyond zero duplicates, verify **no skipped items** against a stable fixture, deterministic sorting (e.g., **createdAt DESC, id DESC**), cursors scoped to the query/tenant, and absence of foreign-tenant items.

Other essential tests:

- **limit=0, negative limit, limit above max** → 400 or clamped per contract; never run unbounded queries.
- **Arbitrary sort fields, filter injection** → allowlist only, no SQL injection.
- **Tampered cursor / cursor from another tenant** → reject or handle safely per API policy.
- **Total count/facets** → compute only over authorized records; never leak hidden data.
- **New records inserted during pagination** → contract should choose snapshot/keyset semantics; fixed counts cannot be assumed across concurrent writes.

## 13. Conditional Requests, ETag, and Optimistic Concurrency

REST Assured is well suited for testing **header-driven state transitions**, rather than merely asserting data after a PATCH.

### 13.1. If-None-Match and 304 on GET

~~~java
@Test
void matchingETagReturns304WithoutBody() {
    Response first =
        given().spec(api()).auth().oauth2(readerToken)
        .when()
            .get("/products/{id}", seededProductId)
        .then()
            .statusCode(200)
            .extract().response();

    String etag = first.header("ETag");
    assertNotNull(etag);

    Response second =
        given().spec(api())
            .auth().oauth2(readerToken)
            .header("If-None-Match", etag)
        .when()
            .get("/products/{id}", seededProductId)
        .then()
            .statusCode(304)
            .extract().response();

    assertEquals("", second.asString());
}
~~~

**ETag** must be a real validator for the selected representation, not an arbitrary string invented by the test. A **304 response carries no message body** per HTTP semantics; do not expect JSON Content-Type or a fresh body as in 200. Also check Cache-Control/Vary/authorization on routes with personalized caching; a 304 must never bypass object ACLs or serve cached data across scopes.

### 13.2. If-Match Preventing Lost Updates

If the API requires **If-Match** for PATCH, test in three steps: fetch the current ETag, perform a successful update, then reuse the stale ETag for another update.

~~~java
@Test
void staleIfMatchFailsWith412() {
    String etag = given().spec(api())
        .auth().oauth2(editorToken)
        .get("/products/{id}", seededProductId)
        .then().statusCode(200)
        .extract().header("ETag");

    given().spec(api())
        .auth().oauth2(editorToken)
        .header("If-Match", etag)
        .contentType("application/merge-patch+json")
        .body("{\"name\":\"Updated Keyboard\"}")
    .when()
        .patch("/products/{id}", seededProductId)
    .then()
        .statusCode(204);

    given().spec(api())
        .auth().oauth2(editorToken)
        .header("If-Match", etag)
        .contentType("application/merge-patch+json")
        .body("{\"name\":\"Stale Overwrite\"}")
    .when()
        .patch("/products/{id}", seededProductId)
    .then()
        .statusCode(412);

    given().spec(api()).auth().oauth2(editorToken)
        .get("/products/{id}", seededProductId)
    .then()
        .statusCode(200)
        .body("name", equalTo("Updated Keyboard"));
}
~~~

**Illustrative contract:** PATCH supports JSON Merge Patch and returns 204 without a body on success. Another API may return 200 with the updated representation; tests must follow the published contract. Missing If-Match may return **428 Precondition Required** if the server mandates preconditions. For sensitive data, **authorization must run before revealing versions or applying changes**, and the DB update must use CAS/@Version to prevent TOCTOU.

## 14. Idempotency-Key and Retrying After Lost Responses

POST can succeed on the server while the client loses the response; retrying must not create **two products or two orders** when the contract guarantees idempotency.

~~~java
@Test
void sameIdempotencyKeyDoesNotCreateSecondProduct() {
    String key = UUID.randomUUID().toString();
    String payload = validCreateProductJson();

    Response first = given().spec(api())
        .auth().oauth2(adminToken)
        .header("Idempotency-Key", key)
        .contentType(ContentType.JSON)
        .body(payload)
    .when()
        .post("/products");

    Response retry = given().spec(api())
        .auth().oauth2(adminToken)
        .header("Idempotency-Key", key)
        .contentType(ContentType.JSON)
        .body(payload)
    .when()
        .post("/products");

    assertEquals(201, first.statusCode());
    assertEquals(201, retry.statusCode());
    assertEquals(first.path("id"), retry.path("id"));
}
~~~

**Returning 201 twice** is an **illustrative** replay policy, not a universal HTTP rule; an API may choose another replay status if specified in its contract. Proper tests must verify **identical business outcome, no duplicate DB rows, keys scoped by tenant/actor/operation, and request fingerprinting**. Sending the **same key with a different payload** must fail with a conflict per policy (typically 409) rather than silently applying new data. Also test **two concurrent POSTs with the same key** to catch deduplication races.

If an API does not support Idempotency-Key, **never blindly retry POST** on client timeout. Testing lost network responses can use a fault proxy and inspect the DB outcome rather than merely sending two ordinary POSTs.

## 15. CORS, Content Negotiation, and Rate Limiting

REST Assured **is not a browser**: it does not enforce CORS policies itself or prevent JavaScript from reading responses. However, it can verify **headers/statuses** on preflight and actual responses from Spring Security/gateways.

### 15.1. Preflight OPTIONS Without Bearer Token

~~~java
@Test
void corsPreflightWorksWithoutAccessToken() {
    given().spec(api())
        .header("Origin", "https://app.example.test")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers",
                "authorization,content-type")
    .when()
        .options("/products")
    .then()
        .statusCode(anyOf(is(200), is(204)))
        .header("Access-Control-Allow-Origin",
                equalTo("https://app.example.test"))
        .header("Access-Control-Allow-Methods",
                containsString("POST"));
}
~~~

**Preflight carries no token in this example**; the CORS processor must execute before bearer authentication on actual requests. Next, test that an actual request **without a token** still receives **401**, even when Origin is allowed. An unknown origin must not receive a matching allow-origin header.

**Testing headers with curl/REST Assured alone does not prove browser behavior.** For real SPAs, use Playwright or browser integration tests to verify whether the browser sends the actual request or blocks after preflight, and check cookies/SameSite, **credentials: include**, CSRF tokens, and whether JavaScript can read ETag/Location when **Access-Control-Expose-Headers** is configured.

### 15.2. Accept, Content-Type, Methods, and Empty Bodies

Additional cases to cover:

~~~java
given().spec(api())
    .auth().oauth2(readerToken)
    .accept("application/xml")
.when()
    .get("/products/{id}", seededProductId)
.then()
    .statusCode(406);
~~~

The example above applies when the endpoint **does not support application/xml** and the contract expects 406. A POST with the wrong Content-Type should return 415. For DELETE returning **204 No Content**, assert the body is genuinely empty; the same applies to 304. When an endpoint returns binary files or multipart payloads, assert content type, size/checksum, and **Content-Disposition** rather than attempting to parse every response as JSON.

### 15.3. Rate Limiting 429

~~~java
given().spec(api())
    .auth().oauth2(readerToken)
.when()
    .get("/products/{id}", seededProductId)
.then()
    .statusCode(429)
    .header("Retry-After", notNullValue());
~~~

This is an **assertion for a scenario where quota was deliberately exhausted**, not a normal GET test; the test must configure a **fake/test-profile rate limiter**, seed call counts, and ensure a single identity hits the threshold. Do not let parallel tests share a bucket and cause nondeterministic results. **Retry-After** is not mandatory on every 429—assert it only if required by contract.

## 16. Fixtures, Transactions, DB, and Asynchronous Testing

A reliable HTTP integration test controls **initial state** and **side effects**. For the GET/POST/PATCH examples, fixtures need:

- Tenant A and B with distinct product IDs; some shared products, some private products.
- Principal A with read access, principal B without read access; admin/editor and expired tokens.
- Stable initial product revision/ETag; valid inventory/price data.
- Enough records to span at least **two pages** and test limit/cursor boundaries.
- Clean idempotency store, isolated rate-limit store, and per-test resettable caches.
- Controllable clock when testing TTL, expiration, Retry-After, or cache revalidation.

**Common pitfall:** annotating a JUnit test with **@Transactional** and assuming HTTP request changes will roll back on the test thread. With **RANDOM_PORT**, requests run on a separate server thread/transaction, so rolling back the test method **does not roll back the endpoint's DB transaction**.

Isolation options:

1. Seed data before tests and clean up afterward using a **separate transaction**; avoid deleting data belonging to concurrently running classes.
2. Use a dedicated database/container per suite or test class, e.g., **Testcontainers** with real PostgreSQL if production relies on specific locking/RLS/index/JSONB features.
3. Allocate a **unique tenant namespace/UUID per test** along with unique SKUs/keys; clean up records by known identifiers.
4. For async jobs, clean up **queue messages, output objects, and scheduled workers** as well; await terminal states via bounded polling.
5. Never depend on **test execution order** to supply data from a previous test; each test must establish its own preconditions.

### 16.1. Concurrency and Race-Condition Testing

For **If-Match** or **Idempotency-Key**, sending two concurrent requests helps prove DB CAS/dedup atomicity. Synchronize start points with a barrier rather than arbitrary sleeps. Then assert:

- Two updates with the same initial ETag: per contract, **at most one** mutation commits while the other returns 412 or the expected conflict response.
- Two POSTs with the same Idempotency-Key: **one business object** is created, and responses share the policy-defined outcome.
- No records belonging to other tenants are modified.
- Do not judge by HTTP responses alone: inspect DB/business audit records and final state.

Concurrent cases can depend on isolation levels, reverse proxies, or DB locks; run on infrastructure close enough to production to avoid false-positive passes.

### 16.2. Asynchronous Jobs and Eventual Consistency

When POST returns **202 Accepted + Location**, REST Assured can track the status resource:

~~~java
Response accepted =
    given().spec(api())
        .auth().oauth2(adminToken)
        .contentType(ContentType.JSON)
        .body(validExportRequest())
    .when()
        .post("/exports")
    .then()
        .statusCode(202)
        .header("Location", notNullValue())
        .extract().response();

String statusUrl = accepted.header("Location");
// Poll statusUrl with bounded total duration, attempts, and interval.
// Assert COMPLETE/FAILED/CANCELLED state per policy,
// and verify tenant/owner authorization on both job and output file.
~~~

**Never poll infinitely or Thread.sleep for a fixed duration and assert immediately**; use deadline-bounded polling (such as Awaitility in test environments) and clean up afterward. The status URL may be relative or absolute; check origin when following absolute URLs so test tokens are never sent to untrusted hosts. For CSV exports, validate bytes/encoding and data scope rather than just job state.

## 17. Logging, TLS, and Safe CI Configuration

REST Assured provides **request/response logging** to diagnose assertion failures, but full logs can expose bearer tokens, cookies, PII, signed URLs, and raw request bodies.

**Rules:**

- Log only method, route template, status, request ID, non-secret headers, and sanitized response fragments.
- Blacklist/redact **Authorization, Cookie, Set-Cookie, Proxy-Authorization, signed URL queries** before writing CI logs.
- Do not enable **log().all()** in shared-environment tests without reliable redaction.
- When response validation fails, capture **expected vs actual** and the correlation ID; avoid dumping entire DB/customer JSON payloads.
- Use structured assertion messages indicating which contract failed: 201 missing Location, 401 missing challenge, 304 containing a body, etc.

**TLS:** When testing through a public staging gateway, verify the certificate chain/hostname like a real client. Never use **relaxedHTTPSValidation()** just to turn tests green: it hides TLS misconfigurations that will break production. If the test environment uses an internal CA, supply the appropriate truststore rather than disabling hostname verification.

**CI environments:** separate configurations for local **RANDOM_PORT** tests and deployed **HTTPS base URI** tests. Never hardcode real credentials. Pass test secrets via secret managers/CI variables with least-privilege scopes, always clean up, and block tests from writing into production data.

### 17.1. Never Report Green Builds When Integration Tests Never Ran

**JUnit test discovery** depends on Maven Surefire/Failsafe or Gradle test task configurations:

- A test class named **ProductHttpTest** is typically run by Surefire during the unit/test phase under default conventions.
- A test class named **ProductHttpIT** (as in Section 5) is typically run by **Maven Failsafe** when **integration-test/verify** executions are configured.
- If Failsafe is unconfigured, **`mvn test` can silently skip `*IT` classes** without reporting an error. Check **executed/skipped test counts** in reports before declaring PASS.
- For tests against deployed environments, separate read-only/safe-write suites and enforce test-data creation/cleanup mechanisms.

A practical pipeline: **compile + unit → Spring HTTP integration → OpenAPI/contract validation → container/gateway smoke → security-negative → staging canary**. CI can run schema/HTTP tests on every PR; heavy fault-injection or load tests run on an appropriate cadence.

## 18. REST Assured Testing Anti-Patterns

| Anti-Pattern | Harm | Fix |
| --- | --- | --- |
| Asserting only **statusCode(200)** | Misses wrong headers, schemas, permissions, or content | Assert status + content type + body + side effects |
| Hardcoded test order | Suite becomes flaky when run individually or in parallel | Each test seeds its own fixtures |
| Mutating static shared RestAssured.port | Tests in other classes hit the wrong server | RequestSpecification per port/context |
| Testing authentication with filters disabled | 401/403 pass falsely | Signed token fixtures, full Spring Security chain |
| Mocking services and calling REST Assured | Does not verify real DB/ACLs | Integration tests checking tenant/DB and negative paths |
| POST retry without checking DB | Duplicate orders/transactions while HTTP looks green | Assert business outcome/idempotency store |
| Comparing raw JSON strings | Breaks on whitespace/key ordering | JSONPath/schema/semantic comparison |
| Testing happy paths only | Misses 400/401/403/404/409/412/429/5xx | Test matrix aligned with HTTP contract |
| Testing async with sleep | Flaky under CI CPU/network variance | Deadline-bounded polling |
| Using production tokens, disabling TLS | Leaks secrets, invalidates security tests | Test identities, proper truststore |
| Logging all requests/responses | Exposes Authorization, PII, signed URLs | Intentional logging with redaction |

**Distinguish API bugs from test bugs:** an expected value can fail due to stale fixtures, expired auth tokens, time zones, caches, races, or gateway rewrites. When an assertion fails, verify which server handled the request, initial DB state, and request ID before changing the contract or weakening security.

## 19. Lab Exercise: Building a REST Assured Suite for the Catalog API

**Context:** A Spring Boot 3 + Spring Security multi-tenant Catalog API. Products have **id, sku, name, priceMinor, currency, revision**. The API supports GET/POST/PATCH, cursor listing, ETag/If-Match, and Idempotency-Key. Build a JUnit 5 and REST Assured test suite over a real HTTP port.

**Tasks (100 points):**

1. **Setup and happy paths – 20:** build a RequestSpecification using RANDOM_PORT and token fixtures; GET 200 verifying JSON/schema; POST 201 verifying Location and fetching the created product via GET.
2. **HTTP semantics – 25:** test Content-Type/Accept, 400/404/405/415, GET If-None-Match→304, PATCH If-Match→204 and stale→412.
3. **Security and data – 25:** missing token→401, missing scope→403, foreign-tenant ID→404 per policy; prevent mass assignment and field/tenant leaks via errors/caches.
4. **Resilience and consistency – 20:** cursor pagination, non-duplicating Idempotency-Key retries, 429 under a rate-limit test profile, and one concurrent write case.
5. **Test operations – 10:** independent fixtures, DB cleanup, no token logging, and CI verifying all tests actually execute and report test counts.

**Implementation hints:**

- Start with **ProductHttpTest** and keep each test independent; use a test DB or container.
- For GET, assert **200 + application/json + id/sku/priceMinor**; take ETag from the real response for conditional requests.
- For POST, generate unique SKUs, verify Location and DB, and never rely on earlier tests to seed data.
- For BOLA tests, use a seeded tenant B product with a tenant A token; check both HTTP status and zero data leakage.
- For idempotency, resend the **exact key + payload** and verify only one product exists; also test same key with a different payload.
- In CI, inspect test reports and disable sensitive logging. Deployed tests through the gateway must only target authorized environments with test data.

**Passing criteria:** tests pass independently, as a full suite, and across repeated runs; every failure has clear assertions; breaking scope, ETag, Location, or idempotency controls must turn at least one test **red**.

## 20. Checklist and References

- [ ] Tests run over real HTTP whenever full MVC/Security stack verification is needed.
- [ ] Given sets up proper identity/fixtures; When sends method/path; Then asserts status, headers, and body.
- [ ] Request specs carry no mutable global state and never leak tokens across tests.
- [ ] Schemas match validator version; schemas are not treated as substitutes for BOLA/business logic.
- [ ] GET/POST/PATCH verify URI, Content-Type, Location, ETag, If-Match, and 304/412.
- [ ] Errors 400/401/403/404/405/415/429 and Problem Details are tested.
- [ ] Pagination tests cover limits, stable sorting, scoped cursors, and absence of foreign-tenant records.
- [ ] Idempotency tests inspect DB outcomes, not just two HTTP responses.
- [ ] Negative security tests exercise JWTs and the real Spring Security filter chain.
- [ ] DB/test containers, queues, caches, and async jobs are deliberately seeded and cleaned up.
- [ ] Logging is redacted; TLS validation is never disabled to pass tests.
- [ ] CI verifies actual executed test counts so `*IT` classes are never silently skipped.

**Remember:** REST Assured turns REST contracts into assertions at the **HTTP boundary**, yet tests are only meaningful when **requests, tokens, backing data, and the environment** are properly controlled. To prove an API works, verify **both HTTP responses and post-request business state and access control**.

### References

- **REST Assured Usage Guide and Javadocs**: Given–When–Then, request/response specifications, authentication, JSONPath, and schema validation.
- **JUnit Jupiter User Guide**: lifecycle, parameterized/concurrent tests, and assertions.
- **Spring Boot Test / Spring Security Test**: RANDOM_PORT, integration tests, and security filter chains.
- **RFC 9110 – HTTP Semantics**, **RFC 9457 – Problem Details**, **OpenAPI Specification 3.1**.
- **Testcontainers, WireMock/MockWebServer, Maven Surefire/Failsafe**: test fixtures, HTTP fault injection, and CI.
