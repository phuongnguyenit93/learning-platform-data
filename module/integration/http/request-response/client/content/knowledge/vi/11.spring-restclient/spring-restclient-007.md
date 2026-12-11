# HttpMessageConverter và ParameterizedTypeReference

Một HTTP API có thể trả JSON hợp lệ nhưng ứng dụng Java vẫn nhận lỗi chuyển đổi dữ liệu, hoặc nhận `List<LinkedHashMap>` thay vì `List<UserDto>`. Nguyên nhân thường không nằm ở mạng mà ở **kiểu Java yêu cầu**, **Content-Type của response** và cơ chế chọn `HttpMessageConverter` của Spring. Với `RestClient`, việc tạo request và giải mã response diễn ra thông qua cùng hệ thống message converter được dùng trong nhiều thành phần của Spring MVC.

Bài thuộc chương **Spring RestClient** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, tập trung xây HTTP client tích hợp đáng tin cậy: biểu diễn URI, header, request/response, xác thực, timeout, retry, connection pooling, xử lý lỗi, quan sát và kiểm thử tình huống mạng bất thường. Trọng tâm là cách converter đọc/ghi nội dung HTTP và cách `ParameterizedTypeReference<T>` giữ thông tin kiểu generic ở thời điểm chạy. Ví dụ sử dụng Java 17+ và Spring Framework 6.1+; các phiên bản lớn khác có thể thay đổi tên converter hoặc cách cấu hình mặc định.

> **Nguyên tắc cốt lõi:** `Content-Type` nói *body đang có định dạng gì*; kiểu đích `T` nói *ứng dụng muốn đọc body thành dữ liệu Java nào*. Converter chỉ làm việc đúng khi hai thông tin đó tương thích. Khi `T` có generic lồng nhau như `List<UserDto>`, chỉ truyền `List.class` thường **không đủ**.

## 1. HttpMessageConverter nằm ở đâu trong vòng đời RestClient?

`RestClient` là API gọi HTTP đồng bộ theo phong cách fluent. Nó dùng một `ClientHttpRequestFactory` để thực thi request trên mạng, và dùng các `HttpMessageConverter` để biến đổi giữa **giá trị Java** và **HTTP message body**.

```mermaid
flowchart TD
    A["Ứng dụng: client.post().body(dto)"] --> B["Chọn HttpMessageConverter để ghi"]
    B --> C["Java DTO thành bytes + Content-Type phù hợp"]
    C --> D["ClientHttpRequestFactory: gửi HTTP"]
    D --> E["Nhận status, headers, body"]
    E --> F{"HTTP status được chấp nhận?"}
    F -->|"Lỗi theo status handler"| G["Ánh xạ HTTP error / exception"]
    F -->|"Tiếp tục đọc"| H["Chọn HttpMessageConverter để đọc"]
    H --> I["Body bytes thành T hoặc ParameterizedTypeReference<T>"]
    I --> J["Ứng dụng kiểm tra dữ liệu và kết quả nghiệp vụ"]
```

Cần phân biệt ba trách nhiệm:

1. **HTTP transport** xử lý DNS, TCP/TLS, connection pool, timeout, redirect và I/O. Việc thay converter không thay cấu hình kết nối.
2. **Message conversion** xử lý biểu diễn dữ liệu như JSON, văn bản, byte array, form và tài nguyên. Converter không quyết định giao dịch nghiệp vụ thành công hay không.
3. **Status/error handling** quyết định HTTP status nào gây lỗi và cách cung cấp thông tin lỗi. `RestClient.retrieve()` mặc định xử lý nhóm 4xx/5xx thành exception; converter success không tự nhận error JSON làm DTO thành công.

Một request có thể gửi thành công, nhận `200 OK` nhưng thất bại ở bước deserialize vì schema JSON không khớp DTO; đó là **lỗi chuyển đổi hoặc contract dữ liệu**, không phải bằng chứng server chưa nhận request. Ngược lại, với request tạo thanh toán, read timeout trước response có thể để lại kết quả nghiệp vụ chưa xác định dù không có converter nào lỗi.

## 2. Converter chọn theo kiểu đích và media type

Spring có nhiều lớp `HttpMessageConverter`. Những lớp thường gặp trong hệ sinh thái Spring Framework 6.x:

| Converter | Kiểu dữ liệu/biểu diễn chính | Media type thường dùng | Lưu ý |
| --- | --- | --- | --- |
| `StringHttpMessageConverter` | `String` | `text/plain` và các loại văn bản được cấu hình | Đọc chuỗi nguyên văn; không tự biến JSON string thành DTO |
| `ByteArrayHttpMessageConverter` | `byte[]` | Nhiều media type | Hữu ích khi cần raw bytes; phải giới hạn kích thước response |
| `MappingJackson2HttpMessageConverter` | Object/record/collection thông qua Jackson | `application/json`, các loại `application/*+json` thích hợp | Có thể đọc generic khi được cung cấp thông tin `Type` đầy đủ |
| `ResourceHttpMessageConverter` | `Resource` | Nội dung dạng tài nguyên/binary | Cần hiểu buffering và vòng đời response khi tải lớn |
| `FormHttpMessageConverter` | Form key-value và multipart trong phạm vi hỗ trợ | `application/x-www-form-urlencoded`, `multipart/form-data` | Cần phân biệt form encoding với JSON |
| Converter XML (nếu có dependency) | Object hoặc XML | `application/xml`, `text/xml` theo converter | Không được mặc định có sẵn trong mọi dự án |

Danh sách thực tế phụ thuộc dependency, phiên bản và cấu hình `RestClient.Builder`. Ví dụ Jackson JSON converter chỉ sẵn sàng khi thư viện Jackson phù hợp hiện diện; các phiên bản Spring mới hơn có thể dùng loại converter JSON khác. **Không giả định “có RestClient” đồng nghĩa “mọi format đều được hỗ trợ”.**

### Đọc và ghi là hai quyết định khác nhau

Về mặt contract, converter có những khả năng như:

- `canWrite(Class<?>, MediaType)`: có thể viết kiểu Java đó ra media type đã chọn?
- `canRead(Class<?>, MediaType)`: có thể đọc media type đó thành kiểu Java đó?
- `write(...)`: serialize Java object thành body/headers.
- `read(...)`: deserialize body thành Java object.

