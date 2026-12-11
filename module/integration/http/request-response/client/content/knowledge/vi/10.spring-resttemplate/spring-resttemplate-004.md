# ParameterizedTypeReference cho kiểu dữ liệu generic

Khi gọi API trả về một danh sách JSON bằng Spring `RestTemplate`, cú pháp `getForObject(url, List.class)` trông có vẻ đủ. Tuy nhiên, nếu dữ liệu cần chuyển thành `List<ProductDto>`, trình giải mã có thể chỉ tạo một `List<LinkedHashMap>`: Java class `List.class` không chứa thông tin về kiểu phần tử `ProductDto`. Tình huống tương tự xảy ra với `Map<String, List<ProductDto>>`, wrapper `ApiResult<T>` hoặc phản hồi phân trang `PageEnvelope<ProductDto>`.

**`ParameterizedTypeReference<T>` giúp truyền đầy đủ thông tin kiểu generic cho bộ chuyển đổi HTTP message của Spring**. Trong chương **Spring RestTemplate** thuộc module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, bài này giải thích type erasure, cách xây token kiểu, gọi `exchange(...)` đúng, xử lý response và lỗi mạng, cũng như kiểm thử dữ liệu generic. Đây là một phần của thiết kế HTTP client tin cậy bên cạnh URI, header, phương thức, xác thực, timeout, retry và quản lý kết nối.

## 1. Bài toán: JSON trả về một tập sản phẩm

Ứng dụng đặt hàng gọi dịch vụ kho:

~~~http
GET /api/stocks?warehouse=HCM HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
~~~

Server phản hồi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[
  {"sku":"SKU-42","available":7},
  {"sku":"SKU-43","available":0}
]
~~~

Mô hình Java mong muốn (ví dụ dùng Java 17+, phù hợp các dự án Spring Framework 6):

~~~java
public record ProductDto(String sku, int available) {}
~~~

Kết quả cần là **`List<ProductDto>`**, để có thể truy cập `products.get(0).available()` với kiểm tra kiểu ở thời điểm biên dịch. Nếu trong danh sách lại có các `Map`, lỗi chỉ xuất hiện khi cast hoặc gọi phương thức trên phần tử: chương trình compile được nhưng chạy thất bại.

### Lời gọi dễ mắc lỗi

~~~java
RestTemplate restTemplate = new RestTemplate();

List<?> products = restTemplate.getForObject(
        "https://inventory.example/api/stocks?warehouse=HCM",
        List.class);

Object first = products.get(0);
System.out.println(first.getClass()); // Thường: LinkedHashMap với Jackson.
~~~

`List.class` mô tả collection thô, không mô tả phần tử. Với `MappingJackson2HttpMessageConverter` thông thường, JSON object bên trong có thể được giải mã thành `LinkedHashMap<String, Object>`. Không nên xử lý bằng cách cast cả danh sách:

~~~java
// KHÔNG NÊN: cast không tạo ra ProductDto ở bên trong.
@SuppressWarnings("unchecked")
List<ProductDto> products = (List<ProductDto>)
        restTemplate.getForObject(url, List.class);

ProductDto first = products.get(0); // Có thể ClassCastException.
~~~

Đây là kết quả của **type erasure** kết hợp với việc truyền thiếu thông tin generic cho converter, không phải lỗi chỉ riêng Jackson.

## 2. Vì sao List.class không đủ? Type erasure trong Java

Ở lúc biên dịch, Java phân biệt:

~~~java
List<ProductDto> products;
List<String> names;
List<Map<String, Object>> rawRecords;
~~~

Nhưng khi chỉ hỏi class của đối tượng:

~~~java
List<ProductDto> products = List.of(new ProductDto("SKU-42", 7));
System.out.println(products.getClass()); // Một implementation List.
~~~

Tham số generic thường bị **xóa khỏi kiểu runtime của instance**. Không tồn tại biểu thức `List<ProductDto>.class` hợp lệ trong Java. `List.class` là class token của raw type `List`; nó không mang `ProductDto`.

Mặt khác, Java reflection có thể giữ một số **khai báo generic** trong `java.lang.reflect.Type`, đặc biệt `ParameterizedType`:

| Dạng | Ví dụ | Thông tin runtime có thể biểu diễn |
| --- | --- | --- |
| `Class<?>` | `ProductDto.class` | Một kiểu không generic, hoặc raw class |
| `Class<?>` | `List.class` | Collection nhưng không biết kiểu phần tử |
| `ParameterizedType` | `List<ProductDto>` | Raw type `List` cùng type argument `ProductDto` |
| `ParameterizedType` lồng nhau | `ApiResult<List<ProductDto>>` | Giữ được từng lớp generic |
| `TypeVariable` | `T` trong method `<T>` | Một biến kiểu chưa chắc đã được giải thành class cụ thể |

**`ParameterizedTypeReference` là “type token”**: nó chụp một khai báo kiểu generic cụ thể thành `Type` để thư viện chuyển đổi JSON có thể đọc đúng từng phần tử. Nó không thay đổi cơ chế type erasure của JVM và cũng không tự parse JSON.

~~~mermaid
flowchart TD
    A["JSON response body"] --> B["RestTemplate.exchange(...)"]
    B --> C["ParameterizedTypeReference<List<ProductDto>>"]
    C --> D["java.lang.reflect.Type"]
    D --> E["HttpMessageConverter có hỗ trợ generic"]
    E --> F["Jackson xây List có phần tử ProductDto"]
    F --> G["ResponseEntity<List<ProductDto>>"]
~~~

Để chuyển được JSON, còn cần converter hỗ trợ media type và kiểu dữ liệu, ví dụ converter dựa trên Jackson và response `Content-Type: application/json` phù hợp.

## 3. Cú pháp chuẩn: exchange(...) + ParameterizedTypeReference

