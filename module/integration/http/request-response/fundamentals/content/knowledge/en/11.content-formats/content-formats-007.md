# Tuần tự hóa, giải tuần tự hóa và ranh giới với đối tượng trong chương trình

Khi lập trình viên gọi một API, dữ liệu thường bắt đầu dưới dạng **đối tượng trong bộ nhớ**: một `OrderRequest`, `UserDTO` hoặc `List<Product>`. Tuy nhiên, HTTP không chuyển nguyên đối tượng Java, con trỏ bộ nhớ hay phương thức của lớp sang máy khác. HTTP truyền **thông điệp** có header và, khi thích hợp, **body dưới dạng byte**. Vì vậy hai phía cần một cách biểu diễn dữ liệu được thỏa thuận, chẳng hạn JSON, XML, dữ liệu biểu mẫu hoặc định dạng nhị phân.

Bài học thuộc chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request–response từ URL, method, status code và header đến body, phiên bản giao thức và kết nối, bài này giải thích **tuần tự hóa (serialization), giải tuần tự hóa (deserialization)**, giới hạn giữa **dữ liệu trên đường truyền** với **đối tượng trong chương trình**, cách ánh xạ an toàn, và cách phát hiện lỗi trước khi thực hiện nghiệp vụ.

## 1. Hình dung đường đi: đối tượng → byte HTTP → đối tượng

Giả sử client Java đang có dữ liệu đặt hàng:

```java
record CreateOrderRequest(String customerId, int quantity) {}

CreateOrderRequest order =
    new CreateOrderRequest("C101", 2);
```

Nếu API yêu cầu JSON, một serializer có thể tạo:

```json
{"customerId":"C101","quantity":2}
```

JSON này sau đó được mã hóa thành byte, chẳng hạn UTF-8, để trở thành body HTTP:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"customerId":"C101","quantity":2}
```

Server nhận byte body, xác định định dạng từ `Content-Type`, parse JSON và ánh xạ dữ liệu sang kiểu mà server dùng. Có thể minh họa luồng như sau:

```mermaid
flowchart TD
    A["Đối tượng Java ở client"] --> B["Serializer: tạo JSON"]
    B --> C["Encoder: JSON → byte UTF-8"]
    C --> D["HTTP request body + Content-Type"]
    D --> E["HTTP server: nhận byte"]
    E --> F["Decoder/parser: đọc JSON"]
    F --> G["Mapper: tạo DTO phía server"]
    G --> H["Validate và xử lý nghiệp vụ"]
    H --> I["Tạo dữ liệu phản hồi"]
    I --> J["Serializer + encoder"]
    J --> K["HTTP response body + Content-Type"]
    K --> L["Client parse và ánh xạ response"]
```

**Điểm mấu chốt:** hai máy có thể có các lớp Java khác nhau, thậm chí dùng hai ngôn ngữ lập trình khác nhau. Chúng chỉ cần **thống nhất hợp đồng dữ liệu trên đường truyền**. Đối tượng được tạo ở server là đối tượng **mới trong bộ nhớ của server**, không phải cùng một instance với đối tượng ở client.

## 2. Serialization và deserialization là gì?

- **Serialization (tuần tự hóa):** biến trạng thái dữ liệu cần trao đổi thành một representation có định dạng được xác định, ví dụ một tài liệu JSON hoặc XML. Để truyền qua mạng, representation đó tiếp tục được biểu diễn thành byte.
- **Deserialization (giải tuần tự hóa):** từ representation nhận được, đọc cú pháp và tái tạo giá trị hoặc đối tượng dữ liệu trong chương trình.
- **Encoding/decoding ký tự:** biến chuỗi ký tự thành byte và ngược lại theo quy tắc như UTF-8. Đây là bước liên quan nhưng **khác** với mapping JSON sang object.
- **Parsing:** phân tích cú pháp để có cây hoặc giá trị dữ liệu hợp lệ. Parser có thể trả về một cây JSON trước khi chương trình quyết định ánh xạ nó thành class cụ thể.

Ví dụ hai thao tác khác nhau:

```text
serialization:
Java object → JSON text → UTF-8 bytes

deserialization:
UTF-8 bytes → JSON value/tree → Java DTO
```

Không phải serializer nào cũng tạo **văn bản**. Một bộ serializer nhị phân có thể ánh xạ dữ liệu trực tiếp thành các byte theo định dạng nhị phân của nó. Vì vậy “serialization” không đồng nghĩa với “chuyển thành JSON”, dù JSON rất phổ biến khi xây dựng HTTP API.

### Serializer không đồng nghĩa với HTTP client

Một JSON library biết chuyển object sang JSON, nhưng tự nó **không gửi HTTP request**. Một HTTP client biết gửi byte và header, nhưng không tự bảo đảm mọi byte là JSON đúng schema. Khi dùng framework tích hợp, nhiều bước có thể được thực hiện tự động khiến lập trình viên không nhìn thấy ranh giới này.

| Thành phần | Trách nhiệm |
|---|---|
| Serializer/mapper | Biến dữ liệu chương trình thành representation như JSON |
| Character encoder | Biến ký tự JSON thành byte UTF-8 |
| HTTP client/server | Gửi, nhận thông điệp theo ngữ nghĩa HTTP |
| `Content-Type` | Khai báo media type của representation |
| Parser/mapper bên nhận | Kiểm tra cú pháp và tạo dữ liệu chương trình |
| Validator/nghiệp vụ | Kiểm tra dữ liệu có đáp ứng hợp đồng và quy tắc ứng dụng |

## 3. Ranh giới không thể vượt qua bằng cách “gửi nguyên object”

Xét đối tượng Java:

```java
class User {
    long id;
    String displayName;

