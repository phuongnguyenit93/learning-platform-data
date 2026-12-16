# Data Compatibility When Client and Server Run Different Versions

> **Chapter:** Service Protocols  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learning to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson uses JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to verify protocols when multiple application versions coexist in CI and during deployments.

## Learning Objectives

After this lesson, you will be able to:

1. Define **backward compatibility**, **forward compatibility**, and **full compatibility** from the perspective of **data writer/reader**, without confusing them with terms like "old server" or "new client".
2. Draw and test a **client × server version matrix**, especially the two tricky pairs: client V1 ↔ server V2 and client V2 ↔ server V1.
3. Determine when HTTP/JSON changes are safe extensions; catch bugs caused by adding required fields, removing old fields, changing types, changing enums, or **changing meaning without changing the schema**.
4. Explain evolution principles for **Protobuf/gRPC**, **Avro/Kafka**, JSON Schema/OpenAPI, and schema registry policies.
5. Design integration tests running a **real HTTP server** with JUnit/Spring Boot/PostgreSQL Testcontainers, using an old client DTO to decode a new server response; add HTTP stubs to verify a new client reading an old server.
6. Verify relationships among **serialization**, **business behavior**, **committed transactions**, **event schemas**, and **read models** after an upgrade.
7. Design **expand–migrate–contract** workflows, canary/rolling rollouts, deprecation criteria, consumer-driven contracts, and CI compatibility tests.
8. Create clear version-matrix fixtures using correlation IDs and idempotency keys without sharing data across parallel tests.

## 1. The Practical Problem: Client and Server Do Not Upgrade Simultaneously

Suppose `Order API` is currently at version V1:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "requestId": "cc5903a3-3b86-414e-b7b9-6c331c255019",
  "sku": "BOOK-1",
  "quantity": 2
}
```

V1 Response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/726f55b7-8ac1-4e3a-8ae6-e410a2858304

{
  "orderId": "726f55b7-8ac1-4e3a-8ae6-e410a2858304",
  "requestId": "cc5903a3-3b86-414e-b7b9-6c331c255019",
  "sku": "BOOK-1",
  "quantity": 2,
  "amountMinor": 3000,
  "currency": "USD",
  "status": "CREATED"
}
```

The development team wants V2 to add shipment tracking. V2 returns additional fields:

```json
{
  "orderId": "726f55b7-8ac1-4e3a-8ae6-e410a2858304",
  "requestId": "cc5903a3-3b86-414e-b7b9-6c331c255019",
  "sku": "BOOK-1",
  "quantity": 2,
  "amountMinor": 3000,
  "currency": "USD",
  "status": "CREATED",
  "schemaVersion": 2,
  "trackingCode": null
}
```

At first glance, this is merely **adding fields**. However, during a rolling deployment, all of the following still exist simultaneously:

- Mobile app V1 has not updated yet and calls server V2.
- A server V1 pod has not been replaced yet and receives requests from client V2.
- Kafka consumer V1 is still running and reads `OrderCreated` events emitted by producer V2.
- Consumer V2 restarts and **replays V1 events** already sitting in the Kafka log.
- The database is migrated first, while part of application V1 still reads/writes the old schema.

If client V1 rejects any JSON with unknown fields, `schemaVersion` will break decoding. If client V2 assumes `trackingCode` is always present in every response, it will fail against server V1. If V2 changes `amountMinor` from **total paid** to **pre-discount price**, older clients can still parse successfully yet make wrong business decisions.

**A single release does not mean all components update simultaneously.** Integration tests must verify the combinations of versions that can actually talk to one another.

## 2. First, Identify Who Writes Data and Who Reads Data

The terms "backward" and "forward" become ambiguous without identifying the **writer** and the **reader**.

| Schema/Data Evolution Term | Who Creates Data? | Who Must Read Successfully? | Example |
| --- | --- | --- | --- |
| **Backward-compatible** | **Old** writer | **New** reader | Client V2 reads JSON response from server V1 |
| **Forward-compatible** | **New** writer | **Old** reader | Client V1 reads JSON response from server V2 |
| **Full-compatible** | Both old and new writers | Both old and new readers | Both directions above are safe |
| **Transitive-compatible** | Multiple historical generations | Readers/writers across the entire specified version range | Consumer V5 still reads V1 messages in Kafka |

**Definitions must follow the direction of data flow.** On an HTTP response, **the server is the writer** and **the client is the reader**. On an HTTP request, **the client is the writer** and **the server is the reader**; thus the two sides swap roles.

API documentation sometimes calls "server V2 backward-compatible" when it still serves client V1. That is common phrasing at the **system** level, whereas along the **JSON response** direction in the table above, it is the **old reader reading a new writer** scenario (forward data compatibility). When writing tests, state the explicit combination rather than relying on a single label.

### 2.1. HTTP Testing Matrix

| Server | Client | What Is Being Tested | Primary Risk |
| --- | --- | --- | --- |
| V1 | V1 | Old baseline | V1 contract remains intact |
| V2 | V2 | New baseline | New features and V2 contract |
| **V2** | **V1** | **Old client using new server** | New fields, new enums, new content types, changed semantics |
| **V1** | **V2** | **New client using old server** | Missing new fields, server rejects new request, endpoint does not exist yet |

For each cell, test **both directions**: the request the client sends and the response the server returns.

### 2.2. Compatibility Is Not an Absolute Property

A change can be:

- Compatible in **JSON syntax**, yet incompatible with a strict client DTO.
- Compatible with the **schema**, yet wrong in **business meaning**.
- Compatible with client V1, yet incompatible with client V0.
- Compatible on 200 responses, yet break clients on **400/404/409** with a new error body.
- Compatible against a single server instance, yet fail when requests alternate between V1 and V2 pods.
- Compatible in protobuf binary, yet fail when payloads pass through a JSON gateway/transformer that drops unknown fields.

Therefore, never write "added field so backward compatible" in a pull request without further analysis. Specify the **data type**, **read direction**, **supported versions**, and **preserved behavior**.

## 3. Separating Four Layers of a Contract

A service protocol is more than a list of fields. Analyze it across four layers:

| Layer | What It Constrains | Example Failure |
| --- | --- | --- |
| **Transport/protocol** | URL/method, HTTP status, media type, headers; or gRPC service/method | Old client only understands 201, new server returns 202 |
| **Structural/schema** | Required/optional, types, enums, field numbers, schema version | New server returns `amountMinor` as a string instead of a number |
| **Semantic/business** | Meaning, units, state transitions, idempotency, completion criteria | Same integer field changes from minor units to major units |
| **Operational/temporal** | Retries, timeouts, event ordering, eventual consistency, rollouts, retention | Consumer V2 replays V1 event lacking a new field |

A parseable JSON response does not guarantee HTTP status or semantics. A deserializable gRPC message does not guarantee consumers understand a new enum. A Kafka event passing schema registry checks does not guarantee business projections remain correct.

**Testing takeaway:** schema validation is a **necessary condition** for many forms of compatibility, not sufficient proof for the entire system.

## 4. HTTP/JSON: Which Changes Can Be Safe and Which Are Dangerous?