`RestTemplate.exchange(...)` có overload nhận `ParameterizedTypeReference<T>` để truyền response type đầy đủ; các shortcut như `getForObject(..., Class<T>)` chỉ nhận class token.

Ví dụ gọi API JSON với Bearer token và URI template:

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

RestTemplate restTemplate = new RestTemplate(); // Tạo dùng chung trong ứng dụng.

HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth(accessToken); // Lấy token theo lần gọi, không hard-code.

HttpEntity<Void> entity = new HttpEntity<>(headers);

ParameterizedTypeReference<List<ProductDto>> responseType =
        new ParameterizedTypeReference<List<ProductDto>>() {};

ResponseEntity<List<ProductDto>> response = restTemplate.exchange(
        "https://inventory.example/api/stocks?warehouse={warehouse}",
        HttpMethod.GET,
        entity,
        responseType,
        "HCM");

List<ProductDto> products = response.getBody();
if (products == null) {
    throw new IllegalStateException("Inventory response has no body");
}

for (ProductDto product : products) {
    System.out.println(product.sku() + ": " + product.available());
}
~~~

Đoạn code minh họa nằm trong một method đã có biến `accessToken`, DTO `ProductDto` và các import phù hợp. Domain `inventory.example` chỉ là địa chỉ ví dụ. Khi chạy thực tế cần cấu hình request factory, giới hạn timeout, parse/validate schema và phân loại lỗi.

Giải thích từng tham số:

| Tham số | Giá trị | Vai trò |
| --- | --- | --- |
| URL có `{warehouse}` | `.../stocks?warehouse={warehouse}` | Để Spring mở rộng/mã hóa giá trị tham số theo URI template |
| `HttpMethod.GET` | Phương thức HTTP | Yêu cầu đọc dữ liệu, không nên có tác dụng phụ |
| `HttpEntity<Void>` | Headers, không có body | Mang `Accept` và `Authorization` của request |
| `ParameterizedTypeReference<List<ProductDto>>` | Type token | Converter biết phải tạo phần tử `ProductDto` |
| `"HCM"` | URI variable | Thay cho placeholder đã khai báo |
| `ResponseEntity<List<ProductDto>>` | Status + headers + body | Kết quả đã giải mã, body có thể vắng mặt |

**Hai lớp generic rất dễ nhầm:** tham số `responseType` ở đây là **`List<ProductDto>`**, không phải `ResponseEntity<List<ProductDto>>`. `exchange` tự bọc nội dung đã giải mã vào `ResponseEntity<T>`. Nếu token chứa `ResponseEntity<...>` thì converter sẽ cố giải mã JSON body như đối tượng `ResponseEntity`, không đúng hợp đồng.

### Lý do có dấu ngoặc nhọn rỗng {}

~~~java
new ParameterizedTypeReference<List<ProductDto>>() {}
~~~

Đây là một **anonymous subclass** của `ParameterizedTypeReference`. Qua supertype declaration, Spring lấy được `Type` chứa `List<ProductDto>`. Nếu chỉ dùng raw class `new ParameterizedTypeReference() {}` thì thông tin phần tử đã mất; nếu viết `new ParameterizedTypeReference<List<ProductDto>>()` (thiếu `{}`), không thể khởi tạo trực tiếp lớp abstract.

Có thể dùng Java diamond operator với anonymous class trong Java hiện đại, nhưng viết đầy đủ type như trên giúp ví dụ rõ ràng và ít phụ thuộc vào suy luận generic.

### Dùng lại type token giữa nhiều request

Với cùng hợp đồng response, type token không chứa trạng thái của từng request. Có thể khai báo thành hằng số:

~~~java
private static final ParameterizedTypeReference<List<ProductDto>> PRODUCT_LIST =
        new ParameterizedTypeReference<List<ProductDto>>() {};
~~~

Đặt bên trong một gateway và tái sử dụng cho nhiều lần gọi. Tạo token mới mỗi lần không thường là chi phí lớn, nhưng hằng số giúp kiểm soát kiểu duy nhất và tránh lặp mã. **Không đưa token xác thực hoặc dữ liệu giao dịch vào type token**; các giá trị đó thuộc headers/body của từng request.

## 4. So sánh các cách nhận kết quả

| Cách gọi | Kiểu mong muốn | Điều xảy ra |
| --- | --- | --- |
| `getForObject(url, ProductDto.class)` | `ProductDto` | Đúng cho JSON object đơn |
| `getForObject(url, ProductDto[].class)` | `ProductDto[]` | Đúng cho JSON array DTO đơn giản |
| `getForObject(url, List.class)` | `List<?>` | Mất kiểu phần tử; Jackson thường tạo `Map` |
| `exchange(..., ProductDto.class)` | `ResponseEntity<ProductDto>` | Đúng cho body không generic |
| `exchange(..., new ParameterizedTypeReference<List<ProductDto>>() {})` | `ResponseEntity<List<ProductDto>>` | Giữ kiểu phần tử |
| `exchange(..., new ParameterizedTypeReference<ApiResult<List<ProductDto>>>() {})` | Wrapper generic lồng nhau | Giữ các lớp kiểu khi converter hỗ trợ |

Nếu API chỉ trả **mảng DTO**, `ProductDto[].class` là giải pháp hợp lệ và đơn giản:

~~~java
ProductDto[] array = restTemplate.getForObject(url, ProductDto[].class);
List<ProductDto> products = array == null ? List.of() : List.of(array);
~~~

Tuy nhiên, không có `ApiResult<List<ProductDto>>.class` hay `Map<String, List<ProductDto>>.class`. Với kiểu generic hoặc nhiều lớp wrapper, `ParameterizedTypeReference` rõ ràng hơn và mở rộng tốt.

## 5. Kiểu generic lồng nhau: List, Map, envelope, phân trang

Trong tích hợp dịch vụ, server thường bọc body bằng metadata, cursor, phân trang hoặc nhóm dữ liệu. Type token giữ được kiểu chi tiết của **toàn bộ cây dữ liệu**, miễn là DTO và converter phù hợp.