    // Trạng thái ứng dụng nội bộ, không có ý nghĩa trao đổi trên HTTP:
    java.util.concurrent.locks.Lock lock;
    Object cachedView;

    void refreshCache() {
        // Logic thực thi của ứng dụng
    }
}
```

Các yếu tố **không mặc nhiên có trên đường truyền**:

1. **Địa chỉ bộ nhớ:** object ở client có địa chỉ và vòng đời riêng. Địa chỉ đó vô nghĩa ở server.
2. **Phương thức:** JSON chỉ mang dữ liệu, không mang mã bytecode của `refreshCache()`.
3. **Khóa luồng và kết nối:** `Lock`, file handle, socket, thread hoặc cache nội bộ không phải thông tin cần chuyển giữa các hệ thống.
4. **Identity trong bộ nhớ:** nếu hai biến trỏ cùng một object, representation dạng cây có thể lặp lại nội dung hoặc cần quy ước tham chiếu riêng; JSON thông thường không mô tả object identity Java.
5. **Kiểu lớp Java:** tên class/package, constructor và generic type ở client không tự trở thành một phần của JSON, trừ khi hợp đồng cố ý đưa metadata đó vào payload.

Ví dụ:

```java
User a = new User();
User b = a; // Hai biến trỏ cùng một instance.
```

Khi serialize `a` và `b` vào một cấu trúc JSON, hai bản mô tả có thể xuất hiện như hai object tương đương về dữ liệu. Sau deserialize, không được mặc định chúng vẫn trỏ cùng instance, trừ khi serializer và hợp đồng hỗ trợ tham chiếu/identity tường minh.

**Serialization truyền trạng thái đã chọn; nó không sao chép môi trường thực thi của chương trình.**

## 4. Vì sao nên dùng DTO ở biên HTTP?

Đối tượng nghiệp vụ trong ứng dụng có thể chứa nhiều trường không nên gửi ra ngoài:

```java
class AccountEntity {
    long id;
    String username;
    String email;
    String passwordHash;
    boolean locked;
    java.time.Instant lastLoginAt;
}
```

Nếu vô tình serialize toàn bộ entity, client có thể nhận cả `passwordHash`, `locked` hoặc metadata nội bộ. Một số API cũng có nguy cơ **mass assignment** khi nhận JSON rồi ánh xạ trực tiếp vào entity chứa các trường nhạy cảm.

Một thiết kế rõ ràng hơn là phân biệt:

| Lớp dữ liệu | Vai trò | Ví dụ |
|---|---|---|
| **Request DTO** | Hợp đồng mà client được phép gửi | `RegisterAccountRequest(username, email, password)` |
| **Domain model/entity** | Quy tắc và trạng thái nội bộ | `AccountEntity` có `passwordHash`, `locked` |
| **Response DTO** | Hợp đồng mà client được phép nhận | `AccountResponse(id, username, email)` |

Ví dụ response DTO:

```java
record AccountResponse(long id, String username, String email) {}
```

Representation JSON có thể là:

```json
{
  "id": 101,
  "username": "minh",
  "email": "minh@example.test"
}
```

Server tự quyết định những trường nào được ánh xạ từ entity sang DTO. Nếu entity sau này có thêm `internalRiskScore`, hợp đồng response không nhất thiết thay đổi.

**DTO là ranh giới kiểm soát dữ liệu**, không chỉ là một class “để JSON mapper chạy được”. DTO giúp bảo vệ trường nội bộ, giữ hợp đồng API ổn định và xác định nơi kiểm tra đầu vào.

## 5. Mỗi định dạng dẫn đến một cách ánh xạ khác nhau

Cùng một ý định tạo sản phẩm có thể được biểu diễn dưới nhiều media type. Nhưng các bộ parser có **ngữ nghĩa kiểu dữ liệu khác nhau**.

### JSON

```http
Content-Type: application/json

{"name":"Bình nước","quantity":2,"gift":false}
```

JSON có number, boolean, string, null, object và array. Mapper có thể gán `quantity` vào `int`, `gift` vào `boolean`, nhưng vẫn phải kiểm tra lỗi kiểu và miền giá trị.

### XML

```http
Content-Type: application/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<product>
  <name>Bình nước</name>
  <quantity>2</quantity>
  <gift>false</gift>
</product>
```

Nội dung bên trong các element về mặt XML là text; schema XML hoặc code mapping sẽ quyết định `quantity` là số nguyên và `gift` là boolean. XML còn có namespace, attribute và mixed content, nên không phải mọi cấu trúc XML đều tương ứng trực tiếp với JSON object.

### Form URL-encoded

```http
Content-Type: application/x-www-form-urlencoded

name=B%C3%ACnh+n%C6%B0%E1%BB%9Bc&quantity=2&gift=false
```

Sau khi parse form, các giá trị `"2"` và `"false"` về cơ bản là string. Việc chuyển sang số hoặc boolean phải tuân theo hợp đồng của API. Tên trường cũng có thể lặp lại; form encoding không định nghĩa một kiểu object lồng nhau chung cho mọi framework.

### Multipart form

```http
Content-Type: multipart/form-data; boundary=DemoB7

--DemoB7
Content-Disposition: form-data; name="name"

Bình nước
--DemoB7
Content-Disposition: form-data; name="image"; filename="product.png"
Content-Type: image/png

