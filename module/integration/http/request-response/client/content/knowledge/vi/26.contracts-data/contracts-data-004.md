# Generic response, envelope và danh sách lồng nhau

Một HTTP client nhận JSON hợp lệ và HTTP `200 OK` từ dịch vụ đối tác:

```json
{
  "code": "SUCCESS",
  "message": "OK",
  "requestId": "req-482",
  "data": {
    "items": [
      {"id": "o-101", "amount": 125000},
      {"id": "o-102", "amount": 87000}
    ],
    "nextCursor": null,
    "hasMore": false
  }
}
```

Developer khai báo `ApiEnvelope<PageData<OrderDto>>` nhưng giải mã bằng `ApiEnvelope.class`. Chương trình vẫn nhận được một `ApiEnvelope`; trường `data` thực tế có thể là `LinkedHashMap`, `items` là `ArrayList<LinkedHashMap>`. Khi code gọi `OrderDto order = result.data().items().get(0)`, nó có thể văng `ClassCastException` **sau khi HTTP request đã thành công**, có thể ở tầng nghiệp vụ xa nơi gọi HTTP.

Một dự án khác dùng `new ParameterizedTypeReference<List<OrderDto>>() {}` nhưng server lại trả một **object envelope chứa List**, không phải top-level JSON array; decoder báo lỗi mapping mặc dù tên kiểu con `OrderDto` đúng. Nhóm thứ ba giải mã được nhưng trả `data=[]` thành “thành công”, dù thực tế response là `code="TOKEN_EXPIRED"`. Các vấn đề này thuộc **hợp đồng dữ liệu giữa HTTP client và upstream**, không phải lỗi transport.

Bài thuộc chương **Hợp đồng và dữ liệu**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Mục tiêu là thiết kế HTTP client tin cậy cho tích hợp dịch vụ — từ URI, headers, HTTP status và body đến timeout/retry, quản lý kết nối, quan sát và kiểm thử mạng. Các ví dụ dùng **Java 21**, **Jackson 2.x**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **RestClient** và **WebClient**. Trọng tâm trực tiếp là **generic response, envelope, nested generic type và danh sách lồng nhau**.

**Kết luận định hướng:** Kiểu Java mong đợi phải mô tả **chính xác hình dạng JSON ở mọi cấp**, kể cả lớp bao `ApiEnvelope<...>`, object `PageData<...>`, `List<...>` và `Map<...>`. Khi decode, truyền **type token giữ nguyên generic parameters**, rồi kiểm chứng contract nghiệp vụ; đừng dùng raw `Class` hoặc ép kiểu không an toàn để che mất type information.

## 1. Bốn lớp hợp đồng cần phân biệt

Một lời gọi tích hợp dịch vụ đi qua ít nhất bốn lớp:

| Lớp | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| HTTP transport | Request có kết nối, TLS, timeout và nhận được response không? | `SSLHandshakeException`, socket timeout |
| HTTP protocol | Status, Content-Type, headers và body có theo HTTP semantics không? | `200 OK`, `429 Too Many Requests` |
| Serialization/schema | JSON object/array và các field có map đúng Java types không? | `ApiEnvelope<PageData<OrderDto>>` |
| Business contract | Response có thành công nghiệp vụ và thuộc đúng request/user không? | `code=SUCCESS`, `requestId`, `hasMore=false` |

**HTTP 200 không tự bảo đảm nghiệp vụ thành công.** Ngược lại HTTP 404/409/422 đôi khi có error envelope **khác hẳn** DTO của luồng thành công. Do đó logic cần phân loại status/transport trước, parse shape thích hợp, validate envelope, rồi mới đưa dữ liệu tới domain.

### 1.1. Terminology

- **Envelope/wrapper:** JSON object bao dữ liệu, trạng thái hoặc metadata; ví dụ `{"code":"SUCCESS","data":...}`.
- **Payload:** giá trị dưới `data`, `result`, `payload` hoặc một tên khác do API định nghĩa.
- **Generic response:** Java kiểu `ApiEnvelope<T>`, cho phép một lớp response mang payload nhiều kiểu.
- **Nested generic:** cấu trúc như `ApiEnvelope<PageData<List<OrderDto>>>`.
- **Nested list:** danh sách chứa danh sách, ví dụ `List<List<OrderDto>>`; khác danh sách phẳng `List<OrderDto>`.
- **Type erasure:** Java không giữ đủ generic argument khi chỉ truyền `List.class` hoặc `ApiEnvelope.class` ở runtime.
- **Type token:** đối tượng mang biểu diễn đầy đủ `Type`, như Jackson `TypeReference<T>` hoặc Spring `ParameterizedTypeReference<T>`.
- **Codec/message converter:** lớp chuyển bytes JSON thành Java object hoặc ngược lại; không phải hệ thống tự xác minh logic nghiệp vụ.
- **Contract validation:** kiểm tra schema/business invariants sau deserialize; ví dụ `hasMore=true` phải có `nextCursor` theo hợp đồng API.

## 2. Nhìn JSON shape trước khi chọn Java type

HTTP response có thể là những hình dạng hoàn toàn khác nhau.

### 2.1. Top-level JSON array

```json
[
  {"id":"o-1","amount":1000},
  {"id":"o-2","amount":2000}
]
```

Kiểu đích hợp lý: `List<OrderDto>`.

Không dùng `ApiEnvelope<List<OrderDto>>` nếu server **không** có object wrapper.

### 2.2. Envelope chứa trực tiếp danh sách

```json
{
  "code": "SUCCESS",
  "data": [
    {"id":"o-1","amount":1000},
    {"id":"o-2","amount":2000}
  ]
}
```

Kiểu đích: `ApiEnvelope<List<OrderDto>>`. Lớp ngoài là JSON object; `data` là JSON array.

### 2.3. Envelope chứa object phân trang

```json
{
  "code": "SUCCESS",
  "data": {
    "items": [
      {"id":"o-1","amount":1000},
      {"id":"o-2","amount":2000}
    ],
    "hasMore": true,
    "nextCursor": "cursor-2"
  }
}
```

Kiểu đích: `ApiEnvelope<PageData<OrderDto>>`, giả sử `PageData<T>` định nghĩa `List<T> items`.

Đây **không phải** `ApiEnvelope<PageData<List<OrderDto>>>`. Kiểu thứ hai khiến `items` trở thành **List<List<OrderDto>>** — nghĩa là mỗi phần tử của items cũng phải là một JSON array.

### 2.4. Envelope chứa các nhóm (danh sách lồng nhau)

```json
{
  "code": "SUCCESS",
  "data": [
    [
      {"id":"o-1","amount":1000},
      {"id":"o-2","amount":2000}
    ],
    [
      {"id":"o-3","amount":3000}
    ]
  ]
}
```

Kiểu đích: `ApiEnvelope<List<List<OrderDto>>>`.

Không ép thành `ApiEnvelope<List<OrderDto>>`. JSON array cấp hai có ý nghĩa nhóm/batch và phải được giữ trong model hoặc flatten có chủ đích **sau** khi validate contract.

### 2.5. Envelope chứa map từ region sang danh sách

```json
{
  "code": "SUCCESS",
  "data": {
    "north": [{"id":"o-1","amount":1000}],
    "south": [{"id":"o-2","amount":2000}]
  }
}
```

Kiểu đích: `ApiEnvelope<Map<String, List<OrderDto>>>`. Key `north/south` là keys động của map, không phải field `items` trong PageData.

### 2.6. Bảng đối chiếu shape/Java type

| JSON tại root | JSON trong data | Java target |
|---|---|---|
| `[...]` | Không có wrapper | `List<OrderDto>` |
| `{code,data}` | `{id,...}` | `ApiEnvelope<OrderDto>` |
| `{code,data}` | `[...]` | `ApiEnvelope<List<OrderDto>>` |
| `{code,data}` | `{items:[...],hasMore}` | `ApiEnvelope<PageData<OrderDto>>` |
| `{code,data}` | `[[...],[...]]` | `ApiEnvelope<List<List<OrderDto>>>` |
| `{code,data}` | `{north:[...],south:[...]}` | `ApiEnvelope<Map<String,List<OrderDto>>>` |
| `{code,data}` | `{items:[[...]],hasMore}` | `ApiEnvelope<PageData<List<OrderDto>>>` |
| `{data:{result:{...}}}` | Wrapper thêm cấp | Model có wrapper tương ứng, không bỏ qua cấp |

### 2.7. Sơ đồ ánh xạ nhiều lớp

```mermaid
flowchart TD
    A["HTTP 200 + application/json"] --> B["Root JSON object"]
    B --> C["ApiEnvelope<T>"]
    C --> D{"T là gì theo JSON?"}
    D -->|"Object order"| E["OrderDto"]
    D -->|"Array orders"| F["List<OrderDto>"]
    D -->|"Page object"| G["PageData<OrderDto>"]
    D -->|"Array of arrays"| H["List<List<OrderDto>>"]
    D -->|"Map group→orders"| I["Map<String,List<OrderDto>>"]
    G --> J["items: List<OrderDto>"]
    G --> K["hasMore, nextCursor"]
```

**Quy tắc:** Vẽ cây JSON và thay mỗi node object/array thành một Java type đúng cấp. Đừng suy generic từ tên endpoint hoặc tên biến `data`.

## 3. Mô hình Java 21 cho envelope và page DTO

Records là một lựa chọn ngắn gọn cho DTO immutable, hợp với Jackson trong ứng dụng Spring Boot 3.3 được cấu hình đúng.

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
        String nextCursor,
        Integer totalPages) {}
```

Hệ thống thực tế có thể có thêm `traceId`, `errors`, `timestamp`, `meta`. Không thêm field vì “API thường có”; lấy schema thực làm nguồn chân lý.

### 3.1. Tại sao dùng BigDecimal thay double cho tiền?

`double` là floating-point nhị phân, có thể không biểu diễn chính xác giá trị thập phân. Trong ví dụ orders/payments, dùng `BigDecimal` cho số tiền nếu contract mô tả decimal currency amount, kết hợp quy tắc scale/rounding/currency. JSON number rất lớn có thể vượt `long`; chọn kiểu theo biên dữ liệu thực.

### 3.2. Boolean thay boolean cho metadata bắt buộc

`boolean hasMore` khi JSON thiếu field có thể bị deserialize thành `false` mặc định trong một số cấu hình, làm client tưởng EOF. `Boolean hasMore` cho phép phát hiện `null`/missing ở bước validation:

```java
if (page.hasMore() == null) {
    throw new ContractViolation(
            "Missing hasMore on paginated response");
}
```

Tương tự `Integer totalPages` giúp phân biệt missing với 0. Nhưng chỉ đổi wrapper type **không phân biệt được missing với explicit JSON null**; nếu contract cần phân biệt, cần kiểm tra presence ở JSON tree/schema hoặc custom deserializer.

### 3.3. Immutable không tự tương đương dữ liệu hợp lệ

Record giúp API rõ ràng, nhưng Jackson có thể tạo:

```java
new PageData<OrderDto>(
        null, null, "cursor-X", -1);
```

Do đó phải xác minh:

- `items != null` nếu schema yêu cầu.
- Không có phần tử null nếu contract cấm.
- `hasMore != null` và next cursor nhất quán.
- `totalPages>=0` khi có.
- `OrderDto.id` không blank; `amount` trong range hợp lệ.
- `requestId` nếu bắt buộc phải hiện diện và có định dạng phù hợp.

Không chỉ dựa vào Java generic compiler để đảm bảo JSON contract.

## 4. Type erasure: nguyên nhân `LinkedHashMap cannot be cast`

Ở Java:

```java
List<OrderDto> orders;
List<String> names;
```

Hai danh sách trên đều có raw runtime class là `java.util.ArrayList`/`java.util.List`; generic argument chủ yếu tồn tại ở compile-time metadata, không nằm trong `List.class`.

### 4.1. Sai: giải mã raw ApiEnvelope.class

```java
ObjectMapper mapper = new ObjectMapper();

ApiEnvelope<?> response = mapper.readValue(
        json, ApiEnvelope.class);

// Thực tế data thường là Map (ví dụ LinkedHashMap),
// không phải PageData<OrderDto>.
Object rawData = response.data();
```

Khi tiếp tục ép kiểu:

```java
@SuppressWarnings("unchecked")
PageData<OrderDto> page =
        (PageData<OrderDto>) response.data();
// Có thể ClassCastException tại đây nếu data là Map.
```

Đối với nested collection, đôi khi cast List thành công vì raw List đúng nhưng lỗi chỉ xuất hiện **khi lấy element**:

```java
@SuppressWarnings("unchecked")
List<OrderDto> orders = (List<OrderDto>) rawList;

