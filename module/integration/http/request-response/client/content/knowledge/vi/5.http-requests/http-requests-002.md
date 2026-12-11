# Content-Type, Accept và thương lượng kiểu nội dung

Khi ứng dụng gọi một dịch vụ bên ngoài, việc gửi đúng phương thức HTTP và URI vẫn chưa đủ. Hai bên còn cần thống nhất **body được biểu diễn bằng định dạng gì**, **client muốn nhận định dạng gì** và **phải làm gì nếu định dạng thực tế không phù hợp**. Đây là vai trò cốt lõi của hai HTTP header `Content-Type` và `Accept` cùng cơ chế **content negotiation** (thương lượng kiểu nội dung).

Ví dụ, dịch vụ đặt hàng gửi JSON cho Inventory API, nhưng phía đối tác chỉ chấp nhận XML; hoặc client chờ JSON nhưng nhận về trang HTML báo lỗi từ một gateway. Nếu bỏ qua hai header này, ứng dụng có thể phân tích dữ liệu sai, che giấu lỗi tích hợp hoặc trả thông tin không đáng tin cậy cho nghiệp vụ.

Bài thuộc chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, hướng đến xây dựng HTTP client tin cậy trên Java 21, Spring RestClient/WebClient, với các chính sách xác thực, timeout, retry, quan sát và kiểm thử các tình huống mạng bất thường. Trọng tâm ở đây là **hợp đồng representation**: định dạng body của request và response.

## 1. Hai header cùng nói về định dạng, nhưng theo hai chiều khác nhau

| Header | Trả lời câu hỏi nào? | Ai khai báo? | Ví dụ |
|---|---|---|---|
| `Content-Type` | **Body của thông điệp này** đang có định dạng gì? | Bên gửi thông điệp: client khi gửi request body, server khi gửi response body | `Content-Type: application/json` |
| `Accept` | Bên gửi request **có thể/ưu tiên nhận** kiểu representation nào ở response? | Client trong request | `Accept: application/json, application/xml;q=0.5` |

Một request có thể chứa **cả hai**: `Content-Type` mô tả dữ liệu client đang gửi, trong khi `Accept` cho biết client muốn nhận gì.

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.com
Authorization: Bearer <token>
Content-Type: application/json
Accept: application/json
Content-Length: 30

{"sku":"ABC-123","quantity":2}
```

Phía server có thể phản hồi:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/rs-901

{"reservationId":"rs-901","state":"HELD"}
```

Ở request, `Content-Type: application/json` thông báo body là JSON. `Accept: application/json` yêu cầu ưu tiên nhận JSON ở response. Ở response, `Content-Type` xác định representation **thực tế được gửi về**. Hai chiều này độc lập: một API có thể nhận JSON và trả XML, hoặc nhận tệp nhị phân và trả JSON chứa kết quả xử lý, nếu hợp đồng quy định như vậy.

### Những hiểu nhầm thường gặp

- **“Có `Accept: application/json` thì body request là JSON.”** Sai: request body được mô tả bởi `Content-Type` của request.
- **“Có `Content-Type: application/json` thì server phải trả JSON.”** Sai: header này của request chỉ mô tả body request; định dạng response phụ thuộc `Accept`, khả năng server và hợp đồng API.
- **“GET phải có `Content-Type`.”** Không nhất thiết: `GET` thông thường không có body; đặt `Content-Type` cho request không có body thường không có giá trị thực tế.
- **“Đã nhận `200` thì có thể parse JSON.”** Sai: client vẫn cần xem representation thực tế, kiểm tra body và giải mã/validate.
- **“`Accept` là mệnh lệnh server phải tuân thủ.”** Không tuyệt đối: server có thể áp dụng thương lượng hoặc bỏ qua preference tùy thiết kế. Client phải kiểm tra `Content-Type` response, không chỉ tin vào `Accept` đã gửi.

## 2. Media type: giá trị của `Content-Type` và `Accept`

Một media type thường có dạng:

```text
type/subtype; parameter=value

application/json
text/plain; charset=utf-8
multipart/form-data; boundary=----uploadBoundary42
application/problem+json
application/vnd.example.order+json
```

**Type/subtype** mô tả định dạng của representation. **Parameter** cung cấp thông tin bổ sung khi media type có định nghĩa tương ứng. Ví dụ `charset=utf-8` hữu ích với nhiều định dạng văn bản; `boundary` là tham số thiết yếu để phân tách các phần của `multipart/form-data`.

