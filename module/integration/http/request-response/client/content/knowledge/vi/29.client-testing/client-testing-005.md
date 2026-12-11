# Kiểm tra JSON, generic type, dữ liệu thiếu và schema thay đổi

Một HTTP client của OrderService gọi đối tác qua HTTPS và nhận:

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

Test hiện tại chỉ khẳng định HTTP status là `200 OK`, hoặc tự tạo `OrderDto` rồi dùng cùng `ObjectMapper` để serialize và deserialize. Sau một lần nâng API, đối tác đổi `items` thành `records`. Client nhận HTTP 200, Jackson vẫn tạo `PageData` nhưng `items=null`; code ứng dụng có thể trả “không có đơn hàng” hoặc văng `NullPointerException`. Ở một endpoint khác, developer dùng `ApiEnvelope.class`, khiến phần tử thực tế là `LinkedHashMap` thay vì `OrderDto`. Cả hai lỗi đều có thể lọt qua những bài kiểm thử chỉ đo HTTP status hoặc số lượng response.

Bài thuộc chương **Kiểm thử client**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, trong phạm vi xây dựng HTTP client đáng tin từ URI, header, HTTP method và phản hồi đến xác thực, timeout, retry, connection pooling, observability và kiểm thử bất thường mạng. Bài dùng **Java 21**, **Jackson 2.x**, **JUnit 5**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **RestClient** và **WebClient**. Trọng tâm duy nhất là **kiểm thử JSON, thông tin generic type, dữ liệu thiếu và schema thay đổi**, từ unit test của decoder tới HTTP contract test và CI.

**Kết quả mong đợi:** Tự thiết kế test chứng minh một response không chỉ hợp lệ về cú pháp JSON mà còn đúng **root shape, generic arguments, field presence, nullability, value constraints, schema version và business semantics**. Khi upstream trả sai contract, HTTP client báo lỗi có phân loại rõ; không âm thầm thay lỗi bằng `null`, `List.of()` hoặc một DTO mang giá trị mặc định.

## 1. Bốn câu hỏi phải kiểm tra sau HTTP 200

Một response HTTP 200 chỉ khẳng định trao đổi HTTP đã nhận status đó. Nó không tự chứng minh:

1. **JSON hợp lệ về cú pháp?** Không bị cắt giữa chừng, Content-Type/encoding đúng, không phải HTML login page.
2. **JSON đúng cấu trúc và Java type?** Root là object/array tương ứng, `data.items` là array các `OrderDto` chứ không phải `Map` hay list lồng sai cấp.
3. **Dữ liệu đủ và hợp lệ?** Các trường bắt buộc hiện diện, phân biệt `null` và missing, `amount` hợp phạm vi, pagination metadata nhất quán.
4. **Đúng contract phiên bản và nghiệp vụ?** `code=SUCCESS`, owner/tenant phù hợp, field naming và API version được hỗ trợ.

### 1.1. Một test đúng phải xác định oracle

**Test oracle** là điều kiện để biết kết quả đúng/sai. Một assert đơn giản `assertNotNull(response)` chưa phải oracle đủ mạnh.

| Cấp kiểm tra | Assertion có ích | Lỗ hổng nếu chỉ kiểm một mình |
|---|---|---|
| HTTP protocol | status, Content-Type, URI/headers/method | Không biết payload có đúng không |
| JSON syntax | Jackson parse không ném exception | JSON object sai shape vẫn parse được |
| Runtime generic type | `items.get(0) instanceof OrderDto` | DTO có thể thiếu id/amount |
| Structural contract | Field required/type/nullability | Business code có thể FAILED |
| Business invariant | SUCCESS + data/identity/currency hợp lệ | Transport có thể không được cấu hình đúng |
| Integration behavior | Adapter map typed DTO → domain | Không chứng minh TLS/pool khi chỉ dùng fake |
| Regression compatibility | Old/new JSON fixtures qua cùng client | Chưa có production traffic hoặc performance guarantee |

### 1.2. Nhận diện lỗi ngay tại biên tích hợp

Ví dụ API trả:

```json
{"code":"SUCCESS","data":{"records":[],"hasMore":false}}
```

Nếu field `items` bắt buộc, **test phải fail ở adapter/contract validator**, không để domain nhận một list mặc định rỗng. Sai khác trường `records` là lỗi schema, không được biến thành “dataset trống”. Lỗi xảy ra dù HTTP 200 và JSON syntax hoàn toàn hợp lệ.

### 1.3. Kiểm thử thành công và thất bại

Đối với mỗi endpoint, kiểm tối thiểu:

- Một **positive fixture** hợp đồng đúng, đủ dữ liệu.
- Success với **danh sách rỗng hợp lệ** nếu contract cho phép.
- Negative fixtures cho **missing, explicit null, wrong type, wrong nesting, business failure**.
- Một **additive schema change** có field mới optional.
- Một **breaking schema change** ở field bắt buộc hoặc type.
- HTTP status lỗi, Content-Type sai, body cắt và timeout.
- Kết quả error phải đúng class/taxonomy, không “success-empty”.

## 2. Ma trận tầng kiểm thử và phạm vi trách nhiệm

Không kiểm tất cả bằng một loại test; mỗi tầng phát hiện một tập lỗi khác nhau.

| Tầng | Đối tượng | Công cụ điển hình | Phát hiện |
|---|---|---|---|
| DTO/codec unit | JSON → Java object | Jackson ObjectMapper + JUnit | Root shape, generic, null, number/date formats |
| Contract validation unit | Typed DTO → valid domain data | JUnit, Bean Validation | Required fields, cross-field invariants |
| Adapter test | HTTP exchange → typed adapter result | MockRestServiceServer, fake WebClient ExchangeFunction | URI, headers, status/error, bodyToMono/body |
| HTTP integration test | HTTP client thật qua local server | JDK HttpServer, WireMock, MockWebServer | Bytes, media type, status, reset, timeout, redirect |
| Provider contract test | Consumer assumptions so với provider | OpenAPI/JSON Schema, Pact khi phù hợp | Schema drift và compatibility |
| End-to-end staging | Client + test upstream | Sandbox/staging, synthetic identities | Auth/proxy/TLS/lifecycle thực |
| Property/fuzz test | Nhiều JSON sai/biên | jqwik/QuickTheories/Jackson fixtures | Biên kiểu, sâu, kích thước, encoding |
| CI compatibility gate | Fixtures theo phiên bản | Build pipeline | Chặn deploy khi contract breaking |

### 2.1. Các lớp không thay thế nhau

Một `ObjectMapper` unit test không chứng minh `RestClient` chọn converter/Content-Type đúng. Một `MockRestServiceServer` không kiểm DNS/TLS handshake thật. Một HTTP mock server có thể kiểm status/network behavior nhưng không chứng minh provider triển khai đúng OpenAPI; cần provider-owned evidence hoặc schema validation đáng tin.

### 2.2. Test theo downstream/operation

Inventory có thể trả:

```json
{"status":"OK","payload":{"sku":"SKU-1","freeToSell":12}}
```

Pricing có thể trả:

```json
{"code":"SUCCESS","data":{"total":125000.50,"currency":"VND"}}
```

Payment có thể trả:

```json
{"paymentStatus":"PENDING","chargeId":"ch_123"}
```

**Không ép một universal fixture hay universal envelope cho ba API khác hợp đồng.** Test fixture và failure policy phải thuộc adapter cụ thể. Có thể chia sẻ test helper HTTP mock, nhưng không dùng một assert chung rằng `code="SUCCESS"` luôn tồn tại.

## 3. Đọc đúng JSON root và số cấp của generic collection

Trước khi viết một `TypeReference`, hãy vẽ cấu trúc JSON.

| JSON ví dụ | Java type mong đợi |
|---|---|
| `[{"id":"O-1"}]` | `List<OrderDto>` |
| `{"data":[{"id":"O-1"}]}` | `ApiEnvelope<List<OrderDto>>` |
| `{"data":{"items":[{"id":"O-1"}]}}` | `ApiEnvelope<PageData<OrderDto>>` |
| `{"data":[[{"id":"O-1"}],[]]}` | `ApiEnvelope<List<List<OrderDto>>>` |
| `{"data":{"north":[{"id":"O-1"}]}}` | `ApiEnvelope<Map<String,List<OrderDto>>>` |
| `{"data":{"items":[[{"id":"O-1"}]]}}` | `ApiEnvelope<PageData<List<OrderDto>>>` |

`ApiEnvelope<PageData<OrderDto>>` và `ApiEnvelope<PageData<List<OrderDto>>>` **không tương đương**: với `PageData<T>` chứa `List<T> items`, dạng thứ hai đòi `items` là array của arrays.

### 3.1. Hình dạng root phải khớp

Một test root array:

```json
[
  {"id":"O-1","amount":100,"currency":"VND"}
]
```

Không được được decode bằng `ApiEnvelope<List<OrderDto>>` nếu contract đòi top-level object envelope. Test nên assert Jackson ném exception (hoặc validator fail nếu đã dùng `JsonNode`), chứ không gắn list rỗng giả.

### 3.2. Danh sách nhóm rỗng có nghĩa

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

Với `List<List<OrderDto>>`, phải assert:

- `groups.size()==3`.
- `groups.get(1).isEmpty()`.
- `groups.get(0).get(0) instanceof OrderDto`.
- Không flatten trước validation, vì flatten sẽ bỏ mất sự tồn tại của group rỗng.
- Nếu JSON có metadata group (warehouseId, day), nên model một group object thay vì chỉ list-of-lists.

## 4. Model Java 21 làm nền cho các ví dụ

Giả sử schema hợp đồng thành công có:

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

Model bằng Java records:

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

Các ví dụ giả định classes/records được đặt trong packages phù hợp. `OrderDto` không tự kiểm `id` nonblank, `amount` positive hay currency supported. `PageData.hasMore` dùng `Boolean` thay vì primitive `boolean` để validator có thể phát hiện field thiếu và không coi mặc định false là EOF.

### 4.1. Validator phải thất bại khi contract bị vi phạm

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

Đây là validator cho **hợp đồng ví dụ**: `hasMore=false⇒nextCursor=null` và `amount>=0`. Upstream khác có thể cho nextCursor khác null ở trang cuối hoặc amount âm khi hoàn tiền. Phải điều chỉnh test invariants theo contract thực, không biến giả định minh họa thành quy tắc HTTP chung.