[byte PNG gốc]
--DemoB7--
```

Đây là minh họa, không phải body nhị phân nguyên bản; multipart thực dùng CRLF theo cú pháp MIME. Parser trả về các part, trong đó có thể có text lẫn file stream. Backend có thể ánh xạ part text vào trường DTO và lưu file riêng, **không nhất thiết deserialize file thành một thuộc tính kiểu String**.

| Định dạng body | Kết quả parser ban đầu thường có | Điểm cần kiểm tra thêm |
|---|---|---|
| `application/json` | Giá trị/cây JSON | Kiểu field, schema, số, null |
| `application/xml` | Cây XML | Namespace, schema, entity resolution |
| `application/x-www-form-urlencoded` | Danh sách tên–giá trị văn bản | Charset, tên trùng, chuyển kiểu |
| `multipart/form-data` | Nhiều part, text và/hoặc byte file | Boundary, kích thước, filename, kiểu file |
| `application/octet-stream` | Byte/stream opaque | Định dạng thật theo hợp đồng hoặc metadata khác |

## 6. Ranh giới của kiểu dữ liệu: không có phép ánh xạ tự động hoàn hảo

Một ngôn ngữ lập trình có thể có kiểu `BigDecimal`, `Instant`, `UUID`, enum, optional, map với key không phải string, collection hoặc object có chu trình. JSON không cung cấp trực tiếp tất cả những loại đó.

| Dữ liệu trong Java | Cách biểu diễn thường dùng trong JSON | Rủi ro/điều cần quy ước |
|---|---|---|
| `String` | `"hello"` | Encoding/escape, giới hạn chiều dài |
| `int` / `long` | `123` | Tràn miền giá trị hoặc mất chính xác ở phía nhận |
| `BigDecimal` | `129000.25` hoặc string theo contract | Số thập phân và độ chính xác |
| `boolean` | `true` / `false` | Không nhầm với string `"true"` |
| `Instant` | `"2026-11-29T09:00:00Z"` | Chuẩn thời gian, timezone, precision |
| `UUID` | `"550e8400-e29b-41d4-a716-446655440000"` | Định dạng và validation |
| `enum` | `"PENDING"` | Giá trị mới có thể khiến client cũ không hiểu |
| `List<T>` | JSON array | Kiểu phần tử, thứ tự |
| `Map<String,T>` | JSON object | Kiểu key, tên trùng và thứ tự không mang ngữ nghĩa chung |
| `byte[]` | Chuỗi Base64 nếu API quy định | Tăng kích thước và cần quy ước riêng |
| `null` hoặc field vắng mặt | `null` hoặc không có property | Hai trạng thái có thể mang ý nghĩa khác nhau |

### Ví dụ: số tiền

```json
{"amount":19.99,"currency":"USD"}
```

JSON `19.99` là một số theo cú pháp JSON; **không tự bảo đảm** phía client sử dụng số thập phân chính xác theo nghiệp vụ. JavaScript `Number` dùng biểu diễn số thực theo chuẩn IEEE 754 nên không thể biểu diễn chính xác mọi số thập phân hoặc integer rất lớn.

Nếu tiền đòi hỏi chính xác tuyệt đối, API cần quy định rõ một trong những hướng như:

- Số nguyên ở đơn vị nhỏ nhất, ví dụ `{"amountMinor":1999,"currency":"USD"}`; hoặc
- Decimal dưới dạng chuỗi theo định dạng thỏa thuận, ví dụ `{"amount":"19.99","currency":"USD"}`; hoặc
- Quy tắc số và parser decimal chính xác ở mọi client được hỗ trợ.

Không có lựa chọn nào tự động đúng cho tất cả loại tiền hoặc đơn vị; cần hợp đồng quy định scale, làm tròn và phạm vi giá trị.

### Ví dụ: ngày giờ

```json
{"createdAt":"2026-11-29T09:00:00Z"}
```

JSON chỉ thấy **string**. Chương trình có thể ánh xạ sang `Instant` hoặc kiểu thời gian khác nếu cấu hình parser phù hợp. Cần nêu rõ timezone/offset và format. Tránh tự giả định rằng chuỗi `"29/11/2026 16:00"` luôn cùng thời điểm trên mọi máy hoặc quốc gia.

## 7. Phân biệt vắng mặt, `null` và giá trị mặc định

Xét ba request JSON:

```json
{}
```

```json
{"quantity":null}
```

```json
{"quantity":0}
```

Ý nghĩa có thể khác nhau hoàn toàn, nhất là khi cập nhật tài nguyên:

- **Field vắng mặt:** có thể nghĩa là “không thay đổi” trong một hợp đồng cập nhật.
- **Field `null`:** có thể nghĩa là “xóa giá trị”, “không biết” hoặc bị từ chối.
- **Field `0`:** là giá trị số 0 thực sự, có thể hợp lệ hoặc không hợp lệ theo nghiệp vụ.

Nếu ánh xạ tất cả vào thuộc tính Java nguyên thủy `int`, framework có thể không giữ được sự phân biệt giữa vắng mặt và 0 theo cách ứng dụng mong muốn. Kiểu wrapper `Integer` còn phân biệt được `null` và `0`, nhưng **vắng mặt với null** có thể vẫn cần cơ chế riêng.

Với API `PATCH`, ngữ nghĩa còn phụ thuộc media type của patch document:

- `application/merge-patch+json` có các quy tắc riêng về `null` theo JSON Merge Patch.
- `application/json-patch+json` dùng danh sách thao tác patch theo JSON Patch.
- `application/json` đơn thuần **không mặc định** định nghĩa semantics cập nhật từng field.

Vì vậy một DTO dùng cho tạo mới không nhất thiết phù hợp để tái sử dụng cho cập nhật một phần.

## 8. Chu trình tham chiếu, identity và độ sâu dữ liệu

Trong bộ nhớ, hai object có thể tham chiếu lẫn nhau:

```text
Customer
  └─ orders[0] → Order
                   └─ customer → Customer