// orders thực chất có thể chứa LinkedHashMap.
// Sai chỉ phát hiện tại get(0), stream map hoặc use site.
OrderDto first = orders.get(0);
```

**Compiler warning không phải một bài kiểm thử decode.** Dùng type token đầy đủ thay vì raw cast.

### 4.2. Raw List.class cũng không giữ element type

```java
List<?> values = mapper.readValue(jsonArray, List.class);
// Với JSON array object, phần tử thường là LinkedHashMap.
```

`List.class` chỉ nói root là list. Không nói mỗi phần tử thuộc `OrderDto` hay một nested list. Với JSON scalar/string thì Jackson map primitive-like values theo runtime types tương ứng; không phải mọi element đều trở thành Map.

### 4.3. generic helper dễ tạo cảm giác an toàn giả

Sai hoặc dễ gây hiểu lầm:

```java
public <T> ApiEnvelope<T> decode(
        String json, ObjectMapper mapper) throws Exception {
    return mapper.readValue(
            json, new TypeReference<ApiEnvelope<T>>() {});
}
```

Trong method generic, `T` **vẫn chỉ là type variable ở runtime**; anonymous type token giữ biểu diễn `ApiEnvelope<T>`, không tự biết caller muốn `T=PageData<OrderDto>`. Jackson có thể resolve `T` thành Object và tạo Map/List. Đừng tưởng `new TypeReference<...>(){}` luôn cứu được type erasure nếu subtype chưa được đóng bằng concrete type.

**Giải pháp:** caller truyền `TypeReference<ApiEnvelope<PageData<OrderDto>>>` hoặc `JavaType`/`ParameterizedTypeReference` chứa concrete type; nếu viết helper generic, helper nhận type token/JavaType từ caller.

## 5. Jackson TypeReference: giải mã nested generics tĩnh

Jackson có `com.fasterxml.jackson.core.type.TypeReference<T>` để lưu thông tin generic trong anonymous subclass.

### 5.1. ApiEnvelope<PageData<OrderDto>>

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

TypeReference<ApiEnvelope<PageData<OrderDto>>> type =
        new TypeReference<>() {};

ApiEnvelope<PageData<OrderDto>> envelope =
        mapper.readValue(json, type);

PageData<OrderDto> page = envelope.data();
OrderDto first = page.items().get(0);
```

Ở đây type token có đủ cây:

```text
ApiEnvelope
  └── T = PageData
      └── T = OrderDto
          └── items = List<OrderDto>
```

Đây là lựa chọn phù hợp khi kiểu response **cố định lúc biên dịch**.

### 5.2. Envelope chứa List<OrderDto>

```java
TypeReference<ApiEnvelope<List<OrderDto>>> type =
        new TypeReference<>() {};

ApiEnvelope<List<OrderDto>> result =
        mapper.readValue(json, type);
```

Khác rõ với:

```java
TypeReference<List<ApiEnvelope<OrderDto>>> different =
        new TypeReference<>() {};
```

Cấu trúc thứ hai đòi top-level JSON array, với **mỗi element là một envelope**, thay vì một envelope duy nhất chứa list.

### 5.3. Nested List và Map

```java
TypeReference<ApiEnvelope<List<List<OrderDto>>>> nested =
        new TypeReference<>() {};

ApiEnvelope<List<List<OrderDto>>> groups =
        mapper.readValue(nestedJson, nested);

TypeReference<ApiEnvelope<Map<String, List<OrderDto>>>> mapped =
        new TypeReference<>() {};

ApiEnvelope<Map<String, List<OrderDto>>> byRegion =
        mapper.readValue(mapJson, mapped);
```

Cần import `java.util.List/Map` và chọn JSON input đúng shape. Nếu JSON `data` là object với field `batches` chứ không phải array, hãy tạo `BatchData<T>` record thay vì ép mọi thứ thành nested List.

## 6. Jackson JavaType: khi kiểu payload được chọn động

Khi một generic HTTP gateway nhận `Class<T> dtoClass` hoặc một `JavaType` của caller, `TypeFactory` giúp tạo loại nested generic **tại runtime**.

### 6.1. Tạo loại ApiEnvelope<PageData<OrderDto>>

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
```

`JavaType` giữ cây cấu trúc; `ApiEnvelope<?>` ở ví dụ cuối chủ ý không cung cấp static type đầy đủ, nhưng object runtime đã có payload đúng nếu mapping thành công. Khi cần API typed, helper có thể giữ `Class<T>` và return `ApiEnvelope<PageData<T>>` với xử lý generic đã xác minh thay vì ép raw tùy tiện.

### 6.2. Nested List ở runtime

```java
JavaType orderType = types.constructType(OrderDto.class);
JavaType orderList = types.constructCollectionType(
        List.class, orderType);
JavaType nestedLists = types.constructCollectionType(
        List.class, orderList);
JavaType envelope = types.constructParametricType(
        ApiEnvelope.class, nestedLists);

ApiEnvelope<?> output = mapper.readValue(json, envelope);
```

### 6.3. Map<String,List<OrderDto>>

```java
JavaType element = types.constructType(OrderDto.class);
JavaType listType = types.constructCollectionType(
        List.class, element);
JavaType mapType = types.constructMapType(
        Map.class, types.constructType(String.class), listType);

JavaType envelope = types.constructParametricType(
        ApiEnvelope.class, mapType);
```

Cần phân biệt các overload `constructCollectionType`, `constructMapType` và `constructParametricType` theo Jackson version đang dùng. Không dùng `Class.forName(payloadTypeFromRemote)` để tùy ý quyết định lớp được deserialize; đó vừa không giữ generic type đúng vừa mở rộng rủi ro bảo mật.

### 6.4. Helper generic nhận JavaType từ caller

```java
public static Object decodeEnvelope(
        ObjectMapper mapper,
        String json,
        JavaType payloadType) throws IOException {

    JavaType envelopeType = mapper.getTypeFactory()
            .constructParametricType(
                    ApiEnvelope.class, payloadType);

    return mapper.readValue(json, envelopeType);
}
```

Return `Object` là chủ ý trong helper minh họa để **không nói dối static typing**. Trong production, có thể cung cấp overload nhận `TypeReference<ApiEnvelope<T>>` và trả `ApiEnvelope<T>`, hoặc một codec abstraction giữ type token xuyên suốt, tránh API phải cast unchecked.

**Ghi nhớ cho hai thư viện:** Jackson `TypeReference` và Spring `ParameterizedTypeReference` đều là type tokens, nhưng **không cùng class**; `JavaType` là type model riêng Jackson. Chọn đúng API cho tầng đang dùng.

## 7. JDK HttpClient Java 21: HTTP response và Jackson là hai bước riêng

JDK `java.net.http.HttpClient` xử lý HTTP nhưng **không tự chuyển JSON thành generic Java DTO**. Ta cần lấy response body bằng `BodyHandler` thích hợp, sau đó đưa dữ liệu cho Jackson.

### 7.1. JSON page nhỏ: ofString + TypeReference

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;

public final class OrderJdkGateway {
    private static final TypeReference<
            ApiEnvelope<PageData<OrderDto>>> ORDER_PAGE_TYPE =
            new TypeReference<>() {};

    private final HttpClient http;
    private final ObjectMapper mapper;

    public OrderJdkGateway(HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    public PageData<OrderDto> firstPage() throws Exception {
        HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://orders.partner.example/v1/orders"))
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new UpstreamHttpFailure(response.statusCode());
        }

        ApiEnvelope<PageData<OrderDto>> envelope =
                mapper.readValue(
                        response.body(), ORDER_PAGE_TYPE);

        return EnvelopeValidator.requirePage(envelope);
    }
}
```

`UpstreamHttpFailure` và `EnvelopeValidator` là các thành phần ứng dụng tự định nghĩa; bài xây dựng một validator ở phần sau. Ví dụ JDK nên chú ý:

- **HTTP status** phải được xác minh trước khi coi body là success envelope.
- `BodyHandlers.ofString()` có thể **buffer toàn body**, phù hợp JSON có kích thước giới hạn, không phù hợp file hoặc response tùy ý GB.
- `timeout` của request **không thay thế** một overall deadline gồm toàn bộ pagination/retry/processing.
- Nếu server trả 204/empty body nhưng contract đòi envelope, đó có thể là contract error.
- Content-Type cần đúng `application/json` hoặc media type đã ký kết; body chứa HTML 502 từ gateway không phải JSON.
- Raw exception không nên in URL/query/Authorization/Cookie hoặc body chứa PII.
- `HttpClient` có thể được tái sử dụng; đừng xây mới pool cho mỗi page/request.
- JSON body có thể chứa trường được đặt bởi tenant khác; validate owner/authorization riêng.

### 7.2. Kiểm soát response size trước khi deserialize

`HttpResponse.BodyHandlers.ofByteArray()` hoặc `ofString()` đã gom body trước khi `ObjectMapper` xử lý. Chỉ kiểm `response.body().length()` **sau đó** có thể quá muộn nếu server gửi payload khổng lồ.

Với response không tin cậy, cần một body handler/subscriber có size cap, hoặc xử lý qua bounded `InputStream`. Ví dụ ý tưởng:

```java
HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream input = response.body()) {
    if (response.statusCode() != 200) {
        throw new UpstreamHttpFailure(response.statusCode());
    }

    // LimitedInputStream là helper ứng dụng phải triển khai
    // hoặc dùng thư viện tương đương và kiểm đúng cap.
    InputStream limited = new LimitedInputStream(
            input, 2L * 1024 * 1024);

    ApiEnvelope<PageData<OrderDto>> envelope =
            mapper.readValue(limited, ORDER_PAGE_TYPE);

    return EnvelopeValidator.requirePage(envelope);
}
```

Ở đây `LimitedInputStream` là pseudocode/helper ứng dụng, **không phải class chuẩn của JDK**. Implementation phải ném lỗi khi vượt giới hạn, không âm thầm trả EOF giả ở byte thứ 2 MiB; nếu cắt im lặng có thể khiến parser hiểu JSON đã hoàn chỉnh hoặc bỏ sót trailing content. JDK `ofInputStream()` yêu cầu caller đọc hết hoặc đóng stream; try-with-resources xử lý đóng trên mọi nhánh.

### 7.3. Không đồng nhất transport failure, decode failure và business failure

| Lỗi | Thời điểm | Ví dụ |
|---|---|---|
| Transport | Chưa có response hợp lệ | DNS, TLS handshake, connect timeout |
| HTTP | Đã nhận response status lỗi | 401, 429, 503 |
| Decode | Body không khớp kiểu/JSON syntax | Root array thay vì object, String thay vì BigDecimal |
| Contract | DTO đã decode nhưng fields vô nghĩa | `code=SUCCESS` mà `data=null` |
| Business | Envelope báo ứng dụng không thành công | `code=TOKEN_EXPIRED` trong HTTP 200 |

Retry policy cũng phải phân biệt các nhóm này; lỗi mapping schema thông thường không thể chữa bằng retry network liên tiếp.

## 8. Spring RestClient 6.1: ParameterizedTypeReference đúng tại biên HTTP

Spring `RestClient.ResponseSpec` có overload:

- `body(Class<T>)` và `body(ParameterizedTypeReference<T>)`.
- `toEntity(Class<T>)` và `toEntity(ParameterizedTypeReference<T>)`.

Khi response chứa generic envelope, dùng overload **ParameterizedTypeReference**, không dùng `ApiEnvelope.class`.

### 8.1. Đọc ApiEnvelope<PageData<OrderDto>>

```java
import java.util.Objects;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public final class PartnerOrderRestGateway {
    private static final ParameterizedTypeReference<
            ApiEnvelope<PageData<OrderDto>>> ORDER_PAGE_TYPE =
            new ParameterizedTypeReference<>() {};

    private final RestClient client;

    public PartnerOrderRestGateway(RestClient client) {
        this.client = client;
    }

    public PageData<OrderDto> getFirstPage() {
        ApiEnvelope<PageData<OrderDto>> envelope =
                client.get()
                        .uri("/v1/orders?limit=100")
                        .accept(org.springframework.http.MediaType.APPLICATION_JSON)
                        .retrieve()
                        .body(ORDER_PAGE_TYPE);

        return EnvelopeValidator.requirePage(envelope);
    }

    public ResponseEntity<ApiEnvelope<PageData<OrderDto>>> 
            getFirstPageWithHeaders() {
        return client.get()
                .uri("/v1/orders?limit=100")
                .retrieve()
                .toEntity(ORDER_PAGE_TYPE);
    }
}
```

Mẫu giả định `RestClient` có `baseUrl("https://orders.partner.example")` và `EnvelopeValidator` tự viết. Để dùng response headers/status, `toEntity(...)` trả `ResponseEntity<T>`; kiểu generic vẫn được giữ. Với `body(...)`, contract cho phép trả `null` khi không có body, nên validator phải kiểm null.

### 8.2. Sai: body(ApiEnvelope.class) rồi cast generic

```java
ApiEnvelope raw = client.get()
        .uri("/v1/orders")
        .retrieve()
        .body(ApiEnvelope.class);

// Không sửa được kiểu ở runtime bằng cast không an toàn.
@SuppressWarnings("unchecked")
ApiEnvelope<PageData<OrderDto>> wrong =
        (ApiEnvelope<PageData<OrderDto>>) raw;
```

Cast trên có thể chạy do erasure, nhưng `data` vẫn là `LinkedHashMap`. Lỗi có thể nổ khi code truy cập `PageData` — xa nơi decode.

### 8.3. List lồng nhau qua RestClient

