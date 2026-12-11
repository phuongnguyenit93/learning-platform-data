# Nén yêu cầu và điều kiện hỗ trợ của máy chủ

Trong ứng dụng tích hợp dịch vụ, một HTTP request có thể mang JSON hàng chục kilobyte, một batch sự kiện vài megabyte hoặc một tài liệu cần chuyển tới hệ thống đối tác. **Nén request body** có thể giảm số byte gửi qua mạng, giúp tiết kiệm băng thông và thời gian truyền khi dữ liệu đủ lớn, nhưng đổi lại phải tiêu tốn CPU, bộ nhớ và thêm một ràng buộc quan trọng: **dịch vụ đích và các tầng trung gian phải hiểu cách giải nén request**.

Đây là bài thuộc chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Trọng tâm là nén dữ liệu gửi đi bằng HTTP client, phân biệt các header `Content-Encoding`, `Accept-Encoding` và `Content-Type`; xác nhận máy chủ hỗ trợ nén; xử lý `415 Unsupported Media Type`; thực hành JDK `HttpClient` trên Java 21, Spring `RestClient`/`WebClient`; và kiểm thử request nén qua mạng không ổn định.

Mục tiêu không phải “bật gzip cho mọi request”, mà là **chỉ nén những request mà hợp đồng dịch vụ cho phép, giữ nguyên nghĩa của dữ liệu sau giải nén và có cơ chế xử lý rõ ràng khi phía nhận không hỗ trợ**.

## 1. Request compression giải quyết bài toán gì?

Giả sử hệ thống bán hàng cần đồng bộ 10.000 sự kiện tồn kho đến dịch vụ phân tích. Body là một mảng JSON lặp lại các tên trường như `sku`, `warehouseId`, `quantity` và `timestamp`. Dữ liệu kiểu này thường có nhiều đoạn lặp, nên gzip có thể giảm dung lượng đáng kể.

```text
Bản JSON gốc:                 1.200 KiB
Nén bằng gzip (minh họa):      180 KiB
Số byte body giảm:           1.020 KiB

Request trước nén:            JSON bytes
Request sau nén:              gzip(JSON bytes)
Server:                       gunzip(request body) → JSON bytes → JSON parser
```

Con số trên **chỉ là minh họa**: tỷ lệ nén phụ thuộc nội dung thực tế. JSON lặp nhiều có thể nén tốt; dữ liệu đã nén như JPEG, ZIP hoặc nội dung ngẫu nhiên có thể không giảm, thậm chí lớn hơn do overhead.

Việc giảm kích thước body có lợi nhất khi **thời gian truyền hoặc băng thông là nút thắt**. Nó có thể không cải thiện độ trễ nếu body nhỏ, kết nối nhanh nhưng CPU phía client/server đang bận, hoặc server cần tải toàn bộ body vào bộ nhớ trước khi giải nén.

| Tình huống | Có nên xem xét nén request? | Vì sao? |
|---|---|---|
| Batch JSON lớn, nhiều trường lặp | Có, nếu server hỗ trợ | Dữ liệu có thể nén hiệu quả, giảm byte qua mạng |
| JSON nhỏ vài trăm byte | Thường không | Chi phí xử lý và header có thể lớn hơn lợi ích |
| Upload file JPEG/PNG/ZIP đã nén | Thường không | Tỷ lệ nén thấp; tốn CPU và thời gian |
| Upload text/CSV/XML lớn | Có thể | Nội dung văn bản thường có khả năng nén tốt |
| Streaming dữ liệu liên tục | Phải thiết kế riêng | Cần nén streaming, backpressure, giới hạn bộ nhớ và timeout |
| Request chứa dữ liệu bí mật trộn với dữ liệu do bên ngoài kiểm soát | Cần đánh giá rủi ro | Kích thước sau nén đôi khi có thể tiết lộ thông tin qua side channel |

Một quyết định nén hợp lý dựa trên cả **hợp đồng API**, **kích thước/tính nén được của dữ liệu**, **chi phí CPU/bộ nhớ**, **deadline** và **đường truyền qua gateway**.

## 2. Cơ chế cốt lõi: Content-Type khác Content-Encoding

Xét một HTTP request gửi JSON đã gzip:

```http
POST /v1/events/batch HTTP/1.1
Host: events.example.com
Content-Type: application/json
Content-Encoding: gzip
Accept: application/json
Authorization: Bearer <access-token>

[gzip-compressed bytes of a JSON document]
```

Ba header có vai trò **khác nhau**:

| Header | Ý nghĩa trong request | Ví dụ | Có liên quan nén request không? |
|---|---|---|---|
| `Content-Type` | Media type của representation trước khi áp dụng content coding | `application/json` | Vẫn là JSON dù body được gzip |
| `Content-Encoding` | Các phép content coding **đã áp dụng vào body** | `gzip` | **Có**: báo cho server giải nén trước khi parse representation |
| `Accept` | Media type mà client muốn nhận ở response | `application/json` | Không mô tả request body nén hay không |
| `Accept-Encoding` trong **request** | Các content coding client chấp nhận cho **response** | `gzip, br` | **Không phải** tín hiệu “server hỗ trợ request gzip” |
| `Content-Length` nếu có | Số byte của HTTP message content đang gửi theo framing tương ứng | Độ dài **bytes đã nén** | Cần để HTTP client/transport tự tính chính xác |
| `Transfer-Encoding` (HTTP/1.1) | Cơ chế chuyển/đóng khung message content trên đường truyền | `chunked` | Khác với content coding như gzip |

Sau khi giải nén, request body vẫn phải hợp lệ theo `Content-Type: application/json`. Nếu body gốc là XML mà header khai JSON, nén gzip **không sửa được** việc khai sai media type. Tương tự, `Content-Encoding: gzip` mà gửi nguyên bytes JSON chưa nén là một request sai hợp đồng.