```

Nếu serializer cố duyệt mọi thuộc tính đệ quy mà không có chiến lược giới hạn, có thể gặp **vòng lặp vô hạn** hoặc stack overflow. JSON là cấu trúc giá trị dạng cây, không có cú pháp tham chiếu object Java nội tại.

Những chiến lược thường dùng:

1. Chỉ xuất những dữ liệu cần thiết qua DTO, ví dụ `OrderResponse` chỉ chứa `customerId` thay cho cả `Customer`.
2. Định nghĩa quan hệ bằng **ID** có hợp đồng rõ ràng.
3. Sử dụng tính năng tham chiếu của serializer nếu hệ thống thực sự cần và cả hai phía hiểu cách biểu diễn đó.

Ví dụ DTO tốt cho danh sách đơn hàng:

```json
{
  "id": "O-42",
  "customerId": "C101",
  "items": [
    {"sku":"BOTTLE-1","quantity":2}
  ]
}
```

Không cần gửi toàn bộ đối tượng `Customer`, `Order` và mọi quan hệ qua lại để client hiển thị một dòng đơn hàng.

Bên nhận cũng cần **giới hạn độ sâu cấu trúc, kích thước chuỗi, số phần tử và tổng byte**. JSON lồng rất sâu hoặc XML có cấu trúc gây tiêu tốn tài nguyên có thể tạo lỗi dù cú pháp bề ngoài hợp lệ.

## 9. Ví dụ Java: serialize và deserialize DTO bằng Jackson

Java không có JSON mapper chuẩn trong thư viện lõi JDK; ví dụ sau dùng **Jackson Databind** (thư viện bên ngoài) để minh họa thao tác. Giả sử dự án đã thêm dependency Jackson phù hợp; cách khai báo dependency tùy công cụ build và phiên bản Jackson.

Ví dụ Java 17 trở lên, một file `JsonMappingDemo.java`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;

public class JsonMappingDemo {
    public record OrderLine(String sku, int quantity) {}
    public record CreateOrderRequest(
        String customerId,
        List<OrderLine> lines
    ) {}

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        CreateOrderRequest request = new CreateOrderRequest(
            "C101",
            List.of(new OrderLine("BOTTLE-1", 2))
        );

        // Serialization: DTO → JSON string.
        String json = mapper.writeValueAsString(request);
        System.out.println(json);

        // Deserialization: JSON string → DTO mới.
        CreateOrderRequest decoded = mapper.readValue(
            json,
            CreateOrderRequest.class
        );

        System.out.println(decoded.customerId()); // C101
        System.out.println(decoded.lines().get(0).quantity()); // 2
        System.out.println(decoded == request); // false
    }
}
```

Kết quả JSON dự kiến (thứ tự property không phải hợp đồng bắt buộc):

```json
{
  "customerId": "C101",
  "lines": [
    {"sku": "BOTTLE-1", "quantity": 2}
  ]
}
```

**`decoded == request` là `false`** vì Jackson đã tạo một object khác từ dữ liệu, dù các giá trị có thể bằng nhau theo `equals` của `record`. Đây là minh chứng trực tiếp cho ranh giới object trong bộ nhớ.

### Vì sao không serialize toàn bộ entity?

Nếu class có getter được public, một mapper có thể đưa thêm các property của nó vào JSON theo quy tắc cấu hình. Thêm field, đổi annotation hoặc thay cấu hình mapper có thể vô tình thay đổi response. DTO giúp giới hạn bề mặt hợp đồng và giảm nguy cơ lộ dữ liệu nội bộ.

### Đừng deserialize vào kiểu tùy ý từ nguồn không tin cậy

Ví dụ xử lý JSON từ client cần biết **kiểu đích cố định**:

```java
CreateOrderRequest dto =
    mapper.readValue(bodyJson, CreateOrderRequest.class);
```

Không tự mở polymorphic deserialization đối với tên class do payload chọn (ví dụ cho phép trường `@class` quyết định class bất kỳ) chỉ để “deserialize được mọi object”. Các cấu hình type metadata không an toàn có thể dẫn tới việc khởi tạo loại đối tượng không mong muốn.

## 10. Ghép serialization với Java HttpClient đúng ranh giới

Một quy trình gửi JSON bằng Java gồm **hai thao tác riêng**: chuẩn bị byte body và cấu hình request HTTP.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;

public class HttpOrderExample {
    public record OrderLine(String sku, int quantity) {}
    public record CreateOrderRequest(
        String customerId,
        List<OrderLine> lines
    ) {}

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        CreateOrderRequest dto = new CreateOrderRequest(
            "C101",
            List.of(new OrderLine("BOTTLE-1", 2))
        );

