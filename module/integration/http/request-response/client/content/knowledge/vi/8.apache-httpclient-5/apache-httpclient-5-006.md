# Giải phóng response entity và quản lý vòng đời connection manager

> **Chương:** Apache HttpClient 5  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Trọng tâm:** Apache HttpComponents Client **5.x**, đặc biệt API **Classic (blocking)**. Các điểm khác biệt của API Async, Spring RestClient và JDK HttpClient được phân biệt khi cần thiết.

## 1. Một response đã nhận không có nghĩa connection đã rảnh

Giả sử ứng dụng gọi API sản phẩm 1.000 lần mỗi phút. Những request đầu tiên nhận HTTP `200` bình thường; sau một thời gian, request mới đợi lâu rồi lỗi vì hết kết nối trong pool. Nguyên nhân có thể không nằm ở upstream hay tốc độ mạng mà ở **response entity chưa được xử lý/giải phóng đúng cách**.

Trong Apache HttpClient 5 Classic, HTTP exchange liên quan đến:

1. **`CloseableHttpClient`:** đối tượng thực thi request, thường được tái sử dụng cho nhiều request.
2. **Connection manager:** quản lý việc tạo, cấp phát (*lease*), tái sử dụng và đóng kết nối vật lý.
3. **Response:** status, headers và tùy trường hợp có **`HttpEntity`** mang body.
4. **Entity stream:** luồng dữ liệu body có thể vẫn đang được đọc từ socket; khi chưa hoàn thành hoặc chưa đóng/giải phóng, kết nối có thể chưa quay về pool.

Một đoạn code chỉ lấy `response.getCode()` rồi bỏ mặc body trong API trả response thô có thể làm pool ngày càng thiếu connection khả dụng. Lỗi này đặc biệt khó thấy khi chạy một request đơn lẻ nhưng bộc lộ dưới tải đồng thời.

```mermaid
flowchart LR
    A["Nghiệp vụ"] --> B["CloseableHttpClient"]
    B --> C["Connection Manager"]
    C --> D["Lease connection"]
    D --> E["Origin / Gateway"]
    E --> F["Response status + entity"]
    F --> G{"Entity được xử lý<br/>và response giải phóng?"}
    G -- "Có, kết nối còn dùng được" --> H["Release về pool<br/>có thể reuse"]
    G -- "Có, nhưng hỏng / bị abort" --> I["Đóng kết nối vật lý<br/>pool có thể tạo mới"]
    G -- "Không" --> J["Lease giữ lâu / rò rỉ<br/>request sau phải chờ"]
```

**Mục tiêu bài học:**

- Biết chính xác vì sao phải tiêu thụ hoặc đóng response entity.
- Ưu tiên API **response handler** để client tự quản lý phần giải phóng trong những lời gọi Classic thông thường.
- Phân biệt **đóng response**, **đóng stream**, **trả connection về pool** và **đóng connection manager**.
- Thiết kế vòng đời pool đúng khi manager thuộc riêng một client hoặc được chia sẻ giữa nhiều client.
- Phân tích các timeout, giới hạn pool, lỗi mạng, retry và cách kiểm thử rò rỉ kết nối.
- Xây ví dụ Java với Apache HttpClient 5 mà không mang nhầm cú pháp của HttpClient 4.x sang 5.x.

## 2. Bản đồ các thành phần của Apache HttpClient 5

Apache HttpComponents Client 5 có hai mô hình chính:

| Mô hình | Client | Kiểu thực thi | Quản lý entity/connection |
| --- | --- | --- | --- |
| **Classic / blocking** | `CloseableHttpClient`, gói `org.apache.hc.client5.http.impl.classic` | Thread chờ request/response khi dùng `execute(...)` | Response handler, entity stream, cơ chế giải phóng Classic |
| **Async / non-blocking** | `CloseableHttpAsyncClient`, gói `org.apache.hc.client5.http.impl.async` | Lời gọi async với callback/future và response consumer | Async response consumer, lifecycle async pool, cancellation |

Ví dụ các kiểu quan trọng ở nhánh Classic:

| Class/interface | Vai trò |
| --- | --- |
| `HttpGet` / `HttpPost` | Biểu diễn request cụ thể |
| `HttpClients` | Factory/builder cho `CloseableHttpClient` |
| `ClassicHttpResponse` | HTTP response theo mô hình Classic, có entity nếu có body |
| `HttpEntity` | Mô tả body và cung cấp dữ liệu đọc |
| `HttpClientResponseHandler<T>` | Xử lý response bên trong một phạm vi mà client quản lý giải phóng tài nguyên |
| `EntityUtils` | Tiện ích đọc/tiêu thụ entity, phù hợp khi kích thước được kiểm soát |
| `PoolingHttpClientConnectionManager` | Pool connection Classic, giới hạn theo tổng và route |
| `PoolingHttpClientConnectionManagerBuilder` | Tạo manager và cấu hình giới hạn cơ bản |
| `RequestConfig` | Timeout chờ cấp connection, timeout phản hồi và các chính sách request khác |

**Dependency cơ bản** thường là artifact `org.apache.httpcomponents.client5:httpclient5` với phần HTTP Core 5 được quản lý tương thích. Cần lấy **phiên bản thực tế từ BOM/dependency management của dự án**; không tự trộn API `org.apache.http.*` của HttpClient 4.x với namespace `org.apache.hc.*` của phiên bản 5.x. Các ví dụ trong bài sử dụng API cơ bản của nhánh 5.x; trước khi sao chép vào dự án, kiểm tra JDK và minor version đang dùng.

```text
Ứng dụng
  |
  +-- CloseableHttpClient
         |
         +-- execution chain: auth / redirect / retry / protocol
         |
         +-- HttpClientConnectionManager
                |
                +-- Route A: leased / available / pending
                +-- Route B: leased / available / pending
                +-- Tạo kết nối / kiểm tra thời hạn / đóng kết nối
```

**Connection manager là thành phần sở hữu pool; response entity là tài nguyên của một HTTP exchange.** Hai vòng đời này liên quan nhưng không trùng nhau.

## 3. Entity và response có vòng đời riêng

### 3.1. Khi nào response có entity?

Một `ClassicHttpResponse` có thể có hoặc không có `HttpEntity`:

- `200 OK` với JSON hoặc file tải về thường có entity.
- `201 Created` có thể có representation body hoặc chỉ metadata.
- `204 No Content` **không có HTTP response body**.
- `304 Not Modified` không mang message content.
- Response của `HEAD` không mang message content, dù header có thể mô tả representation.
- `4xx`/`5xx` có thể mang JSON Problem Details, HTML từ gateway, text ngắn hoặc không có body.

Vì vậy, không dùng quy tắc “2xx thì luôn parse entity, lỗi thì không cần xử lý entity”. **Nhánh lỗi cũng phải giải phóng response**. Ngay cả khi không quan tâm nội dung, kết nối vẫn cần được trả về pool hoặc đóng an toàn.

### 3.2. Tiêu thụ entity, đóng entity stream và đóng response khác gì nhau?