### 4.1. Change Classification Table

| Change from V1 → V2 | Potentially Compatible? | Mandatory Conditions |
| --- | --- | --- |
| Add **optional** field in response | Usually possible | Old client tolerates unknown fields; new client tolerates old server omitting field |
| Add **required** field in request | Usually breaking | Server V2 still accepts V1 requests or exposes a versioned endpoint |
| Add optional field in request | Possible | Server V1 ignores new field **or** client V2 omits it when talking to V1 |
| Remove/rename response field used by client V1 | Breaking | Keep old alias/field during transition window |
| Change type number → string | Usually breaking | Explicit converter/contract version needed |
| Add enum value to existing field | High risk | Old client has safe unknown/fallback branch |
| Change money meaning from minor to major units | **Semantically breaking** | New field/version, migration logic, business tests |
| Add new endpoint | Usually non-breaking to old endpoints | Does not alter old route's routing/security |
| Add mandatory auth scope | Potentially breaking | Old clients migrated/permissions managed compatibly |
| Change error status/body | Potentially breaking | Old clients also handle the error contract |
| Change response `Content-Type` | Potentially breaking | Negotiation or versioned media type |
| Turn nullable field into always-absent field | Potentially breaking | Clients understand both semantics |

The word "usually" in the table is deliberate. There is no rule saying "adding a field is always safe" if clients lock down schemas with `additionalProperties: false` or deserializers reject unknown properties.

### 4.2. Old Readers Must Decide How to Handle Unknown Fields

Example of client V1 designed to ignore new fields:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderV1(
        String orderId,
        String requestId,
        String sku,
        int quantity,
        long amountMinor,
        String currency,
        String status
) {}
```

This client can read a V2 response containing `schemaVersion` and `trackingCode` without crashing the parser.

Conversely, if client V1 uses Jackson with `FAIL_ON_UNKNOWN_PROPERTIES` enabled and its DTO forbids extra fields, adding `schemaVersion` can cause the client to throw a deserialization error as soon as HTTP 201 arrives. That is why you must run **real client V1 decoding logic**, not guess from V2 code.

**Note:** `@JsonIgnoreProperties(ignoreUnknown=true)` only handles unknown fields. It **does not** fix removed fields, wrong types, or altered semantics. Required fields need separate validation after deserialization.

### 4.3. New Readers Must Handle Missing Fields

Client V2 might have DTO:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderV2(
        String orderId,
        String requestId,
        String sku,
        int quantity,
        long amountMinor,
        String currency,
        String status,
        Integer schemaVersion,
        String trackingCode
) {}
```

When reading a V1 response, `schemaVersion` and `trackingCode` may be `null`. Client V2 needs an explicit policy:

- If `trackingCode` is absent, display "No tracking information yet" or a designed state; **never** assume it has already been delivered.
- If `schemaVersion` is missing, recognize this can be V1 per contract; do not treat missing version as corrupted data while V1 remains supported.
- For new primitive `int`/`boolean` fields, some mappers default missing values to 0/false, causing "unknown" to look like a meaningful value. Prefer wrapper/optional representations when absence carries distinct meaning.

**Key constraint:** `null`, an absent field, and an empty string are not necessarily equivalent. The API must define which cases are valid in each version.

### 4.4. Do Not Add Required Request Fields Too Early

Suppose server V2 introduces a required input:

```json
{
  "requestId": "...",
  "sku": "BOOK-1",
  "quantity": 2,
  "deliveryPreference": "PICKUP"
}
```

Client V1 does not know `deliveryPreference` and keeps sending the old request. If server V2 returns 400 for the missing field, **client V1 → server V2** is broken.

Acceptable options:

- Server V2 treats the new field as **optional** during the compatibility window.
- Apply a **business-approved meaningful default**, e.g., `deliveryPreference=PICKUP` only when that is genuinely the contract.
- Use a separate V2 endpoint/media type for the new mandatory behavior while still serving V1.
- Wait until telemetry confirms client V1 has drained from the system before dropping support.

Never pick an arbitrary default just to make schema validators pass. Defaults can affect delivery, fees, legal terms, or user permissions.

## 5. Compatibility for Numbers, Enums, and Timestamps

### 5.1. Monetary Amounts: Same JSON Number, Risk of Data Loss

`amountMinor` in the example means **an integer in minor currency units**. Common pitfalls:

- Java `long` can hold values larger than JavaScript's common safe integer range (`2^53 - 1`).
- JSON numbers carry no scale or currency policy; a client might interpret `3000` as 3000 USD instead of 30.00 USD.
- Switching to decimal dollars or multiplying/dividing by 100 while keeping the same field name is a **semantic breaking change**.
- Narrowing `long` to `int` can overflow in older clients.
- Using `double` for money introduces rounding/precision errors.

When precision limits and client ecosystems demand it, define money as a **formatted decimal string** or a `{currency, minorUnits}` structure, while versioning and testing both sides when migrating representations.

### 5.2. Enums: Not Every Client Has an "UNKNOWN" Branch

Suppose V1 defines:

```text
status = CREATED | CANCELLED
```

V2 adds `SHIPPED` to the **same field**. An old client using:

```java
switch (status) {
    case CREATED -> renderCreated();
    case CANCELLED -> renderCancelled();
    default -> throw new IllegalStateException("Unknown status");
}
```

can fail on the new value even though JSON Schema V2 is valid. If client V1 maps directly to a Java enum, Jackson can fail before the `switch` even runs.

Design options:

- Provide **fallback/unknown handling** in consumers when the state does not drive hazardous actions.
- If the new state alters the core workflow nature, version the endpoint/field instead of silently expanding the enum.
- Keep order `status` stable and introduce a separate `fulfillmentState` if the domain allows.
- Test unknown enum values against the **old client**; never assume "adding an enum value is additive and therefore safe".

Never map an unknown status to `CREATED` or `AUTHORIZED` by default: that can corrupt business logic or create authorization flaws.

### 5.3. Timestamps, Timezones, and Precision

Suppose V1 returns:

```json
{"createdAt":"2026-12-12T08:00:00Z"}
```

V2 changes to:

```json
{"createdAt":1797062400000}
```

This changes type and unit, which is usually breaking. Even when both are ISO-8601 strings, altering timezone offsets, precision (milliseconds/nanoseconds), or changing semantics from "created time" to "updated time" can break client logic.

Tests should parse timestamps per contract and verify timezone/precision/reasonable bounds and business invariants, rather than comparing raw strings whose harmless formatting might vary. While the old version remains active, never silently alter field semantics.

### 5.4. IDs and Cross-Language Compatibility

Never assume text UUIDs, numeric database IDs, and Protobuf `int64` are handled identically across languages. JavaScript has integer precision limits; Go/Java/C# have differing signed/unsigned types; gRPC JSON mapping has specific rules for representing 64-bit integers.

When an API serves multiple client languages, the compatibility matrix needs at least one representative consumer per major runtime, or shared contract fixtures tested with real parsers.

## 6. Content Negotiation and Versioned Protocols

Not every change needs a `/v2` path, yet a clear strategy is needed when compatibility cannot be preserved on the same endpoint.