Các converter hỗ trợ generic (chẳng hạn `GenericHttpMessageConverter`) còn nhận thông tin `java.lang.reflect.Type` đầy đủ để đọc `List<UserDto>` thay vì chỉ `List.class`.

Một converter có thể hỗ trợ ghi `UserDto` dưới `application/json` nhưng không đọc `UserDto` từ `text/plain`. Nếu upstream trả sai `Content-Type`, Spring có thể không tìm thấy converter phù hợp ngay cả khi bytes thực tế trông giống JSON. Hướng sửa đúng là cập nhật hợp đồng server hoặc cấu hình converter có chủ đích, không che mọi lỗi bằng cách ép parser đọc bất kỳ content type nào.

### `Content-Type` khác `Accept`

- **Request `Content-Type`:** body **mà client đang gửi** được mã hóa dưới định dạng gì.
- **Request `Accept`:** client **muốn nhận** response dưới những định dạng nào.
- **Response `Content-Type`:** cho biết body **mà server thực sự trả** thuộc media type nào.

Ví dụ:

```http
POST /v1/orders HTTP/1.1
Host: orders.example
Content-Type: application/json
Accept: application/json

{"productId":"P42","quantity":2}
```

Chỉ gắn `Accept: application/json` không bảo đảm server trả JSON; client vẫn phải kiểm tra `Content-Type` thực tế. Ngược lại, gắn `Content-Type: application/json` vào một request không có body không khiến Spring tự tạo `{}`.

## 3. Gửi request body từ DTO qua message converter

Xét API tạo yêu cầu báo giá:

```java
record QuoteRequest(String sku, int quantity) {}

record QuoteResponse(String quoteId, long amount, String currency) {}
```

Tạo một `RestClient` dùng chung và gửi DTO:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://pricing.example")
        .defaultHeader("X-Client", "pricing-gateway")
        .build();

QuoteRequest payload = new QuoteRequest("SKU-42", 2);

QuoteResponse quote = client.post()
        .uri("/v1/quotes")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .body(payload)
        .retrieve()
        .body(QuoteResponse.class);
```

Khi Jackson JSON converter được cấu hình, `payload` có thể được serialize thành:

```json
{"sku":"SKU-42","quantity":2}
```

Sau khi nhận response thành công, converter phù hợp lại đọc bytes JSON thành `QuoteResponse`. `RestClient` và converter nên được cấu hình một lần, tái sử dụng giữa các calls; connection pooling thuộc request factory chứ không thuộc message converter.

### Gửi String không giống gửi DTO

Hãy phân biệt:

```java
// Body là Java object, converter JSON chịu trách nhiệm tạo JSON.
.body(new QuoteRequest("SKU-42", 2))