| Thao tác | Tác dụng chính | Cần hiểu rõ |
| --- | --- | --- |
| Đọc hết body stream | Đưa con trỏ đọc tới cuối nội dung | Thường tạo cơ hội tái sử dụng kết nối giữ-alive nếu trạng thái kết nối hợp lệ |
| Đóng stream entity | Giải phóng tài nguyên liên quan tới luồng | Với body chưa đọc hết, kết nối có thể không tái sử dụng được; phụ thuộc triển khai |
| `EntityUtils.consume(entity)` | Tiêu thụ/đóng tài nguyên entity theo tiện ích Core 5 | Không phải phép màu biến một socket hỏng thành connection khỏe |
| Đóng response thô | Kết thúc quyền sở hữu response/exchange | Có thể giải phóng lease hoặc hủy connection; không đồng nghĩa luôn **reuse** |
| Response handler trả về kết quả | Client quản lý phần giải phóng sau khi handler hoàn tất | **Lựa chọn ưu tiên** cho phần lớn Classic call cần status/body ngắn |
| `CloseableHttpClient.close()` | Đóng client và tài nguyên do client sở hữu | Không thay thế việc xử lý response đúng khi ứng dụng đang chạy |
| `ConnectionManager.close()` | Đóng manager và các kết nối được nó quản lý | Chỉ gọi ở cuối vòng đời pool đúng chủ sở hữu |

**Release khác reuse.** Khi body không được tiêu thụ hết, kết nối bị lỗi, hết hạn hoặc bị server đóng, việc giải phóng một lease có thể dẫn tới **đóng socket** thay vì đưa socket cũ trở lại danh sách available. Đây là kết quả đúng về an toàn tài nguyên, dù hiệu quả keep-alive thấp hơn.

### 3.3. Hai cách tiếp cận Classic

1. **Response handler (khuyến nghị):** truyền một callback cho `CloseableHttpClient.execute(request, handler)`, xử lý kết quả **bên trong callback**, và để client quản lý tiêu thụ/giải phóng sau khi callback kết thúc.
2. **Response thô/manual (chỉ khi cần):** tự chịu trách nhiệm vòng đời response và body stream; không được bỏ response ngoài phạm vi đóng. Ở các bản 5.x gần đây, API như `executeOpen(...)` phục vụ thao tác thủ công nâng cao. Kiểm tra signature đúng minor version được sử dụng.

Không trả `InputStream` đang gắn với response ra ngoài response handler rồi mới đọc ở lớp nghiệp vụ: khi handler kết thúc, phần response có thể đã bị giải phóng/đóng. Nếu thực sự cần truyền dữ liệu luồng cho tầng khác, hãy thiết kế **cơ chế sở hữu/đóng** tường minh và bảo đảm resource không thoát ra vô hạn.

## 4. Dùng response handler để tránh rò connection

Đoạn mã sau minh họa Apache HttpClient 5 Classic cho một API GET trả JSON nhỏ. `HttpClientResponseHandler<T>` cho phép code đọc status và body trong phạm vi do `execute` kiểm soát.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

public final class ProductLookup {
    private final CloseableHttpClient client = HttpClients.createDefault();

    public String getProduct(long id) throws IOException {
        HttpGet request = new HttpGet(
                "https://catalog.example.test/v1/products/" + id);
        request.addHeader("Accept", "application/json");

        return client.execute(request, response -> {
            int status = response.getCode();
            HttpEntity entity = response.getEntity();

            // Dành cho body nhỏ, có giới hạn bởi hợp đồng API.
            String body = entity == null
                    ? ""
                    : EntityUtils.toString(entity, StandardCharsets.UTF_8);

            if (status == 200) {
                return body; // Thực tế parse/validate JSON trong adapter.
            }
            if (status == 404) {
                throw new IOException("Product not found");
            }
            throw new IOException("Catalog returned HTTP " + status);
        });
    }
}
```

Lưu ý vòng đời `client` trong ví dụ: để đơn giản, nó là field tái sử dụng nhưng **chưa có phương thức đóng**. Trong ứng dụng thực, hãy quản lý nó bằng vòng đời service/bean và `close()` tại thời điểm shutdown. Đừng sao chép nguyên một class có client sống vĩnh viễn vào môi trường cần giải phóng có kiểm soát.

**Lợi ích của response handler:**

- Dù callback trả kết quả hay ném exception, `execute` có phạm vi để xử lý/giải phóng entity và connection.
- Không có đường code nào vô tình trả về `CloseableHttpResponse` chưa được đóng cho caller.
- Có thể map HTTP 2xx/4xx/5xx thành kiểu lỗi miền ở cùng một điểm.
- Dễ áp dụng với connection pool và kiểm thử sau nhiều request đồng thời.

**Giới hạn:** `EntityUtils.toString` đọc body vào bộ nhớ. Ví dụ chỉ phù hợp khi response **nhỏ và kích thước được kiểm soát**. Đừng dùng nó để tải file nhiều GB hoặc đọc error body từ upstream không đáng tin mà không đặt giới hạn ở tầng stream/transport.

### 4.1. Nếu chỉ cần status, vẫn phải xử lý response đúng

```java
import org.apache.hc.client5.http.classic.methods.HttpDelete;

HttpDelete delete = new HttpDelete(
        "https://api.example.test/v1/sessions/42");

int status = client.execute(delete, response -> response.getCode());
// Response handler đảm nhiệm giải phóng; không giữ response sống bên ngoài.
```

Ngay cả khi response chứa một body lỗi không cần dùng, handler vẫn quản lý việc giải phóng khi callback kết thúc. Tuy nhiên, **không đồng nghĩa body rất lớn luôn được đọc về hết một cách tối ưu**: hiệu năng kết nối còn tùy entity/transport và cách kết nối được đóng. Với endpoint có thể trả payload rất lớn, cần chiến lược giới hạn và discard có kiểm soát.

### 4.2. Không trả entity hoặc stream ra khỏi callback

Ví dụ **sai thiết kế**:

```java
// KHÔNG NÊN: stream có thể không còn hợp lệ
// sau khi phạm vi response handler kết thúc.
InputStream leakedStream = client.execute(
        new HttpGet("https://api.example.test/big-file"),
        response -> response.getEntity().getContent());

// Code phía ngoài không sở hữu vòng đời response hợp lệ.
```

Giải pháp: **tiêu thụ stream bên trong handler** và trả kết quả đã hoàn tất (DTO, checksum, đường dẫn file đã ghi và đóng), hoặc dùng API streaming thủ công với cơ chế đóng tường minh khi thật sự cần.

## 5. Streaming entity lớn và giới hạn tài nguyên

Đối với file, event stream hoặc error body bất thường, không nên xây một `String` chứa toàn bộ response rồi mới kiểm tra kích thước. Một server trả body lớn bất thường có thể làm cạn heap trước khi kiểm tra.

### 5.1. Đọc có giới hạn trong response handler

Ví dụ Java 11+ dùng `InputStream` và đếm số byte. Dữ liệu được trả về là mảng byte **chỉ khi không vượt giới hạn**, phù hợp với lỗi HTTP nhỏ hoặc tài nguyên có giới hạn rõ.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import org.apache.hc.core5.http.HttpEntity;

public final class BoundedBody {
    private BoundedBody() {}

    public static byte[] read(HttpEntity entity, int limitBytes)
            throws IOException {
        if (entity == null) {
            return new byte[0];
        }
        if (limitBytes <= 0) {
            throw new IllegalArgumentException("limitBytes must be positive");
        }
        long declaredLength = entity.getContentLength();
        if (declaredLength > limitBytes) {
            throw new IOException("HTTP response body too large");
        }

        try (InputStream stream = entity.getContent();
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {

            byte[] buffer = new byte[8192];
            int count = 0;
            int n;
            while ((n = stream.read(buffer)) != -1) {
                if (n > limitBytes - count) {
                    throw new IOException("HTTP response body too large");
                }
                out.write(buffer, 0, n);
                count += n;
            }
            return out.toByteArray();
        }
    }
}
```