| Media type | Dùng ở đâu | Lưu ý khi tích hợp |
|---|---|---|
| `application/json` | REST API trả đối tượng, danh sách hoặc nhận JSON | JSON trao đổi giữa các hệ thống thường dùng UTF-8; vẫn cần kiểm tra schema |
| `application/problem+json` | Mô tả lỗi theo Problem Details | Có hậu tố `+json` nhưng **không bằng** chuỗi `application/json` |
| `application/xml` | Dữ liệu XML, đối tác legacy | Cần parser và chính sách bảo vệ XML phù hợp |
| `text/plain; charset=utf-8` | Văn bản thuần | Charset ảnh hưởng cách đổi byte sang ký tự |
| `application/octet-stream` | Dữ liệu nhị phân chưa có type cụ thể | Không tự chuyển thành chuỗi hay JSON |
| `image/png` | Ảnh PNG | Nên nhận và xử lý dưới dạng byte/stream |
| `application/x-www-form-urlencoded` | Form với cặp tên–giá trị | Không phải JSON; có quy tắc mã hóa dấu cách và `+` |
| `multipart/form-data; boundary=...` | Upload file và nhiều phần trong một body | Boundary phải khớp phần phân tách thực tế của body |
| `application/merge-patch+json` | JSON Merge Patch (RFC 7396) | Ngữ nghĩa cập nhật khác JSON thông thường |
| `application/json-patch+json` | JSON Patch (RFC 6902) | Body là danh sách thao tác patch; không thay thế bằng `application/json` |

Hậu tố `+json` trong `application/problem+json` hoặc `application/vnd.example.order+json` cho biết representation theo cú pháp JSON, nhưng ứng dụng **không được mặc định** mọi bộ giải mã, thư viện hoặc endpoint chấp nhận tất cả media type `+json`. Cần dựa vào contract và converter thực tế.

**Không nhầm `Content-Type` với các header khác:**

| Header | Chức năng |
|---|---|
| `Content-Type: application/json` | Định dạng của representation |
| `Content-Encoding: gzip` | Cách nén/mã hóa nội dung khi truyền; sau khi giải nén vẫn là cùng media type |
| `Accept-Encoding: gzip, br` | Client chấp nhận những content coding nào cho response |
| `Content-Length` | Độ dài content theo byte trong các trường hợp header được dùng |
| `Transfer-Encoding: chunked` | Cách đóng khung truyền dữ liệu HTTP/1.1, không xác định JSON hay XML |
| `Accept-Language: vi` | Ưu tiên ngôn ngữ của representation, không quyết định media type |
| `Content-Language: vi` | Ngôn ngữ tự nhiên của content, không phải kiểu JSON/XML |

Một response có thể vừa có `Content-Type: application/json` vừa có `Content-Encoding: gzip`. Client cần xử lý content coding theo transport rồi mới diễn giải body theo media type; hai bước giải mã **không thay thế nhau**.

### JSON và charset

JSON trao đổi giữa các hệ thống theo chuẩn hiện hành dùng UTF-8. Media type `application/json` **không định nghĩa tham số `charset`** để thay đổi cách giải mã theo chuẩn của nó; đừng dựa vào `charset=...` tùy tiện để cho phép JSON dùng encoding khác. Khi tự đọc bytes bằng JDK, một hợp đồng JSON UTF-8 có thể giải mã bằng `StandardCharsets.UTF_8`. Với text/plain hoặc media type có tham số charset được xác định, cần tôn trọng charset hợp lệ theo contract.

## 3. Content negotiation vận hành như thế nào?

Khi client đưa `Accept`, server có thể chọn representation trong số những định dạng nó hỗ trợ. Đây là **proactive negotiation**: client công bố sở thích, server chọn dạng trả về.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as API server
    C->>S: GET /v1/items/ABC-123<br/>Accept: application/json, application/xml;q=0.5
    Note over S: Hỗ trợ JSON và XML<br/>Đối chiếu media ranges và quality
    S-->>C: 200 OK<br/>Content-Type: application/json<br/>{...}
    Note over C: Kiểm tra status và Content-Type<br/>rồi mới giải mã body
