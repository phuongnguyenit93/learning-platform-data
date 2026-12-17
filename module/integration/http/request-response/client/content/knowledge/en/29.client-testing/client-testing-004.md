# Verifying Method, Path, Query, Headers, and Request Body

## 1. Why Must You Test the **Request the HTTP Client Actually Sends**?

This lesson belongs to the **Client Testing** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on building reliable HTTP clients for service integration: constructing URIs, headers, methods, and bodies; reading responses; authentication; timeouts; retries; connection management; and handling abnormal network scenarios.

Assume the Order Service calls the Partner Inventory API to reserve an item:

```http
POST /v1/reservations?channel=WEB HTTP/1.1
Host: inventory.partner.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: idem-001

{
  "order_id": "ord-42",
  "sku": "SKU A/B",
  "quantity": 2
}
```

A unit test that only mocks `InventoryGateway.reserve()` and checks that the method returns `ReservationResult` can stay completely green even when the underlying HTTP code:

- Mistakenly uses `GET` instead of `POST`.
- Drops the `/v1` prefix or introduces double slashes in the path.
- Sends `sku` as an improperly encoded path fragment, turning `/` into a path separator.
- Sends `channel=WEB` in the body instead of the query per API contract.
- Omits `Authorization`, `Content-Type`, or `Idempotency-Key`.
- Uses field `orderId` instead of `order_id`.
- Double-encodes a JSON string inside the JSON object or sends the wrong quantity.
- Constructs the right request on the first attempt yet drops the idempotency header on the retry attempt.

**What needs testing is the HTTP request at the integration boundary — the method, request target, query, headers, and body observable by the downstream — not merely Java logic before serialization.**

### Learning Objectives

After this lesson, you can:

1. Distinguish **outbound HTTP request contract tests** from business unit tests, server/controller tests, and end-to-end tests.
2. Accurately verify HTTP method, path, query parameters, request headers, and request body.
3. Test URI encoding, Unicode, spaces, `+`, `/`, `?`, `&`, repeated query parameters, and empty values.
4. Test header case-insensitivity, required/forbidden headers, Bearer authentication, and idempotency without leaking secrets.
5. Compare JSON bodies **structurally/semantically** or **byte-for-byte** depending on the contract, including null/missing and unknown fields.
6. Use `MockRestServiceServer` for Spring `RestClient` and a local HTTP server (e.g., OkHttp MockWebServer) for JDK `HttpClient` and Spring `WebClient`.
7. Test retries, timeouts, redirects, and streaming when they alter the request sent.
8. Build positive/negative test matrices, assert exact request counts, and prove wrong requests are **not** sent.
9. Avoid brittle tests tied to automatic headers, dynamic ports, unimportant query order, or JSON formatting.

**Technical context:** Java 17+, Spring Framework 6.1+ for `RestClient` and `MockRestServiceServer.bindTo(RestClient.Builder)`, Spring WebFlux for `WebClient`, JUnit 5, and MockWebServer examples using the `okhttp3.mockwebserver` package of OkHttp 4.x. With OkHttp 5.x or other Spring versions, packages/APIs and test dependencies may differ; adjust per your project's BOM. Illustrative snippets clearly note where imports/configuration must be supplied.

## 2. What Does a "Correct Request" Mean?

Before writing test code, turn the Partner API contract into an **input → HTTP wire contract** table.

| Component | Example contract | What to assert |
|---|---|---|
| Method | `POST` | Exactly `POST`, not `PUT` or `GET` |
| Scheme/authority | `https://inventory.partner.example` | Approved origin/host; never switch to a host outside the allowlist |
| Path | `/v1/reservations` | Correct prefix, segments, encoding, no query leaking into path |
| Query | `channel=WEB` | Key `channel` with value `WEB`, no unintended duplicates outside contract |
| Header `Authorization` | `Bearer <token>` | Correct scheme and fake test token; never leak tokens in logs |
| Header `Content-Type` | `application/json` | Body sent in JSON representation |
| Header `Accept` | `application/json` | Client requests appropriate response format |
| Header `Idempotency-Key` | Stable key for the same business intent | Sent on side-effecting requests, kept unchanged across retries |
| Request body | JSON object with `order_id`, `sku`, `quantity` | Correct field names, types, values, required/null |
| Request count | 1 on success; explicit retry policy | No unexpected duplicates outside retry contract |
| Forbidden headers | Cookies/user tokens outside audience | No accidental forwarding of sensitive data |

### 2.1. Five Perspectives of a Request

```mermaid
flowchart LR
    A[Business input] --> B[Gateway method]
    B --> C[URI builder + headers + body serializer]
    C --> D[HTTP client transport]
    D --> E[Mock server / Partner API]
    E --> F[Test asserts observed request]
```

Placing tests at multiple boundaries makes sense:

- **Pure unit test:** verifies validation and mapping of business values → request DTO.
- **Client contract test:** captures the HTTP request via a fake transport or mock HTTP server, verifying method/path/query/headers/body.
- **Integration test:** uses production-like codecs/request factories/connectors, verifying requests against a local HTTP server.
- **Consumer-driven contract:** uses OpenAPI/fixtures or contracts published by the API owner to avoid testing against wrong self-made assumptions.

**Never mock the gateway method being tested.** If testing `reserve()` and stubbing `when(gateway.reserve(...)).thenReturn(...)`, you are only testing the mock, not the HTTP request.

### 2.2. Distinguishing Application Contract from Transport Details

An HTTP client may automatically add `Host`, `Content-Length`, `User-Agent`, `Accept-Encoding`, `Connection`, or HTTP/2 pseudo-headers. Do not write a test asserting "exactly 5 headers, no others" unless the downstream truly requires it.

Distinguish:

- **Contract-mandated:** method, route, query, auth, content type, idempotency, body schema.
- **Transport-determined details:** chunked transfer, content length when streaming, header ordering, header name casing, HTTP/1.1 vs. HTTP/2 when upstream supports both.
- **Information forbidden from leaking:** cookies/tokens/correlations from another caller, raw user data outside the contract.

Tests should be **strict on behavior**, yet **loosely coupled to non-semantic formatting**.

## 3. Verifying HTTP Method and Request Count

### 3.1. Method Is Part of Semantics

| Method | Common purpose | Watch out for in tests |
|---|---|---|
| `GET` | Fetch resource | Do not attach an uncontracted body; check query and conditional headers |
| `HEAD` | Metadata/headers | Response body must not be used as GET; assert method |
| `POST` | Create/execute operation | Right body; idempotency key if applicable; uncertain outcome on timeout |
| `PUT` | Create/replace representation at URI | Idempotent semantics depend on operation; check path/body/ETag |
| `PATCH` | Partial update | Media type and missing/null/operation semantics |
| `DELETE` | Delete | Path, conditional header, request body only when contract allows |
| `OPTIONS` | Capabilities or browser CORS preflight | Server-side Java clients do not generate browser CORS preflights |

**Never test the method merely by seeing a 200 response.** A fake server might return 200 for any method, letting a test stay green if the `method` assertion is missing.

### 3.2. Method Assertions Must Sit Near the HTTP Boundary

For example, the fake server records:

```text
RecordedRequest.method = POST
RecordedRequest.path   = /v1/reservations?channel=WEB
```

The test must assert:

```java
assertEquals("POST", recorded.getMethod());
assertEquals("/v1/reservations?channel=WEB",
             recorded.getPath());
```

`recorded` here is a request from MockWebServer (OkHttp 4.x). If query parameter order is not part of the contract, **do not** compare `getPath()` as a literal string; parse the query into keys/values and assert them instead, as detailed in section 4.

### 3.3. Checking Request Count and Ordering

A test can assert `POST /reservations` first and `GET /reservations/{id}` second if the workflow requires it. With a test server maintaining a request queue:

- `takeRequest(timeout)` must have a timeout so the test does not hang forever if the client sends nothing.
- After the final expectation, assert **no unexpected requests** within an appropriate time window.
- With retries, assert exact attempt counts and verify key/body do not change unintentionally.
- With concurrent/async calls, do not depend on request order unless the contract mandates it; match safely by operation/correlation.

A fake server returning the right response without checking call counts will fail to catch a client accidentally sending the operation twice.