Sử dụng:

```java
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;

String errorSummary = client.execute(
        new HttpGet("https://api.example.test/v1/health"),
        response -> {
            byte[] bytes = BoundedBody.read(response.getEntity(), 16 * 1024);
            String text = new String(bytes, StandardCharsets.UTF_8);
            if (response.getCode() >= 400) {
                // Ở production: phân loại status và Content-Type,
                // không log nguyên nội dung lỗi chưa kiểm duyệt.
                return "HTTP " + response.getCode();
            }
            return text;
        });
```

**Phân biệt hai giới hạn:**

- `entity.getContentLength()` là metadata do server cung cấp, **có thể thiếu hoặc không đáng tin**; không đủ để ngăn tải quá lớn.
- Bộ đếm trong vòng `read` thực sự giới hạn số byte được giữ trong bộ nhớ của hàm này. Nếu kết nối gửi dữ liệu nén, vẫn cần xét **giới hạn sau giải nén** và cấu hình xử lý content compression của transport.

Khi vượt giới hạn và stream bị đóng sớm, connection có thể **không còn tái sử dụng được**. Đây là lựa chọn đúng khi phải bảo vệ tài nguyên. Response handler vẫn phải hoàn tất quyền sở hữu exchange; ứng dụng không nên tự cố đọc tiếp vô hạn chỉ để giữ keep-alive.

### 5.2. Streaming vào file/processor thay vì giữ hết trong RAM

Nếu xử lý tệp lớn, thực hiện copy và checksum trong phạm vi handler:

```text
HttpClient.execute(request, responseHandler)
    -> kiểm tra status và Content-Type
    -> lấy entity InputStream
    -> đọc theo từng chunk vào file tạm / streaming parser
    -> áp giới hạn byte, thời gian và quota ổ đĩa
    -> hoàn tất, đóng file
    -> handler kết thúc, response được giải phóng
    -> chỉ trả đường dẫn tệp đã hoàn chỉnh hoặc kết quả xử lý
```

Đừng trả một `InputStream` còn mở ra ngoài và giả định framework tự thu dọn. Nếu request bị hủy hoặc client ngừng hoạt động giữa chừng, cần dọn file tạm trong `finally` và phân biệt **kết quả chưa hoàn chỉnh** với tệp đã tải xong.

### 5.3. Body rỗng và lỗi HTTP

Ở `204 No Content`, không cần gọi JSON parser. Ở `404`/`503`, **có thể** có body lỗi mà ứng dụng muốn đọc; nếu không đọc body thì vẫn phải đảm bảo giải phóng response. Ở `200`, body cũng có thể vắng theo hợp đồng; đừng coi `response.getEntity() == null` luôn là lỗi transport.

Một kiểu kết quả adapter có thể phân biệt:

```text
SuccessWithBody(result)
SuccessWithoutBody
HttpFailure(status, sanitizedError)
TransportFailure(cause)
OutcomeUnknown(operationReference)
```

Trong đó `OutcomeUnknown` đặc biệt quan trọng nếu POST có side effect bị cắt kết nối sau khi server nhận request.

## 6. Khi cần xử lý response thô: quyền sở hữu là của bạn

Một số use case cần kiểm soát rất chi tiết response, thay vì response handler. Trong dòng HttpClient 5.x, API nâng cao `executeOpen(...)` trả về response thô ở những phiên bản cung cấp phương thức đó. Đọc tài liệu đúng minor version để xác nhận signature và kiểu response.

Mẫu **khái niệm**:

```java
// MÃ KHÁI NIỆM - điều chỉnh theo API 5.x cụ thể đang dùng.
//
// ClassicHttpResponse response = client.executeOpen(target, request, context);
// try (response) {
//     HttpEntity entity = response.getEntity();
//     if (entity != null) {
//         // Đọc / discard có giới hạn trong vòng đời response.
//     }
// } // Đảm bảo response được đóng kể cả khi có exception.
```

Không nên dùng overload `execute(request)` cũ chỉ để có response thô nếu phiên bản đang dùng đã khuyến cáo dùng response handler. Nhiều overload trả response trực tiếp được đánh dấu không khuyến nghị trong các bản 5.x vì caller dễ quên giải phóng. **Ưu tiên response handler**; chỉ chuyển sang thủ công nếu sự khác biệt thực sự cần thiết và đã có test đảm bảo close.

### 6.1. Mẫu sai thường gặp

**Sai 1 — bỏ response khi status khác 200:**

```java
// Ví dụ phản mẫu, KHÔNG dùng ở production:
//
// var response = client.execute(request);
// if (response.getCode() != 200) {
//     throw new IOException("Bad response"); // Không đóng response.
// }
// return EntityUtils.toString(response.getEntity());
```

**Sai 2 — đóng client cho mỗi request:**

```java
// Phản mẫu:
// try (CloseableHttpClient client = HttpClients.createDefault()) {
//     return client.execute(request, handler);
// }
// Lặp lại nhiều lần: khó tái sử dụng kết nối và tăng chi phí tạo pool.
```

Đóng client cuối mỗi request có thể *không rò rỉ*, nhưng làm mất lợi ích pooling và tạo tải kết nối/TLS không cần thiết. Nó chỉ hợp lý cho công cụ chạy một request hoặc tác vụ ngắn thực sự cần vòng đời ngắn.

**Sai 3 — giữ entity sau khi response đã đóng:**

```java
// Phản mẫu:
// HttpEntity entity = client.execute(request,
//         response -> response.getEntity());
// processLater(entity); // Không sở hữu stream còn sống.
```

**Sai 4 — chỉ đọc body của 2xx:** mọi nhánh lỗi có thể để lại entity chưa xử lý. Thiết kế điểm kết thúc exchange thống nhất để không bỏ sót `429`, `503` hoặc parse exception.

## 7. Quản lý vòng đời PoolingHttpClientConnectionManager

### 7.1. Tại sao cần pool?

Nếu mỗi request tạo một TCP/TLS connection mới, ứng dụng trả chi phí kết nối, handshake, file descriptor và CPU. Connection pooling cho phép **tái sử dụng kết nối đã thiết lập** khi điều kiện giao thức, route và trạng thái socket cho phép.

Một pool thường có:

- **Tổng số connection tối đa** trên manager.
- **Số connection tối đa cho mỗi route** (đường đến đích/proxy theo cách manager định nghĩa).
- **Leased:** connection đang được một exchange sử dụng.
- **Available:** connection có thể được cấp lại.
- **Pending:** request đang chờ connection được cấp.
- **Expired/idle connections:** cần được kiểm tra hoặc đóng theo chính sách.

Không được hiểu `maxConnTotal=100` nghĩa là mọi upstream cùng lúc đều có 100 connection khả dụng. Giới hạn **per-route**, workload, proxy và thời gian giữ lease có thể làm một upstream nghẽn trước khi tổng pool đạt giới hạn.

### 7.2. Tạo manager và gắn vào CloseableHttpClient

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(5))
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();

// Dùng chung client trong vòng đời service.
// Khi service shutdown: client.close();
// Trong cấu hình mặc định không shared, client sở hữu manager.
```

**Giải nghĩa giới hạn:**

| Thiết lập | Điều nó giới hạn | Không đồng nghĩa với |
| --- | --- | --- |
| `setMaxConnTotal(80)` | Tổng số connection pool có thể quản lý đồng thời | 80 request/giây; đây là concurrency resource, không phải rate limit |
| `setMaxConnPerRoute(20)` | Số connection cho một route | 20 request/giây cố định; một connection có thể phục vụ nhiều request nối tiếp |
| `setConnectionRequestTimeout(...)` | Khoảng chờ *lease* connection từ manager | Thời gian DNS/TCP/TLS hoặc thời gian chờ server |
| `setResponseTimeout(...)` | Timeout chờ phản hồi theo định nghĩa của transport Classic và phiên bản dùng | Deadline tổng của workflow, đặc biệt khi có retry/backoff |
| Connect timeout | Thời gian tạo kết nối mới ở lớp connect config/transport | Thời gian chờ pool cấp connection |
| Connection TTL / idle time | Giới hạn vòng đời hoặc thời gian không dùng của socket | Bảo đảm server không bao giờ đóng kết nối |

Tùy minor version của HttpClient 5, connect timeout có thể được cấu hình ở `ConnectionConfig` của connection manager, thay vì chỉ đặt ở `RequestConfig`. Khi triển khai, hãy xác minh API tương ứng với phiên bản đã khóa và **đo timeout bằng test**, không chỉ thấy một phương thức cùng tên rồi suy diễn.

### 7.3. Ba tình trạng khác nhau của pool

```mermaid
flowchart TD
    P["PoolingHttpClientConnectionManager"] --> A["AVAILABLE<br/>kết nối rảnh có thể reuse"]
    P --> L["LEASED<br/>đang phục vụ exchange"]
    P --> Q["PENDING<br/>đang chờ lease"]
    A -->|"Lease"| L
    L -->|"Response giải phóng,<br/>connection hợp lệ"| A
    L -->|"Socket hỏng/hết hạn/<br/>body bỏ dở"| X["Đóng socket"]
    Q -->|"Có connection phù hợp"| L
    Q -->|"Hết connectionRequestTimeout"| T["Timeout chờ pool"]
```

Khi `leased` ở mức tối đa, `available` thấp và `pending` tăng, cần điều tra:

1. Response/entity bị giữ lâu hoặc quên đóng?
2. Upstream chậm, timeout quá dài hoặc body truyền quá lớn?
3. Giới hạn per-route thấp so với concurrency cần thiết?
4. Retry đang làm số request tăng mạnh?
5. Client dùng một pool cho nhiều downstream có SLA rất khác nhau?

**Tăng `maxConnTotal` không chữa rò response.** Nó chỉ kéo dài thời gian đến lúc pool cạn, đồng thời có thể đẩy thêm tải tới upstream.

## 8. Ai sở hữu connection manager?

Có hai mô hình hợp lệ, nhưng phải chọn và ghi lại **trách nhiệm đóng tài nguyên**.

### 8.1. Manager thuộc riêng một HttpClient (mặc định thông thường)

```text
Service / Bean
   |
   +-- CloseableHttpClient
           |
           +-- PoolingHttpClientConnectionManager (owned)
```

Khi dùng `HttpClients.custom().setConnectionManager(manager).build()` mà **không** đánh dấu manager dùng chung, client thường được cấu hình **sở hữu** manager. Đóng `CloseableHttpClient` cuối vòng đời sẽ đóng những thành phần do nó sở hữu, bao gồm manager.

Ví dụ trong ứng dụng có lifecycle:

```java
import java.io.IOException;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;

public final class PartnerApiAdapter implements AutoCloseable {
    private final CloseableHttpClient client;

    public PartnerApiAdapter(CloseableHttpClient client) {
        this.client = client;
    }

    // Các phương thức gọi API tái sử dụng client tại đây.

    @Override
    public void close() throws IOException {
        client.close(); // Chỉ đúng khi adapter là owner của client.
    }
}
```

Nếu `client` được inject từ container mà **bean khác mới là owner**, adapter không nên tự đóng khi mỗi request kết thúc. Tránh nhiều thành phần cùng nghĩ mình là người chịu trách nhiệm shutdown.

### 8.2. Manager chia sẻ giữa nhiều HttpClient

Một số hệ thống muốn nhiều `CloseableHttpClient` dùng chung pool để tái sử dụng connection nhưng có execution chain/config khác nhau. Khi đó:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

PoolingHttpClientConnectionManager sharedManager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(25)
                .build();

CloseableHttpClient clientA = HttpClients.custom()
        .setConnectionManager(sharedManager)
        .setConnectionManagerShared(true)
        .build();

CloseableHttpClient clientB = HttpClients.custom()
        .setConnectionManager(sharedManager)
        .setConnectionManagerShared(true)
        .build();

// Cuối vòng đời ứng dụng:
// clientA.close();
// clientB.close();
// sharedManager.close(); // Owner bên ngoài đóng sau cùng.
```

`setConnectionManagerShared(true)` làm rõ rằng **client không chịu trách nhiệm đóng connection manager**. Thành phần sở hữu manager bên ngoài phải tự đóng nó khi các client không còn sử dụng. Nếu quên, pool/socket và các tài nguyên liên quan có thể tồn tại quá vòng đời dự kiến.

**Cảnh báo thiết kế:** một manager chia sẻ không tự biến mọi cấu hình thành “độc lập giữa client A và B”. Nó chia sẻ giới hạn và tài nguyên kết nối; vì thế không nên dùng chung một cách tùy tiện giữa:

- Hai tenant với yêu cầu cách ly credential khác nhau.
- Hai downstream có trust/TLS/proxy policy không tương thích.
- Hai nhóm công việc mà một nhóm streaming lâu làm nhóm còn lại bị đói connection.

Thông thường, **một client dùng chung cho một tập downstream có cấu hình tương thích** đơn giản hơn nhiều client độc lập chung manager. Chỉ dùng manager chia sẻ khi có lý do đo được và lifecycle được mô tả rõ.

### 8.3. Ma trận trách nhiệm