```

Các bước hợp lý ở phía client:

1. Xác định **những representation có thể xử lý** và contract của API.
2. Gửi header `Accept` mô tả những định dạng đó; nếu cần, dùng quality value `q` để nêu ưu tiên.
3. Nhận response và xem status, `Content-Type` thực tế, các header cần thiết.
4. Chọn bộ giải mã theo media type được hỗ trợ; kiểm tra schema và ngữ nghĩa dữ liệu.
5. Nếu không tương thích, báo lỗi tích hợp có thông tin chẩn đoán, không ép HTML/XML thành JSON rồi lặng lẽ trả giá trị mặc định.

### Chất lượng ưu tiên `q`

Ví dụ:

```http
GET /v1/items/ABC-123 HTTP/1.1
Host: inventory.example.com
Accept: application/json, application/xml;q=0.6, */*;q=0.1
```

Giải thích:

- `application/json` không ghi `q`, mặc định có quality `1`.
- `application/xml;q=0.6` là định dạng chấp nhận với mức ưu tiên thấp hơn.
- `*/*;q=0.1` cho phép các media type khác với mức ưu tiên thấp.
- `q=0` có nghĩa media range đó **không được chấp nhận** theo tiêu chí thương lượng của client.
- Quality trong khoảng `0` đến `1`; độ đặc hiệu của media range và các tham số có thể tác động đến cách chọn ưu tiên. Không chỉ sắp xếp thô theo thứ tự xuất hiện trong header.

Nếu client chỉ parse JSON, gửi `Accept: application/json` có thể tốt hơn việc thêm `*/*`. Một lựa chọn quá rộng nói với server rằng client có thể nhận các kiểu khác dù thực tế không có parser. Nếu client biết cách xử lý nhiều kiểu, có thể dùng `application/json, application/xml;q=0.5`.

Các media ranges phổ biến:

```text
Accept: application/json
Accept: application/json, application/xml;q=0.5
Accept: application/*
Accept: */*
```

Khi request **không chứa `Accept`**, theo ngữ nghĩa HTTP, client được xem là chấp nhận mọi media type trong quá trình negotiation. Điều này **không đồng nghĩa client thật sự parse được mọi kiểu**; SDK vẫn cần giới hạn những gì nó có thể xử lý.

Không nên tự giả định `application/json` chấp nhận `application/problem+json` như một phép khớp media type thông thường. Hai media type khác nhau; nếu muốn công bố có thể xử lý cả hai, có thể liệt kê rõ:

```http
Accept: application/json, application/problem+json
```

Thực tế nhiều API vẫn trả problem details cho trường hợp lỗi theo contract riêng; vì vậy client phải xử lý response lỗi dựa trên **status và media type thực tế**, kể cả khi header `Accept` không nêu tất cả kiểu lỗi có thể có.

### Máy chủ có bắt buộc trả `406`?

Không nhất thiết. Khi server không có representation phù hợp với `Accept`, nó có thể trả **`406 Not Acceptable`**, nhưng tiêu chuẩn HTTP cũng cho phép một số cách phản hồi khác, chẳng hạn không tuân thủ đầy đủ preference và trả một dạng nội dung mà server cho rằng phù hợp. Do đó, **client phải xác minh Content-Type của response**, kể cả khi đã gửi `Accept` rất cụ thể.

## 4. Phân biệt `406 Not Acceptable` và `415 Unsupported Media Type`

Hai mã trạng thái này dễ bị nhầm vì cùng liên quan kiểu nội dung. Cần nhìn rõ **hướng đi của body**:

| Trường hợp | Header gây ra vấn đề | Hướng dữ liệu liên quan | Lỗi thường gặp |
|---|---|---|---|
| Client **muốn nhận XML**, nhưng server chỉ có JSON | `Accept: application/xml` | **Response** server → client | `406 Not Acceptable` |
| Client **gửi XML**, nhưng endpoint chỉ nhận JSON | `Content-Type: application/xml` | **Request** client → server | `415 Unsupported Media Type` |
| Client gửi JSON không hợp lệ | `Content-Type: application/json` hợp lệ nhưng body sai cú pháp | Request | `400 Bad Request` có thể phù hợp |
| Client gửi JSON hợp lệ nhưng vi phạm quy tắc nghiệp vụ | Content type đúng; nội dung không được chấp nhận | Request | `400`, `409` hoặc `422 Unprocessable Content` tùy contract |
| Client muốn JSON, server trả HTML với `200` | Response `Content-Type: text/html` ngoài contract | Response | Client phát hiện **lỗi hợp đồng/định dạng**; không tự động biến thành `406` |
| Server trả `204 No Content` | Không có response body | Response | Không parse JSON, dù request có `Accept: application/json` |

### Ví dụ `415`

Client gửi:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.com
Content-Type: application/xml
Accept: application/json

<reservation><sku>ABC-123</sku></reservation>
```

