# Testing JSON, Generic Types, Missing Data, and Schema Evolution

An `OrderService` HTTP client calls a partner over HTTPS and receives:

```json
{
  "code": "SUCCESS",
  "data": {
    "items": [
      {"id": "O-101", "amount": 125000.50, "currency": "VND"}
    ],
    "hasMore": false,
    "nextCursor": null
  }
}
```

Current tests only assert that the HTTP status is `200 OK`, or instantiate an `OrderDto` themselves and use the same `ObjectMapper` to serialize and deserialize it. After an API upgrade, the partner renames `items` to `records`. The client gets HTTP 200, Jackson still builds a `PageData`, yet `items=null`; application code may report "no orders" or throw `NullPointerException`. On another endpoint, a developer passes `ApiEnvelope.class`, causing actual elements to be `LinkedHashMap` instead of `OrderDto`. Both bugs slip straight past tests that only check HTTP status or response count.

This lesson belongs to the **Client Testing** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, within the scope of building reliable HTTP clients from URIs, headers, HTTP methods, and responses through authentication, timeouts, retries, connection pooling, observability, and testing network anomalies. It uses **Java 21**, **Jackson 2.x**, **JUnit 5**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **RestClient**, and **WebClient**. The sole focus is **testing JSON, generic type information, missing data, and schema changes**, from decoder unit tests to HTTP contract tests and CI.

**Expected outcome:** Design tests proving a response is not merely valid JSON syntax, but also matches **root shape, generic arguments, field presence, nullability, value constraints, schema version, and business semantics**. When an upstream violates the contract, the HTTP client raises a clearly classified error; never silently turn errors into `null`, `List.of()`, or a DTO populated with default values.

## 1. Four Questions to Verify Beyond HTTP 200

An HTTP 200 response confirms only that the HTTP exchange received that status. It does not automatically prove:

1. **Is the JSON syntactically valid?** Not truncated mid-stream, right `Content-Type`/encoding, not an HTML login page.
2. **Does the JSON match the structure and Java types?** Root is the expected object/array, `data.items` is an array of `OrderDto` rather than a `Map` or wrong nesting level.
3. **Is the data complete and valid?** Required fields are present, `null` is distinguished from missing, `amount` is within range, pagination metadata is consistent.
4. **Does it match the versioned and business contract?** `code=SUCCESS`, right owner/tenant, supported field naming and API version.

### 1.1. A Proper Test Must Define Its Oracle

A **test oracle** is the criterion determining pass vs. fail. A simple `assertNotNull(response)` is not a strong enough oracle.

| Check level | Useful assertion | Gap if checked alone |
|---|---|---|
| HTTP protocol | status, `Content-Type`, URI/headers/method | Unknown whether payload is valid |
| JSON syntax | Jackson parses without exception | Wrong-shape JSON object still parses |
| Runtime generic type | `items.get(0) instanceof OrderDto` | DTO might still lack id/amount |
| Structural contract | Required fields/types/nullability | Business code might be FAILED |
| Business invariant | SUCCESS + valid data/identity/currency | Transport might still be misconfigured |
| Integration behavior | Adapter maps typed DTO → domain | Does not prove TLS/pool when using fakes only |
| Regression compatibility | Old/new JSON fixtures through same client | No production traffic or performance guarantee yet |

### 1.2. Catching Errors Immediately at the Integration Boundary

For example, the API returns:

```json
{"code":"SUCCESS","data":{"records":[],"hasMore":false}}
```

If field `items` is required, **tests must fail at the adapter/contract validator**, never letting the domain receive a default empty list. A mismatch like `records` is a schema error and must never be turned into an "empty dataset." The error occurs even though HTTP 200 and JSON syntax are completely valid.

### 1.3. Testing Success and Failure

For every endpoint, test at least:

- One **positive fixture** matching the full valid contract.
- Success with a **valid empty list** if permitted by the contract.
- Negative fixtures for **missing, explicit null, wrong type, wrong nesting, business failure**.
- One **additive schema change** with a new optional field.
- One **breaking schema change** in a required field or type.
- HTTP error statuses, wrong `Content-Type`, truncated bodies, and timeouts.
- Error outcomes must carry the right class/taxonomy, not "success-empty."

## 2. Testing Layer Matrix and Scope of Responsibility

Do not try to verify everything with one test type; each layer catches a distinct set of failures.

| Layer | Subject | Typical tools | Catches |
|---|---|---|---|
| DTO/codec unit | JSON → Java object | Jackson `ObjectMapper` + JUnit | Root shape, generics, nulls, number/date formats |
| Contract validation unit | Typed DTO → valid domain data | JUnit, Bean Validation | Required fields, cross-field invariants |
| Adapter test | HTTP exchange → typed adapter result | `MockRestServiceServer`, fake `WebClient ExchangeFunction` | URI, headers, status/error, `bodyToMono`/`body` |
| HTTP integration test | Real HTTP client via local server | JDK `HttpServer`, WireMock, MockWebServer | Bytes, media type, status, reset, timeout, redirect |
| Provider contract test | Consumer assumptions vs. provider | OpenAPI/JSON Schema, Pact when suitable | Schema drift and compatibility |
| End-to-end staging | Client + test upstream | Sandbox/staging, synthetic identities | Real auth/proxy/TLS/lifecycle |
| Property/fuzz test | Diverse malformed/edge JSON | jqwik/QuickTheories/Jackson fixtures | Type boundaries, depth, size, encoding |
| CI compatibility gate | Versioned fixtures | Build pipeline | Blocks deploy on breaking contract changes |

### 2.1. Layers Do Not Replace One Another

An `ObjectMapper` unit test does not prove `RestClient` selects the right converter/`Content-Type`. A `MockRestServiceServer` does not test real DNS/TLS handshakes. An HTTP mock server can verify status/network behavior yet cannot prove the provider actually implemented the OpenAPI spec; you need provider-owned evidence or reliable schema validation.

### 2.2. Testing Per Downstream/Operation

Inventory might return:

```json
{"status":"OK","payload":{"sku":"SKU-1","freeToSell":12}}
```

Pricing might return:

```json
{"code":"SUCCESS","data":{"total":125000.50,"currency":"VND"}}
```

Payment might return:

```json
{"paymentStatus":"PENDING","chargeId":"ch_123"}
```

**Never force one universal fixture or universal envelope onto three APIs with different contracts.** Test fixtures and failure policies must belong to each specific adapter. You can share HTTP mock test helpers, yet never share a blanket assertion that `code="SUCCESS"` always exists.

## 3. Reading the Right JSON Root and Generic Collection Nesting Depth

Before writing a `TypeReference`, sketch the JSON structure.

| Example JSON | Expected Java type |
|---|---|
| `[{"id":"O-1"}]` | `List<OrderDto>` |
| `{"data":[{"id":"O-1"}]}` | `ApiEnvelope<List<OrderDto>>` |
| `{"data":{"items":[{"id":"O-1"}]}}` | `ApiEnvelope<PageData<OrderDto>>` |
| `{"data":[[{"id":"O-1"}],[]]}` | `ApiEnvelope<List<List<OrderDto>>>` |
| `{"data":{"north":[{"id":"O-1"}]}}` | `ApiEnvelope<Map<String,List<OrderDto>>>` |
| `{"data":{"items":[[{"id":"O-1"}]]}}` | `ApiEnvelope<PageData<List<OrderDto>>>` |

`ApiEnvelope<PageData<OrderDto>>` and `ApiEnvelope<PageData<List<OrderDto>>>` **are not equivalent**: given `PageData<T>` holding `List<T> items`, the second form expects `items` to be an array of arrays.

### 3.1. Root Shape Must Match

A test with a root array:

```json
[
  {"id":"O-1","amount":100,"currency":"VND"}
]
```

must not be decoded as `ApiEnvelope<List<OrderDto>>` if the contract demands a top-level object envelope. Tests should assert that Jackson throws an exception (or the validator fails when using `JsonNode`), rather than supplying a fake empty list.

### 3.2. Empty Inner Groups Carry Meaning

```json
{
  "code":"SUCCESS",
  "data":[
    [{"id":"O-1","amount":100,"currency":"VND"}],
    [],
    [{"id":"O-2","amount":200,"currency":"VND"}]
  ]
}
```

With `List<List<OrderDto>>`, assert:

- `groups.size()==3`.
- `groups.get(1).isEmpty()`.
- `groups.get(0).get(0) instanceof OrderDto`.
- Do not flatten before validation, as flattening erases the existence of the empty group.
- If the JSON includes group metadata (warehouseId, day), model a group object rather than just a list-of-lists.

## 4. Java 21 Models as the Foundation for Examples

Suppose the successful contract schema has:

```json
{
  "code": "SUCCESS",
  "message": "OK",
  "requestId": "req-001",
  "data": {
    "items": [
      {"id":"O-101","amount":125000.50,"currency":"VND"}
    ],
    "hasMore": false,
    "nextCursor": null
  }
}
```

Modeled with Java records:

```java
import java.math.BigDecimal;
import java.util.List;

public record OrderDto(
        String id,
        BigDecimal amount,
        String currency) {}

public record ApiEnvelope<T>(
        String code,
        String message,
        T data,
        String requestId) {}

public record PageData<T>(
        List<T> items,
        Boolean hasMore,
        String nextCursor) {}
```

Examples assume classes/records are placed in appropriate packages. `OrderDto` does not self-validate nonblank `id`, positive `amount`, or supported currency. `PageData.hasMore` uses `Boolean` instead of primitive `boolean` so the validator can detect a missing field rather than treating default `false` as EOF.

### 4.1. Validators Must Fail When the Contract Is Violated

```java
public final class ContractViolation
        extends RuntimeException {
    public ContractViolation(String code) {
        super(code);
    }
}

public final class UpstreamBusinessFailure
        extends RuntimeException {
    public UpstreamBusinessFailure(String code) {
        super(code == null ? "UNKNOWN_BUSINESS_ERROR" : code);
    }
}

public final class OrderContract {
    private OrderContract() {}

    public static PageData<OrderDto> requireValidPage(
            ApiEnvelope<PageData<OrderDto>> envelope) {

        if (envelope == null) {
            throw new ContractViolation("MISSING_ENVELOPE");
        }
        if (!"SUCCESS".equals(envelope.code())) {
            throw new UpstreamBusinessFailure(envelope.code());
        }

        PageData<OrderDto> page = envelope.data();
        if (page == null || page.items() == null) {
            throw new ContractViolation("MISSING_PAGE_ITEMS");
        }
        if (page.hasMore() == null) {
            throw new ContractViolation("MISSING_HAS_MORE");
        }

        if (page.hasMore() && (page.nextCursor() == null
                || page.nextCursor().isBlank())) {
            throw new ContractViolation("MISSING_NEXT_CURSOR");
        }
        if (!page.hasMore() && page.nextCursor() != null) {
            throw new ContractViolation("CONFLICTING_END_METADATA");
        }

        for (OrderDto item : page.items()) {
            if (item == null || item.id() == null
                    || item.id().isBlank()
                    || item.amount() == null
                    || item.amount().signum() < 0
                    || item.currency() == null
                    || item.currency().isBlank()) {
                throw new ContractViolation("INVALID_ORDER_ITEM");
            }
        }
        return page;
    }
}
```

This is a validator for the **example contract**: `hasMore=false ⇒ nextCursor=null` and `amount>=0`. Another upstream might return a non-null `nextCursor` on the final page or negative amounts for refunds. Always adjust test invariants to match the real contract rather than turning illustrative assumptions into universal HTTP rules.

### 4.2. Money and Date Types in Tests

For decimal money, use `BigDecimal` and assert value/scale per contract instead of `double` due to representation rounding errors. If timestamps like `validUntil` exist, prefer `Instant`/`OffsetDateTime` with clear timezone semantics and register Jackson's JSR-310 module via Spring Boot configuration; a manually created `new ObjectMapper()` **does not automatically include all modules** present in a Boot-managed mapper.

## 5. Building Independent JSON Fixtures from the Contract

An **independent fixture** means JSON input verified against the API spec/provider samples, rather than serializing a Java DTO using the same mapper inside the test.

### 5.1. Positive Fixture with Real Item