## 4. Verifying Path: Segments, Base URL, Encoding, and Boundaries

A path is not an arbitrary string. It consists of **path segments**; `/` separates segments, so dynamic values containing slashes must be handled per contract.

### 4.1. Checking Only the Route Template Is Not Enough

Assume the API expects:

```text
GET /v1/items/{sku}
```

With `sku = "SKU A/B"`, the server may expect a single segment with the slash percent-encoded, or reject SKUs containing slashes. If the client concatenates strings:

```java
// Do not use raw string concatenation with uncontrolled input.
String path = "/v1/items/" + sku;
```

then `SKU A/B` can turn into multiple path segments or fail URI creation. You need a URI builder and a clear contract on how `/` inside an identifier is encoded; some proxies/servers decode or reject encoded slashes by policy.

**Do not assume encoded slashes pass through every reverse proxy.** If upstream does not support them, use a query parameter or another opaque identifier per contract; never "double encode" to bypass a proxy.

### 4.2. Testing Common Error-Prone Cases

| Input value | Risk | What to assert |
|---|---|---|
| `"ABC 123"` | Space left raw/improperly encoded | Valid request target, server receives exact value |
| `"A+B"` | `+` interpreted as space in query-form decoding | After decoding, value remains `A+B` |
| `"A/B"` | Slash becomes a path separator | Follows encode/reject policy appropriately |
| `"A?B"` | `?` starts an unintended query | Server receives exact identifier |
| `"A#B"` | `#` indicates a URI fragment (not sent over HTTP) | Identifier properly encoded, suffix not lost |
| `"A&B"` | `&` breaks query structure | Does not create an unexpected query param |
| `"đèn bàn"` | Unicode encoded improperly | Correct UTF-8 round-trip |
| `"../admin"` | Path traversal or normalization | Rejected/encoded per contract, never escapes resource scope |
| `""` or null | Empty/missing segment | Validated before sending if ID is required |

### 4.3. Using `pathSegment` When You Want a Single Segment

In Spring's URI builder:

```java
URI uri = UriComponentsBuilder
        .fromUriString("https://inventory.partner.example")
        .path("/v1/items")
        .pathSegment("{sku}")
        .encode()
        .buildAndExpand(sku)
        .toUri();
```

`UriComponentsBuilder` belongs to package `org.springframework.web.util`. Calling `encode()` before `buildAndExpand` expresses intent to encode template variables; details of encoded slashes and reverse proxy handling still require integration tests against the upstream contract. Do not splice paths into URLs using `String.format` with raw user input.

With `RestClient` and `WebClient`, you can use URI templates:

```java
client.get()
      .uri("/v1/items/{sku}", sku)
      .retrieve()
      .body(ItemResponse.class);
```

**Test the actual wire target** when `sku` contains reserved characters; do not deduce wire encoding merely from calling `uri(...)`.

### 4.4. Base URL, Trailing Slashes, Prefixes, and Redirects

Very real bugs include:

- Base URL is `https://partner.example/api`, method adds `/v1/items`, yet the client drops `/api`.
- Base URL ends with `/` and path starts with `/`, producing `//` outside contract.
- Path has a trailing slash `/orders/` instead of `/orders`, which upstream rejects.
- Request uses `http://` instead of `https://` due to env config.
- Client follows a redirect to a different host, forwarding `Authorization`.
- URI normalization turns `..` into an out-of-scope path.

Tests must assert URI/host/protocol and redirect policy on a local server or fake transport, not just the HTTP status of the final response. When using a local HTTP mock server (without TLS), a local-HTTP test **does not automatically verify production TLS**; TLS/mTLS requires dedicated configuration tests.

## 5. Verifying Query: Presence, Repeated Params, Empty Values, and Percent-Encoding

A query is a collection of **names → one or more values**, not always a simple `Map<String,String>`.

Example:

```http
GET /v1/items?status=ACTIVE&status=RESERVED&limit=50&cursor=C%2B1 HTTP/1.1
Host: inventory.partner.example
```

Contract semantics:

- `status` has **two values**: `ACTIVE` and `RESERVED`.
- `limit` is a positive integer sent as digits `50`.
- `cursor` is an opaque token. After decoding once, its value must be `C+1`, not turned into `C 1`.
- Neither `page` nor `offset` is present if the contract uses cursor pagination only.

### 5.1. Comparing Queries Semantically vs. Byte-for-Byte?

If the contract **does not care about order**, these two URLs may be equivalent:

```text
/v1/items?limit=50&status=ACTIVE
/v1/items?status=ACTIVE&limit=50
```

Thus tests can parse the URI into a multi-map and assert keys/values; do not let refactoring `queryParam()` call order break tests needlessly.

However, when a signature/HMAC relies on a canonical query string, when upstream uses an encrypted opaque cursor, or when the API mandates repeated value order, **wire bytes, order, and encoding become part of the contract**. In those cases, assert exact canonicalization.

### 5.2. Values That Must Be Distinguished

| Query on the wire | Potentially different meaning |
|---|---|
| Absent `filter` | Missing parameter |
| `?filter` | Key present, no `=` sign |
| `?filter=` | Key present with empty value |
| `?filter=null` | Literal string `"null"`, not JSON null |
| `?flag=false` | String representing boolean false |
| `?status=A&status=B` | Two values or a list, per contract |
| `?status=A,B` | Single value containing a comma; list only if API defines it |
| `?cursor=C%2B1` | After decode, cursor is `C+1` |
| `?q=A%26B` | After decode, q is `A&B` |
| `?q=A+B` | Under query form decoding, `+` may become a space |

Do not automatically treat missing, empty, and the string `"null"` as equivalent. For cursors, **never decode and modify token contents**, only encode to transmit the exact value.

### 5.3. What Should a Test Assert?

- All required keys are present and no unexpected contract keys appear.
- Exact value of each key **after one appropriate decode**.
- Repeated parameters preserve cardinality.
- Do not send two `limit` parameters due to stacking middleware.
- Never accidentally pass `access_token` in the query if policy allows tokens only in `Authorization`.
- With `q = "C++ & Java"`, round-trip preserves the original value.
- With UTF-8, e.g., `q = "cà phê"`, the server decodes it accurately.
- If the API uses query signing, inspect the raw canonical query, not just a multi-map.

### 5.4. Never Concatenate Query Strings Manually

```java
// Error-prone when cursor contains +, &, ?, =, or Unicode.
String url = "/v1/items?cursor=" + cursor + "&limit=50";
```

Use `UriBuilder.queryParam(...)` per contract:

```java
client.get()
      .uri(builder -> builder
              .path("/v1/items")
              .queryParam("limit", 50)
              .queryParam("cursor", cursor)
              .build())
      .retrieve()
      .body(ItemPage.class);
```

What needs testing is **the URI received on the server side**, especially with reserved characters. For opaque values, different API gateways/URI builders may have different encoding semantics; run a round-trip test against a local server to confirm actual behavior. Avoid double encoding: `C%2B1` is not equivalent to `C+1` if re-encoded into `C%252B1`.

## 6. Headers: Names Are Case-Insensitive, Values Carry Semantics

Per HTTP, header field names are **case-insensitive**:

```http
Content-Type: application/json
content-type: application/json
CONTENT-TYPE: application/json
```

A test must not fail merely because the transport chooses different header name casing. Conversely, **header values** like Bearer tokens, idempotency keys, ETags, or custom signatures can be case-sensitive strings per contract.

### 6.1. Important Header Groups for Outbound Clients

| Header | What to check? | Notes |
|---|---|---|
| `Authorization` | `Bearer` scheme, token with proper scope/audience per test fixture | Do not log real tokens |
| `Content-Type` | Media type matching body | `application/json`, `application/merge-patch+json`, multipart boundary |
| `Accept` | Expected response representation | Avoid asserting unimportant formatting |
| `Idempotency-Key` | Present on side-effecting calls and unchanged across retries | Do not generate a new key for the same intent |
| `If-Match` | ETag for optimistic concurrency | ETags are opaque; preserve quotes/characters per spec |
| `If-None-Match` | Conditional GET | Check 304 response, body behavior |
| `X-Request-Id` / `traceparent` | Valid correlation, not mixed across requests | Tracing context is not authorization |
| `Accept-Encoding` | Compression codec if needed | May be attached automatically by transport |
| `Cookie` | Usually not forwarded from caller to Partner | Assert **absence** when outside contract |
| `Host` | Correct authority | May be set by transport; HTTP/2 uses `:authority` |
| `User-Agent` | Client ID if provider requires it | Do not lock a specific version string needlessly |