Nếu endpoint chỉ nhận JSON, server có thể phản hồi:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"type":"about:blank","title":"Unsupported Media Type","status":415}
```

Gặp `415`, **không retry nguyên trạng** và kỳ vọng lỗi tự hết. Hãy kiểm tra type của request, body serialization và đặc tả API đích. `415` còn có thể liên quan content coding không được hỗ trợ; khi phân tích lỗi cần kiểm tra cả `Content-Encoding` nếu đã sử dụng.

### Ví dụ `406`

Client gửi:

```http
GET /v1/items/ABC-123 HTTP/1.1
Host: inventory.example.com
Accept: application/xml
```

Nếu API chỉ có JSON và chọn từ chối yêu cầu về representation:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"type":"about:blank","title":"Not Acceptable","status":406}
```

Phần JSON lỗi phía trên chỉ là **ví dụ một hợp đồng API có thể chọn**; không được giả định mọi server đều trả JSON trong trường hợp `406`/`415`, hoặc luôn có body lỗi.

**Khác biệt căn bản:** `415` nói về định dạng **server nhận vào**; `406` nói về định dạng **client yêu cầu nhận ra**. Trường hợp client nhận định dạng ngoài hỗ trợ nhưng status `200` là một **vi phạm hợp đồng cần phát hiện ở client**, không phải client “nhận được mã `406`”.

## 5. `Content-Type` phải khớp body thực tế

Header là **lời khai về body**, không phải bằng chứng body hợp lệ.

Một request ghi `Content-Type: application/json` nhưng gửi:

```text
sku=ABC-123&quantity=2
```

là body dạng form, không phải JSON. Server có thể trả `400` vì parse JSON thất bại, dù header nhìn đúng. Ngược lại, body là JSON nhưng header lại là `text/plain` cũng có thể dẫn đến `415` hoặc bị xử lý theo định dạng sai.

### Trường hợp gửi JSON

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.com
Content-Type: application/json
Accept: application/json, application/problem+json

{"sku":"ABC-123","quantity":2}
```

Khi lập trình, việc **serialize object thành JSON** và đặt `Content-Type` cần nhất quán. JDK `HttpClient` không có JSON object mapper mặc định; Spring `RestClient`/`WebClient` có thể dùng message converter/codec trên classpath để serialize object.

### Trường hợp gửi form

```http
POST /v1/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=read%3Astock
```

Đây là dữ liệu form, không được giả là JSON chỉ vì response mong muốn là JSON. Trong form encoding, dấu cách thường thành `+`; các ký tự reserved trong giá trị cần mã hóa đúng quy ước.

### Trường hợp upload multipart

```http
POST /v1/documents HTTP/1.1
Host: documents.example.com
Content-Type: multipart/form-data; boundary=----BoundaryX

------BoundaryX
Content-Disposition: form-data; name="file"; filename="report.txt"
Content-Type: text/plain

example
------BoundaryX--
```

`boundary` là tham số của `Content-Type` và phải khớp chính xác dấu phân tách các phần trong body. Khi thư viện có API multipart, **để thư viện tạo boundary và header tương ứng**; đặt thủ công `Content-Type: multipart/form-data` mà thiếu boundary, hoặc tạo boundary không trùng body, thường làm server không parse được.

### Trường hợp PATCH

`PATCH` minh họa rõ rằng cú pháp JSON **chưa đủ để chọn media type đúng**:

```http
PATCH /v1/items/ABC-123 HTTP/1.1
Content-Type: application/merge-patch+json
Accept: application/json

{"description":"Updated"}
```

Đổi thành `application/json-patch+json` sẽ thay đổi **ngữ nghĩa** của body: JSON Patch thường có mảng thao tác như `[{"op":"replace","path":"/description","value":"Updated"}]`. API có thể trả `415` nếu dùng sai media type dù body vẫn là JSON hợp lệ.

## 6. Java 21 JDK `HttpClient`: gửi và kiểm tra media type rõ ràng

JDK `java.net.http.HttpClient` cho phép đặt các header, gửi bytes hoặc string. Nó **không tự chuyển DTO Java thành JSON** và **không tự coi `4xx`/`5xx` là exception**; người dùng phải xử lý HTTP status và representation theo hợp đồng.

Ví dụ sau tạo reservation bằng một body JSON **cố định phục vụ minh họa**. Trong ứng dụng thật, phải dùng JSON serializer để escape đúng dữ liệu động, không nối trực tiếp tên/SKU người dùng vào JSON string.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public final class ReservationJdkClient {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public String reserveSample()
            throws IOException, InterruptedException {

        // Body cố định; dữ liệu động phải serialize bằng thư viện JSON.
        String json = "{\"sku\":\"ABC-123\",\"quantity\":2}";

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://inventory.example.com/v1/reservations"))
                .timeout(Duration.ofSeconds(3))
                .header("Content-Type", "application/json")
                .header("Accept",
                        "application/json, application/problem+json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<byte[]> response =
                http.send(request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        if (status == 204) {
            // Contract riêng phải định nghĩa 204 nghĩa là gì.
            return "";
        }
        if (status < 200 || status >= 300) {
            // Không giả định body lỗi chắc chắn là JSON.
            throw new IOException("Reservation API trả HTTP " + status);
        }

        String mediaType = response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .split(";", 2)[0]
                .trim()
                .toLowerCase(Locale.ROOT);

        if (!"application/json".equals(mediaType)) {
            throw new IOException(
                    "Sai Content-Type ở response: " + mediaType);
        }

        if (response.body().length == 0) {
            throw new IOException("Thiếu response body theo hợp đồng");
        }

        return new String(response.body(), StandardCharsets.UTF_8);
    }
}
```