// Body là Java String, có thể được StringHttpMessageConverter chọn.
.body("{\"sku\":\"SKU-42\",\"quantity\":2}")
```

Trong trường hợp thứ hai, client có thể gửi chính chuỗi được cung cấp, không nhất thiết qua Jackson; dấu nháy, encoding, thông tin kiểu dữ liệu và validation đều do người viết chuỗi đảm nhiệm. Nếu phải gửi raw JSON, cần bảo đảm chuỗi đúng cú pháp và `Content-Type` thích hợp; không nối dữ liệu người dùng trực tiếp vào JSON string. Với request động, ưu tiên DTO/JSON tree và serializer có kiểm soát.

### Thuộc tính null và omitted tác động đến wire body

Jackson `@JsonInclude(Include.NON_NULL)` có thể khiến property Java null **bị lược bỏ**, khác với JSON property xuất hiện với `null`. Trong JSON Merge Patch, `{"phone":null}` có thể biểu thị xóa field còn `{}` nghĩa là không thay đổi object. Một DTO duy nhất thường không biểu diễn đủ ba trạng thái **omitted / explicit null / non-null** nếu không dùng mô hình presence-aware.

Do đó, cấu hình `ObjectMapper` trong converter **là một phần của hợp đồng dữ liệu**. Test request body thực tế, không chỉ test các property của object Java trước khi serialize.

## 4. Đọc DTO đơn giản bằng `body(Class<T>)`

Với response có kiểu cụ thể, không generic, dùng class literal:

```java
QuoteResponse quote = client.get()
        .uri("/v1/quotes/{id}", "q-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(QuoteResponse.class);
```

Nếu cần status và headers cùng body:

```java
import org.springframework.http.ResponseEntity;

ResponseEntity<QuoteResponse> entity = client.get()
        .uri("/v1/quotes/{id}", "q-42")
        .retrieve()
        .toEntity(QuoteResponse.class);

int status = entity.getStatusCode().value();
String etag = entity.getHeaders().getETag();
QuoteResponse body = entity.getBody();
```

Không nên chỉ dựa vào `body != null` để kết luận nghiệp vụ thành công. Với `204 No Content` không có response body, `body(...)` có thể trả `null`; với `202 Accepted`, body có thể mô tả operation `PENDING`. Một `200` với JSON không hợp lệ có thể khiến converter ném exception **sau khi transport đã nhận status**.

Các trường hợp cần phân biệt:

| Phản hồi | Hành vi cần xét |
| --- | --- |
| `200` + JSON object đúng schema | Chuyển thành DTO nếu converter phù hợp |
| `200` + `null` | JSON literal null, không phải DTO có các trường null |
| `200` + `{}` | Object rỗng; validation có thể thất bại nếu trường bắt buộc |
| `204 No Content` | Thành công không có body, không ép bắt buộc có DTO |
| `202 Accepted` | Có thể đang xử lý bất đồng bộ, cần đọc trạng thái nghiệp vụ |
| `404` + `application/problem+json` | Theo mặc định có HTTP error exception, không chuyển thành DTO thành công |
| `200` + body `text/plain` khi yêu cầu DTO | Có thể không có converter để chuyển từ text sang `QuoteResponse` |
| Body JSON thiếu hoặc sai kiểu trường | Có thể decode thành null/default hoặc ném lỗi tùy Jackson và schema |

Nếu API đảm bảo response thành công bắt buộc chứa `quoteId` và `amount`, **kiểm tra invariant sau deserialize**; Jackson chuyển đổi thành công không thay thế Bean Validation hoặc logic contract.

## 5. Vì sao `List.class` làm mất thông tin kiểu generic?

Java sử dụng **type erasure** cho phần lớn thông tin generic. Ở runtime, `List<UserDto>` và `List<Map<String,Object>>` đều có raw class là `List.class`. Ví dụ:

```java
record UserDto(long id, String displayName) {}

List<UserDto> users; // Kiểu source code có UserDto.
Class<?> raw = List.class; // Không mang thông tin phần tử UserDto.
```

Giả sử server trả:

```json
[
  {"id":1,"displayName":"An"},
  {"id":2,"displayName":"Bình"}
]
```

Cách gọi sau **không duy trì** kiểu phần tử:

```java
List rawUsers = client.get()
        .uri("/v1/users")
        .retrieve()
        .body(List.class);

// Với Jackson mặc định, phần tử thường là LinkedHashMap,
// không phải UserDto.
// UserDto first = (UserDto) rawUsers.get(0); // Có thể ClassCastException.
```

Ngay cả khi ép kiểu bằng cast không kiểm tra:

```java
@SuppressWarnings("unchecked")
List<UserDto> users = (List<UserDto>) (List<?>) rawUsers;
```

việc cast **không chuyển đổi** phần tử `LinkedHashMap` thành `UserDto`. Lỗi thường chỉ lộ ra sau đó khi lấy phần tử và dùng dưới kiểu `UserDto`.

**Giải pháp:** chuyển đầy đủ kiểu Java, bao gồm tham số generic, cho message converter bằng `ParameterizedTypeReference<T>`.


## 6. Dùng `ParameterizedTypeReference<T>` cho collection và generic

`org.springframework.core.ParameterizedTypeReference<T>` giữ lại mô tả generic bằng một **anonymous subclass**. Nhờ đó converter dựa trên Jackson có thể biết phần tử của danh sách là `UserDto`.

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.client.RestClient;

record UserDto(long id, String displayName) {}

RestClient client = RestClient.create("https://users.example");

ParameterizedTypeReference<List<UserDto>> userListType =
        new ParameterizedTypeReference<List<UserDto>>() {};

List<UserDto> users = client.get()
        .uri("/v1/users")
        .retrieve()
        .body(userListType);

if (users == null) {
    throw new IllegalStateException(
            "User API must return a JSON array");
}

for (UserDto user : users) {
    System.out.println(user.id() + " - " + user.displayName());
}
```

Cú pháp `new ParameterizedTypeReference<List<UserDto>>() {}` có phần `{}` rỗng vì nó tạo một subclass vô danh. Không thể thay bằng `new ParameterizedTypeReference<List<UserDto>>()`: constructor được thiết kế để thu thập generic metadata qua subclass.

### Dùng lại type token

Thông tin `Type` là bất biến và thích hợp để chia sẻ:

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

public final class ApiTypes {
    private ApiTypes() {}

    public static final ParameterizedTypeReference<List<UserDto>>
            USER_LIST = new ParameterizedTypeReference<>() {};
}
```

Khi có nhiều endpoint cùng trả `List<UserDto>`, dùng `ApiTypes.USER_LIST` giúp giảm lặp cú pháp và làm rõ contract. Tuy nhiên không cố tái sử dụng cùng type token cho các API trả JSON structure khác nhau chỉ vì cùng tên class.

### Đọc `ResponseEntity<List<T>>`

Nếu cần headers, ETag, pagination links hoặc status:

```java
import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<List<UserDto>> listType =
        new ParameterizedTypeReference<>() {};

ResponseEntity<List<UserDto>> response = client.get()
        .uri("/v1/users")
        .retrieve()
        .toEntity(listType);

int status = response.getStatusCode().value();
List<UserDto> body = response.getBody();
String etag = response.getHeaders().getETag();
```

`body(typeToken)` trả trực tiếp `T`, còn `toEntity(typeToken)` trả `ResponseEntity<T>`. **`ParameterizedTypeReference` mô tả kiểu body `T`**, nên không truyền `ParameterizedTypeReference<ResponseEntity<List<UserDto>>>` vào `body(...)` để mong Spring tự tạo ResponseEntity lồng trong body.

### Những kiểu dùng tốt với type token

```java
new ParameterizedTypeReference<List<UserDto>>() {};
new ParameterizedTypeReference<Map<String, UserDto>>() {};
new ParameterizedTypeReference<List<Map<String, String>>>() {};
new ParameterizedTypeReference<ApiEnvelope<UserDto>>() {};
new ParameterizedTypeReference<ApiEnvelope<List<UserDto>>>() {};
```

Các biểu thức ở trên là ví dụ **type token riêng lẻ**, không phải một block chương trình hoàn chỉnh; để compile phải có import các kiểu và định nghĩa DTO tương ứng. Với dữ liệu không rõ schema, `JsonNode.class` hoặc `Map<String,Object>` có thể phù hợp hơn, nhưng lúc đó code nghiệp vụ phải kiểm tra kiểu và field tường minh.

## 7. Generic lồng nhau: envelope, phân trang và kiểu trả về thực tế

API thường bọc response trong một envelope:

```json
{
  "requestId": "r-42",
  "data": {
    "content": [
      {"id":1,"displayName":"An"},
      {"id":2,"displayName":"Bình"}
    ],
    "page": 0,
    "totalPages": 3
  }
}
```

Các DTO Java tương ứng:

```java
import java.util.List;

record ApiEnvelope<T>(String requestId, T data) {}

record PageDto<T>(
        List<T> content,
        int page,
        int totalPages) {}

record UserDto(long id, String displayName) {}
```

Kiểu đúng của body là `ApiEnvelope<PageDto<UserDto>>`:

```java
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<ApiEnvelope<PageDto<UserDto>>> type =
        new ParameterizedTypeReference<>() {};

ApiEnvelope<PageDto<UserDto>> envelope = client.get()
        .uri(builder -> builder
                .path("/v1/users")
                .queryParam("page", 0)
                .build())
        .retrieve()
        .body(type);

if (envelope == null || envelope.data() == null) {
    throw new IllegalStateException("Missing page response");
}

for (UserDto user : envelope.data().content()) {
    System.out.println(user.displayName());
}
```

Nếu thay bằng `ApiEnvelope.class`, `data` là một kiểu runtime không được chuyên biệt hóa (với Jackson thường là `LinkedHashMap`). Sau đó cast sang `PageDto<UserDto>` sẽ không tự chuyển đổi cấu trúc bên trong.

**Lưu ý:** pagination JSON có thể dùng `items`, `results`, `content`, `nextCursor` hoặc một cấu trúc khác. Tên DTO trong bài chỉ là ví dụ; `ParameterizedTypeReference` **không sửa** JSON shape không khớp schema. Nếu server trả array `[...]` mà client chờ envelope object `{...}`, vẫn có thể phát sinh lỗi deserialization.

### `List<T>` trong một hàm generic: bẫy type erasure vẫn còn

Cách viết sau trông có vẻ generic:

```java
public <T> List<T> getAll(String path) {
    ParameterizedTypeReference<List<T>> type =
            new ParameterizedTypeReference<>() {};
    return client.get().uri(path).retrieve().body(type);
}
```

Nhưng type token được tạo ở đây chỉ có thể giữ `T` dưới dạng **type variable** của method, không biết chắc `T = UserDto` tại runtime. Không nên coi code này là một generic deserializer đủ an toàn.

Các hướng đúng:

- Nhận `ParameterizedTypeReference<List<T>>` từ caller.
- Nhận `Class<T>` rồi xây `Type` cụ thể bằng công cụ hỗ trợ generic như `ResolvableType`.
- Tạo type token tại nơi biết rõ `T` cụ thể, ví dụ `new ParameterizedTypeReference<List<UserDto>>() {}`.

Ví dụ helper đơn giản:

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.client.RestClient;

final class CollectionGateway {
    private final RestClient client;

    CollectionGateway(RestClient client) {
        this.client = client;
    }

    <T> List<T> getList(
            String path, ParameterizedTypeReference<List<T>> type) {
        List<T> result = client.get()
                .uri(path)
                .retrieve()
                .body(type);

        if (result == null) {
            throw new IllegalStateException("Expected a JSON array");
        }
        return result;
    }
}

// Caller biết chính xác kiểu:
// gateway.getList("/v1/users",
//     new ParameterizedTypeReference<List<UserDto>>() {});
```

Trong ứng dụng thật, tránh truyền path tùy ý từ dữ liệu không tin cậy; giữ base URL và đường dẫn API trong client để ngăn chuyển đích ngoài ý muốn.

## 8. Khi kiểu chỉ được biết ở runtime: `forType(Type)`

`ParameterizedTypeReference.forType(Type)` phù hợp với framework/helper khi thông tin kiểu được xây từ metadata phản chiếu (reflection), nhưng vẫn phải là `Type` có các tham số generic **đã được resolve**.

Ví dụ lấy type từ một field khai báo tường minh:

```java
import java.lang.reflect.Type;
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

record UserDto(long id, String displayName) {}

final class TypeDefinitions {
    List<UserDto> users;
}

Type type = TypeDefinitions.class
        .getDeclaredField("users")
        .getGenericType();

ParameterizedTypeReference<?> dynamicType =
        ParameterizedTypeReference.forType(type);

Object result = client.get()
        .uri("/v1/users")
        .retrieve()
        .body(dynamicType);
```

Ví dụ mô tả cách tạo token; `client` phải được khởi tạo trong phạm vi dùng. Biến `result` có kiểu biên dịch `Object` vì `dynamicType` được khai báo wildcard, nhưng converter vẫn nhận được thông tin `List<UserDto>` để deserialize. Ở các thư viện xây API động, việc an toàn kiểu tại caller cần được thiết kế thêm; cast không kiểm tra chỉ chuyển rủi ro sang nơi khác.

Spring `ResolvableType` cũng có khả năng biểu diễn kiểu generic runtime và cung cấp `Type` thích hợp. Tuy nhiên, nếu dữ liệu reflection chỉ là một `TypeVariable T` chưa có binding, `forType(...)` **không thể tự đoán T là lớp nghiệp vụ nào**. Bài toán là phải truyền đủ metadata, không phải chọn thêm một overload mà không thay đổi thông tin kiểu.

## 9. Tùy biến danh sách `HttpMessageConverter` và Jackson

`RestClient.Builder.messageConverters(...)` cho phép xem và thay đổi danh sách converter phục vụ RestClient. **Thứ tự có thể quan trọng** khi nhiều converter cùng hỗ trợ một kiểu và media type: Spring sẽ chọn converter phù hợp theo cơ chế của phiên bản đang chạy. Không tùy tiện bỏ tất cả converter mặc định chỉ để thay JSON converter nếu ứng dụng còn gửi `String`, `byte[]`, form hoặc multipart.

Ví dụ áp một `ObjectMapper` được cấu hình theo hợp đồng:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.web.client.RestClient;

ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule())
        .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true);