```json
{
  "code":"SUCCESS",
  "message":"OK",
  "requestId":"req-valid",
  "data":{
    "items":[
      {"id":"O-101","amount":125000.50,"currency":"VND"}
    ],
    "hasMore":false,
    "nextCursor":null
  }
}
```

Key assertions: actual element is `OrderDto`, exact ID, exact amount, business code `SUCCESS`, and valid metadata.

### 5.2. Empty-but-Valid Fixture

```json
{
  "code":"SUCCESS",
  "message":"OK",
  "requestId":"req-empty",
  "data":{
    "items":[],
    "hasMore":false,
    "nextCursor":null
  }
}
```

A valid `items=[]` **is not the same as** null/missing. With pagination, `items=[]` can also occur when `hasMore=true` with a valid `nextCursor`; never treat an empty page as EOF unless the API guarantees it.

### 5.3. Missing Field

```json
{
  "code":"SUCCESS",
  "data":{
    "hasMore":false,
    "nextCursor":null
  }
}
```

`items` is missing; if required by contract, expected result is `ContractViolation(MISSING_PAGE_ITEMS)`. Jackson can construct a record with a nullable field set to null without throwing an error on its own.

### 5.4. Explicit Null

```json
{
  "code":"SUCCESS",
  "data":{
    "items":null,
    "hasMore":false,
    "nextCursor":null
  }
}
```

Expected outcome is also invalid, yet when you need to distinguish **missing** from **explicit null**, a DTO validator alone is insufficient; use Jackson `JsonNode`/schema to check presence separately.

### 5.5. Wrong Root or Wrong Nesting

```json
{
  "code":"SUCCESS",
  "data":[
    {"id":"O-101","amount":125000.50,"currency":"VND"}
  ]
}
```

If the target is `ApiEnvelope<PageData<OrderDto>>`, `data` must be an object with `items`, not an array. The test must fail mapping; do not coerce it to `ApiEnvelope<List<OrderDto>>` just to make the error go away unless the API contract changed.

### 5.6. HTTP 200 + Business Failure

```json
{
  "code":"SESSION_EXPIRED",
  "message":"Authentication expired",
  "data":null
}
```

Expected outcome is `UpstreamBusinessFailure` per policy, **not** success with an empty page. HTTP status stays 200 in metrics while business codes are recorded separately.

### 5.7. Additive Changes vs. Breaking Changes

**Additive:**

```json
{
  "code":"SUCCESS",
  "apiVersion":"v2",
  "data":{
    "items":[],
    "hasMore":false,
    "nextCursor":null,
    "watermark":"2026-12-11T09:00:00Z"
  }
}
```

**Breaking:**

```json
{
  "code":"SUCCESS",
  "data":{
    "records":[],
    "hasMore":false,
    "nextCursor":null
  }
}
```

If the client tolerates unknown optional fields, the additive fixture should pass while the breaking fixture must fail when required `items` disappears. If using a strict unknown-fields policy, the additive fixture may fail intentionally, requiring an explicit compatibility policy decision instead of arbitrarily tweaking the test.

## 6. Type Erasure: Proving `LinkedHashMap` Is Not a DTO

Java `List<T>` and `ApiEnvelope<T>` lose their generic arguments when passed to a decoder using only a raw `Class<?>`.

Wrong:

```java
ObjectMapper mapper = new ObjectMapper();
ApiEnvelope<?> result =
        mapper.readValue(json, ApiEnvelope.class);
Object data = result.data();
// data is typically a LinkedHashMap when JSON data is an object.
```

An unchecked cast does not restore erased generic type information:

```java
@SuppressWarnings("unchecked")
ApiEnvelope<PageData<OrderDto>> casted =
        (ApiEnvelope<PageData<OrderDto>>) result;

// Usually fails with ClassCastException when reading data as PageData.
PageData<OrderDto> page = casted.data();
```

In a `List.class` scenario, casting to `List<OrderDto>` may temporarily succeed because the runtime raw `List` matches, yet `get(0)` fails because the real element is a `Map`. Therefore, tests must assert not only that the list is an `ArrayList`, but **the runtime class of its elements**.

### 6.1. A Generic Helper Can Still Be Wrong

```java
public <T> ApiEnvelope<T> readGeneric(
        String json) throws Exception {
    return mapper.readValue(
            json,
            new TypeReference<ApiEnvelope<T>>() {});
}
```

Inside a generic method, `T` is not bound to a concrete runtime type, so the type token `ApiEnvelope<T>` cannot automatically know the caller wanted `PageData<OrderDto>`. The caller must pass a complete `TypeReference<ApiEnvelope<PageData<OrderDto>>>` or `JavaType`.

## 7. Jackson `TypeReference`: Testing Proper Nested Generics

`com.fasterxml.jackson.core.type.TypeReference<T>` captures generic type metadata via an anonymous subclass.

### 7.1. JUnit 5 Test for Generic Element Runtime Type

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderJsonContractTest {

    private final ObjectMapper mapper = new ObjectMapper();

    private static final TypeReference<
            ApiEnvelope<PageData<OrderDto>>> TYPE =
            new TypeReference<>() {};

    @Test
    void decodesTypedOrdersAndValidatesContract()
            throws Exception {

        String json = """
                {
                  "code":"SUCCESS",
                  "data":{
                    "items":[
                      {"id":"O-101","amount":125000.50,
                       "currency":"VND"}
                    ],
                    "hasMore":false,
                    "nextCursor":null
                  }
                }
                """;

        ApiEnvelope<PageData<OrderDto>> response =
                mapper.readValue(json, TYPE);

        PageData<OrderDto> page =
                OrderContract.requireValidPage(response);

        assertEquals(1, page.items().size());
        assertInstanceOf(OrderDto.class, page.items().get(0));
        assertEquals("O-101", page.items().get(0).id());
        assertEquals(
                new BigDecimal("125000.50"),
                page.items().get(0).amount());
        assertFalse(page.hasMore());
    }

    @Test
    void rawClassLosesNestedType() throws Exception {
        String json = """
                {
                  "code":"SUCCESS",
                  "data":{
                    "items":[
                      {"id":"O-101","amount":1,
                       "currency":"VND"}
                    ],
                    "hasMore":false
                  }
                }
                """;

        ApiEnvelope<?> raw =
                mapper.readValue(json, ApiEnvelope.class);

        assertInstanceOf(
                java.util.LinkedHashMap.class, raw.data());

        ApiEnvelope<PageData<OrderDto>> typed =
                mapper.readValue(json, TYPE);

        assertInstanceOf(PageData.class, typed.data());
        assertInstanceOf(
                OrderDto.class, typed.data().items().get(0));
    }
}
```

The test uses an independently written JSON fixture and makes concrete assertions on element types and amounts, rather than merely checking `assertNotNull(page)`. This JUnit sample **makes no network calls**; testing HTTP converters and statuses requires separate adapter/integration tests.

### 7.2. List-of-Lists and Map-of-Lists Also Need Exact Type Tokens

```java
TypeReference<
        ApiEnvelope<List<List<OrderDto>>>> grouped =
        new TypeReference<>() {};

TypeReference<
        ApiEnvelope<Map<String, List<OrderDto>>>> byRegion =
        new TypeReference<>() {};
```

With `data:[[],[order]]`, assert group count and the empty group. With `data:{"north":[order]}`, assert `byRegion.get("north").get(0) instanceof OrderDto`. The two types are not interchangeable even though both contain `OrderDto` at the leaf level.

## 8. `JavaType` and `TypeFactory`: Testing Dynamically Constructed Generic Types

A reusable decoder sometimes receives the DTO class from **trusted** runtime metadata, such as an `OrderDto.class` statically selected by an adapter. In Jackson, `JavaType` preserves the type tree instead of passing raw `ApiEnvelope.class`.

### 8.1. Building `ApiEnvelope<PageData<OrderDto>>`

```java
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.type.TypeFactory;

ObjectMapper mapper = new ObjectMapper();
TypeFactory types = mapper.getTypeFactory();

JavaType orderType = types.constructType(OrderDto.class);
JavaType pageType = types.constructParametricType(
        PageData.class, orderType);
JavaType envelopeType = types.constructParametricType(
        ApiEnvelope.class, pageType);

ApiEnvelope<?> envelope =
        mapper.readValue(json, envelopeType);

assertInstanceOf(PageData.class, envelope.data());

PageData<?> page = (PageData<?>) envelope.data();
assertInstanceOf(OrderDto.class, page.items().get(0));
```

A test must verify the actual element is `OrderDto` rather than only asserting `data!=null`. Because `ApiEnvelope<?>` lacks a static `T` in this snippet, the object is decoded into the right runtime shape, yet callers still need a typed API or validation before casting via an allowlisted type registry.

### 8.2. Testing `Map<String,List<OrderDto>>`

```java
JavaType listType = types.constructCollectionType(
        List.class, OrderDto.class);

JavaType mapType = types.constructMapType(
        Map.class,
        types.constructType(String.class),
        listType);

JavaType envelopeMapType = types.constructParametricType(
        ApiEnvelope.class, mapType);

ApiEnvelope<?> typedMapEnvelope =
        mapper.readValue(mapJson, envelopeMapType);

assertInstanceOf(Map.class, typedMapEnvelope.data());
```

When continuing to inspect groups and items, cast through a verified type or use `JsonNode`/a typed converter; never allow raw `Map<String,Object>` to leak into the domain.

### 8.3. Generic Methods Must Receive the Type Token from the Caller

Testing a helper:

```java
public final class JsonReader {
    private final ObjectMapper mapper;