### 4.2. Money và date types trong tests

Đối với tiền thập phân, dùng `BigDecimal` và assert giá trị/scale theo contract, không dùng `double` vì sai số biểu diễn. Nếu có thời điểm như `validUntil`, ưu tiên `Instant`/`OffsetDateTime` với timezone semantics rõ và đăng ký Jackson JSR-310 module qua cấu hình Spring Boot; một `ObjectMapper` tự tạo bằng `new ObjectMapper()` **không tự có mọi modules** như Boot-managed mapper.

## 5. Xây bộ JSON fixtures độc lập từ contract

**Fixture độc lập** nghĩa là JSON input đã được xác minh theo API spec/provider samples, chứ không phải tự serialize Java DTO bằng cùng mapper trong test.

### 5.1. Positive fixture có item thật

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

Assertion quan trọng: element thật là `OrderDto`, ID đúng, amount đúng, business code SUCCESS và metadata hợp lệ.

### 5.2. Empty-but-valid fixture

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

Một `items=[]` hợp lệ **không giống** null/missing. Nếu dùng pagination, `items=[]` cũng có thể xảy ra khi `hasMore=true`, còn `nextCursor` hợp lệ; không dùng empty page làm EOF nếu API không cam kết.

### 5.3. Missing field

```json
{
  "code":"SUCCESS",
  "data":{
    "hasMore":false,
    "nextCursor":null
  }
}
```

Thiếu `items`; nếu contract yêu cầu, expected là `ContractViolation(MISSING_PAGE_ITEMS)`. Jackson có thể tạo record với field nullable bằng null mà không tự ném lỗi.

### 5.4. Explicit null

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

Expected cũng là invalid, nhưng khi cần phân biệt **missing** với **explicit null** thì validator DTO đơn thuần chưa đủ; dùng Jackson JsonNode/schema để kiểm presence riêng.

### 5.5. Wrong root hoặc wrong nesting

```json
{
  "code":"SUCCESS",
  "data":[
    {"id":"O-101","amount":125000.50,"currency":"VND"}
  ]
}
```

Nếu target là `ApiEnvelope<PageData<OrderDto>>`, `data` phải là object có `items`, không phải array. Test nên fail mapping; không ép sang `ApiEnvelope<List<OrderDto>>` chỉ để tránh lỗi nếu API contract không đổi.

### 5.6. HTTP 200 + business failure

```json
{
  "code":"SESSION_EXPIRED",
  "message":"Authentication expired",
  "data":null
}
```

Expected là `UpstreamBusinessFailure` theo policy, **không phải** success với empty page. HTTP status vẫn là 200 trong metrics, business code được ghi riêng.

### 5.7. Additive change và breaking change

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

Nếu client chấp nhận unknown optional fields, fixture additive có thể pass nhưng fixture breaking phải fail khi required `items` biến mất. Nếu đang dùng strict unknown fields policy, fixture additive có thể fail có chủ đích, lúc đó cần quyết định compatibility policy công khai thay vì sửa test tùy tiện.

## 6. Type erasure: chứng minh `LinkedHashMap` không phải DTO

Java `List<T>` và `ApiEnvelope<T>` mất phần generic argument khi đưa vào decoder chỉ bằng `Class<?>` raw.

Sai:

```java
ObjectMapper mapper = new ObjectMapper();
ApiEnvelope<?> result =
        mapper.readValue(json, ApiEnvelope.class);
Object data = result.data();
// data thường là LinkedHashMap khi JSON data là object.
```

Một unchecked cast không khôi phục thông tin generic đã mất:

```java
@SuppressWarnings("unchecked")
ApiEnvelope<PageData<OrderDto>> casted =
        (ApiEnvelope<PageData<OrderDto>>) result;

// Thường lỗi ClassCastException khi lấy data như PageData.
PageData<OrderDto> page = casted.data();
```

Trong tình huống `List.class`, cast sang `List<OrderDto>` có thể tạm qua do runtime raw List giống nhau, nhưng `get(0)` có thể lỗi vì phần tử thật là Map. Vì thế test không chỉ assert list là `ArrayList`, mà assert **class của element**.

### 6.1. Một generic helper có thể vẫn sai

```java
public <T> ApiEnvelope<T> readGeneric(
        String json) throws Exception {
    return mapper.readValue(
            json,
            new TypeReference<ApiEnvelope<T>>() {});
}
```

Trong method generic, `T` chưa được ràng buộc thành concrete runtime type, nên type token `ApiEnvelope<T>` không tự biết caller muốn `PageData<OrderDto>`. Phải để caller truyền đầy đủ `TypeReference<ApiEnvelope<PageData<OrderDto>>>` hoặc `JavaType`.

## 7. Jackson TypeReference: test nhận đúng nested generic

`com.fasterxml.jackson.core.type.TypeReference<T>` mang thông tin generic qua anonymous subclass.

### 7.1. JUnit 5 test generic element runtime type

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

Test dùng JSON fixture viết độc lập, có assertion cụ thể cho kiểu phần tử và amount. Không chỉ kiểm `assertNotNull(page)`. JUnit sample này **không gọi mạng**; kiểm HTTP converter và status cần adapter/integration test riêng.

### 7.2. List-of-lists và map-of-lists cũng cần type token đúng

```java
TypeReference<
        ApiEnvelope<List<List<OrderDto>>>> grouped =
        new TypeReference<>() {};

TypeReference<
        ApiEnvelope<Map<String, List<OrderDto>>>> byRegion =
        new TypeReference<>() {};
```

Với dữ liệu `data:[[],[order]]`, assert group count và group rỗng. Với `data:{"north":[order]}`, assert `byRegion.get("north").get(0) instanceof OrderDto`. Hai kiểu không thay cho nhau, dù cả hai cùng chứa OrderDto ở tầng sâu.

## 8. JavaType và TypeFactory: test khi kiểu generic được dựng lúc chạy

Một reusable decoder đôi khi biết lớp DTO từ metadata **đáng tin** tại runtime, chẳng hạn `OrderDto.class` được adapter chọn cố định. Với Jackson, `JavaType` giúp giữ cây kiểu thay vì chỉ truyền `ApiEnvelope.class`.

### 8.1. Dựng ApiEnvelope<PageData<OrderDto>>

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

Một test phải kiểm phần tử thực là OrderDto thay vì chỉ assert `data!=null`. Vì biến `ApiEnvelope<?>` không có static T ở đoạn minh họa, object được decode đúng runtime shape nhưng người gọi vẫn cần API typed hoặc validation trước khi cast theo type registry được allowlist.

### 8.2. Test Map<String,List<OrderDto>>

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

Khi tiếp tục kiểm group và item, cast qua một kiểu có kiểm chứng hoặc dùng JsonNode/typed converter; không chấp nhận `Map<String,Object>` sống lan sang domain.

### 8.3. Generic method phải nhận type token từ caller

Một test cho helper:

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

Test helper với payload chứa ít nhất một phần tử để tránh trường hợp list rỗng khiến mọi generic decoder trông như đều đúng. Có thể kiểm bằng `assertInstanceOf(OrderDto.class, ...)`. `IOException` và `TypeReference` cần import tương ứng.

**Bảo mật:** Không cho JSON bên ngoài quyết định arbitrary classname rồi gọi `Class.forName()`/default typing rộng để “sửa” lỗi erasure. Một dynamic payload registry phải allowlist endpoint/schema/version.

## 9. Missing, explicit null, empty array, empty object và empty body

Năm response sau có những ý nghĩa khác nhau:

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

Cộng thêm HTTP 200 với body zero bytes: nó cũng khác JSON `null` hoặc JSON object có field rỗng.

### 9.1. Ma trận expected result

| Dữ liệu | Đối với contract items bắt buộc là List | Kết quả test |
|---|---|---|
| `items:[]` | List rỗng hợp lệ | Pass nếu schema cho phép |
| `items:null` | Field có mặt nhưng null | ContractViolation |
| Không có `items` | Required field missing | ContractViolation |
| `items:{}` | Object thay vì array | Mapping/contract error |
| `items:[null]` | Element null | ContractViolation nếu cấm |
| `items:[[...]]` | Nesting sai cấp | Mapping/contract error |
| `items:""` | String thay vì array | Decode error |
| Không có `data` | Page object missing | ContractViolation |
| `data:null` | Explicit null | ContractViolation trong success |
| HTTP 204 | Không có response body | Theo endpoint contract, không cố parse required envelope |
| HTTP 200 empty body | Không có JSON body | ContractViolation nếu endpoint yêu cầu JSON |
| `hasMore` vắng | Boolean missing | ContractViolation, không EOF giả |
| `hasMore:null` | Explicit null | ContractViolation nếu required |

**Quan trọng:** Jackson record với `List<T> items` có thể nhận null khi property missing. Kiểu Java `List<T>` không tự mang nonnull guarantee. Kiểm bean validation/contract validator sau deserialize.

### 9.2. Test với DTO validator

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

Các tests trên dùng `Boolean hasMore` để giữ khả năng phát hiện null/missing. Một `boolean hasMore` primitive có thể được Jackson gán default false trong một số cấu hình, che lỗi metadata.

### 9.3. Dùng JsonNode để phân biệt property không tồn tại với JSON null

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

Jackson `JsonNode.get("items")` trả Java `null` nếu property không tồn tại, còn `NullNode` nếu JSON có explicit null. `path()` trả `MissingNode` thay vì null, hữu ích khi traverse, nhưng nếu không kiểm `isMissingNode()` có thể vô tình gộp trạng thái.

Test phân biệt:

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

Nếu yêu cầu presence chỉ áp vài field, không cần parse toàn body hai lần trong production; có thể dùng custom deserializer/schema validator. Test ở đây minh họa semantics của JSON tree, không phải mệnh lệnh mọi API phải luôn decode qua cây trung gian.

### 9.4. Empty page không nhất thiết là EOF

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

Đây có thể là empty nonterminal page hợp lệ theo cursor contract. Test nên chứng minh adapter tiếp tục request trang kế khi `hasMore=true` và `nextCursor` hợp lệ, đồng thời có maxPages/cycle guards. Đừng viết `if(items.isEmpty()) break;` như quy tắc chung.