### 6.1. URL-Based Versioning

```http
GET /v1/orders/726f55b7-8ac1-4e3a-8ae6-e410a2858304
GET /v2/orders/726f55b7-8ac1-4e3a-8ae6-e410a2858304
```

Pros: clear routing, separate response contracts. Cons: maintaining multiple endpoints and avoiding divergent business logic.

### 6.2. Media-Type Versioning

```http
GET /orders/726f55b7-8ac1-4e3a-8ae6-e410a2858304 HTTP/1.1
Accept: application/vnd.example.order.v2+json
```

If the server serves multiple representations based on `Accept`, responses may need `Vary: Accept` so caches do not mix versions. Tests must verify:

- `Content-Type` matches the returned representation.
- Unsupported `Accept` produces the published negotiation result (typically 406 if no matching representation can be produced).
- V1 and V2 clients do not receive the wrong schema via cache/CDN.
- Security headers, error bodies, and statuses match each version's contract.

### 6.3. Schema/Event-Type Versioning

For Kafka/gRPC, versions may be tied to schema IDs, namespaces, service methods, or event types. **A number in a `schemaVersion` field does not magically create compatibility**; serializer and consumer code must still support both data shapes as defined.

**Principle:** When a representation change cannot be read safely by older clients, **provide an explicit version boundary** rather than forcing old clients to guess from the body.

## 7. Example V1 and V2 Contracts for the Order API

To build the integration test, agree on the illustrative contract:

### 7.1. V1

- `POST /orders` accepts UUID `requestId`, `sku`, and positive integer `quantity`.
- Returns `201 Created`, header `Location: /orders/{orderId}`, `Content-Type: application/json`.
- Body includes `orderId`, `requestId`, `sku`, `quantity`, `amountMinor`, `currency`, `status`.
- `amountMinor = quantity × catalog.unit_price_minor` at order placement time, with illustrative currency policy USD.
- `status=CREATED` means the order is committed per the synchronous API contract.

### 7.2. Intentionally Compatible V2

- Keep V1 requests valid; add **optional** `clientNote` if needed.
- Keep all V1 fields unchanged in name, type, and meaning.
- Add `schemaVersion=2` for the V2 representation.
- Add optional `trackingCode`; when no tracking code exists yet, it is `null` or absent per contract.
- Never silently change `status=CREATED` to mean "accepted for processing but not yet persisted".
- If an asynchronous accepted workflow is needed, introduce a `202` response under an explicit contract/version rather than unexpectedly altering 201 semantics.
- Never emit Kafka `OrderCreated` before DB commit and then use headers/schemas to hide business errors.

### 7.3. Finalizing the Expected Matrix

| Pair | Input | Output | Expectation |
| --- | --- | --- | --- |
| Client V1 → Server V1 | V1 Request | V1 Response | Old baseline passes |
| **Client V1 → Server V2** | V1 Request | V2 Response with extra fields | V1 decoder ignores unknowns; core fields and business rules preserved |
| **Client V2 → Server V1** | Request using only V1 fields | V1 Response missing new fields | V2 decoder treats tracking as unknown, does not crash |
| Client V2 → Server V2 | V1 or optional V2 Request | V2 Response | New features work per contract |

**Breaking scenario that must be caught:** Client V2 sends `clientNote` to server V1 while server V1 uses a strict JSON schema rejecting unknown fields. Version detection, omitting the new field, or a dedicated V2 endpoint is required. Never assume server V1 supports a field it never published.

## 8. JUnit: Client V1 Decoding a Real Server V2 Response

### 8.1. Setting the Test Scope

The example below uses:

- Spring Boot 3.2+, Java 17+, Spring MVC/RestClient, Jackson, JUnit Jupiter, and AssertJ.
- `@SpringBootTest(RANDOM_PORT)` to start a **real V2 HTTP server**, not just direct controller calls.
- PostgreSQL Testcontainers via `@ServiceConnection`; application migrations create the schema.
- A **V1 DTO** written independently from the published contract to simulate the old client's decoder.
- A `catalog_items` fixture priced at `1500` minor units for an isolated SKU; service V2 creates an order with `quantity=2` and `amountMinor=3000`.
- Data cleaned up by `requestId`/SKU after the test.

**Limitations:** This is sample test code for an application with an Order API/migrations matching Section 7. It does not provide the service/controller/repository itself, nor does it guarantee a real V1 SDK behaves identically to the sample DTO. For release confidence, run **real V1 client artifacts** whenever possible.

### 8.2. Illustrative Test Class

```java
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderMixedVersionHttpIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    // Client V1 contract: no schemaVersion/trackingCode.
    @JsonIgnoreProperties(ignoreUnknown = true)
    record LegacyOrderV1(
            String orderId,
            String requestId,
            String sku,
            int quantity,
            long amountMinor,
            String currency,
            String status
    ) {}

    @Test
    void v1ReaderCanConsumeRealV2ServerResponse()
            throws Exception {
        UUID requestId = UUID.randomUUID();
        String sku = "SKU-IT-" + UUID.randomUUID();

        jdbc.update("""
                INSERT INTO catalog_items (sku, unit_price_minor)
                VALUES (?, ?)
                """, sku, 1500L);

        try {
            // V1 request: DO NOT send V2's clientNote field.
            ResponseEntity<String> response = http.postForEntity(
                    "/orders",
                    Map.of(
                            "requestId", requestId.toString(),
                            "sku", sku,
                            "quantity", 2),
                    String.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            assertThat(response.getHeaders().getContentType())
                    .isNotNull();
            assertThat(response.getHeaders().getContentType()
                    .isCompatibleWith(MediaType.APPLICATION_JSON))
                    .isTrue();
            assertThat(response.getBody()).isNotBlank();

            // Evidence that V2 emits the extended representation.
            JsonNode v2Body = mapper.readTree(response.getBody());
            assertThat(v2Body.path("schemaVersion").asInt())
                    .isEqualTo(2);

            // Same payload decoded with V1 DTO (ignoring unknown fields).
            LegacyOrderV1 v1 = mapper.readValue(
                    response.getBody(), LegacyOrderV1.class);

            UUID orderId = UUID.fromString(v1.orderId());
            assertThat(v1.requestId())
                    .isEqualTo(requestId.toString());
            assertThat(v1.sku()).isEqualTo(sku);
            assertThat(v1.quantity()).isEqualTo(2);
            assertThat(v1.amountMinor()).isEqualTo(3000L);
            assertThat(v1.currency()).isEqualTo("USD");
            assertThat(v1.status()).isEqualTo("CREATED");

            // Not just parseable: Location and DB must agree.
            assertThat(response.getHeaders().getLocation())
                    .isNotNull();
            assertThat(response.getHeaders().getLocation().getPath())
                    .isEqualTo("/orders/" + orderId);

            Map<String, Object> stored = jdbc.queryForMap("""
                    SELECT quantity, amount_minor, currency, status
                    FROM orders
                    WHERE id = ? AND request_id = ? AND sku = ?
                    """, orderId, requestId, sku);

            assertThat(((Number) stored.get("quantity")).intValue())
                    .isEqualTo(2);
            assertThat(((Number) stored.get("amount_minor")).longValue())
                    .isEqualTo(3000L);
            assertThat(stored.get("currency")).isEqualTo("USD");
            assertThat(stored.get("status")).isEqualTo("CREATED");
        } finally {
            jdbc.update("""
                    DELETE FROM orders WHERE request_id = ?
                    """, requestId);
            jdbc.update("""
                    DELETE FROM catalog_items WHERE sku = ?
                    """, sku);
        }
    }
}
```