    public JsonReader(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public <T> T decode(
            String body,
            TypeReference<T> type) throws IOException {
        return mapper.readValue(body, type);
    }
}
```

Caller:

```java
ApiEnvelope<PageData<OrderDto>> result =
        reader.decode(
                validJson,
                new TypeReference<
                    ApiEnvelope<PageData<OrderDto>>>() {});
```

Test the helper with a payload containing at least one element to avoid empty lists masking broken generic decoders. Verify with `assertInstanceOf(OrderDto.class, ...)`. `IOException` and `TypeReference` require their corresponding imports.

**Security:** Never let external JSON specify arbitrary class names passed to `Class.forName()` or broad default typing to "fix" erasure. A dynamic payload registry must allowlist endpoint/schema/version combinations.

## 9. Missing, Explicit Null, Empty Array, Empty Object, and Empty Body

These five responses carry distinct meanings:

```json
{"code":"SUCCESS","data":{"items":[],"hasMore":false}}
```

```json
{"code":"SUCCESS","data":{"items":null,"hasMore":false}}
```

```json
{"code":"SUCCESS","data":{"hasMore":false}}
```

```json
{"code":"SUCCESS","data":{"items":{},"hasMore":false}}
```

```http
HTTP/1.1 204 No Content
```

Plus HTTP 200 with a zero-byte body: it also differs from JSON `null` or a JSON object with empty fields.

### 9.1. Expected Results Matrix

| Data | Contract expecting required `List` `items` | Test outcome |
|---|---|---|
| `items:[]` | Valid empty list | Pass if schema allows |
| `items:null` | Field present but null | `ContractViolation` |
| Missing `items` | Required field missing | `ContractViolation` |
| `items:{}` | Object instead of array | Mapping/contract error |
| `items:[null]` | Null element | `ContractViolation` if forbidden |
| `items:[[...]]` | Wrong nesting depth | Mapping/contract error |
| `items:""` | String instead of array | Decode error |
| Missing `data` | Page object missing | `ContractViolation` |
| `data:null` | Explicit null | `ContractViolation` on success |
| HTTP 204 | No response body | Per endpoint contract, do not try parsing required envelope |
| HTTP 200 empty body | No JSON body | `ContractViolation` if endpoint requires JSON |
| Missing `hasMore` | Boolean missing | `ContractViolation`, never fake EOF |
| `hasMore:null` | Explicit null | `ContractViolation` if required |

**Important:** A Jackson record with `List<T> items` can receive `null` when the property is missing. Java's `List<T>` type does not enforce non-null guarantees. Run Bean Validation or a contract validator after deserialization.

### 9.2. Testing with a DTO Validator

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class MissingDataTest {
    private final ObjectMapper mapper = new ObjectMapper();

    private static final TypeReference<
            ApiEnvelope<PageData<OrderDto>>> TYPE =
            new TypeReference<>() {};

    @Test
    void emptyListIsValidButMissingListFails()
            throws Exception {

        String empty = """
                {
                  "code":"SUCCESS",
                  "data":{"items":[],"hasMore":false}
                }
                """;

        String missing = """
                {
                  "code":"SUCCESS",
                  "data":{"hasMore":false}
                }
                """;

        PageData<OrderDto> page =
                OrderContract.requireValidPage(
                        mapper.readValue(empty, TYPE));
        assertTrue(page.items().isEmpty());

        assertThrows(
                ContractViolation.class,
                () -> OrderContract.requireValidPage(
                        mapper.readValue(missing, TYPE)));
    }

    @Test
    void nullListIsNotEmptyList() {
        String json = """
                {
                  "code":"SUCCESS",
                  "data":{"items":null,"hasMore":false}
                }
                """;

        assertThrows(
                ContractViolation.class,
                () -> OrderContract.requireValidPage(
                        mapper.readValue(json, TYPE)));
    }

    @Test
    void missingHasMoreMustNotBecomeEof() {
        String json = """
                {
                  "code":"SUCCESS",
                  "data":{"items":[]}
                }
                """;

        assertThrows(
                ContractViolation.class,
                () -> OrderContract.requireValidPage(
                        mapper.readValue(json, TYPE)));
    }
}
```

These tests use `Boolean hasMore` to preserve null/missing detection. A primitive `boolean hasMore` can be defaulted to `false` by Jackson in certain configurations, hiding metadata errors.

### 9.3. Using `JsonNode` to Distinguish Non-Existent Properties from JSON `null`

```java
import com.fasterxml.jackson.databind.JsonNode;

JsonNode root = mapper.readTree(json);
if (root == null || !root.isObject()) {
    throw new ContractViolation("ENVELOPE_NOT_OBJECT");
}

JsonNode data = root.get("data");

if (data == null) {
    throw new ContractViolation("MISSING_DATA");
}
if (data.isNull()) {
    throw new ContractViolation("NULL_DATA");
}
if (!data.isObject()) {
    throw new ContractViolation("DATA_NOT_OBJECT");
}

JsonNode items = data.get("items");
if (items == null) {
    throw new ContractViolation("MISSING_ITEMS");
}
if (items.isNull()) {
    throw new ContractViolation("NULL_ITEMS");
}
if (!items.isArray()) {
    throw new ContractViolation("ITEMS_NOT_ARRAY");
}
```

Jackson's `JsonNode.get("items")` returns Java `null` when the property does not exist, and `NullNode` when JSON contains an explicit null. `path()` returns `MissingNode` instead of null, which is useful for traversal, though forgetting to check `isMissingNode()` can accidentally conflate states.

Test distinguishing them:

```java
@Test
void explicitNullAndMissingHaveDifferentJsonNodes()
        throws Exception {

    JsonNode missing = mapper.readTree(
            "{\"code\":\"SUCCESS\"}");

    JsonNode nullValue = mapper.readTree(
            "{\"code\":\"SUCCESS\",\"data\":null}");

    assertNull(missing.get("data"));
    assertNotNull(nullValue.get("data"));
    assertTrue(nullValue.get("data").isNull());
    assertTrue(missing.path("data").isMissingNode());
}
```

If presence checks apply to only a few fields, you do not need to parse the entire body twice in production; use a custom deserializer or schema validator. The test here illustrates tree semantics rather than mandating intermediate tree decoding for every API.

### 9.4. An Empty Page Is Not Necessarily EOF

```json
{
  "code":"SUCCESS",
  "data":{
    "items":[],
    "hasMore":true,
    "nextCursor":"cursor-2"
  }
}
```

This can be a valid empty nonterminal page under a cursor contract. Tests must prove the adapter continues requesting the next page when `hasMore=true` and `nextCursor` is valid, while enforcing `maxPages`/cycle guards. Never write `if(items.isEmpty()) break;` as a universal rule.

## 10. Verifying Nested Lists and Map Values at the Exact Depth

A decoder might return the right outer `List<?>` while inner elements remain `LinkedHashMap` or lists at the wrong nesting depth.

### 10.1. Testing Group Structure Preservation

```java
@Test
void preservesNestedGroups() throws Exception {
    String json = """
            {
              "code":"SUCCESS",
              "data":[
                [
                  {"id":"O-1","amount":100,"currency":"VND"}
                ],
                [],
                [
                  {"id":"O-2","amount":200,"currency":"VND"}
                ]
              ]
            }
            """;

    TypeReference<
            ApiEnvelope<List<List<OrderDto>>>> type =
            new TypeReference<>() {};

    ApiEnvelope<List<List<OrderDto>>> response =
            mapper.readValue(json, type);

    List<List<OrderDto>> groups = response.data();

    assertEquals(3, groups.size());
    assertEquals(1, groups.get(0).size());
    assertTrue(groups.get(1).isEmpty());
    assertEquals("O-2", groups.get(2).get(0).id());
    assertInstanceOf(
            OrderDto.class, groups.get(0).get(0));
}
```

Calling `flatMap(List::stream)` before assertions erases the empty group. Tests must verify the initial nested shape prior to business transformations.

### 10.2. Testing `Map<String,List<OrderDto>>`

```java
@Test
void mapsRegionsToTypedOrders() throws Exception {
    String json = """
            {
              "code":"SUCCESS",
              "data":{
                "north":[
                  {"id":"O-1","amount":100,"currency":"VND"}
                ],
                "south":[]
              }
            }
            """;

    TypeReference<
            ApiEnvelope<Map<String,List<OrderDto>>>> type =
            new TypeReference<>() {};

    ApiEnvelope<Map<String,List<OrderDto>>> response =
            mapper.readValue(json, type);

    assertEquals(2, response.data().size());
    assertInstanceOf(
            OrderDto.class,
            response.data().get("north").get(0));
    assertTrue(response.data().get("south").isEmpty());
}
```

If region keys are user-controlled data, never feed raw keys into metric labels or file paths. If root `data` has fields like `regions` and `totalCount`, model a `GroupedResponse<T>` DTO instead of forcing a wrong-shaped `Map<String,List<T>>`.

### 10.3. List of Pages Differs from Page of Lists

```java
ApiEnvelope<List<PageData<OrderDto>>> pages;
ApiEnvelope<PageData<List<OrderDto>>> pageWithGroups;
```

Test fixtures must differ in shape:

```json
{
  "data":[
    {"items":[{"id":"O-1"}],"hasMore":false}
  ]
}
```

versus:

```json
{
  "data":{
    "items":[[{"id":"O-1"}]],
    "hasMore":false
  }
}
```

Do not swap models just because IDE generic signatures look "close." Each `[]` level corresponds to one `List<>` level.

## 11. Schema Evolution: Additive, Breaking, and Semantics-Changing

**Schema evolution tests** must answer: is a new upstream version compatible with old clients, and can new clients still read responses from older versions?

### 11.1. Change Matrix

| Upstream change | Risk | Test expectation |
|---|---|---|
| Add optional field | Potentially forward-compatible | Pass if unknown-field policy is tolerant |
| Add new required field | Old clients may omit field in requests | Provider/consumer compatibility review |
| Rename required field `items→records` | Old clients see null/missing | Fail or versioned mapper |
| Change `items` array→object | Shape-breaking | Decode/contract failure |
| Change `amount` number→string | Coercion or failure | Assert explicit policy, do not rely on defaults |
| Change `amount` number→object | Breaking | Decode failure |
| Change `hasMore` true/false→"Y"/"N" | Type/semantics change | Explicit adapter/version |
| Add enum value `BACKORDERED` | Unknown enum risk | Clear policy, test fixture |
| Omit `nextCursor` when `hasMore=true` | Contract violation | Fail; never treat as EOF |
| Change UTC timestamp→local timestamp | Semantic breaking | Assert timezone conversion |
| Change root object→array | Breaking | Fail, do not cast |
| Change meaning of HTTP 404 | Business contract breaking | Adapter error mapping test |
| Add envelope layer | Nested structure change | Updated type token/DTO |
| Switch to snake_case from camelCase | Field binding breaking | `@JsonProperty`/`@JsonAlias`/version config |
| Add pagination where whole list was returned | Behavioral contract change | Full workflow/EOF test |
| Change sort order/consistency | Semantics-breaking, JSON unchanged | Pagination/cross-page tests |

**Compatibility is more than syntax.** JSON might keep the exact same fields while `amount` switches from minor currency units to major units, or `hasMore` changes meaning from "more snapshot data" to "server still processing" — serious semantic shifts that decoder tests cannot catch alone. You need contract docs and business invariants.

### 11.2. Consumer Backward/Forward Compatibility

- **New consumer + old provider:** New client version still reads old responses when compatibility is promised.
- **Old consumer + new provider:** Provider adding fields does not crash old clients under agreed tolerant/strict policies.
- **New consumer + new provider:** New contract works.
- **Unsupported provider version:** Fails with classification or switches adapters intentionally; never guesses field mappings arbitrarily.

### 11.3. Testing Versions with Independent Fixtures

Store fixtures in **application test resources** in real practice, e.g.:

```text
src/test/resources/contracts/orders/
  v1-success.json
  v1-empty.json
  v2-additive.json
  v2-breaking-records.json
  v2-business-error.json
```

This is an **illustrative project layout**, not a request to create extra files in the current workspace. Each fixture should record its source (OpenAPI/provider sample), API version, capture date, and scenario. **Never store production tokens/PII** in fixtures; use synthetic data.

### 11.4. Do Not Modify Tests Just to Turn Them Green

When a new fixture fails because of field `records`, do not immediately slap `@JsonIgnoreProperties(ignoreUnknown=true)` on to make tests pass. Required `items` is still missing: you must decide the API v2 mapping/version strategy, update the validator, and add negative tests guarding the old schema.

## 12. Unknown Fields: Strict-vs.-Tolerant Is a Testable Policy

Jackson handles unknown fields depending on `ObjectMapper` and annotations/configuration. A vanilla `new ObjectMapper()` and a Spring Boot-managed mapper **do not necessarily share the same default policy**; never assume from a standalone mapper unit test that production's `RestClient` codec behaves identically.

### 12.1. Strict Mode Fails on New Fields

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper strict = productionMapper.copy()
        .configure(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
                true);

String withNewField = """
        {
          "id":"O-1",
          "amount":100,
          "currency":"VND",
          "loyaltyTier":"GOLD"
        }
        """;

assertThrows(
        com.fasterxml.jackson.databind.exc.UnrecognizedPropertyException.class,
        () -> strict.readValue(
                withNewField, OrderDto.class));
```

`productionMapper` must be provided by the test fixture/Spring context (or replaced by `new ObjectMapper()` with explicit configuration); the example illustrates a **strict test**, not that strict mode fits every API.

### 12.2. Tolerant Mode for Optional Additive Fields

```java
ObjectMapper tolerant = productionMapper.copy()
        .configure(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
                false);

OrderDto order = tolerant.readValue(
        withNewField, OrderDto.class);

assertEquals("O-1", order.id());
```

Tolerant mode only ignores **unknown properties**. It **does not make missing required fields valid**; a validator is still required. Also assert that critical fields remain present with the right types.

### 12.3. `@JsonIgnoreProperties` Is Scoped Per DTO

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record CompatibleOrderDto(
        String id,
        BigDecimal amount,
        String currency) {}
```

This suits contracts permitting optional additive fields. However, if the upstream **renames** `id` to `order_id`, unknown field `order_id` is ignored while `id=null`. A validator catching `MISSING_ID` is mandatory.

### 12.4. `@JsonProperty` and `@JsonAlias` Must Be Tested with Exact JSON Names

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public record PartnerPage<T>(
        @JsonProperty("items")
        List<T> items,

        @JsonAlias({"has_more", "hasNext"})
        Boolean hasMore,

        @JsonAlias({"next_cursor"})
        String nextCursor) {}
```

Test both `hasMore` and `has_more` if policy supports both. Aliases are valid only when two names truly carry identical semantics; never use aliases to mask semantic changes. Note that `@JsonProperty(required=true)` is not a silver bullet for catching every missing/null field across all creator/property modes; combine it with structural/schema validation when contracts are strict.

### 12.5. NamingStrategy Can Be Set, Yet Requires Integration Tests

A Spring Boot-managed `ObjectMapper` might configure `SNAKE_CASE`; a DTO with `hasMore` reads from `has_more` under that setting. Yet a helper calling `new ObjectMapper()` directly will not inherit that strategy. Test the **exact mapper used by `RestClient`/`WebClient`**, not just isolated mapper unit tests.

## 13. Numbers, Enums, Dates, and Coercion Are Part of the JSON Contract

Jackson can be configured to allow certain coercions like string number → numeric or empty string → null; that is a policy, not a cross-version guarantee.

### 13.1. Money and Precision

Fixture:

```json
{
  "id":"O-1",
  "amount":125000.50,
  "currency":"VND"
}
```

With `BigDecimal`, test:

```java
OrderDto order = mapper.readValue(
        json, OrderDto.class);

assertEquals(
        new BigDecimal("125000.50"),
        order.amount());
```

If the contract uses integer minor units, use `long`/`BigInteger` per range, and test overflow. Never assume `amount=125000.50` always means 125,000.50 VND; know the provider's unit/rounding/currency semantics.

### 13.2. Testing Numeric Coercion

Variants:

```json
{"id":"O-1","amount":125000.50,"currency":"VND"}
```

```json
{"id":"O-1","amount":"125000.50","currency":"VND"}
```

```json
{"id":"O-1","amount":{},"currency":"VND"}
```

If the contract mandates a JSON number, the string variant must be treated as a schema violation **even if Jackson can coerce it**. Check via `JsonNode` (`node.get("amount").isNumber()`) or strict coercion configuration for your version; do not rely on default behavior.

### 13.3. Enums and New Values

```java
public enum FulfillmentState {
    CREATED,
    SHIPPED,
    DELIVERED
}
```

When upstream returns `"PARTIALLY_SHIPPED"`, there are at least three policies:

1. Fail fast (strict contract).
2. Map to an `UNKNOWN` sentinel with telemetry/case handling.
3. Version-aware mapping/feature gating.

Tests must prove the **chosen policy**; never default unknown enums to `null` and let domain code treat it as `CREATED`.

### 13.4. Timestamps, Timezones, and Leap Cases

Test `Instant`/`OffsetDateTime` with explicit-offset ISO-8601, end-of-day, daylight-saving transitions (if domain has regional timezones), missing zones, and malformed dates. When using Jackson's Java Time Module, test the actual production `ObjectMapper` configured with that module. Compare UTC instants, not arbitrary string formats when semantics represent an instant.

### 13.5. Unicode, Encoding, and Control Characters

Fixtures should cover IDs/names with Vietnamese Unicode, combining characters, dots, slashes, ampersands, and escaped characters; the JSON parser decodes UTF-8 while the URI builder must encode query/path independently. Verify text stays uncorrupted, PII payloads are never logged, and raw input is never spliced into headers/URLs.

## 14. Post-Deserialization Validation: Valid Schema Does Not Guarantee Valid Values

A DTO may parse cleanly yet violate business invariants:

```json
{
  "code":"SUCCESS",
  "data":{
    "items":[
      {"id":"","amount":-5,"currency":"???"}
    ],
    "hasMore":true,
    "nextCursor":""
  }
}
```

Jackson creates the object without trouble. The contract validator must catch blank IDs, invalid amounts, unsupported currencies, and missing/blank cursors.

### 14.1. Bean Validation Is Useful, Yet Must Be Invoked

With Jakarta Validation:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.DecimalMin;

public record ValidatedOrderDto(
        @NotBlank String id,
        @NotNull
        @DecimalMin("0.00") BigDecimal amount,
        @NotBlank String currency) {}

public record ValidatedPage<T>(
        @NotNull
        List<@NotNull @Valid T> items,
        @NotNull Boolean hasMore,
        String nextCursor) {}
```

**Important:** Jackson does not run Bean Validation automatically during `mapper.readValue(...)`. You must invoke a `Validator` at the adapter or integration boundary:

```java
import jakarta.validation.Validator;

Set<ConstraintViolation<ValidatedPage<ValidatedOrderDto>>> violations =
        validator.validate(page);

if (!violations.isEmpty()) {
    throw new ContractViolation("BEAN_VALIDATION_FAILED");
}
```

Requires imports `java.util.Set` and `jakarta.validation.ConstraintViolation`; `validator` is an instance from a Jakarta Bean Validation provider (such as Hibernate Validator with appropriate dependencies), not a magically appearing interface. Cascading validation on nested generic containers depends on annotation placement and provider configuration, so test it directly.

### 14.2. Cross-Field Invariants Need Custom Validation

Field-level annotations like `@NotNull` cannot express everything:

```text
hasMore = true  ⇒ nextCursor nonblank
hasMore = false ⇒ nextCursor absent, if required by contract
code = SUCCESS  ⇒ data != null
amount currency unit consistent
item.tenantId matches authenticated tenant
```

Verify these via custom validators or class-level constraints, with tests for **every branch**. Never return `data=[]` automatically when validation fails, as that hides upstream errors.

### 14.3. Security: Valid Data Shape Is Not Authorization

If JSON contains `tenantId="bob"` while the request was made for Alice, decoding and Bean Validation may still pass. The business adapter must enforce resource ownership/scope against the expected tenant/auth context. Test with synthetic tenants and assert no data caching/bleed, without using real user PII in tests.

## 15. `RestClient` 6.1: Verifying Generic Responses at the HTTP Boundary

Jackson unit tests do not prove Spring `RestClient` picks the right message converter, status handler, and generic type token. `RestClient.ResponseSpec` provides `body(ParameterizedTypeReference<T>)` and `toEntity(ParameterizedTypeReference<T>)` overloads.

### 15.1. Real Adapter Using Nested Generic Types

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class OrderRestAdapter {
    private static final ParameterizedTypeReference<
            ApiEnvelope<PageData<OrderDto>>> TYPE =
            new ParameterizedTypeReference<>() {};

    private final RestClient rest;

    public OrderRestAdapter(RestClient rest) {
        this.rest = rest;
    }

    public PageData<OrderDto> fetch() {
        ApiEnvelope<PageData<OrderDto>> envelope =
                rest.get()
                    .uri("/v1/orders?limit=100")
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .body(TYPE);

        return OrderContract.requireValidPage(envelope);
    }
}
```

In production, add trusted `baseUrl`, request-local auth, timeouts/retries, safe logging, and byte caps. Never pass `ApiEnvelope.class` followed by an unchecked cast, as runtime data readily becomes a `Map`.

### 15.2. Spring `MockRestServiceServer` and JUnit

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class OrderRestAdapterTest {
    @Test
    void readsTypedPageThroughHttpConverter() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://orders.partner.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        server.expect(requestTo(
                "https://orders.partner.example/v1/orders?limit=100"))
                .andRespond(withSuccess(
                    """
                    {
                      "code":"SUCCESS",
                      "data":{
                        "items":[
                          {"id":"O-1","amount":100.25,
                           "currency":"VND"}
                        ],
                        "hasMore":false
                      }
                    }
                    """,
                    MediaType.APPLICATION_JSON));

        PageData<OrderDto> page =
                new OrderRestAdapter(builder.build()).fetch();

        assertEquals(1, page.items().size());
        assertInstanceOf(
                OrderDto.class, page.items().get(0));
        assertEquals("O-1", page.items().get(0).id());
        server.verify();
    }
}
```

This test verifies the Spring converter request/response inside the JVM, yet **opens no sockets** and does not prove TLS/proxy/connection pooling. Requires `spring-test` compatible with Spring Framework 6.1.

### 15.3. Testing HTTP Status and Body Separately

In separate tests with a fresh server/builder, return:

| Response | Assertion |
|---|---|
| HTTP 200 + valid typed page | `PageData<OrderDto>` with right item |
| 200 + missing/null `items` | `ContractViolation` |
| 200 + wrong JSON root | Decoder/mapping failure |
| 200 + code `SESSION_EXPIRED` | Business/auth failure |
| 200 + empty body | Contract failure if required |
| 204 No Content | Endpoint-specific, not automatically success-empty |
| 200 + `Content-Type: text/html` | Media type/converter failure |
| 401/403 | Never return empty page; auth failure |
| 404 | Per resource contract, do not assume EOF |
| 429 | Rate limit; bounded retry |
| 503 + HTML error | HTTP failure, do not parse success DTO |

If using `RestClient.exchange(...)` instead of `retrieve()`, handle status and response lifecycle inside the callback; `retrieve`'s default status handlers do not apply automatically.

### 15.4. `ResponseEntity` and `ApiEnvelope` at Two Layers

```java
ResponseEntity<ApiEnvelope<PageData<OrderDto>>> response =
        rest.get()
            .uri("/v1/orders")
            .retrieve()
            .toEntity(TYPE);
```

`ResponseEntity<T>` is the Spring HTTP wrapper, whereas `ApiEnvelope<T>` is the JSON body schema. Test status/headers and body/type separately.

## 16. `WebClient`: Reactive Generics and `StepVerifier`

Publisher `Mono<T>` is lazy: if a test only calls the method returning `Mono` without subscribing, the HTTP call and decode may never occur. `bodyToMono(ParameterizedTypeReference<ApiEnvelope<PageData<OrderDto>>>)` preserves nested generic types.

### 16.1. Typed Reactive Adapter

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class OrderWebClientAdapter {
    private static final ParameterizedTypeReference<
            ApiEnvelope<PageData<OrderDto>>> TYPE =
            new ParameterizedTypeReference<>() {};

    private final WebClient client;

    public OrderWebClientAdapter(WebClient client) {
        this.client = client;
    }

    public Mono<PageData<OrderDto>> fetch() {
        return client.get()
                .uri("/v1/orders?limit=100")
                .retrieve()
                .bodyToMono(TYPE)
                .switchIfEmpty(Mono.error(
                        new ContractViolation(
                                "MISSING_BODY")))
                .map(OrderContract::requireValidPage);
    }
}
```

Never use `bodyToFlux(OrderDto.class)` expecting it to extract `data.items` from a JSON object envelope. It is not a JSONPath decoder; when the root is a genuine JSON array, `bodyToFlux(OrderDto.class)` may be used per codec/format.

### 16.2. `MockWebServer` + `StepVerifier`

Example relies on OkHttp MockWebServer package `okhttp3.mockwebserver`; requires matching test dependency version alongside `reactor-test`:

```java
import static org.junit.jupiter.api.Assertions.*;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class OrderReactiveTest {
    @Test
    void emitsTypedOrderPage() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader(
                        "Content-Type", "application/json")
                    .setBody("""
                        {
                          "code":"SUCCESS",
                          "data":{
                            "items":[
                              {"id":"O-9","amount":200,
                               "currency":"VND"}
                            ],
                            "hasMore":false
                          }
                        }
                        """));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            StepVerifier.create(
                    new OrderWebClientAdapter(client).fetch())
                    .assertNext(page -> {
                        assertEquals(1, page.items().size());
                        assertInstanceOf(
                                OrderDto.class,
                                page.items().get(0));
                    })
                    .verifyComplete();

            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

WebClient tests should also exercise:

- HTTP 200 with `items=[]` produces a `PageData` with an empty `List`.
- HTTP 204/no body produces `Mono.empty` at the decode layer, yet the adapter throws `ContractViolation` if a body is required.
- 200 + business error produces `Mono.error`.
- Malformed JSON produces a decode error, not empty success.
- 503 produces an HTTP error; slow body/cancellation must release resources.
- Two subscriptions must never share user state.
- An envelope response cannot be treated as a top-level `List`.
- Test byte/codec size limits, not only tiny JSON payloads.

If using a manually built Spring `WebClient`, test codec/`ObservationRegistry` configuration matching production, not just `ObjectMapper` in JUnit.

## 17. Java 21 JDK `HttpClient`: Real HTTP Tests on Loopback

JDK `java.net.http.HttpClient` does not automatically deserialize JSON into generic DTOs. An adapter typically does:

```java
HttpResponse<String> response =
        client.send(
                request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new UpstreamHttpFailure(response.statusCode());
}

ApiEnvelope<PageData<OrderDto>> envelope =
        mapper.readValue(
                response.body(),
                new TypeReference<
                    ApiEnvelope<PageData<OrderDto>>>() {});

return OrderContract.requireValidPage(envelope);
```

### 17.1. Testing with `com.sun.net.httpserver.HttpServer`

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class JdkJsonClientTest {

    @Test
    void readsTypedJsonOverLoopback() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/orders", exchange -> {
            byte[] bytes = """
                    {
                      "code":"SUCCESS",
                      "data":{"items":[],"hasMore":false}
                    }
                    """.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, bytes.length);
            try (var out = exchange.getResponseBody()) {
                out.write(bytes);
            }
        });

        server.start();
        try (HttpClient http = HttpClient.newHttpClient()) {
            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/orders");

            HttpRequest req = HttpRequest.newBuilder(uri)
                    .GET().build();

            HttpResponse<String> response =
                    http.send(
                        req, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());

            ApiEnvelope<PageData<OrderDto>> typed =
                    new ObjectMapper().readValue(
                        response.body(),
                        new TypeReference<
                            ApiEnvelope<PageData<OrderDto>>>() {});

            assertTrue(OrderContract
                    .requireValidPage(typed)
                    .items().isEmpty());
        } finally {
            server.stop(0);
        }
    }
}
```

Java 21 `HttpClient` has a close lifecycle; on the Java module path, module `jdk.httpserver` may be needed. Loopback HTTP does not test TLS certificate/hostname verification, proxies, or mTLS credentials.

### 17.2. Separating HTTP Status, `Content-Type`, and JSON Schema

HTTP 503 + HTML body must be classified as an upstream HTTP error **before** attempting to parse the success envelope. HTTP 200 + truncated JSON is a decode error; HTTP 200 + missing `items` is a contract error; HTTP 200 + code `FAILED` is a business error. Connection reset before response is a transport error **with no fabricated 503/504 status**.

### 17.3. Large Response Bodies: Enforce Caps Before Buffering

`BodyHandlers.ofString()` buffers the whole body; for untrusted responses, enforce a read limit before JSON mapping. Idea with `ofInputStream()`:

```java
import java.io.InputStream;
import java.io.IOException;
import java.net.http.HttpResponse;