### 5.1. Map chứa danh sách

Giả sử API trả tồn kho theo từng kho:

~~~json
{
  "HCM": [{"sku": "SKU-42", "available": 7}],
  "HN": [{"sku": "SKU-42", "available": 4}]
}
~~~

Java:

~~~java
ParameterizedTypeReference<Map<String, List<ProductDto>>> byWarehouse =
        new ParameterizedTypeReference<Map<String, List<ProductDto>>>() {};

ResponseEntity<Map<String, List<ProductDto>>> response =
        restTemplate.exchange(
                "https://inventory.example/api/stocks/grouped",
                HttpMethod.GET,
                entity,
                byWarehouse);

Map<String, List<ProductDto>> groups = response.getBody();
~~~

Khi chuyển đổi đúng, `groups.get("HCM").get(0)` là `ProductDto` chứ không phải một `Map` thô.

### 5.2. Wrapper generic ApiResult<T>

Contract giả định:

~~~json
{
  "requestId": "req-173",
  "data": [
    {"sku": "SKU-42", "available": 7}
  ]
}
~~~

Các DTO ví dụ:

~~~java
// Các record này dùng Java 17+ và Jackson có hỗ trợ record.
record ProductDto(String sku, int available) {}
record ApiResult<T>(String requestId, T data) {}
~~~

Token:

~~~java
ParameterizedTypeReference<ApiResult<List<ProductDto>>> type =
        new ParameterizedTypeReference<ApiResult<List<ProductDto>>>() {};

ResponseEntity<ApiResult<List<ProductDto>>> response =
        restTemplate.exchange(
                "https://inventory.example/api/stocks",
                HttpMethod.GET, entity, type);

ApiResult<List<ProductDto>> envelope = response.getBody();
if (envelope == null || envelope.data() == null) {
    throw new IllegalStateException("Missing inventory data");
}
ProductDto first = envelope.data().get(0);
~~~

Nếu chỉ truyền `ApiResult.class`, trường `data` có thể trở thành `List<Map>` do type parameter `T` không được giải thành `List<ProductDto>`.

### 5.3. Phản hồi phân trang

Server có thể trả:

~~~json
{
  "items": [{"sku": "SKU-42", "available": 7}],
  "total": 125,
  "nextCursor": "next-10"
}
~~~

DTO do ứng dụng kiểm soát:

~~~java
record PageEnvelope<T>(List<T> items, long total, String nextCursor) {}
~~~

Token:

~~~java
ParameterizedTypeReference<PageEnvelope<ProductDto>> pageType =
        new ParameterizedTypeReference<PageEnvelope<ProductDto>>() {};

ResponseEntity<PageEnvelope<ProductDto>> response =
        restTemplate.exchange(
                "https://inventory.example/api/stocks?limit={limit}",
                HttpMethod.GET, entity, pageType, 10);

PageEnvelope<ProductDto> page = response.getBody();
~~~

**Tốt nhất dùng DTO phù hợp JSON contract thực tế**. Không giả định JSON phân trang có thể tự deserialize trực tiếp thành mọi kiểu `Page<T>` hoặc `PageImpl<T>` của Spring Data: các kiểu đó có interface, constructor và serialization contract riêng. Với API bên ngoài, DTO `PageEnvelope<T>` thường rõ ràng, ổn định và dễ kiểm thử hơn.

### 5.4. Hai tầng wrapper

Khi API trả `ApiResult<PageEnvelope<ProductDto>>`:

~~~java
ParameterizedTypeReference<ApiResult<PageEnvelope<ProductDto>>> nested =
        new ParameterizedTypeReference<
                ApiResult<PageEnvelope<ProductDto>>>() {};
~~~

Độ sâu generic không có giới hạn đặc biệt từ `ParameterizedTypeReference`; rào cản nằm ở việc converter hỗ trợ `Type`, cấu trúc JSON có khớp DTO không, và dữ liệu có được validate đúng không.

## 6. Dùng RequestEntity khi request phức tạp

`exchange` có nhiều overload. Nếu muốn dựng request gồm URI, method và headers trong một đối tượng duy nhất, có thể sử dụng `RequestEntity<?>`:

~~~java
import java.net.URI;
import org.springframework.http.RequestEntity;

RequestEntity<Void> request = RequestEntity
        .get(URI.create("https://inventory.example/api/stocks"))
        .accept(MediaType.APPLICATION_JSON)
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
        .build();

ParameterizedTypeReference<List<ProductDto>> type =
        new ParameterizedTypeReference<List<ProductDto>>() {};

ResponseEntity<List<ProductDto>> response =
        restTemplate.exchange(request, type);
~~~

Đối tượng `RequestEntity` chứa thông tin **đi ra**, còn `ParameterizedTypeReference` mô tả body **đi vào**. Đây là hai vai trò khác nhau.

Trong một POST tìm kiếm trả dữ liệu generic, request có body riêng:

~~~java
record SearchRequest(List<String> skus) {}

HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setBearerAuth(accessToken);

HttpEntity<SearchRequest> requestEntity =
        new HttpEntity<>(new SearchRequest(List.of("SKU-42")), headers);

ParameterizedTypeReference<ApiResult<List<ProductDto>>> responseType =
        new ParameterizedTypeReference<ApiResult<List<ProductDto>>>() {};

ResponseEntity<ApiResult<List<ProductDto>>> response =
        restTemplate.exchange(
                "https://inventory.example/api/stocks/search",
                HttpMethod.POST,
                requestEntity,
                responseType);
~~~

`HttpMessageConverter` chịu trách nhiệm serialize `SearchRequest` thành JSON request, trong khi type token giúp deserialize JSON response. Không suy ra rằng `ParameterizedTypeReference` tự quy định cách serialize request hoặc tự thay `Content-Type`.