### 8.3. Reading the Test's True Meaning

This test proves:

1. A client sending a **V1 request** is still understood by server V2.
2. Server V2 returns HTTP 201/JSON with the extended `schemaVersion` representation.
3. A decoder holding the **V1 DTO contract** ignores the new fields and reads core fields accurately.
4. `amountMinor`, currency, request ID, status, and Location did not change meaning or value.
5. Real PostgreSQL contains the row after the response per synchronous contract, not just a mocked response.

**What this test does not prove:** that the live V1 binary/SDK matches the test DTO, that server V1 still works with client V2, that old Kafka consumers can read new events, or that the application serves behind production gateways/TLS properly.

### 8.4. Transactions and Fixtures Matter More Than Test Aesthetics

- `@ServiceConnection` for PostgreSQL requires Spring Boot 3.1+ and its dependencies. Depending on version, you can use `@DynamicPropertySource` with the JDBC URL/credentials.
- The schema must be created by real migrations before tests run; if JPA uses `ddl-auto=validate`, Hibernate will not create the schema for you.
- Never put `@Transactional` on the JUnit method expecting the HTTP server to roll back. `RANDOM_PORT` runs in an independent thread and transaction.
- Catalog fixtures are inserted and committed before the HTTP request. Cleanup must include outbox/foreign-key dependents if the real schema has dependent tables.
- A background relay/consumer can add side effects after the response; this test covers only HTTP + DB per setup. If a relay runs, use an isolated test profile and controlled cleanup.
- If the app switches to async 202 processing, asserting the DB immediately after the response is a **different contract**; switch to polling/tracking and verifying final state.

## 9. JUnit: Client V2 Reading a V1 Response from an HTTP Stub

For the reverse direction, run **client V2** while configuring the provider as an HTTP server serving a V1 payload, such as WireMock on a dynamic port.

### 9.1. Why Use a Stub and Its Limitations

You do not need to spin up the entire V1 system for every unit-level compatibility check. WireMock suffices to verify that the V2 decoder/HTTP client handles **published V1 response fixtures**.

However, WireMock **does not** prove the real deployed V1 artifact emits responses matching the fixture. For critical releases, add tests using a real V1 server image/artifact or contracts generated/verified from V1.

### 9.2. A Standalone Test for Consumer V2

```java
import java.util.UUID;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.github.tomakehurst.wiremock.WireMockServer;

import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.assertThat;

class NewConsumerReadsOldServerContractTest {

    @JsonIgnoreProperties(ignoreUnknown = true)
    record OrderV2(
            String orderId,
            String requestId,
            String sku,
            int quantity,
            long amountMinor,
            String currency,
            String status,
            Integer schemaVersion,
            String trackingCode
    ) {}

    final ObjectMapper mapper = new ObjectMapper();

    @Test
    void v2ConsumerAcceptsV1Representation()
            throws Exception {
        WireMockServer oldServer = new WireMockServer(
                com.github.tomakehurst.wiremock.core.WireMockConfiguration
                    .wireMockConfig().dynamicPort());
        oldServer.start();

        UUID orderId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();

        try {
            oldServer.stubFor(get(
                    urlEqualTo("/orders/" + orderId))
                .willReturn(okJson("""
                        {
                          "orderId":"%s",
                          "requestId":"%s",
                          "sku":"BOOK-1",
                          "quantity":2,
                          "amountMinor":3000,
                          "currency":"USD",
                          "status":"CREATED"
                        }
                        """.formatted(orderId, requestId))));

            String json = RestClient.create(
                    oldServer.baseUrl())
                .get()
                .uri("/orders/{id}", orderId)
                .retrieve()
                .body(String.class);

            OrderV2 decoded = mapper.readValue(
                    json, OrderV2.class);

            assertThat(decoded.orderId())
                    .isEqualTo(orderId.toString());
            assertThat(decoded.amountMinor())
                    .isEqualTo(3000L);
            assertThat(decoded.status())
                    .isEqualTo("CREATED");

            // V1 does not promise these V2 fields.
            assertThat(decoded.schemaVersion()).isNull();
            assertThat(decoded.trackingCode()).isNull();

            oldServer.verify(1, getRequestedFor(
                    urlEqualTo("/orders/" + orderId)));
        } finally {
            oldServer.stop();
        }
    }
}
```

### 9.3. Do Not Mask Bugs with Wrong Defaults

If client V2 contains logic like:

```java
String status = decoded.trackingCode() == null
        ? "DELIVERED"
        : "IN_TRANSIT";
```

then **decoding V1 successfully** still produces a wrong business outcome. A good test asserts **downstream/UI/decision logic**, such as "missing trackingCode means tracking data is not yet available", rather than merely asserting `decoded.trackingCode()==null`.

### 9.4. New Client Sending Requests to Old Server

The response fixture in the test above does not verify whether server V1 **accepts V2 requests**. If client V2 always sends `clientNote` in `POST`, server V1 may return 400 under a strict schema.

Add request compatibility tests:

- If the client knows the server is on V1, do not send `clientNote`.
- If server V1 is documented to ignore unknown input fields, prove it against real V1 server/contract.
- If the two sides cannot be compatible, use a V2 endpoint and keep V1 for old clients.

Never infer from "new client reads old response" that "new client can safely invoke old server on all operations".

## 10. Negative Tests for Incompatible Changes

A strong suite must **catch intentional contract breaks**. Examples:

### 10.1. Strict Client V1 Rejecting New Fields

```java
record StrictOrderV1(
    String orderId, String requestId, String sku,
    int quantity, long amountMinor, String currency,
    String status
) {}

ObjectMapper strictMapper = new ObjectMapper()
    .enable(com.fasterxml.jackson.databind.DeserializationFeature
            .FAIL_ON_UNKNOWN_PROPERTIES);

// When V2 JSON contains schemaVersion, strictMapper may
// throw UnrecognizedPropertyException for StrictOrderV1.
```

Do not make compatibility tests pass by disabling validation globally without aligning consumer policies. If real clients are strict, that is a **breaking change to catch**.

### 10.2. New Required Input Breaking Old Requests

Use a V1 request fixture, call server V2, and assert the expected status per contract. If V2 suddenly returns 400 because `deliveryPreference` became required, the case must fail even if OpenAPI V2 validly marks it required.

### 10.3. Dropped Field or Type Change

Create an experimental V2 response missing `amountMinor` or changing it to `"3000"`. Contract tests must detect this before old consumers crash. Jackson may coerce types under some configurations, so when the contract requires **numeric JSON**, use JSON Schema/JsonNode assertions or strict deserialization so coercion cannot hide the break.

### 10.4. Same Schema, Changed Meaning