## 10. Kiểm tra nested lists và Map values ở đúng độ sâu

Một decoder có thể trả outer `List<?>` đúng nhưng phần tử bên trong vẫn là `LinkedHashMap` hoặc list sai cấp.

### 10.1. Test bảo toàn group structure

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

Nếu làm `flatMap(List::stream)` trước assert, sự tồn tại của group rỗng bị mất. Test phải kiểm nested shape ban đầu trước khi business transform.

### 10.2. Test Map<String,List<OrderDto>>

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

Nếu region keys là user-controlled data, không đưa raw keys thành metric labels hoặc file paths. Nếu root `data` có fields `regions` và `totalCount`, dùng DTO `GroupedResponse<T>` chứ không ép thành `Map<String,List<T>>` sai shape.

### 10.3. List của pages khác page của lists

```java
ApiEnvelope<List<PageData<OrderDto>>> pages;
ApiEnvelope<PageData<List<OrderDto>>> pageWithGroups;
```

Test fixtures phải có shape khác:

```json
{
  "data":[
    {"items":[{"id":"O-1"}],"hasMore":false}
  ]
}
```

so với:

```json
{
  "data":{
    "items":[[{"id":"O-1"}]],
    "hasMore":false
  }
}
```

Không tự đổi model chỉ vì code IDE generic nhìn “gần giống”. Mỗi cấp `[]` tương ứng với một cấp `List<>`.

## 11. Schema evolution: additive, breaking và semantics-changing

**Schema evolution test** phải trả lời: phiên bản mới của upstream có tương thích với client cũ không, và client mới còn đọc được response phiên bản cũ không?

### 11.1. Ma trận thay đổi

| Thay đổi upstream | Nguy cơ | Kỳ vọng test |
|---|---|---|
| Thêm field optional | Có thể forward-compatible | Pass nếu unknown-field policy tolerant |
| Thêm field required mới | Client cũ có thể không gửi field ở requests | Provider/consumer compatibility review |
| Đổi tên required field `items→records` | Client cũ nhận null/missing | Fail hoặc versioned mapper |
| Đổi `items` array→object | Shape-breaking | Decode/contract failure |
| Đổi `amount` number→string | Coercion hoặc fail | Assert explicit policy, không lệ thuộc default |
| Đổi `amount` number→object | Breaking | Decode failure |
| Đổi `hasMore` true/false→"Y"/"N" | Type/semantics change | Explicit adapter/version |
| Thêm enum value `BACKORDERED` | Unknown enum risk | Policy rõ, test fixture |
| Bỏ `nextCursor` khi hasMore=true | Contract violation | Fail; không coi EOF |
| Đổi UTC timestamp→local timestamp | Semantic breaking | Assert timezone conversion |
| Chuyển root object→array | Breaking | Fail, không cast |
| Đổi meaning HTTP 404 | Business contract breaking | Adapter error mapping test |
| Thêm envelope layer | Nested structure change | Type token/DTO cập nhật |
| Dùng snake_case thay camelCase | Field binding breaking | @JsonProperty/@JsonAlias/config version |
| Thêm phân trang dù trước trả toàn list | Behavioral contract change | Test full workflow/EOF |
| Thay sort order/consistency | Semantics-breaking, có thể không đổi JSON | Pagination/cross-page tests |

**Tương thích không chỉ là cú pháp.** JSON vẫn có cùng các field nhưng `amount` đổi từ minor currency unit sang major unit, hoặc `hasMore` đổi nghĩa từ “còn data trong snapshot” thành “server đang xử lý” — đây là thay đổi semantics nghiêm trọng mà decoder test không tự bắt. Cần contract docs và business invariants.

### 11.2. Consumer backward/forward compatibility

- **New consumer + old provider:** Client phiên bản mới vẫn đọc response cũ khi cam kết tương thích.
- **Old consumer + new provider:** Provider thêm field không làm client cũ crash, khi chính sách tolerant/strict đã thống nhất.
- **New consumer + new provider:** Hợp đồng mới hoạt động.
- **Unsupported provider version:** Fail có phân loại hoặc chuyển adapter có chủ đích; không suy đoán map fields tùy tiện.

### 11.3. Test phiên bản bằng fixtures độc lập

Lưu các fixture trong **test resources của ứng dụng** trong thực hành thực tế, ví dụ:

```text
src/test/resources/contracts/orders/
  v1-success.json
  v1-empty.json
  v2-additive.json
  v2-breaking-records.json
  v2-business-error.json
```

Đây là **cấu trúc minh họa** của một dự án học tập, không phải yêu cầu worker tạo thêm file trong workspace hiện tại. Mỗi fixture nên ghi nguồn (OpenAPI/provider sample), API version, ngày lấy, và scenario. **Không lưu token/PII production** trong fixtures; dùng dữ liệu tổng hợp.

### 11.4. Không sửa test chỉ để nó xanh

Khi fixture mới fail do field `records`, không ngay lập tức thêm `@JsonIgnoreProperties(ignoreUnknown=true)` để cho test pass. Required `items` vẫn missing: phải quyết định API v2 mapping/version strategy, cập nhật validator, rồi thêm test negative để bảo vệ schema cũ.

## 12. Unknown fields: strict-vs-tolerant là policy phải được kiểm thử

Jackson xử lý unknown fields tùy `ObjectMapper` và annotations/configuration. Vanilla `new ObjectMapper()` và Spring Boot-managed mapper **không nhất thiết có cùng default policy**; không giả định từ một unit test mapper tự tạo rằng RestClient codec production sẽ giống hệt.

### 12.1. Strict mode fail khi có field mới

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

Biến `productionMapper` phải được cung cấp bởi test fixture/Spring context (hoặc thay bằng `new ObjectMapper()` với cấu hình rõ); ví dụ minh họa **strict test**, không chứng minh strict đúng cho mọi APIs.

### 12.2. Tolerant mode cho optional additive fields

```java
ObjectMapper tolerant = productionMapper.copy()
        .configure(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
                false);

OrderDto order = tolerant.readValue(
        withNewField, OrderDto.class);

assertEquals("O-1", order.id());
```

Tolerant chỉ bỏ qua **unknown properties**. Nó **không biến missing required field thành hợp lệ**; phải có validator. Đồng thời cần test rằng những fields trọng yếu vẫn hiện diện và đúng type.

### 12.3. @JsonIgnoreProperties có phạm vi theo DTO

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record CompatibleOrderDto(
        String id,
        BigDecimal amount,
        String currency) {}
```

Cách này phù hợp nếu contract cam kết có thể thêm field optional. Nhưng nếu upstream **rename** `id` sang `order_id`, unknown field `order_id` bị bỏ qua, trong khi `id=null`. Validator bắt `MISSING_ID` là bắt buộc.

### 12.4. @JsonProperty và @JsonAlias phải được test bằng JSON đúng tên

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

Test cho cả `hasMore` và `has_more` nếu policy hỗ trợ. Alias chỉ đúng khi hai tên thật sự có cùng nghĩa; không dùng alias để giấu đổi semantics. Chú ý `@JsonProperty(required=true)` không phải giải pháp toàn năng để bắt mọi missing/null ở mọi creator/property mode; nên kết hợp structural validation/schema nếu contract nghiêm ngặt.

### 12.5. Có thể đặt NamingStrategy nhưng phải có integration test

Spring Boot-managed ObjectMapper có thể cấu hình `SNAKE_CASE`; một DTO với `hasMore` đọc từ `has_more` khi cấu hình như vậy. Tuy nhiên một helper tự `new ObjectMapper()` có thể không nhận strategy. Test **đúng mapper được RestClient/WebClient sử dụng**, không chỉ mapper test riêng rẽ.

## 13. Số, enum, ngày tháng và coercion là một phần JSON contract

Jackson có thể được cấu hình cho phép một số chuyển kiểu (coercion) như string number→numeric hoặc empty string→null; đó là policy, không phải guarantee cho mọi phiên bản.

### 13.1. Tiền và precision

Fixture:

```json
{
  "id":"O-1",
  "amount":125000.50,
  "currency":"VND"
}
```

Với `BigDecimal`, test:

```java
OrderDto order = mapper.readValue(
        json, OrderDto.class);

assertEquals(
        new BigDecimal("125000.50"),
        order.amount());
```

Nếu contract dùng số nguyên minor units, dùng `long`/`BigInteger` theo range, và test overflow. Không mặc định `amount=125000.50` luôn nghĩa 125.000,50 VND; phải biết unit/rounding/currency semantics của provider.

### 13.2. Test numeric coercion

Các variants:

```json
{"id":"O-1","amount":125000.50,"currency":"VND"}
```

```json
{"id":"O-1","amount":"125000.50","currency":"VND"}
```

```json
{"id":"O-1","amount":{},"currency":"VND"}
```

Nếu contract yêu cầu JSON number, bản string phải bị coi là schema violation **dù Jackson có thể coerce**. Kiểm bằng JsonNode `node.get("amount").isNumber()` hoặc cấu hình coercion strict của version phù hợp; không phụ thuộc vào behavior mặc định.

### 13.3. Enums và giá trị mới

```java
public enum FulfillmentState {
    CREATED,
    SHIPPED,
    DELIVERED
}
```

Khi upstream trả `"PARTIALLY_SHIPPED"`, có ít nhất ba policy:

1. Fail fast (strict contract).
2. Dùng `UNKNOWN` sentinel với telemetry/case handling.
3. Version-aware mapping/feature gating.

Test phải chứng minh **policy đã chọn**; không tự cho default enum null rồi domain xử lý như CREATED.

### 13.4. Timestamps, timezone và leap cases

Test `Instant`/`OffsetDateTime` với ISO-8601 có offset rõ, cuối ngày, daylight-saving transition (nếu domain có timezone khu vực), missing zone, malformed date. Khi dùng Jackson Java Time Module, kiểm actual production ObjectMapper được cấu hình module tương ứng. So thời điểm UTC, không so string format ngẫu nhiên nếu semantics là instant.

### 13.5. Unicode, encoding và control characters

Fixtures cần bao gồm IDs/names có Unicode tiếng Việt, ký tự kết hợp, dấu chấm, slash, ampersand và escaped characters; JSON parser giải mã UTF-8 nhưng URI builder phải encode query/path độc lập. Kiểm không phá text, không log payload PII và không gắn raw input vào headers/URL.

## 14. Validation sau deserialize: schema đúng chưa chắc giá trị hợp lệ

Một DTO có thể parse được nhưng vi phạm business invariants:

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

Jackson có thể tạo object thành công. Contract validator phải bắt ID blank, amount invalid, currency unsupported và cursor missing/blank.

### 14.1. Bean Validation hữu ích nhưng phải được kích hoạt

Với Jakarta Validation:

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

**Quan trọng:** Jackson không tự chạy Bean Validation khi gọi `mapper.readValue(...)`. Cần một `Validator` được gọi ở adapter hoặc integration boundary:

```java
import jakarta.validation.Validator;