| Kiểu sở hữu | Ai tạo manager? | Ai đóng client? | Ai đóng manager? |
| --- | --- | --- | --- |
| Client mặc định sở hữu | Adapter/configuration khởi tạo manager rồi gắn vào client | Owner của client ở shutdown | Client đóng manager sở hữu theo lifecycle |
| Shared manager | Một bean/factory riêng | Mỗi owner của client đóng client của mình | Bean/factory sở hữu manager **đóng sau cùng** |
| Spring-managed request factory | Bean cấu hình Spring | Theo lifecycle và quy ước ownership bean | Phụ thuộc cách Spring factory/transport được cấu hình và được quản lý; phải kiểm tra |
| Job/CLI một lần | Trong phạm vi công việc | `try-with-resources` khi job kết thúc | Theo quyền sở hữu đã chọn |

Tránh hai lỗi trái ngược: **đóng sớm** manager khi request còn chạy và **quên đóng** manager khi ứng dụng dừng. Khi shutdown, ngừng nhận request mới, đợi công việc đang chạy hoàn tất theo giới hạn hợp lý, sau đó đóng client/manager theo thứ tự sở hữu.

## 9. Idle/expired connection và sức khỏe pool

Giải phóng đúng response giúp pool có connection available, nhưng các socket available không sống mãi. Proxy, NAT, load balancer hoặc origin có thể đóng connection nhàn rỗi mà client chưa biết.

Các biện pháp thường cần:

- **Time-to-live (TTL):** giới hạn tuổi tối đa của connection theo cấu hình manager.
- **Validate-after-inactivity:** khi phù hợp, kiểm tra connection đã idle đủ lâu trước khi tái sử dụng.
- **Đóng expired connections:** loại bỏ connection quá tuổi.
- **Đóng idle connections:** giảm socket giữ nhàn rỗi quá lâu; cân đối với chi phí reconnect.
- **Keep-alive strategy:** tôn trọng tín hiệu của server và cấu hình hợp đồng/hạ tầng.
- **Connection limits và timeout:** giảm nguy cơ hết socket, thread chờ hoặc retry khuếch đại.

Trong một số bản HttpClient 5, có thể bật cơ chế eviction thông qua builder:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.util.TimeValue;

CloseableHttpClient client = HttpClients.custom()
        .evictExpiredConnections()
        .evictIdleConnections(TimeValue.ofSeconds(30))
        .build();
```

Các tùy chọn eviction trên builder có thể dùng tác vụ dọn connection nền và **cần đóng client để giải phóng tác vụ/tài nguyên**. Với `setConnectionManagerShared(true)`, cơ chế eviction do HttpClient tự quản lý không nhất thiết áp dụng cho shared manager; owner bên ngoài phải lập chính sách dọn pool tương ứng. Luôn kiểm tra behavior trên phiên bản chính xác đang triển khai.

**Không dùng `Connection: close` cho mọi request chỉ để tránh xử lý entity.** Làm vậy có thể che triệu chứng nhưng đánh mất pooling, tăng handshake và tải upstream. Phương án bền vững là **quy tắc response lifecycle đúng + policy eviction + giới hạn connection**.

### 9.1. Quan sát trạng thái pool

`PoolingHttpClientConnectionManager` có thể cung cấp tổng số liệu pool qua `getTotalStats()`:

```java
// pool là PoolingHttpClientConnectionManager đã cấu hình.
var stats = pool.getTotalStats();

int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
```

Những giá trị này là **ảnh chụp tại một thời điểm**, có thể thay đổi ngay sau khi đọc trong ứng dụng đa luồng. Khi đưa vào metrics, nên đo theo thời gian, kết hợp latency, số request đang xử lý, số lần retry, timeout và số lượng connection tạo mới.

| Mẫu số liệu | Gợi ý nguyên nhân | Kiểm tra tiếp |
| --- | --- | --- |
| `leased` tăng và không giảm sau khi requests kết thúc | Response/entity không được giải phóng, xử lý body treo | Audit mọi nhánh trả về/exception và stream |
| `pending` tăng khi `leased` gần `max` | Pool bão hòa hoặc upstream chậm | Per-route limit, latency, timeout, concurrency |
| `available` gần 0 dù lưu lượng thấp | Kết nối bị đóng liên tục, TTL/idle quá ngắn, không reuse | Keep-alive, proxy/LB timeout, server close |
| Nhiều connection mới + p99 latency tăng | TLS handshake/reconnect hoặc socket lỗi | Connection reuse, TLS, gateway logs |
| Nhiều `connectionRequestTimeout` | Chờ lease hết ngân sách | Pool limit, leak, request concurrency, retry |
| Timeout đọc body trong khi pool vẫn rảnh | Upstream/network slow hoặc response lớn | Response timeout, body streaming, gateway |

**Không đánh đồng pending pool với queue nghiệp vụ**: pending là request chờ tài nguyên kết nối, chưa chắc đã gửi request tới upstream.

## 10. Ba loại thời gian chờ dễ bị nhầm

HTTP client đáng tin cần phân biệt rõ:

```text
Caller bắt đầu
   |
   +-- Chờ lease connection trong pool        -> connection request timeout
   |
   +-- DNS / tạo TCP / TLS hoặc proxy tunnel -> connect/handshake policy
   |
   +-- Gửi request và chờ response/body      -> response/socket timeout
   |
   +-- Retry, backoff, parse, business flow  -> deadline tổng của caller