### Quy trình xử lý request nén

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Proxy / Gateway
    participant S as API server
    C->>C: Serialize object thành JSON UTF-8
    C->>C: gzip(JSON bytes)
    C->>G: POST + Content-Type: application/json<br/>Content-Encoding: gzip
    G->>S: Chuyển tiếp bytes/header hợp lệ
    S->>S: Nhận body, kiểm tra content coding
    S->>S: Giới hạn kích thước và gunzip
    S->>S: JSON parse + validate schema
    S-->>G: HTTP response
    G-->>C: HTTP response
```

Trong thực tế gateway có thể nén/giải nén hoặc chặn request theo cấu hình. Bất kỳ tầng nào có nhiệm vụ đọc body đều phải hiểu encoding hoặc được đặt sau bộ giải nén; không thể chỉ kiểm tra Java code client rồi khẳng định request đã được hỗ trợ ở toàn tuyến.

## 3. Nén request không giống thương lượng nén response

Đây là nhầm lẫn phổ biến nhất khi cấu hình HTTP client.

### 3.1. Client hỏi về response bằng Accept-Encoding

```http
GET /v1/reports/daily HTTP/1.1
Host: reports.example.com
Accept: application/json
Accept-Encoding: gzip, br
```

Header `Accept-Encoding` **trong request** công bố các content coding mà **client có thể giải mã ở response**. Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[gzip bytes of JSON response]
```

Đó là **nén response**, không nói rằng server có thể nhận `POST` với `Content-Encoding: gzip`. Dù JDK hoặc một HTTP transport hỗ trợ giải nén response tự động hay qua cấu hình, khả năng này cũng **không đồng nghĩa** có nén request tự động.

### 3.2. Client gửi request nén bằng Content-Encoding

```http
POST /v1/events/batch HTTP/1.1
Host: events.example.com
Content-Type: application/json
Content-Encoding: gzip

[gzip bytes of JSON request]
```

Header `Content-Encoding: gzip` mô tả phép biến đổi đã áp dụng lên request body. Để xử lý thành công, server/gateway phải **cho phép** coding này và phải **giải nén** trước khi đưa representation vào parser JSON.

Một cách đọc sai thường gặp:

```text
Client:    Accept-Encoding: gzip
Tưởng rằng: server chấp nhận request body gzip
Thực tế:  client đang nói có thể nhận response gzip
```

### 3.3. Accept-Encoding trong **response** có thể gợi ý coding request được hỗ trợ

Theo ngữ nghĩa HTTP, khi từ chối request có content coding không hỗ trợ, server có thể trả `415 Unsupported Media Type` kèm header **`Accept-Encoding` ở response** để chỉ ra các content coding được chấp nhận ở request sau này:

```http
HTTP/1.1 415 Unsupported Media Type
Accept-Encoding: identity
Content-Type: application/problem+json

{"type":"about:blank","title":"Unsupported request content coding","status":415}
```

Ở ví dụ này, server đang cho biết nó chỉ chấp nhận biểu diễn `identity` (không áp dụng content coding), theo hợp đồng cụ thể của endpoint. Header `Accept-Encoding` ở **response** có ý nghĩa khác với cùng header ở **request**. Đừng tự suy diễn rằng mọi server luôn trả nó; nhiều API chỉ mô tả support trong tài liệu hoặc gửi lỗi `415` không kèm hướng dẫn.

| Header được thấy ở đâu | Người gửi đang công bố điều gì? |
|---|---|
| Request: `Accept-Encoding: gzip` | Client chấp nhận response được gzip |
| Request: `Content-Encoding: gzip` | Body client đang gửi **đã gzip** |
| Response: `Content-Encoding: gzip` | Body server trả về **đã gzip** |
| Response: `Accept-Encoding: identity, gzip` | Server có thể thông báo coding hỗ trợ cho **request** |
| Response: `Vary: Accept-Encoding` | Cache cần phân biệt response variant theo Accept-Encoding của request |

**Ghi nhớ chiều header trước khi ra quyết định.** Không coi `Vary: Accept-Encoding`, khả năng nén response hoặc cấu hình compression của server là bằng chứng server giải nén request.

## 4. Điều kiện hỗ trợ của máy chủ phải được xác minh như thế nào?

**Không tự động nén tất cả request chỉ vì gzip là thuật toán thông dụng.** Hệ thống nhận phải có khả năng giải nén đúng cách và endpoint phải cho phép request coding đó.

### 4.1. Năm điều kiện cần thỏa

1. **API contract cho phép:** tài liệu endpoint chỉ rõ `Content-Encoding: gzip` có được hỗ trợ trên method, path và loại body định gửi hay không.
2. **Gateway/proxy chấp nhận:** proxy không chặn header, không giới hạn payload theo cách bất ngờ và không sửa body/headers làm hỏng request.
3. **Server có giải nén inbound body:** đường xử lý đưa bytes đã giải nén đến JSON/XML parser; chỉ có tính năng **nén response** là chưa đủ.
4. **Giới hạn tài nguyên phù hợp:** có quy tắc cho kích thước compressed, decompressed, tỷ lệ nén, thời gian giải nén và số request đồng thời.
5. **Kiểm thử toàn tuyến:** một request thử nghiệm đi qua cùng cấu hình TLS, gateway, load balancer và service như môi trường mục tiêu, với dữ liệu không gây tác dụng phụ hoặc có cơ chế chống lặp.

Nếu tài liệu chỉ ghi server trả gzip khi client gửi `Accept-Encoding: gzip`, điều đó mới xác nhận **response compression**, chưa cho phép kết luận về request compression.

### 4.2. Dấu hiệu và phản hồi khi server không hỗ trợ