Nếu POST này có tác dụng phụ và xảy ra timeout, cần kiểm tra hợp đồng retry và idempotency; việc có DTO generic không làm thao tác POST an toàn hơn.

## 7. Tạo ParameterizedTypeReference cho kiểu biết tại runtime

Ở các ví dụ trước, kiểu generic được viết trực tiếp trong mã nguồn. Đôi khi gateway nhận `Class<E>` tại runtime, chẳng hạn muốn tạo `List<ProductDto>` hoặc `List<WarehouseDto>` bằng cùng một hàm. Khi đó phải dựng một `Type` thực sự chứa class cụ thể.

`ParameterizedTypeReference.forType(Type)` nhận một đối tượng `java.lang.reflect.Type`. Spring cung cấp `ResolvableType` để tạo hoặc phân tích kiểu phức hợp.

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.core.ResolvableType;

public static <E> ParameterizedTypeReference<List<E>> listOf(
        Class<E> elementType) {
    ResolvableType type = ResolvableType.forClassWithGenerics(
            List.class, elementType);
    return ParameterizedTypeReference.forType(type.getType());
}

ParameterizedTypeReference<List<ProductDto>> type =
        listOf(ProductDto.class);
~~~

Ý tưởng áp dụng cho kiểu lồng nhau:

~~~java
ResolvableType listType =
        ResolvableType.forClassWithGenerics(
                List.class, ProductDto.class);

ResolvableType envelopeType =
        ResolvableType.forClassWithGenerics(
                ApiResult.class, listType);

ParameterizedTypeReference<ApiResult<List<ProductDto>>> type =
        ParameterizedTypeReference.forType(envelopeType.getType());
~~~

Điều này hữu ích khi viết một gateway hỗ trợ **một số contract có kiểu được xác định lúc cấu hình**. Trong đa số tích hợp với endpoint cố định, một type token `static final` viết tường minh sẽ dễ đọc và dễ review hơn cách dựng type động.

### Bẫy trong generic method

Đoạn sau trông đúng nhưng không đủ thông tin:

~~~java
// KHÔNG NÊN khi cần ProductDto cụ thể trong runtime token.
public static <E> ParameterizedTypeReference<List<E>> badListType() {
    return new ParameterizedTypeReference<List<E>>() {};
}
~~~

`E` trong method là một **TypeVariable**. Tạo anonymous subclass ở đây có thể chỉ ghi nhận `List<E>` chứ không phải `List<ProductDto>`, vì tại điểm khai báo method, kiểu `E` chưa được gắn với class cụ thể. Jackson có thể xử lý phần tử như đối tượng không rõ kiểu. Hãy truyền `Class<E>` hoặc `Type`/`ResolvableType` cụ thể vào factory như ví dụ phía trên.

Một sai lầm tương tự:

~~~java
// SAI: Java không hỗ trợ biểu thức generic class literal.
// Class<List<ProductDto>> type = List<ProductDto>.class;
~~~

### Khi có Type từ reflection

`ParameterizedTypeReference.forType(...)` cũng hữu ích khi reflection cung cấp kiểu:

~~~java
import java.lang.reflect.Type;

Type typeFromReflection = someMethod.getGenericReturnType();
ParameterizedTypeReference<?> token =
        ParameterizedTypeReference.forType(typeFromReflection);
~~~

Chỉ áp dụng nếu `typeFromReflection` thực sự chứa các type argument có thể giải quyết. Nếu method trả `List<E>` với `E` là biến chưa resolve, việc bọc thành `ParameterizedTypeReference` không tự biến `E` thành `ProductDto`.

## 8. Converter mới là nơi chuyển JSON thành đối tượng

Type token cung cấp **mô tả kiểu đích**; Spring dùng `HttpMessageConverter` để đọc bytes và xây dựng Java object. Với JSON, converter dựa trên Jackson như `MappingJackson2HttpMessageConverter` có thể đọc generic type thông qua cơ chế xử lý `Type`.

~~~mermaid
sequenceDiagram
    participant A as InventoryGateway
    participant R as RestTemplate
    participant S as Inventory API
    participant C as HTTP message converter
    A->>R: exchange(request, ParameterizedTypeReference)
    R->>S: GET /api/stocks
    S-->>R: 200, application/json, body
    R->>C: Type = List<ProductDto> + response stream
    C-->>R: List có phần tử ProductDto
    R-->>A: ResponseEntity<List<ProductDto>>
~~~

Để mapping đúng cần kiểm tra:

| Thành phần | Điều kiện | Dấu hiệu khi sai |
| --- | --- | --- |
| `Content-Type` từ server | Phù hợp converter, ví dụ `application/json` | `UnknownContentTypeException` hoặc không chọn được converter |
| Jackson/module phù hợp | Converter được đăng ký | Response không được đọc thành DTO |
| DTO | Tên trường, kiểu field, constructor/record/accessor tương thích | Lỗi deserialize, field null/sai |
| Generic token | Ghi đủ `List<ProductDto>` hoặc nested type | Danh sách `Map`, trường `data` mất kiểu |
| JSON contract | Body đúng cấu trúc đã thỏa thuận | JSON object trong khi code đòi array, hoặc ngược lại |
| Validation nghiệp vụ | Kiểm tra giá trị ngoài mapping | DTO tạo được nhưng `available = -100` vẫn sai nghiệp vụ |

Nếu API trả `Content-Type: text/plain` nhưng body trông giống JSON, không nên mặc định hack converter để đọc mọi text như JSON. Trước tiên xác minh hợp đồng với nhà cung cấp. Tương tự, việc parse thành công không chứng minh dữ liệu là hợp lệ: cần validate SKU, số lượng tồn kho, định dạng ngày giờ, các giá trị enum và trường bắt buộc.

### Không đồng nhất type token với Jackson TypeReference