### 6.2. Headers May Repeat or Be Folded

HTTP allows certain fields to hold multiple values or be combined according to each header's semantics, yet **not every header may be comma-joined**. Specifically, never treat `Set-Cookie` as a simple value list or merge it arbitrarily. For `Authorization`, never send two competing credentials.

Check:

- Required headers have exact values and are not overwritten by another interceptor.
- Sensitive headers are not duplicated or unintentionally forwarded.
- Do not depend on header ordering.
- If exactly one value is required, assert cardinality via the test server API.
- Never send Partner A's `Authorization` to Partner B via a redirect.
- Do not assert a fixed `Content-Length` for streaming bodies, as the transport may use chunked transfer.

### 6.3. Cookies/Sessions Differ from Service Tokens

In outbound Java integrations, `Authorization: Bearer ...` typically comes from a token provider with its own scope/audience. Never grab cookies from an inbound browser request and forward them to a Partner unless an explicit delegated-auth contract demands it.

A safe test must use **fake tokens** and verify the token goes to the right request/host:

```java
assertEquals(
        "Bearer fixture-token-for-inventory",
        recorded.getHeader("Authorization"));

assertNull(recorded.getHeader("Cookie"));
assertNull(recorded.getHeader("Proxy-Authorization"));
```

Do not write tests that print the whole request on assertion failure: JUnit failures can include expected/actual fake tokens in output (acceptable for test fixtures, yet never use production credentials). When checking production logs, assert only scheme/presence or run secret scanning on sanitized output.

### 6.4. Checking `Content-Type` Flexibly in the Right Places

`application/json` may include parameters like `charset=UTF-8` depending on client/provider. Media type comparisons should respect the contract: if the server accepts the same type/subtype with valid parameters, avoid unnecessarily rigid string assertions. For `multipart/form-data`, the client-generated **boundary** must match the body; never hardcode a `Content-Type` missing the boundary.

With `application/merge-patch+json`, `Content-Type` dictates missing/null semantics; a PATCH request sending `application/json` can be misinterpreted or rejected by the server. Hence `Content-Type` is sometimes a **critical business field**, not decorative metadata.

## 7. Verifying the Request Body by Representation Type

### 7.1. JSON Objects: Structural Comparison When Whitespace/Key Order Does Not Matter

Two bodies can be equivalent JSON objects:

```json
{"order_id":"ord-42","quantity":2,"sku":"A-01"}
```

```json
{
  "sku": "A-01",
  "order_id": "ord-42",
  "quantity": 2
}
```

Byte-for-byte comparison would break tests over whitespace and field order despite identical semantics. For normal JSON object contracts, parse into `JsonNode` or use JSON-aware matchers.

Jackson example:

```java
ObjectMapper mapper = new ObjectMapper();

JsonNode expected = mapper.readTree(
        """
        {
          "order_id": "ord-42",
          "sku": "A-01",
          "quantity": 2
        }
        """);

JsonNode actual = mapper.readTree(recordedBody);

assertEquals(expected, actual);
```

Under Jackson `JsonNode.equals`, object field order does not affect equality, whereas **array order** does matter. Also check:

- `quantity` is a JSON number, not a string `"2"`.
- `order_id` is proper snake_case, not `orderId`.
- Required fields are neither missing nor null.
- No extra uncontracted fields appear if a strict schema is required.
- Unicode values survive serialization intact.

### 7.2. JSON Missing, Null, False, 0, and Empty Differ

```json
{}
```

```json
{"note": null}
```

```json
{"note": ""}
```

```json
{"items":[]}
```

```json
{"enabled":false,"quantity":0}
```

In PATCH, these states produce different behaviors. Under JSON Merge Patch:

- Missing member usually means **no change**.
- `null` member requests **removing the member** per RFC 7396.
- `""` is an empty string; `[]` is an empty array; `false` is false; `0` is the number 0.
- Media type must be `application/merge-patch+json` when the API contract uses Merge Patch.

A "lenient" JSON matcher may ignore extra or missing fields if checking only a subset. When field presence dictates behavior, **assert explicitly**:

```java
JsonNode root = mapper.readTree(recordedBody);
assertTrue(root.isObject());
assertTrue(root.has("note"));
assertTrue(root.get("note").isNull());
assertFalse(root.has("internal_role"));
assertTrue(root.get("enabled").isBoolean());
assertFalse(root.get("enabled").booleanValue());
```

### 7.3. When Must You Compare Byte-for-Byte?

Some contracts demand byte identity:

- Webhook HMACs or request signatures computed over raw bytes/canonical representations.
- File uploads/downloads and checksums.
- Protobuf/Avro/binary payloads.
- Exact XML canonicalization if applied by the provider.
- Form URL encoding under a provider signature.
- Multipart bodies when checking binary part contents and boundary consistency.
- Streaming bodies with known hashes/lengths.

Here, structural JSON equality is **not enough**: two semantically identical JSON texts can yield different signatures. You must check exact bytes, encoding, newlines, BOM, and published canonicalization.

### 7.4. Bodies Are Not Always Just JSON

| Body type | What to assert |
|---|---|
| JSON object/array | Schema, required/nullable, types, values, arrays |
| `application/x-www-form-urlencoded` | Decoded key-values, duplicates, charset, field omission |
| Multipart | Part names, filename policy, per-part media type, file bytes, boundary |
| Text/CSV/XML | Encoding, escaping, delimiter, schema/canonicalization |
| Binary file | Length/checksum, not merely "non-empty" |
| NDJSON / streaming | Each record valid, record count, framing, memory/timeouts |
| No body | Ensure no payload is sent when contract forbids it |
| Gzip/compressed body | `Content-Encoding` header matches reality; test decoded content and wire bytes when needed |

**Do not log real bodies to assert in tests**: fake servers can read the body in test memory and compare; production observability must not record raw requests containing secrets.

## 8. Spring RestClient: Verifying Requests with MockRestServiceServer

`MockRestServiceServer` from `spring-test` is well-suited for testing requests emitted by `RestTemplate` or `RestClient` **without opening a real network port**. In Spring Framework 6.1+, you can bind a `RestClient.Builder` to the mock server and define expectations and responses.

Its strength is clear: tests need no Partner API; if the gateway constructs the wrong method, URL, header, or JSON, expectations fail immediately.

### 8.1. Gateway Under Test

Assume the API requires:

```http
POST /v1/reservations?channel=WEB HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer fixture-token
Idempotency-Key: idem-001

{"order_id":"ord-42","sku":"A-01","quantity":2}
```

Java DTOs:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record ReservationRequest(
        @JsonProperty("order_id") String orderId,
        String sku,
        int quantity
) {}

public record ReservationResponse(
        @JsonProperty("reservation_id") String reservationId
) {}
```

Gateway:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class InventoryGateway {

    private final RestClient client;

    public InventoryGateway(RestClient client) {
        this.client = client;
    }

    public ReservationResponse reserve(
            String orderId,
            String sku,
            int quantity,
            String idempotencyKey,
            String accessToken) {

        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0
                || idempotencyKey == null
                || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid reservation request");
        }

        return client.post()
                .uri(builder -> builder
                        .path("/v1/reservations")
                        .queryParam("channel", "WEB")
                        .build())
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .headers(headers ->
                        headers.setBearerAuth(accessToken))
                .header("Idempotency-Key", idempotencyKey)
                .body(new ReservationRequest(
                        orderId, sku, quantity))
                .retrieve()
                .body(ReservationResponse.class);
    }
}
```

In production, `accessToken` should not be arbitrarily supplied by a web caller; it usually comes from a token provider with the right audience/scope based on an authorized context. Passing it as a parameter here keeps the contract test concise. Configure transport, TLS, timeouts, retry policy, and body caps in the client builder layer.