static byte[] readBounded(
        HttpResponse<InputStream> response, int maxBytes)
        throws IOException {

    if (maxBytes <= 0 || maxBytes >= Integer.MAX_VALUE) {
        throw new IllegalArgumentException("Invalid cap");
    }

    try (InputStream body = response.body()) {
        byte[] bytes = body.readNBytes(maxBytes + 1);
        if (bytes.length > maxBytes) {
            throw new IOException("BODY_TOO_LARGE");
        }
        return bytes;
    }
}
```

Remember to close `InputStream` on HTTP error paths as well. `readNBytes(max+1)` caps buffered bytes in memory, **not** decoded-bytes limits when compression is present, JSON depth, total items, deadlines, or backpressure. If the API returns large files, use a proper streaming sink.

## 18. HTTP Failures and Error Envelopes Do Not Share the Success DTO

A partner may return:

```json
{"code":"SUCCESS","data":{"items":[],"hasMore":false}}
```

yet HTTP 422 returns:

```json
{"error":{"code":"INVALID_FILTER","message":"Invalid dates"}}
```

The HTTP layer must select the success/error branch by status/`Content-Type`; do not try to decode error JSON into `ApiEnvelope<PageData<OrderDto>>` and report a context-free mapping error.

| Response | Classification |
|---|---|
| 200 + success page | Success |
| 200 + code `SESSION_EXPIRED` | Business/auth failure |
| 200 + `items` missing | Contract failure |
| 200 + malformed JSON | Decode failure |
| 200 + HTML login page | Media type/contract failure |
| 204 no body | Per endpoint contract |
| 401/403 | Auth/authorization failure |
| 404 | Endpoint-specific |
| 422 + error JSON | Typed client/error validation failure |
| 429 | Throttling, `Retry-After` |
| 502/503/504 | Upstream/gateway HTTP failure |
| DNS/TLS/socket reset | Transport failure, no HTTP status |

Never use:

```java
try {
    return fetchOrders();
} catch (Exception ex) {
    return List.of(); // WRONG: false empty dataset
}
```

A valid empty `List` must come from a **contract-compliant JSON success payload**, never a swallowed exception.

## 19. Retries, Timeouts, and Cancellation in Contract Tests

A GET test returning 503 then 200 valid JSON with `maxAttempts=2` must assert:

- The mock HTTP server receives exactly 2 requests; no third request.
- The 503 attempt is not turned into an empty page.
- The final page decodes into `OrderDto` and passes validation.
- The same URI/query/cursor/snapshot/auth context is preserved across retries.
- Backoff/`Retry-After` and overall deadline are capped.
- No double retries across transport, adapter, and application layers.

With 200 + schema change `items→records`, typically **do not retry**; test `requestCount=1` and report `ContractViolation`. Merely having the Java decoder throw an exception does not prove a transient upstream outage.

### 19.1. Side-Effecting POSTs

A Payment POST timeout after the body has been sent has **unknown remote outcome**; tests must prove the adapter does not charge again with a new key, instead keeping the idempotency intent and reconciliation flow. Never share one retry policy between Inventory GETs and payment POSTs.

### 19.2. Cancellation Cleanup

- `WebClient` cancellation must release response buffers/connections per lifecycle.
- JDK `HttpResponse<InputStream>` must close the body on cancel/exception.
- `CompletableFuture` cancellation does not necessarily undo remote side effects.
- HTTP 429/503 retries must stop when the deadline expires; do not fall back to writing an empty result.
- Tests throwing exceptions must preserve the error category rather than turning into a fake HTTP 504.

## 20. JSON Limits, Parser Security, and Auth Isolation

Valid JSON can still carry millions of items, extreme nesting depth, giant strings, or absurdly long numeric literals. Test memory/CPU budgets, max response bytes, decoded bytes, JSON depth, per-page items, and overall deadlines.

### 20.1. Jackson `StreamReadConstraints`

With an appropriate Jackson version such as 2.17:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(
                StreamReadConstraints.builder()
                        .maxNestingDepth(100)
                        .maxStringLength(1_000_000)
                        .build())
        .build();

ObjectMapper boundedMapper = new ObjectMapper(factory);
```