Keep `amountMinor:3000` as a number, yet change its calculation from "post-discount total" to "pre-discount total". Type assertions stay green. You need fixtures with promotions/taxes and an independent semantic oracle verifying the outcome.

### 10.5. Unknown Enum in Old Consumers

Read a V2 response with `status="READY_FOR_PICKUP"` using client V1's strict enum parser. Without a safe fallback, the breaking test must fail. Where an `UNKNOWN` fallback is defined, verify **business logic does not perform dangerous actions**, such as auto-shipping.

## 11. Protobuf/gRPC: Binary Compatibility Differs from JSON

Protocol Buffers store fields by **field number** rather than JSON name. Changes can stay wire-compatible yet still break business semantics.

### 11.1. V1 Message

```proto
syntax = "proto3";

package orders.v1;

message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;
  string status = 4;
}
```

### 11.2. Relatively Safe Extension in V2

```proto
syntax = "proto3";

package orders.v1;

message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;
  string status = 4;

  optional string tracking_code = 5;

}
```

Rules:

1. **Preserve field numbers** of active fields. Never change field `2` from `amount_minor` to `tax_minor`.
2. When removing a published field, mark its deleted number `reserved` (and name if needed) so old numbers are never reused for new meanings. Do not mark never-used numbers as "deleted" without schema history.
3. Add new fields using **unused numbers**; when older consumers do not recognize them, binary parsers can typically skip or preserve unknown fields depending on runtime and flow.
4. Do not rely on unknown-field preservation when messages pass through JSON conversion, DTO mapping, or message reconstruction: unknown fields can be lost.
5. `optional` in proto3 gives clearer presence semantics than default scalars; when V1 omits a field, consumer V2 must handle `hasTrackingCode()`/absence per the generated API.
6. Changing field type, wire type, field number, repeated/singular, `oneof`, or service methods requires dedicated compatibility analysis; never infer from `proto3` syntax that every edit is safe.

### 11.3. Adding Enum Values Still Carries Risk

Suppose a status message uses a Protobuf enum instead of a string. Older and newer runtime binary parsers represent unknown enum values differently. Clients might parse the message yet fail in exhaustive switches that do not know the new state.

Never default an unknown enum value to `CREATED`. Test with **generated code from both old and new versions** whenever enums drive state decisions.

### 11.4. gRPC Method and Service Compatibility

Server V2 adding a new RPC method normally does not force client V1 to call it, yet:

- Deleting or renaming a service or RPC called by client V1 is breaking.
- Changing old request/response message obligations can break even when the RPC endpoint remains.
- Changing auth metadata, deadlines, or error/status code mappings can break applications.
- Altering streaming flows (unary → streaming, ordering, termination) is not a simple additive field change.

Tests should use **gRPC clients/stubs generated from proto V1** calling a **real V2 server** over a channel, checking metadata, payloads, deadlines, and status codes. A unit test calling the service implementation inside the JVM does not verify HTTP/2/gRPC framing or serialization.

### 11.5. gRPC Test Matrix

| Scenario | Client/Stub | Server | Expectation |
| --- | --- | --- | --- |
| Legacy RPC | Generated V1 | V2 live gRPC | Method still exists, old messages parse accurately |
| New RPC | Generated V2 | V1 | Fails intentionally or uses feature detection/fallback; never assumes method exists |
| Message field added | Generated V1 | V2 | Old fields are not misparsed |
| Old message replay | Generated V2 | V1 Payload | New optional field absent, semantics clear |
| Unknown enum | Generated V1 | V2 | Safe fallback/error per domain |
| Metadata/auth changed | V1 | V2 | Does not unintentionally raise scopes or reject old clients outside policy |

## 12. Avro/Kafka: Writer Schema and Reader Schema

With Kafka, producers and consumers do not necessarily run the same version, and V1 data can stay in topics **long after** all services upgrade to V2.

### 12.1. Avro Writer/Reader Resolution

Schema V1:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.orders",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"},
    {"name": "currency", "type": "string"}
  ]
}
```

Schema V2 adds a field with a default:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.orders",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"},
    {"name": "currency", "type": "string"},
    {"name": "trackingCode", "type": ["null", "string"],
     "default": null}
  ]
}
```

**Two distinct checks:**

- **Writer V1 → Reader V2:** writer lacks `trackingCode`; reader V2 can apply `default:null` when schema resolution runs properly. This is **backward data compatibility**.
- **Writer V2 → Reader V1:** reader lacks `trackingCode` and can skip the extra field present in the writer schema. This is **forward data compatibility**.

In Avro, union ordering and defaults must obey schema rules; e.g., `["null","string"]` with default `null` is chosen for clarity. Never apply a habit of "missing fields always equal null" blindly to every schema system or JSON DTO.

**Important:** Avro decoding uses both the **writer schema** and **reader schema** via the appropriate serialization/registry mechanism. Parsing plain JSON text never proves Avro schema resolution works.

### 12.2. Schema Registry Compatibility Modes

A schema registry commonly supports policies such as:

| Policy | Meaning by Writer/Reader | Scope |
| --- | --- | --- |
| `BACKWARD` | New reader reads previous version's writer per tool | Usually checks one version back |
| `FORWARD` | Old reader reads new writer | Usually checks one version back |
| `FULL` | Both directions | Usually checks one version back |
| `BACKWARD_TRANSITIVE` | New reader reads all historical versions in scope | Full history per registry |
| `FORWARD_TRANSITIVE` | All historical readers read new writer | Full history per registry |
| `FULL_TRANSITIVE` | Both directions across relevant historical versions | Full history per registry |

Policy names and exact checking rules vary by **schema type, registry implementation, and configuration**. A schema reported compatible can still break clients due to changes in semantics, enums, retry behavior, or event keys.

### 12.3. Critical Check for Event Replay

Suppose consumer V2 deploys today while the Kafka topic still holds V1 events due to retention/replay:

```text
2025-12: Producer V1 writes OrderCreated V1
2026-12: Consumer V2 replays old offsets
       -> must read V1 events without requiring trackingCode
       -> must update read model accurately
```

A test publishing only **new V2 events** for consumer V2 to read does not test V1 replay. Store V1 fixtures/serialized bytes per contract, publish them into Kafka Testcontainers, consume with **real consumer V2**, and assert read-model/DB state after convergence.

### 12.4. Valid Schema Does Not Guarantee Business Correctness

If event V2 still looks like:

```json
{"orderId":"...","amountMinor":3000,"currency":"USD"}
```

yet `amountMinor` changed meaning to **pre-discount total**, the schema registry may still report compatibility. Ledger consumer V1 will record the wrong amount.

Integration tests need an independent oracle—such as price, discount, tax fixtures, and transaction source data—to cross-check events against authoritative data **and** business rules rather than comparing two copies of the same wrong number.

### 12.5. Keys and Partitions Are Also Part of the Contract

A V2 producer switching Kafka keys from `orderId` to `customerId` can keep the value schema identical while altering partitioning/ordering, causing consumers to process events out of order. Therefore test:

- Topic names, message keys, event types/schema IDs.
- Event IDs and idempotency keys.
- Ordering per aggregate when workflows depend on it.
- Consumer duplicate handling under Kafka at-least-once delivery.
- Correlation IDs and trace metadata in headers per policy.

Value schema compatibility alone is **not** enough to guarantee ordering and idempotency.

## 13. Running Two Versions Against One Database: Expand–Migrate–Contract

Compatible HTTP/Protobuf/Kafka contracts still fail rollouts if database migrations break older code.

### 13.1. Expand

Instead of renaming or dropping columns immediately, add a compatible new column:

```sql
ALTER TABLE orders
    ADD COLUMN tracking_code VARCHAR(120);
```

During this phase:

- Server V1 can still read/write the old columns.
- Server V2 starts writing `tracking_code` when available.
- The new column is **nullable** so V1 rows do not fail.
- ORM mappings and SQL queries in V1 code must be tested against the new schema; never assume every `SELECT *` or stored procedure survives unchanged.

### 13.2. Migrate

When transitioning to a new representation:

1. Use dual-read or dual-write temporarily if designed for it.
2. Backfill historical data from an authoritative source.
3. Monitor null ratios and invalid data with metrics/schema queries.
4. Run V1 and V2 applications together against the expanded schema and verify both read/write properly.
5. Preserve business invariants on amounts, statuses, idempotency, and outbox.

For money or statuses, **never backfill arbitrary dummy values** just to satisfy `NOT NULL`.

### 13.3. Contract

Only when no old application or consumer needs the legacy field/schema should breaking cleanup run—such as dropping columns, tightening enums/constraints, retiring endpoints, or removing fallbacks.

Having "deployed server V2" does not prove all mobile apps, consumers, or rolling V1 pods are gone. Use telemetry, version support commitments, and a published deprecation schedule.

### 13.4. Database Upgrade Test Matrix

| DB Schema | Application | What to Verify |
| --- | --- | --- |
| V1 | App V1 | Baseline |
| **Expanded V2** | **App V1** | Old app still reads/writes new schema |
| Expanded V2 | App V2 | New app reads old rows with null tracking |
| Expanded V2 | App V1 and V2 concurrently | Neither breaks the other's requests/transactions |
| Contracted V3 | App V2 | New behavior works |
| Contracted V3 | App V1 | **No longer a supported combination** once deprecation ends |

Flyway/Liquibase Testcontainers tests must execute **real migrations**, not hand-create matching tables and claim compatibility. When rolling compatibility is required, test against **real artifacts/schemas of all supported versions**.

## 14. Transactions and Asynchronous Messaging During Rollouts

```mermaid
flowchart LR
    C1["Client V1"] --> LB["Gateway / load balancer"]
    C2["Client V2"] --> LB
    LB --> S1["Server V1"]
    LB --> S2["Server V2"]
    S1 --> DB[("PostgreSQL<br/>expanded schema")]
    S2 --> DB
    S2 --> O["Transactional outbox"]
    O --> K["Kafka<br/>events V1/V2"]
    K --> R1["Consumer V1"]
    K --> R2["Consumer V2"]
    R1 --> P[("Read model")]
    R2 --> P
```

Each boundary has compatibility rules to preserve:

- **HTTP request:** client V1 must still be understood by server V2.
- **HTTP response:** client V1 must decode server V2 responses.
- **Database:** servers V1 and V2 must both operate safely on the expanded schema.
- **Outbox payload:** old and new events deserialize per policy.
- **Kafka replay:** consumer V2 reads V1 events retained in topics.
- **Consumer semantics:** consumer V1 does not misinterpret V2 events as different states.
- **Read model:** idempotency and versioned updates prevent duplicate or corrupted state.

An API returning 201 with a DB row present **does not** prove consumer V1 can read Kafka event V2. A compatible schema registry check **does not** prove order/outbox transaction atomicity. Test each boundary directly.

### 14.1. Release Ordering That Reduces Risk

A common sequence:

1. Apply the **expand** migration (new schema, old code still works).
2. Upgrade readers/consumers to accept both old and new data.
3. Upgrade writers/servers to emit new data/fields once allowed.
4. Monitor old client/consumer traffic share; maintain application rollback readiness.
5. Backfill and validate data; only after the support window closes, execute **contract**.

This is not an absolute order for every system, yet the core principle holds: **consumers must be ready before producers emit payloads old consumers cannot understand**, or else use a versioned channel.

### 14.2. Cross-Version Retries and Idempotency

Both V1 and V2 clients may resend the same `requestId` on timeouts. Server V1 and V2 must agree on idempotency key semantics, preventing:

- V1 writing an order, then V2 receiving a replay and writing a second order.
- V2 altering key format so V1 treats it as a new request.
- Emitting both V1 and V2 outbox events for one business operation.
- Old and new consumers concurrently applying duplicate side effects to the same read model.

Concurrency tests can send two requests with the same key across two server versions and assert **one final business effect**, not necessarily one HTTP attempt. Testing this axis requires two real server instances/versions or a controlled staging environment; a single MockMvc test cannot prove it.

## 15. Consumer-Driven Contracts and Cross-Version Testing

### 15.1. Why Not Just Diff Two OpenAPI Files?

An OpenAPI diff highlights changed fields, types, required flags, statuses, and media types. Yet it does not know:

- Whether client V1 uses a strict or lenient deserializer.
- Whether client V1 has an enum `switch` lacking a safe default.
- Whether application V2 changed the semantics of `amountMinor`.
- Whether retries, transactions, and idempotency remain intact.
- Whether server V2 actually implements the OpenAPI spec or only updated the spec file.
- Whether real Kafka consumer V1 can still parse V2 bytes.

Therefore combine **spec compatibility** with **executable contract tests**.

### 15.2. Consumer-Driven Contracts

Tools like Pact capture the exact interactions consumers rely on:

- Request method, path, headers, and body.
- Response status, headers, and body.
- Required fields, types, and matchers for dynamic fields.
- Error branches that real clients handle.

In producer V2's CI, verify the contracts published by consumer V1. Even so, a single contract example does not automatically cover every enum, state machine, DB transaction, or consumer version. Pair contract tests with integration tests for core invariants.

### 15.3. Compatibility Fixtures Must Be Independent

A reliable fixture layout:

```text
contracts/
  http/
    order-v1-created.json
    order-v2-created.json
    order-v1-error.json
  events/
    order-created-v1.avro-bytes
    order-created-v2.avro-bytes
  proto/
    old-order-created.bin
    new-order-created.bin
```

The directory tree above is **merely an example of organizing test data**, not an instruction to create extra files in this task.

Fixtures must be reviewed and tied to published contract versions—never regenerated wholesale from **server V2** and treated as "V1 evidence". Doing so can hide bugs shared by both sides while tests stay green.

### 15.4. Do Not Mock Both Sides

If you mock both client V1 and server V2 in the same test, you have not proven any real implementation is compatible. Ensure at least one side is a real implementation:

- **Real V2 server + fixed V1 client artifact/DTO**.
- **Real V2 client + V1 server artifact or verified stub**.
- **Real V2 producer + V1 consumer code/serializer**.
- **Real V2 consumer + persisted V1 event bytes**.