### 8.2. Full Test of Method/Path/Query/Headers/JSON

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response
        .MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class InventoryGatewayRestClientTest {

    @Test
    void sendsRequiredMethodUriHeadersAndJsonBody() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.partner.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        InventoryGateway gateway =
                new InventoryGateway(builder.build());

        server.expect(requestTo(
                        "https://inventory.partner.example"
                      + "/v1/reservations?channel=WEB"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header(
                        "Authorization", "Bearer fixture-token"))
                .andExpect(header(
                        "Idempotency-Key", "idem-001"))
                .andExpect(header(
                        "Accept", "application/json"))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(content().json("""
                        {
                          "order_id": "ord-42",
                          "sku": "A-01",
                          "quantity": 2
                        }
                        """))
                .andRespond(withSuccess(
                        "{\"reservation_id\":\"res-009\"}",
                        MediaType.APPLICATION_JSON));

        ReservationResponse response = gateway.reserve(
                "ord-42", "A-01", 2,
                "idem-001", "fixture-token");

        assertEquals("res-009", response.reservationId());
        server.verify();
    }
}
```

This test verifies:

1. Exact method is `POST`.
2. Full URI, path `/v1/reservations`, and query `channel=WEB`.
3. `Authorization` Bearer and `Idempotency-Key`.
4. `Accept`/`Content-Type`.
5. Body has the expected JSON fields and values.
6. Gateway parses the response and returns the result.
7. Expectations are enforced by `server.verify()`.

**Caution:** `content().json(expected)` in common `spring-test` versions defaults to lenient comparison, allowing extra fields. If the requirement is "no fourth field allowed," add a strict matcher or read JSON into a `JsonNode` and verify the set of field names instead of assuming the matcher enforces an **exact schema**.

### 8.3. Checking That the Request Body Has **No Extra Fields**

In secure systems, the request body must never accidentally emit `internal_role`, `tenant_secret`, or sensitive metadata. On a fake server returning `RecordedRequest`, parse the body and verify keys:

```java
JsonNode root = mapper.readTree(recorded.getBody().readUtf8());

assertTrue(root.isObject());
assertEquals(
        Set.of("order_id", "sku", "quantity"),
        StreamSupport.stream(
                Spliterators.spliteratorUnknownSize(
                        root.fieldNames(), 0), false)
                .collect(Collectors.toSet()));

assertTrue(root.get("quantity").isIntegralNumber());
assertEquals(2, root.get("quantity").intValue());
```

The example uses `mapper` as a Jackson `ObjectMapper`, `recorded` as a MockWebServer `RecordedRequest`, and needs imports for `JsonNode`, `Set`, `StreamSupport`, `Spliterators`, and `Collectors`. Checking exact field names is a **strict body shape test**. For APIs permitting extensible objects, tests may check a subset of contract fields instead of forbidding all new fields.

### 8.4. When Is `MockRestServiceServer` Not Enough?

This is a **mock HTTP request factory/transport**. It works well for RestClient-specific request construction, yet it does not fully verify:

- DNS/TCP/TLS handshakes and certificates.
- HTTP/2 behavior, redirects, and pool reuse.
- Exact wire serialization of a different request factory.
- Real streaming/chunked framing and cancellation.
- An interceptor configured only in production that was not attached to the test builder.

For those needs, add local HTTP server tests using **production-like transport**, such as MockWebServer/WireMock, and test TLS separately. Do not turn all contract tests into end-to-end calls to the real Partner: that is slow, flaky, and risks side effects.

## 9. JDK HttpClient: Capturing Real Requests with MockWebServer

JDK `java.net.http.HttpClient` does not use Spring's `MockRestServiceServer` directly. A local fake HTTP server that records received requests is an effective choice.

The following example uses MockWebServer with the `okhttp3.mockwebserver` API of **OkHttp 4.x**. On OkHttp 5.x, align the new package/artifact per your BOM. The server runs on `127.0.0.1` or localhost with a **dynamic port**, never calling production APIs.

### 9.1. Testing POST JSON and Headers

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkRequestContractTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void sendsCorrectPostToLocalServer() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(201)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{\"reservation_id\":\"res-009\"}"));

            URI endpoint = URI.create(
                    server.url(
                      "/v1/reservations?channel=WEB").toString());

            String json = """
                    {
                      "order_id": "ord-42",
                      "sku": "A-01",
                      "quantity": 2
                    }
                    """;

            HttpRequest request = HttpRequest.newBuilder()
                    .uri(endpoint)
                    .timeout(Duration.ofSeconds(3))
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .header(
                        "Authorization", "Bearer fixture-token")
                    .header("Idempotency-Key", "idem-001")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            json, StandardCharsets.UTF_8))
                    .build();

            HttpClient client = HttpClient.newHttpClient();
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString());
            assertEquals(201, response.statusCode());

            RecordedRequest recorded =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(recorded);

            assertEquals("POST", recorded.getMethod());
            assertEquals(
                    "/v1/reservations?channel=WEB",
                    recorded.getPath());
            assertEquals(
                    "Bearer fixture-token",
                    recorded.getHeader("Authorization"));
            assertEquals(
                    "idem-001",
                    recorded.getHeader("Idempotency-Key"));
            assertEquals(
                    "application/json",
                    recorded.getHeader("Content-Type"));

            JsonNode body = mapper.readTree(
                    recorded.getBody().readUtf8());

            assertEquals("ord-42",
                    body.get("order_id").textValue());
            assertEquals("A-01",
                    body.get("sku").textValue());
            assertTrue(body.get("quantity").isIntegralNumber());
            assertEquals(2,
                    body.get("quantity").intValue());
            assertFalse(body.has("internal_role"));
        } finally {
            server.shutdown();
        }
    }
}
```

**JDK version note:** Example 9.1 is Java 17 compatible: `HttpClient` does not implement `AutoCloseable` in the JDK 17 API, so the client is not placed in try-with-resources. The test shuts down `MockWebServer` in `finally`; in production, reuse `HttpClient` and manage executors/lifecycle properly.

### 9.2. Lifecycle and Timeouts in Java 17

When configuring an explicit connect timeout, replace client creation with:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

assertEquals(201, response.statusCode());
```

And manage `MockWebServer` with `server.shutdown()` in `finally`:

```java
MockWebServer server = new MockWebServer();
server.start();
try {
    // enqueue, send, takeRequest, assertions...
} finally {
    server.shutdown();
}
```

JDK tests must follow the exact toolchain version. `HttpRequest.timeout(Duration.ofSeconds(3))` in example 9.1 is the request timeout per JDK API; with stream handlers, test full body reading and cancellation separately. Most importantly: the fake server records the actual request sent by the transport, not just the values passed to `HttpRequest.Builder`.

### 9.3. Do Not Let Tests Depend on Random Ports

MockWebServer opens an OS-assigned port. Do not assert `localhost:8080` or hardcode `127.0.0.1:8080`. Obtain the URL from `server.url(...)` and assert only **request path/query/headers/body**. If you need to assert `Host`, use the hostname/port actually allocated by the fake server, or test base URL integration logic separately.

### 9.4. Checking the Request Body as Bytes When Signing with HMAC

When the contract requires a signature over the raw body, tests should compare bytes:

```java
byte[] actualBytes = recorded.getBody().readByteArray();

byte[] expectedBytes = json.getBytes(
        StandardCharsets.UTF_8);