| Hiện tượng | Nguyên nhân có thể | Hành động của HTTP client |
|---|---|---|
| `415 Unsupported Media Type` khi gửi `Content-Encoding: gzip` | Server/endpoint không nhận coding này; cũng có thể không nhận media type | Xem body lỗi, `Accept-Encoding` ở response nếu có, kiểm tra contract |
| `400 Bad Request` | gzip stream lỗi, body JSON sau giải nén sai hoặc gateway xử lý bất thường | Đối chiếu bytes nén, header và server log; không retry vô hạn |
| `413 Content Too Large` | Vượt giới hạn kích thước request hoặc dữ liệu sau giải nén | Kiểm tra giới hạn và chia batch nếu contract cho phép |
| `502/503` từ gateway | Gateway/đích gặp lỗi hoặc không xử lý đúng payload | Phân biệt lỗi hạ tầng với lỗi hỗ trợ encoding |
| Timeout khi upload/giải nén | CPU/băng thông/streaming chậm hoặc upstream đang quá tải | Dùng timeout/deadline, phân tích metric và giới hạn đồng thời |
| `2xx` nhưng dữ liệu xử lý sai | Parser đọc sai body, middleware giải nén hai lần, schema khác kỳ vọng | Test ngữ nghĩa dữ liệu và đối soát, không chỉ kiểm tra status |

**`415` có thể liên quan cả `Content-Type` lẫn `Content-Encoding`.** Ví dụ server hỗ trợ JSON nhưng không hỗ trợ gzip, hoặc hỗ trợ gzip nhưng endpoint chỉ chấp nhận XML. Cần kiểm tra **cả hai header** và định dạng bytes thực.

### 4.3. Không lấy phản hồi `415` làm cơ chế thăm dò mặc định

Một số hệ thống có thể nhận diện support từ response `415` và `Accept-Encoding`, nhưng không nên mặc định gửi request có tác dụng phụ chỉ để xem nó có bị từ chối hay không. Với `POST /payments` hay `POST /reservations`, một lỗi timeout hoặc trạng thái không rõ **không bảo đảm** phía đích chưa xử lý request.

Quy trình thực tế:

- Ưu tiên **API specification, tài liệu đối tác và kiểm thử tích hợp có kiểm soát**.
- Ghi nhận support ở mức **endpoint/đối tác**, thay vì bật nén toàn cục cho mọi host.
- Nếu server thay đổi, dùng feature flag hoặc cấu hình để tắt nén mà không sửa logic nghiệp vụ.
- Nếu cần fallback sang request không nén sau lỗi, chỉ thực hiện theo **chính sách đã được hợp đồng cho phép**, với idempotency key hoặc phương thức an toàn/idempotent phù hợp và trong deadline.
- Không retry/đổi coding lặp vô hạn chỉ vì server trả `415`, `400` hoặc vì client không parse được response.

## 5. Nén gzip: đúng thứ tự serialize, compress và khai báo header

Một lời gọi HTTP tích hợp thông thường có các bước:

```text
Đối tượng nghiệp vụ
     │
     ▼
JSON serializer → raw JSON bytes (UTF-8)
     │
     ▼
Kiểm tra ngưỡng và khả năng nén
     │
     ├── Không nén → bytes JSON, bỏ Content-Encoding
     │
     └── Gzip → bytes gzip(JSON), Content-Encoding: gzip
                     │
                     ▼
HTTP request: Content-Type application/json
              Content-Length theo bytes thực gửi (do transport tính)
                     │
                     ▼
Server: giải nén nếu có → đọc JSON → validate nghiệp vụ
```

Lưu ý về **thứ tự**:

- **Serialize trước, nén sau.** Nén object Java bằng cách “in `toString()`” không tương đương serialize JSON theo schema.
- Nếu body **không nén**, thường **không gửi `Content-Encoding`**; `identity` là mã hóa không biến đổi theo định nghĩa HTTP, nhưng không cần thêm header cho trường hợp thông thường.
- Nếu body **đã gzip**, phải có `Content-Encoding: gzip` để server biết giải nén.
- `Content-Type` vẫn là media type gốc, chẳng hạn `application/json`, **không đổi thành `application/gzip`** chỉ vì truyền body JSON dưới content coding gzip.
- Không đặt `Content-Length` bằng kích thước raw JSON khi bytes thực gửi đã nén. Nên để client/transport tính framing.
- Nén hai lần mà chỉ khai một coding khiến server giải nén thiếu một lớp. Nếu có nhiều content coding liên tiếp, header phải phản ánh đúng thứ tự áp dụng theo ngữ nghĩa HTTP; với tích hợp thông thường, nên thống nhất **một lớp gzip** nếu cần.

### Nén request khác Transfer-Encoding

Trong HTTP/1.1, `Transfer-Encoding: chunked` là một cơ chế message framing. Nó cho phép truyền content theo từng chunk, không đồng nghĩa body được nén. Trong HTTP/2, framing truyền tải khác HTTP/1.1 và không dùng `Transfer-Encoding: chunked` theo cùng cách.

Có thể có:

```text
Content-Encoding: gzip
Transfer-Encoding: chunked   (trên HTTP/1.1 khi phù hợp)

Nghĩa: body là gzip bytes, được truyền theo chunked framing.
```

Server trước hết xử lý framing HTTP, sau đó áp dụng giải nén content coding. Không tự thêm `Transfer-Encoding` để “bật gzip” và cũng không dùng `Content-Encoding` thay cho framing.

## 6. JDK HttpClient (Java 21): nén request rõ ràng bằng GZIPOutputStream

`java.net.http.HttpClient` trong Java 21 cho phép gửi body dưới dạng `byte[]` bằng `HttpRequest.BodyPublishers.ofByteArray(...)`. Một cách minh bạch là serialize JSON thành UTF-8, nén gzip và đặt header khi **thực sự gửi bytes đã nén**.

Ví dụ dưới minh họa một HTTP client cho API đồng bộ sự kiện. Để tập trung vào nén, dữ liệu đầu vào là **JSON đã được serialize đúng cách** bởi tầng gọi; trong dự án thật hãy dùng JSON serializer như Jackson để tạo bytes từ DTO, không nối chuỗi dữ liệu người dùng bằng tay.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.zip.GZIPOutputStream;