Trong ví dụ, code chọn `BodyHandlers.ofByteArray()` để còn kiểm tra bytes và chỉ giải mã khi media type phù hợp. Phương thức `.split(";", 2)` chỉ minh họa việc lấy type/subtype đơn giản cho một contract; một trình phân tích media type đầy đủ phải xử lý cú pháp parameter và quoted-string đúng quy định.

Sau khi có chuỗi JSON, ứng dụng vẫn phải **parse JSON và validate schema**. Ví dụ `{"reservationId":null}` có thể là JSON hợp lệ nhưng sai hợp đồng nghiệp vụ. Trong production cần kiểm tra cả giới hạn kích thước body trước khi đưa vào parser, xử lý timeout và retry theo tính an toàn của thao tác. Với `POST` có tác dụng phụ, timeout **không chứng minh** server chưa tạo reservation; chính sách retry nên dựa vào idempotency key hoặc đối soát.

### Lời gọi GET thông thường

```java
HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://inventory.example.com/v1/items/ABC-123"))
        .header("Accept", "application/json")
        .GET()
        .build();
```

`GET` ở đây không có request body, nên không cần khai báo `Content-Type`. Nếu API có yêu cầu riêng về header, hãy tuân theo hợp đồng, nhưng đừng nhầm việc gửi `Content-Type` với việc yêu cầu JSON ở response.

## 7. Spring Framework 6.1 `RestClient`: phân biệt `contentType` và `accept`

Với Spring Framework 6.1 (ví dụ trong ứng dụng Spring Boot 3.3 có `spring-boot-starter-web`), `RestClient` cung cấp fluent API và tận dụng các HTTP message converter được cấu hình. Khi có JSON converter phù hợp, object Java có thể được serialize thành JSON và response JSON có thể chuyển thành Java record.

```java
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class ReservationRestGateway {
    private final RestClient api;

    public ReservationRestGateway(RestClient.Builder builder) {
        this.api = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    public ReservationResponse reserve(ReservationRequest data) {
        ReservationResponse response = api.post()
                .uri("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(
                        MediaType.APPLICATION_JSON,
                        MediaType.valueOf("application/problem+json"))
                .body(data)
                .retrieve()
                .body(ReservationResponse.class);

        if (response == null) {
            throw new IllegalStateException(
                    "Reservation API trả body rỗng ngoài hợp đồng");
        }
        return response;
    }

    public record ReservationRequest(String sku, int quantity) {}
    public record ReservationResponse(String reservationId, String state) {}
}
```

Ở đây:

- `.contentType(MediaType.APPLICATION_JSON)` thông báo định dạng **request body**.
- `.accept(...)` thông báo kiểu **response mong nhận**.
- `.body(data)` đưa object vào pipeline message converter; converter phù hợp quyết định cách serialize.
- `.retrieve().body(ReservationResponse.class)` yêu cầu deserialize response theo converter/representation.
- Mặc định `retrieve()` sẽ báo lỗi cho nhiều phản hồi `4xx`/`5xx`. Nếu cần ánh xạ lỗi theo contract, dùng `onStatus(...)` hoặc `exchange(...)` và đọc status/body một cách có kiểm soát.

Không phải mọi kiểu `+json` đều được ứng dụng chấp nhận nếu converter hoặc contract không hỗ trợ. Ví dụ `application/problem+json` nên được xử lý như representation lỗi riêng, không cố deserialize thành `ReservationResponse`. Với response success nhưng media type không được converter hỗ trợ, quá trình đọc body có thể thất bại; **đó là tín hiệu cần giữ lại để chẩn đoán sai hợp đồng**, không chuyển thành kết quả rỗng.

### Không cần khai báo `Content-Type` cho GET không có body

```java
public String getItem(RestClient api) {
    return api.get()
            .uri("/v1/items/ABC-123")
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(String.class);
}
```