| Kiểu | Package | Dùng trực tiếp ở đâu? |
| --- | --- | --- |
| `ParameterizedTypeReference<T>` | `org.springframework.core` | `RestTemplate.exchange(...)`, `RestClient`, `WebClient` |
| `TypeReference<T>` | `com.fasterxml.jackson.core.type` | `ObjectMapper.readValue(...)` |
| `JavaType` | `com.fasterxml.jackson.databind` | Cấu trúc type dùng bởi Jackson |
| `ResolvableType` | `org.springframework.core` | Phân tích/tạo cấu trúc generic, có thể chuyển sang `Type` |

Ví dụ Jackson độc lập:

~~~java
List<ProductDto> products = objectMapper.readValue(
        json,
        new com.fasterxml.jackson.core.type.TypeReference<List<ProductDto>>() {});
~~~

`ObjectMapper` và `json` trong ví dụ giả định đã được tạo. **Không đưa `TypeReference` của Jackson vào `RestTemplate.exchange`**, vì overload mong đợi `ParameterizedTypeReference` của Spring. Có thể dùng raw JSON/`String.class` rồi parse thủ công bằng Jackson, nhưng khi converter đã được cấu hình, `ParameterizedTypeReference` giúp tránh lặp công việc và giữ semantics thông thường của Spring.

## 9. Phân biệt lỗi HTTP với lỗi giải mã generic

`exchange(...)` không trả `ResponseEntity<T>` thành công cho mọi HTTP status. Với error handler mặc định, `RestTemplate` thường ném exception khi server trả 4xx hoặc 5xx, **trước khi** cố deserialize body thành kiểu generic thành công.

| Trường hợp | Biểu hiện điển hình | Xử lý phù hợp |
| --- | --- | --- |
| 200 JSON array hợp lệ | `ResponseEntity<List<ProductDto>>` | Xác minh dữ liệu và trả kết quả |
| 204 No Content | Không có nội dung body | Không cố parse danh sách; quyết định “rỗng” hay “thiếu dữ liệu” theo contract |
| 400/422 | `HttpClientErrorException` hoặc subtype | Kiểm tra input, không retry nguyên request |
| 401/403 | Exception 4xx | Kiểm tra token/quyền; không log credential |
| 404 | Exception 4xx mặc định | Map thành “không tìm thấy” nếu contract quy định |
| 429 | Exception 4xx, có thể có `Retry-After` | Retry hữu hạn nếu cho phép và còn thời gian |
| 502/503/504 | `HttpServerErrorException` hoặc subtype | Có thể retry GET với backoff/jitter và giới hạn |
| DNS, TCP, TLS, timeout | Thường `ResourceAccessException` | Phân loại I/O; không coi là HTTP 500 |
| 200 nhưng JSON sai | Lỗi từ `HttpMessageConverter`/`RestClientException` | Báo lỗi dữ liệu từ upstream, không retry vô điều kiện |
| 200 nhưng phần tử có trường bất hợp lệ | Converter có thể vẫn tạo DTO | Validation nghiệp vụ phải bắt lỗi |

Ví dụ bắt lỗi tại ranh giới gateway:

~~~java
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

try {
    ResponseEntity<List<ProductDto>> result =
            restTemplate.exchange(url, HttpMethod.GET,
                    entity, PRODUCT_LIST);
    List<ProductDto> body = result.getBody();
    if (body == null) {
        throw new IllegalStateException("Inventory body absent");
    }
    // Validate các phần tử trước khi sử dụng.
} catch (RestClientResponseException e) {
    // Đã nhận status lỗi HTTP, có thể lấy getStatusCode().
    // Không log raw response body nếu chứa thông tin nhạy cảm.
    handleHttpError(e.getStatusCode(), e);
} catch (ResourceAccessException e) {
    // Lỗi I/O, gồm một số tình huống timeout/connect/TLS.
    handleTransportError(e);
} catch (RestClientException e) {
    // Ví dụ lỗi converter hoặc cấu hình HTTP client.
    handleClientError(e);
}
~~~

Các hàm `handleHttpError`, `handleTransportError`, `handleClientError` là placeholder của logic ứng dụng, không phải API Spring. Những hàm này cần chuyển exception sang lỗi có cấu trúc, giữ trace/correlation ID và không làm mất nguyên nhân ban đầu.

**Không dùng generic token để deserialize error body theo kiểu success DTO.** Nếu API lỗi trả dạng riêng như `{"code":"RATE_LIMIT","message":"..."}`, đọc từ exception và parse bằng DTO lỗi phù hợp, có giới hạn dung lượng và ẩn dữ liệu nhạy cảm. Nếu tùy biến `ResponseErrorHandler`, kết quả `exchange` có thể khác mặc định, nên phải kiểm thử error mapping của chính ứng dụng.

## 10. Tài nguyên và timeout vẫn quan trọng dù generic đã đúng

`ParameterizedTypeReference` chỉ giải quyết **kiểu response**. Nó không quyết định kết nối, thread, timeout, retry hay độ an toàn nghiệp vụ.

`RestTemplate` là client **đồng bộ/blocking** ở tầng gọi. Nếu 300 servlet threads cùng chờ API kho phản hồi chậm, việc deserialize generic chính xác không làm giải phóng các threads đó. Cần quản lý:

- **Request factory:** chọn transport phù hợp (ví dụ JDK HTTP, Apache HttpComponents tùy phiên bản và ứng dụng) để hỗ trợ cấu hình kết nối và pooling cần thiết.
- **Connect/response timeout:** tránh chờ mạng vô hạn; phân biệt thời gian chờ cấp kết nối và chờ phản hồi theo HTTP engine.
- **Deadline toàn thao tác:** bao gồm chờ quota, connect, HTTP, parse, backoff và các retry do ứng dụng tạo.
- **Giới hạn concurrency:** một list JSON lớn nhân với hàng trăm request đang chạy có thể tiêu tốn nhiều RAM, kể cả response đã map đúng DTO.
- **Giới hạn body:** `List<ProductDto>` có thể rất lớn; nếu API có phân trang, lấy từng page theo cursor/limit. Với dữ liệu cực lớn, xem xét streaming/`RestTemplate.execute` hoặc client hỗ trợ xử lý streaming.
- **Chính sách retry:** 429/503 và một số I/O error có thể tạm thời nhưng retry phải an toàn, hữu hạn và tôn trọng idempotency khi có tác dụng phụ.