```java
private static final ParameterizedTypeReference<
        ApiEnvelope<List<List<OrderDto>>>> GROUPED_ORDERS_TYPE =
        new ParameterizedTypeReference<>() {};

ApiEnvelope<List<List<OrderDto>>> result =
        client.get()
                .uri("/v1/orders/groups")
                .retrieve()
                .body(GROUPED_ORDERS_TYPE);
```

Nếu JSON trả `data:{"groups":[...]}` thay vì `data:[[...]]`, kiểu trên **không đúng**. Đổi model thành `ApiEnvelope<GroupData<OrderDto>>`; generic token chỉ bảo toàn type, không tự sửa shape.

### 8.4. URI encoding và metadata phân trang

Với cursor chứa `+`, `/`, `=` hoặc ký tự Unicode, không nối raw string:

```java
ApiEnvelope<PageData<OrderDto>> response =
        client.get()
                .uri(builder -> builder
                        .path("/v1/orders")
                        .queryParam("limit", 100)
                        .queryParam("cursor", cursor)
                        .build())
                .retrieve()
                .body(ORDER_PAGE_TYPE);
```

Đoạn mẫu giả định `cursor` nonnull; với trang đầu, tránh tự thêm query param null, hoặc dùng builder condition theo contract. URI template/URI builder phải thực hiện encoding theo chính sách đúng của server. Ngoài decode generic, còn phải validate `hasMore/nextCursor`, giới hạn pages và snapshot consistency.

### 8.5. HTTP error handlers không thay business validation

Theo mặc định, RestClient thường ném `RestClientResponseException` cho HTTP status >=400. Một response HTTP 200 với `ApiEnvelope(code="FAILED",data=null)` **không bị tự động chuyển thành exception**; phải validate business fields.

Nếu API trả lỗi với shape khác:

```json
{
  "error": {
    "code": "RATE_LIMIT",
    "detail": "Try later"
  }
}
```

Đừng ép error body vào `ApiEnvelope<PageData<OrderDto>>` và chờ generic DTO tự phân biệt. Hãy phân nhánh theo HTTP status và Content-Type, giải mã error DTO phù hợp trong giới hạn bytes.

## 9. Spring RestTemplate và HTTP Interface: giữ type ở chữ ký

### 9.1. RestTemplate exchange(ParameterizedTypeReference)

Trong codebase legacy Spring RestTemplate, tránh:

```java
// Không giữ generic arguments:
ApiEnvelope body = restTemplate.getForObject(
        url, ApiEnvelope.class);
```

Thay bằng `exchange(...)` có type token:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<
        ApiEnvelope<PageData<OrderDto>>> type =
        new ParameterizedTypeReference<>() {};

ResponseEntity<ApiEnvelope<PageData<OrderDto>>> response =
        restTemplate.exchange(
                "https://orders.partner.example/v1/orders",
                HttpMethod.GET,
                null,
                type);

ApiEnvelope<PageData<OrderDto>> envelope =
        response.getBody();
```

Không dựng `RestTemplate` mỗi lần gọi; tái sử dụng cấu hình request factory/timeouts theo application.

### 9.2. HTTP Interface khai báo kiểu concrete

Một Spring HTTP Interface có thể khai báo:

```java
import org.springframework.web.service.annotation.GetExchange;

public interface OrderPartnerApi {
    @GetExchange("/v1/orders")
    ApiEnvelope<PageData<OrderDto>> orders();
}
```

Proxy adapter (RestClient/WebClient) có thể dựa vào generic return type của method để đọc đúng cấu trúc, miễn codec/converter và signature được cấu hình phù hợp. **Giữ concrete nested type trong method contract**. Nếu interface method trả raw `ApiEnvelope` hoặc `Object`, type information không tự xuất hiện khi chạy.

Nếu method generic kiểu `<T> ApiEnvelope<T> fetch(...)` nhưng runtime không truyền type token cụ thể, proxy cũng không thể đoán payload type từ một tham số nghiệp vụ như string `"orders"`.

### 9.3. ResponseEntity<T> không giống ApiEnvelope<T>

Hai wrapper có vai trò khác nhau:

| Wrapper | Thuộc tầng | Chứa |
|---|---|---|
| `ResponseEntity<T>` | Spring HTTP | HTTP status, headers, body T |
| `ApiEnvelope<T>` | Hợp đồng ứng dụng/đối tác | code, message, data, requestId |
| `PageData<T>` | Hợp đồng pagination | items, nextCursor, hasMore |
| `Mono<T>` / `Flux<T>` | Reactive delivery | Một hoặc nhiều signals/items |

Có thể có cấu trúc `ResponseEntity<ApiEnvelope<PageData<OrderDto>>>`, nhưng không nên nhầm HTTP status `response.getStatusCode()` với business status `response.getBody().code()`.

## 10. Spring WebClient: bodyToMono với generic type toàn phần

WebClient có thể decode response qua `bodyToMono(ParameterizedTypeReference<T>)` hoặc `bodyToFlux(ParameterizedTypeReference<T>)`, tùy **hình dạng root** và cách stream.

### 10.1. Envelope + page

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class PartnerOrderReactiveGateway {
    private static final ParameterizedTypeReference<
            ApiEnvelope<PageData<OrderDto>>> PAGE_TYPE =
            new ParameterizedTypeReference<>() {};

    private final WebClient webClient;

    public PartnerOrderReactiveGateway(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<PageData<OrderDto>> getPage() {
        return webClient.get()
                .uri("/v1/orders?limit=100")
                .retrieve()
                .bodyToMono(PAGE_TYPE)
                .switchIfEmpty(Mono.error(
                        new ContractViolation(
                                "Expected envelope body")))
                .map(EnvelopeValidator::requirePage);
    }
}
```

`ContractViolation`, `EnvelopeValidator` là ứng dụng tự định nghĩa. `switchIfEmpty` có ích vì `Mono.empty()` có thể tượng trưng response không có body; **không được nhầm Mono.empty với envelope có data=[]**.

### 10.2. Khi root là JSON array thật

```json
[
  {"id":"o-1","amount":1000,"currency":"VND"},
  {"id":"o-2","amount":2000,"currency":"VND"}
]
```

Nếu server trả **top-level array**, các lựa chọn là:

```java
Mono<List<OrderDto>> all =
        webClient.get()
                .uri("/v1/orders")
                .retrieve()
                .bodyToMono(
                    new ParameterizedTypeReference<List<OrderDto>>() {});

Flux<OrderDto> elements =
        webClient.get()
                .uri("/v1/orders")
                .retrieve()
                .bodyToFlux(OrderDto.class);
```

`bodyToFlux(OrderDto.class)` có thể phát các top-level array elements dần, tùy decoder. `bodyToMono(List<OrderDto>)` cần materialize danh sách. Với array rất lớn, chọn streaming/NDJSON hoặc pagination theo contract, không tăng memory limit mù quáng.

### 10.3. Nếu root là envelope thì không thể bodyToFlux(OrderDto.class) trực tiếp

Với JSON:

```json
{
  "code": "SUCCESS",
  "data": [
    {"id":"o-1","amount":1000,"currency":"VND"}
  ]
}
```

`bodyToFlux(OrderDto.class)` không thể tự nhảy vào field `data` như một JSONPath expression. Decode envelope trước:

```java
Flux<OrderDto> orders = webClient.get()
        .uri("/v1/orders")
        .retrieve()
        .bodyToMono(
            new ParameterizedTypeReference<
                ApiEnvelope<List<OrderDto>>>() {})
        .switchIfEmpty(Mono.error(
            new ContractViolation("Missing envelope")))
        .map(EnvelopeValidator::requireOrderList)
        .flatMapMany(Flux::fromIterable);
```

**Lưu ý memory:** Cách này materialize cả `data` list trước khi phát items. `flatMapMany(Flux::fromIterable)` không biến việc decode một envelope array lớn thành streaming bytes. Nếu response quá lớn, yêu cầu API phân trang hoặc cung cấp NDJSON/SSE, hoặc dùng custom streaming parser hiểu envelope boundary với kiểm soát memory.

### 10.4. Error path với exchangeToMono

```java
Mono<ApiEnvelope<PageData<OrderDto>>> result =
        webClient.get()
                .uri("/v1/orders")
                .exchangeToMono(response -> {
                    if (!response.statusCode().is2xxSuccessful()) {
                        int status = response.statusCode().value();
                        return response.releaseBody()
                                .then(Mono.error(
                                    new UpstreamHttpFailure(status)));
                    }
                    return response.bodyToMono(PAGE_TYPE)
                            .switchIfEmpty(Mono.error(
                                new ContractViolation(
                                    "Missing success body")));
                });
```

Cách trên chủ động bỏ error body, thích hợp khi không cần mã lỗi chi tiết; nếu cần parse error response, hãy dùng **error type riêng** và đặt giới hạn kích thước. Không đọc full error body vô hạn chỉ để log. `exchangeToMono` trả về publisher gắn lifecycle response; không giữ `ClientResponse` hoặc DataBuffer ngoài scope.

## 11. Mono, Flux, List<T> và PageData<T> không thể hoán đổi

Xét bốn kiểu:

- `Mono<ApiEnvelope<List<OrderDto>>>`: một response body, bên trong có list; thường aggregate list.
- `Flux<OrderDto>`: nhiều elements được phát dần, không tự có envelope metadata.
- `Mono<ApiEnvelope<PageData<OrderDto>>>`: một envelope chứa page với items và cursor.
- `Flux<ApiEnvelope<PageData<OrderDto>>>`: nhiều **HTTP/page-level envelopes** trong chuỗi, thường do application orchestrate từng request.

Chỉ vì chọn `Flux` không có nghĩa server root JSON thay đổi. Một HTTP response root object phải được decode theo root object trước; để stream `data.items` từ một JSON envelope cực lớn, cần format/parser phù hợp hoặc đổi API contract.

### 11.1. Memory và codec limits

Trong Spring Framework 6.1, nhiều default codecs có giới hạn buffering (thường 256 KiB mặc định cho một số aggregate/decode paths). `DataBufferLimitException` có thể là **lỗi cục bộ của decoder**, không phải HTTP 413 từ server.

Cấu hình WebClient ví dụ cho response JSON page nhỏ nhưng >256 KiB:

```java
WebClient client = WebClient.builder()
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(2 * 1024 * 1024))
        .build();
```

Không tăng maxInMemorySize thành vài GB để “chữa” phân trang sai. Hãy giới hạn per-page payload, item count, total pages, total items và sử dụng streaming sinks khi cần. Một nested `List<List<OrderDto>>` có thể có hàng triệu elements dù mã Java chỉ gọn một dòng.

### 11.2. Reactive error không phải Empty List

`Mono.empty()` nghĩa là publisher không phát value. `Mono.just(new ApiEnvelope<>(..., List.of(), ...))` nghĩa là **có envelope với list rỗng**. `Mono.error(...)` nghĩa là có lỗi.

Nếu code làm:

```java
.onErrorResume(ex ->
        Mono.just(new ApiEnvelope<>(
                "SUCCESS", "fallback",
                List.<OrderDto>of(), "fallback")))
```

nó đang biến network/codec/business errors thành dữ liệu thành công giả. Chỉ được fallback khi business contract **chính thức chấp nhận** dữ liệu mặc định và response phải ghi provenance/fallback status, không gắn code SUCCESS giả.

## 12. Envelope business status phải được validate độc lập

Một API có thể trả:

```json
{
  "code": "SESSION_EXPIRED",
  "message": "Please login again",
  "requestId": "req-912",
  "data": null
}
```

Ngay cả nếu HTTP status là 200, caller **không** được dùng `data` như thể hợp lệ.

Một lớp validation minh họa:

```java
import java.util.List;

public final class EnvelopeValidator {
    private EnvelopeValidator() {}

    public static PageData<OrderDto> requirePage(
            ApiEnvelope<PageData<OrderDto>> envelope) {

        if (envelope == null) {
            throw new ContractViolation(
                    "Response envelope is absent");
        }
        if (!"SUCCESS".equals(envelope.code())) {
            throw new UpstreamBusinessFailure(envelope.code());
        }

        PageData<OrderDto> page = envelope.data();
        if (page == null || page.items() == null) {
            throw new ContractViolation(
                    "Success page is missing items");
        }
        if (page.hasMore() == null) {
            throw new ContractViolation(
                    "Missing hasMore");
        }
        if (page.hasMore() &&
                (page.nextCursor() == null
                    || page.nextCursor().isBlank())) {
            throw new ContractViolation(
                    "hasMore=true without nextCursor");
        }
        if (!page.hasMore() &&
                page.nextCursor() != null) {
            throw new ContractViolation(
                    "Conflicting nextCursor at EOF");
        }
        if (page.totalPages() != null
                && page.totalPages() < 0) {
            throw new ContractViolation(
                    "totalPages cannot be negative");
        }
        if (page.items().stream().anyMatch(
                item -> item == null
                        || item.id() == null
                        || item.id().isBlank())) {
            throw new ContractViolation(
                    "Invalid order item");
        }
        return page;
    }

    public static List<OrderDto> requireOrderList(
            ApiEnvelope<List<OrderDto>> envelope) {

        if (envelope == null) {
            throw new ContractViolation("Missing envelope");
        }
        if (!"SUCCESS".equals(envelope.code())) {
            throw new UpstreamBusinessFailure(envelope.code());
        }
        if (envelope.data() == null) {
            throw new ContractViolation(
                    "Success data list is null");
        }
        return List.copyOf(envelope.data());
    }
}
```