assertArrayEquals(expectedBytes, actualBytes);
```

When verifying signatures, compute the hash/HMAC using the same algorithm and a **fake test key** per the published canonicalization. Comparing `JsonNode` will miss whitespace differences or key ordering that break HMACs. Conversely, for JSON contracts without signatures, comparing raw bytes often makes tests needlessly brittle.

## 10. Spring WebClient: Local Server Observing Real Requests

`WebClient` is Spring's reactive HTTP client. Do not use `MockRestServiceServer.bindTo(RestClient.Builder)` to test `WebClient`; run a local fake HTTP server, or replace the `ExchangeFunction`/connector in unit tests.

**Benefits of a local server:** URI building, headers, serializer, connector, and HTTP exchange all execute close to the real path. Tests can inspect the request **after** all `WebClient` filters/codecs run.

### 10.1. WebClient GET Gateway Using Repeated Query Parameters

Assume the API expects:

```http
GET /v1/items?q=C%2B%2B%20%26%20Java&status=ACTIVE&status=RESERVED HTTP/1.1
Accept: application/json
```

Java gateway:

```java
import java.util.Map;
import java.util.List;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveInventoryGateway {

    private final WebClient client;

    public ReactiveInventoryGateway(WebClient client) {
        this.client = client;
    }

    public Mono<String> search(
            String query,
            List<String> statuses) {

        if (query == null || query.isBlank()
                || statuses == null || statuses.isEmpty()) {
            return Mono.error(
                    new IllegalArgumentException("Invalid search"));
        }

        return client.get()
                .uri(builder -> {
                    var uri = builder.path("/v1/items")
                            .queryParam("q", "{query}");

                    for (String status : statuses) {
                        uri.queryParam("status", status);
                    }
                    return uri.build(Map.of("query", query));
                })
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(String.class);
    }
}
```

`q` is passed via a **URI template variable** so the URI factory encodes reserved characters per its policy. `statuses` in the example is checked as non-empty, though production should validate values against an allowlist/enum so arbitrary input does not enter the query. If status values can contain reserved characters, pass them via template variables or a specifically tested encoding strategy rather than assuming they are always safe.

### 10.2. Testing WebClient with MockWebServer

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeUnit;

import okhttp3.HttpUrl;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;

class ReactiveInventoryGatewayTest {

    @Test
    void usesCorrectMethodPathRepeatedQueryAndAccept()
            throws Exception {

        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{\"items\":[]}"));

            String localBase = server.url("/").toString();
            localBase = localBase.substring(0, localBase.length() - 1);

            WebClient client = WebClient.builder()
                    .baseUrl(localBase)
                    .build();

            ReactiveInventoryGateway gateway =
                    new ReactiveInventoryGateway(client);

            String body = gateway.search(
                            "C++ & Java",
                            List.of("ACTIVE", "RESERVED"))
                    .block(Duration.ofSeconds(3));

            assertEquals("{\"items\":[]}", body);

            RecordedRequest request =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(request);
            assertEquals("GET", request.getMethod());

            HttpUrl url = request.getRequestUrl();
            assertNotNull(url);
            assertEquals("/v1/items", url.encodedPath());
            assertEquals(
                    "C++ & Java",
                    url.queryParameter("q"));
            assertEquals(
                    List.of("ACTIVE", "RESERVED"),
                    url.queryParameterValues("status"));

            assertNull(url.queryParameter("page"));
            assertEquals(
                    "application/json",
                    request.getHeader("Accept"));
        } finally {
            server.shutdown();
        }
    }
}
```

**Why not assert raw `getPath()`?** Query key order may be insignificant; testing via `queryParameterValues` checks full decoded values. Conversely, when a Partner signs a canonical query string, inspect `encodedQuery()` or the raw request target and assert exact bytes/order.

**Note on calling `block()`:** Use only in JUnit tests or synchronous boundaries you control; never call `block()` on a Netty event loop inside a running WebFlux application.

### 10.3. When You Want to Unit-Test WebClient Without Opening Sockets

You can replace `ExchangeFunction` to inspect metadata on `ClientRequest`:

```java
ExchangeFunction fakeExchange = request -> {
    assertEquals(
            HttpMethod.GET, request.method());
    assertEquals(
            "/v1/items", request.url().getPath());
    assertEquals(
            "application/json",
            request.headers().getFirst("Accept"));

    return Mono.just(
            ClientResponse.create(HttpStatus.OK)
                    .header("Content-Type", "application/json")
                    .body("{\"items\":[]}")
                    .build());
};

WebClient client = WebClient.builder()
        .exchangeFunction(fakeExchange)
        .baseUrl("https://inventory.partner.example")
        .build();
```

The snippet needs imports for `ExchangeFunction`, `ClientResponse`, `HttpMethod`, `HttpStatus`, and `Mono`. It is handy for testing method/path/query/headers at the `ClientRequest` level. However, `ClientRequest` holds a `BodyInserter`; the request body may **not yet be serialized into bytes**. To prove JSON serialization, content encoding, or multipart formatting actually works, use a near-wire fake HTTP server or a mock connector that executes the `BodyInserter` properly.

### 10.4. Filters Can Modify Requests

`WebClient` filters can add or overwrite:

- `Authorization`.
- `X-Correlation-ID` or `traceparent`.
- Retry/signature headers.
- Host allowlist or redirect policy.
- Authentication-based tenant propagation.

Thus unit-testing a gateway before filters is insufficient if production filters alter requests. There are two test levels:

1. Test the filter independently via `ExchangeFunction` and assert `ClientRequest`.
2. Run local end-to-end HTTP tests to capture the final request after filters and body serialization.

If using Spring Boot's auto-configured `WebClient.Builder`, tests must match the real configuration; creating a standalone `WebClient.create(...)` can skip Boot-attached filters/observations and create tests that "pass on mock, fail in production."

## 11. At Which Layer Should You Verify Requests for Each Library?

| Client | Fast contract test | Near-wire real test | What fake transports usually miss |
|---|---|---|---|
| Spring `RestClient` | `MockRestServiceServer.bindTo(builder)` | MockWebServer/WireMock with real request factory | Pool/TLS/redirects/streaming when using mock only |
| Spring `RestTemplate` | `MockRestServiceServer.bindTo(restTemplate)` | MockWebServer/WireMock | Similar transport details |
| Spring `WebClient` | `ExchangeFunction`/WebTestClient for server-side tests | MockWebServer/WireMock with real connector | `BodyInserter` serialization if only inspecting `ClientRequest` |
| JDK `HttpClient` | Wrapper/URI/body publisher unit tests | MockWebServer/WireMock/local `HttpServer` | Production TLS and real network when server is local HTTP only |
| Apache HttpClient/OkHttp | Mock request builder/converter | MockWebServer/WireMock | Production proxy auth/TLS |
| Spring Cloud OpenFeign | Contract/encoder/client mock if available | MockWebServer/WireMock with real Feign config | Discovery/load balancing without matching environment |

**Do not confuse `WebTestClient` with testing outbound `WebClient`.** `WebTestClient` is primarily for testing WebFlux/MVC HTTP servers in the appropriate context; it is not a tool for recording every request emitted by an outbound `WebClient`. Pick the test boundary fitting your goal.

## 12. Write Tests Against the **Contract**, Not Temporary Implementation Details

A good test knows "why this is required" instead of taking a snapshot of the whole request and locking everything down.

### 12.1. Translating API Descriptions into Test Cases

Suppose the Partner publishes:

```text
POST /v1/reservations?channel={WEB|MOBILE}
Required headers:
  Authorization: Bearer ...
  Content-Type: application/json
  Idempotency-Key: ...
Request body:
  order_id: non-empty string
  sku: non-empty string
  quantity: integer in [1, 999]
Response:
  201 application/json with reservation_id
```

Build traceability:

| Contract statement | Test assertion | Reason |
|---|---|---|
| Method POST | `RecordedRequest.getMethod() == "POST"` | Prevents accidental GET/PUT |
| Path `/v1/reservations` | `encodedPath() == "/v1/reservations"` | Prevents missing version/prefix |
| Query channel enum | Decode and assert a valid value | Prevents wrong default |
| Bearer header | Header matches scheme and fixture token | Prevents missing auth or wrong audience |
| Content-Type JSON | Compatible media type | Prevents uncontracted form/text body |
| Idempotency-Key | Nonblank, matching intent key | Prevents duplicate side effects |
| Body schema | Exact JSON required keys/types/values | Prevents wrong field name or double-encoded JSON |
| Body quantity range | Positive/negative cases | Catches non-working validation |
| Response 201 | Deserializes `reservation_id` properly | Proves client handles response |
| Request count | Exactly one request when not retrying | Does not create two reservations |

If the API later adds a transport-generated optional header, tests need not break. If the API renames `order_id` to `orderId`, tests must turn red because that is a **contract change** requiring review.

### 12.2. At Least One "Valid" Test and One "Invalid" Test

A test that only passes valid data and receives 201 does not prove the gateway blocks invalid inputs. Add tests for:

- `quantity=0` rejected before sending HTTP.
- `orderId=null` or empty string does not become a valid path/body.
- `sku` with reserved characters is encoded per policy or rejected.
- Missing `idempotencyKey` on side-effecting POST is rejected.
- Token provider lacking a credential for the target audience **does not send** the request instead of forwarding an old token.
- URI hosts outside the allowlist are not used.
- Bodies with forbidden fields like `internal_role` are blocked at the DTO/domain boundary.

When testing "do not send request", **prove zero outbound interactions occurred**, not just that an exception was thrown.

### 12.3. Negative Test Sending Zero Requests on Validation Failure

Using `MockRestServiceServer` with the gateway from section 8:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void invalidQuantityFailsBeforeSendingHttp() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://inventory.partner.example");

    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

    InventoryGateway gateway =
            new InventoryGateway(builder.build());

    assertThrows(IllegalArgumentException.class, () ->
            gateway.reserve(
                    "ord-42", "A-01", 0,
                    "idem-001", "fixture-token"));

    // No request expectations declared;
    // an unexpected call to the mock server would be rejected.
    server.verify();
}
```

In `InventoryGateway.reserve` from section 8, validation occurs before `client.post()`, so no request is created. For a reactive gateway returning `Mono.error`, you must **subscribe/StepVerifier** to test the publisher's exception; creating the `Mono` alone does not trigger execution.

### 12.4. Checking for Unintended Extra Requests

With MockWebServer, after calling a synchronous gateway, take the first request with `takeRequest(timeout)` and assert it. To check there is no second request, you can attempt another read with a short timeout, yet **never use infinite sleeps or overly tight timeouts that cause flakiness**. In async systems, wait for the actual operation to complete and retry schedulers to settle before asserting attempt counts. With WireMock, verify request counts from the journal instead of polling.

## 13. Testing URI Encoding with Adversarial Data

Some request bugs never show up with data like `A-01`. You must test values containing reserved characters and Unicode.

### 13.1. Path/Query Test Data Table

| Input | Location | What must remain intact on the server side |
|---|---|---|
| `"cà phê"` | Query `q` | Exact Unicode string after UTF-8 decode |
| `"C++ & Java"` | Query `q` | `+` not turned into space; `&` does not spawn another key |
| `"A=B&C"` | Query `q` | Does not create field `C` |
| `"x%y"` | Query `q` | Not semantically broken by double-encoding |
| `"A?B#C"` | Query `q` | `?` and `#` remain data, do not start a new query/fragment |
| `"a/b"` | Path identifier | Per contract: encoded as one segment or rejected |
| `"../private"` | Path identifier | Does not escape route scope; rejected or safely encoded |
| `""` | Required path/query | Validation error or omission per contract |
| `null` | Optional query | Missing, not automatically sent as `"null"` |
| `"C+1"` | Opaque cursor | Returns exact `C+1` after one decode |

### 13.2. Do Not Confuse "Encoded Path" with "Decoded Path"

```java
HttpUrl observed = recorded.getRequestUrl();

assertNotNull(observed);
assertEquals("/v1/items", observed.encodedPath());
assertEquals("C++ & Java", observed.queryParameter("q"));
```

`encodedPath()` gives the path in encoded form; `queryParameter("q")` returns the decoded value per OkHttp's API. When testing signatures, raw encoding is the contract, so assert `encodedQuery()` or the raw request-target string. When testing search/filter semantics, assert decoded values.

In some libraries, `+` in queries is treated under form-encoding rules; never "guess" that `+` is always a literal plus. End-to-end tests against a fake HTTP server reveal what the URI factory/connector actually emits.

### 13.3. URI Templates Must Separate Data from Structure

```java
// Avoid.
String uri = "/v1/items?q=" + userQuery;

// Prefer a URI builder with template variables.
client.get()
      .uri(builder -> builder
              .path("/v1/items")
              .queryParam("q", "{q}")
              .build(java.util.Map.of("q", userQuery)))
      .retrieve()
      .body(String.class);
```

For path identifiers, use `pathSegment` or a URI template encoded per contract. If upstream forbids slashes in identifiers, rejecting `A/B` in validation is valid and safer than trying to smuggle encoded slashes past a proxy.

## 14. Testing Headers: Present, Missing, Duplicated, and Not Forwarded

### 14.1. Tokens Must Belong to the Right Request

Suppose the same service calls Payment API and Inventory API. Tests must ensure:

- Inventory requests use a token with the inventory audience/scope.
- Payment requests use a separate token for payment.
- Cross-host redirects do not forward `Authorization`.
- Inbound user cookies are not forwarded to Partners.
- Production tokens/mTLS certificates are never used in tests.

```java
assertEquals(
        "Bearer fixture-inventory-token",
        inventoryRequest.getHeader("Authorization"));

assertNull(inventoryRequest.getHeader("Cookie"));
assertNull(inventoryRequest.getHeader("Proxy-Authorization"));
```

Values like `fixture-...` are strictly test data. If a real token were accidentally used in a test, build logs and CI artifacts could record it when an assertion fails; enforce secret scanning and policies forbidding real credentials in fixtures.

### 14.2. Header Casing and Value Casing

`authorization` and `Authorization` are the same HTTP header name, whereas differing token values are distinct. When a test uses an HTTP recorder like MockWebServer, `getHeader("Authorization")` performs case-insensitive lookup on the name. Do not compare the raw header block unless required by contract.

Watch out for `Idempotency-Key`: its value must remain constant across retries; an interceptor generating a fresh UUID on each attempt can cause the Partner to execute POST twice.

### 14.3. Checking Forbidden Headers

```java
assertNull(recorded.getHeader("Cookie"));
assertNull(recorded.getHeader("X-Internal-Admin"));
assertNull(recorded.getHeader("Proxy-Authorization"));
```

These are **security** assertions and can be just as important as required headers. However, tests cannot prove a token has the right audience merely by checking that a string starts with `Bearer`: you need token-provider tests, verified claims at the receiving service, or tests of the corresponding identity configuration.

### 14.4. Conditional Requests and Optimistic Concurrency

For resource updates:

```http
PATCH /v1/items/item-42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "version-7"
Authorization: Bearer <token>

{"description":null}
```

Tests must assert:

- Method `PATCH`.
- Right path/identifier.
- `Content-Type: application/merge-patch+json`.
- `If-Match` preserves the opaque ETag including quotation marks.
- Body contains field `description` as **explicit null**.
- No stray `If-None-Match` header.
- If the fake server returns 412, the client does not silently retry by stripping the ETag.

## 15. Testing JSON Bodies: Strict Presence, Types, Arrays, Serialization

### 15.1. Choosing Assertions by Contract Strictness

| Test goal | Technique |
|---|---|
| Body is valid JSON | Jackson `readTree` succeeds |
| Required properties present | `root.has(...)` + type/value checks |
| No extras allowed | Assert set of field names or JSON Schema |
| JSON object ignoring field order | `JsonNode.equals` or JSON-aware matcher |
| Array order significant | Assert as ordered list |
| Array order insignificant per contract | Sort/compare valid value sets while checking duplicates |
| Missing vs. null | `has`, `hasNonNull`, `isNull` |
| Decimal precision/amount | `BigDecimal` or decimal node, check scale/range |
| Raw bytes / signature | Compare `byte[]` or digest/HMAC per canonical algorithm |
| Multipart | Parse boundary, parts, per-part headers, and file checksum |

**Do not use raw body string equality for ordinary JSON objects** when merely changing a formatter breaks tests. Yet **do not use a lenient JSON matcher** if the contract forbids extra fields or distinguishes null from missing.

### 15.2. PATCH Example: Distinguishing Missing, Null, and Value

Suppose the client wants to **clear nickname** under JSON Merge Patch:

```json
{"nickname":null}
```

Test:

```java
JsonNode patch = mapper.readTree(
        recorded.getBody().clone().readUtf8());

assertTrue(patch.isObject());
assertTrue(patch.has("nickname"));
assertTrue(patch.get("nickname").isNull());
assertEquals(1, patch.size());

assertEquals("PATCH", recorded.getMethod());

String contentType = recorded.getHeader("Content-Type");
assertNotNull(contentType);
assertTrue(contentType.startsWith(
        "application/merge-patch+json"));
```