Tạo và cấu hình `RestTemplate` một lần khi ứng dụng khởi động, sau đó tái sử dụng ở gateway. Spring cho phép chia sẻ instance sau khi cấu hình hoàn tất; **không thay đổi đồng thời danh sách converters, interceptors hoặc request factory** khi đang có request chạy.

### Bảo mật gắn với từng request

Trong ví dụ `exchange`, Bearer token được đặt trên `HttpEntity` của request chứ không nằm trong `ParameterizedTypeReference`. Token có thể thay đổi theo người dùng hoặc thời hạn; không lưu mutable “current token” trong singleton gateway. Cấu hình HTTPS, xác minh chứng chỉ/hostname, redirect policy và giới hạn host đích tại transport/gateway để tránh lộ token sang host không hợp lệ.

Log/metric nên dùng **dependency name, method, route mẫu, status hoặc nhóm exception, duration, attempt count**, không đặt token, body chứa dữ liệu riêng tư hay tham số URL nhạy cảm vào log.

## 11. Kiểm thử giải mã generic với MockRestServiceServer

Với `spring-test`, `MockRestServiceServer` có thể chặn request từ một `RestTemplate` và cung cấp status, headers, JSON body theo kịch bản. Cách này kiểm tra việc lựa chọn `HttpMessageConverter` và ánh xạ generic **mà không cần gọi dịch vụ thật**.

Ví dụ JUnit 5 (các static import và `ProductDto` đã được khai báo):

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class InventoryGenericResponseTest {
    @Test
    void decodesArrayElementsAsProductDto() {
        RestTemplate template = new RestTemplate();
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(template).build();

        server.expect(requestTo("https://inventory.example/api/stocks"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        "[{\"sku\":\"SKU-42\",\"available\":7}]",
                        MediaType.APPLICATION_JSON));

        ParameterizedTypeReference<List<ProductDto>> type =
                new ParameterizedTypeReference<List<ProductDto>>() {};

        ResponseEntity<List<ProductDto>> result = template.exchange(
                "https://inventory.example/api/stocks",
                HttpMethod.GET, null, type);

        List<ProductDto> body = result.getBody();
        assertNotNull(body);
        assertEquals(1, body.size());
        assertInstanceOf(ProductDto.class, body.get(0));
        assertEquals("SKU-42", body.get(0).sku());
        assertEquals(7, body.get(0).available());
        server.verify();
    }
}
~~~

Test sử dụng record `ProductDto` từ phần đầu bài và cần Jackson converter trên classpath. `assertInstanceOf(ProductDto.class, ...)` kiểm tra đúng **kiểu runtime của phần tử**; chỉ assert kích thước danh sách là chưa đủ vì một danh sách `Map` cũng có thể có kích thước giống nhau.

### Các ca kiểm thử nên có

| Ca | Mock response | Kỳ vọng |
| --- | --- | --- |
| Danh sách chuẩn | 200 + JSON array hai object | `List<ProductDto>`, đúng từng field |
| Danh sách rỗng | 200 + `[]` | Danh sách rỗng, không mặc định là lỗi |
| Không có body | 204 | Xử lý `null` theo contract; không cố truy cập phần tử |
| Sai kiểu dữ liệu | 200 + JSON object thay vì array | Lỗi deserialize/contract được báo rõ |
| Generic lồng nhau | 200 + `ApiResult<List<ProductDto>>` | `data.get(0)` có kiểu `ProductDto` |
| Map lồng danh sách | 200 + map của list JSON | `Map<String, List<ProductDto>>` đúng loại |
| Phân trang | 200 + `PageEnvelope<ProductDto>` | Metadata và `items` giữ đúng kiểu |
| 400/401 | Response lỗi | Error handler phân loại; không cast body lỗi sang success DTO |
| 429/503 | Response lỗi tạm thời | Chính sách retry xử lý đúng, không lặp vô hạn |
| JSON thiếu trường | 200 + field thiếu/null | Bắt bằng validation khi có yêu cầu bắt buộc |
| Content-Type sai | 200 + media type không tương thích | Nhận lỗi converter hoặc xử lý theo contract rõ ràng |
| Body JSON rất lớn | Nhiều phần tử | Giới hạn body/phân trang, không gây tiêu thụ RAM quá mức |

`MockRestServiceServer` giúp kiểm tra request headers, status, JSON mapping và error handling, nhưng **không mô phỏng đầy đủ DNS, TCP reset, TLS hay pooling thực tế**. Để kiểm thử timeout, hủy, giới hạn kết nối và hành vi mạng xấu, dùng mock HTTP server chạy qua transport thật, như WireMock hoặc MockWebServer trong môi trường cô lập.

## 12. Hướng dẫn chẩn đoán khi generic mapping bị sai

Khi thấy `ClassCastException: LinkedHashMap cannot be cast to ProductDto` hoặc body generic lồng nhau sai, kiểm tra theo thứ tự:

1. **Đang dùng overload nào?** `getForObject(..., List.class)` và `exchange(..., List.class)` đều mất type argument. Chuyển sang overload `exchange(..., ParameterizedTypeReference<T>)`.
2. **Type token có concrete type chưa?** In `responseType.getType()` trong môi trường debug; mong đợi `List<ProductDto>`, không phải `List<T>` với `T` chưa resolve.
3. **Có lồng đủ lớp không?** `ApiResult<List<ProductDto>>` khác `ApiResult.class` và khác `List<ProductDto>`.
4. **DTO có khớp JSON?** Kiểm tra field name, record/constructor, kiểu ngày giờ, enum, số nguyên và các null hợp lệ.
5. **Content-Type và converter đúng chưa?** Response có JSON hợp lệ nhưng Spring có converter phù hợp không?
6. **Đây là success hay error response?** 401/503 mặc định thường đã bị error handler ném exception trước khi deserialize thành success DTO.
7. **Test có thực sự xác minh class phần tử không?** Thêm `assertInstanceOf(ProductDto.class, list.get(0))` và một test cho wrapper nested.