`ContractViolation`/`UpstreamBusinessFailure` là exceptions ứng dụng tự định nghĩa; không in raw error message/data chứa bí mật từ upstream.

**Quan trọng:** Validator đặt `hasMore=false ⇒ nextCursor=null` là một **hợp đồng ví dụ**, không áp tùy tiện lên mọi API. Có API phát next token ngay cả khi flag false. Phải viết validation từ schema/hợp đồng đối tác cụ thể.

### 12.1. HTTP status và business code tạo hai trục lỗi

| HTTP | Envelope | Xử lý hợp lý |
|---|---|---|
| 200 | SUCCESS + data hợp lệ | Process |
| 200 | SUCCESS + data missing/null bất hợp lệ | ContractViolation |
| 200 | TOKEN_EXPIRED | Auth/session flow theo đúng identity |
| 200 | RATE_LIMITED | Retry nếu contract cho phép, có deadline |
| 201 | SUCCESS + entity | Process theo create contract |
| 204 | Body rỗng | Hợp lệ khi endpoint không yêu cầu envelope |
| 400/422 | Problem/Error DTO | Client validation/business error |
| 401/403 | Auth error | Không retry bằng credential user khác |
| 404 | Not found | Không biến thành data=[] trừ khi contract |
| 429 | Error envelope hoặc body khác | Rate limit, Retry-After |
| 500/502/503/504 | Gateway/server error | Retry có điều kiện và budget |

Nếu response chứa HTTP 200 + business error, không nhầm nó với HTTP 503 khi ghi metrics, exception hoặc retry. Giữ cả `http.status_code` lẫn `upstream.business_code`.

## 13. Phân biệt missing, null, empty array, empty object và no body

Những response sau **không tương đương**:

```json
{"code":"SUCCESS","data":[]}
```

```json
{"code":"SUCCESS","data":null}
```

```json
{"code":"SUCCESS"}
```

```json
{"code":"SUCCESS","data":{}}
```

```http
HTTP/1.1 204 No Content
```

### 13.1. Quy tắc cho từng trường hợp

| Dạng nhận được | Ý nghĩa JSON/HTTP | Điều phải làm |
|---|---|---|
| `data: []` | Danh sách hợp lệ nhưng không có elements | Có thể là success-empty nếu contract cho phép |
| `data: null` | Field tồn tại với giá trị JSON null | Kiểm tra nullable contract |
| Thiếu field `data` | Schema không gửi field | Phân biệt optional với contract error |
| `data: {}` | Empty object, **khác array** | Chỉ hợp lệ khi payload type là object phù hợp |
| `data: [[]]` | List gồm **một** list rỗng | Khác list ngoài rỗng `[]` |
| `data: [null]` | List có một element null | Validate nếu element null bị cấm |
| 204 No Content | HTTP response không có body | Không cố parse envelope bắt buộc |
| 200 với zero-byte body | HTTP thành công nhưng không có JSON | Có thể contract error |
| `data: ""` | Chuỗi rỗng, không phải list | Type mismatch nếu đang cần list |

### 13.2. Khi cần phân biệt missing với explicit null, kiểm JSON tree

Jackson map nhiều thuộc tính bị thiếu hoặc explicit null thành `null` của Java record. Nếu contract yêu cầu hai trạng thái khác nhau, kiểm tra trước khi chuyển sang DTO:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonNode root = mapper.readTree(json);

if (root == null || !root.isObject()) {
    throw new ContractViolation(
            "Expected a JSON object envelope");
}

JsonNode data = root.get("data");

if (data == null) {
    throw new ContractViolation(
            "Required field data is missing");
}
if (data.isNull()) {
    throw new ContractViolation(
            "data is present but null");
}
if (!data.isArray()) {
    throw new ContractViolation(
            "Expected data array");
}
```

Ở ví dụ này, mục tiêu là `ApiEnvelope<List<OrderDto>>`, nên `data` phải là array. Với `ApiEnvelope<PageData<OrderDto>>`, `data` phải là object. Nếu API cho phép `data=null` khi `code=NOT_FOUND`, cần phân nhánh business status **trước** khi yêu cầu payload nonnull.

**Đừng chuẩn hóa mọi null thành list rỗng** một cách âm thầm: có thể làm mất sự khác biệt giữa “không có dữ liệu” và “server trả sai contract”.

### 13.3. Collection empty không mặc định là EOF của pagination

Một `PageData<OrderDto>` có thể có `items=[]` nhưng `hasMore=true` với nextCursor hợp lệ. Phải đi tiếp nếu contract cho phép. Chỉ empty payload trong envelope không đủ chứng minh đã lấy hết pages.

### 13.4. Optional<T> không phải giải pháp tự động cho JSON missing

Có thể dùng `Optional<T>` trong domain APIs, nhưng Jackson cần module/cấu hình thích hợp cho Java 8 types; hơn nữa `Optional.empty()` vẫn có thể gộp missing với explicit null. Đối với DTO wire contract, nullable reference + validation hoặc `JsonNode` presence check thường rõ ràng hơn khi cần phân biệt chính xác.

## 14. Danh sách lồng nhau: bảo toàn group hay flatten có chủ đích

Một JSON array hai chiều:

```json
{
  "code": "SUCCESS",
  "data": [
    [{"id":"a","amount":10,"currency":"VND"}],
    [],
    [
      {"id":"b","amount":20,"currency":"VND"},
      {"id":"c","amount":30,"currency":"VND"}
    ]
  ]
}
```

Biểu diễn Java:

```java
ApiEnvelope<List<List<OrderDto>>> envelope = ...;

List<List<OrderDto>> groups = envelope.data();

// Có 3 groups, group thứ 2 rỗng.
int groupCount = groups.size();
int secondGroupSize = groups.get(1).size();
```

Nếu chuyển thành list phẳng:

```java
List<OrderDto> flattened = groups.stream()
        .flatMap(List::stream)
        .toList();
```

Kết quả có ba orders [a,b,c] nhưng **mất ranh giới ba groups** và cả thông tin group rỗng. Điều đó chỉ được chấp nhận khi domain contract không cần biết batch/region/category.

### 14.1. List<PageData<T>> khác PageData<List<T>>

Hai kiểu:

```java
ApiEnvelope<List<PageData<OrderDto>>> manyPages;
ApiEnvelope<PageData<List<OrderDto>>> pageOfGroups;
```

Hình dạng tương ứng:

```json
{
  "data": [
    {"items":[{"id":"a"}],"hasMore":true},
    {"items":[{"id":"b"}],"hasMore":false}
  ]
}
```

và:

```json
{
  "data": {
    "items": [
      [{"id":"a"}],
      [{"id":"b"}]
    ],
    "hasMore": false
  }
}
```

Ở ví dụ JSON giản lược, chỉ minh họa hình dạng và bỏ bớt fields. **Chúng không interchangeable.** Đọc kỹ vị trí dấu ngoặc `[]`/`{}` ở mọi cấp.

### 14.2. Prefer typed group object nếu nhóm có ý nghĩa nghiệp vụ

Nếu mỗi group có `warehouseId` hoặc `date`, không dùng `List<List<OrderDto>>` rồi suy nghĩa theo index.

```json
{
  "code": "SUCCESS",
  "data": {
    "groups": [
      {
        "warehouseId": "W1",
        "orders": [{"id":"a","amount":10,"currency":"VND"}]
      },
      {
        "warehouseId": "W2",
        "orders": []
      }
    ]
  }
}
```

Model rõ nghĩa hơn:

```java
public record WarehouseOrders<T>(
        String warehouseId,
        List<T> orders) {}

public record GroupedOrders<T>(
        List<WarehouseOrders<T>> groups) {}

// Kiểu đích:
ApiEnvelope<GroupedOrders<OrderDto>> typedResult;
```

Một nested list không nói group là gì; nếu JSON contract có metadata, hãy giữ metadata dưới dạng DTO.

### 14.3. List null, empty và thứ tự

- `data=[]`: 0 groups.
- `data=[[]]`: 1 group có 0 orders.
- `data=[null]`: 1 group null; validate theo contract.
- `data=[[],[]]`: 2 groups rỗng, có thể vẫn ý nghĩa theo vị trí.
- `data=[[a],[a]]`: duplicate item ở hai groups; không tự dedupe nếu domain cho phép.
- Thứ tự groups/items có thể quan trọng (priority, chronological batch); `Map`/`Set` không phải thay thế tùy ý.

Không gọi `Stream.flatMap(List::stream)` trên inner list có thể null trước khi validate; nó sẽ NPE. Lựa chọn biến null thành empty chỉ hợp lệ nếu contract quy định như vậy.

## 15. Map lồng List và field động: Map không phải response DTO chung

Với payload:

```json
{
  "code": "SUCCESS",
  "data": {
    "north": [
      {"id":"a","amount":10,"currency":"VND"}
    ],
    "south": []
  }
}
```

Kiểu đích:

```java
ApiEnvelope<Map<String, List<OrderDto>>> data =
        mapper.readValue(
            json,
            new TypeReference<
                ApiEnvelope<Map<String, List<OrderDto>>>>() {});
```

Nhưng với JSON:

```json
{
  "code": "SUCCESS",
  "data": {
    "groups": {
      "north": [{"id":"a","amount":10,"currency":"VND"}]
    },
    "totalCount": 1
  }
}
```

`data` không còn trực tiếp là Map vùng → list; nó có fields `groups` và `totalCount`. Nên tạo:

```java
public record GroupedMap<T>(
        Map<String, List<T>> groups,
        Integer totalCount) {}

// Kiểu đích:
ApiEnvelope<GroupedMap<OrderDto>> result;
```

### 15.1. Vì sao Map<String,Object> chỉ nên là vùng xử lý có kiểm soát?

```java
Map<String, Object> generic = mapper.readValue(
        json, new TypeReference<>() {});
```

Cách này có thể phù hợp cho JSON inspection, dynamic metadata hoặc compatibility layer, nhưng giá trị bên trong thường là `Map/List/String/Number` chứ không phải domain DTO. Lỗi sẽ dồn vào các casts thủ công. Với API có schema ổn định, sử dụng strongly typed DTO.

Nếu thực sự phải xử lý schema động:

1. Kiểm tra root/object/array và field types bằng `JsonNode`.
2. Giới hạn depth, size và số keys.
3. Chỉ convert các subtree có **schema/JavaType được allowlist**.
4. Trả lỗi chi tiết theo trường nhưng không log raw PII.
5. Không bật arbitrary polymorphic class deserialization từ dữ liệu remote.

### 15.2. Map key không phải dữ liệu đáng tin cho file path/metrics

Một key động có thể dài, chứa ký tự đặc biệt hoặc do người dùng upstream đặt. Không dùng thẳng làm local filename, SQL identifier hoặc metric label; giới hạn độ dài/charset/cardinality và authorize group ownership.

## 16. Hợp đồng lỗi có thể có shape khác envelope thành công

Đối tác có thể dùng success envelope:

```json
{
  "code":"SUCCESS",
  "data":{"items":[{"id":"o-1"}],"hasMore":false}
}
```

nhưng HTTP 422 trả:

```json
{
  "error": {
    "type": "VALIDATION_ERROR",
    "message": "Invalid filter",
    "violations": [
      {"field":"fromDate","reason":"must precede toDate"}
    ]
  }
}
```

Một số hệ thống lại dùng envelope thống nhất cho cả success/error, hoặc RFC 9457 Problem Details trên status 4xx/5xx. **Không tự giả định một kiểu response chung cho mọi status**.

### 16.1. Model success và error riêng

```java
import java.util.List;

public record FieldViolation(
        String field, String reason) {}

public record ErrorDetails(
        String type,
        String message,
        List<FieldViolation> violations) {}