Set<ConstraintViolation<ValidatedPage<ValidatedOrderDto>>> violations =
        validator.validate(page);

if (!violations.isEmpty()) {
    throw new ContractViolation("BEAN_VALIDATION_FAILED");
}
```

Cần imports `java.util.Set` và `jakarta.validation.ConstraintViolation`; biến `validator` là instance từ Jakarta Bean Validation provider (ví dụ Hibernate Validator nếu có dependency phù hợp), không chỉ một interface tự hiện ra. Validation nested generic containers/cascade phụ thuộc annotation placement và provider configuration, nên test thực tế.

### 14.2. Cross-field invariants cần custom validation

Bean Validation kiểu `@NotNull` chưa diễn đạt toàn bộ:

```text
hasMore = true  ⇒ nextCursor nonblank
hasMore = false ⇒ nextCursor absent, nếu contract yêu cầu
code = SUCCESS  ⇒ data != null
amount currency unit consistent
item.tenantId matches authenticated tenant
```

Chúng nên được kiểm qua custom validator hoặc class-level constraint, với test cho **từng nhánh**. Không trả `data=[]` tự động khi validation failed, vì điều đó che lỗi upstream.

### 14.3. Bảo mật: valid data shape không phải authorization

Nếu JSON chứa `tenantId="bob"` nhưng request được thực hiện cho Alice, decode và Bean Validation vẫn có thể pass. Business adapter cần check resource ownership/scope theo expected tenant/auth context. Kiểm bằng synthetic tenants và assertions không cache/trộn dữ liệu, không dùng real user PII trong tests.

## 15. RestClient 6.1: kiểm generic response tại biên HTTP

Jackson unit test không chứng minh Spring RestClient chọn đúng message converter, status handler và generic type token. `RestClient.ResponseSpec` có overload `body(ParameterizedTypeReference<T>)` và `toEntity(ParameterizedTypeReference<T>)`.

### 15.1. Adapter thực sự dùng kiểu nested generic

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

Trong production thêm trusted baseUrl, request-local auth, timeout/retry, safe logging và byte limit. Không dùng `ApiEnvelope.class` rồi unchecked cast vì runtime data dễ trở thành Map.

### 15.2. Spring MockRestServiceServer và JUnit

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

Test kiểm request/response Spring converter trong JVM nhưng **không mở socket** và không chứng minh TLS/proxy/connection pool. Cần `spring-test` version phù hợp Spring Framework 6.1.

### 15.3. Test HTTP status và body tách biệt

Trong từng test riêng với server/builder mới, trả:

| Phản hồi | Assertion |
|---|---|
| HTTP 200 + valid typed page | `PageData<OrderDto>` có item đúng |
| 200 + `items` thiếu/null | `ContractViolation` |
| 200 + wrong JSON root | Decoder/mapping failure |
| 200 + code SESSION_EXPIRED | Business/auth failure |
| 200 + body rỗng | Contract failure nếu required |
| 204 No Content | Endpoint-specific, không tự success-empty |
| 200 + Content-Type text/html | Media type/converter failure |
| 401/403 | Không trả empty page; auth failure |
| 404 | Theo contract resource, không mặc định EOF |
| 429 | Rate limit; bounded retry |
| 503 + HTML error | HTTP failure, không parse success DTO |

Nếu dùng `RestClient.exchange(...)` thay `retrieve()`, phải xử lý status và response lifecycle trong callback; default status handlers của retrieve không tự áp như thường lệ.

### 15.4. ResponseEntity và ApiEnvelope ở hai tầng

```java
ResponseEntity<ApiEnvelope<PageData<OrderDto>>> response =
        rest.get()
            .uri("/v1/orders")
            .retrieve()
            .toEntity(TYPE);
```

`ResponseEntity<T>` là wrapper HTTP Spring, còn `ApiEnvelope<T>` là JSON body schema. Test status/headers và body/type riêng.

## 16. WebClient: reactive generic và StepVerifier

Publisher `Mono<T>` là lazy: nếu test chỉ gọi method tạo Mono nhưng không subscribe, HTTP call/decode chưa chắc xảy ra. `bodyToMono(ParameterizedTypeReference<ApiEnvelope<PageData<OrderDto>>>)` giữ nested generic type.

### 16.1. Typed reactive adapter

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

Đừng dùng `bodyToFlux(OrderDto.class)` để tự đọc field `data.items` của JSON object envelope. Nó không phải JSONPath decoder; nếu root JSON array thật, có thể dùng `bodyToFlux(OrderDto.class)` theo codec/format.

### 16.2. MockWebServer + StepVerifier

Ví dụ dựa vào thư viện OkHttp MockWebServer package `okhttp3.mockwebserver`; cần dependency test đúng phiên bản cùng `reactor-test`:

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

Test WebClient còn phải thử:

- HTTP 200 với `items=[]` tạo một PageData có List rỗng.
- HTTP 204/no body tạo Mono.empty ở tầng decode nhưng adapter ném `ContractViolation` nếu body required.
- 200 + business error tạo Mono.error.
- Malformed JSON tạo decode error, không empty success.
- 503 tạo HTTP error; slow body/cancellation phải dọn resources.
- Hai subscriptions không được share user state.
- Response entity có root envelope không thể coi như top-level List.
- Thử byte/codec size limit, không chỉ JSON nhỏ.

Nếu dùng Spring `WebClient` manual builder, phải test codec/ObservationRegistry configuration giống production, không chỉ riêng ObjectMapper trong JUnit.

## 17. JDK HttpClient Java 21: test HTTP thật trên loopback

JDK `java.net.http.HttpClient` không tự deserialize JSON thành generic DTO. Một adapter thường làm:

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

### 17.1. Test với com.sun.net.httpserver.HttpServer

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

Java 21 HttpClient có close lifecycle; với Java module path có thể cần module `jdk.httpserver`. HTTP loopback không kiểm TLS certificate/hostname verification, proxy hoặc mTLS credentials.

### 17.2. Tách HTTP status, Content-Type và JSON schema

HTTP 503 + HTML body phải được classify là upstream HTTP error **trước** khi cố parse success envelope. HTTP 200 + truncated JSON là decode error; HTTP 200 + `items` thiếu là contract error; HTTP 200 + code FAILED là business error. Connection reset trước response là transport error **không có status 503/504 tự tạo**.

### 17.3. Response body lớn: kiểm giới hạn trước khi buffer

`BodyHandlers.ofString()` thường gom toàn body; nếu response không tin cậy, cần read limit trước JSON mapping. Ý tưởng với `ofInputStream()`:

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

Nhớ đóng InputStream ở cả HTTP error path. `readNBytes(max+1)` giới hạn bytes buffer trong memory, **không** thay decoded-bytes cap khi có compression, JSON depth, total items, deadline hay backpressure. Nếu API trả file lớn, dùng streaming sink đúng loại.

## 18. HTTP failure và error envelope không có cùng DTO với success

Đối tác có thể trả:

```json
{"code":"SUCCESS","data":{"items":[],"hasMore":false}}
```

nhưng HTTP 422 trả:

```json
{"error":{"code":"INVALID_FILTER","message":"Invalid dates"}}
```

Tầng HTTP cần chọn success/error branch theo status/Content-Type; không cố decode error JSON thành `ApiEnvelope<PageData<OrderDto>>` và rồi báo lỗi mapping thiếu ngữ cảnh.

| Response | Phân loại |
|---|---|
| 200 + success page | Success |
| 200 + code SESSION_EXPIRED | Business/auth failure |
| 200 + items missing | Contract failure |
| 200 + malformed JSON | Decode failure |
| 200 + HTML login page | Media type/contract failure |
| 204 no body | Theo endpoint contract |
| 401/403 | Auth/authorization failure |
| 404 | Endpoint-specific |
| 422 + error JSON | Typed client/error validation failure |
| 429 | Throttling, Retry-After |
| 502/503/504 | Upstream/gateway HTTP failure |
| DNS/TLS/socket reset | Transport failure, no HTTP status |

Không dùng:

```java
try {
    return fetchOrders();
} catch (Exception ex) {
    return List.of(); // SAI: false empty dataset
}
```

Một List rỗng hợp lệ phải đến từ **JSON success payload đúng contract**, không phải exception được nuốt.

## 19. Retry/timeout/cancellation trong contract tests

Một test GET trả 503, rồi 200 valid JSON và có retry maxAttempts=2 phải assert:

- Mock HTTP server nhận đúng 2 requests; không có request thứ ba.
- Attempt 503 không bị biến thành empty page.
- Final page được decode thành `OrderDto` và validate.
- Cùng URI/query/cursor/snapshot/auth context được giữ qua retries.
- Backoff/Retry-After và overall deadline có cap.
- Không có double retries ở transport, adapter và application.

Với 200 + schema đổi `items→records`, thường **không retry**; test request count=1 và báo ContractViolation. Chỉ vì Java decoder ném exception không chứng minh upstream tạm thời lỗi.

### 19.1. POST có side effects

Payment POST timeout sau khi body đã được gửi có **remote outcome unknown**; test phải chứng minh adapter không tự charge lại bằng key mới, mà giữ idempotency intent và reconciliation flow. Không dùng một retry policy chung cho GET Inventory và POST charge.

### 19.2. Cancellation cleanup

- WebClient cancellation phải giải phóng response buffers/connections theo lifecycle.
- JDK `HttpResponse<InputStream>` cần đóng body khi hủy/exception.
- CompletableFuture cancellation không nhất thiết hoàn tác remote side effects.
- HTTP 429/503 retries phải dừng khi deadline hết; không tiếp tục ghi empty result.
- Test ném exception phải giữ error category, không đổi thành HTTP 504 giả.

## 20. Giới hạn JSON, parser security và auth isolation

JSON hợp lệ vẫn có thể chứa hàng triệu items, nesting depth rất sâu, string khổng lồ hoặc numeric literal cực dài. Test memory/CPU budgets, max response bytes, decoded bytes, JSON depth, per-page items và overall deadline.

### 20.1. Jackson StreamReadConstraints

Với Jackson version phù hợp như 2.17:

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

Parser limits không tự giới hạn network bytes, số elements hoặc memory của whole aggregation. Production mapper cần được Spring quản lý để giữ modules/naming strategy đúng. Không bật arbitrary Jackson default typing chỉ để tránh `LinkedHashMap`; dùng concrete type token hoặc allowlisted polymorphic schemas.

### 20.2. Bảo mật test fixture

Không dùng PII/token production thật trong fixtures. Test Authorization/Cookie redaction và session scope. Nếu JSON chứa `nextLink`, validate trusted origin/redirect/HTTPS trước khi gọi, tránh SSRF; JSON type đúng không bảo đảm URL an toàn. Một response có field tenant khác expected principal phải bị từ chối dù schema valid.

## 21. Kiểm tra JSON Schema/OpenAPI: schema validation và DTO tests bổ sung cho nhau

Các provider thường mô tả API qua **OpenAPI 3.x** hoặc **JSON Schema**. Một schema có thể chỉ ra:

- Root type là `object` hay `array`.
- Field nào trong `required`.
- Field nào cho phép `null`.
- Type/range của properties.
- `items` schema của array.
- `enum`, `format`, `minimum/maximum`, `pattern`, `additionalProperties`.
- Những hình dạng khác nhau qua `oneOf/anyOf/allOf`.
- HTTP status/media type cho từng response.

### 21.1. Schema ví dụ cho success page

Ví dụ giản lược **JSON Schema** cho payload `data` (không bao toàn envelope):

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

Ở JSON Schema 2020-12/OpenAPI 3.1, `type:["string","null"]` là cách biểu diễn nullable phổ biến; OpenAPI 3.0 có cú pháp/semantics khác (ví dụ `nullable: true`). Không dùng nhầm schema dialect/version.

### 21.2. Vì sao còn cần DTO/unit tests?

Một JSON Schema validator có thể xác nhận `items[].amount` là number nhưng không chứng minh Jackson đã tạo `BigDecimal` thay vì `Double`, hoặc Spring RestClient đã giữ `OrderDto` thay vì `LinkedHashMap`. Ngược lại DTO deserialization có thể pass dù field `items` thiếu nếu validator chưa chạy.

Cách kết hợp:

```mermaid
flowchart LR
    F["Provider JSON fixture"] --> S["Schema validation"]
    F --> D["Jackson typed deserialization"]
    S --> V{"Schema valid?"}
    D --> R["Runtime type assertions"]
    V -->|"Không"| X["Schema violation"]
    V -->|"Có"| B["Business invariant validation"]
    R --> B
    B --> Y["Adapter domain mapping tests"]