```

| Timeout | Hiểu ngắn | Lỗi quan sát được |
| --- | --- | --- |
| **Connection request timeout** | Đợi pool cấp lease | Pool hết chỗ hoặc connection bị giữ lâu |
| **Connect timeout** | Thiết lập kết nối mới | DNS/routing/proxy/TCP hoặc đường mạng bất ổn, cần phân loại cụ thể |
| **Response timeout** | Chờ response theo cấu hình transport | Server trả chậm, body bị nghẽn, proxy hoặc upstream chậm |
| **Deadline tổng** | Ngân sách của toàn workflow gồm mọi attempt | Nhiều timeout/retry cộng lại làm quá SLA |

Thực tế, handshake TLS, DNS, proxy CONNECT và body streaming có thể có cơ chế timeout không trùng hoàn toàn với ba tên trên. Cần kiểm tra định nghĩa **theo phiên bản HC5 và transport đang dùng**, rồi kiểm thử server “chậm trước headers”, “nhỏ giọt body”, “treo khi tạo kết nối” và “pool cạn” thay vì suy luận từ một dòng cấu hình.

### 10.1. Retry có thể làm pool nghẽn hơn

Nếu 100 request ban đầu đều gặp `503` và mỗi client retry ba lần, số request đến upstream có thể tăng đáng kể, nhất là khi gateway cũng retry. Nếu response của từng lần thử không được giải phóng, pool nghẽn nhanh hơn nữa.

Nguyên tắc:

- Giới hạn attempts và thời gian tổng.
- Chỉ retry khi hợp đồng và tính idempotent cho phép.
- Cân nhắc `Retry-After` với `429`/`503` nếu có.
- Không retry POST có side effect sau timeout một cách mù quáng; server có thể đã xử lý trước khi phản hồi bị mất.
- Quan sát `retry count` và pool pending/leased cùng nhau.

## 11. Exception không được bỏ qua việc giải phóng response

Một response handler có thể ném ngoại lệ khi:

- JSON parse sai hoặc field bắt buộc không tồn tại.
- Status là `409`, `422`, `429` hoặc `503` và code quyết định ném lỗi nghiệp vụ.
- Body bị cắt, vượt giới hạn hoặc kết nối reset khi đang đọc.
- Caller hủy hoặc interrupt thread.

Điểm thiết kế: **ngay cả khi nhánh xử lý response thất bại, quyền sở hữu response vẫn phải được kết thúc**. Dùng response handler giúp tập trung điều này. Nếu dùng response thô, `try-with-resources`/`finally` phải bao phủ tất cả đường thoát, kể cả `return` và `throw`.

### 11.1. Không nuốt InterruptedException

Trong ứng dụng đồng bộ, nếu một API báo `InterruptedException`, không nên bắt rồi bỏ qua và tiếp tục retry vô hạn. Tùy tầng gọi, truyền lại exception hoặc khôi phục trạng thái interrupt khi chuyển thành exception khác:

```java
try {
    // gọi HTTP hoặc thao tác có thể bị interrupt...
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Interrupted while waiting for HTTP", ex);
}
```

Đoạn này minh họa chính sách interrupt; chữ ký `execute(...)` của từng API có thể ném loại exception khác nhau. Nếu dùng code tự tạo futures hoặc executor, cần bảo đảm cancellation không làm rò response/entity hoặc giữ pool lease vô hạn.

### 11.2. HTTP lỗi khác transport lỗi

| Tình huống | Có response HTTP hoàn chỉnh? | Ý nghĩa cho retry |
| --- | --- | --- |
| Origin trả `429` có JSON lỗi | Có | Theo hợp đồng, `Retry-After`, rate limit, deadline |
| Gateway trả `503` | Có | Có thể retry có điều kiện; đọc status/metadata |
| Response `200` nhưng body JSON sai | Có | Lỗi hợp đồng/dữ liệu, thường không retry mù |
| Client chờ lease pool hết hạn | Không có response từ upstream cho attempt đó | Có thể giảm concurrency/điều chỉnh pool thay vì retry |
| Kết nối cắt sau khi POST đã gửi | Không biết có response hay side effect cuối | **Outcome unknown**, dùng idempotency/đối soát |
| TLS handshake thất bại | Không có response HTTP của origin | Sửa trust/policy, không tự coi là 500 |

## 12. Phân biệt Classic và Async về giải phóng tài nguyên

Trong Apache HttpClient 5, `CloseableHttpAsyncClient` thuộc mô hình không chặn và thường cần:

1. Tạo async client với connector/connection manager phù hợp.
2. Gọi `start()` trước khi sử dụng.
3. Dùng **async response consumer/callback** để xử lý dữ liệu và tín hiệu hoàn tất/lỗi.
4. Quản lý cancellation, stream/backpressure/buffering phù hợp.
5. Gọi `close()` hoặc cơ chế close theo mode/lifecycle của phiên bản khi shutdown.

Ví dụ **lifecycle**, không chứa request cụ thể:

```java
import org.apache.hc.client5.http.impl.async.CloseableHttpAsyncClient;
import org.apache.hc.client5.http.impl.async.HttpAsyncClients;

CloseableHttpAsyncClient async = HttpAsyncClients.createDefault();
async.start();
try {
    // Gửi request bằng API async phù hợp của phiên bản đã chọn.
    // Future/callback/consumer phải xử lý completion và cancellation.
} finally {
    async.close();
}
```

**Không đưa hướng dẫn Classic “luôn gọi EntityUtils.consume” sang mọi API Async.** Với Async, body có thể được quản lý bởi `AsyncResponseConsumer`, callback hoặc cơ chế streaming cụ thể; resource release diễn ra theo hợp đồng của consumer/cancellation. Trả `Future` mà không quản lý completion/cancellation có thể giữ tài nguyên lâu, nhưng cách xử lý không giống đóng `CloseableHttpResponse` của Classic.

Các class pool của Classic và Async cũng khác nhau, ví dụ `PoolingHttpClientConnectionManager` (Classic) và `PoolingAsyncClientConnectionManager` (Async). Không dùng nhầm manager Classic cho async builder hoặc sao chép cấu hình chỉ vì tên gần giống.

## 13. Khi Apache HttpClient 5 chạy dưới Spring RestClient

Trong ứng dụng Spring, `RestClient` có thể dùng `HttpComponentsClientHttpRequestFactory` để thực thi HTTP qua Apache HttpClient 5 Classic. Khi đó:

```text
Spring RestClient
    -> HttpComponentsClientHttpRequestFactory
        -> Apache CloseableHttpClient
            -> PoolingHttpClientConnectionManager
```

Vì vậy, vấn đề response entity và pool **vẫn tồn tại** dù code ở tầng business chỉ gọi `restClient.get().retrieve().body(...)`. Spring request factory và message converter sẽ quản lý nhiều chi tiết, nhưng ứng dụng vẫn phải:

- Cấu hình timeout và giới hạn pool ở đúng transport.
- Không stream response ra ngoài phạm vi sở hữu mà quên đóng.
- Xác định **bean nào sở hữu client/factory/manager** khi startup/shutdown.
- Kiểm thử error body lớn, 204 không có body, 429/503, socket reset và nhiều request đồng thời.
- Theo dõi tài nguyên của manager thực tế, không chỉ metrics của tầng Spring.

**Điểm cần kiểm tra:** Spring `HttpComponentsClientHttpRequestFactory` có vòng đời/destroy liên quan đến HTTP client/connection pool. Nếu Spring container được giao quyền sở hữu factory, không tự đóng manager ở một bean khác khi request còn sống. Nếu manager được đánh dấu shared, phải xác định owner bên ngoài để đóng. Đừng giả định một call `RestClient` sẽ tự giải quyết mọi chi tiết pool.

So với JDK `HttpClient`:

| Đặc điểm | JDK HttpClient | Apache HttpClient 5 Classic |
| --- | --- | --- |
| HTTP transport | Có sẵn trong JDK 11+ | Dependency riêng của HttpComponents |
| API đọc body phổ biến | `BodyHandlers.ofString()`, `BodyHandlers.ofInputStream()` | `HttpEntity`, response handler, entity stream |
| Quản lý connection | JDK quản lý reuse nội bộ; mức tùy biến pool khác | `PoolingHttpClientConnectionManager` tùy biến tổng/per-route |
| Ownership | Tùy JDK/version và lifecycle client | `CloseableHttpClient`, manager owned/shared rõ ràng |
| Rủi ro giữ stream | Body handler/stream cần xử lý đúng | Body entity/response cần giải phóng đúng |

Chọn transport nào cũng phải trả lời: **request đã kết thúc chưa, dữ liệu body đã xử lý đủ chưa, connection đã có thể cấp lại hoặc đóng chưa, và ai đóng pool ở shutdown?**

## 14. Kiểm thử rò rỉ connection bằng HTTP server cục bộ

Một test tốt không chỉ gọi API một lần rồi kiểm tra `200`. Cần chạy **nhiều request hơn giới hạn pool**, bao gồm nhánh lỗi có body, và xác nhận sau mỗi exchange không còn lease bị giữ bất thường.

### 14.1. Ví dụ JUnit Jupiter + HttpServer

Ví dụ Java 11+ sau dùng HTTP/1.1 trên loopback để không phụ thuộc Internet. Apache HttpClient 5 Classic được gắn pool chỉ có **2 connections**; server lần lượt trả `503` có body và `204` không body. Response handler chỉ trả status, còn client quản lý việc giải phóng.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.junit.jupiter.api.Test;

class PoolReleaseTest {
    @Test
    void releasesConnectionsOnSuccessAndHttpErrors() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/unavailable", exchange -> {
            byte[] body = "temporarily unavailable"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(503, body.length);
            try (var stream = exchange.getResponseBody()) {
                stream.write(body);
            }
        });
        server.createContext("/empty", exchange -> {
            exchange.sendResponseHeaders(204, -1);
            exchange.close();
        });

        server.start();
        try {
            int port = server.getAddress().getPort();
            String base = "http://127.0.0.1:" + port;

            PoolingHttpClientConnectionManager manager =
                    PoolingHttpClientConnectionManagerBuilder.create()
                            .setMaxConnTotal(2)
                            .setMaxConnPerRoute(2)
                            .build();
            RequestConfig config = RequestConfig.custom()
                    .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                    .setResponseTimeout(Timeout.ofSeconds(2))
                    .build();

            try (CloseableHttpClient client = HttpClients.custom()
                    .setConnectionManager(manager)
                    .setDefaultRequestConfig(config)
                    .build()) {

                for (int i = 0; i < 20; i++) {
                    int code = client.execute(
                            new HttpGet(base + "/unavailable"),
                            response -> response.getCode());
                    assertEquals(503, code);
                }
                int empty = client.execute(
                        new HttpGet(base + "/empty"),
                        response -> response.getCode());
                assertEquals(204, empty);

                // Sau các response handler đã kết thúc,
                // không còn lease mà test này đang giữ.
                assertEquals(0, manager.getTotalStats().getLeased());
            }
            // client là owner mặc định; đóng client sẽ đóng manager.
        } finally {
            server.stop(0);
        }
    }
}
```