RestClient client = RestClient.builder()
        .baseUrl("https://api.example")
        .messageConverters(converters -> {
            converters.removeIf(converter ->
                    converter instanceof MappingJackson2HttpMessageConverter);
            converters.add(0,
                    new MappingJackson2HttpMessageConverter(mapper));
        })
        .build();
```

Ý nghĩa:

- `JavaTimeModule` cho phép Jackson xử lý nhiều kiểu ngày giờ của `java.time` khi được cấu hình đúng.
- `FAIL_ON_UNKNOWN_PROPERTIES = true` yêu cầu phát hiện field JSON mà DTO không nhận diện; tốt cho API contract chặt, nhưng có thể khiến client lỗi khi server bổ sung trường tương thích ngược.
- Đoạn mã loại converter JSON loại `MappingJackson2HttpMessageConverter` rồi thêm một converter cùng loại ở vị trí đầu, **giữ các converter khác**. Đó là lựa chọn minh họa cho Spring 6.x, không phải một thao tác mặc định nên áp lên mọi dự án.
- Nếu ứng dụng Spring Boot đã cấu hình sẵn `ObjectMapper`, naming strategy, module hoặc message converters, nên **tái sử dụng cấu hình được quản lý** thay vì tự tạo mapper mới rồi vô tình mất module/policy.
- Trong Spring 7 hoặc các phiên bản có Jackson stack khác, loại converter và API có thể thay đổi; chốt dependency version và kiểm thử lại.

### Không để một thay đổi Jackson âm thầm phá hợp đồng HTTP

Một số chính sách có ảnh hưởng nghiệp vụ lớn:

| Cấu hình/hành vi | Ảnh hưởng có thể xảy ra |
| --- | --- |
| `@JsonProperty("user_id")` hoặc naming strategy | Đổi tên trường JSON mà upstream gửi/nhận |
| `@JsonInclude(NON_NULL)` | Field Java null bị lược khỏi JSON request; có thể làm mất lệnh xóa trong PATCH |
| `@JsonInclude(NON_EMPTY)` | Chuỗi/mảng rỗng có thể không xuất hiện, làm sai hành vi cập nhật |
| Bỏ qua unknown properties | Tương thích tốt hơn với field mới nhưng có thể che thay đổi schema đáng báo động |
| Strict unknown-property handling | Phát hiện drift sớm nhưng có thể làm hỏng client trước field bổ sung hợp lệ |
| Date/time serialization và timezone | Làm đổi timestamp, đơn vị epoch, offset hoặc format |
| Numeric coercion | Có thể biến số/thập phân theo cách không phù hợp dữ liệu tài chính |
| Polymorphic deserialization | Cần whitelist kiểu/thiết kế an toàn, không bật default typing thiếu kiểm soát cho JSON không tin cậy |

Không “sửa lỗi decode” bằng cách bật các chế độ bỏ qua hoặc coercion rộng khắp mà không có test hợp đồng. Một API tài chính có thể cần `BigDecimal` và phân biệt precision nghiêm ngặt thay vì deserialize qua `double`.

### Converter được dùng lại giữa các lời gọi

Sau khi `RestClient` được dựng, giữ cấu hình tương đối bất biến để dùng đa luồng. `ObjectMapper` có thể được chia sẻ an toàn trong cách sử dụng thông thường khi mọi cấu hình hoàn tất **trước khi sử dụng đồng thời**; không đổi serializer/module giữa lúc các request đang chạy. Một số converter hoặc serializer tùy biến có state riêng, cần tự thiết kế thread-safety.


## 10. Media type đặc thù, sai Content-Type và lựa chọn converter

Nhiều API nội bộ dùng media type riêng như `application/vnd.example.user+json`. Suffix `+json` biểu thị cấu trúc JSON theo quy ước media type, nên Jackson JSON converter trong Spring 6.x thường hỗ trợ nhóm `application/*+json`. Tuy nhiên, phải kiểm tra converter và danh sách supported media types của **phiên bản ứng dụng đang chạy**.

Ví dụ yêu cầu media type riêng:

```java
import org.springframework.http.MediaType;

MediaType vendorJson =
        MediaType.parseMediaType("application/vnd.example.user+json");

UserDto user = client.get()
        .uri("/v1/users/{id}", 42)
        .accept(vendorJson)
        .retrieve()
        .body(UserDto.class);
```

Nếu server đáp ứng với `Content-Type: application/vnd.example.user+json` và JSON đúng schema, converter JSON phù hợp có thể giải mã mà không phải viết converter mới. Nếu server trả `text/plain` nhưng body chứa `{"id":42}`, không nên tự mở rộng Jackson converter tới **mọi** media type chỉ để bù lỗi upstream. Một thay đổi rộng như vậy có thể khiến client cố parse HTML lỗi, plaintext hoặc binary thành JSON, làm mất tín hiệu contract sai.

### Lỗi thường gặp và cách chẩn đoán

| Tình huống | Biểu hiện có thể thấy | Cách xử lý |
| --- | --- | --- |
| Không có JSON converter trong danh sách | Không có converter đọc/ghi được DTO dưới `application/json` | Kiểm tra dependency và danh sách converter của builder |
| Response trả `text/plain` thay vì `application/json` | Không đọc được thành DTO; có thể gặp lỗi không có converter phù hợp | Sửa response Content-Type hoặc dùng adapter riêng có chính sách rõ |
| Server trả HTML lỗi nhưng HTTP `200` | Converter JSON ném lỗi parse | Báo lỗi contract/upstream; không tự coi HTML là kết quả thành công |
| Response JSON array, đích là DTO object | Mismatched JSON shape | Sửa kiểu đích hoặc hợp đồng API |
| Response JSON object, đích là `List<UserDto>` | Không khớp array/object | Dùng envelope/page DTO nếu API bọc kết quả |
| Tên field đổi từ `id` sang `user_id` | DTO nhận giá trị mặc định/null hoặc lỗi strict mode | Kiểm tra `@JsonProperty`, naming strategy và schema |
| Java time hoặc enum không tương thích | Lỗi deserialize, đôi khi xuất hiện sau khi nhận status 2xx | Đồng bộ Jackson modules, định dạng ngày và cách map enum |
| JSON quá lớn, đọc nguyên thành `byte[]` hoặc `List<T>` | Tăng heap, GC và có thể OutOfMemoryError | Phân trang, giới hạn body hoặc streaming theo contract |

**Lỗi decode không phải lỗi HTTP status.** Một HTTP `200` có thể đã được nhận đầy đủ ở transport, nhưng ứng dụng chưa thể xác nhận dữ liệu nghiệp vụ vì body sai schema. Cần giữ status và nguyên nhân decode riêng trong telemetry, thay vì tái phân loại nó thành HTTP `500` do upstream.

### Khi nào thực sự cần custom converter?

Chỉ tạo `HttpMessageConverter` tùy biến khi API yêu cầu một định dạng không được converter hiện có hỗ trợ hoặc cần quy tắc serialization/streaming đặc thù. Ví dụ một dịch vụ dùng CSV với kiểu `List<InventoryRow>` có thể cần parser CSV có schema, charset, giới hạn kích thước và chính sách escape rõ ràng. Nếu chỉ cần nhận một file CSV về để lưu xuống đĩa, không nhất thiết phải biến nó thành DTO ngay; có thể dùng `exchange(...)` để copy body stream.

Custom converter phải được kiểm tra cả hai chiều `canRead`/`canWrite`, các media type, lỗi khi input hỏng và thread safety. Đặt converter quá rộng hoặc sai thứ tự có thể khiến nó chiếm request/response vốn nên do Jackson, String hoặc Resource converter xử lý.

## 11. Xử lý lỗi HTTP và lỗi chuyển đổi ở đúng tầng

`RestClient.retrieve()` mặc định xử lý response HTTP 4xx/5xx bằng status handler, thường ném `RestClientResponseException` (hoặc lớp con). Khi một response 2xx có body không thể chuyển thành kiểu đích, vấn đề là **deserialization**, không phải lỗi status. Khi không nhận được HTTP response vì timeout hoặc reset, vấn đề lại thuộc transport.

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

final class UserDirectoryGateway {
    private static final ParameterizedTypeReference<List<UserDto>> USER_LIST =
            new ParameterizedTypeReference<>() {};

    private final RestClient client;

    UserDirectoryGateway(RestClient client) {
        this.client = client;
    }

    List<UserDto> listUsers() {
        try {
            List<UserDto> users = client.get()
                    .uri("/v1/users")
                    .retrieve()
                    .body(USER_LIST);

            if (users == null) {
                throw new IllegalStateException(
                        "User API returned no array");
            }
            return users;
        } catch (RestClientResponseException httpError) {
            // Có HTTP status/headers; phân loại theo contract API.
            int status = httpError.getStatusCode().value();
            throw new IllegalStateException(
                    "User API returned HTTP " + status, httpError);
        } catch (ResourceAccessException transportError) {
            // Có thể DNS/connect/read timeout; không tự tạo HTTP status giả.
            throw new IllegalStateException(
                    "User API transport failure", transportError);
        } catch (RestClientException conversionOrOtherError) {
            // Có thể lỗi converter, schema hoặc xử lý request.
            throw new IllegalStateException(
                    "User API conversion/request failure",
                    conversionOrOtherError);
        }
    }
}
```

Ví dụ dùng `IllegalStateException` để minh họa cách giữ `cause`; trong ứng dụng thực, dùng các domain exception/result type riêng để caller không phải đoán theo chuỗi message. Không log nguyên error body hoặc URI chứa token; dùng endpoint template, status, loại lỗi và correlation ID.

### Status handler không tự chuyển error payload thành success DTO

Nếu muốn ánh xạ 404 của endpoint tra cứu người dùng:

```java
UserDto user = client.get()
        .uri("/v1/users/{id}", 42)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new UserNotFoundException("User not found");
                })
        .body(UserDto.class);
```

Ở đây `UserNotFoundException` là loại exception nghiệp vụ do ứng dụng tự định nghĩa. Callback `onStatus(...)` xử lý HTTP status, không phải `HttpMessageConverter`. Nó không cần cố dùng DTO thành công để parse JSON lỗi. Cần phân biệt các `404` theo hợp đồng: 404 lookup user có thể khác với 404 của status API cho một operation đang đồng bộ.

Nếu cần đọc error body có cấu trúc như `application/problem+json`, hãy dùng status handler hoặc bắt `RestClientResponseException` rồi giải mã **có giới hạn**, giữ HTTP status ngay cả khi JSON lỗi hỏng. Không phụ thuộc vào một `ParameterizedTypeReference<ApiEnvelope<UserDto>>` để đọc cả error object lẫn success object.

### Không tự retry do lỗi converter

Nếu response `200` đã được nhận nhưng body không giải mã được, việc tự retry GET có thể hợp lý trong một số tình huống tạm thời; tuy nhiên nguyên nhân thường là **schema drift** hoặc server sai contract, retry không sửa lỗi. Với POST có side effect, việc retry sau khi parse response thất bại có thể tạo tác vụ trùng: server có thể đã commit và chỉ response bị lỗi. Cần idempotency key/status lookup hoặc trạng thái UNKNOWN thay vì phát POST mới.

## 12. Streaming, giới hạn kích thước và vòng đời response

Dùng `body(byte[].class)` hoặc `body(String.class)` thuận tiện cho nội dung nhỏ, nhưng toàn bộ body có thể được giữ trong bộ nhớ. Tương tự, deserialize `List<UserDto>` của hàng triệu phần tử là một cách tiêu thụ tài nguyên lớn dù generic type được khai báo chính xác.

Với file hoặc body lớn, nên thiết kế API có **pagination**, chunking hoặc streaming. `RestClient.exchange(...)` cho phép nhận `ClientHttpResponse` và xử lý stream ngay trong phạm vi callback.

Ví dụ tải file CSV, kiểm tra status rồi copy stream:

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.web.client.RestClient;

Path outputPath = Path.of("report.csv");

Path saved = client.get()
        .uri("/v1/reports/daily")
        .exchange((request, response) -> {
            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IOException(
                        "Report API returned HTTP " +
                        response.getStatusCode().value());
            }

            try (OutputStream output =
                    Files.newOutputStream(outputPath)) {
                response.getBody().transferTo(output);
            }
            return outputPath;
        });
```

Trong ví dụ này `client` đã được cấu hình từ trước; path là minh họa, cần dùng nơi lưu an toàn và quyền truy cập phù hợp trong sản phẩm. `exchange(...)` **không áp dụng status handler mặc định của `retrieve()`**: callback phải tự kiểm tra status, giới hạn content, media type và lỗi. Với file lớn, cần thêm quota, giới hạn byte, kiểm tra checksum nếu contract hỗ trợ, cơ chế ghi file tạm rồi đổi tên sau khi nhận đủ, và xóa file dở khi thất bại.

**Không trả `InputStream` của `ClientHttpResponse` ra ngoài callback** nếu phạm vi response/connection đã được đóng sau khi callback kết thúc. Điều đó có thể dẫn đến đọc stream đã đóng và rò rỉ tài nguyên. Khi cần xử lý streaming, thực hiện trong callback hoặc dùng transport/API streaming có vòng đời sở hữu rõ.

### Những lựa chọn không thay thế nhau

- `body(ParameterizedTypeReference<List<T>>)`: giải mã một collection có cấu trúc; vẫn có thể nạp toàn bộ body.
- `body(byte[].class)`: giữ nguyên bytes; không kiểm tra JSON schema.
- `body(String.class)`: đọc text với converter phù hợp; không tạo model typed.
- `toBodilessEntity()`: nhận status/headers khi không cần body; không phải “deserialize thành `Void` rồi đoán kết quả”.
- `exchange(...)`: kiểm soát trực tiếp response; có trách nhiệm status handling, stream consumption và cleanup.

## 13. Kiểm thử converter và generic type bằng MockRestServiceServer

`MockRestServiceServer` của `spring-test` hỗ trợ gắn vào `RestClient.Builder` để giả lập HTTP request/response mà không gọi mạng. Đây là cách kiểm tra converter thực sự được cấu hình: tránh chỉ thử một `ObjectMapper` riêng rồi kết luận toàn bộ `RestClient` chắc chắn dùng cùng mapper.

### Test: JSON array thành `List<UserDto>`

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RestClientGenericResponseTest {
    record UserDto(long id, String displayName) {}

    @Test
    void readsTypedUserList() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://users.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder.build();

        server.expect(requestTo("https://users.example/v1/users"))
                .andRespond(withSuccess(
                        "[{\"id\":1,\"displayName\":\"An\"}]",
                        MediaType.APPLICATION_JSON));

        ParameterizedTypeReference<List<UserDto>> type =
                new ParameterizedTypeReference<>() {};

        List<UserDto> users = client.get()
                .uri("/v1/users")
                .retrieve()
                .body(type);

        assertNotNull(users);
        assertEquals(1, users.size());
        assertInstanceOf(UserDto.class, users.get(0));
        assertEquals("An", users.get(0).displayName());
        server.verify();
    }
}
```

Nếu thay `body(type)` bằng `body(List.class)`, assertion về kiểu phần tử sẽ không còn là một điều được bảo đảm. Test này phát hiện lỗi generic metadata bị mất trước khi code nghiệp vụ sử dụng phần tử.

### Test: DTO Java thành JSON request

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RestClientWriteConverterTest {
    record QuoteRequest(String sku, int quantity) {}
    record QuoteResponse(String quoteId, long amount, String currency) {}

    @Test
    void sendsJsonBodyAndReadsResponse() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://pricing.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        RestClient client = builder.build();

        server.expect(requestTo("https://pricing.example/v1/quotes"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(content().json(
                        "{\"sku\":\"SKU-42\",\"quantity\":2}"))
                .andRespond(withSuccess(
                        "{\"quoteId\":\"q-42\","
                        + "\"amount\":129000,\"currency\":\"VND\"}",
                        MediaType.APPLICATION_JSON));

        QuoteResponse response = client.post()
                .uri("/v1/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .body(new QuoteRequest("SKU-42", 2))
                .retrieve()
                .body(QuoteResponse.class);

        assertNotNull(response);
        assertEquals("q-42", response.quoteId());
        server.verify();
    }
}
```

### Test: sai media type không được âm thầm chấp nhận

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

class RestClientUnexpectedMediaTypeTest {
    record UserDto(long id, String displayName) {}

    @Test
    void rejectsTextWhenDtoExpectsJson() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://users.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        RestClient client = builder.build();

        server.expect(requestTo("https://users.example/v1/users/42"))
                .andRespond(withSuccess(
                        "{\"id\":42,\"displayName\":\"An\"}",
                        MediaType.TEXT_PLAIN));

        assertThrows(RestClientException.class,
                () -> client.get()
                        .uri("/v1/users/42")
                        .retrieve()
                        .body(UserDto.class));

        server.verify();
    }
}
```

Dùng lớp exception cơ sở trong test minh họa để không ràng buộc vào tên subclass vốn có thể khác theo phiên bản converter. Trong dự án thực tế, kiểm tra thêm category lỗi phù hợp để chắc chắn lỗi đến từ media type chứ không phải một lỗi config khác.

### Ma trận test nên có

| Trường hợp | Kết quả cần assert |
| --- | --- |
| JSON object đúng schema → `UserDto.class` | Các field đúng kiểu và giá trị |
| JSON array → `List<UserDto>` | Từng phần tử là DTO, không phải `LinkedHashMap` |
| Envelope → `ApiEnvelope<PageDto<UserDto>>` | Generic nested được deserialize đúng |
| `204 No Content` | Không ép parse DTO hoặc kết luận body null là thất bại HTTP |
| JSON literal `null`, object `{}` | Ứng dụng phân biệt theo contract |
| Response `text/plain` cho DTO | Tín hiệu media type không phù hợp |
| JSON sai cú pháp hoặc shape | Lỗi decode được phân loại riêng với HTTP 4xx/5xx |
| HTTP `404` + error JSON | Status handler xử lý; không parse error thành DTO thành công |
| JSON chứa field mới | Policy unknown-property hoạt động đúng như cấu hình |
| JSON ngày giờ, số lớn và Unicode | Module, precision và charset phù hợp |
| Request chứa `null`/omitted | Kiểm tra đúng bytes/body JSON sau converter |
| Response rất lớn hoặc bị cắt giữa chừng | Giới hạn tài nguyên, không báo thành công dữ liệu thiếu |
| Read timeout sau POST ghi dữ liệu | Không retry mù quáng; lưu và đối soát operation |

MockRestServiceServer thích hợp cho kiểm thử status, body và converter. Để xác minh **connect/read timeout**, đóng socket giữa response, TLS hoặc hành vi pooling, cần thêm integration test với HTTP server local thật (ví dụ MockWebServer/WireMock) và `ClientHttpRequestFactory` giống môi trường triển khai.


## 14. Bài tập tình huống: API đơn hàng phân trang và lỗi schema

Một hệ thống bán hàng sử dụng Spring `RestClient` gọi API đối tác:

- `GET /v2/orders?page=0` trả `application/json` với envelope chứa một trang đơn hàng.
- `POST /v2/orders` nhận JSON DTO và có thể trả `201 Created` hoặc `202 Accepted`.
- Khi có lỗi, API trả `application/problem+json` với status `4xx`/`5xx`.
- Một số đơn hàng có timestamp và tổng tiền cần giữ precision; không được làm tròn sai.
- Client hiện dùng `body(ApiEnvelope.class)` rồi cast phần `data` sang `PageDto<OrderDto>`.

Response danh sách:

```json
{
  "requestId": "r-918",
  "data": {
    "content": [
      {
        "id": "o-42",
        "total": 129000.50,
        "currency": "VND",
        "createdAt": "2026-12-10T10:15:30Z"
      }
    ],
    "page": 0,
    "totalPages": 4
  }
}
```

### Thiết kế model và typed response

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

record OrderDto(
        String id,
        BigDecimal total,
        String currency,
        Instant createdAt) {}

record PageDto<T>(
        List<T> content,
        int page,
        int totalPages) {}

record ApiEnvelope<T>(String requestId, T data) {}

ParameterizedTypeReference<ApiEnvelope<PageDto<OrderDto>>> orderPageType =
        new ParameterizedTypeReference<>() {};

ApiEnvelope<PageDto<OrderDto>> result = client.get()
        .uri(builder -> builder
                .path("/v2/orders")
                .queryParam("page", 0)
                .build())
        .retrieve()
        .body(orderPageType);
```

Để code này hoạt động, converter JSON phải dùng Jackson với cấu hình Java Time tương ứng (ví dụ `JavaTimeModule`), nhận đúng cấu trúc JSON và kiểu `BigDecimal` cho giá trị tiền. Khi server thay đổi trường `createdAt` hoặc `total`, client phải có validation/hợp đồng giúp phát hiện sai lệch thay vì silently trả null/0 rồi ghi dữ liệu không chính xác.

**Tại sao cách cũ sai?** Vì `body(ApiEnvelope.class)` không giữ được thông tin `T` của envelope; Jackson có thể đọc `data` thành `LinkedHashMap`. Ép kiểu sang `PageDto<OrderDto>` bằng cast không chuyển đổi object và không bảo toàn type safety.

### Ba tình huống phải thiết kế khác nhau

1. **Response 200 đúng JSON nhưng `data.content` rỗng:** đây có thể là trang không có đơn hàng, không phải lỗi converter. Kiểm tra `page` và `totalPages` theo hợp đồng.
2. **Response 200 có trường `createdAt` không đúng format:** converter hoặc validation báo lỗi contract. Retry chỉ vì deserialize thất bại thường không hữu ích; cần cảnh báo API schema drift.
3. **POST tạo đơn trả 201 nhưng response body bị cắt giữa chừng:** server có thể đã tạo đơn; không tự phát POST thứ hai với operation ID mới. Cần idempotency key và khả năng tra cứu đơn theo ID nghiệp vụ.

### Bài tập tự kiểm tra

1. Vì sao `List.class` không cho Jackson biết kiểu phần tử trong response?
2. `ParameterizedTypeReference<List<OrderDto>>` có đọc được JSON envelope `{"data":...}` không? Vì sao?
3. Sự khác nhau giữa `body(orderPageType)` và `toEntity(orderPageType)` là gì?
4. Nếu server trả `Content-Type: text/plain` nhưng bytes là JSON, nên sửa ở đâu?
5. Tại sao `body(String.class)` không tự ánh xạ nội dung JSON sang `OrderDto`?
6. Làm sao kiểm tra custom `ObjectMapper` của RestClient thực sự chứa module để đọc `Instant`?
7. Tại sao `@JsonInclude(NON_EMPTY)` có thể gây lỗi nếu PATCH muốn gửi một danh sách rỗng để xóa các phần tử?
8. Một HTTP `202` chứa operation ID đã deserialize đúng: đã đủ bằng chứng nghiệp vụ hoàn tất chưa?
9. Nếu code chuyển generic response sang raw `Map.class` rồi cast sâu, rủi ro nằm ở đâu?
10. Khi nào nên chọn `exchange(...)` và stream thay vì `body(byte[].class)`?

**Gợi ý:** (1) Type erasure. (2) Không, shape object khác array. (3) `toEntity` giữ status/headers, token mô tả kiểu body. (4) Ưu tiên sửa contract Content-Type ở server hoặc adapter giới hạn phạm vi. (5) String converter đọc text, không tạo DTO typed. (6) Test RestClient với JSON timestamp thật. (7) Serializer có thể omit empty collection, làm mất ý định cập nhật. (8) Không, chỉ là accepted. (9) Thông tin kiểu phần tử bị mất, cast không chuyển đổi dữ liệu. (10) Khi payload lớn, streaming hoặc cần kiểm soát trực tiếp đọc/giới hạn response.

## 15. Checklist triển khai và những sai lầm cần tránh

- [ ] Xác nhận phiên bản **Spring RestClient** và những `HttpMessageConverter` thực tế đã đăng ký.
- [ ] Phân biệt `Content-Type` của request, `Accept` của request và `Content-Type` của response.
- [ ] Với DTO đơn, dùng `body(MyDto.class)`; với collection/envelope generic, dùng `ParameterizedTypeReference<T>` đầy đủ.
- [ ] Không dùng `List.class` rồi cast thành `List<MyDto>`; raw list không có thông tin kiểu phần tử.
- [ ] Không tạo type token chứa `T` chưa được resolve trong một method generic rồi mong runtime tự suy ra kiểu.
- [ ] Với envelope/page, kiểm tra **JSON shape** có đúng kiểu generic lồng nhau hay không.
- [ ] Kiểm tra Jackson modules, naming policy, date/time, số tiền/precision, enum và chính sách unknown properties.
- [ ] Xác định null, omitted, empty string/list theo contract; tránh Jackson inclusion thay đổi request ngoài ý muốn.
- [ ] Giữ cấu hình `RestClient` và `ObjectMapper` ổn định trước khi dùng đồng thời; tái sử dụng client/connection pool.
- [ ] Chỉ thêm custom converter khi có format/hợp đồng rõ; không mở rộng media type thiếu kiểm soát.
- [ ] Không xử lý response lỗi 4xx/5xx như DTO thành công; ánh xạ status và error body ở tầng thích hợp.
- [ ] Phân biệt lỗi HTTP, lỗi converter và lỗi transport; không tự gộp thành “dịch vụ không tồn tại”.
- [ ] Không retry POST có side effect chỉ vì đọc/deserialize response thất bại; xử lý trạng thái nghiệp vụ UNKNOWN theo contract.
- [ ] Dùng `exchange(...)`/streaming hoặc phân trang với response lớn; không nạp payload vô hạn vào `byte[]` hoặc `List<T>`.
- [ ] Test typed list, generic nested, request JSON, `204`, wrong media type, malformed JSON, unknown fields và error status.
- [ ] Kết hợp unit/integration test converter với kiểm thử mạng bất thường và cơ chế retry/idempotency.
- [ ] Ghi log endpoint template, status, error category, correlation ID; không ghi authorization token hoặc toàn bộ payload nhạy cảm.

### Tài liệu tham khảo

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — cách xây dựng, gửi request, giải mã response và cấu hình RestClient.
- [Spring Framework — HTTP Message Conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html) — cơ chế `HttpMessageConverter` và các loại converter thông dụng.
- [Spring Framework — RestClient Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html) — `RestClient`, builder, request và response API.
- [Spring Framework — HttpMessageConverter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/converter/HttpMessageConverter.html) — khả năng đọc/ghi theo class và media type.
- [Spring Framework — ParameterizedTypeReference Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/ParameterizedTypeReference.html) — generic type token, `getType()` và `forType(Type)`.
- [Spring Framework — MappingJackson2HttpMessageConverter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/converter/json/MappingJackson2HttpMessageConverter.html) — Jackson JSON message conversion trong Spring 6.x.
- [Spring Framework — MockRestServiceServer Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — kiểm thử request/response của RestClient bằng mock server.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — serialization, deserialization, generic types và cấu hình ObjectMapper.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — media type, status và ý nghĩa HTTP request/response.