        String json = mapper.writeValueAsString(dto);

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/orders"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                json,
                StandardCharsets.UTF_8
            ))
            .build();

        HttpClient client = HttpClient.newHttpClient();
        HttpResponse<byte[]> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofByteArray()
        );

        int status = response.statusCode();
        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("");

        System.out.println("HTTP status: " + status);
        System.out.println("Response Content-Type: " + contentType);

        // Ví dụ này chỉ nhận response JSON của endpoint có contract:
        // 201 Created + body JSON chứa id.
        if (status != 201) {
            throw new IllegalStateException(
                "Unexpected HTTP status: " + status
            );
        }

        String mediaType = contentType.split(";", 2)[0].trim();
        if (!mediaType.equalsIgnoreCase("application/json")) {
            throw new IllegalStateException(
                "Unexpected response type: " + contentType
            );
        }

        // JSON mapper đọc byte JSON theo quy tắc encoding của JSON.
        CreateOrderResult result = mapper.readValue(
            response.body(),
            CreateOrderResult.class
        );
        System.out.println(result.id());
    }

    public record CreateOrderResult(String id) {}
}
```

Đoạn ví dụ áp dụng cho **endpoint minh họa** trả `201 Created` và response JSON có `id`. `api.example.test` là địa chỉ giả định; code không nhằm gọi một service thật. Ở môi trường production, xử lý thêm timeout, lỗi mạng, size limit, phân loại mã lỗi và schema validation.

Phân tích từng tầng:

- `mapper.writeValueAsString(dto)` chuyển DTO thành text JSON.
- `BodyPublishers.ofString(json, UTF_8)` tạo byte UTF-8 cho request body.
- `Content-Type: application/json` báo server cách hiểu body request.
- `Accept: application/json` cho biết client mong response JSON.
- `response.statusCode()` kiểm tra **kết quả HTTP**; nó không nói body là JSON hợp lệ.
- `response.headers().firstValue("Content-Type")` kiểm tra media type thực của response trước khi map.
- `mapper.readValue(response.body(), CreateOrderResult.class)` parse dữ liệu JSON từ byte để tạo response DTO. Mapping thành công vẫn chưa đủ để chứng minh toàn bộ quy tắc nghiệp vụ hợp lệ.

**Lưu ý:** `ofByteArray()` gom toàn bộ response vào RAM, phù hợp với JSON nhỏ. Với response lớn nên giới hạn size và cân nhắc streaming; không mặc định dùng cách này để tải file hàng GB.

## 11. Giải tuần tự hóa không có nghĩa là dữ liệu đáng tin cậy

Giả sử API yêu cầu:

```json
{
  "customerId": "C101",
  "lines": [
    {"sku":"BOTTLE-1","quantity":2}
  ]
}
```

Các body sau có thể là JSON **đúng cú pháp** nhưng không đáp ứng nghiệp vụ:

```json
{"customerId":"","lines":[]}
```

```json
{"customerId":"C101","lines":[{"sku":"BOTTLE-1","quantity":-999}]}
```

Hoặc cú pháp đúng nhưng sai kiểu theo hợp đồng:

```json
{"customerId":"C101","lines":"not-an-array"}
```

Hãy tách rõ **ba cấp kiểm tra**:

1. **Cú pháp:** body có phải JSON/XML/form hợp lệ theo parser không?
2. **Cấu trúc và kiểu:** có các trường bắt buộc, kiểu dữ liệu và giới hạn đúng hợp đồng không?
3. **Nghiệp vụ và quyền:** `customerId` có tồn tại, SKU có hợp lệ, số lượng có cho phép, người gọi có được tạo đơn cho khách hàng này không?

Deserialize thành object chỉ là bước trung gian. Một DTO có thể được tạo thành công nhưng chứa `quantity=-999`, chuỗi dài bất thường, null không được phép hoặc ID của người dùng khác.

### Mapping tự động có thể thay đổi dữ liệu không chủ ý

Một số mapper/framework có cấu hình:

- Chấp nhận string `"2"` và ép thành số `2`.
- Bỏ qua property không biết.
- Gán giá trị mặc định khi field thiếu.
- Chấp nhận giá trị enum không nhận diện theo chính sách fallback.
- Chuyển đổi ngày giờ theo timezone mặc định của server.

Không nên coi tất cả những chuyển đổi trên là luật chung. Ở biên API quan trọng, cần **cấu hình rõ**: khi nào chấp nhận ép kiểu, khi nào báo lỗi, có bỏ qua field lạ không, giới hạn số phần tử và độ dài là gì.

## 12. Hợp đồng dữ liệu, phiên bản và tương thích

Một API có thể được nâng cấp độc lập với client. Ví dụ ban đầu trả:

```json
{"id":"O-42","status":"PENDING"}
```

Phiên bản sau bổ sung:

```json
{"id":"O-42","status":"PENDING","estimatedDeliveryDays":3}
```

Client cũ **có thể** vẫn hoạt động nếu nó được thiết kế bỏ qua field không biết; nhưng một client có mapper cấu hình từ chối property lạ có thể hỏng. Vì vậy việc “chỉ thêm field” cũng cần xem chính sách tương thích của các bên liên quan.

Những thay đổi dễ gây breaking change:

| Thay đổi representation | Rủi ro cho client cũ |
|---|---|
| Đổi `"quantity":2` thành `"quantity":"2"` | Đổi từ number sang string |
| Đổi tên `customerId` thành `clientId` | Client cũ tìm sai property |
| Xóa field đang được sử dụng | Deserializer có thể báo lỗi hoặc nhận null |
| Đổi đơn vị `amountMinor` từ cent sang đơn vị tiền chính | Dữ liệu vẫn parse được nhưng sai nghiệp vụ |
| Thêm giá trị enum `"ON_HOLD"` | Client cũ không nhận ra |
| Đổi `application/json` thành `application/xml` | Client cần parser và contract khác |
| Đổi timezone/format của `createdAt` | Có thể sai thời điểm dù vẫn là string |

Một hợp đồng API rõ ràng nên mô tả: media type, schema request/response, field bắt buộc, kiểu dữ liệu, nullability, giới hạn, thứ tự nếu quan trọng, phiên bản và quy tắc xử lý field lạ. Công cụ như **OpenAPI/JSON Schema** (với JSON API) hoặc **XSD** (với XML) có thể hỗ trợ tài liệu hóa và kiểm tra cấu trúc, nhưng vẫn cần validation nghiệp vụ.

### Có phải API nào cũng cần đưa tên class vào payload?

Không. Payload `{"customerId":"C101"}` không cần biết server viết bằng Java hay Go. Gắn tên class triển khai, như `com.example.internal.CreateOrderRequest`, vào định dạng công khai thường tăng mức phụ thuộc giữa client và server, ảnh hưởng tương thích và có thể tạo rủi ro bảo mật.

## 13. Request và response có hợp đồng độc lập

Một request tạo đơn có thể chứa:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"customerId":"C101","lines":[{"sku":"BOTTLE-1","quantity":2}]}
```