public final class EventBatchClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    private final URI endpoint = URI.create(
            "https://events.example.com/v1/events/batch");

    public HttpResponse<String> submit(
            String serializedJson,
            boolean endpointSupportsGzip
    ) throws IOException, InterruptedException {

        byte[] original = serializedJson.getBytes(StandardCharsets.UTF_8);
        byte[] payload = original;
        boolean compressed = false;

        // Ngưỡng và tỷ lệ tiết kiệm chỉ là ví dụ; cần đo trên dữ liệu thật.
        if (endpointSupportsGzip && original.length >= 2048) {
            byte[] gzipped = gzip(original);
            if (gzipped.length < original.length * 0.90) {
                payload = gzipped;
                compressed = true;
            }
        }

        HttpRequest.Builder builder = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Accept",
                        "application/json, application/problem+json");

        if (compressed) {
            builder.header("Content-Encoding", "gzip");
        }

        HttpRequest request = builder
                .POST(HttpRequest.BodyPublishers.ofByteArray(payload))
                .build();

        // HttpClient tính độ dài nội dung được gửi theo publisher;
        // không tự đặt Content-Length bằng kích thước JSON gốc.
        try {
            return client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw ex;
        }
    }

    public static byte[] gzip(byte[] original) throws IOException {
        try (ByteArrayOutputStream out = new ByteArrayOutputStream();
             GZIPOutputStream gzip = new GZIPOutputStream(out)) {
            gzip.write(original);
            gzip.finish();
            return out.toByteArray();
        }
    }
}
```

**Giải thích các quyết định trong mã:**

1. `original` là bytes JSON UTF-8, giữ đúng schema trước khi nén.
2. `endpointSupportsGzip` phải được xác định từ **hợp đồng/config của endpoint**, không suy từ `Accept-Encoding` của request.
3. Chỉ thử gzip cho body đạt ngưỡng. Nếu body nén không tiết kiệm đủ dung lượng, gửi nguyên body và **không thêm `Content-Encoding`**.
4. `Content-Type: application/json` giữ nguyên ở cả hai nhánh.
5. Dùng `BodyPublishers.ofByteArray(payload)` để HTTP client gửi đúng bytes đã chọn; tránh tạo publisher từ raw JSON rồi vô tình đặt header gzip.
6. Dùng timeout cho kết nối và request. Gzip phải có ngân sách CPU/bộ nhớ phù hợp và deadline tổng nếu một nghiệp vụ gọi nhiều dịch vụ.
7. Ví dụ trả nguyên `HttpResponse<String>` để tầng adapter đánh giá status và media type response. `send()` không tự ném lỗi chỉ vì status là `415`, `429` hoặc `503`.

**Điều cần thêm khi dùng production:** xác thực bearer token/mTLS theo hợp đồng; JSON serializer và validation; phân loại `4xx`/`5xx`; giới hạn batch; logic idempotency; metric số bytes trước/sau nén và chi phí nén; retry theo deadline; và không ghi body/token nhạy cảm ra log. Ở ứng dụng nhiều request, nên **tái sử dụng HttpClient** thay vì xây mới một client mỗi lượt.

### Đọc phản hồi 415 có hướng dẫn encoding

Ví dụ minh họa xử lý status ở tầng adapter:

```java
HttpResponse<String> response =
        batchClient.submit(json, true);

if (response.statusCode() == 415) {
    String acceptedRequestCodings =
            response.headers().firstValue("Accept-Encoding")
                    .orElse("(server không thông báo)");
    // Ghi nhận coding được công bố; không tự retry POST ngay.
    throw new IllegalStateException(
            "Upstream không chấp nhận request encoding; Accept-Encoding: "
            + acceptedRequestCodings);
}
```

Code không tự sửa coding rồi gửi lại. Việc thử fallback phải được quyết định theo contract, khả năng request được thực hiện, idempotency key và thời gian còn lại.

### Kiểm tra rằng bytes đã thực sự gzip

Trên byte level, gzip thường bắt đầu bằng magic bytes `1F 8B`. Dù vậy, **chỉ kiểm tra hai byte đầu không chứng minh toàn bộ stream hợp lệ**. Trong test nên giải nén toàn bộ body bằng `GZIPInputStream` và so sánh bytes sau giải nén với JSON gốc:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.zip.GZIPInputStream;

public static byte[] gunzip(byte[] compressed) throws IOException {
    try (GZIPInputStream input =
                 new GZIPInputStream(new ByteArrayInputStream(compressed))) {
        return input.readAllBytes();
    }
}
```

`readAllBytes()` ở đây dành cho **test với dữ liệu đã giới hạn**; phía server production không nên giải nén dữ liệu không tin cậy vào bộ nhớ vô hạn.

## 7. Spring Framework 6.1 RestClient: body(byte[]) và Content-Encoding

`RestClient` cho phép gửi dữ liệu nhị phân bằng `body(byte[])`. Nếu đã serialize DTO thành JSON rồi gzip, có thể đặt headers tương ứng mà không cần tự dựng `HttpRequest` JDK. Trong ứng dụng Spring Boot 3.3 có `spring-boot-starter-web`, nên inject `RestClient.Builder` được cấu hình:

```java
import java.io.IOException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class EventRestGateway {
    private final RestClient http;
    private final ObjectMapper mapper;

    public EventRestGateway(
            RestClient.Builder bootBuilder,
            ObjectMapper mapper) {
        this.http = bootBuilder
                .baseUrl("https://events.example.com")
                .build();
        this.mapper = mapper;
    }

    public void submitCompressed(EventBatch batch) throws IOException {
        byte[] rawJson = mapper.writeValueAsBytes(batch);
        byte[] gzipBytes = EventBatchClient.gzip(rawJson);

        http.post()
                .uri("/v1/events/batch")
                .contentType(MediaType.APPLICATION_JSON)
                .header(HttpHeaders.CONTENT_ENCODING, "gzip")
                .accept(MediaType.APPLICATION_JSON)
                .body(gzipBytes)
                .retrieve()
                .toBodilessEntity();
    }

    public record EventBatch(java.util.List<String> eventIds) {}
}
```