public record ErrorEnvelope(ErrorDetails error) {}
```

Tầng HTTP phân nhánh theo status/Content-Type, sau đó decode typed error trong giới hạn kích thước. Với RestClient/RestTemplate/WebClient có error handlers riêng, dùng type phù hợp hoặc `exchange` callback khi cần status/body tùy biến; đừng đọc response hai lần mà không quản lý buffering và lifecycle.

### 16.2. Không biến HTTP exception thành empty generic payload

```java
// SAI:
try {
    return fetchPage();
} catch (Exception ex) {
    return new ApiEnvelope<>(
            "SUCCESS", "No data", List.of(), "fallback");
}
```

Nếu upstream timeout, TLS error, 503 hoặc invalid JSON, đó không phải “một trang rỗng”. Che lỗi khiến pagination kết thúc sớm và dữ liệu thiếu nhưng vẫn có vẻ thành công.

### 16.3. Phân loại typed failures

| Loại | Ví dụ | Retry policy gợi ý |
|---|---|---|
| TransportFailure | DNS, TCP reset, read timeout | Có thể retry safe GET theo deadline |
| HttpFailure | HTTP 429/503 | Retry có điều kiện, Retry-After |
| DecodeFailure | Malformed JSON, wrong root shape | Thường không retry mù |
| ContractViolation | SUCCESS nhưng data null/missing | Không biến thành empty |
| BusinessFailure | code=SESSION_EXPIRED | Refresh đúng user/tenant, có giới hạn |
| AuthorizationFailure | HTTP 401/403 | Không fallback sang user khác |
| DataSizeExceeded | Body/nesting/record quá lớn | Bảo vệ tài nguyên, fail closed |
| PartialProcessing | Đã ghi vài items rồi lỗi | Reconciliation/idempotency/checkpoint |

Một business code `RATE_LIMITED` trong HTTP 200 cần policy riêng; không hạ cấp thành HTTP 429 giả trong metrics. Giữ cả HTTP status thật và business code.

## 17. Schema evolution: thêm field không đồng nghĩa phá contract

API có thể từ:

```json
{"code":"SUCCESS","data":{"items":[],"hasMore":false}}
```

chuyển thành:

```json
{
  "code":"SUCCESS",
  "apiVersion":"v2",
  "data":{
    "items":[],
    "hasMore":false,
    "nextCursor":null,
    "watermark":"2026-12-11T10:00:00Z"
  }
}
```

Nếu v2 chỉ **thêm field optional**, client có thể forward-compatible; nhưng đổi `data` từ object sang array hoặc đổi `amount` number thành object là **breaking change** với mapping hiện tại.

### 17.1. @JsonProperty cho wire name khác Java name

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record SnakeCasePage<T>(
        @JsonProperty("items")
        List<T> items,

        @JsonProperty("has_more")
        Boolean hasMore,

        @JsonProperty("next_cursor")
        String nextCursor) {}
```

Khi API gửi snake_case, annotation hoặc naming strategy được cấu hình có thể ánh xạ vào Java record. Không chỉ rename field trong code mà quên kiểm JSON keys.

### 17.2. @JsonAlias dùng cho chuyển tiếp có chủ đích

```java
import com.fasterxml.jackson.annotation.JsonAlias;

public record VersionedPage<T>(
        List<T> items,

        @JsonAlias({"has_more", "hasNext"})
        Boolean hasMore,

        @JsonAlias({"next_cursor", "cursorNext"})
        String nextCursor) {}
```

Alias chỉ nên dùng khi hai tên thực sự **cùng semantics**. Nếu upstream đổi ý nghĩa của `hasNext`, một annotation không giải quyết khác biệt contract.

### 17.3. Unknown fields: strict hay tolerant?

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record CompatibleEnvelope<T>(
        String code, T data, String requestId) {}
```

Cho phép bỏ qua field mới ở một loại DTO, nhưng vẫn phải validate fields quan trọng. Bỏ qua mọi unknown fields có thể che typo của field trọng yếu nếu phía server âm thầm đổi tên; ví dụ `hasMore` biến thành `moreItems` khiến Boolean null và validator phải bắt lỗi.

Khi cần strict contract tests, kiểm `FAIL_ON_UNKNOWN_PROPERTIES` trong ObjectMapper thực tế. Jackson default và Spring Boot auto-configured mapper **không nhất thiết cùng hành vi**; đừng suy đoán từ mapper tự tạo.

### 17.4. Version-aware schema

Nếu hai API versions có shape khác nhau, lựa chọn:

- Dùng DTO và HTTP adapter riêng cho v1/v2.
- Dùng API version negotiated header hoặc path rõ ràng.
- Migrate bằng adapter sang một **domain model ổn định**.
- Dùng JSON schema validation ở boundary.
- Không thêm hàng chục `Object` fields chỉ để tránh định nghĩa version contract.

Hệ thống nên test backward/forward compatibility trên JSON fixtures thật và breaking changes. Không dùng type erasure, raw Map hoặc cast để làm ngơ sự khác biệt version.

### 17.5. Serialization round-trip không chứng minh tương thích upstream

Một unit test `mapper.writeValueAsString(dto)` rồi `readValue(...,type)` có thể pass vì cả encode/decode cùng cấu hình sai. Luôn có **contract fixtures độc lập** từ upstream hoặc mock server và negative cases, không chỉ round-trip DTO tự tạo.

## 18. Generic helper có giới hạn: truyền type token từ boundary

Một helper generic đúng nên **nhận type token từ caller**, không tự tạo `new TypeReference<ApiEnvelope<T>>(){}` với `T` chưa resolved.

### 18.1. Helper Jackson với TypeReference<T>

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.Objects;

public final class JsonDecoder {
    private final ObjectMapper mapper;

    public JsonDecoder(ObjectMapper mapper) {
        this.mapper = Objects.requireNonNull(mapper);
    }

    public <T> T decode(
            String json, TypeReference<T> type)
            throws IOException {

        Objects.requireNonNull(type);
        return mapper.readValue(json, type);
    }
}
```

Caller truyền **concrete nested type**:

```java
ApiEnvelope<PageData<OrderDto>> result =
        decoder.decode(
                json,
                new TypeReference<
                    ApiEnvelope<PageData<OrderDto>>>() {});
```

### 18.2. Helper Spring với ParameterizedTypeReference<T>

```java
import java.util.Objects;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.client.RestClient;

public final class GenericRestReader {
    private final RestClient client;

    public GenericRestReader(RestClient client) {
        this.client = client;
    }

    public <T> T get(
            String relativePath,
            ParameterizedTypeReference<T> type) {

        Objects.requireNonNull(type);
        return client.get()
                .uri(relativePath)
                .retrieve()
                .body(type);
    }
}
```

Caller:

```java
ApiEnvelope<PageData<OrderDto>> result =
        reader.get(
                "/v1/orders",
                new ParameterizedTypeReference<
                    ApiEnvelope<PageData<OrderDto>>>() {});
```

**Quan trọng:** ví dụ `relativePath` chỉ nên nhận một path thuộc route đã allowlist, không để user cung cấp arbitrary absolute URL dẫn tới SSRF. Helper chỉ giải quyết type retention, **không tự xử lý** HTTP errors, content size, business status, authorization và retry.

### 18.3. Vì sao không nên biến helper thành Object tùy ý?

```java
Object result = reader.get(
        path, new ParameterizedTypeReference<Object>() {});
```

Khi caller buộc phải cast sang DTO, đã bỏ mất mục tiêu type-safety. Dùng `T` cụ thể hoặc model động có validation. Nếu DTO khác nhau theo discriminator đáng tin, thiết kế sealed/named variant với allowlist thay vì mở rộng class loading theo input JSON.

## 19. Deserialization security: generic type không được giải quyết bằng default typing tùy tiện

Một anti-pattern khi thấy Map thay vì DTO là bật arbitrary polymorphic deserialization:

```java
// KHÔNG bật default typing rộng chỉ để sửa generic mapping!
// mapper.activateDefaultTyping(...);
```

Các cấu hình Jackson kiểu `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)` hoặc default typing dựa trên classname do remote JSON quyết định có thể mở rộng bề mặt tấn công đối với dữ liệu không tin cậy. Không lấy tên class từ field `payloadType` rồi gọi `Class.forName(...)` để deserialize loại tùy ý.

**Cách đúng:** giữ type token concrete `ApiEnvelope<PageData<OrderDto>>` hoặc registry của một tập DTO được allowlist theo endpoint/API version; nếu cần polymorphism, dùng discriminator và subtypes giới hạn được xem xét bảo mật.

### 19.1. Giới hạn parser và body

Một envelope có thể chứa nested arrays sâu hàng trăm nghìn cấp hoặc string cực lớn:

```json
{
  "code": "SUCCESS",
  "data": [[[[[[{"id":"o-1"}]]]]]]
}
```

Ví dụ nhỏ là hợp lệ về mặt JSON, nhưng độ sâu lớn hoặc list số lượng khổng lồ có thể gây tiêu thụ CPU/heap/stack. Đặt:

- Max HTTP body bytes thực tế (không chỉ Content-Length).
- Max decoded bytes nếu compression.
- Max JSON nesting depth/string length/number length khi thư viện hỗ trợ.
- Max number of list elements và map keys.
- Max pages, total items và overall deadline.
- Max error body preview, không log toàn raw JSON.
- Bounded concurrent HTTP calls, connection pool leases và retry attempts.

Với Jackson 2.17 trong nhiều cấu hình Spring Boot 3.3, có thể dùng `StreamReadConstraints` của Jackson core; kiểm phiên bản chính xác của dự án:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory jsonFactory = JsonFactory.builder()
        .streamReadConstraints(
                StreamReadConstraints.builder()
                        .maxNestingDepth(100)
                        .maxStringLength(1_000_000)
                        .build())
        .build();

ObjectMapper boundedMapper = new ObjectMapper(jsonFactory);
```

Ví dụ là cấu hình **parser limits**, không tự giới hạn network bytes hoặc số elements toàn bộ List. Một ObjectMapper mới cũng chưa được Spring Boot tự đăng ký tất cả modules/naming strategies của ứng dụng; trong production nên cấu hình mapper được quản lý phù hợp, không tạo mapper riêng cho mọi request.

### 19.2. Dữ liệu lồng nhau có thể chứa bí mật/PII

Không log toàn `ApiEnvelope<List<OrderDto>>`, vì nhiều DTO có thể chứa email, địa chỉ, giá trị thanh toán, hoặc access tokens trong metadata. Log status, logical operation, requestId đã validate, schema version, item/group count và error category. Không log raw Authorization, Cookie, cursor hoặc response body.

### 19.3. Hợp đồng đầu vào không phải authorization

Một envelope có `code=SUCCESS` và data được decode đúng kiểu vẫn có thể chứa items của tenant khác nếu upstream/caching/auth sai. Kiểm expected tenant/account/resource owner ở tầng domain khi nghiệp vụ đòi hỏi; type safety không thay phân quyền.

Một generic HTTP decoder tốt phải vừa tôn trọng schema vừa không vượt quá giới hạn tài nguyên và danh tính.

## 20. Timeout, retry, caching và identity khi đọc generic envelopes

Type token giải quyết vấn đề decode, nhưng một HTTP client tích hợp tin cậy còn phải giữ **hợp đồng giữa các lần gọi**.

### 20.1. Per-call và operation deadline

Một trang `ApiEnvelope<PageData<OrderDto>>` có thể được fetch trong 1 giây, nhưng một job gọi 500 trang cần deadline riêng. Phân biệt:

| Giới hạn | Bảo vệ điều gì | Có được thay bằng type token? |
|---|---|---|
| Connect timeout | Chờ TCP connection | Không |
| Pool acquire timeout | Chờ lease từ pool | Không |
| Response/read timeout | Chờ network response/chunks | Không |
| Retry backoff budget | Số lần và thời gian retry | Không |
| Overall pagination deadline | Toàn bộ fetch/decode/aggregate/persist | Không |
| JSON body bytes/depth | Decoder memory/CPU | Không |
| Max pages/items | Tổng công việc | Không |

Một response JSON nested rất lớn có thể chưa hoàn tất decode khi response headers đã tới. Đừng ghi operation completed chỉ dựa time-to-headers.

### 20.2. Retry không chữa type mismatch

Nếu Jackson báo root array nhưng client đòi `ApiEnvelope<PageData<OrderDto>>`, retry 10 lần gần như chắc không giúp nếu server contract đã thay đổi. Tương tự `code=INVALID_FILTER` hoặc `data=null` do missing request parameter thường phải sửa request/schema.

Retry có thể hợp lệ với transient 429/503, connection reset hoặc temporary upstream failure đối với operation an toàn và còn deadline, nhưng:

- Luôn retry **cùng cursor/filter/snapshot** nếu page trước chưa validate/commit.
- Không biến lỗi thành envelope có `code=SUCCESS` và `data=List.of()`.
- Dùng backoff/jitter, `Retry-After`, maxAttempts và retry budget tổng.
- Không reuse session cookie hoặc token của user khác.
- Nếu operation là POST có side effects, xác minh idempotency/reconciliation, không mù quáng retry.
- Đóng/consume response cũ trước retry để không giữ connection pool lease.

### 20.3. Generic envelope và HTTP caching

Một endpoint `GET /v1/orders` có thể trả:

```json
{
  "code":"SUCCESS",
  "data":{"items":[{"id":"o-1"}],"hasMore":false},
  "requestId":"req-a"
}
```

Hai users gọi cùng URI nhưng dữ liệu khác nhau. Nếu Spring Cache/Redis key chỉ dùng path hoặc page number, generic decoding đúng vẫn có thể trả **data của người khác**. Cache key cho response cá nhân hóa phải phản ánh identity/tenant, authorization scope, query filter, snapshot/cursor và API version, hoặc **không cache** khi nhạy cảm.

HTTP `Cache-Control: private/no-store` có semantics HTTP caching; custom application cache không tự áp dụng toàn bộ directives đó. Không cache raw session tokens hay full envelope chứa secret.

### 20.4. Connection pooling không đồng nghĩa shared cookie/session

JDK HttpClient, Apache HC5 hoặc Reactor Netty có thể reuse transport/pools, nhưng outbound credentials phải nằm ở đúng request. Một client singleton có global `CookieManager` nhận cookies của nhiều người có thể gây cross-user leakage. Generic DTO không xác minh danh tính upstream trả lại là đúng; trong use case nhạy cảm phải validate expected owner/tenant hoặc use separate identity scopes.

### 20.5. Không giữ toàn error body để phân loại

Một API có thể trả HTTP 502 với HTML payload rất lớn thay vì envelope JSON. Error handler không nên gom toàn body vào `String`/logs. Tách status, Content-Type, safe preview size và throw typed failure. Với WebClient, giới hạn codec memory không thay toàn bộ HTTP byte budget trong mọi branch; với RestClient/JDK, chọn request/response handler phù hợp.

## 21. Contract tests phải tách JSON fixture khỏi Java DTO

Test chỉ làm:

```java
String json = mapper.writeValueAsString(
        new ApiEnvelope<>(
                "SUCCESS", "OK",
                new PageData<>(
                        List.of(new OrderDto(
                                "o-1",
                                new BigDecimal("100.00"),
                                "VND")),
                        false, null, 1),
                "test"));