Nếu cần kiểm tra content type chặt chẽ trước khi parse, `RestClient.exchange(...)` cho phép đọc response/status theo logic tùy chỉnh. Dùng `body(String.class)` chỉ đọc chuỗi chưa đủ để xác nhận response đúng schema JSON; lớp adapter vẫn cần validation khi hợp đồng yêu cầu.

## 8. Spring Framework 6.1 `WebClient`: cùng header, mô hình reactive

`WebClient` thuộc Spring WebFlux, dùng codec và trả `Mono`/`Flux`. Trong Spring Boot 3.3, khi có dependency phù hợp, nên inject `WebClient.Builder` đã được cấu hình để nhất quán customizer và quan sát của ứng dụng.

```java
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class ReservationWebGateway {
    private final WebClient api;

    public ReservationWebGateway(WebClient.Builder builder) {
        this.api = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    public Mono<ReservationResponse> reserve(ReservationRequest data) {
        return api.post()
                .uri("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(
                        MediaType.APPLICATION_JSON,
                        MediaType.valueOf("application/problem+json"))
                .bodyValue(data)
                .retrieve()
                .bodyToMono(ReservationResponse.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Thiếu response body")));
    }

    public record ReservationRequest(String sku, int quantity) {}
    public record ReservationResponse(String reservationId, String state) {}
}
```

Điểm khác với `RestClient` là `Mono<ReservationResponse>` mô tả pipeline bất đồng bộ, thường thực thi khi được subscribe. Không gọi `.block()` tùy tiện trên event loop; nếu nghiệp vụ sử dụng mô hình reactive, giữ dạng `Mono` xuyên suốt tầng gọi.

Khi server gửi response `4xx`/`5xx`, `retrieve()` mặc định phát tín hiệu lỗi (thường qua `WebClientResponseException`). Có thể dùng `onStatus(...)` để xử lý riêng media type lỗi, hoặc `exchangeToMono(...)` khi cần toàn quyền đọc status, headers, body. Điều đó quan trọng nếu API trả `409` có ý nghĩa nghiệp vụ hoặc response lỗi dùng `application/problem+json`, còn response thành công dùng `application/json`.

Các chính sách như timeout, retry, kết nối và TLS **không tự được quyết định bởi `Content-Type`/`Accept`**. Thiết kế adapter phải phân loại lỗi network, HTTP status, lỗi codec và lỗi schema. Một lỗi parse JSON vì response là HTML không nên bị retry như lỗi `503` tạm thời.

## 9. Response lỗi dạng `application/problem+json`

Problem Details cung cấp một kiểu representation chuẩn hóa để diễn đạt lỗi HTTP. Một body có thể như sau:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-quantity",
  "title": "Invalid quantity",
  "status": 422,
  "detail": "quantity must be greater than zero",
  "instance": "/v1/reservations/requests/req-99"
}
```

Client nên xem `status` HTTP trước, sau đó lựa chọn parser theo media type lỗi và schema thực tế. Trường `status` trong JSON là thông tin mô tả và **không thay thế** status line HTTP. API cũng có thể gửi lỗi theo một định dạng khác hoặc body rỗng; client phải có đường xử lý dự phòng mà không đọc bừa mọi lỗi thành `ProblemDetail`.

Có thể lập chính sách:

```text
Nhận HTTP response
      |
      +--> 2xx có body? --> Kiểm tra Content-Type theo hợp đồng thành công
      |                         |
      |                         +--> JSON đúng --> parse + validate
      |                         +--> Sai type   --> integration error
      |
      +--> 204 / HEAD / status không có body --> Không parse content
      |
      +--> 4xx / 5xx --> Phân loại theo status
                                |
                                +--> application/problem+json
                                |        --> parse lỗi có kiểm soát
                                +--> kiểu khác / không có body
                                         --> giữ status, request ID và thông tin an toàn
```

Riêng `204 No Content`, `304 Not Modified` và response của phương thức `HEAD` không có response content để client parse theo cách thông thường. Một response `HEAD` có thể mang `Content-Type` như metadata mô tả representation sẽ được trả nếu gọi `GET` tương ứng; header hiện diện **không có nghĩa có body**.

## 10. Thương lượng kiểu nội dung còn liên quan cache và proxy

Khi một URL có thể trả nhiều định dạng tùy `Accept`, cache trung gian phải biết representation nào tương ứng request nào. Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"sku":"ABC-123","available":8}
```

`Vary: Accept` cho cache biết cần xét giá trị `Accept` của request khi chọn response đã lưu. Nếu server trả JSON cho một client và XML cho client khác nhưng cache không phân biệt các biến thể, hệ thống có thể trả nhầm kiểu nội dung dù server gốc xử lý đúng.