Server có thể trả:

```http
HTTP/1.1 201 Created
Location: /orders/O-42
Content-Type: application/json

{"id":"O-42","status":"PENDING"}
```

Đây là **hai lần tuần tự hóa/giải tuần tự hóa độc lập**, vì request DTO và response DTO có mục đích khác nhau. Server không bắt buộc phải trả lại y nguyên đối tượng client gửi lên. Nó có thể chuẩn hóa giá trị, cấp ID, áp dụng quy tắc nghiệp vụ và bỏ những thuộc tính không thuộc hợp đồng response.

Nếu server chỉ xác nhận thao tác thành công và không trả body:

```http
HTTP/1.1 204 No Content
```

Client **không được cố deserialize một DTO từ body rỗng**. Tương tự, response `304 Not Modified` không có message body, và response cho request `HEAD` cũng không gửi body theo ngữ nghĩa HTTP.

### Đọc `Content-Type` và `Accept` ở đúng hướng

- **`Content-Type` request:** client gửi body định dạng gì?
- **`Accept` request:** client muốn server trả loại representation nào?
- **`Content-Type` response:** server đã trả body dưới định dạng gì?

Gửi `Accept: application/json` **không bảo đảm** response thực tế luôn là JSON. Reverse proxy có thể trả trang lỗi HTML; server có thể redirect tới trang đăng nhập hoặc không đáp ứng preference. Client cần kiểm tra status, URL cuối cùng và `Content-Type` trước khi deserialize.

## 14. Mã lỗi HTTP liên quan đến ranh giới mapping

Một số trường hợp thường gặp:

| Status | Tình huống | Liên quan đến serialization/deserialization |
|---|---|---|
| `400 Bad Request` | Body JSON sai cú pháp hoặc request không đọc được | Parser từ chối cú pháp/format request |
| `415 Unsupported Media Type` | Endpoint chỉ nhận JSON nhưng client gửi form/XML | `Content-Type` request không phù hợp |
| `422 Unprocessable Content` | Body đúng cú pháp và media type nhưng không xử lý được các chỉ dẫn bên trong | Dữ liệu có thể sai ràng buộc/ngữ nghĩa |
| `413 Content Too Large` | Body vượt giới hạn server | Cần chặn trước khi parse/allocate quá nhiều |
| `406 Not Acceptable` | Server không có representation response phù hợp `Accept` và chọn trả 406 | Negotiation định dạng response |
| `500 Internal Server Error` | Lỗi ngoài dự kiến ở server | Có thể là lỗi mapper/config/code, nhưng không suy luận chỉ từ status |
| `502 Bad Gateway` | Proxy/gateway không nhận được phản hồi hợp lệ từ upstream | Response body có thể là HTML của proxy thay vì JSON API |

Không được áp đặt một mã status cố định cho mọi lỗi validation: hệ thống cần thống nhất hợp đồng của API. Ví dụ một API có thể dùng `400` cho request hợp lệ về JSON nhưng thiếu trường bắt buộc; API khác dùng `422` cho lỗi quy tắc dữ liệu. Điều quan trọng là client **đọc mã và body lỗi theo media type thực tế**.

### Lỗi parser khác lỗi kết nối

Một response có status `200 OK` nhưng body bị cắt vì kết nối ngắt giữa chừng có thể tạo lỗi deserialize (ví dụ JSON kết thúc thiếu dấu ngoặc). Khi đó nguyên nhân gốc là **truyền tải không đầy đủ**, chưa chắc serializer của server tạo JSON sai.

Nên phân biệt lỗi:

```text
HTTP request thất bại trước khi có response
    → DNS/TLS/timeout/connection reset

Nhận được response nhưng body không đầy đủ
    → stream/truyền tải bị gián đoạn

Nhận đủ body, media type không được hỗ trợ
    → chọn sai parser / 415 hoặc xử lý hợp đồng

Nhận đủ body, cú pháp JSON/XML sai
    → parse error

Parse thành công, dữ liệu sai schema/nghiệp vụ
    → validation/application error
```

Cách phân loại này giúp log và xử lý retry chính xác hơn. Không phải lỗi nào cũng nên retry: gửi lại `POST` tạo đơn có thể tạo bản ghi trùng nếu endpoint không hỗ trợ idempotency hoặc cơ chế khóa trùng phù hợp.

## 15. Những vấn đề bảo mật khi giải tuần tự hóa

Body HTTP là **dữ liệu không tin cậy**, kể cả khi đã parse thành object. Những vấn đề cần kiểm soát:

1. **Mass assignment:** không cho request tự thiết lập field `isAdmin`, `priceApproved` hoặc `ownerId` chỉ vì entity có setter tương ứng; dùng request DTO và whitelist field.
2. **Deserialization có thể tạo kiểu tùy ý:** tránh cấu hình polymorphic type metadata từ payload không đáng tin cậy khi không có whitelist và biện pháp bảo vệ phù hợp.
3. **Injection sau parsing:** JSON/XML hợp lệ vẫn có thể chứa SQL, HTML, đường dẫn file hoặc biểu thức nguy hiểm; dùng parameterized query, encode output và validation theo ngữ cảnh.
4. **Entity expansion/XXE của XML:** cấu hình parser XML hạn chế DTD, external entities và truy cập tài nguyên ngoài theo mục đích sử dụng.
5. **Tấn công tiêu tốn tài nguyên:** giới hạn số byte, độ sâu nesting, độ dài string, số phần tử, thời gian đọc và timeout.
6. **Schema confusion và field trùng:** JSON object có thể chứa tên property lặp ở dạng text; thư viện có thể chọn giá trị đầu/cuối hoặc xử lý khác. Tránh dựa vào những payload mơ hồ.
7. **Tiết lộ dữ liệu qua serialization:** không serialize trực tiếp password hash, secret, token, cookie hoặc thông tin nội bộ; chủ động thiết kế response DTO.
8. **Log dữ liệu an toàn:** hạn chế ghi raw request body chứa token, mật khẩu hay dữ liệu cá nhân; log mã lỗi, request ID và thông tin cần thiết để chẩn đoán.

### Đặc biệt: Java native serialization không phải JSON

Java có cơ chế native serialization, ví dụ qua `ObjectOutputStream` và `ObjectInputStream`, nhưng **đó là định dạng/đặc tính riêng của Java**, không đồng nghĩa với HTTP JSON serialization. Không nên tự chọn deserialize luồng native Java serialization từ nguồn không tin cậy; các cơ chế object deserialization tùy ý có bề mặt tấn công đáng kể và phụ thuộc chặt vào class triển khai.

Nếu một giao thức HTTP thực sự cần binary format, hãy chọn định dạng có hợp đồng rõ như Protocol Buffers, CBOR hoặc định dạng ứng dụng được kiểm soát, cùng media type phù hợp; không chọn native Java serialization chỉ vì hai phía tình cờ đều chạy Java.

## 16. Streaming và dữ liệu lớn: không nhất thiết tạo object toàn bộ

Khi nhận danh sách JSON rất lớn hoặc file nhị phân, cách đọc toàn body vào một `String` rồi deserialize toàn bộ có thể gây tốn RAM. Hướng xử lý phụ thuộc loại nội dung:

| Dạng nội dung | Hướng xử lý có thể phù hợp |
|---|---|
| JSON nhỏ | Đọc byte, parse, map DTO, validate |
| JSON stream lớn | Streaming JSON parser nếu hợp đồng hỗ trợ, giới hạn kích thước |
| XML lớn | Streaming XML parser (SAX/StAX) với cấu hình an toàn |
| Multipart có file lớn | Multipart parser stream part file ra nơi lưu thích hợp |
| `application/octet-stream` lớn | Byte stream, không chuyển sang String |
| Response `206 Partial Content` | Ghép byte range đúng offset và cùng phiên bản representation |

HTTP/1.1 có `Content-Length` hoặc cơ chế framing khác như chunked transfer coding; HTTP/2 và HTTP/3 dùng frame riêng. Những chi tiết này điều khiển **cách vận chuyển byte**, không quyết định việc JSON được map sang `CreateOrderRequest` như thế nào.

Nếu `Content-Encoding: gzip` hiện diện, bên nhận cần xử lý content coding trước khi đưa byte representation cho JSON/XML parser. Độ dài của byte truyền tải có thể khác kích thước nội dung sau giải nén. `Content-Length`, khi có, biểu diễn độ dài tính theo byte của nội dung theo ngữ nghĩa HTTP, không phải `String.length()` của Java.

## 17. Content negotiation và cache liên quan thế nào?

Một tài nguyên có thể có các representation khác nhau:

```http
GET /reports/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server trả JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":42,"total":123}
```

Cũng URL đó, một client khác có thể gửi `Accept: application/xml` và nhận XML nếu server hỗ trợ. Trường hợp có **server-driven content negotiation** trên `Accept`, `Vary: Accept` giúp cache biết response phụ thuộc giá trị request header này.

Deserializer được chọn theo **response thực tế**, tức `Content-Type`, không đơn thuần theo `Accept` mà client đã gửi. Nếu cache trả nhầm HTML cho client mong JSON, lỗi parse có thể chỉ là hậu quả của việc quản lý biến thể/cấu hình cache không đúng.

Caching và validator như `ETag` nói về representation HTTP và khả năng tái sử dụng, không tự xác nhận **đối tượng Java** sau deserialize có còn hợp lệ theo toàn bộ quy tắc nghiệp vụ hiện tại hay không.

## 18. Quy trình kiểm tra một request–response có object mapping

Khi tích hợp API, hãy theo dõi đầy đủ các lớp, từ object trong chương trình đến body và trở lại:

1. **Định nghĩa hợp đồng:** endpoint, method, request DTO, response DTO, media type, charset/quy tắc encoding, schema và các ràng buộc nghiệp vụ.
2. **Chuẩn bị dữ liệu:** tạo DTO chỉ chứa field được phép; chọn cách biểu diễn số, thời gian, null và danh sách.
3. **Serialize:** tạo representation theo định dạng đã chọn; xem body raw ở môi trường test để xác nhận tên/kiểu field.
4. **Encode và gửi:** gửi byte chính xác; `Content-Type` request khớp với byte thực tế; `Accept` thể hiện response mong muốn.
5. **Kiểm tra response:** đọc status, redirect, `Content-Type` và `Content-Encoding`. Xử lý riêng response không có body.
6. **Parse/deserialize:** chỉ chọn parser tương ứng với media type được nhận; không dùng JSON parser cho HTML hoặc byte file.
7. **Validate:** kiểm tra schema, giới hạn, kiểu dữ liệu, null/vắng mặt, quyền và quy tắc nghiệp vụ.
8. **Phân loại lỗi:** xác định lỗi nằm ở network, framing, format, parser, mapping hay validation để xử lý đúng và log có ích.

Ví dụ dùng `curl` để quan sát request JSON:

```bash
curl -i 'https://api.example.test/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"customerId":"C101","lines":[{"sku":"BOTTLE-1","quantity":2}]}'
```

`--data-binary` gửi nội dung đã cung cấp dưới dạng byte; nó **không tự serialize một object Java** hay validate schema. `-i` hiển thị response header để kiểm tra status và media type. URL trong ví dụ là giả định, cần thay bằng dịch vụ thực tế khi thực hành.

## 19. Tình huống tự kiểm tra

**Tình huống A.** Client serialize `CreateOrderRequest` thành JSON rồi server deserialize về class cùng tên. Đó có phải cùng một object Java trong bộ nhớ không?

**Đáp án:** Không. Hai đối tượng thuộc hai tiến trình/bộ nhớ riêng. JSON mô tả dữ liệu đã chọn; identity, method và con trỏ không được truyền qua HTTP.

**Tình huống B.** Request JSON chứa `"quantity":"2"`, còn DTO yêu cầu `int quantity`. Server chắc chắn phải chấp nhận?

**Đáp án:** Không. `"2"` là string trong JSON. Một mapper có thể hỗ trợ ép kiểu theo cấu hình, nhưng API có thể quy định strict number và báo lỗi. Không được phụ thuộc vào chuyển kiểu ngầm mà hợp đồng không định nghĩa.

**Tình huống C.** Server trả `204 No Content` và client gọi JSON deserializer. Vì sao không đúng?

**Đáp án:** `204` không có response body theo ngữ nghĩa HTTP. Client nên xử lý riêng status đó thay vì mong có JSON.

**Tình huống D.** Client gửi `Accept: application/json` rồi nhận `Content-Type: text/html` kèm `502 Bad Gateway`. Parser nào phù hợp?

**Đáp án:** Không dùng JSON parser cho body HTML. Trước tiên xử lý `502`, ghi nhận media type thực tế và tìm nguyên nhân proxy/upstream.

**Tình huống E.** Body JSON có `{"price":0}` và `{}`. Có nên luôn map vào cùng một object `int price = 0`?

**Đáp án:** Không nên mặc định; nếu hợp đồng phân biệt không truyền giá với giá bằng 0, cần kiểu/mô hình DTO hoặc validation giữ được sự khác biệt.

**Tình huống F.** Một DTO có trường `isAdmin` và client gửi `{"isAdmin":true}`. JSON hợp lệ nghĩa là có quyền nâng admin?

**Đáp án:** Không. Deserialize thành công không thay thế authorization. Request DTO và nghiệp vụ phải cấm client sửa quyền nếu không được phép.

**Tình huống G.** Hai API đều trả `application/json` nhưng response một bên có `{"id":"1"}`, bên kia có `{"id":1}`. Có thể coi là một hợp đồng?

**Đáp án:** Không tự động. Một bên trả string, bên kia trả number. Media type giống nhau mới chỉ xác nhận **cú pháp JSON**, không bảo đảm schema và kiểu field tương đương.

**Tình huống H.** Một object chứa hai thuộc tính cùng tham chiếu đến một object con. Deserialize JSON xong có chắc hai thuộc tính vẫn trỏ cùng instance?

**Đáp án:** Không. Muốn giữ identity phải có cách biểu diễn tham chiếu và chiến lược mapping được định nghĩa rõ. JSON thông thường không lưu Java object identity.

## Ghi nhớ

- **Serialization** chuyển dữ liệu chương trình thành representation trao đổi; **deserialization** đọc representation để tạo giá trị/đối tượng mới ở phía nhận. HTTP vận chuyển byte và header, không chuyển nguyên đối tượng trong RAM.
- **`Content-Type`** mô tả định dạng body; **`Accept`** nêu định dạng response mong muốn; status code cho biết kết quả giao tiếp. Cần kiểm tra cả ba trước khi map.
- DTO xác định **ranh giới API**: chọn field cho phép, quy ước kiểu dữ liệu và tách entity nội bộ khỏi representation công khai.
- Parser thành công **không đồng nghĩa với dữ liệu hợp lệ hoặc đáng tin**. Sau cú pháp phải kiểm tra schema, miền giá trị, quyền và nghiệp vụ.
- Null, field vắng mặt, độ chính xác số, ngày giờ, enum mới, chu trình tham chiếu và field trùng đều cần hợp đồng rõ ràng.
- Khi lỗi, phân biệt network/truyền tải, media type, encoding, parsing, mapping và validation; đừng quy hết lỗi cho serializer.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: Content-Type, Accept, representations, status codes](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html)
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [Jackson Databind documentation](https://github.com/FasterXML/jackson-databind)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [JSON Schema](https://json-schema.org/learn/getting-started-step-by-step)