ApiEnvelope<PageData<OrderDto>> parsed =
        mapper.readValue(json, ORDER_PAGE_TYPE);
```

có thể pass vì encode/decode cùng sử dụng **một** cấu hình, dù upstream thực tế gửi `payload` thay `data`, snake_case hoặc một nested array khác.

**Contract fixture độc lập** nên đến từ OpenAPI/schema, mock server hoặc response mẫu đã được duyệt; test các response có shape hợp lệ và shape sai.

### 21.1. Bộ fixture cơ bản

**F1 — Envelope + page hợp lệ:**

```json
{
  "code":"SUCCESS",
  "message":"OK",
  "requestId":"req-1",
  "data":{
    "items":[
      {"id":"o-1","amount":125000.50,"currency":"VND"},
      {"id":"o-2","amount":87000,"currency":"VND"}
    ],
    "hasMore":false,
    "nextCursor":null,
    "totalPages":1
  }
}
```

**F2 — Empty success page:**

```json
{
  "code":"SUCCESS",
  "message":"OK",
  "requestId":"req-empty",
  "data":{
    "items":[],
    "hasMore":false,
    "nextCursor":null,
    "totalPages":0
  }
}
```

**F3 — Trang rỗng nhưng còn tiếp:**

```json
{
  "code":"SUCCESS",
  "message":"OK",
  "requestId":"req-mid",
  "data":{
    "items":[],
    "hasMore":true,
    "nextCursor":"cursor-X",
    "totalPages":null
  }
}
```

**F4 — API success nhưng data null:**

```json
{"code":"SUCCESS","message":"OK","data":null}
```

**F5 — Business error trong HTTP 200:**

```json
{"code":"TOKEN_EXPIRED","message":"Please login again","data":null}
```

**F6 — Data là nested list đúng nghĩa:**

```json
{
  "code":"SUCCESS",
  "data":[
    [{"id":"o-1","amount":100,"currency":"VND"}],
    [],
    [{"id":"o-2","amount":200,"currency":"VND"}]
  ]
}
```

**F7 — JSON root array nhưng client đòi object:**

```json
[{"id":"o-1","amount":100,"currency":"VND"}]
```

**F8 — Wrong item shape:**

```json
{
  "code":"SUCCESS",
  "data":{
    "items":[["o-1","o-2"]],
    "hasMore":false,
    "nextCursor":null
  }
}
```

Thử cả missing fields, explicit null, unknown fields, empty object, numeric overflow, invalid decimal, quá sâu, giant strings, 204, malformed HTML/JSON và permission/tenant mismatch.

## 22. JUnit 5: kiểm tra giữ kiểu generic và các trường hợp null/empty

Các tests sau dùng `ObjectMapper` và các record `ApiEnvelope<T>`, `PageData<T>`, `OrderDto` đã khai báo; giả định `ContractViolation`/`UpstreamBusinessFailure` là runtime exceptions do ứng dụng định nghĩa.

### 22.1. Nested PageData<OrderDto> được giữ đúng runtime element type

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class EnvelopeContractTest {
    private final ObjectMapper mapper = new ObjectMapper();

    private static final TypeReference<
            ApiEnvelope<PageData<OrderDto>>> PAGE_TYPE =
            new TypeReference<>() {};

    @Test
    void decodesTypedPageItems() throws Exception {
        String json = """
            {
              "code":"SUCCESS",
              "data":{
                "items":[
                  {"id":"o-1","amount":125000.50,"currency":"VND"}
                ],
                "hasMore":false,
                "nextCursor":null,
                "totalPages":1
              }
            }
            """;

        ApiEnvelope<PageData<OrderDto>> result =
                mapper.readValue(json, PAGE_TYPE);

        PageData<OrderDto> page =
                EnvelopeValidator.requirePage(result);

        assertEquals(1, page.items().size());
        assertInstanceOf(OrderDto.class, page.items().get(0));
        assertEquals("o-1", page.items().get(0).id());
        assertEquals(
                new BigDecimal("125000.50"),
                page.items().get(0).amount());
    }

    @Test
    void emptyPageIsDistinctFromMissingPage() throws Exception {
        String empty = """
            {
              "code":"SUCCESS",
              "data":{"items":[],"hasMore":false}
            }
            """;

        PageData<OrderDto> page =
                EnvelopeValidator.requirePage(
                        mapper.readValue(empty, PAGE_TYPE));

        assertTrue(page.items().isEmpty());

        String missing = """
            {
              "code":"SUCCESS",
              "data":null
            }
            """;

        assertThrows(
                ContractViolation.class,
                () -> EnvelopeValidator.requirePage(
                        mapper.readValue(missing, PAGE_TYPE)));
    }

    @Test
    void emptyNonterminalPageKeepsNextCursor() throws Exception {
        String json = """
            {
              "code":"SUCCESS",
              "data":{
                "items":[],
                "hasMore":true,
                "nextCursor":"cursor-X"
              }
            }
            """;

        PageData<OrderDto> page =
                EnvelopeValidator.requirePage(
                        mapper.readValue(json, PAGE_TYPE));

        assertTrue(page.items().isEmpty());
        assertTrue(page.hasMore());
        assertEquals("cursor-X", page.nextCursor());
    }

    @Test
    void successCodeIsRequired() throws Exception {
        String json = """
            {"code":"SESSION_EXPIRED","data":null}
            """;

        assertThrows(
                UpstreamBusinessFailure.class,
                () -> EnvelopeValidator.requirePage(
                        mapper.readValue(json, PAGE_TYPE)));
    }
}
```

Mẫu test dùng text blocks Java 21 (hỗ trợ từ các Java versions trước), không sử dụng JS/TypeScript type syntax. Trong dự án thật, import chính xác packages của DTO/exceptions.

### 22.2. Chứng minh raw type bị mất generic

```java
@Test
void rawEnvelopeCreatesMapInsteadOfPage() throws Exception {
    String json = """
        {
          "code":"SUCCESS",
          "data":{
            "items":[{"id":"o-1","amount":1,"currency":"VND"}],
            "hasMore":false
          }
        }
        """;

    ApiEnvelope<?> raw =
            mapper.readValue(json, ApiEnvelope.class);

    assertInstanceOf(
            java.util.LinkedHashMap.class, raw.data());

    ApiEnvelope<PageData<OrderDto>> typed =
            mapper.readValue(json, PAGE_TYPE);

    assertInstanceOf(
            PageData.class, typed.data());
    assertInstanceOf(
            OrderDto.class, typed.data().items().get(0));
}
```

Test thứ hai có thể đặt trong cùng test class ở trên. Mục tiêu là nhận diện khác biệt **raw cast không giải quyết được runtime type**.

### 22.3. Nested List: số group và empty group phải được giữ

```java
@Test
void decodesNestedListsWithoutFlattening() throws Exception {
    String json = """
        {
          "code":"SUCCESS",
          "data":[
            [{"id":"a","amount":10,"currency":"VND"}],
            [],
            [{"id":"b","amount":20,"currency":"VND"}]
          ]
        }
        """;

    TypeReference<ApiEnvelope<List<List<OrderDto>>>> type =
            new TypeReference<>() {};

    ApiEnvelope<List<List<OrderDto>>> value =
            mapper.readValue(json, type);

    assertEquals(3, value.data().size());
    assertTrue(value.data().get(1).isEmpty());
    assertInstanceOf(
            OrderDto.class, value.data().get(0).get(0));
}
```

Nếu flatten trước khi assert, test không thể phát hiện việc mất group rỗng. Bởi vậy cần assert nguyên cấu trúc trước khi business quyết định flatten.

### 22.4. Wrong shape phải báo lỗi mapping, không fake empty

```java
import com.fasterxml.jackson.core.JsonProcessingException;

@Test
void rejectsArrayWhenEnvelopeExpected() {
    String json = """
        [{"id":"o-1","amount":1,"currency":"VND"}]
        """;

    assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(json, PAGE_TYPE));
}
```

Nếu implementation catch mapping error rồi trả `List.of()`, test trên sẽ thất bại và phát hiện nguy cơ mất dữ liệu.

### 22.5. Kiểm tra JSON field presence

```java
@Test
void missingFieldDiffersFromNullField() throws Exception {
    JsonNode missing = mapper.readTree(
            "{\"code\":\"SUCCESS\"}");
    JsonNode explicitNull = mapper.readTree(
            "{\"code\":\"SUCCESS\",\"data\":null}");

    assertNull(missing.get("data"));
    assertNotNull(explicitNull.get("data"));
    assertTrue(explicitNull.get("data").isNull());
}
```

Đây là ví dụ Jackson tree APIs; thêm import `com.fasterxml.jackson.databind.JsonNode`. DTO với nullable property có thể không giữ thông tin presence, nên test field-level validation nếu contract yêu cầu.

## 23. Test Spring generic decoding ở đúng biên HTTP

Unit test `ObjectMapper` riêng có giá trị nhưng không đủ: phải bảo đảm **RestClient/WebClient converter/codec thực sự nhận đúng type token** và HTTP status/error handling phù hợp.

### 23.1. RestClient MockRestServiceServer hoặc HTTP mock server

Với Spring Test, có thể dùng `MockRestServiceServer` gắn vào `RestClient.Builder` tùy version; mục tiêu test là:

1. Mock response `200 application/json` chứa nested envelope fixture.
2. Gọi `restClient.get().retrieve().body(PAGE_TYPE)`.
3. Assert `data.items.get(0) instanceof OrderDto`, không phải Map.
4. Với error 422, assert typed HTTP exception/error handler.
5. Với response rỗng, assert null/contract violation.
6. Với wrong root shape, assert decode failure.
7. Với response size vượt cap, assert size/codec exception.

Ví dụ Spring Framework 6.1:

```java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

@Test
void restClientPreservesEnvelopeGenericArguments() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://orders.partner.example");

    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

    server.expect(requestTo(
            "https://orders.partner.example/v1/orders"))
            .andRespond(withSuccess(
                    """
                    {
                      "code":"SUCCESS",
                      "data":{
                        "items":[
                          {"id":"o-1","amount":1,"currency":"VND"}
                        ],
                        "hasMore":false
                      }
                    }
                    """,
                    MediaType.APPLICATION_JSON));

    RestClient client = builder.build();

    ParameterizedTypeReference<
            ApiEnvelope<PageData<OrderDto>>> type =
            new ParameterizedTypeReference<>() {};

    ApiEnvelope<PageData<OrderDto>> result =
            client.get()
                    .uri("/v1/orders")
                    .retrieve()
                    .body(type);

    assertInstanceOf(
            OrderDto.class,
            result.data().items().get(0));

    server.verify();
}
```

Import thêm `assertInstanceOf` từ JUnit. API cụ thể `MockRestServiceServer.bindTo(RestClient.Builder)` cần đúng module `spring-test` 6.1.x. Test minh họa semantics của Spring client mà không cần mạng bên ngoài; integration test thật vẫn cần để kiểm TLS/proxy/pooling/timeouts.

### 23.2. WebClient có reactive decoder và limits riêng

Một reactive integration test với fake exchange function hoặc mock HTTP server nên assert:

```java
StepVerifier.create(
        webClient.get()
                .uri("/v1/orders")
                .retrieve()
                .bodyToMono(PAGE_TYPE)
                .map(EnvelopeValidator::requirePage))
        .assertNext(page -> {
            assertEquals(1, page.items().size());
            assertInstanceOf(
                    OrderDto.class, page.items().get(0));
        })
        .verifyComplete();
```

Trong ví dụ, `PAGE_TYPE` là Spring `ParameterizedTypeReference<ApiEnvelope<PageData<OrderDto>>>`, khác `TypeReference` của Jackson. Không dùng nhầm hai loại ở hai API. Test error `Mono.error` và cancellation, không chỉ `verifyComplete()`.

### 23.3. Test converter mismatch khi Content-Type sai

Cùng một response body JSON nhưng `Content-Type: text/html` có thể khiến Spring không chọn JSON message converter/decoder mong muốn. Test rõ:

- 200 + `application/json` → decode envelope.
- 200 + `application/problem+json` → body theo error/problem contract hoặc media type được phép.
- 200 + `text/html` chứa login page → fail contract, không coi success.
- 200 + empty bytes → missing body theo contract.
- 204 No Content → không bắt buộc decode nếu endpoint cho phép.
- 422 + JSON error object → decode error DTO riêng hoặc typed exception.
- 503 + HTML gateway page → HTTP failure, không parse success envelope.