**Test chứng minh điều gì?**

- Có thể gọi liên tiếp nhiều lần vượt xa kích thước pool mà không giữ lease vì bỏ response.
- HTTP `503` có entity vẫn đi qua đường xử lý giải phóng.
- HTTP `204` không body không gây lỗi parse.
- `manager.getTotalStats().getLeased()` trở về 0 khi test đã hoàn tất các exchange.

**Test chưa chứng minh điều gì?**

- Chưa kiểm tra **50 request đồng thời** hoặc pending/lease timeout dưới tải.
- Chưa kiểm tra body đang đọc dở, reset giữa body, nén, TLS, proxy hoặc retry.
- Chưa đo performance, connection reuse vật lý hay thời gian shutdown.
- Chưa thay thế được test Spring integration với request factory/bean lifecycle thật.

### 14.2. Thử tải đồng thời và tạo lỗi có kiểm soát

Đề xuất một kịch bản nâng cao:

1. Đặt pool `maxConnTotal=3`, `maxConnPerRoute=2`.
2. Server test giữ hai response body mở trong 2 giây.
3. Gửi 10 request đồng thời tới cùng route.
4. Đặt `connectionRequestTimeout=500ms`.
5. Ghi `leased`, `pending`, số request thành công và số lease timeout.
6. Cho một response lỗi có body rất lớn và một response reset giữa chừng.
7. Bảo đảm mọi nhánh dừng/đóng resource, cuối test `leased=0`.

Kịch bản này phân biệt **pool hoạt động đúng nhưng quá nhỏ** với **pool bị rò connection**. Nếu pool chỉ có 2 connection/route và server giữ mỗi response 2 giây, một số request chờ lease rồi timeout là điều có thể dự kiến, không tự động là leak.

### 14.3. Ma trận fault injection

| Tình huống | Cách tạo | Điều kiểm tra |
| --- | --- | --- |
| 200 body nhỏ | Server trả JSON ngắn | Đọc và giải phóng entity |
| 204 body rỗng | Server trả 204 | Không parse entity; lease trả về |
| 404/429/503 có body | Server trả error body | Nhánh lỗi không làm rò lease |
| Body bị cắt giữa chừng | Server đóng socket sau một phần bytes | Lỗi được phân loại; connection hỏng không bị reuse như khỏe |
| Body lớn vượt ngưỡng | Streaming server gửi nhiều dữ liệu | Đọc có giới hạn; không OOM; đóng exchange |
| Response chậm trước headers | Delay xác định | Response/request timeout hoạt động theo policy |
| Body gửi nhỏ giọt | Server gửi nhiều chunk cách nhau | Không treo vô hạn; deadline tổng |
| Pool chạm giới hạn per-route | Nhiều request đồng thời | Pending và timeout chờ lease quan sát được |
| Server đóng keep-alive idle | Server/LB đóng socket sau idle | Client phục hồi bằng connection mới; xử lý stale connection |
| Retry `503` nhiều lần | Client và gateway có retry | Số attempt bị giới hạn, không khuếch đại vô tận |
| POST timeout sau khi origin xử lý | Server nhận request nhưng mất response | Outcome unknown, idempotency/đối soát |
| Client shutdown khi còn request | Dừng service giữa tải | Lifecycle có trình tự, không đóng pool trước khi exchange kết thúc |
| Shared manager bị đóng quá sớm | Hai client cùng pool | Client còn lại không bị đóng ngoài ý muốn bởi owner khác |

Không cần chạy mọi kịch bản trong unit test; nhóm lỗi mạng nên chạy với HTTP test server/proxy có điều khiển trong integration/CI phù hợp.

## 15. Chẩn đoán sự cố: pool pending tăng liên tục

Giả sử dashboard cho thấy:

```text
Pool max      = 20
Leased        = 20
Available     = 0
Pending       = 65
HTTP p99      = 12 s
Pool wait     = 1 s timeout
```

Đây là **dấu hiệu pool bão hòa**, chưa đủ kết luận pool bị rò. Điều tra theo thứ tự:

1. **Kiểm tra leased requests:** có response nào đã nhận status nhưng vẫn đọc body/parse mãi? Có nhánh lỗi `4xx/5xx` không dùng response handler/close?
2. **Đối chiếu thời gian đọc body:** file lớn, streaming hoặc upstream gửi chậm có thể giữ connection nhiều giây.
3. **Tìm lỗi pool per-route:** max total 100 nhưng route quan trọng chỉ 2 vẫn gây nghẽn.
4. **Kiểm tra retry:** một lỗi `503` có thể tạo nhiều request đồng thời trong khi connection vẫn đang giữ.
5. **Kiểm tra external limits:** proxy, gateway, server có thể giới hạn connection/stream hoặc đóng keep-alive sớm.
6. **Theo dõi sau khi tải giảm:** nếu `leased` vẫn không về 0 khi không có request chạy, khả năng lease bị giữ bất thường cao hơn.
7. **Kiểm tra shutdown/ownership:** pool có bị đóng từ bean khác, hoặc client được tạo mới mỗi request làm nổ số pool?

### 15.1. Phân biệt các hướng sửa