```

Trong production, không nhất thiết phải validate lại mọi response bằng full JSON Schema engine nếu cost quá cao; **CI contract tests** dùng schema validation trước và adapter dùng typed DTO + lightweight validators vẫn có thể đủ. Quyết định theo rủi ro, compliance và data trust boundary.

### 21.3. Compatibility phải xét cả producer và consumer

Nếu provider thêm optional property, schema mới có thể cho phép, nhưng client strict `FAIL_ON_UNKNOWN_PROPERTIES` lại fail. Nếu client tolerant chấp nhận, provider vẫn có thể đổi value semantics mà schema không biểu diễn được. Vì vậy CI nên gồm:

1. Provider JSON samples hoặc verified fixtures.
2. Schema validation.
3. Consumer decoder tests với production ObjectMapper.
4. Adapter HTTP tests.
5. Business validation và domain mapping.
6. Version/operation-specific negative cases.

### 21.4. Contract testing kiểu Pact khi phù hợp

Consumer-driven contract tools như Pact có thể giúp ghi lại expectation về method/path/query/header/status/body rồi verify provider. Tuy nhiên:

- Consumer contract không tự bảo đảm được mọi rule nghiệp vụ (idempotency, pagination snapshot).
- Không biến provider contract thành một fixture “đúng do consumer tự tưởng tượng”; provider cần verification.
- Khi nhiều consumers có phiên bản khác nhau, breaking changes phải xét matrix/version support.
- Tránh lưu secrets thật trong test recordings.

## 22. Data-driven và parameterized JUnit tests

Một lỗi phổ biến là viết hàng chục methods giống hệt nhau nhưng mỗi lần chỉ đổi JSON. Với validation nhiều variants, dùng JUnit 5 `@ParameterizedTest`/`@MethodSource` hoặc fixtures table giúp coverage rõ.

### 22.1. Ví dụ cùng một exception class cho invalid schema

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

Đối với **wrong root type/malformed JSON** là lỗi deserialize, test riêng `assertThrows(JsonProcessingException.class, ...)`; không cho vào cùng nhóm ContractViolation vì validator chưa chắc được gọi.

### 22.2. Assertions phải kiểm chính xác failure category

Thay vì chỉ:

```java
assertThrows(RuntimeException.class, () -> decode(json));
```

nên test:

```java
ContractViolation ex = assertThrows(
        ContractViolation.class,
        () -> OrderContract.requireValidPage(parsed));

assertEquals("MISSING_PAGE_ITEMS", ex.getMessage());
```

Chọn safe error codes ổn định thay vì so raw Jackson exception message dài có thể khác giữa versions và lộ giá trị dữ liệu. Không để test cứng vào stack trace string của Jackson.

### 22.3. Data-driven tests cho đúng shape

Bộ positive fixtures có thể là:

- Một item.
- Nhiều items.
- Empty List với hasMore=false.
- Empty List với hasMore=true/nextCursor hợp lệ.
- Nested List giữ group rỗng.
- Map có keys động và typed values.
- Additive optional field hợp lệ.
- Previous API version tương thích.

Test success/failure riêng để không che lỗi bằng catch-all và để CI biết chính xác scenario nào hỏng.

## 23. Property-based, metamorphic và fuzz tests

Manual fixtures bắt được các hợp đồng đã biết. Property-based/fuzz testing có thể khám phá biên kết hợp không nghĩ tới.

### 23.1. Properties có giá trị

- Với mọi typed `OrderDto` sau validation: `id` nonblank, `amount` nonnegative và `currency` không rỗng.
- Với mọi `PageData<OrderDto>` hợp lệ: `hasMore!=null`, nếu hasMore=true thì nextCursor nonblank theo contract.
- Không có input nào gây successful empty result nếu required `items` missing/null.
- Với root wrong shape, decode không tạo thành công giả.
- Với JSON nesting sâu hơn cap, parser fail có kiểm soát.
- Với mã lỗi business khác SUCCESS, validator không xuất PageData thành công.
- Serializer→decoder roundtrip của data hợp lệ có thể hỗ trợ, **nhưng không thay independent provider fixtures**.

### 23.2. Metamorphic tests

Metamorphic testing kiểm tính chất khi thay đổi input theo quy tắc đã biết:

- **Add optional field:** Tolerant client vẫn map ra domain result không đổi.
- **Reorder JSON object properties:** Result không đổi.
- **Whitespace/newline variations:** Result không đổi.
- **Replace required item ID with blank:** Validation chuyển từ pass sang fail.
- **Remove required hasMore:** Không còn pass; phải fail.
- **Change items array to object:** Không tự coerce sang list hợp lệ.
- **Add unknown enum value:** Xử lý theo explicit unknown policy.
- **Switch tenant identity in response:** Authorization check fail.
- **Duplicate list item:** Dữ liệu được bảo toàn hoặc dedup chỉ theo domain policy, không tùy tiện.

### 23.3. Fuzz parser phải có resource budget

Ngẫu nhiên sinh JSON có thể tạo input rất lớn. Giới hạn max depth/bytes/item count và số iterations; không chạy fuzz vô hạn trong CI làm chậm pipeline. Fuzz tests giúp tìm decoder crash/silent acceptance, nhưng không tự giải thích business semantics; lưu lại smallest failing fixture làm regression test.

### 23.4. Mutation testing có thể phát hiện assertions yếu

Ví dụ mutation xóa dòng `if (page.hasMore()==null) throw...`. Nếu mọi tests vẫn pass, suite chưa bảo vệ contract. Thử thay `hasMore` logic, bỏ validation item amount hoặc đổi `success` condition; good tests phải fail. Không cần chạy mutation tool trong bước viết bài hiện tại; đây là phương pháp để team đánh giá test strength.

## 24. Golden fixtures: tránh tự kiểm mình bằng dữ liệu tự sinh

Một anti-pattern:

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

Test có thể pass khi cả serializer/decoder dùng cùng mapping strategy sai so với upstream thật. Nó hữu ích để test roundtrip model, **không phải chứng minh contract compatibility**.

### 24.1. Tổ chức fixtures theo ý nghĩa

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

Đây chỉ là cấu trúc minh họa cho một project, không phải yêu cầu tạo file ở workspace đang xử lý. Nên gắn source/reference (provider docs/OpenAPI version), last-verified date và policy expected. Fixtures phải dùng synthetic data, không chứa production PII/tokens.

### 24.2. Read fixture bằng UTF-8

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String json = Files.readString(
        Path.of("src/test/resources/contracts/orders/v1/success-one.json"),
        StandardCharsets.UTF_8);
```

Cách trên phụ thuộc working directory khi test chạy; để bền hơn có thể dùng `getResourceAsStream`/classpath resource. Với text resource đã có path classpath:

```java
try (InputStream in = getClass().getResourceAsStream(
        "/contracts/orders/v1/success-one.json")) {
    assertNotNull(in, "Fixture missing");
    String json = new String(
            in.readAllBytes(), StandardCharsets.UTF_8);
}
```

Cần imports `java.io.InputStream` và JUnit assertion. Test phải fail nếu fixture missing, không tự tạo JSON từ DTO để bù.

### 24.3. Snapshot approval có chủ đích

Nếu dùng snapshot/golden files, chỉ approve changes sau khi xác nhận schema provider và consumers. Một “update snapshots” tự động trong CI có thể chấp nhận breaking API change mà không review.