Không tắt Content-Type validation bằng cách ép mapper parse mọi String trừ khi giao thức bên thứ ba thực sự buộc phải hỗ trợ và đã có allowlist/size cap.

## 24. Ma trận fault injection cho generic response, envelope và nested list

| Kịch bản | Response/behavior | Kết quả mong đợi |
|---|---|---|
| Root array đúng | `[OrderDto,OrderDto]` | `List<OrderDto>` |
| Root envelope đúng | `{code,data:[...]}` | `ApiEnvelope<List<OrderDto>>` |
| Envelope + page | `data:{items:[...]}` | `ApiEnvelope<PageData<OrderDto>>` |
| Nested groups | `data:[[...],[]]` | Bảo toàn số group và empty group |
| Map of lists | `data:{"north":[...]}` | Map values chứa `OrderDto` |
| Wrong root | Array thay vì envelope object | Decode error |
| Wrong element | `items:[[...]]` thay vì object | Mapping/contract failure |
| Raw ApiEnvelope.class | Data nhận Map | Test phát hiện thiếu type token |
| TypeReference ở generic method | T chưa concrete | Test helper không trả typed object giả |
| data missing | Không có field data | Contract error nếu required |
| data null | `data:null` | Khác `data:[]` |
| data empty array | `data:[]` | Success-empty khi contract cho phép |
| data empty object | `data:{}` | Chỉ hợp lệ khi payload cần object |
| list có null | `data:[null]` | Validate nullability |
| list rỗng lồng nhau | `data:[[]]` | 1 group, 0 items |
| money decimal | `125000.50` | BigDecimal không mất phần thập phân |
| number overflow | Item ID/amount quá lớn | Reject hoặc dùng kiểu phù hợp |
| missing Boolean hasMore | Field vắng | Không tự coi false/EOF |
| empty page + hasMore=true | Next cursor hợp lệ | Tiếp tục pagination |
| business error HTTP 200 | code TOKEN_EXPIRED | Business failure, không SUCCESS |
| HTTP 422 + error shape | Không có data success | Error DTO/typed failure |
| HTTP 503 + HTML | Gateway failure | Không biến thành JSON list rỗng |
| HTTP 204 | Không body | Tuân theo endpoint contract |
| Unknown optional field | Thêm `watermark` | Tolerant mode pass nếu được phép |
| Renamed critical field | hasMore→has_more | Alias/naming strategy hoặc contract failure |
| Giant error body | >2 MiB | Bounded error capture |
| Giant success body | JSON 100 MB | Per-page byte/codec limit |
| Very deep arrays | Nhiều levels | Max nesting depth |
| JSON invalid/truncated | Connection reset giữa body | Decode/transport failure |
| Wrong Content-Type | HTML login page | Không decode success envelope |
| Timeout giữa pages | Page N không về | Không commit complete |
| Retry 429/503 | Sau đó 200 cùng cursor | Không skip page |
| Auth khác giữa pages | Alice→Bob cookie | Chặn identity/cache leak |
| Cache theo URI duy nhất | Two tenants same endpoint | Không trả cross-user envelope |
| Cancel reactive decode | Downstream dispose | Giải phóng response/buffers |
| Multiple parallel requests | 100 concurrent | Client thread-safe, no shared mutable type state |
| API v1/v2 khác schema | Envelope field đổi | Version-aware decoder và tests |

**Một HTTP 200 + test assert List không rỗng không đủ.** Test phải kiểm tra element class, nested levels, metadata, authorization scope, error handling và resource budgets.

## 25. Tình huống tổng hợp: OrderService gọi Orders, Pricing và Inventory

Một ứng dụng tích hợp Java 21/Spring Boot 3.3 có ba downstream HTTP APIs, mỗi API có envelope gần giống nhau nhưng payload shape khác:

| Upstream | JSON contract | Java target |
|---|---|---|
| Orders | `{code,data:{items:[Order],hasMore,nextCursor}}` | `ApiEnvelope<PageData<OrderDto>>` |
| Pricing | `{code,data:{region:[Price],...}}` | `ApiEnvelope<Map<String,List<PriceDto>>>` |
| Inventory | `{code,data:{groups:[{warehouseId,orders:[Order]}]}}` | `ApiEnvelope<GroupedOrders<OrderDto>>` |

Giả sử Orders trả:

```json
{
  "code":"SUCCESS",
  "message":"OK",
  "requestId":"order-req-17",
  "data":{
    "items":[
      {"id":"o-100","amount":149900.25,"currency":"VND"}
    ],
    "hasMore":true,
    "nextCursor":"cursor-2",
    "totalPages":null
  }
}
```

Pricing trả:

```json
{
  "code":"SUCCESS",
  "requestId":"pricing-req-9",
  "data":{
    "north":[
      {"sku":"SKU-1","unitPrice":19900.50,"currency":"VND"}
    ],
    "south":[]
  }
}
```

Inventory trả:

```json
{
  "code":"SUCCESS",
  "requestId":"stock-req-3",
  "data":{
    "groups":[
      {
        "warehouseId":"W1",
        "orders":[
          {"id":"o-100","amount":149900.25,"currency":"VND"}
        ]
      },
      {"warehouseId":"W2","orders":[]}
    ]
  }
}
```

### 25.1. Kiểu DTO cho từng API

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

public record PriceDto(
        String sku,
        BigDecimal unitPrice,
        String currency) {}

public record OrderDto(
        String id,
        BigDecimal amount,
        String currency) {}

public record WarehouseOrders<T>(
        String warehouseId,
        List<T> orders) {}

public record GroupedOrders<T>(
        List<WarehouseOrders<T>> groups) {}

public record ApiEnvelope<T>(
        String code,
        String message,
        T data,
        String requestId) {}

public record PageData<T>(
        List<T> items,
        Boolean hasMore,
        String nextCursor,
        Integer totalPages) {}
```

Các khai báo trong block này nhắc lại mô hình của bài dưới dạng standalone example; trong một dự án thực tế **không tạo hai class trùng tên**, đặt DTO ở một package dùng chung phù hợp.

### 25.2. Định nghĩa type tokens cố định

```java
import org.springframework.core.ParameterizedTypeReference;

public final class PartnerTypes {
    private PartnerTypes() {}

    public static final ParameterizedTypeReference<
            ApiEnvelope<PageData<OrderDto>>> ORDERS =
            new ParameterizedTypeReference<>() {};

    public static final ParameterizedTypeReference<
            ApiEnvelope<Map<String, List<PriceDto>>>> PRICES =
            new ParameterizedTypeReference<>() {};

    public static final ParameterizedTypeReference<
            ApiEnvelope<GroupedOrders<OrderDto>>> INVENTORY =
            new ParameterizedTypeReference<>() {};
}
```

Type tokens immutable có thể được tái sử dụng an toàn theo endpoint. Không có **một raw universal envelope** và cast kết quả sang 3 loại khác nhau.

### 25.3. Gateway giữ rõ HTTP và business failures

```java
public final class PartnerGateways {
    private final RestClient ordersClient;
    private final RestClient pricingClient;
    private final RestClient inventoryClient;

    public PartnerGateways(
            RestClient ordersClient,
            RestClient pricingClient,
            RestClient inventoryClient) {
        this.ordersClient = ordersClient;
        this.pricingClient = pricingClient;
        this.inventoryClient = inventoryClient;
    }

    public PageData<OrderDto> orders() {
        ApiEnvelope<PageData<OrderDto>> response =
                ordersClient.get()
                        .uri("/v1/orders?limit=100")
                        .retrieve()
                        .body(PartnerTypes.ORDERS);

        return EnvelopeValidator.requirePage(response);
    }

    public Map<String, List<PriceDto>> prices() {
        ApiEnvelope<Map<String, List<PriceDto>>> response =
                pricingClient.get()
                        .uri("/v1/prices")
                        .retrieve()
                        .body(PartnerTypes.PRICES);

        if (response == null
                || !"SUCCESS".equals(response.code())
                || response.data() == null) {
            throw new ContractViolation(
                    "Pricing envelope failed");
        }
        return response.data();
    }

    public GroupedOrders<OrderDto> inventory() {
        ApiEnvelope<GroupedOrders<OrderDto>> response =
                inventoryClient.get()
                        .uri("/v1/warehouse/orders")
                        .retrieve()
                        .body(PartnerTypes.INVENTORY);

        if (response == null
                || !"SUCCESS".equals(response.code())
                || response.data() == null
                || response.data().groups() == null) {
            throw new ContractViolation(
                    "Inventory envelope failed");
        }
        return response.data();
    }
}
```

Đây là ví dụ rút gọn cách chọn type token; production cần **phân biệt BusinessFailure với ContractViolation** thay vì gộp một exception như method prices/inventory đang làm, thêm validation element, scope/tenant, status errors, memory budgets, timeouts và retries thích hợp.

### 25.4. Luồng xử lý end-to-end

```mermaid
flowchart TB
    O["OrderService request, authenticated tenant"] --> V["Verify tenant + operation scope"]
    V --> G["PartnerGateways"]
    G --> GO["Orders REST client"]
    G --> GP["Pricing REST client"]
    G --> GI["Inventory REST client"]
    GO --> DO["Decode ApiEnvelope<PageData<OrderDto>>"]
    GP --> DP["Decode ApiEnvelope<Map<String,List<PriceDto>>>"]
    GI --> DI["Decode ApiEnvelope<GroupedOrders<OrderDto>>"]
    DO --> C["Validate HTTP status + business code + schema"]
    DP --> C
    DI --> C
    C --> B["Translate to internal domain models"]
    B --> S["Bounded aggregation or sink/checkpoint"]
    G -.-> R["Timeouts, retry, TLS, pools, auth, limits"]
    C -.-> M["Metrics: status, code, element counts, schema version"]