| Nguyên nhân xác định | Hướng giải quyết |
| --- | --- |
| Quên giải phóng response thô | Chuyển sang response handler hoặc `try-with-resources`; test tất cả nhánh lỗi |
| Luồng entity thoát khỏi callback | Xử lý stream trong scope hoặc thiết kế ownership streaming rõ |
| Server chậm | Timeout/deadline phù hợp, giới hạn concurrency, tối ưu downstream |
| Pool quá nhỏ so với workload đã đo | Điều chỉnh total/per-route có kiểm soát và load test |
| Retry amplification | Bỏ retry trùng lớp, backoff/jitter, giới hạn số attempt |
| Connection stale/expired | TTL, idle eviction, validate-after-inactivity và cấu hình LB |
| Close manager khi client khác còn dùng | Sửa ownership; shared manager chỉ đóng sau tất cả client |
| Pool không đóng khi shutdown | Đăng ký lifecycle hook/bean destroy đúng chủ sở hữu |

Không nên “sửa” bằng cách tăng giới hạn connection từ 20 lên 2.000 khi chưa biết upstream chịu được hay không. Điều đó có thể biến lỗi cục bộ thành quá tải toàn hệ thống.

## 16. Bài tập thiết kế và trả lời định hướng

### Tình huống A — Lỗi chỉ xuất hiện sau 500 request

Service gửi GET tới hai API. Sau một thời gian, hầu hết request báo timeout chờ pool; server logs cho thấy đã trả `404` từ lâu. Code chỉ đọc entity khi status 200.

**Câu hỏi:** Nguyên nhân có khả năng là gì? Sửa thế nào để mọi nhánh đều giải phóng?

**Gợi ý:** Nhánh `404` có thể bị bỏ qua response/entity. Ưu tiên `execute(request, responseHandler)` và xử lý status trong callback; nếu dùng response thô, dùng `try-with-resources` và đóng body/response. Viết test nhiều request 404/500 rồi kiểm tra leased trở về 0.

### Tình huống B — Manager dùng chung bị đóng bởi một service

Hai adapter A và B cùng dùng `PoolingHttpClientConnectionManager` có `setConnectionManagerShared(true)`. Khi A bị stop, code gọi `sharedManager.close()`, dù B vẫn xử lý request.

**Câu hỏi:** Sửa vòng đời thế nào?

**Gợi ý:** Owner của manager phải là một bean/factory sống ít nhất lâu bằng cả A và B. A chỉ đóng client của A; shared manager đóng **sau khi** cả hai client đã ngừng. Nếu không cần chia sẻ, mỗi adapter có manager riêng và đóng theo lifecycle độc lập.

### Tình huống C — File 2 GB làm đầy heap

Client gọi GET, lấy `EntityUtils.toString(entity, UTF_8)` để ghi file CSV rồi mới parse.

**Câu hỏi:** Có cần tăng heap hoặc số connection không?

**Gợi ý:** Không giải quyết gốc rễ. Dùng streaming trong response handler, đọc từng chunk, có giới hạn bytes/quota và ghi file tạm. Đảm bảo cleanup khi lỗi. Kết nối sẽ được giữ khi streaming, nên giới hạn concurrency riêng cho tải file lớn.

### Tình huống D — Tăng max pool nhưng timeout vẫn tăng

Pool `maxConnTotal=200`, `maxConnPerRoute=2`. Có 60 request đồng thời tới cùng một host, mỗi request chờ 3 giây. Giới hạn chờ lease là 1 giây.

**Câu hỏi:** Tại sao max total 200 không cứu được?

**Gợi ý:** Per-route 2 giới hạn concurrency của route đó. Nhiều request chờ lease và timeout dù tổng pool còn chỗ. Cần đo workload và tăng per-route nếu upstream chịu được, hoặc giảm concurrency, streaming duration và retry. Không kết luận tất cả timeout là leak.

### Tình huống E — Retry POST khi body bị mất

Client POST tạo đơn, server tạo đơn rồi connection reset trước khi client nhận response. Code retry 3 lần và tạo nhiều đơn.

**Câu hỏi:** Có liên quan đến giải phóng entity không?

**Gợi ý:** Đây là vấn đề **kết quả chưa xác định và idempotency**, khác với resource leak. Dù response lifecycle đúng, client vẫn không biết giao dịch đã hoàn tất nếu mất phản hồi. Cần idempotency key được server hỗ trợ, tra cứu trạng thái hoặc đối soát.

## 17. Checklist trước khi đưa Apache HttpClient 5 vào production

- [ ] Biết đang dùng **HttpClient 5.x Classic hay Async**; không trộn API 4.x và 5.x.
- [ ] Ưu tiên `execute(request, responseHandler)` cho lời gọi Classic thông thường.
- [ ] Không trả `HttpEntity`/`InputStream` chưa xử lý ra khỏi phạm vi sở hữu response.
- [ ] Nếu cần response thô, mọi nhánh thành công/lỗi/exception đều đóng response đúng cách.
- [ ] Không dùng `EntityUtils.toString` cho body không giới hạn hoặc response rất lớn.
- [ ] Có giới hạn kích thước body, độ sâu JSON, thời gian và quota bộ nhớ/ổ đĩa phù hợp.
- [ ] Hiểu **release không đồng nghĩa reuse**: stream bỏ dở có thể làm socket bị đóng.
- [ ] Tái sử dụng `CloseableHttpClient` giữa các request; không tạo pool mới theo từng lời gọi.
- [ ] Đã chọn max total/per-route theo concurrency và SLA của downstream, không theo số request/giây đơn thuần.
- [ ] Phân biệt timeout **chờ lease**, **connect**, **response** và **deadline tổng**.
- [ ] Có chính sách TTL, stale-connection validation, idle/expired eviction và shutdown.
- [ ] Đã ghi rõ ai **sở hữu/đóng** client và manager; nếu shared manager thì đóng sau tất cả client.
- [ ] Không dùng chung pool/cookie/credential/transport giữa tenant khác nhau nếu không bảo đảm cách ly.
- [ ] Đã đo `leased`, `available`, `pending`, `max` cùng latency, timeout, error rate và retry count.
- [ ] Đã kiểm thử 2xx/204/4xx/5xx, body lớn, body bị cắt, server chậm, pool cạn, cancellation và shutdown.
- [ ] Không retry POST mù sau timeout; có cơ chế idempotency hoặc đối soát khi outcome unknown.
- [ ] Không ghi credential, cookies, payload nhạy cảm vào log/trace; test server/proxy dùng dữ liệu giả.

**Kết luận:** Với Apache HttpClient 5, **giải phóng response entity** là trách nhiệm của *một HTTP exchange*, còn **đóng connection manager** là trách nhiệm của *vòng đời ứng dụng hoặc owner của pool*. Dùng response handler giúp tránh nhiều lỗi rò lease trong nhánh Classic; cấu hình pooling đúng giúp tối ưu connection reuse; nhưng muốn client thực sự tin cậy vẫn phải kiểm soát timeout, retry, tải lớn, lỗi mạng và shutdown. **Một pool có giới hạn hợp lý, số liệu quan sát được và ownership rõ ràng quan trọng hơn việc chỉ tăng max connections.**