### 24.4. Khi fixtures phản ánh phiên bản khác nhau

Mỗi version có contract scope. Không kỳ vọng v1 client phải đọc v3 khi support matrix không cam kết. Test expected-fail cho unsupported versions có thể quan trọng hơn cố chuyển mọi JSON thành `Map<String,Object>` rồi để domain tự xử lý.

## 25. Provider-driven contract và test tương thích qua thời gian

Schema change risk không nằm hoàn toàn ở người viết HTTP client.

### 25.1. Hai chiều kiểm chứng

- **Consumer tests:** Client đọc fixtures đúng/sai, map domain và phản ứng lỗi.
- **Provider verification:** Service upstream thực sự trả shape/status/nullable fields như đã cam kết.
- **Integration sandbox tests:** API gateway, auth proxy, TLS, headers và actual serialization phù hợp.
- **Version matrix:** Consumer X có còn dùng provider version đang deploy không?

### 25.2. Kiểm tra behavior ngoài JSON shape

Một API thay `hasMore` behavior có thể gây mất records dù JSON schema không đổi. Test pagination sequence:

```text
page 1: items=[O-1], hasMore=true, next=A
page 2: items=[],    hasMore=true, next=B
page 3: items=[O-2], hasMore=false
```

Expected: O-1 + O-2, không dừng vì empty page 2; tổng 3 HTTP pages. Cần maxPages, maxItems, cursor-cycle and deadline guards. Khi API đổi 404/410 semantics hoặc cursor expiry, test state machine/stop reason riêng.

### 25.3. Provider thêm unknown field nhưng client strict

Một provider có thể coi field mới là additive compatible, nhưng old client config strict sẽ fail. Không đổ lỗi một phía: cần thống nhất tolerance policy, cập nhật tests và rollout order; nếu app buộc strict, provider phải có versioned endpoint hoặc negotiated API version.

### 25.4. Rollout kiểm soát

- Canary provider changes với contract fixtures đã publish.
- CI pre-merge verify consumer/provider.
- Staging smoke test với synthetic identities.
- Monitor decode/contract failure counts theo downstream/version.
- Có rollback/reconciliation nếu schema change làm đồng bộ thiếu dữ liệu.
- Không leak body/credentials khi log lỗi mới.

## 26. Test automation: phân loại chạy nhanh/chậm và báo lỗi rõ

Một pipeline minh họa:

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

### 26.1. Fast feedback

Trong PR pipeline, ưu tiên:

- Jackson basic tests và fixtures dưới vài KB.
- Required/nullable field negatives.
- Generic runtime-type assertions.
- Strict/tolerant schema compatibility.
- Status/error mapping tests.
- Mock HTTP integration tests ổn định, không chờ network Internet.

Timeout/TLS/proxy/streaming heavy faults có thể chạy ở suite riêng nếu tốn thời gian, nhưng không bỏ khỏi release gate cho critical operations.

### 26.2. Failures cần có báo cáo có ích

Một CI failure nên ghi:

```text
contract=partner-orders-v2
scenario=missing-items
expected=ContractViolation(MISSING_PAGE_ITEMS)
actual=success(PageData(items=null))
client=OrderRestAdapter
schema_version=v2
fixture=contracts/orders/v2/missing-items.json
```

Không in toàn response body có PII. Log JSONPath/field name, status, safe schema version, fixture ID và exception category; tránh raw user IDs/tokens/cursors.

### 26.3. Không gán lỗi network thành flaky vô cớ

Một test local HTTP server thất bại do timeout đôi khi là bug timing hoặc resource cleanup. Dùng ephemeral ports, bounded timeouts, deterministic latches/barriers và proper shutdown. Không thêm `Thread.sleep(200)` tùy ý rồi cho pass. Thử phân biệt test flaky infrastructure với regression trong decoder bằng cách xem request count, server logs và actual response bytes.

### 26.4. Không gọi Internet trong unit tests

Các test JSON codec/adapter mock nên chạy offline. Sandbox/provider verification có thể đòi mạng hoặc credentials, nên tách rõ và dùng synthetic identities. Không ghi secrets trong repository/CI logs.

## 27. Ma trận kiểm thử hồi quy JSON và generic type

Bảng dưới có thể dùng làm đầu vào review hoặc test plan. **Mỗi ca có một oracle**: pass với DTO/runtime type hợp lệ, hoặc fail với lỗi đã phân loại. Không chỉ kiểm `status==200`.

| ID | Scenario | Fixture/HTTP behavior | Expected |
|---|---|---|---|
| J01 | Root array đúng | `[OrderDto]` cho endpoint List | `List<OrderDto>` |
| J02 | Root object envelope đúng | `{code,data:{...}}` | `ApiEnvelope<PageData<OrderDto>>` |
| J03 | Root sai | Array nhưng mong envelope | Decode failure |
| J04 | Root null | JSON `null` hoặc body missing | Contract failure nếu required |
| J05 | List item thật | Một object OrderDto | `instanceof OrderDto` |
| J06 | Raw class | Decode bằng `ApiEnvelope.class` | Test phát hiện `LinkedHashMap` |
| J07 | Nested List | `data:[[order],[]]` | Groups count/empty giữ nguyên |
| J08 | Nested wrong depth | `data:[order]` nhưng mong List<List> | Type failure |
| J09 | Map of lists | `data:{"north":[order]}` | Values typed List<OrderDto> |
| J10 | Map values sai | `data:{"north":{}}` | Type failure |
| M01 | items missing | Không field items | ContractViolation |
| M02 | items null | `items:null` | ContractViolation |
| M03 | items empty | `items:[]` | Success-empty nếu hợp lệ |
| M04 | items object | `items:{}` | Mapping/contract failure |
| M05 | items string | `items:""` | Decode/type failure |
| M06 | item null | `items:[null]` | Element validation failure |
| M07 | ID missing/blank | `id:null` / `id:""` | Domain field violation |
| M08 | amount missing | `amount:null` | Required field violation |
| M09 | amount negative | `amount:-1` | Violation nếu contract cấm |
| M10 | amount string | `amount:"100"` | Theo strict/coercion policy |
| M11 | amount overflow | Số rất lớn | Reject hoặc wide numeric type |
| M12 | hasMore missing | Không boolean | Không được hiểu là EOF |
| M13 | hasMore null | `hasMore:null` | ContractViolation |
| M14 | nextCursor thiếu khi hasMore=true | `nextCursor:null` | ContractViolation |
| M15 | Empty nonterminal page | items=[], hasMore=true, next=A | Tiếp tục đúng API contract |
| M16 | data missing/null | SUCCESS+missing/null | ContractViolation |
| M17 | Business error | HTTP 200, code=SESSION_EXPIRED | Business/auth failure |
| M18 | null vs missing | JsonNode.get check | Hai trạng thái phân biệt |
| S01 | Add optional field | Extra watermark | Tolerant pass/strict fail theo policy |
| S02 | Required rename | items→records | Fail hoặc v2 adapter có chủ đích |
| S03 | Root shape change | object→array | Fail |
| S04 | Enum value mới | BACKORDERED | Unknown enum policy |
| S05 | Naming style | has_more vs hasMore | @JsonAlias/naming policy |
| S06 | Timezone change | UTC offset→local | Time semantics test |
| S07 | Currency unit change | major→minor unit | Business mapping regression |
| S08 | New envelope layer | data.result.items | Fail/explicit version mapping |
| S09 | Unknown field in old DTO | New optional property | Compatibility policy |
| S10 | Unsupported version | schema v3 cho v1 client | Fail with safe error/version |
| H01 | HTTP 200 JSON | Content-Type application/json | Decode |
| H02 | HTTP 200 HTML | text/html login page | Media type/contract failure |
| H03 | HTTP 204 | No Content | Endpoint contract behavior |
| H04 | HTTP 400/422 | Error DTO khác | Typed HTTP/client error |
| H05 | HTTP 429 | Retry-After | Throttling, bounded retry |
| H06 | HTTP 503 | Gateway HTML/error | Không decode success envelope |
| H07 | DNS/TLS/connect error | Không có status | Transport failure |
| H08 | Body truncated | Connection reset giữa JSON | Fail decode/transport |
| H09 | Slow body | Quá deadline | Timeout/cancellation, không empty |
| H10 | 503 rồi 200 | Hai HTTP responses | Đúng 2 attempts, 1 final success |
| H11 | Schema change rồi retry | 200 + required rename | Fail without retry storm |
| H12 | POST timeout | Remote action potentially committed | Unknown outcome/reconcile |
| H13 | Content-Length sai | Body thực quá giới hạn | Limit actual bytes |
| H14 | Huge JSON body | >response cap | BODY_TOO_LARGE, không OOM |
| H15 | Deep JSON | >max parser depth | Parser limit failure |
| H16 | Next link external | Host ngoài allowlist | SSRF protection, no request |
| H17 | Cross-tenant response | JSON đúng type, sai owner | Authorization violation |
| H18 | Cancellation | Body đang đọc/stream | Cleanup/cancel đúng |
| H19 | Stale Cookie/User token | Concurrent Alice/Bob | Không leak identity |
| H20 | No internet | Unit/adapter mock | Test chạy offline deterministic |

### 27.1. Bộ regression tối thiểu không được bỏ

Với một endpoint mới, tối thiểu nên có: **valid item fixture, valid empty fixture, missing required field, explicit null, wrong JSON shape, raw generic type detection, additive field, breaking rename, business error HTTP 200, HTTP 503 và transport failure**.

Với endpoint streaming/pagination, thêm **empty nonterminal, cursor cycle, maxPages, body size limit, cancellation**. Với POST side effects, thêm timeout sau request body và idempotency/reconciliation.

### 27.2. Test positive và negative phải cùng một data contract

Nếu positive fixture ở API v2, negative fixture phải thuộc schema v2 hoặc ghi rõ kiểm backward/forward compatibility. Đừng dùng success JSON v1 và error body v3 rồi coi failure là bằng chứng client sai.

## 28. Tình huống tổng hợp: Orders API thay đổi từ v1 sang v2

Một ứng dụng Java 21/Spring Boot 3.3 dùng `OrderRestAdapter` để đồng bộ Orders. Upstream phát hành v2 trong đêm.