Parser limits do not automatically bound network bytes, element counts, or total aggregation memory. The production mapper must be Spring-managed to preserve modules and naming strategies. Never enable arbitrary Jackson default typing just to avoid `LinkedHashMap`; use concrete type tokens or allowlisted polymorphic schemas.

### 20.2. Test Fixture Security

Never use real production PII/tokens in fixtures. Test `Authorization`/`Cookie` redaction and session scoping. If JSON contains a `nextLink`, validate trusted origin/redirect/HTTPS before calling it to prevent SSRF; valid JSON type does not guarantee a safe URL. A response carrying a tenant field mismatching the expected principal must be rejected even if its schema is valid.

## 21. Checking JSON Schema/OpenAPI: Schema Validation and DTO Tests Complement Each Other

Providers often describe APIs via **OpenAPI 3.x** or **JSON Schema**. A schema can specify:

- Whether root type is `object` or `array`.
- Which fields belong in `required`.
- Which fields allow `null`.
- Types/ranges of properties.
- Array `items` schema.
- `enum`, `format`, `minimum/maximum`, `pattern`, `additionalProperties`.
- Polymorphic shapes via `oneOf`/`anyOf`/`allOf`.
- HTTP status/media types per response.

### 21.1. Example Schema for a Success Page

Simplified **JSON Schema** example for the `data` payload (excluding the outer envelope):

```json
{
  "type": "object",
  "required": ["items", "hasMore"],
  "properties": {
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["id", "amount", "currency"],
        "properties": {
          "id": {"type": "string", "minLength": 1},
          "amount": {"type": "number", "minimum": 0},
          "currency": {"type": "string", "minLength": 1}
        },
        "additionalProperties": true
      }
    },
    "hasMore": {"type": "boolean"},
    "nextCursor": {"type": ["string", "null"]}
  },
  "additionalProperties": true
}
```

In JSON Schema 2020-12/OpenAPI 3.1, `type:["string","null"]` is the standard nullable notation; OpenAPI 3.0 uses different syntax/semantics (e.g., `nullable: true`). Do not mix up schema dialects/versions.

### 21.2. Why Are DTO/Unit Tests Still Needed?

A JSON Schema validator can verify `items[].amount` is a number, yet it cannot prove Jackson produced a `BigDecimal` instead of a `Double`, or that Spring `RestClient` preserved `OrderDto` instead of `LinkedHashMap`. Conversely, DTO deserialization may pass with `items` missing if no validator ran.

How to combine them:

```mermaid
flowchart LR
    F["Provider JSON fixture"] --> S["Schema validation"]
    F --> D["Jackson typed deserialization"]
    S --> V{"Schema valid?"}
    D --> R["Runtime type assertions"]
    V -->|"No"| X["Schema violation"]
    V -->|"Yes"| B["Business invariant validation"]
    R --> B
    B --> Y["Adapter domain mapping tests"]
```

In production, you do not necessarily have to validate every response through a full JSON Schema engine if overhead is too high; **CI contract tests** running schema validation beforehand plus typed DTOs and lightweight validators in the adapter can suffice. Decide based on risk, compliance, and data trust boundaries.

### 21.3. Compatibility Must Consider Both Producer and Consumer

If the provider adds an optional property, the new schema allows it, yet a strict client with `FAIL_ON_UNKNOWN_PROPERTIES` fails. If a tolerant client accepts it, the provider might still change value semantics unexpressed in the schema. Thus CI should include:

1. Provider JSON samples or verified fixtures.
2. Schema validation.
3. Consumer decoder tests with the production `ObjectMapper`.
4. Adapter HTTP tests.
5. Business validation and domain mapping.
6. Version/operation-specific negative cases.

### 21.4. Pact-Style Contract Testing When Appropriate

Consumer-driven contract tools like Pact help record expectations for method/path/query/header/status/body and verify the provider. However:

- Consumer contracts do not automatically guarantee all business rules (idempotency, pagination snapshots).
- Never turn a provider contract into a "fantasy fixture invented by the consumer"; provider verification is essential.
- When multiple consumers run different versions, breaking changes must account for the version support matrix.
- Avoid storing real secrets in test recordings.

## 22. Data-Driven and Parameterized JUnit Tests

A common mistake is copying dozens of identical methods that only vary the JSON string. For multi-variant validation, JUnit 5 `@ParameterizedTest`/`@MethodSource` or fixture tables keep coverage clear.