Ở đây `ObjectMapper` chịu trách nhiệm tạo JSON; `gzip` nhận đúng raw JSON bytes; `RestClient` được trao bytes đã nén. Nếu thay `.body(gzipBytes)` bằng `.body(batch)` nhưng giữ `Content-Encoding: gzip`, message converter có thể serialize object trực tiếp thành JSON **chưa nén** trong khi header lại khai gzip — một lỗi rất khó chẩn đoán nếu không kiểm tra request body thật.

Ví dụ trên giả định endpoint **đã xác nhận hỗ trợ gzip** và yêu cầu gọi không có response body quan trọng. Trong ứng dụng thật, phải kiểm tra status và lỗi như `415`, `413`, `429`; tránh dùng `toBodilessEntity()` khi cần đọc nội dung phản hồi theo hợp đồng. Nếu cần gửi có điều kiện theo kích thước, tách logic tạo `byte[]` và cấu hình header theo nhánh như ví dụ JDK.

**Không đồng nhất request body gzip với tự cấu hình response compression.** Spring Boot có các cơ chế bật compression cho **response server** hoặc transport HTTP tương ứng, nhưng không nên mặc định chúng tự gzip request do `RestClient` gửi hoặc tự giải nén request mà server nhận. Cần đọc khả năng cụ thể của request factory/interceptor/filter và kiểm thử qua mạng thật.

### Cảnh giác khi dùng interceptor để nén tự động

Nếu dùng `ClientHttpRequestInterceptor` để nén mọi request, hãy xác định:

- Interceptor có truy cập **bytes đã serialize** hay đang xử lý object chưa chuyển đổi?
- Nó có thể làm nén lặp nếu request đã có `Content-Encoding` không?
- Header `Content-Length` có bị giữ theo kích thước body cũ không?
- Với body streaming, việc buộc buffer toàn bộ nội dung có thể tăng bộ nhớ đột ngột không?
- Endpoint nào không hỗ trợ nén, và làm sao loại trừ chính xác?
- Test có đi qua request factory được triển khai ở production không?

Do các tương tác này, cơ chế tự động toàn cục cần được thiết kế cẩn trọng. Với một số ít endpoint lớn, **adapter riêng có chính sách nén rõ ràng** thường dễ kiểm tra hơn.

## 8. Spring Framework 6.1 WebClient: request compression và streaming

`WebClient` thuộc Spring WebFlux và hỗ trợ gửi bytes qua `bodyValue(byte[])` hoặc các publisher thích hợp. Ví dụ với payload đã serialize và gzip:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient http = WebClient.builder()
        .baseUrl("https://events.example.com")
        .build();

byte[] rawJson = mapper.writeValueAsBytes(batch);
byte[] compressed = EventBatchClient.gzip(rawJson);

Mono<Void> send = http.post()
        .uri("/v1/events/batch")
        .contentType(MediaType.APPLICATION_JSON)
        .header(HttpHeaders.CONTENT_ENCODING, "gzip")
        .accept(MediaType.APPLICATION_JSON)
        .bodyValue(compressed)
        .retrieve()
        .bodyToMono(Void.class);