`getBody().clone()` in Okio creates a buffer view/copy suitable for test inspection without exhausting the original buffer; if you already called `readUtf8()` on `getBody()`, subsequent reads may find no bytes left. Read **once into a byte array** and reuse it, or clone the buffer when making multiple assertions.

For a `{}` request, `nickname` must be **missing**; for `{"nickname":""}`, the value is an empty string, not null. If a DTO uses `@JsonInclude(NON_NULL)` and accidentally drops `nickname:null`, the test must fail because the client can no longer delete the field.

### 15.3. Record DTOs and JSON Field Names

```java
public record CustomerPatch(
        @JsonProperty("display_name") String displayName,
        @JsonProperty("credit_limit_minor") Long creditLimitMinor
) {}
```

If Java serialization emits `displayName` instead of `display_name`, a DTO unit test can catch it, yet a contract test at the HTTP boundary proves the **actual request** went through the right message converter. Beyond field names, check null inclusion and numeric precision.

**Do not merely assert that the string `"credit_limit_minor"` exists in the raw body**: the field could appear inside another value or the wrong nested object. Parse JSON and assert the node at the right path and type.

### 15.4. JSON Numbers and Easily Confused Values

```json
{"quantity":2}
{"quantity":"2"}
{"quantity":2.0}
{"quantity":null}
{}
```

These carry distinct semantics under JSON Schema and Partner contracts. Jackson may apply coercion when deserializing responses, yet outbound request tests must not accept `"2"` if the contract requires an integer. For money, check **minor units/currency** and scale; never check only that a number is parseable.

### 15.5. Testing Multipart, Binary, and Streaming

A multipart upload might include:

- `metadata` part as `application/json`.
- `file` part as `application/pdf`.
- Sanitized filename free of path traversal.
- File bytes matching checksum.
- Request-level `Content-Type` containing `boundary`, with the body using that exact boundary.

Tests must parse multipart rather than just asserting the body contains substring `filename=`. With streaming requests, `Content-Length` may be unknown beforehand and the connector may use chunked transfer; do not hard-lock framing unless required by the API. Assert **received bytes/checksum**, and do not force the test server to buffer multi-GB files on the heap.

For non-replayable uploads, add retry/cancellation tests to ensure the client does not replay an already-consumed stream or silently send an empty body on a subsequent attempt.

## 16. Testing Retries, Idempotency, and Requests That Must Not Be Sent

### 16.1. Being Right on the First Attempt Is Not Enough

If a retry layer adds headers per attempt, tests must verify:

```text
attempt 1:
POST /v1/reservations
Idempotency-Key: K
Content-Type: application/json
Body: {"order_id":"ord-42","sku":"A-01","quantity":2}

attempt 2:
POST /v1/reservations
Idempotency-Key: K
Content-Type: application/json
Body: {"order_id":"ord-42","sku":"A-01","quantity":2}
```

If attempt 2 uses key K2, drops `Authorization`, or loses `quantity` from the body, the test must fail. **POST retries are permitted only under an explicit idempotency/reconciliation policy**, never by default just because HTTP status is 503.

### 16.2. Testing Two Attempts Against a Fake Server

Pseudocode test when the gateway has a retry policy:

```java
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(201)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"reservation_id\":\"res-009\"}"));

gateway.reserveWithSafeRetry(...); // Gateway actually implements retry policy.

RecordedRequest first =
        server.takeRequest(3, TimeUnit.SECONDS);
RecordedRequest second =
        server.takeRequest(3, TimeUnit.SECONDS);

assertNotNull(first);
assertNotNull(second);
assertEquals("POST", first.getMethod());
assertEquals("POST", second.getMethod());

assertEquals(
        first.getHeader("Idempotency-Key"),
        second.getHeader("Idempotency-Key"));

assertEquals(
        first.getBody().clone().readUtf8(),
        second.getBody().clone().readUtf8());
```

`reserveWithSafeRetry` is an illustrative API that the application implements **and only allows retrying when the Partner guarantees idempotency**. The test must also assert that two attempts is the **exact maximum**, rather than letting a third retry sneak out unnoticed. Use WireMock's request count verification or event journal rather than relying on short timeouts.

### 16.3. Unknown Outcome After POST

If the server already processed the POST yet the response was interrupted mid-way, the Java client may see an `IOException`/read timeout. A safe contract test must verify:

1. The first HTTP request carried idempotency key K.
2. The Partner fake server recorded the side effect (per test server state).
3. The client does not send a second POST with a new key.
4. If a status lookup by key K exists, the client calls the right `GET` endpoint/status.
5. If there is no way to confirm, the client marks it **UNKNOWN/needs reconciliation**, rather than declaring definite failure.
6. Sensitive payloads/tokens are not written into error logs.

Distinguishing request outcome from business outcome is part of testing; asserting an exception alone is insufficient.

### 16.4. Auth Retries Must Also Re-Verify the Request

If HTTP 401 `invalid_token` triggers a refresh and replays GET:

- Attempt 1 uses the old test token.
- The token provider refreshes with the right scope/audience.
- Attempt 2 uses the new test token.
- Method/path/query/body do not change improperly.
- Does not replay infinitely on repeated 401s.
- Does not switch tenant/host during refresh.
- Does not log tokens.

If the operation is a side-effecting POST, replaying after 401 must also obey idempotency policy and the provider contract; do not assume every 401 is safe to retry.

### 16.5. Redirects: Methods Can Change and Auth Can Leak

Some HTTP clients have redirect policies with different semantics for 301/302/303 vs. 307/308; method and body may be rewritten or preserved depending on status and client. Test when the Partner returns a redirect:

- Does it follow redirects per policy?
- Are target scheme/host/port in the allowlist?
- Are `Authorization`/cookies forwarded to another host?
- Do method and body after redirect still match the contract?
- Are redirect loops stopped?

Do not blindly enable `followRedirects(ALWAYS)` on clients carrying credentials without analyzing cross-host transitions; testing on a local HTTP server with two endpoints lets you observe requests hitting each host.

## 17. Fault-Detection Capability: Negative Tests Must Not Produce "False Greens"

A test can pass despite a wrong request if the mock is overly permissive:

```java
// Weak test: returns 201 for any request, checks nothing.
server.enqueue(new MockResponse().setResponseCode(201));
gateway.reserve(...);
assertNotNull(result);
```

Stronger tests assert method, path, query, headers, body, and request count. With `MockRestServiceServer`, declare full expectations. With MockWebServer, retrieve `RecordedRequest` and inspect every part.

### 17.1. Assumptions That Make Tests Brittle

| Anti-pattern | Problem | Replace with |
|---|---|---|
| Hardcode `localhost:8080` | Port conflicts/CI parallel tests | Dynamic port from fake server |
| `Thread.sleep(5000)` to wait for request | Slow, flaky, unreliable | `takeRequest(timeout)` / `StepVerifier` / condition-based wait |
| Assert header order/casing | Transport may alter them | Case-insensitive lookups |
| Assert exact JSON whitespace | Fails if formatter changes | JSON semantic comparison |
| Ignore extra JSON fields when fields must be forbidden | May leak internal data | Strict field-name/schema assertions |
| Assert exact raw query order when contract does not require it | URI builder refactors break tests | Parsed query multi-map |
| Parse signed query into a map to compare signature | Loses canonical bytes/order | Assert raw canonical query |
| Assert only status 200/201 | Fails to catch wrong requests | Assert observed request |
| Use live credentials in fixtures | Leaks via CI logs | Synthetic tokens |
| Mock the gateway method under test | No real HTTP request | Mock transport/server boundary |
| Omit request count verification | Misses unintended retries | Verify exact attempts |
| Test 200 while skipping 4xx/5xx | Missing error path behavior | Status/error contract tests |
| Call real Partner in unit tests | Flaky, quota/side effects | Local fake server; separate sandbox E2E |
| Use a mapper configured differently from production | Test passes yet wire differs | Build client with production-like config |
| Test only the URL builder function | Filters/interceptors can alter URI/headers | HTTP recorder test after filters |

### 17.2. CI Reliability