### 28.1. V1 — Hợp đồng được hỗ trợ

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

- HTTP status 200 và JSON Content-Type.
- `ApiEnvelope<PageData<OrderDto>>`.
- `OrderDto` runtime element, amount BigDecimal 100.25.
- `hasMore=true` và `nextCursor="c-2"`.
- Adapter/Paginator gọi page tiếp theo cùng identity/filter/snapshot.
- Không kết luận scan complete chỉ vì trang đầu đã có data.

### 28.2. V2a — Thêm optional watermark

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

Nếu client được thiết kế tolerant với unknown optional fields, nó vẫn giải mã dữ liệu cũ chính xác. Nhưng test phải khẳng định `items` và `hasMore` vẫn bắt buộc; `@JsonIgnoreProperties(ignoreUnknown=true)` không cho phép missing required fields trở nên “hợp lệ”.

Nếu tổ chức dùng strict schema để phát hiện mọi field mới, expected có thể là fail và cần version coordination. **Chính sách compatibility phải được nêu rõ trong test names**, không thay đổi cho xanh CI.

### 28.3. V2b — Đổi tên items thành records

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

Nguy cơ:

1. Jackson tolerant bỏ qua `records`.
2. Java `PageData.items` thành `null`.
3. Code sai dùng `Optional.ofNullable(items).orElse(List.of())`.
4. Business tưởng Orders page rỗng và dừng.
5. Dữ liệu bị mất mà HTTP vẫn 200.

**Test đúng:** Expect `ContractViolation(MISSING_PAGE_ITEMS)`, không trả List.of(), không checkpoint cursor tiếp theo; nếu v2 được chấp thuận, tạo typed adapter/alias khi có bảo đảm ngữ nghĩa hoặc versioned DTO, rồi thêm fixtures positive/negative cho cả v1 và v2.

### 28.4. V2c — Đổi kiểu amount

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

Field `amount` từ JSON number thành object. Không thể giữ nguyên `BigDecimal amount` và mong có automatic coercion đúng. Cần contract version/DTO mới, test mapping ra domain money type và errors khi currency hoặc unit sai. V2c là breaking shape, không thể được sửa chỉ bằng unknown-field tolerance.

### 28.5. V2d — Thay đổi pagination semantics nhưng không đổi JSON schema

```text
page 1: items=[O-100], hasMore=true, next=A
page 2: items=[],      hasMore=true, next=B
page 3: items=[O-101], hasMore=false, next=null
```

Một loop dừng ở `items.isEmpty()` sẽ mất O-101. **Test không chỉ decode từng page**: phải chạy whole paginator với fake HTTP sequence và kiểm:

- Total pages fetched = 3.
- Items cuối gồm O-100 và O-101.
- Empty page 2 không làm EOF.
- Không request page 4.
- Không có duplicate checkpoint khi retry.
- Nếu hit maxPages trước EOF, operation incomplete, không success.

### 28.6. V2e — HTTP 200 nhưng authentication business error

```json
{
  "code":"SESSION_EXPIRED",
  "message":"Token expired",
  "data":null
}
```

Test expected typed auth/business failure; không tạo empty PageData rồi checkpoint. Nếu token refresh theo contract, phải giữ cùng verified principal/tenant và bounded attempts. Không dùng credential của user khác hoặc service admin để “thành công”.

### 28.7. Sơ đồ quyết định

```mermaid
flowchart TD
    A["HTTP exchange"] --> B{"HTTP status/media type hợp lệ?"}
    B -->|"Không"| X["HTTP/transport/media-type error"]
    B -->|"Có"| C{"JSON syntax và root shape đúng?"}
    C -->|"Không"| D["Decode failure"]
    C -->|"Có"| E{"Schema/version compatible?"}
    E -->|"Không"| F["Contract/version failure"]
    E -->|"Có"| G{"Required fields + invariants đúng?"}
    G -->|"Không"| H["ContractViolation"]
    G -->|"Có"| I{"Business code SUCCESS?"}
    I -->|"Không"| J["Business failure"]
    I -->|"Có"| K["Check ownership/scope"]
    K --> L["Map domain result; process/commit"]
```

HTTP client đáng tin phải kiểm đủ các cửa này; một test `assertEquals(200,status)` chỉ kiểm cửa đầu tiên.

## 29. Cách chẩn đoán regression khi test JSON bắt đầu fail

Khi CI vừa nhận fixture mới hoặc nâng Jackson/Spring, làm theo trình tự:

1. **Xác nhận endpoint/API version** của fixture, HTTP method, Content-Type và status.
2. **Xác nhận root shape** object hay array; đếm cấp `data/items/list/map`.
3. **Kiểm thông tin generic tại decoder boundary**: `TypeReference/JavaType/ParameterizedTypeReference` có đúng T?
4. **Xem actual runtime element type**: OrderDto hay LinkedHashMap?
5. **Kiểm missing vs null** bằng JsonNode hoặc schema validator.
6. **Kiểm unknown field policy** trên **production-configured ObjectMapper**.
7. **Kiểm Jackson module/naming strategy**, nhất là Java time, snake_case, enums, strict coercion.
8. **Kiểm schema version**: additive field hay required rename/type change?
9. **Kiểm value semantics**: amount unit, currency, timezone, owner, status meaning.
10. **Kiểm body bytes và Content-Type**: HTML login page, proxy error hoặc truncated JSON?
11. **Kiểm HTTP status path**: có bị ném exception trước JSON parse không?
12. **Kiểm retry policy**: schema mismatch có bị retry vô hạn không?
13. **Kiểm fallback**: code có nuốt exception thành List.of()/null không?
14. **Kiểm resource limits**: body vượt size cap, JSON depth, codec maxInMemorySize?
15. **Kiểm actual request count** từ mock server và security redaction.
16. **So sánh fixture trước/sau** có review version, không cập nhật golden tự động.
17. **Tạo negative regression fixture mới** cho schema bug vừa tìm được.
18. **Chỉ thay production adapter sau khi hiểu contract**, không sửa global mapper để che một upstream.

### 29.1. Triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân hay gặp |
|---|---|
| `LinkedHashMap cannot be cast` | Raw class, mất nested generic |
| `items=null` dù JSON nhìn có data | Wrong field name/nesting/case/DTO |
| `NullPointerException` ở business | Thiếu validation sau decode |
| HTTP 200 nhưng Spring codec fail | Content-Type hoặc root type sai |
| Success-empty sau 503 | Catch-all fallback sai |
| Test unit pass, RestClient fail | Mapper/codec config khác nhau |
| Test roundtrip pass, provider response fail | Fixtures tự sinh không phản ánh wire contract |
| Additive field làm fail | Strict unknown field policy |
| Amount 100 trở thành 1.00 | Currency unit/mapping semantics change |
| Date parse lỗi sau upgrade | Java Time Module/format/timezone |
| p99 tăng sau schema change | Decoder retries, fallback, body bloat hoặc pool wait |
| OOM khi một page quá lớn | Buffer/body/object graph không có cap |
| Token/PII trong logs | Raw body/header logging |
| Paginated sync mất item sau empty page | Sai stop predicate, không dùng next metadata |

## 30. Checklist kiểm thử JSON/generic/schema trước khi phát hành

- [ ] Đã xác định root JSON object/array đúng theo endpoint.
- [ ] Đã vẽ đủ nested structures: envelope, page, List, Map.
- [ ] Test `ApiEnvelope<PageData<OrderDto>>` dùng concrete type token.
- [ ] Test runtime element thật là `OrderDto`, không phải LinkedHashMap.
- [ ] Test nested List preserves group count/empty groups.
- [ ] Test Map values typed và dynamic keys được kiểm soát.
- [ ] Test data list rỗng thành công nếu contract cho phép.
- [ ] Test explicit null khác missing field bằng JsonNode/schema.
- [ ] Test missing required fields phải fail, không tự default.
- [ ] Test empty object/string sai khi API yêu cầu array.
- [ ] Test list chứa null và duplicate elements theo domain contract.
- [ ] Test Boolean metadata missing không bị coi false/EOF.
- [ ] Test `hasMore/nextCursor` cross-field invariants.
- [ ] Test item ID/amount/currency/owner validation.
- [ ] Test BigDecimal precision/range và numeric type coercion.
- [ ] Test timezone/ISO date/Jackson Java Time Module.
- [ ] Test enum unknown values theo policy đã chọn.
- [ ] Test unknown field strict/tolerant trên production mapper.
- [ ] Test naming strategy/@JsonProperty/@JsonAlias versions.
- [ ] Test additive schema field và breaking rename/type change.
- [ ] Test unsupported API version bị từ chối hoặc map rõ.
- [ ] Golden JSON fixtures độc lập, có nguồn và version.
- [ ] Không chỉ test encode→decode qua cùng ObjectMapper.
- [ ] Test RestClient `body(ParameterizedTypeReference)` qua mock.
- [ ] Test WebClient reactive bằng StepVerifier/subscription.
- [ ] Test JDK HttpClient status trước Jackson decode.
- [ ] Test 200 SUCCESS, 200 business error, 4xx/5xx error DTO.
- [ ] Test 204/no body và 200 zero-byte body.
- [ ] Test Content-Type sai, HTML login/gateway page.
- [ ] Test body JSON bị cắt/network reset.
- [ ] Test timeout/cancellation với cleanup.
- [ ] Test retry 503→200 đúng attempt count.
- [ ] Test schema mismatch không bị retry vô hạn.
- [ ] Test POST side effects với idempotency/unknown outcome.
- [ ] Test body byte cap trước buffer và Jackson depth/string constraints.
- [ ] Test no arbitrary polymorphic class loading.
- [ ] Test SSRF/redirect/nextLink origins và auth token scope.
- [ ] Test concurrent tenants/cookies không rò dữ liệu.
- [ ] Test error logs/traces không chứa PII/token.
- [ ] Test pagination empty nonterminal và maxPages/cycle guard.
- [ ] CI có fast unit tests, adapter mocks và provider contract gate.
- [ ] Có regression fixture khi phát hiện production bug.
- [ ] QA chuyên môn và provider verification là bước riêng sau khi tài liệu được viết.

## 31. Anti-pattern thường gặp