```

### 25.5. Những lỗi cụ thể có thể xảy ra

**Tình huống A — Orders có data=[] thay vì page object:** Jackson được yêu cầu `ApiEnvelope<PageData<OrderDto>>` nên phải báo decode mismatch. Không ép thành `List.of()` và trả report rỗng.

**Tình huống B — Pricing map chứa một field meta:** Nếu upstream thay `data` từ map region→list thành `{regions:{...},version:2}`, type `Map<String,List<PriceDto>>` không còn đúng; tạo DTO version mới, không casting `Object`.

**Tình huống C — Inventory có warehouse W2 với orders=[]:** Đây là warehouse hợp lệ có 0 orders. Nếu flatten list, W2 bị biến mất; chỉ flatten khi business không cần tồn tại group rỗng.

**Tình huống D — Orders có `code=SESSION_EXPIRED` trong HTTP 200:** Dừng business flow và refresh đúng user/tenant session nếu cho phép. Không lấy null `data` làm empty page, không retry vô hạn.

**Tình huống E — Orders 503 ở trang thứ 5:** Giữ cursor trang 5, bounded backoff/retry. Không advance checkpoint và không báo export complete nếu vẫn lỗi.

**Tình huống F — Pricing response từ cache của tenant khác:** Generic type vẫn đúng, nhưng dữ liệu sai principal/tenant. Fix cache key/authorization, không coi decode thành công là đủ.

**Tình huống G — Envelope rất lớn:** Dù chỉ có một HTTP response, nested List có thể chiếm nhiều heap; cần max encoded/decoded bytes, max elements và concurrency. Nếu dataset lớn, dùng pagination hoặc streaming hợp đồng phù hợp.

### 25.6. Chuyển wire DTO sang domain model

Không cho domain layer phụ thuộc trực tiếp vào mọi kiểu generic của đối tác. Gateway nên:

1. Xác minh HTTP status và media type.
2. Decode theo type token concrete.
3. Validate business code, schema invariants và identity scope.
4. Chuyển DTO sang domain result có lỗi/complete flag rõ ràng.
5. Giới hạn tài nguyên và đánh dấu partial nếu còn pages.
6. Không leak raw response object/exception qua public APIs.
7. Theo dõi schema version/correlation ID không chứa secrets.

Khi upstream đổi envelope field, chỉ adapter/schema mapping bị ảnh hưởng; các quy tắc nghiệp vụ không phải sửa khắp nơi.

## 26. Checklist review generic response và nested collections

- [ ] Đã xem JSON root thực tế là object hay array.
- [ ] Đã định nghĩa chính xác các lớp envelope, page, List, Map và DTO.
- [ ] Không nhầm `ApiEnvelope<List<T>>` với `List<ApiEnvelope<T>>`.
- [ ] Không nhầm `PageData<T>` với `PageData<List<T>>`.
- [ ] Nested `List<List<T>>` đúng số cấp mảng.
- [ ] Nếu mỗi group có metadata, dùng typed group DTO thay vì list index.
- [ ] Sử dụng Jackson `TypeReference<T>` với concrete generic argument.
- [ ] Với kiểu chọn động, sử dụng `JavaType/TypeFactory` phù hợp.
- [ ] Không tự tạo `TypeReference<ApiEnvelope<T>>` ở helper generic mà T chưa concrete.
- [ ] Không dùng `ApiEnvelope.class`/`List.class` và unchecked cast làm giải pháp.
- [ ] Spring RestClient dùng `body(ParameterizedTypeReference)` hoặc `toEntity(...)`.
- [ ] Spring WebClient dùng `bodyToMono/Flux` theo JSON root shape.
- [ ] Không dùng `bodyToFlux(T.class)` để “nhảy vào” field data của envelope.
- [ ] Không dùng `collectList()` vô hạn và coi đó là streaming.
- [ ] HTTP status, Content-Type và business envelope code được xác minh riêng.
- [ ] Response HTTP 4xx/5xx có error DTO/handler phù hợp, không ép success DTO.
- [ ] HTTP 200 với business error không được ghi success.
- [ ] Phân biệt missing field, JSON null, empty array, empty object và no HTTP body.
- [ ] Dùng nullable wrappers cho metadata bắt buộc cần phát hiện missing.
- [ ] Nếu cần phân biệt null với missing, kiểm `JsonNode`/schema/presence.
- [ ] `hasMore/nextCursor` hoặc page metadata được validate theo contract.
- [ ] Money/IDs/dates dùng kiểu có precision/range phù hợp.
- [ ] JSON field naming/naming strategy/@JsonProperty được test.
- [ ] Unknown fields strategy nghiêm ngặt hoặc tolerant có chủ đích.
- [ ] Không bật arbitrary polymorphic default typing cho JSON không tin cậy.
- [ ] Không lấy classname/subtype tùy ý từ remote payload.
- [ ] Có giới hạn network bytes, JSON depth, item count, groups, memory.
- [ ] Có timeout/retry/deadline và pool concurrency limits.
- [ ] Identity/tenant/session đúng và cache key không gây cross-user leak.
- [ ] Logs/traces không chứa raw body, Cookie, Authorization hoặc PII.
- [ ] Có contract fixtures độc lập, không chỉ serialize/deserialize round-trip.
- [ ] Unit tests kiểm thực tế element là DTO, không phải LinkedHashMap.
- [ ] Test nested groups bảo toàn group rỗng và order.
- [ ] Test malformed/wrong-shape/null/missing/business-error/HTTP error.
- [ ] Test RestClient/WebClient converter chọn đúng type token.
- [ ] Test network reset, 429/503, timeout và giant JSON.
- [ ] Khi schema thay đổi, có version-aware adapter hoặc fail rõ.

## 27. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng `ApiEnvelope.class` cho payload generic | `data` thành Map/List raw | `TypeReference/ParameterizedTypeReference` |
| Dùng `List.class` cho orders | Elements thành Map | `List<OrderDto>` type token |
| Cast `ApiEnvelope<?>` sang `ApiEnvelope<PageData<T>>` | Runtime ClassCastException muộn | Deserialize đúng kiểu từ đầu |
| Tạo type token với T chưa resolved | Vẫn mất generic argument | Caller truyền concrete type |
| Dùng List<T> cho JSON object envelope | Root mismatch | Model `ApiEnvelope<List<T>>` |
| Dùng PageData<List<T>> cho items=[objects] | Sai cấp nested List | `PageData<T>` |
| Dùng `List<T>` cho JSON [[...]] | Nested type mismatch | `List<List<T>>` |
| Flatten nested groups trước validation | Mất group/empty group | Validate cấu trúc rồi transform |
| Dùng Map<String,Object> mọi nơi | Nhiều unchecked casts | Typed DTO/schema |
| Gọi ObjectMapper mỗi request rồi cấu hình khác | Mất modules/config, overhead | Reuse configured mapper |
| Business error HTTP 200 coi success | Null data/NPE, sai nghiệp vụ | Validate envelope.code |
| Ép error body 422 vào success DTO | Mapping failure che HTTP lỗi | Typed error branch |
| Missing Boolean bị coi false | Pagination dừng sớm | Boolean + validation |
| Null data tự thành empty list | Mất phân biệt contract | Nullability/presence policy |
| Không kiểm Content-Type | HTML login page bị parse nhầm | Media type contract checks |
| Convert JSON amounts sang double | Sai precision tiền tệ | BigDecimal |
| Tăng maxInMemorySize vô hạn | Heap/direct-memory exhaustion | Bounded pages/bytes/streaming |
| Chỉ kiểm Content-Length sau download | Có thể quá muộn | Limit actual read bytes |
| Bật Jackson default typing rộng | Tăng deserialization attack surface | Concrete type token/allowlist |
| Dùng raw cursor làm log metric label | Lộ token/cardinality cao | Redact/safe fingerprint |
| Retry mọi mapping failure | Request storm không sửa schema | Typed failures |
| Retry page rồi advance cursor sai | Missing/duplicate records | Commit rồi checkpoint |
| Cache response theo URI duy nhất | Cross-user/tenant data leak | Cache key theo identity hoặc no-cache |
| Test encode→decode cùng mapper | Che shape mismatch thật | Independent JSON fixture |
| Chỉ assert response.status==200 | Không phát hiện wrong element class | Assert schema/DTO/metadata |
| Không test group rỗng | Mất ý nghĩa nested structure | Assert original group count |
| Không xử lý 204/no body | NullPointerException | Endpoint-specific contract |
| Đưa HTTP wrapper thành domain model | Coupling với upstream schema | Adapter to domain |

## 28. Câu hỏi tự kiểm tra

1. Generic response và envelope khác nhau thế nào?
2. Vì sao HTTP 200 không chứng minh business code SUCCESS?
3. Tại sao `ApiEnvelope.class` không giữ `PageData<OrderDto>` ở runtime?
4. Lỗi `LinkedHashMap cannot be cast to OrderDto` thường đến từ đâu?
5. Vì sao cast unchecked không khôi phục được generic type đã mất?
6. `TypeReference<ApiEnvelope<List<OrderDto>>>` yêu cầu JSON root có hình dạng nào?
7. `List<ApiEnvelope<OrderDto>>` khác `ApiEnvelope<List<OrderDto>>` ra sao?
8. `PageData<OrderDto>` khác `PageData<List<OrderDto>>` ở cấp mảng nào?
9. `List<List<OrderDto>>` biểu diễn JSON array hai chiều thế nào?
10. Với data=[[]], có bao nhiêu groups?
11. Flatten nested list có thể làm mất thông tin gì?
12. Khi group có warehouseId, nên dùng List<List<T>> hay typed group DTO?
13. `Map<String,List<OrderDto>>` khác `GroupedMap<OrderDto>` ra sao?
14. Jackson `TypeReference`, `JavaType` và Spring `ParameterizedTypeReference` khác nhau ở đâu?
15. Khi nào nên dùng `TypeFactory.constructParametricType`?
16. Vì sao `new TypeReference<ApiEnvelope<T>>(){}` trong generic method có thể không đủ?
17. JDK HttpClient có tự giải mã JSON thành generic DTO không?
18. Ưu nhược điểm của `BodyHandlers.ofString()` khi response có thể rất lớn?
19. RestClient `body(Class<T>)` khác `body(ParameterizedTypeReference<T>)` thế nào?
20. RestClient `toEntity(ParameterizedTypeReference<T>)` trả thêm điều gì?
21. `ResponseEntity<ApiEnvelope<T>>` có những lớp ý nghĩa nào?
22. Spring HTTP Interface làm cách nào giữ kiểu nested generic qua method signature?
23. Khi WebClient nhận top-level JSON array, dùng `bodyToFlux(T.class)` lúc nào?
24. Vì sao `bodyToFlux(OrderDto.class)` không thể tự đọc field data trong envelope object?
25. `bodyToMono(ApiEnvelope<List<T>>)` có thể buffer bao nhiêu dữ liệu?
26. `Mono.empty()` khác envelope có `data=[]` ở đâu?
27. JSON `data=null` khác field data missing thế nào?
28. Làm sao dùng JsonNode để phân biệt explicit null và missing?
29. Vì sao cần `Boolean hasMore` thay primitive boolean ở nhiều wire contracts?
30. Nếu `hasMore=true` và nextCursor missing, có nên coi EOF không?
31. Một JSON object `{}` có được dùng thay array `[]` không?
32. Khi JSON amount có phần thập phân, nên dùng BigDecimal hay double?
33. Khi API đổi `has_more` thành `hasMore`, có những lựa chọn mapping nào?
34. Vì sao `@JsonIgnoreProperties(ignoreUnknown=true)` có thể giúp và cũng có thể che lỗi?
35. Tại sao bật arbitrary Jackson default typing không phải cách sửa generic mapping?
36. Response HTTP 422 có error DTO khác success envelope nên decode thế nào?
37. Lỗi decode generic có nên retry vô hạn không?
38. Body size limit và maxInMemorySize có thay maxItems/maxPages không?
39. Vì sao cache key URI-only có thể lộ dữ liệu dù decoder typed chính xác?
40. Một contract test độc lập khác round-trip DTO qua cùng ObjectMapper thế nào?
41. JUnit kiểm `instanceof OrderDto` phát hiện lỗi gì?
42. Vì sao test nested groups phải assert group rỗng còn tồn tại?
43. Cần đo metrics gì để phát hiện schema regression?
44. Một endpoint SSE/NDJSON có nên bị ép vào `Mono<ApiEnvelope<List<T>>>` không?
45. Trong case study Orders/Pricing/Inventory, vì sao mỗi endpoint cần type token riêng?

## 29. Tài liệu và API tham khảo

Các nguồn dưới đây phù hợp cho bối cảnh Java 21, Jackson 2.x, Spring Framework 6.1 và Spring Boot 3.3. Các URL Javadoc là nguồn để đối chiếu **API signature**, không thay thế hợp đồng JSON của upstream thực tế.

- **Java SE 21:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html), [HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html). JDK HTTP client không tự parse JSON thành domain DTO.
- **Jackson Databind:** [ObjectMapper Javadoc](https://fasterxml.github.io/jackson-databind/javadoc/2.17/com/fasterxml/jackson/databind/ObjectMapper.html), `readValue(String,TypeReference)`, `readValue(String,JavaType)`, `treeToValue` và `convertValue`.
- **Jackson Core:** [TypeReference](https://www.javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/2.17.2/com/fasterxml/jackson/core/type/TypeReference.html), [StreamReadConstraints](https://www.javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/2.17.2/com/fasterxml/jackson/core/StreamReadConstraints.html). Giới hạn parser bổ sung nhưng không thay total HTTP body size budget.
- **Spring Framework 6.1:** [RestClient.ResponseSpec](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.ResponseSpec.html) với `body(ParameterizedTypeReference)` và `toEntity(ParameterizedTypeReference)`.
- **Spring Framework 6.1:** [WebClient.ResponseSpec](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/WebClient.ResponseSpec.html) với `bodyToMono/Flux(ParameterizedTypeReference)`.
- **Spring Core:** [ParameterizedTypeReference](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/core/ParameterizedTypeReference.html); Spring client type token, khác `com.fasterxml.jackson.core.type.TypeReference`.
- **Spring REST Clients Reference:** [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), gồm RestClient, RestTemplate, HTTP Interface và converter handling.
- **Spring WebClient Reference:** [WebClient Body](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-body.html), codecs, Mono/Flux và generic body extraction.
- **Spring Boot 3.3:** [Spring Boot 3.3 Reference](https://docs.spring.io/spring-boot/3.3/reference/index.html), Jackson module registration, HTTP clients và app configuration theo phiên bản.
- **HTTP status/content contract:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110), HTTP semantics/status/media types; [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457), Problem Details for HTTP APIs.
- **OpenAPI 3.1 Specification:** [OpenAPI Specification](https://spec.openapis.org/oas/v3.1.0.html), mô tả schemas cho generic-looking envelope bằng các schema cụ thể/composition tại từng endpoint.

**Lưu ý phiên bản:** Spring Boot 3.3 quản lý dependency versions theo BOM; khi nâng Jackson/Spring hoặc đổi message converters, phải xác minh overloads, field naming, enum/date modules, codec limits và behavior của test trong runtime thực tế. Đừng coi một snippet Java làm thay cho hợp đồng và các kiểm thử schema của đối tác.

**Ghi nhớ:** JSON có bao nhiêu tầng object và array thì Java type phải thể hiện đúng bấy nhiêu tầng. Với **generic response, envelope và danh sách lồng nhau**, đừng đưa `ApiEnvelope.class`/`List.class` vào decoder rồi cast sang kiểu mong muốn; dùng Jackson `TypeReference/JavaType` hoặc Spring `ParameterizedTypeReference` chứa đầy đủ `ApiEnvelope<PageData<OrderDto>>`, `ApiEnvelope<List<List<OrderDto>>>` hay `ApiEnvelope<Map<String,List<OrderDto>>>`. Sau deserialize phải phân biệt **HTTP failure, decode/schema failure và business failure**, kiểm `null`/missing/empty, metadata, identity và kích thước. Test bằng JSON fixtures độc lập, assert kiểu phần tử thực, bảo toàn group rỗng và không silently đổi lỗi thành danh sách rỗng. Một HTTP client đáng tin không chỉ đọc được JSON mà còn **chứng minh dữ liệu được giải mã đúng hợp đồng và đúng chủ thể**.