- Each test should have its own fake server, stopped in `finally` or teardown.
- Do not share mutable stub state across concurrent tests without isolation.
- Use finite timeouts for HTTP calls and test recorders, avoiding overly tight values on slow CI.
- Ensure the fake server receives at least/exactly the contracted number of requests.
- Do not run routine tests with real Partner credentials.
- For HTTP/2/mTLS/proxy-specific behavior, maintain a separate test suite configured close to production; do not force every unit test to run mTLS.
- For large streaming request bodies, verify checksums or bounded samples; avoid loading whole files into heap/logs.
- Use synthetic data in test logs; never use raw test output as a place to store secrets.

## 18. Comprehensive Verification Matrix: Method/Path/Query/Headers/Body

| Case | Expected behavior |
|---|---|
| Valid POST reserve | Method POST, right route/query/headers/JSON, 1 request |
| GET lookup | GET, right URI template, no uncontracted body |
| DELETE resource | DELETE and path containing right identifier/ETag if required |
| PATCH Merge Patch | Method PATCH, right media type, explicit null not stripped |
| Base URL with prefix | Does not drop prefix or create double slash |
| SKU with space | Encoded and round-tripped per contract |
| SKU with slash | Encoded into single segment or rejected per policy |
| SKU with `..` | No traversal outside route |
| Query `C++ & Java` | Decoded value preserves `+` and `&` |
| Cursor with `%`, `+`, `=` | Not double-encoded/altered |
| Repeated query `status` | Exact count of values, not collapsed into one |
| Optional query `null` | Omitted or explicitly sent per contract; not automatically `"null"` |
| Empty query value | Distinguishes absent/empty when provider requires |
| `Authorization` | Correct Bearer scheme and fake token scoped to upstream |
| Cross-host token/cookie | Credentials never forwarded to another host |
| `Idempotency-Key` | Not missing, unchanged across retries for same intent |
| `Accept`/`Content-Type` | Right media type, independent of header name casing |
| Header `If-Match` | Exact ETag, preserves quotes |
| JSON body key naming | `order_id` not converted to `orderId` |
| JSON number vs. string | `quantity` has right type |
| JSON null vs. missing | Presence asserted properly on PATCH |
| JSON array order | Order asserted when part of contract |
| Extra sensitive JSON field | No fields outside allowlist sent |
| Multipart | Parts, boundary, per-part media types, bytes accurate |
| Streaming upload | Body bytes/checksum and cleanup, no faulty stream replay |
| Retry GET 503→200 | Exactly two attempts within budget, method/URL unchanged |
| POST timeout after side effect | No new key generated, reconcile/UNKNOWN |
| Cross-host redirect | No `Authorization` leak, method per policy |
| UTF-8 body encoding | Accurate Unicode round-trip |
| Invalid quantity validation | Fails before network, zero requests sent |
| Mock returns 201 for wrong request | Test still fails on method/path/query/body assertions |
| HTTP 429/503 response | Initial request accurate, error handling makes no extra calls |
| WebClient request before subscribe | Zero outgoing requests |
| Cancel before dispatch | Not sent when cancellation truly happens before network |
| Concurrent tenant requests | Headers/bodies/tokens not mixed across tenants |
| Client dependency upgrade | Contract tests guard wire behavior when serializer/connector changes |

## 19. Lab Exercise: End-to-End Inventory Client Testing on Localhost

**Context:** Order Service uses Spring `RestClient` to POST inventory reservations and `WebClient` to GET inventory listings. The Partner API exposes `/v1/reservations` and `/v1/items`, snake_case JSON, audience-scoped Bearer tokens, cursor pagination, and idempotency keys. The team wants to catch request bugs before deployment.

**Tasks:**

1. Build a contract table per operation: method, scheme/host, path, query, required/forbidden headers, body schema, and attempt count.
2. Create `ReservationRequest` DTO with `@JsonProperty("order_id")`, validating quantity and required IDs.
3. Implement `InventoryGateway.reserve` using an injected `RestClient`, URI builder, `Content-Type`/`Accept`, token provider, and idempotency key.
4. Use `MockRestServiceServer.bindTo(RestClient.Builder)` to assert POST/URI/`Authorization`/`Idempotency-Key`/JSON body/201 response.
5. Test that invalid quantity, blank order ID, and blank idempotency key all fail before HTTP.
6. Use `MockWebServer` as a local HTTP server with JDK `HttpClient` sending POST UTF-8 JSON; inspect `RecordedRequest` and the body via `JsonNode`.
7. Implement `ReactiveInventoryGateway.search` for `WebClient`; test query `"C++ & Java"` and repeated `status`, without locking down total query order unless required by the API.
8. Add negative query cases with cursor `"C+1"`, Unicode, and `null`; verify decoded query values.
9. Add security tests: no forwarding `Cookie`/`Proxy-Authorization`, token scoped to right upstream, no `internal_role` field emitted.
10. Test PATCH `application/merge-patch+json` with `nickname:null`; ensure it is not turned into missing or empty string.
11. For a provider supporting idempotent POST retries, test 503→201 with the same key and body, asserting exact attempt counts.
12. For a timeout after the server already recorded the side effect, verify the gateway does not generate a new key and takes the reconciliation branch.
13. Verify default headers/interceptors from the production builder are applied in integration tests.
14. Add a CI test suite separating fast mock-transport tests from near-wire HTTP tests; keep TLS/mTLS tests separate.
15. Measure execution time, avoid flaky timeouts, and never call the production Partner from CI.

**Acceptance criteria:** A faulty change to method, path prefix, query encoding, `Authorization`, idempotency key, JSON field naming, null semantics, or retry count must fail the test for the exact right reason. Tests are independent of the real Partner, contain no real secrets, and actually observe emitted requests.

## 20. Summary and Self-Check Questions

**Takeaway:** Testing an HTTP client is more than "mock a response and assert the result." You must verify the **request contract seen by the downstream**:

- Exact `method` matching the operation.
- `path` with right segments, version prefix, and encoding.
- `query` with right presence, values, duplicates, and canonicalization if signed.
- `headers` with all required fields, leaking no out-of-scope credentials.
- `request body` with right media type, JSON fields/types/values, or bytes/checksum per contract.
- **Attempt counts** and retry semantics must be exact, especially for side-effecting operations.

`MockRestServiceServer` enables fast `RestClient` tests at the mock transport layer. Local fake HTTP servers like MockWebServer help test JDK `HttpClient` and `WebClient` with more realistic serializers/connectors. Both complement each other; neither tool automatically guarantees upstream contract accuracy if expectations were written wrong. Derive expectations from an API specification/fixtures agreed upon by both sides and protect them with regression tests.

**Self-Check Questions:**

1. Why can a test asserting only a 201 response still miss a request sent with the wrong method?
2. When is comparing the full request path/query string appropriate, and when should you parse the query into a multi-map?
3. Why can `C+1` and `C%2B1` be interpreted differently in a query? How do you prevent double encoding?
4. Why might `/v1/items/A/B` not equal an identifier containing the slash `A/B`?
5. Why can header names differ in casing without failing tests, whereas Bearer token values must match strictly?
6. Why must you assert the absence of `Cookie` or `Proxy-Authorization` in outbound calls?
7. Does `content().json(...)` forbid extra JSON fields in all configurations? What do you do when strict schema is required?
8. When is `JsonNode.equals` enough and when must you assert byte-for-byte?
9. How does `{"nickname":null}` differ from `{}` in JSON Merge Patch? What role does `Content-Type` play?
10. Why can testing `WebClient` solely via `ClientRequest` miss body serializer bugs?
11. Why does creating a `Mono` not prove an HTTP request was dispatched?
12. With `MockWebServer`, how do you assert actual method, `encodedPath`, repeated query parameters, headers, and JSON body?
13. When running JDK `HttpClient` on Java 17, why not write `try (HttpClient client = ...)`?
14. A POST is retried after 503; what must the test assert about the idempotency key/body and attempt count?
15. If the Partner already processed a POST yet the response was lost, which test proves the client does not create duplicate side effects?
16. How do you test that no request is sent when quantity is invalid?
17. Why separate unit mock-transport tests, local HTTP integration tests, and TLS/proxy-specific tests?
18. Why avoid production tokens, raw logs, and live Partner APIs in standard CI test suites?