Có thể có `Vary: Accept-Language` hoặc `Vary: Accept-Encoding` khi representation phụ thuộc thêm vào ngôn ngữ hoặc cách nén. Đây là các chiều negotiation **khác nhau**. Với hệ thống tích hợp có CDN, gateway hoặc proxy, cần kiểm tra header thực tế trên đường đi, không chỉ code ở server gốc.

Ngoài ra, middleware có thể trả trang lỗi HTML của proxy trong khi client đã gửi `Accept: application/json`. Ví dụ proxy bị lỗi và trả `502 Bad Gateway` với `Content-Type: text/html`; client cần ghi nhận đây là lỗi HTTP/gateway, **không cố parse HTML thành JSON** và không làm mất status ban đầu.

## 11. Lưu ý vận hành và bảo mật cho HTTP client

**Phân biệt ba lớp lỗi:**

1. **Lỗi truyền thông**: DNS, TLS, timeout, connection reset; có thể không hề có HTTP response hay `Content-Type`.
2. **Lỗi HTTP**: response có status `400`, `406`, `415`, `429`, `503`…; giải nghĩa theo hợp đồng.
3. **Lỗi representation**: response status có thể là `200` nhưng body sai media type, charset, cú pháp JSON hoặc schema.

Mỗi lớp lỗi cần cách xử lý khác nhau. Không retry vô hạn lỗi `415` vì media type gửi sai; không biến HTML trả về do gateway thành đối tượng JSON mặc định; không cho rằng `application/json` bảo đảm JSON không độc hại.

**Giới hạn dữ liệu và parser:**

- Giới hạn kích thước body, chiều sâu cấu trúc và tài nguyên parser theo khả năng ứng dụng; đặc biệt khi nhận response từ đối tác không hoàn toàn tin cậy.
- Với XML, cần cấu hình parser chống các tính năng nguy hiểm như external entity resolution theo thư viện được sử dụng.
- Không dựa vào “sniffing” nội dung tùy tiện để chấp nhận media type ngoài hợp đồng; dễ che lỗi cấu hình và tạo hành vi không nhất quán.
- Không log nguyên token `Authorization`, cookie, dữ liệu định danh hay body chứa thông tin nhạy cảm chỉ để chẩn đoán lỗi parse.

**Quan sát:**

- Ghi method, endpoint template, downstream service, status, **media type kỳ vọng và media type thực tế**, loại lỗi parse/deserialize, thời gian gọi và số lần retry.
- Đo tỷ lệ `406`/`415` riêng với `5xx`. Tỷ lệ `415` tăng sau deployment thường gợi ý regression của client serializer hoặc header.
- Truyền correlation/trace ID qua các dịch vụ, nhưng tránh đưa URI động hoặc raw body làm metric label.
- Không tự động retry `POST` khi không biết kết quả phía server: content negotiation đúng không giải quyết được idempotency. Với thao tác có tác dụng phụ, áp dụng khóa chống lặp/đối soát theo hợp đồng.

## 12. Thiết kế ma trận kiểm thử content negotiation

Một HTTP mock server như WireMock hoặc MockWebServer có thể chủ động trả các status, header và body khác nhau. Với Spring RestClient/WebClient cũng có thể dùng test hỗ trợ Spring cho lớp adapter; nhưng để kiểm tra header do transport thực sự gửi, nên có integration test qua HTTP mock server.

| Kịch bản | Request / response giả lập | Kết quả client cần thể hiện |
|---|---|---|
| GET nhận JSON hợp lệ | `Accept: application/json`; response `200 application/json` | Parse và validate JSON |
| POST gửi JSON đúng | `Content-Type: application/json`; body là JSON | Server nhận đúng định dạng và dữ liệu |
| Gửi JSON nhưng khai `text/plain` | Response `415` | Phát hiện lỗi contract request; không retry vô ích |
| Chỉ nhận XML, server chỉ có JSON | Response `406` | Báo lỗi negotiation rõ ràng |
| Server bỏ qua `Accept` | `Accept: application/json`; response `200 text/html` | Phát hiện mismatch; không parse thành JSON |
| JSON lỗi chuẩn | Response `422 application/problem+json` | Đọc status và problem body theo schema lỗi |
| Không có body | `204` hoặc response `HEAD` | Không bắt buộc parse JSON |
| JSON body sai cú pháp | `200 application/json`, body `{bad-json` | Báo lỗi giải mã, không coi là thành công |
| JSON đúng cú pháp nhưng thiếu trường | `200 application/json`, thiếu `reservationId` | Phát hiện vi phạm schema/nghiệp vụ |
| Response body lớn bất thường | `200 application/json`, payload vượt giới hạn | Giới hạn tài nguyên và báo lỗi có kiểm soát |
| Proxy trả HTML lỗi | `502 text/html` | Giữ status lỗi/gateway, không cố parse JSON |
| Nhiều representation và cache | `Vary: Accept`, gửi JSON/XML theo `Accept` | Cache và client nhận đúng representation |
| Form hoặc multipart | `application/x-www-form-urlencoded` hay multipart có boundary | Body, header và boundary nhất quán |
| Charset của văn bản | `text/plain; charset=utf-8` | Byte được giải mã bằng charset được hỗ trợ |
| Request timeout trước response | Không nhận status/header | Phân loại lỗi mạng, không giả định negotiation thất bại |