| Anti-pattern | Rủi ro | Thay bằng |
|---|---|---|
| Chỉ assert HTTP 200 | Miss schema/business errors | Validate DTO + contract |
| Dùng `ApiEnvelope.class` | `LinkedHashMap`, cast lỗi muộn | TypeReference/ParameterizedTypeReference |
| Dùng `List.class` | Items không typed | TypeReference<List<OrderDto>> |
| Cast unchecked để né lỗi | Không khôi phục runtime type | Decode đúng kiểu từ đầu |
| Test generic bằng list rỗng duy nhất | Không phát hiện Map elements | Fixture có ≥1 item |
| Test roundtrip cùng mapper | Che provider schema khác | Independent golden fixtures |
| Auto-convert null thành List.of | Che missing contract data | Explicit validation |
| Boolean primitive cho required hasMore | Missing thành false | Boolean + validation |
| Treat items=[] như EOF mọi API | Skip valid later pages | Theo next metadata |
| Không test group rỗng | Mất nested data semantics | Assert group count/empty |
| Map<String,Object> mọi nơi | Lỗi cast ở domain | Typed DTO, bounded dynamic regions |
| Unknown fields bị bỏ qua không validate required | Breaking rename thành silent null | Strict required validation |
| Reject mọi optional field mà không policy | Break additive compatibility | Chọn strict/tolerant công khai |
| Bật Jackson default typing rộng | Tăng deserialization attack surface | Concrete types/allowlist |
| Coerce string money thành number tùy ý | Sai precision/contract | Assert exact JSON number type |
| Dùng double cho tiền | Floating-point precision errors | BigDecimal theo contract |
| Chỉ test enum cũ | New enum làm NPE/null | Explicit unknown policy |
| Không đăng ký Java Time Module khi cần | Date parse fail khác production | Test production-managed mapper |
| Dùng fallback empty sau 503 | Mất data mà không báo lỗi | Typed HTTP/transport errors |
| Retry schema mismatch | Retry storm | Fail contract, report regression |
| POST retry với key mới | Double side effect | Idempotency + reconciliation |
| Buffer response không giới hạn | OOM | Bounded body bytes/parser |
| Test với production PII | Rò dữ liệu trong repo/CI | Synthetic fixtures |
| Cookie store dùng chung users | Cross-tenant leakage | Scoped session state |
| Arbitrary nextLink được gọi | SSRF/credential leak | Origin allowlist |
| Mỗi test cần Internet live | Flaky/slow CI | Mock local + separate provider verification |
| Mute failure bằng updated snapshot | Hợp thức hóa breaking change | Manual contract review |

## 32. Câu hỏi tự kiểm tra

1. Vì sao HTTP 200 không bảo đảm JSON data đúng contract?
2. Bốn cấp kiểm tra HTTP/JSON/type/business khác nhau thế nào?
3. Một test chỉ `assertNotNull(response)` bỏ sót lỗi gì?
4. `ApiEnvelope<PageData<OrderDto>>` đòi JSON root shape nào?
5. Vì sao `ApiEnvelope.class` có thể tạo LinkedHashMap?
6. Tại sao cast unchecked không sửa được runtime generic type?
7. Vì sao test generic bắt buộc nên có ít nhất một item?
8. `List<ApiEnvelope<T>>` khác `ApiEnvelope<List<T>>` ra sao?
9. `PageData<OrderDto>` khác `PageData<List<OrderDto>>` ở cấp List nào?
10. Với `data:[[],[order]]`, có bao nhiêu groups?
11. Flatten nested lists sớm làm mất thông tin gì?
12. JsonNode.get và JsonNode.path khác nhau với field missing thế nào?
13. `data:null` và thiếu `data` có giống nhau không?
14. `items:[]` khác `items:null` ra sao?
15. HTTP 204 khác HTTP 200 với body empty thế nào?
16. Vì sao Boolean hasMore thường thích hợp hơn boolean cho required metadata?
17. Điều gì xảy ra nếu `hasMore=true` nhưng nextCursor null?
18. Test nào bắt lỗi renaming items→records?
19. Thế nào là additive schema change?
20. Khi nào unknown field có thể được bỏ qua an toàn?
21. Strict `FAIL_ON_UNKNOWN_PROPERTIES` và tolerant policy cần test gì?
22. Vì sao @JsonAlias chỉ dùng khi semantics giống nhau?
23. Một JSON Schema validator có kiểm được phần tử runtime là OrderDto không?
24. Jackson TypeReference khác JavaType dùng ở đâu?
25. TypeReference<ApiEnvelope<T>> ở generic helper có thể sai vì sao?
26. Spring ParameterizedTypeReference dùng ở RestClient/WebClient API nào?
27. Vì sao MockRestServiceServer không chứng minh TLS handshake?
28. Vì sao WebClient Mono test phải subscribe?
29. bodyToFlux(OrderDto.class) có tự đọc data.items của envelope không?
30. Cần test gì khi WebClient nhận 204/no body?
31. JDK HttpClient có tự parse JSON thành DTO generic không?
32. Tại sao kiểm Content-Type quan trọng với HTML login page?
33. HTTP 422 có nên parse success envelope không?
34. Lỗi schema missing fields có nên retry như HTTP 503 không?
35. Vì sao không được catch mọi lỗi và trả List.of()?
36. Payment POST timeout sau gửi body có thể có remote outcome gì?
37. Vì sao kiểm byte cap sau ofString có thể quá muộn?
38. Parser maxNestingDepth có thay total items cap không?
39. Vì sao không bật arbitrary Jackson default typing cho JSON remote?
40. Test raw nextLink đến host ngoài allowlist bảo vệ điều gì?
41. Golden fixture độc lập khác roundtrip fixture thế nào?
42. Provider contract verification và consumer tests bổ trợ nhau ra sao?
43. Một version matrix nên gồm những tổ hợp consumer/provider nào?
44. Property-based test có thể tìm được những loại input nào?
45. Vì sao CI không được tự động approve golden fixture mới khi schema breaking?
46. Khi test local HTTP server, vì sao dùng ephemeral port và shutdown đúng?
47. Làm sao phân biệt false empty result với empty payload hợp lệ?
48. Cần kiểm những gì để ứng dụng không mất dữ liệu khi empty nonterminal page?
49. Vì sao dữ liệu đúng schema vẫn có thể sai authorization tenant?
50. Với một upstream mới, tối thiểu những positive/negative fixtures nào phải có?

## 33. Tài liệu và API tham khảo

Các tài liệu sau hỗ trợ việc triển khai kiểm thử cho **Java 21, Jackson 2.x, JUnit 5, Spring Framework 6.1 và Spring Boot 3.3**. Chúng mô tả thư viện; **provider contract thực tế mới quyết định** field required, nullability, naming, version và business semantics.

- **Jackson TypeReference:** [Jackson core TypeReference](https://www.javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/2.17.2/com/fasterxml/jackson/core/type/TypeReference.html) — mang generic type token, tránh raw Class.
- **Jackson ObjectMapper/JavaType:** [Jackson databind ObjectMapper](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/2.17.2/com/fasterxml/jackson/databind/ObjectMapper.html), [JavaType](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/2.17.2/com/fasterxml/jackson/databind/JavaType.html) — overload readValue và TypeFactory.
- **Jackson constraints:** [StreamReadConstraints](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/2.17.2/com/fasterxml/jackson/core/StreamReadConstraints.html) — maxNestingDepth và parser resource limits.
- **Spring Framework 6.1 RestClient:** [RestClient.ResponseSpec](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.ResponseSpec.html), [REST clients reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — body/toEntity generic overloads, status handling, converter behavior.
- **Spring Framework 6.1 WebClient:** [WebClient.ResponseSpec](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/WebClient.ResponseSpec.html), [Client body reference](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-body.html) — Mono/Flux decoding, generic type references.
- **Spring Core:** [ParameterizedTypeReference](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/core/ParameterizedTypeReference.html) — Spring generic type token, khác Jackson TypeReference.
- **Spring Test:** [MockRestServiceServer](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — RestClient/RestTemplate mock request/response.
- **JUnit 5:** [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — assertThrows, assertInstanceOf, @ParameterizedTest, @MethodSource.
- **Project Reactor:** [StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html) — test reactive emissions/errors/cancellation/virtual time.
- **Java SE 21:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html), [InputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/InputStream.html) — HTTP client và response streaming.
- **Spring Boot 3.3:** [Reference](https://docs.spring.io/spring-boot/3.3/reference/index.html) — Jackson auto-configuration, HTTP clients, test dependencies và profiles.
- **JSON Schema 2020-12:** [Specification](https://json-schema.org/specification) — required, type, items, additionalProperties, composition.
- **OpenAPI Specification 3.1:** [OAS 3.1](https://spec.openapis.org/oas/v3.1.0.html) — response schemas và media types trên từng HTTP status.
- **HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) — HTTP status, Content-Type, method semantics, Retry-After.
- **Problem Details:** [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) — error response format, chỉ áp khi API dùng contract này.

**Giới hạn:** Các code blocks là ví dụ giảng dạy, một số dùng helper/exception/fixture class cần có trong dự án và test dependencies phù hợp. Không chạy Gradle/JUnit, không truy cập repository khác, không triển khai Content QA của STEP 6 trong lượt viết Markdown này. Trước khi copy production code, kiểm Jackson version/module registration, RestClient/WebClient request factories, TLS/proxy/auth, API schema và test runner thực.

**Ghi nhớ:** **Test HTTP client không dừng ở HTTP 200 và JSON parse thành công.** Dùng fixture độc lập từ provider contract, giữ đầy đủ `ApiEnvelope<PageData<OrderDto>>` qua Jackson `TypeReference/JavaType` hoặc Spring `ParameterizedTypeReference`, assert runtime items thật là `OrderDto`, rồi validate field presence, nullable, empty, cross-field invariants và business status. Giữ các ca **missing vs explicit null vs empty list**, nested lists, additive schema fields, breaking rename/type changes, HTTP error shape, timeout và malformed body. Kiểm cả unit decoder lẫn HTTP adapter bằng mock server và JUnit, khóa compatibility expectations trong CI; khi upstream đổi schema, phải báo lỗi rõ hoặc version-aware mapping, không trả danh sách rỗng giả. Như vậy HTTP client vừa đọc đúng kiểu, vừa phát hiện thay đổi hợp đồng trước khi dữ liệu bị mất hoặc xử lý sai.