### 22.1. Example Sharing One Exception Class for Invalid Schemas

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class OrderNegativeContractTest {
    private static final ObjectMapper mapper =
            new ObjectMapper();

    private static final TypeReference<
            ApiEnvelope<PageData<OrderDto>>> TYPE =
            new TypeReference<>() {};

    static Stream<Arguments> invalidPages() {
        return Stream.of(
                Arguments.of(
                        "missing items",
                        """
                        {"code":"SUCCESS",
                         "data":{"hasMore":false}}
                        """),
                Arguments.of(
                        "items explicit null",
                        """
                        {"code":"SUCCESS",
                         "data":{"items":null,"hasMore":false}}
                        """),
                Arguments.of(
                        "hasMore missing",
                        """
                        {"code":"SUCCESS",
                         "data":{"items":[]}}
                        """),
                Arguments.of(
                        "next cursor missing",
                        """
                        {"code":"SUCCESS",
                         "data":{"items":[],"hasMore":true}}
                        """),
                Arguments.of(
                        "invalid id",
                        """
                        {"code":"SUCCESS",
                         "data":{
                           "items":[
                             {"id":"","amount":10,
                              "currency":"VND"}
                           ],
                           "hasMore":false}}
                        """)
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("invalidPages")
    void rejectsMissingOrInvalidData(
            String scenario, String json) throws Exception {

        ApiEnvelope<PageData<OrderDto>> parsed =
                mapper.readValue(json, TYPE);

        assertThrows(
                ContractViolation.class,
                () -> OrderContract.requireValidPage(parsed),
                scenario);
    }
}
```

For **wrong root types/malformed JSON**, which are deserialization failures, test `assertThrows(JsonProcessingException.class, ...)` separately; do not group them under `ContractViolation` since the validator is not reached.

### 22.2. Assertions Must Verify the Exact Failure Category

Instead of just:

```java
assertThrows(RuntimeException.class, () -> decode(json));
```

test:

```java
ContractViolation ex = assertThrows(
        ContractViolation.class,
        () -> OrderContract.requireValidPage(parsed));

assertEquals("MISSING_PAGE_ITEMS", ex.getMessage());
```

Choose stable, safe error codes instead of matching long raw Jackson exception messages that vary across versions and leak data values. Never couple tests to Jackson stack trace formatting.

### 22.3. Data-Driven Tests for the Right Shapes

A positive fixture set might cover:

- One item.
- Multiple items.
- Empty `List` with `hasMore=false`.
- Empty `List` with `hasMore=true`/valid `nextCursor`.
- Nested `List` preserving empty groups.
- `Map` with dynamic keys and typed values.
- Valid additive optional field.
- Compatible previous API version.

Test success and failure cases separately so catch-alls never mask bugs and CI shows the exact failing scenario.

## 23. Property-Based, Metamorphic, and Fuzz Tests

Manual fixtures catch known contracts. Property-based/fuzz testing discovers unexpected edge combinations.

### 23.1. Valuable Properties

- For every validated `OrderDto`: nonblank `id`, nonnegative `amount`, and non-empty `currency`.
- For every valid `PageData<OrderDto>`: `hasMore!=null`, and if `hasMore=true`, nonblank `nextCursor` per contract.
- No input produces a successful empty result if required `items` is missing/null.
- For wrong root shapes, decoding never produces a fake success.
- For JSON nested deeper than the cap, the parser fails gracefully.
- For business codes other than `SUCCESS`, the validator never outputs a successful `PageData`.
- Serializer→decoder roundtrips of valid data can help, **yet never replace independent provider fixtures**.

### 23.2. Metamorphic Tests

Metamorphic testing verifies invariants when transforming input by known rules:

- **Add optional field:** Tolerant client maps to an unchanged domain result.
- **Reorder JSON object properties:** Result remains unchanged.
- **Whitespace/newline variations:** Result remains unchanged.
- **Replace required item ID with blank:** Validation flips from pass to fail.
- **Remove required `hasMore`:** No longer passes; must fail.
- **Change `items` array to object:** Never coerces into a valid list.
- **Add unknown enum value:** Handled per explicit unknown policy.
- **Switch tenant identity in response:** Authorization check fails.
- **Duplicate list item:** Data is preserved or deduplicated solely per domain policy, not arbitrarily.

### 23.3. Parser Fuzzing Requires a Resource Budget

Random JSON generation can create huge inputs. Cap max depth/bytes/item counts and iteration counts; never run unbounded fuzzing in CI slowing down pipelines. Fuzz tests find decoder crashes or silent acceptances without explaining business semantics; save the smallest failing fixture as a regression test.

### 23.4. Mutation Testing Can Expose Weak Assertions

Consider a mutation that deletes `if (page.hasMore()==null) throw...`. If all tests still pass, the suite is not guarding the contract. Try flipping `hasMore` logic, removing item amount validation, or altering the `success` check; strong tests must fail. You do not need to run a mutation tool while writing documentation; it is a team technique for evaluating test strength.

## 24. Golden Fixtures: Avoid Testing Yourself with Self-Generated Data

An anti-pattern:

```java
String json = mapper.writeValueAsString(
        new ApiEnvelope<>(
            "SUCCESS", "OK",
            new PageData<>(
                List.of(new OrderDto(
                    "O-1", new BigDecimal("10"),
                    "VND")),
                false, null),
            "req-1"));

ApiEnvelope<PageData<OrderDto>> parsed =
        mapper.readValue(json, TYPE);
```

This test passes even when serializer and decoder share the same wrong mapping strategy relative to the real upstream. It tests model roundtrips, **not contract compatibility**.

### 24.1. Organizing Fixtures Meaningfully

```text
src/test/resources/contracts/orders/
  v1/success-one.json
  v1/success-empty.json
  v1/empty-nonterminal.json
  v1/business-error.json
  v1/missing-items.json
  v1/null-items.json
  v1/wrong-root.json
  v2/additive-watermark.json
  v2/breaking-records.json
```

This is merely an illustrative project layout, not a request to create files in the active workspace. Attach source/reference (provider docs/OpenAPI version), last-verified date, and expected policy. Fixtures must use synthetic data, never production PII/tokens.

### 24.2. Reading Fixtures in UTF-8

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String json = Files.readString(
        Path.of("src/test/resources/contracts/orders/v1/success-one.json"),
        StandardCharsets.UTF_8);
```

This approach depends on the working directory where tests run; for greater resilience, use `getResourceAsStream`/classpath resources. With a text resource on the classpath:

```java
try (InputStream in = getClass().getResourceAsStream(
        "/contracts/orders/v1/success-one.json")) {
    assertNotNull(in, "Fixture missing");
    String json = new String(
            in.readAllBytes(), StandardCharsets.UTF_8);
}
```

Requires `java.io.InputStream` and JUnit assertion imports. Tests must fail if a fixture is missing, never generate JSON from a DTO as a fallback.

### 24.3. Deliberate Snapshot Approval

When using snapshots/golden files, approve changes only after confirming both provider and consumer schemas. An automatic "update snapshots" in CI can silently accept a breaking API change without review.

### 24.4. When Fixtures Reflect Different Versions

Each version has a contract scope. Do not expect a v1 client to read v3 when the support matrix makes no such promise. Expected-fail tests for unsupported versions can be more important than trying to turn every JSON into `Map<String,Object>` and leaving the domain to cope.

## 25. Provider-Driven Contracts and Compatibility Over Time

Schema change risk does not rest solely on the HTTP client author.

### 25.1. Two Sides of Verification

- **Consumer tests:** Client reads valid/invalid fixtures, maps domain objects, and reacts to errors.
- **Provider verification:** Upstream service actually emits the promised shapes/statuses/nullable fields.
- **Integration sandbox tests:** API gateway, auth proxy, TLS, headers, and actual serialization align.
- **Version matrix:** Is Consumer X still calling a deployed provider version?

### 25.2. Verifying Behavior Beyond JSON Shape

An API changing `hasMore` behavior can lose records even while the JSON schema stays identical. Test the pagination sequence:

```text
page 1: items=[O-1], hasMore=true, next=A
page 2: items=[],    hasMore=true, next=B
page 3: items=[O-2], hasMore=false
```

Expected: O-1 + O-2, without stopping on empty page 2; 3 HTTP pages total. Include `maxPages`, `maxItems`, cursor-cycle, and deadline guards. When the API changes 404/410 semantics or cursor expiry, test the state machine/stop reasons separately.

### 25.3. Provider Adds an Unknown Field While Client Is Strict

A provider may view a new field as additive-compatible, while an old strict client fails. Do not blame one side: agree on the tolerance policy, update tests and rollout order; if the app requires strictness, the provider must offer a versioned endpoint or negotiated API version.

### 25.4. Controlled Rollouts

- Canary provider changes against published contract fixtures.
- Pre-merge CI verifies consumer/provider.
- Staging smoke tests with synthetic identities.
- Monitor decode/contract failure counts by downstream/version.
- Maintain rollback/reconciliation plans if a schema change causes partial sync data loss.
- Never leak bodies/credentials when logging new errors.

## 26. Test Automation: Separating Fast/Slow Runs and Clear Reporting

An illustrative pipeline:

```mermaid
flowchart TD
    A["Pull Request"] --> B["Compile + static checks"]
    B --> C["Jackson fixture unit tests"]
    C --> D["Parameterized negative tests"]
    D --> E["RestClient/WebClient adapter tests"]
    E --> F["HTTP mock network tests"]
    F --> G["Schema + compatibility matrix"]
    G --> H["Security/size/timeout scenarios"]
    H --> I{"Contract pass?"}
    I -->|"No"| X["Block merge, publish diagnostics"]
    I -->|"Yes"| J["Staging/provider sandbox checks"]
    J --> K["Release/canary + monitor"]
```

### 26.1. Fast Feedback

In the PR pipeline, prioritize:

- Basic Jackson tests and fixtures under a few KB.
- Required/nullable field negatives.
- Generic runtime-type assertions.
- Strict/tolerant schema compatibility.
- Status/error mapping tests.
- Deterministic mock HTTP integration tests without waiting on the public Internet.

Heavy timeout/TLS/proxy/streaming faults can run in a separate suite if slow, yet must not be dropped from release gates for critical operations.

### 26.2. Failures Need Actionable Reports

A CI failure should record:

```text
contract=partner-orders-v2
scenario=missing-items
expected=ContractViolation(MISSING_PAGE_ITEMS)
actual=success(PageData(items=null))
client=OrderRestAdapter
schema_version=v2
fixture=contracts/orders/v2/missing-items.json
```

Never print whole response bodies containing PII. Log JSONPath/field name, status, safe schema version, fixture ID, and exception category; avoid raw user IDs/tokens/cursors.

### 26.3. Do Not Dismiss Network Failures as "Just Flaky"

A local HTTP server test failing on timeout is sometimes a timing or resource cleanup bug. Use ephemeral ports, bounded timeouts, deterministic latches/barriers, and proper shutdown. Never add an arbitrary `Thread.sleep(200)` just to make it pass. Distinguish infrastructure flakiness from decoder regressions by inspecting request counts, server logs, and actual response bytes.

### 26.4. No Internet Calls in Unit Tests

JSON codec/adapter mock tests should run offline. Sandbox/provider verification may require networking or credentials, so keep them separate and use synthetic identities. Never store secrets in repositories or CI logs.

## 27. Regression Matrix for JSON and Generic Types

The table below can guide reviews or test plans. **Each case has an oracle**: pass with a valid DTO/runtime type, or fail with a classified error. Never check just `status==200`.

| ID | Scenario | Fixture/HTTP behavior | Expected |
|---|---|---|---|
| J01 | Valid root array | `[OrderDto]` for List endpoint | `List<OrderDto>` |
| J02 | Valid root object envelope | `{code,data:{...}}` | `ApiEnvelope<PageData<OrderDto>>` |
| J03 | Wrong root | Array when envelope expected | Decode failure |
| J04 | Null root | JSON `null` or missing body | Contract failure if required |
| J05 | Real list item | One `OrderDto` object | `instanceof OrderDto` |
| J06 | Raw class | Decode via `ApiEnvelope.class` | Test detects `LinkedHashMap` |
| J07 | Nested List | `data:[[order],[]]` | Group count/empty group preserved |
| J08 | Nested wrong depth | `data:[order]` when `List<List>` expected | Type failure |
| J09 | Map of lists | `data:{"north":[order]}` | Values typed `List<OrderDto>` |
| J10 | Wrong map values | `data:{"north":{}}` | Type failure |
| M01 | `items` missing | No `items` field | `ContractViolation` |
| M02 | `items` null | `items:null` | `ContractViolation` |
| M03 | `items` empty | `items:[]` | Success-empty if valid |
| M04 | `items` object | `items:{}` | Mapping/contract failure |
| M05 | `items` string | `items:""` | Decode/type failure |
| M06 | Null item | `items:[null]` | Element validation failure |
| M07 | ID missing/blank | `id:null` / `id:""` | Domain field violation |
| M08 | `amount` missing | `amount:null` | Required field violation |
| M09 | `amount` negative | `amount:-1` | Violation if contract forbids |
| M10 | `amount` string | `amount:"100"` | Per strict/coercion policy |
| M11 | `amount` overflow | Huge number | Reject or wide numeric type |
| M12 | `hasMore` missing | No boolean | Must not be treated as EOF |
| M13 | `hasMore` null | `hasMore:null` | `ContractViolation` |
| M14 | `nextCursor` missing when `hasMore=true` | `nextCursor:null` | `ContractViolation` |
| M15 | Empty nonterminal page | `items=[]`, `hasMore=true`, `next=A` | Continue per API contract |
| M16 | `data` missing/null | SUCCESS + missing/null | `ContractViolation` |
| M17 | Business error | HTTP 200, `code=SESSION_EXPIRED` | Business/auth failure |
| M18 | null vs. missing | `JsonNode.get` check | Both states distinguished |
| S01 | Add optional field | Extra `watermark` | Tolerant pass/strict fail per policy |
| S02 | Required rename | `items→records` | Fail or intentional v2 adapter |
| S03 | Root shape change | object→array | Fail |
| S04 | New enum value | `BACKORDERED` | Unknown enum policy |
| S05 | Naming style | `has_more` vs. `hasMore` | `@JsonAlias`/naming policy |
| S06 | Timezone change | UTC offset→local | Time semantics test |
| S07 | Currency unit change | major→minor unit | Business mapping regression |
| S08 | New envelope layer | `data.result.items` | Fail/explicit version mapping |
| S09 | Unknown field in old DTO | New optional property | Compatibility policy |
| S10 | Unsupported version | v3 schema for v1 client | Fail with safe error/version |
| H01 | HTTP 200 JSON | `Content-Type: application/json` | Decode |
| H02 | HTTP 200 HTML | `text/html` login page | Media type/contract failure |
| H03 | HTTP 204 | No Content | Endpoint contract behavior |
| H04 | HTTP 400/422 | Different error DTO | Typed HTTP/client error |
| H05 | HTTP 429 | `Retry-After` | Throttling, bounded retry |
| H06 | HTTP 503 | Gateway HTML/error | Do not decode success envelope |
| H07 | DNS/TLS/connect error | No status | Transport failure |
| H08 | Truncated body | Connection reset mid-JSON | Decode/transport failure |
| H09 | Slow body | Exceeds deadline | Timeout/cancellation, not empty |
| H10 | 503 then 200 | Two HTTP responses | Exactly 2 attempts, 1 final success |
| H11 | Schema change then retry | 200 + required rename | Fail without retry storm |
| H12 | POST timeout | Remote action potentially committed | Unknown outcome/reconcile |
| H13 | Wrong `Content-Length` | Actual body exceeds limit | Bound actual bytes |
| H14 | Huge JSON body | > response cap | `BODY_TOO_LARGE`, no OOM |
| H15 | Deep JSON | > max parser depth | Parser limit failure |
| H16 | External next link | Host outside allowlist | SSRF protection, zero requests |
| H17 | Cross-tenant response | Valid JSON type, wrong owner | Authorization violation |
| H18 | Cancellation | Reading/streaming body | Proper cleanup/cancel |
| H19 | Stale Cookie/User token | Concurrent Alice/Bob | No identity leak |
| H20 | No Internet | Unit/adapter mock | Deterministic offline tests |

### 27.1. Minimum Non-Negotiable Regression Suite

For a new endpoint, include at minimum: **valid item fixture, valid empty fixture, missing required field, explicit null, wrong JSON shape, raw generic type detection, additive field, breaking rename, HTTP 200 business error, HTTP 503, and transport failure**.

For streaming/pagination endpoints, add **empty nonterminal, cursor cycle, maxPages, body size limit, cancellation**. For side-effecting POSTs, add timeout after request body and idempotency/reconciliation.

### 27.2. Positive and Negative Tests Must Target the Same Data Contract

If the positive fixture is on API v2, the negative fixture must belong to schema v2 or explicitly state backward/forward compatibility testing. Do not pair v1 success JSON with a v3 error body and treat failure as proof of client error.

## 28. Synthesis Scenario: Orders API Changing from v1 to v2

A Java 21/Spring Boot 3.3 application uses `OrderRestAdapter` to sync Orders. Upstream releases v2 overnight.

### 28.1. V1 — Supported Contract

```json
{
  "code":"SUCCESS",
  "data":{
    "items":[
      {"id":"O-100","amount":100.25,"currency":"VND"}
    ],
    "hasMore":true,
    "nextCursor":"c-2"
  }
}
```

Expected:

- HTTP status 200 and JSON `Content-Type`.
- `ApiEnvelope<PageData<OrderDto>>`.
- `OrderDto` runtime elements, `BigDecimal` amount `100.25`.
- `hasMore=true` and `nextCursor="c-2"`.
- Adapter/paginator calls next page with same identity/filter/snapshot.
- Does not conclude scan complete just because the first page had data.

### 28.2. V2a — Adding Optional Watermark

```json
{
  "code":"SUCCESS",
  "apiVersion":"v2",
  "data":{
    "items":[
      {"id":"O-100","amount":100.25,"currency":"VND"}
    ],
    "hasMore":true,
    "nextCursor":"c-2",
    "watermark":"2026-12-11T12:00:00Z"
  }
}
```

If the client is designed to tolerate unknown optional fields, it still decodes the existing data accurately. However, tests must affirm that `items` and `hasMore` remain mandatory; `@JsonIgnoreProperties(ignoreUnknown=true)` must never allow missing required fields to become "valid."

If the organization uses strict schemas to detect any new fields, the expected outcome may be failure requiring version coordination. **Compatibility policies must be explicit in test names**, never altered just to turn CI green.

### 28.3. V2b — Renaming `items` to `records`

```json
{
  "code":"SUCCESS",
  "apiVersion":"v2",
  "data":{
    "records":[
      {"id":"O-100","amount":100.25,"currency":"VND"}
    ],
    "hasMore":true,
    "nextCursor":"c-2"
  }
}
```

Risk:

1. Tolerant Jackson ignores `records`.
2. Java `PageData.items` becomes `null`.
3. Faulty code calls `Optional.ofNullable(items).orElse(List.of())`.
4. Business logic thinks the Orders page is empty and stops.
5. Data is lost while HTTP remains 200.

**Proper test:** Expect `ContractViolation(MISSING_PAGE_ITEMS)`, do not return `List.of()`, do not checkpoint the next cursor; if v2 is approved, create a typed adapter/alias (only with semantic equivalence guaranteed) or versioned DTO, then add positive/negative fixtures for both v1 and v2.

### 28.4. V2c — Changing the Type of `amount`

```json
{
  "code":"SUCCESS",
  "data":{
    "items":[
      {
        "id":"O-100",
        "amount":{"value":"100.25","unit":"VND"},
        "currency":"VND"
      }
    ],
    "hasMore":false
  }
}
```

Field `amount` changed from a JSON number to an object. You cannot keep `BigDecimal amount` and expect automatic coercion to work. You need a new contract version/DTO, tests mapping to the domain money type, and error tests for mismatched currency or unit. V2c is shape-breaking and cannot be solved with unknown-field tolerance.

### 28.5. V2d — Changing Pagination Semantics Without Changing JSON Schema

```text
page 1: items=[O-100], hasMore=true, next=A
page 2: items=[],      hasMore=true, next=B
page 3: items=[O-101], hasMore=false, next=null
```

A loop breaking on `items.isEmpty()` drops O-101. **Test more than single-page decoding**: run the full paginator against a fake HTTP sequence and verify:

- Total pages fetched = 3.
- Final items include O-100 and O-101.
- Empty page 2 does not trigger EOF.
- Page 4 is never requested.
- No duplicate checkpoints on retries.
- If `maxPages` is hit before EOF, the operation is incomplete, not successful.

### 28.6. V2e — HTTP 200 with Authentication Business Error

```json
{
  "code":"SESSION_EXPIRED",
  "message":"Token expired",
  "data":null
}
```

Test expects a typed auth/business failure; never create an empty `PageData` and checkpoint. If token refresh is allowed by contract, preserve the same verified principal/tenant and bound attempts. Never switch to another user's or admin service credential to "succeed."

### 28.7. Decision Flowchart

```mermaid
flowchart TD
    A["HTTP exchange"] --> B{"HTTP status/media type valid?"}
    B -->|"No"| X["HTTP/transport/media-type error"]
    B -->|"Yes"| C{"JSON syntax and root shape right?"}
    C -->|"No"| D["Decode failure"]
    C -->|"Yes"| E{"Schema/version compatible?"}
    E -->|"No"| F["Contract/version failure"]
    E -->|"Yes"| G{"Required fields + invariants valid?"}
    G -->|"No"| H["ContractViolation"]
    G -->|"Yes"| I{"Business code SUCCESS?"}
    I -->|"No"| J["Business failure"]
    I -->|"Yes"| K["Check ownership/scope"]
    K --> L["Map domain result; process/commit"]
```

A reliable HTTP client must enforce all of these gates; an `assertEquals(200, status)` test checks only the first gate.

## 29. How to Diagnose Regressions When JSON Tests Start Failing

When CI receives a new fixture or after upgrading Jackson/Spring, follow this order:

1. **Confirm endpoint/API version** of the fixture, HTTP method, `Content-Type`, and status.
2. **Confirm root shape** (object vs. array); count `data/items/list/map` nesting levels.
3. **Check generic type information at the decoder boundary**: do `TypeReference`/`JavaType`/`ParameterizedTypeReference` carry the right `T`?
4. **Inspect actual runtime element type**: `OrderDto` or `LinkedHashMap`?
5. **Check missing vs. null** with `JsonNode` or a schema validator.
6. **Check unknown field policy** on the **production-configured `ObjectMapper`**.
7. **Check Jackson modules/naming strategies**, especially Java time, snake_case, enums, and strict coercion.
8. **Check schema version**: additive field or required rename/type change?
9. **Check value semantics**: amount unit, currency, timezone, owner, status meaning.
10. **Check body bytes and `Content-Type`**: HTML login page, proxy error, or truncated JSON?
11. **Check HTTP status path**: was an exception thrown before JSON parsing?
12. **Check retry policy**: is a schema mismatch being retried endlessly?
13. **Check fallbacks**: is code swallowing exceptions into `List.of()`/`null`?
14. **Check resource limits**: body over size cap, JSON depth, codec `maxInMemorySize`?
15. **Check actual request count** from mock server and security redaction.
16. **Diff before/after fixtures** with version review; never auto-update goldens.
17. **Add a new negative regression fixture** for the schema bug just uncovered.
18. **Modify the production adapter only after understanding the contract**, never tweak global mapper settings to mask a single upstream.

### 29.1. Symptoms and Common Causes

| Symptom | Common cause |
|---|---|
| `LinkedHashMap cannot be cast` | Raw class, lost nested generic type |
| `items=null` even though JSON visibly has data | Wrong field name/nesting/case/DTO |
| `NullPointerException` in business logic | Missing validation after decode |
| HTTP 200 yet Spring codec fails | Wrong `Content-Type` or root type |
| Success-empty after 503 | Faulty catch-all fallback |
| Unit tests pass, `RestClient` fails | Differing mapper/codec configurations |
| Roundtrip test passes, provider response fails | Self-generated fixtures fail to reflect wire contract |
| Additive field causes failure | Strict unknown-field policy |
| Amount 100 turns into 1.00 | Currency unit/mapping semantics change |
| Date parse fails after upgrade | Java Time Module/format/timezone |
| p99 spikes after schema change | Decoder retries, fallbacks, body bloat, or pool waits |
| OOM on a single oversized page | Uncapped buffer/body/object graph |
| Tokens/PII in logs | Raw body/header logging |
| Paginated sync drops items after empty page | Faulty stop predicate ignoring `next` metadata |

## 30. Pre-Release Checklist for Testing JSON/Generics/Schemas

- [ ] Root JSON object/array verified for each endpoint.
- [ ] All nested structures mapped out: envelope, page, `List`, `Map`.
- [ ] Tests for `ApiEnvelope<PageData<OrderDto>>` use concrete type tokens.
- [ ] Tests verify actual runtime elements are `OrderDto`, not `LinkedHashMap`.
- [ ] Nested `List` tests preserve group counts and empty groups.
- [ ] `Map` values are typed and dynamic keys are controlled.
- [ ] Valid empty data lists are tested when allowed by contract.
- [ ] Explicit `null` is distinguished from missing fields via `JsonNode`/schema.
- [ ] Missing required fields fail instead of defaulting silently.
- [ ] Empty objects/strings fail when the API expects an array.
- [ ] Lists containing `null` and duplicate elements are tested per domain contract.
- [ ] Missing `Boolean` metadata is never treated as `false`/EOF.
- [ ] Cross-field invariants for `hasMore`/`nextCursor` are tested.
- [ ] Item ID/amount/currency/owner validation is tested.
- [ ] `BigDecimal` precision/range and numeric type coercion are tested.
- [ ] Timezones/ISO dates/Jackson Java Time Module are tested.
- [ ] Unknown enum values are tested per chosen policy.
- [ ] Unknown field strict/tolerant modes are tested on the production mapper.
- [ ] Naming strategies/`@JsonProperty`/`@JsonAlias` versions are tested.
- [ ] Additive schema fields and breaking renames/type changes are tested.
- [ ] Unsupported API versions are rejected or explicitly mapped.
- [ ] Golden JSON fixtures are independent, sourced, and versioned.
- [ ] Not relying solely on encode→decode roundtrips through the same `ObjectMapper`.
- [ ] `RestClient.body(ParameterizedTypeReference)` tested via mock.
- [ ] Reactive `WebClient` tested with `StepVerifier`/subscription.
- [ ] JDK `HttpClient` checks status before Jackson decode.
- [ ] 200 SUCCESS, 200 business error, and 4xx/5xx error DTOs are tested.
- [ ] 204/no body and 200 zero-byte body are tested.
- [ ] Wrong `Content-Type` and HTML login/gateway pages are tested.
- [ ] Truncated JSON bodies/network resets are tested.
- [ ] Timeouts/cancellations with cleanup are tested.
- [ ] 503→200 retry tested for exact attempt count.
- [ ] Schema mismatches do not trigger infinite retries.
- [ ] Side-effecting POSTs tested with idempotency/unknown outcome.
- [ ] Pre-buffer body byte caps and Jackson depth/string constraints are tested.
- [ ] No arbitrary polymorphic class loading allowed.
- [ ] SSRF/redirect/`nextLink` origins and auth token scopes are tested.
- [ ] Concurrent tenants/cookies tested for zero cross-leakage.
- [ ] Error logs/traces tested to contain zero PII/tokens.
- [ ] Empty nonterminal pagination and `maxPages`/cycle guards are tested.
- [ ] CI includes fast unit tests, adapter mocks, and provider contract gates.
- [ ] Regression fixtures are added whenever production bugs are found.
- [ ] Expert QA and provider verification remain separate steps after writing docs.

## 31. Common Anti-Patterns

| Anti-pattern | Risk | Replace with |
|---|---|---|
| Assert only HTTP 200 | Misses schema/business errors | Validate DTO + contract |
| Use `ApiEnvelope.class` | `LinkedHashMap`, late cast errors | `TypeReference`/`ParameterizedTypeReference` |
| Use `List.class` | Untyped items | `TypeReference<List<OrderDto>>` |
| Unchecked cast to suppress warnings | Does not restore runtime type | Decode with right type from the start |
| Test generics only with empty lists | Fails to detect `Map` elements | Fixture with ≥ 1 item |
| Roundtrip test with same mapper | Hides differing provider schema | Independent golden fixtures |
| Auto-convert `null` to `List.of` | Masks missing contract data | Explicit validation |
| Primitive `boolean` for required `hasMore` | Missing turns into `false` | `Boolean` + validation |
| Treat `items=[]` as EOF across all APIs | Skips valid later pages | Follow `next` metadata |
| Skip testing empty groups | Loses nested data semantics | Assert group count/emptiness |
| `Map<String,Object>` everywhere | Cast errors in domain | Typed DTOs, bounded dynamic regions |
| Ignore unknown fields without validating required | Breaking rename becomes silent null | Strict required validation |
| Reject every optional field without policy | Breaks additive compatibility | Explicit strict/tolerant choice |
| Enable broad Jackson default typing | Expands deserialization attack surface | Concrete types/allowlist |
| Coerce string money to number arbitrarily | Precision/contract mismatch | Assert exact JSON number type |
| Use `double` for money | Floating-point precision errors | `BigDecimal` per contract |
| Test only old enum values | New enum triggers NPE/null | Explicit unknown policy |
| Omit Java Time Module registration when needed | Date parsing differs from production | Test production-managed mapper |
| Return empty fallback after 503 | Silent data loss | Typed HTTP/transport errors |
| Retry schema mismatches | Retry storm | Fail contract, report regression |
| Retry POST with a new key | Double side effects | Idempotency + reconciliation |
| Buffer unbounded responses | OOM | Bounded body bytes/parser |
| Test with production PII | Data leak in repo/CI | Synthetic fixtures |
| Share cookie store across users | Cross-tenant leakage | Scoped session state |
| Call arbitrary `nextLink` | SSRF/credential leak | Origin allowlist |
| Every test needs live Internet | Flaky/slow CI | Local mock + separate provider verification |
| Mute failures by updating snapshots | Legalizes breaking changes | Manual contract review |

## 32. Self-Check Questions

1. Why does HTTP 200 not guarantee JSON data complies with the contract?
2. How do the four verification levels — HTTP/JSON/type/business — differ?
3. What bugs does a test asserting only `assertNotNull(response)` miss?
4. What JSON root shape does `ApiEnvelope<PageData<OrderDto>>` require?
5. Why can `ApiEnvelope.class` produce a `LinkedHashMap`?
6. Why cannot an unchecked cast repair erased runtime generic types?
7. Why must generic tests include at least one item?
8. How does `List<ApiEnvelope<T>>` differ from `ApiEnvelope<List<T>>`?
9. At which `List` level does `PageData<OrderDto>` differ from `PageData<List<OrderDto>>`?
10. Given `data:[[],[order]]`, how many groups exist?
11. What information is lost by flattening nested lists too early?
12. How do `JsonNode.get` and `JsonNode.path` differ on missing fields?
13. Are `data:null` and missing `data` identical?
14. How does `items:[]` differ from `items:null`?
15. How does HTTP 204 differ from HTTP 200 with an empty body?
16. Why is `Boolean hasMore` usually preferable to `boolean` for required metadata?
17. What happens if `hasMore=true` yet `nextCursor` is null?
18. Which test catches an `items→records` rename?
19. What is an additive schema change?
20. When can unknown fields be safely ignored?
21. What must be tested for strict `FAIL_ON_UNKNOWN_PROPERTIES` vs. tolerant policy?
22. Why should `@JsonAlias` only be used when semantics match?
23. Can a JSON Schema validator verify that runtime elements are `OrderDto`?
24. Where are Jackson `TypeReference` and `JavaType` used differently?
25. Why can `TypeReference<ApiEnvelope<T>>` inside a generic helper fail?
26. Which `RestClient`/`WebClient` APIs accept Spring `ParameterizedTypeReference`?
27. Why does `MockRestServiceServer` not prove a TLS handshake?
28. Why must a `WebClient` `Mono` test subscribe?
29. Does `bodyToFlux(OrderDto.class)` automatically extract `data.items` from an envelope?
30. What should be tested when `WebClient` receives 204/no body?
31. Does JDK `HttpClient` automatically parse JSON into generic DTOs?
32. Why does checking `Content-Type` matter with HTML login pages?
33. Should HTTP 422 parse the success envelope?
34. Should missing-field schema errors be retried like HTTP 503?
35. Why must you never catch all errors and return `List.of()`?
36. What remote outcomes are possible after a Payment POST timeout once the body was sent?
37. Why can checking byte caps after `ofString` be too late?
38. Does parser `maxNestingDepth` replace a total items cap?
39. Why must arbitrary Jackson default typing never be enabled for remote JSON?
40. What does testing a raw `nextLink` pointing outside the allowlist protect against?
41. How do independent golden fixtures differ from roundtrip fixtures?
42. How do provider contract verification and consumer tests complement each other?
43. Which consumer/provider combinations belong in a version matrix?
44. What classes of inputs can property-based tests uncover?
45. Why must CI never auto-approve new golden fixtures when a breaking schema change occurs?
46. When testing a local HTTP server, why use ephemeral ports and proper shutdown?
47. How do you distinguish a false empty result from a valid empty payload?
48. What must be checked so the app does not lose data on an empty nonterminal page?
49. Why can schema-valid data still violate tenant authorization?
50. For a new upstream, what minimum positive/negative fixtures must exist?

## 33. Documentation and API References

The following resources support implementing tests for **Java 21, Jackson 2.x, JUnit 5, Spring Framework 6.1, and Spring Boot 3.3**. They describe the libraries; **the actual provider contract dictates** required fields, nullability, naming, versions, and business semantics.

- **Jackson TypeReference:** [Jackson core TypeReference](https://www.javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/2.17.2/com/fasterxml/jackson/core/type/TypeReference.html) — carries generic type tokens, avoiding raw `Class`.
- **Jackson ObjectMapper/JavaType:** [Jackson databind ObjectMapper](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/2.17.2/com/fasterxml/jackson/databind/ObjectMapper.html), [JavaType](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/2.17.2/com/fasterxml/jackson/databind/JavaType.html) — `readValue` overloads and `TypeFactory`.
- **Jackson constraints:** [StreamReadConstraints](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/2.17.2/com/fasterxml/jackson/core/StreamReadConstraints.html) — `maxNestingDepth` and parser resource limits.
- **Spring Framework 6.1 RestClient:** [RestClient.ResponseSpec](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.ResponseSpec.html), [REST clients reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — generic `body`/`toEntity` overloads, status handling, converter behavior.
- **Spring Framework 6.1 WebClient:** [WebClient.ResponseSpec](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/WebClient.ResponseSpec.html), [Client body reference](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-body.html) — `Mono`/`Flux` decoding, generic type references.
- **Spring Core:** [ParameterizedTypeReference](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/core/ParameterizedTypeReference.html) — Spring generic type token, distinct from Jackson `TypeReference`.
- **Spring Test:** [MockRestServiceServer](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — `RestClient`/`RestTemplate` mock request/response.
- **JUnit 5:** [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — `assertThrows`, `assertInstanceOf`, `@ParameterizedTest`, `@MethodSource`.
- **Project Reactor:** [StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html) — testing reactive emissions/errors/cancellation/virtual time.
- **Java SE 21:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html), [InputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/InputStream.html) — HTTP client and response streaming.
- **Spring Boot 3.3:** [Reference](https://docs.spring.io/spring-boot/3.3/reference/index.html) — Jackson auto-configuration, HTTP clients, test dependencies, and profiles.
- **JSON Schema 2020-12:** [Specification](https://json-schema.org/specification) — `required`, `type`, `items`, `additionalProperties`, composition.
- **OpenAPI Specification 3.1:** [OAS 3.1](https://spec.openapis.org/oas/v3.1.0.html) — response schemas and media types per HTTP status.
- **HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) — HTTP status, `Content-Type`, method semantics, `Retry-After`.
- **Problem Details:** [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) — error response format, applied only when the API uses this contract.

**Limitations:** Code blocks are teaching examples; some rely on helper/exception/fixture classes that must exist in your project with matching test dependencies. Gradle/JUnit was not executed, no external repositories were accessed, and STEP 6 Content QA was not run in this Markdown authoring pass. Before copying production code, verify Jackson version/module registration, `RestClient`/`WebClient` request factories, TLS/proxy/auth, API schemas, and your actual test runner.

**Takeaway:** **HTTP client testing does not stop at HTTP 200 and successful JSON parsing.** Use independent fixtures from the provider contract, preserve full `ApiEnvelope<PageData<OrderDto>>` via Jackson `TypeReference`/`JavaType` or Spring `ParameterizedTypeReference`, assert actual runtime items are `OrderDto`, and validate field presence, nullability, emptiness, cross-field invariants, and business status. Keep cases for **missing vs. explicit null vs. empty list**, nested lists, additive schema fields, breaking renames/type changes, HTTP error shapes, timeouts, and malformed bodies. Test both the decoder unit and the HTTP adapter with mock servers and JUnit, locking compatibility expectations in CI; when upstream alters a schema, raise an explicit error or apply version-aware mapping instead of returning a fake empty list. That way, the HTTP client both reads the exact types and catches contract changes before data is lost or mishandled.