### Ví dụ hai hợp đồng khác nhau trên cùng endpoint

Giả sử API cho phép hai representation:

- `Accept: application/json` → trả `200` với `Content-Type: application/json`.
- `Accept: application/xml` → trả `200` với `Content-Type: application/xml`.

Bài kiểm thử chỉ xác nhận response body chứa cùng dữ liệu nghiệp vụ **chưa đủ**. Cần xác minh header `Content-Type` tương ứng, JSON/XML đúng cú pháp và `Vary: Accept` khi response được cache theo representation. Sau đó thêm test với `Accept: image/png`: nếu server không hỗ trợ, tùy chính sách có thể trả `406` hoặc một response khác; client vẫn phải xử lý trường hợp không nhận được media type mong muốn.

### Bài tập thực hành với API giữ hàng

Inventory API khai báo:

```text
POST /v1/reservations
Request media type:  application/json
Successful response: 201 application/json
Error response:      application/problem+json (khi API có body lỗi)
GET /v1/items/{sku}
Supported response:  application/json
```

Hãy xây dựng client theo bốn yêu cầu:

1. **Gửi đúng request:** tạo body JSON từ DTO, đặt `Content-Type: application/json`, `Accept: application/json, application/problem+json`; không đặt `Content-Type` cho GET không có body.
2. **Đọc thành công an toàn:** kiểm tra status và response `Content-Type`, parse JSON, xác minh trường `reservationId` và `state` đúng hợp đồng; phân biệt `201` có body với `204` không body nếu server hỗ trợ.
3. **Đọc lỗi đúng ngữ nghĩa:** gặp `406`, `415`, `422` và `503` thì giữ status, request ID, thông tin lỗi có thể giải mã; không áp cùng một retry policy cho tất cả.
4. **Kiểm thử đường mạng bất thường:** mock `201 text/html`, `422 application/problem+json`, body rỗng, `502 text/html` từ proxy, timeout và body JSON quá lớn; ghi nhận số lần gọi và bảo đảm thao tác giữ hàng không bị lặp ngoài chính sách.

## 13. Câu hỏi tự kiểm tra

1. Trong request `POST` có JSON body và mong XML response, `Content-Type` và `Accept` lần lượt là gì?
2. Vì sao `GET` không có body thường cần `Accept` hơn là `Content-Type`?
3. `Content-Type: application/json` có chứng minh body JSON đúng schema không? Cần kiểm tra những gì khác?
4. Khác biệt hướng dữ liệu và nguyên nhân giữa `406 Not Acceptable` và `415 Unsupported Media Type` là gì?
5. Nếu client gửi `Accept: application/json` nhưng nhận `200 text/html`, client phải làm gì?
6. Vì sao không nên bật `Accept: */*` khi HTTP adapter chỉ biết deserialize JSON?
7. Khi nào header `Vary: Accept` quan trọng với cache?
8. `Content-Encoding: gzip` có thay thế `Content-Type: application/json` không?
9. Vì sao `application/json-patch+json`, `application/merge-patch+json` và `application/json` có ngữ nghĩa khác nhau?
10. Sau lỗi timeout của `POST`, có thể tự động retry chỉ vì media type đã khai báo đúng không?

**Ghi nhớ:** `Content-Type` mô tả representation **thực tế của thông điệp đang gửi**, còn `Accept` mô tả những representation **client mong muốn nhận ở response**. Content negotiation giúp hai hệ thống chọn định dạng có thể tương tác, nhưng **không miễn trách nhiệm kiểm tra response thực tế, status, cú pháp và schema**. Dù dùng Java 21 `HttpClient`, Spring `RestClient` hay `WebClient`, HTTP client tin cậy phải phát hiện sai media type, phân loại `406`/`415` và lỗi mạng đúng ngữ nghĩa, giữ nguyên thông tin chẩn đoán và kiểm thử các trường hợp response bất thường.