```

Trong ví dụ, `mapper` và `batch` là các đối tượng do ứng dụng cung cấp, và phương thức `gzip` có cùng ý nghĩa như phần JDK. `Mono<Void>` chỉ mô tả pipeline; HTTP request thường bắt đầu khi có subscription. Chú ý phép nén ở ví dụ xảy ra **trước khi** tạo publisher, tức là vẫn dùng bộ nhớ để chứa payload gốc và payload nén; không phải streaming compression.

Trong ứng dụng Spring Boot 3.3, có thể inject `WebClient.Builder` đã được cấu hình để dùng các customizer/observation thích hợp. Điều này không tự bảo đảm request được nén hoặc upstream hỗ trợ nén.

### Phân biệt cấu hình compression của Reactor Netty

Một số transport hỗ trợ cấu hình như `reactor.netty.http.client.HttpClient.compress(true)`. Trong ngữ cảnh HTTP client của Reactor Netty, tùy chọn này liên quan **yêu cầu/nhận response được nén**; đừng hiểu nó là lời hứa mọi `POST`/`PUT` request body tự gzip. Nếu muốn request body gzip, phải xác nhận cách transport gửi **bytes đã gzip** và header `Content-Encoding: gzip` tương ứng.

### Khi body quá lớn để buffer toàn bộ

Với batch hàng trăm megabyte hoặc dữ liệu liên tục, không nên tạo đồng thời `byte[]` gốc và `byte[]` nén vô hạn. Cân nhắc:

- Chia batch theo giới hạn số bản ghi, kích thước nén và kích thước sau giải nén mà server cho phép.
- Dùng cơ chế **streaming compressor** thực sự kết hợp request body publisher/connector, bảo đảm lifecycle và backpressure theo thiết kế.
- Không tự đóng stream trước khi network transport đã tiêu thụ xong; đồng thời đảm bảo giải phóng stream khi cancellation, lỗi hoặc timeout.
- Kiểm thử multipart, streaming transfer, chunk boundaries, timeout và memory limit riêng với transport thực tế.
- Đo CPU nén và connection pool vì giảm byte không có nghĩa giảm thời gian tổng thể khi nhiều request cùng chạy.

Các API cụ thể cho streaming compression phụ thuộc transport, request factory và phiên bản thư viện. Không nên lấy ví dụ `bodyValue(byte[])` rồi kết luận nó là streaming hoặc “không tốn bộ nhớ”.

## 9. Phía server: hỗ trợ gzip inbound không tự có

Giả sử server dùng Spring MVC và khai báo:

```java
@PostMapping(
        path = "/v1/events/batch",
        consumes = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<Void> receive(@RequestBody EventBatch batch) {
    // Xử lý batch...
    return ResponseEntity.accepted().build();
}
```

`consumes = "application/json"` kiểm soát **media type** mà endpoint nhận; nó **không tự chứng minh** stack HTTP phía server giải nén `Content-Encoding: gzip`. Tính năng decompression inbound có thể phụ thuộc container, gateway, filter được cấu hình hoặc thư viện chuyên dụng.

Tương tự, cấu hình phổ biến như:

```properties
server.compression.enabled=true
```

trong Spring Boot chủ yếu nói về **compression response server** theo khả năng và cấu hình tương ứng, không phải lời khẳng định server nhận gzip request body. Phải xác minh inbound decompression bằng kiểm thử thực tế.

### Quy trình server nhận request gzip

1. Xác thực/ủy quyền theo cấu hình, đồng thời chỉ đọc body ở thời điểm phù hợp với middleware bảo mật.
2. Kiểm tra `Content-Encoding`: cho phép các coding theo hợp đồng, từ chối coding không hỗ trợ bằng status thích hợp, thường `415`.
3. Giới hạn số bytes nén và kích thước dữ liệu sau giải nén, tỷ lệ nén, thời gian xử lý để phòng payload nén có tỷ lệ giãn nở cực lớn.
4. Giải nén một lần đúng thứ tự coding đã công bố; phát hiện stream gzip lỗi/truncated.
5. Kiểm tra `Content-Type` của representation sau giải nén.
6. Parse JSON/XML và validate schema/ngữ nghĩa; không mặc định giải nén thành công là body hợp lệ.
7. Ghi metric/log an toàn: kích thước compressed/uncompressed, thời gian giải nén, lỗi decoder, không log raw body nhạy cảm.

Một server có thể hỗ trợ `gzip` chỉ cho vài endpoint hoặc chỉ qua một gateway. **Tính năng của host không đồng nhất với khả năng của mọi endpoint**, đặc biệt khi nhiều service được route qua cùng API gateway.

### Kiểm tra dữ liệu sau giải nén có thực sự đúng

Ví dụ, request chứa:

```text
Content-Type: application/json
Content-Encoding: gzip
body = gzip({"eventId":"E-42","quantity":10})
```

Phía server phải thu được **chính xác**:

```json
{"eventId":"E-42","quantity":10}
```

Nếu server chỉ kiểm tra header mà đưa gzip bytes trực tiếp vào JSON parser, lỗi parse có thể bị phản hồi dưới dạng `400`, thậm chí che mất nguyên nhân không hỗ trợ request encoding. Hãy kiểm tra pipeline server thực tế thay vì suy từ annotation.

## 10. Timeout, retry và idempotency khi request đã nén

Nén chỉ thay đổi **biểu diễn bytes trên đường truyền**, không thay đổi ngữ nghĩa của HTTP method hoặc trạng thái nghiệp vụ.

| Trường hợp | Có thể suy ra gì? | Chiến lược |
|---|---|---|
| Nén lỗi trước khi gửi HTTP | Request chưa được gửi nếu thật sự thất bại trước bước gửi | Báo lỗi serialization/compression, có thể xử lý cục bộ |
| Server trả `415` | Server không chấp nhận một phần representation/coding đã gửi | Sửa config/hợp đồng; fallback chỉ theo chính sách rõ ràng |
| Timeout trước khi có response | Không biết chắc request đã được server xử lý hay chưa | Không tự retry một thao tác có tác dụng phụ |
| Response `429` | Upstream muốn hạn chế lưu lượng | Điều tiết, tôn trọng `Retry-After` nếu phù hợp và còn deadline |
| Response `503` | Upstream tạm thời không khả dụng | Chỉ retry có giới hạn với thao tác an toàn/idempotent |
| Response `2xx` | Có kết quả HTTP; vẫn cần kiểm tra body và nghiệp vụ | Verify response theo hợp đồng |

Đặc biệt, với `POST` tạo giao dịch, kết nối có thể bị ngắt **sau khi server giải nén và xử lý thành công nhưng trước khi client nhận phản hồi**. Gửi lại bản không nén hay bản nén đều có thể tạo tác dụng phụ trùng lặp nếu API không hỗ trợ idempotency key hoặc đối soát giao dịch.

### Ngân sách thời gian phải tính cả CPU nén

Giả sử deadline nghiệp vụ còn 800 ms, cần 120 ms để serialize và gzip, request có timeout 700 ms và một lần retry với backoff 100 ms. Tổng thời gian có thể vượt deadline dù timeout riêng cho HTTP là 700 ms. Thiết kế cần tính:

```text
Thời gian tổng =
  serialize + compress
  + connect / queue / upload / server processing / download
  + backoff + các retry hợp lệ
  + parse + xử lý nghiệp vụ
```

Một cách tối ưu thực tế là **không nén payload nhỏ**, thay vì cố tăng timeout để bù chi phí không đáng có.

### Mỗi lần retry phải bảo toàn cùng ý định

Khi được phép retry, các lần thử phải giữ nguyên JSON/schema và thông tin idempotency/correlation thích hợp. Tránh lấy một byte array đã gzip rồi nén thêm lần nữa ở lượt thử thứ hai; tránh tự thay đổi `Content-Encoding` hoặc tự đổi từ nén sang không nén mà không kiểm tra quy tắc upstream.

## 11. Bảo mật, giới hạn tài nguyên và khả năng quan sát

Nén request ảnh hưởng tài nguyên của **cả client và server**. Một payload nén nhỏ có thể mở rộng thành dữ liệu rất lớn sau giải nén (thường gọi là *decompression bomb*). Nếu server chỉ giới hạn `Content-Length` đã nén mà không giới hạn bytes sau giải nén, bộ nhớ và CPU có thể bị dùng quá mức.

| Rủi ro | Biện pháp cần tính đến |
|---|---|
| Decompression bomb / tỷ lệ nén bất thường | Giới hạn cả compressed và decompressed bytes, thời gian giải nén và tỷ lệ mở rộng |
| Client tốn CPU khi nén hàng nghìn request | Giới hạn đồng thời, áp dụng ngưỡng nén và đo CPU |
| Streaming body kéo dài vô hạn | Deadline, giới hạn size, cancellation, backpressure phù hợp |
| Gzip stream hỏng hoặc bị cắt | Decoder phải phát hiện lỗi, phản hồi có kiểm soát |
| Intermediary sửa body nhưng không sửa header | Kiểm tra end-to-end, không tin riêng cấu hình tại client |
| Kích thước nén có thể tiết lộ thông tin | Đánh giá side channel với dữ liệu bí mật và dữ liệu do bên ngoài kiểm soát |
| Log body nén hoặc dữ liệu nhạy cảm | Chỉ log metadata cần thiết, che token và dữ liệu cá nhân |
| Hash/chữ ký request không khớp | Tính digest/chữ ký trên biểu diễn bytes và canonicalization đúng như API contract |
| Retry tạo request trùng sau timeout | Idempotency key và đối soát theo nghiệp vụ |

**Observability nên thể hiện cả mặt lợi và chi phí nén:**

- Số bytes trước nén và sau nén (theo khoảng/gauge hoặc metric phù hợp; tránh gắn giá trị body vào label).
- Tỷ lệ tiết kiệm = `1 - compressedBytes / originalBytes`, tính trên payload thực tế khi có nén.
- Thời gian serialize, thời gian gzip, thời gian upload và thời gian xử lý response.
- Tỷ lệ request nén, không nén, `415`, `413`, lỗi decompress, timeout và retry.
- Phân chia theo **dịch vụ đích/endpoint template**, không theo URL chứa identifier động.
- Correlation/trace ID để nối request của client với gateway và server, đồng thời bảo vệ token và payload bí mật.

Ví dụ nếu tỷ lệ nén cao nhưng độ trễ p95 lại tăng, cần xem CPU hoặc queue phía client/server trước khi kết luận gzip có ích. Nếu `415` tăng sau một deployment, kiểm tra code vừa bật `Content-Encoding` cho endpoint chưa hỗ trợ.

## 12. Kiểm thử request compression đúng cách

Unit test hàm `gzip` chứng minh **codec hoạt động**, nhưng không chứng minh server đích hỗ trợ request nén. Cần kết hợp test logic và integration test bằng HTTP mock server (WireMock, MockWebServer hoặc server kiểm thử) có thể ghi nhận request headers và **bytes body thực gửi**.

### 12.1. Ma trận kiểm thử

| Kịch bản | Input / upstream behavior | Điều cần xác minh |
|---|---|---|
| Body JSON nhỏ | 300 bytes, server hỗ trợ gzip | Client bỏ nén theo ngưỡng; không đặt `Content-Encoding` |
| Body JSON lớn, dễ nén | Vài chục KB lặp nhiều | Body gửi là gzip bytes; header `Content-Encoding: gzip` |
| Body không tiết kiệm đủ | Dữ liệu ngẫu nhiên hoặc đã nén | Gửi nguyên dạng theo chính sách, không khai gzip |
| Server hỗ trợ gzip | Giải nén rồi parse JSON thành công | Nội dung sau giải nén bằng dữ liệu trước nén |
| Server không hỗ trợ | Trả `415`, có/không có `Accept-Encoding` | Báo lỗi đúng; không tự retry `POST` |
| Sai Content-Type | JSON bytes sau gunzip nhưng khai `application/xml` | Phân loại lỗi media type và kiểm tra header |
| Header khai gzip nhưng body raw | Server decoder từ chối | Không chỉ kiểm tra header; phải test bytes |
| Body gzip hỏng/truncated | Mất một phần bytes | Decoder phát hiện lỗi, không xử lý JSON chưa đầy đủ |
| Body nén nhỏ nhưng giải nén quá lớn | Tỷ lệ giãn nở bất thường | Server áp giới hạn sau giải nén |
| Gateway từ chối Content-Encoding | Gửi qua proxy thực tế | Nhận diện tầng từ chối và không coi API gốc đã hỗ trợ |
| Server chỉ nén response | Có `Accept-Encoding: gzip` trong request | Không tự bật request gzip vì khả năng response |
| Timeout khi upload | Upstream đóng kết nối/chậm | Deadline, cancellation và phân loại lỗi mạng |
| Timeout sau khi server xử lý | Không nhận được response của `POST` | Không gửi lại giao dịch trùng nếu thiếu cơ chế chống lặp |
| Retry hợp lệ | Request đọc/idempotent có lỗi tạm thời | Không nén lặp, giữ nguyên nội dung và header |
| Ký nội dung | Hash/digest trong hợp đồng | Chữ ký khớp biểu diễn bytes thực gửi |

### 12.2. Unit test vòng nén/giải nén

Mẫu JUnit 5 dưới kiểm tra byte-for-byte với hàm `gzip` và `gunzip` ở các đoạn mã trước:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class RequestCompressionTest {
    @Test
    void gzipRoundTripPreservesJsonBytes() throws Exception {
        String json = "{\"sku\":\"ABC-123\",\"quantity\":2}";
        byte[] original = json.getBytes(StandardCharsets.UTF_8);

        byte[] compressed = EventBatchClient.gzip(original);
        byte[] restored = gunzip(compressed);

        assertArrayEquals(original, restored);
        assertEquals((byte) 0x1f, compressed[0]);
        assertEquals((byte) 0x8b, compressed[1]);
    }
}
```

Ở đây `gunzip` là helper test đã được định nghĩa tại phần 6. Test này **không xác nhận** mã gửi HTTP đã đặt đúng `Content-Encoding` hay server giải nén thật. Để kiểm tra đầy đủ, mock server cần nhận request, kiểm tra header và giải nén chính body thu được.

### 12.3. Integration test nên xác nhận hành vi end-to-end

Với server giả lập, có thể chuẩn bị các expectation:

```text
1) Client gửi POST /v1/events/batch tới mock server.
2) Mock đọc toàn bộ request body và header.
3) Nếu Content-Encoding = gzip:
     - gunzip body
     - assert bytes sau giải nén là JSON đã serialize
     - assert Content-Type = application/json
4) Nếu request không có Content-Encoding:
     - assert raw body đúng JSON và policy cho phép không nén
5) Mock trả response:
     a) 202 Accepted
     b) 415 + Accept-Encoding: identity
     c) 400 với gzip lỗi
     d) 413 do payload quá lớn
     e) 503
     f) delay/ngắt kết nối
6) Assert client xử lý từng trường hợp theo hợp đồng và deadline.
```

**Phải kiểm thử cả “nén không cần thiết” và “nén sai hỗ trợ”**, không chỉ nhánh gửi gzip thành công. Một tính năng compression đáng tin cậy phải có đường thoát an toàn cho các endpoint không chấp nhận coding này.

## 13. Tình huống thực tế: đồng bộ sự kiện sang đối tác

Một service chạy Java 21 + Spring Boot 3.3 cần gửi batch sự kiện tới `POST /v1/events/batch`. Các điều kiện được đối tác mô tả:

- JSON UTF-8, `Content-Type: application/json`.
- Hỗ trợ `Content-Encoding: gzip` cho endpoint batch, **không** hỗ trợ nén ở endpoint `POST /v1/events/single`.
- Batch tối đa 5 MiB sau giải nén; kích thước bytes trên đường truyền và số bản ghi cũng có giới hạn riêng.
- Response thông thường là `202 Accepted`; nghiệp vụ có thể xử lý bất đồng bộ.
- Request có `batchId` duy nhất để đối tác khử trùng/đối soát theo hợp đồng.

Một thiết kế hợp lý:

1. **Tạo batch có giới hạn:** trước khi gửi, serialize object thành JSON bytes; kiểm tra số bản ghi và kích thước **chưa nén** không vượt 5 MiB.
2. **Chọn coding theo endpoint:** với batch, nén khi vượt ngưỡng và giảm đủ dung lượng; với single, luôn gửi raw JSON.
3. **Đặt header theo bytes thực:** `Content-Type: application/json` luôn có; `Content-Encoding: gzip` chỉ xuất hiện khi bytes thực sự được gzip.
4. **Tôn trọng deadline:** serialize, gzip và upload đều nằm trong ngân sách nghiệp vụ; không để một batch lớn chiếm toàn bộ luồng xử lý.
5. **Đối soát qua batchId:** `202` nghĩa là upstream chấp nhận để xử lý theo contract, không nhất thiết toàn bộ sự kiện đã áp dụng. Nếu timeout, truy vấn trạng thái batch hoặc retry bằng cùng idempotency key theo hướng dẫn của đối tác.
6. **Quan sát và kiểm thử:** đo bytes tiết kiệm, `415`, `413`, độ trễ và tỷ lệ giải nén lỗi; integration test qua chính gateway dùng ở production.

Nếu môi trường mới triển khai gateway khác và bắt đầu trả `415`, nên **tắt request compression cho endpoint bị ảnh hưởng qua cấu hình**, điều tra capability và request headers, đồng thời bảo toàn `batchId` để tránh phát sinh batch trùng. Không nên tự động chuyển toàn bộ request của hệ thống sang gzip vì có một endpoint batch hỗ trợ.

## 14. Câu hỏi tự kiểm tra

1. `Content-Type: application/json` và `Content-Encoding: gzip` cùng xuất hiện trong request có nghĩa gì? Server phải xử lý theo thứ tự nào?
2. Vì sao `Accept-Encoding: gzip` trong request **không xác nhận** máy chủ nhận gzip request body?
3. `Accept-Encoding` xuất hiện trong response `415` có thể cung cấp thông tin gì?
4. Khi nào `415` liên quan `Content-Type`, khi nào liên quan `Content-Encoding`?
5. Vì sao không tự nén mọi body JSON, kể cả những payload rất nhỏ?
6. Nếu gzip bytes dài 300 KiB còn JSON gốc dài 3 MiB, `Content-Length` nếu có nên phản ánh bytes nào?
7. Trong Spring Boot, cấu hình bật **response compression** có bảo đảm controller tự giải nén gzip request không?
8. Vì sao gửi `body(batch)` nhưng khai `Content-Encoding: gzip` có thể sai trên `RestClient`?
9. Khi nào `WebClient.bodyValue(byte[])` vẫn gây chi phí bộ nhớ lớn, và streaming compression đòi hỏi gì khác?
10. Tại sao test chỉ kiểm tra gzip magic bytes không đủ để xác minh request body đã được nén hợp lệ?
11. Nếu server giải nén thành công nhưng JSON sai schema, nên phân loại đây là loại lỗi gì?
12. Với `POST` bị timeout sau upload, có thể an toàn gửi lại bản không nén ngay không? Cần điều kiện nghiệp vụ nào?
13. Vì sao giới hạn request body theo kích thước **đã nén** là chưa đủ để bảo vệ server?

**Ghi nhớ:** Nén request giúp giảm số bytes trên mạng khi dữ liệu đủ lớn và có khả năng nén, nhưng **chỉ an toàn khi endpoint và các tầng trung gian thực sự hỗ trợ content coding đó**. `Content-Encoding: gzip` thông báo body gửi đi đã gzip; `Content-Type` vẫn mô tả dữ liệu gốc; `Accept-Encoding` trong request chủ yếu dùng cho thương lượng **nén response**. HTTP client tin cậy phải serialize rồi nén đúng một lần, không khai sai header, xác nhận capability của server, xử lý `415`/`413`/timeout đúng ngữ nghĩa, giới hạn tài nguyên và kiểm thử toàn tuyến.