Where deep runtime compatibility is critical, prefer **built artifacts from each version** running against real servers/containers per the test matrix.

## 16. Designing the CI Matrix and Managing Cost

### 16.1. Recommended Test Tiers

| Tier | Tools / Environment | What It Catches | When to Run |
| --- | --- | --- | --- |
| Static API/schema diff | OpenAPI/JSON Schema/Proto/Avro compatibility checkers | Obvious structural breaks | Every PR |
| Serialization tests | Jackson, Avro, Protobuf generated code across versions | Decode/encode/missing fields/unknown enums | Every PR |
| Consumer contracts | Pact/fixtures verified from client V1 | V2 server preserves behavior client V1 requires | Every API release PR |
| HTTP cross-version | V2 Spring server + V1 client, V2 client + V1 stub/server | Transport, status, JSON, headers, auth | Every major PR |
| DB compatibility | PostgreSQL Testcontainers + Flyway/Liquibase | Expanded schema works with old/new code | When migrations change |
| Kafka compatibility | Kafka Testcontainers + V1/V2 producer/consumer | Event decoding, topic/key, semantics, replay | When events change |
| Rolling deployment test | Two app versions concurrently + shared test DB/broker | Races, request routing, idempotency | Nightly/release |
| Provider sandbox | Real provider with test credentials | Real auth/quota/schemas | Controlled pipeline |
| Staging canary | Production-like infrastructure | Deployment/version coexistence | Before major rollouts |

You do not need to run every combination on every PR if too expensive. However, enforce an explicit "**minimum supported client/server version**" policy; never drop V1 tests merely because V2 is latest.

### 16.2. Risk-Based Decision Matrix

Example:

```text
Client versions supported: V1, V2
Server versions during rollout: V1, V2

Required:
  C1 -> S2   (old client survives new server)
  C2 -> S1   (new client tolerates old server)
  C2 -> S2   (new functionality)
  C1 -> S1   (old baseline)

Kafka:
  P2 -> C1   (new producer, old consumer)
  P1 -> C2   (old events/replay, new consumer)
```

If the organization forbids client V2 from calling server V1, enforce that via **routing/feature gates/capability negotiation**, rather than letting requests hit random V1 pods and dismissing failures as "out of scope".

### 16.3. Tracing and Security Under Mixed Versions

- `X-Correlation-Id` or trace context links logs from two versions within a single request.
- Never alter auth header names, token audiences, or scopes in V2 without a client migration path.
- With W3C `traceparent`, outbound spans may have a different span-id than inbound while sharing the same trace; test the relationship rather than byte-for-byte equality.
- Never forward bearer tokens to unrelated services solely for compatibility.
- Logs and contract fixtures must never contain real tokens, PII, or secrets.
- Record caller/callee versions in telemetry per policy; never trust unauthenticated client version strings for security decisions.

### 16.4. Fixtures and Cleanup

- PostgreSQL Testcontainers uses real schemas/migrations with unique business IDs/`requestId` per test.
- When the HTTP server runs on `RANDOM_PORT`, server-committed data is not rolled back by `@Transactional` on the JUnit method.
- Kafka Testcontainers needs isolated topics, consumer groups, event IDs, and offset strategies; use correlation IDs to avoid reading messages from other tests.
- WireMock servers use dynamic ports; reset stub history between test methods.
- Never `TRUNCATE` shared databases, delete another runner's topics, or bind fixed ports in CI.
- Use deadlines/polling for eventual consistency, never arbitrary `Thread.sleep`.

## 17. Diagnosing Compatibility Failures: From Symptom to Root Cause

| Symptom | Possible Cause | Evidence to Inspect |
| --- | --- | --- |
| Mobile V1 gets 201 yet crashes on JSON | Extra field + strict deserializer | Raw versioned schema, V1 decoder exception |
| Client V2 calls server V1, gets 400 | Client sends new field/validation | V2 request vs. OpenAPI V1, server logs |
| Client V1 reads amount off by ×100 | Unit/semantic change | Money contract, price fixtures, authoritative DB |
| Client V1 crashes on enum SHIPPED | Enum set expanded without unknown fallback | V1 DTO/parser and state machine |
| Cache returns wrong V1/V2 representation | Missing `Vary`/cache key/`Accept` | Response Content-Type, Vary, cache headers |
| gRPC receives UNIMPLEMENTED | Client calls RPC absent on old server | Service descriptor and version routing |
| Protobuf decodes with missing field | Absent/default field or transform stripped unknowns | Wire bytes and generated client version |
| Avro consumer V2 fails to replay V1 | New reader lacks default or schema resolution broken | Writer V1 schema, reader V2 schema |
| Schema registry compatible yet ledger wrong | Changed semantics of amount/status | Independent business oracle |
| Server V1 fails startup after migration | Dropped/renamed column too early | Migration history and V1 SQL |
| Kafka consumer fails during rollout | Producer V2 emits new field/enum/key | Raw event/version, old consumer logs |
| Duplicate order after cross-pod retry | Idempotency key semantics changed | DB unique constraint, request correlation |
| Passes alone, fails in parallel CI | Shared fixture/schema/topic namespace | Test IDs, DB/container lifecycle |
| 201 returned before commit | Changed HTTP/transaction semantics | Server transaction trace + post-response DB query |
| Error response fails to parse | V2 altered error body/status/content type | Contract fixtures for 4xx/5xx |

**Analysis workflow:** Start with the **exact version pair** and **request/response direction**, then isolate whether the break is transport, schema, semantic, or runtime. Never patch "ignore unknown" on the client if the real bug is **changed monetary meaning**.

## 18. Practice Exercise: Enrollment API Across Three Versions

**Context:** A learning platform runs `Enrollment API`, PostgreSQL, an outbox, and Kafka.

V1 Contract:

```json
{
  "enrollmentId": "c984ee55-4526-4332-ae5d-b610d6037e13",
  "learnerId": "learner-42",
  "courseId": "course-7",
  "state": "ENROLLED"
}
```

V2 wants to add:

```json
{
  "enrollmentId": "c984ee55-4526-4332-ae5d-b610d6037e13",
  "learnerId": "learner-42",
  "courseId": "course-7",
  "state": "ENROLLED",
  "schemaVersion": 2,
  "completionDeadline": null
}
```

V3 plans to change `state=ENROLLED` to `state=ACTIVE` and replace `courseId` with `programId`.

### 18.1. Classifying the Changes

| Change | Potentially Compatible? | Reason |
| --- | --- | --- |
| V2 adds `schemaVersion` | Conditionally | Client V1 must tolerate extra fields |
| V2 adds optional `completionDeadline` | Conditionally | Client V2 must handle server V1 omitting the field |
| V3 drops `courseId` | Breaking | Clients V1/V2 still read `courseId` |
| V3 changes `state=ACTIVE` | Breaking or high risk | V1/V2 enums do not recognize ACTIVE; semantics must align |
| V3 replaces `courseId` with `programId` of same string type | **Semantically breaking** | Referenced entity has a different meaning despite remaining a string |

### 18.2. Practice Requirements