Trong production, khi chẩn đoán không log toàn bộ body nếu chứa token, thông tin người dùng hoặc dữ liệu kinh doanh nhạy cảm. Chỉ ghi metadata như dependency, route mẫu, Content-Type, status, kiểu đích và trace ID.

### Những anti-pattern phổ biến

| Anti-pattern | Tại sao sai | Cách thay |
| --- | --- | --- |
| Ép kiểu `(List<ProductDto>) getForObject(url, List.class)` | Cast không chuyển các phần tử `Map` thành DTO | `exchange` với type token đầy đủ |
| Token `new ParameterizedTypeReference<List<T>>() {}` trong generic method | `T` vẫn có thể là TypeVariable | Tạo `Type` bằng `ResolvableType` và `Class<T>` cụ thể |
| Token `ResponseEntity<List<ProductDto>>` truyền vào `exchange` | Wrapper response được thêm bởi `exchange` | Chỉ dùng `List<ProductDto>` làm body type |
| Dùng `ApiResult.class` cho `ApiResult<List<ProductDto>>` | Mất kiểu ở trường `data` | Token bao gồm mọi tầng generic |
| Dùng `ProductDto[].class` cho API trả wrapper object | JSON contract không phải array | Dùng DTO wrapper và type token |
| Bắt mọi `RestClientException` rồi trả `List.of()` | Che giấu lỗi auth/upstream/JSON, biến lỗi thành dữ liệu “rỗng” | Phân loại lỗi và trả kết quả có ngữ nghĩa |
| Tưởng type token kiểm tra toàn bộ nghiệp vụ | Deserialize không tự đảm bảo SKU hay số lượng hợp lệ | Validate DTO sau mapping |
| Retry bất kỳ POST khi parse generic lỗi | Có thể tạo tác dụng phụ trùng và không sửa lỗi dữ liệu | Sửa contract/converter; dùng idempotency nếu retry an toàn |

## 13. Ví dụ gateway dùng lại được trong ứng dụng

Thay vì để controller tự lặp `exchange(...)`, nên đặt token, URI và xử lý kết quả trong một gateway có giao diện nghiệp vụ rõ ràng.

~~~java
import java.util.List;
import java.util.Objects;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

public final class InventoryGateway {
    private static final ParameterizedTypeReference<
            ApiResult<List<ProductDto>>> STOCK_RESULT =
            new ParameterizedTypeReference<
                    ApiResult<List<ProductDto>>>() {};

    private final RestTemplate client;

    public InventoryGateway(RestTemplate client) {
        this.client = Objects.requireNonNull(client);
    }

    public List<ProductDto> getStocks(String warehouse, String token) {
        Objects.requireNonNull(warehouse, "warehouse");
        Objects.requireNonNull(token, "token");

        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(token);

        ResponseEntity<ApiResult<List<ProductDto>>> response =
                client.exchange(
                        "https://inventory.example/api/stocks?warehouse={w}",
                        HttpMethod.GET,
                        new HttpEntity<Void>(headers),
                        STOCK_RESULT,
                        warehouse);

        ApiResult<List<ProductDto>> envelope = response.getBody();
        if (envelope == null || envelope.data() == null) {
            throw new IllegalStateException("Inventory data absent");
        }

        List<ProductDto> products = envelope.data();
        for (ProductDto product : products) {
            if (product == null || product.sku() == null
                    || product.sku().isBlank()
                    || product.available() < 0) {
                throw new IllegalStateException("Invalid stock record");
            }
        }
        return List.copyOf(products);
    }
}
~~~

Ví dụ này giả định contract **`ApiResult<List<ProductDto>>`**, khác JSON array thuần ở phần đầu bài. `ApiResult` và `ProductDto` là các record đã định nghĩa trước đó. Đường dẫn example không hoạt động; ứng dụng thực cần cấu hình base URI/token source, request factory, timeout, retry, các lớp lỗi và observability. `List.copyOf` trả về danh sách không thể sửa cấu trúc và từ chối phần tử null, nhưng không tự validate toàn bộ điều kiện nghiệp vụ.

Gateway nên được tạo một lần cùng `RestTemplate` đã cấu hình. Mỗi lần gọi tạo headers chứa token mới đúng phạm vi người dùng hoặc service account. Không giữ “current token” trong một field mutable của singleton.

## 14. Tương quan với RestClient và WebClient

`ParameterizedTypeReference` không chỉ dùng với `RestTemplate`. Cùng token `List<ProductDto>` có thể được dùng trong những client Spring khác:

| Client | Kiểu thực thi | Cách nhận generic response |
| --- | --- | --- |
| `RestTemplate` | Đồng bộ, API template | `exchange(..., ParameterizedTypeReference<T>)` |
| `RestClient` (Spring Framework 6.1+) | Đồng bộ, API fluent | `retrieve().body(ParameterizedTypeReference<T>)` hoặc `toEntity(...)` |
| `WebClient` | Non-blocking/reactive | `retrieve().bodyToMono(ParameterizedTypeReference<T>)` |

Ví dụ RestClient:

~~~java
List<ProductDto> products = restClient.get()
        .uri("/api/stocks")
        .retrieve()
        .body(new ParameterizedTypeReference<List<ProductDto>>() {});
~~~

Ví dụ WebClient:

~~~java
Mono<List<ProductDto>> products = webClient.get()
        .uri("/api/stocks")
        .retrieve()
        .bodyToMono(
                new ParameterizedTypeReference<List<ProductDto>>() {});
~~~

`RestClient` ở đây giả định đã thiết lập `baseUrl` và token/headers tương ứng; `WebClient` trả `Mono`, nên không `block()` trên event-loop thread. Đặc trưng giải mã generic là tương tự, nhưng **threading, timeout, connection pooling và cách xử lý kết quả** khác nhau.

**Lưu ý theo phiên bản:** từ Spring Framework 7.0, `RestTemplate` được đánh dấu deprecated để chuyển dần sang `RestClient` và dự kiến bị loại bỏ ở một phiên bản tương lai. Điều này không ngăn việc bảo trì ứng dụng còn dùng RestTemplate; khi viết tích hợp đồng bộ mới với Spring hiện đại, cân nhắc `RestClient`. Bài này vẫn cần thiết để hiểu cách xử lý generic response trong các dự án hiện hữu và khi chuyển đổi API.

## 15. Bài thực hành tổng hợp

**Đề bài:** viết `InventoryGateway` gọi ba endpoint:

1. `GET /api/stocks` trả JSON array `List<ProductDto>`.
2. `GET /api/stocks/by-warehouse` trả `Map<String, List<ProductDto>>`.
3. `GET /api/stocks/page?cursor=...` trả `ApiResult<PageEnvelope<ProductDto>>`.

**Yêu cầu chức năng:** dựng `ParameterizedTypeReference` đúng cho từng response, giữ `RestTemplate` tái sử dụng, mã hóa URI bằng template/builder, gắn token theo request, kiểm tra body null và validate từng DTO. Phân loại status lỗi, timeout và lỗi dữ liệu; ghi log/metric an toàn.

**Yêu cầu kiểm chứng:** dùng `MockRestServiceServer` viết các ca 200 hợp lệ, 200 sai JSON, 204, 401, 429, 503, generic nested, body rỗng và phân trang. Ít nhất một assertion phải chứng minh **`instanceof ProductDto`** trên phần tử sâu nhất. Bổ sung kiểm thử HTTP transport thực tế nếu cần đánh giá timeout, connection pooling hoặc tình huống socket bất thường.

| Endpoint | Kiểu JSON | Token cần truyền | Điều phải kiểm tra |
| --- | --- | --- | --- |
| `/api/stocks` | Array DTO | `List<ProductDto>` | Phần tử là `ProductDto` |
| `/api/stocks/by-warehouse` | Map của list | `Map<String, List<ProductDto>>` | Cả key và kiểu phần tử đúng |
| `/api/stocks/page` | Wrapper + page | `ApiResult<PageEnvelope<ProductDto>>` | Metadata, page items, cursor đúng |

Sau đó tạo một phương thức generic `getList(Class<E> elementType)` dùng `ResolvableType` và `ParameterizedTypeReference.forType(...)`. So sánh với method **sai** dùng `List<E>` anonymous token trong generic method để giải thích vì sao compiler cho phép nhưng runtime chưa có concrete `E`.

**Tiêu chí hoàn thành:** không cast thủ công `List<Map>` thành `List<DTO>`; mọi response có type token phản ánh **chính xác JSON contract**; lỗi HTTP/I/O/deserialize được phân biệt; giao dịch có timeout, bảo mật và kiểm thử độc lập.

### Câu hỏi tự kiểm tra

1. Vì sao `List.class` không thể mô tả `List<ProductDto>`?
2. `getForObject(url, ProductDto[].class)` khi nào đủ và khi nào cần `ParameterizedTypeReference`?
3. Vì sao anonymous subclass `new ParameterizedTypeReference<List<ProductDto>>() {}` giữ được type argument?
4. Trong `exchange`, vì sao không đưa `ResponseEntity<List<ProductDto>>` vào token?
5. Làm sao khai báo type token cho `Map<String, List<ProductDto>>` và `ApiResult<PageEnvelope<ProductDto>>`?
6. Vì sao token `List<E>` khai báo trong generic method chưa chắc biết `E` là `ProductDto`?
7. `ParameterizedTypeReference.forType(...)` cần kiểu đối tượng Java nào, và `ResolvableType` giúp gì?
8. Vì sao HTTP 503 thường không được deserialize thành success body dù token đúng?
9. Nếu JSON được ánh xạ thành DTO nhưng `available` âm, ai chịu trách nhiệm bắt lỗi?
10. Làm thế nào để test chứng minh converter tạo `ProductDto` chứ không tạo `LinkedHashMap`?
11. Vì sao type token không thay thế timeout, retry, connection pooling và bảo vệ Bearer token?
12. Khi chuyển từ RestTemplate sang RestClient, type token và mô hình threading thay đổi như thế nào?

## 16. Tài liệu tham khảo chính thức

- [Spring Framework — ParameterizedTypeReference Javadoc](https://docs.spring.io/spring-framework/docs/6.1.10/javadoc-api/org/springframework/core/ParameterizedTypeReference.html): type token, `getType()` và `forType(Type)`.
- [Spring Framework — RestTemplate Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestTemplate.html): overload `exchange` nhận `ParameterizedTypeReference`, mô hình synchronous và quản lý cấu hình.
- [Spring Framework — ResolvableType Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/core/ResolvableType.html): mô tả và xây dựng cấu trúc generic.
- [Spring Framework — REST Clients reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): message converters, RestTemplate, RestClient, WebClient và hướng dẫn chuyển đổi API.
- [Spring Framework — MockRestServiceServer Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html): kiểm thử HTTP client với response giả lập.

Khi áp dụng mã nguồn, đối chiếu API với phiên bản Java/Spring/Jackson thực tế của dự án. Ví dụ record yêu cầu Java 16+ (thông thường dùng Java 17 với Spring Framework 6+); các dự án Java cũ có thể dùng class DTO với constructor/getter/setter phù hợp converter thay cho record.