1. Write V1 and V2 DTOs/decoders (in Java/Jackson or your project's runtime).
2. Write a test for **V1 decoder reading V2 response**; verify old fields/values are preserved.
3. Write a test for **V2 decoder reading V1 response**; absent `completionDeadline` is handled safely.
4. Use Spring Boot `RANDOM_PORT` + PostgreSQL Testcontainers to call `POST /enrollments` with a V1 request and query committed data afterward.
5. For V3, design a deprecation path **preserving old fields** during transition or exposing a separate V3 endpoint.
6. Model the `EnrollmentCreated` V1/V2 event in Avro or Protobuf; verify old events are readable by the new consumer.
7. Test enum `ACTIVE` against consumer V1; verify safe fallback/error rather than blindly mapping to ENROLLED.
8. Use Kafka Testcontainers and a real consumer when proving read models, not just passing JSON Schema.
9. Build a client V1/V2/V3 × server V1/V2/V3 matrix marking the exact **supported** combinations per rollout stage.
10. Update CI gates to block writer V3 from emitting messages that break consumer V1 while consumer V1 is still active.

### 18.3. Suggested Solution Table

| Scenario | Expectation |
| --- | --- |
| Client V1 + Server V2 | Parses old fields; state semantics unchanged |
| Client V2 + Server V1 | Missing deadline does not crash or falsely mean completed |
| Client V1 + Server V3 keeping old fields | Passes only if enums/meanings remain valid for V1 |
| Client V1 + Server V3 dropping old fields | Compatibility fails; versioned endpoint needed |
| Consumer V2 replays Kafka event V1 | Decodes and updates read model accurately per V1 event |
| Consumer V1 reads event V2 | Passes only if both schema and semantics stay valid |
| Server V1 on expanded DB | Starts and reads/writes V1 enrollments cleanly |
| Two requests with same idempotency key across V1/V2 | Only one final enrollment/business effect |
| Server V3 returns 202 instead of 201 | Valid only if published as an explicit contract/version tolerated by clients |
| Unknown enum from V3 | Must not automatically count as succeeded/completed |

### 18.4. Self-Assessment Questions

1. **What does backward data compatibility mean?** A new reader reads data produced by an old writer within the published version range.
2. **Is client V1 reading server V2 backward data compatibility?** Along the HTTP response direction, that is **an old reader reading a new writer**, i.e., forward data compatibility.
3. **Why is adding an optional field not always safe?** Older clients may strictly reject unknown properties.
4. **Why can defaulting a new field to `false` or `0` be dangerous?** It can conflate missing/unknown with a real business value.
5. **Why is changing `amountMinor` from minor units to major units breaking even while remaining a JSON number?** Clients misinterpret values and may miscalculate billing/ledger entries.
6. **Why must Protobuf never reuse field numbers?** Old decoders may interpret bytes of the new field as the old field with wrong meaning.
7. **Why does an Avro V2 reader need a default when adding a field?** To supply a value during schema resolution when reading writer V1 data that omitted the field.
8. **Does FULL compatibility prove semantic compatibility?** No; schema/registry checks do not know full business invariants.
9. **Why test consumer V2 replaying V1 messages?** Kafka retention/reprocessing preserves historical records after producers upgrade.
10. **Why must DB migrations expand first before dropping old fields?** So old and new application versions can run concurrently during rollout.
11. **What must a V2 client calling a V1 server test beyond the response?** The V2 request body sent to V1, auth, status/errors, missing fields, and business behavior.
12. **Does a test with a hand-written V1 DTO prove the real V1 mobile artifact?** Not completely; test against published/verified old SDKs/binaries or consumer contracts.
13. **Does HTTP 201 guarantee Kafka consumers finished?** No; verify outbox/broker/consumer across each boundary.
14. **When is a new versioned endpoint needed?** Whenever semantics or representations cannot be preserved safely for currently supported clients.

## 19. Checklist Before Concluding Two Versions Are Compatible

- [ ] I explicitly state **client version, server version, writer, reader, and request/response direction**.
- [ ] A V1/V2 support matrix exists covering the two critical pairs: old client/new server and new client/old server.
- [ ] I do not confuse data-level backward/forward compatibility with product phrasing like "new server is backward-compatible with old client".
- [ ] V1 requests are still accepted by server V2 while supported by the contract.
- [ ] Client V1 reads real V2 responses and handles unknown fields per policy.
- [ ] Client V2 reads V1 responses and handles missing/null/default values without business errors.
- [ ] HTTP status, headers, Content-Type, media-type negotiation, and error responses stay stable or clearly versioned.
- [ ] Required fields, enum values, numeric representations, currencies, timestamps, and ID semantics are tested.
- [ ] Units, field meanings, state machines, and 201/202 commit timing are never silently altered.
- [ ] With Protobuf, old field numbers stay intact, deleted numbers are reserved per history, and unknown enums are handled deliberately.
- [ ] With Avro/Kafka, both writer V1/reader V2 and writer V2/reader V1 are checked per the supported matrix.
- [ ] Schema registry compatibility mode and transitive scope are configured properly and never substituted for semantic assertions.
- [ ] Event keys/topics/ordering/idempotency/correlation are never changed arbitrarily just because the value schema is compatible.
- [ ] New consumers have replay tests for historical events retained in Kafka.
- [ ] Real PostgreSQL runs migrations and both V1/V2 servers work on the expanded schema when rollouts require it.
- [ ] Contract migrations run only after older versions reach planned end-of-support.
- [ ] HTTP tests use real servers/HTTP clients or verified fixtures; never mock both sides and claim compatibility.
- [ ] Tests include independent business oracles for money, statuses, quantities, and transactions.
- [ ] Live HTTP tests query the DB after commit rather than relying on JUnit `@Transactional` to roll back server data.
- [ ] Messaging tests wait for downstream via deadlines/correlation rather than inferring consumer completion from an outbox row.
- [ ] Fixtures are versioned, reviewed, and never regenerated entirely from the new implementation.
- [ ] CI preserves released V1 artifacts/clients/schemas for reference.
- [ ] Parallel tests use isolated business IDs, Redis/Kafka namespaces, and targeted cleanup rather than wiping shared data.
- [ ] Logs/traces never leak tokens, PII, or sensitive data.
- [ ] Failure reports pinpoint the exact version pair and transport/schema/semantic/runtime layer.
- [ ] Releases enforce telemetry/deprecation gates before dropping compatibility.
- [ ] Conclusions name **the exact versions tested**, rather than simply stating "compatible".

## Key Takeaways

**Data compatibility is a directional relationship between a writer and a reader, not a generic label stamped onto an API.** Old clients must read new servers; new clients must tolerate old servers; new consumers must replay historical events; older applications must survive expanded database schemas. Adding fields can be safe when readers tolerate unknown/missing fields, whereas changing enums, currency units, status meanings, or transaction boundaries can break business rules even when JSON/Protobuf/Avro still decodes. Test with a **cross-version matrix** using real HTTP/gRPC/Kafka clients or verified contract fixtures combined with **JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, transactions, idempotency, and bounded polling**. Declare compatibility only when **structure, semantics, and side effects across all supported boundaries** pass in CI.
