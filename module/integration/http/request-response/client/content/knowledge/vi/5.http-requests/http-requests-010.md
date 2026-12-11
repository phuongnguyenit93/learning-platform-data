# Phân biệt safe, idempotent và khả năng gửi lại body

Ứng dụng gọi `POST /payments`, server đã nhận và xử lý giao dịch nhưng kết nối mất trước khi phản hồi về client. Client còn giữ nguyên JSON ban đầu nên *có thể* gửi lại request. Tuy nhiên, **có khả năng gửi lại body không đồng nghĩa có quyền retry thao tác**: lần gửi thứ hai có thể tạo thêm một giao dịch. Ngược lại, `PUT /documents/42` có ngữ nghĩa idempotent nhưng nếu request body đến từ một `InputStream` chỉ đọc được một lần, thư viện HTTP có thể **không thể phát lại nội dung** sau khi kết nối hỏng.

Bài thuộc chương **Yêu cầu HTTP** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu là thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường. Ví dụ liên hệ **JDK `HttpClient`, Spring `RestClient` và `WebClient`**.

Ba câu hỏi cần trả lời riêng rẽ là:

1. **Safe:** Việc gọi endpoint có được hiểu là chỉ yêu cầu đọc thông tin không?
2. **Idempotent:** Nếu server nhận cùng một request nhiều lần, tác dụng nghiệp vụ dự kiến có tương đương chỉ nhận một lần không?
3. **Replayable body:** Nếu cần gửi lại request, client có thể tạo lại **đúng nội dung request body** để chuyển qua mạng hay không?

Một HTTP client tin cậy phải biết cả ba điều và chỉ thực hiện retry khi **hợp đồng nghiệp vụ**, **khả năng tạo lại request** và **điều kiện mạng/thời gian** cùng cho phép.

## 1. Ba thuộc tính thuộc ba lớp trách nhiệm

| Khái niệm | Định nghĩa thực hành | Thuộc về | Không đồng nghĩa với |
| --- | --- | --- | --- |
| **Safe** | Client chỉ yêu cầu thao tác đọc; không chủ ý gây thay đổi trạng thái nghiệp vụ | Ngữ nghĩa **phương thức + hợp đồng endpoint** | Không có log/metric, không cần xác thực, không tạo tải |
| **Idempotent** | Nhiều request giống hệt nhau có cùng tác dụng dự kiến trên server như một request | Ngữ nghĩa **thao tác phía server** | Response/status giống nhau, không tốn tài nguyên, không có race condition |
| **Replayable body** | Client có thể cung cấp lại toàn bộ body cho lần truyền tiếp theo | **Nguồn dữ liệu và HTTP transport** | Thao tác an toàn, idempotent hoặc chắc chắn server chưa xử lý |

Hai khái niệm đầu bàn về **ý nghĩa xử lý của server**; khái niệm thứ ba bàn về **khả năng thực thi I/O của client**.

```mermaid
flowchart TD
    A["Muốn thử gửi lại request?"] --> B{"Hợp đồng có cho phép<br/>gửi lại thao tác?"}
    B -->|Không| X["Không retry tự động;<br/>đối soát / báo trạng thái chưa rõ"]
    B -->|Có| C{"Có thể tái tạo<br/>body và header phù hợp?"}
    C -->|Không| Y["Không thể replay;<br/>cần tái tạo nguồn body"]
    C -->|Có| D{"Lỗi có thể phục hồi<br/>và còn retry budget?"}
    D -->|Không| Z["Dừng, trả lỗi / kết quả hiện có"]
    D -->|Có| E["Thử lại có giới hạn;<br/>backoff, jitter, telemetry"]
```

Sơ đồ là khung ra quyết định. **Safe** thường hỗ trợ kết luận một thao tác có thể gọi lại về mặt nghiệp vụ; **idempotent** giúp đánh giá việc gọi lại sau khi không rõ lần đầu đã thành công; **replayable** giúp transport thực hiện việc gọi lại đó. Riêng từng thuộc tính không đủ để quyết định retry.

## 2. Safe: client yêu cầu đọc, không chủ ý thay đổi nghiệp vụ

Theo ngữ nghĩa HTTP, **GET, HEAD, OPTIONS và TRACE** là các phương thức được định nghĩa là safe. Trong các ứng dụng tích hợp, GET/HEAD phổ biến hơn; TRACE thường bị vô hiệu hóa vì lý do bảo mật và không nên được bật chỉ để thử nghiệm.

Ví dụ:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.partner.example
Accept: application/json
```

GET ở đây yêu cầu đọc đơn hàng, không yêu cầu tạo/hủy đơn. Server có thể ghi audit log, tăng bộ đếm truy cập hay tính toán cache: **các tác dụng phụ đó không làm GET mất tính safe theo ngữ nghĩa giao thức**, miễn chúng không phải thay đổi nghiệp vụ mà client yêu cầu.

Ngược lại, thiết kế sau là sai về ý nghĩa:

```http
GET /v1/orders/42/cancel HTTP/1.1
Host: api.partner.example
```

Nếu GET này **hủy đơn**, API đã gán một hành động có tác dụng nghiệp vụ vào phương thức được kỳ vọng là đọc. Link preview, crawler, browser prefetch, health probe hoặc các cache có thể gọi GET ngoài ý định hủy đơn của người dùng.

**Safe không có nghĩa:**

- Endpoint luôn công khai hoặc không cần Authorization. GET truy vấn thông tin nhạy cảm vẫn phải kiểm tra quyền.
- Được phép gọi vô hạn. GET tốn CPU, băng thông, kết nối; vẫn cần timeout, giới hạn tốc độ và retry budget.
- Mọi lần đọc trả cùng dữ liệu. Server có thể đổi trạng thái giữa các lần gọi; ETag và cache là vấn đề riêng.
- Hệ thống tự động phát hiện được tác dụng phụ. Nếu API thực tế vi phạm ngữ nghĩa GET, client phải xử lý **theo hành vi thật của đối tác** và ghi nhận rủi ro, không retry mù quáng.

**HEAD** là yêu cầu metadata theo ngữ nghĩa tương ứng với GET, nhưng không có response body. Không nên nhầm **response body của HEAD** với vấn đề **request body có replay được hay không**: chúng là hai chiều truyền dữ liệu khác nhau.

## 3. Idempotent: lặp lại không nhân tác dụng nghiệp vụ dự kiến

Một thao tác idempotent có tính chất:

```text
effect(request thực hiện 1 lần)
  tương đương
effect(cùng request thực hiện nhiều lần)
```

Đây là tính chất của **tác dụng mong muốn ở server**, không phải phép so sánh byte của response. Theo ngữ nghĩa HTTP, GET, HEAD, OPTIONS, TRACE, PUT và DELETE là idempotent; POST và PATCH **không được bảo đảm** idempotent theo phương thức.

| Phương thức | Safe | Idempotent theo HTTP | Ghi chú tích hợp |
| --- | --- | --- | --- |
| `GET` | Có | Có | Truy vấn dữ liệu; response có thể thay đổi theo thời gian |
| `HEAD` | Có | Có | Không có response body |
| `OPTIONS` | Có | Có | Hỏi khả năng/tuỳ chọn giao tiếp; hỗ trợ tùy server |
| `TRACE` | Có | Có | Ít dùng và thường bị tắt vì rủi ro bảo mật |
| `POST` | Không | Không mặc định | Có thể tạo trùng; API có thể cung cấp idempotency key |
| `PUT` | Không | Có | Thay thế trạng thái tài nguyên tại URI xác định; lưu ý cập nhật đồng thời |
| `PATCH` | Không | Không mặc định | Một số patch cụ thể có thể idempotent; phụ thuộc phép biến đổi |
| `DELETE` | Không | Có | Lần đầu `204`, lần sau `404` vẫn có thể idempotent |

### PUT: body giống nhau, trạng thái cuối giống nhau

```http
PUT /v1/profiles/42 HTTP/1.1
Host: api.partner.example
Content-Type: application/json

{"name":"Lan","city":"Ha Noi"}
```

Theo hợp đồng PUT thay thế đầy đủ biểu diễn này, gửi cùng request một lần hay nhiều lần đưa tài nguyên về cùng trạng thái mong muốn. Không có yêu cầu response phải cùng status: lần đầu có thể `201 Created`, lần sau `200 OK` hoặc `204 No Content`.

Tuy nhiên, idempotency **không giải quyết cập nhật đồng thời**. Nếu một client khác sửa tài nguyên xen giữa hai lần PUT, lần lặp lại có thể ghi đè thay đổi đó. Dùng ETag/`If-Match` hoặc cơ chế phiên bản theo hợp đồng để hạn chế *lost update*.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as Server
    C->>S: PUT /profiles/42 + If-Match "v3"
    S->>S: Ghi trạng thái mới, ETag "v4"
    S--xC: 204 bị mất trên mạng
    C->>S: PUT lại cùng body + If-Match "v3"
    S-->>C: 412 Precondition Failed
```

Trường hợp này **không chứng minh PUT lần đầu thất bại**: phiên bản đã thay đổi có thể là kết quả của chính lần gửi đầu tiên. Client không nên tự bỏ `If-Match` rồi ghi đè. Hãy đọc lại trạng thái/tra cứu kết quả để xác định ý định đã được thực hiện chưa.

### DELETE: tác dụng như nhau, response khác nhau

`DELETE /drafts/42` lần đầu xóa nháp, lần hai có thể nhận `404 Not Found` vì nháp đã vắng mặt. Nếu trạng thái cuối cùng vẫn là không có bản nháp tại URI đó, tính idempotent vẫn được giữ. **Không** đặt điều kiện “mỗi lần retry phải nhận `204`” làm định nghĩa idempotency.

### PATCH và POST có thể trở thành idempotent theo hợp đồng

PATCH thay giá trị cụ thể có thể được thiết kế idempotent:

```http
PATCH /v1/orders/42 HTTP/1.1
Content-Type: application/merge-patch+json

{"note":"urgent"}
```

Nếu API áp dụng JSON Merge Patch chuẩn và không có biến đổi phụ khác, lặp lại việc gán `note="urgent"` thường cho cùng trạng thái cuối. Ngược lại, JSON Patch thêm phần tử vào cuối mảng:

```json
[{"op":"add","path":"/tags/-","value":"urgent"}]
```

Có thể thêm `urgent` nhiều lần nếu được thực hiện lặp, nên không được coi là idempotent mặc định.

Với POST, nhiều dịch vụ thanh toán hoặc tạo đơn cung cấp một hợp đồng **idempotency key**:

```http
POST /v1/payments HTTP/1.1
Host: api.partner.example
Content-Type: application/json
Idempotency-Key: intent-42-unique-key

{"orderId":"42","amount":125000,"currency":"VND"}
```

**Header này chỉ có tác dụng khi server hỗ trợ.** Cần biết phạm vi key, thời gian lưu, cách xử lý payload khác nhau cùng key, phản hồi được ghi nhớ và lỗi khi key hết hiệu lực. Key phải **ổn định cho một ý định nghiệp vụ qua các lần retry**, và phải **khác cho ý định mới**. Không tạo key mới cho mỗi lần gửi lại cùng một thanh toán.

## 4. Replayable body: client có thể truyền lại cùng nội dung không?

**Request body** là dữ liệu client gửi tới server, ví dụ JSON của POST, biểu diễn đầy đủ của PUT hoặc dữ liệu tệp upload. Khi gặp timeout, xác thực yêu cầu gửi lại, redirect hoặc retry, HTTP stack có thể cần **đọc lại body từ đầu**. Khả năng đó gọi là *request-body repeatability/replayability*.

Một request body được coi là replayable khi client có cách **tạo lại nội dung cần truyền** cho lần gửi mới:

- **Dữ liệu đã lưu trong bộ nhớ:** chuỗi JSON, `byte[]` được giữ ổn định.
- **Dữ liệu ở tệp:** có thể mở một luồng đọc mới từ đầu tại mỗi lần thử, miễn tệp không bị thay đổi trong thời gian đó.
- **Nguồn sinh dữ liệu có thể tạo lại:** dùng factory/supplier hoặc cold publisher tái tạo luồng ở mỗi lần subscribe.

Một request body có thể *không replayable* khi:

- Lấy từ một `InputStream` đã mở một lần và không thể seek/reset hoặc mở lại.
- Đọc trực tiếp từ socket, camera, stdin, thiết bị hoặc luồng sự kiện sống.
- Dùng một **hot publisher** phát dữ liệu khi có sự kiện, dữ liệu đã phát không có lại cho subscriber mới.
- Trình tạo body có side effect hoặc dữ liệu không ổn định: mỗi lần đọc tạo giá trị khác nhau.

| Nguồn body | Có thể replay? | Điều kiện |
| --- | --- | --- |
| `String`/JSON bất biến | Thường có | Dùng cùng bytes và charset cho mỗi lần gửi |
| `byte[]` | Thường có | Không sửa mảng trong lúc request/retry |
| `Path`/tệp trên đĩa | Có thể | Mở lại từ đầu, tệp không đổi và vẫn tồn tại |
| `Supplier<InputStream>` | Có thể | Supplier **cấp luồng mới** ở mỗi lần gọi; mọi luồng đọc cùng nội dung |
| Một `InputStream` mở sẵn | Thường không | Không giả định stream hỗ trợ reset, mở lại hoặc còn dữ liệu |
| `Flux`/`Publisher` | Tùy loại | Cold + tái subscribe tạo lại dữ liệu; hot/one-shot có thể không |
| Multipart | Tùy từng phần | **Mọi phần** đều phải đọc lại được; metadata/boundary tuân theo hợp đồng |
| Luồng ký/chunk tự sinh | Tùy loại | Body, checksum, chữ ký và metadata được tái tạo nhất quán |

**Replayable không có nghĩa bytes tự động giống nhau.** Với body lấy từ tệp có thể bị thay đổi, nguồn dữ liệu cập nhật theo thời gian hoặc serializer không xác định thứ tự, lần thử sau có thể gửi payload khác. Với idempotency key, nhiều server từ chối một key đi kèm payload khác vì đó không còn là cùng một ý định request.

### Vì sao không chỉ gọi `mark()/reset()`?

Một số Java `InputStream` hỗ trợ `mark`/`reset`, nhưng nhiều stream mạng/tệp mặc định không hỗ trợ hoặc có giới hạn số byte. Ngay cả khi `reset` khả dụng, việc rewind sau lỗi, đóng luồng, nhiều subscriber đồng thời và đổi trạng thái tệp vẫn khó kiểm soát. **Tạo một luồng mới từ nguồn bất biến** thường rõ ràng hơn cho upload được phép retry.

### Khả năng gửi lại request khác với khả năng đọc lại response

Client có thể gửi GET rất dễ (thường không có request body), nhưng response là một tệp 5 GB đang tải dở. Nếu kết nối đứt, tải lại hay tiếp tục bằng `Range`/`If-Range` là **bài toán tiêu thụ response**, không phải khả năng phát lại request body. Chỉ tiếp tục tải từng phần khi server hỗ trợ range và có cơ chế xác nhận phiên bản tài nguyên.

## 5. Ví dụ đối chiếu: có replay được vẫn có thể không nên retry

| Tình huống | Safe? | Idempotent? | Body replayable? | Quyết định retry |
| --- | --- | --- | --- | --- |
| `GET /orders/42`, không có body | Có | Có | Không cần replay body | Có thể retry lỗi tạm thời, có giới hạn |
| `PUT /documents/42` gửi `byte[]` ổn định | Không | Có theo ngữ nghĩa PUT | Có | Có thể cân nhắc retry và điều kiện phiên bản |
| `PUT /documents/42` đọc stream một lần | Không | Có theo ngữ nghĩa PUT | **Không chắc** | Không thể retry cho đến khi nguồn truyền được tái tạo |
| `POST /payments` gửi JSON `byte[]` | Không | Không mặc định | Có | **Không tự retry** nếu thiếu hợp đồng chống xử lý trùng |
| `POST /payments` + key được server hỗ trợ | Không | Có thể bảo đảm theo hợp đồng key | Có | Retry có điều kiện khi server bảo đảm idempotency |
| `PATCH` thêm phần tử vào mảng | Không | Không mặc định | Có thể | Không retry tự động chỉ dựa vào body |
| `DELETE /drafts/42` không có body | Không | Có | Không cần replay body | Có thể retry khi phù hợp với hợp đồng và precondition |

Đặc biệt, **idempotent không đồng nghĩa “thành công khi gọi lại”**: request PUT có `If-Match` có thể nhận `412` ở lần thử sau khi lần đầu đã cập nhật xong. Client cần phản ánh đúng trạng thái cuối, không tự suy luận chỉ từ một status.

## 6. Khi nào một HTTP stack muốn gửi lại body?

Nguyên nhân không chỉ đến từ bộ retry do lập trình viên viết:

1. **Lỗi truyền tải:** kết nối bị reset, mất phản hồi, timeout khi đọc hoặc mất kết nối giữa lúc upload. Không thể suy ra server đã nhận bao nhiêu byte.
2. **Xác thực thách thức:** HTTP `401` hoặc proxy `407` có thể kích hoạt một quy trình xác thực và gửi lại request, tùy client và cấu hình.
3. **Redirect:** `307 Temporary Redirect` và `308 Permanent Redirect` yêu cầu giữ nguyên method khi tự động follow; nếu body không replayable, client có thể không thể phát lại. `303 See Other` thường chuyển sang request GET tới URI mới, nên không cùng dạng replay body.
4. **Retry do SDK/filter/client/gateway:** các tầng có thể thử lại độc lập. Khi một tầng cần đọc lại body mà nguồn chỉ dùng một lần, lần thử mới có thể phát sinh lỗi hoặc gửi body thiếu.

Không phải thư viện nào cũng tự động retry hay follow redirect; cách xử lý tùy phiên bản và cấu hình. Cũng không được **tự động forward credential** đến một origin khác khi redirect nếu chưa kiểm tra ranh giới tin cậy.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant C as HTTP client
    participant S as API đối tác
    A->>C: POST + body có thể gửi lại
    C->>S: Gửi request body
    S->>S: Có thể đã ghi giao dịch
    S--xC: Mất response / timeout
    Note over C: Có bytes để gửi lại<br/>nhưng chưa biết server đã xử lý?
    C-->>A: Lỗi/trạng thái chưa rõ
    A->>S: Tra cứu theo ID/key (nếu API hỗ trợ)
    S-->>A: Trạng thái giao dịch
```

Điều kiện phải rõ: **mất response không có nghĩa server không nhận request**. Với thao tác không idempotent, gửi lại mà không có cơ chế chống trùng có thể phá vỡ nghiệp vụ dù thư viện có thể đọc lại body hoàn hảo.

## 7. JDK `HttpClient`: tái sử dụng payload và tạo nguồn body mới

Trong Java 11+, JDK `HttpClient` dùng `HttpRequest.BodyPublisher` để xuất request body. Loại publisher và cách tạo dữ liệu quyết định khả năng cung cấp dữ liệu ở những lần phát request mới.

### 7.1. Payload nhỏ: giữ dữ liệu ổn định trong bộ nhớ

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

// Dùng nội bộ một adapter, ví dụ payload JSON đã được chuẩn hóa.
byte[] json = (
    "{\"orderId\":\"42\",\"amount\":125000,\"currency\":\"VND\"}"
).getBytes(StandardCharsets.UTF_8);

HttpRequest paymentRequest = HttpRequest.newBuilder()
    .uri(URI.create("https://api.partner.example/v1/payments"))
    .timeout(Duration.ofSeconds(4))
    .header("Content-Type", "application/json")
    .header("Idempotency-Key", idempotencyKey)
    .POST(HttpRequest.BodyPublishers.ofByteArray(json))
    .build();
```

`HttpClient` và `BodyPublishers.ofByteArray` có sẵn từ Java 11. Trong ứng dụng thật, nên tạo JSON bằng serializer phù hợp thay vì tự nối chuỗi. Mảng byte giữ trong bộ nhớ là ví dụ thuận tiện để request body có thể tạo lại; **đừng sửa payload** giữa các lần thử.

Payload `json` ở đây có khả năng gửi lại, nhưng **chỉ retry `POST /payments` nếu hợp đồng idempotency của đối tác cho phép**. `Idempotency-Key` phải giữ nguyên qua retry cho cùng ý định, không thay đổi khi timeout; tuyệt đối không giả định header tự tạo ra tính idempotent.

### 7.2. Upload lớn: tái mở `InputStream` thay vì giữ một stream cũ

Giả sử `PUT /v1/documents/42` cập nhật toàn bộ nội dung tài liệu. Nếu body đến từ tệp lớn, việc tải toàn bộ vào RAM chỉ để có thể gửi lại có thể gây áp lực bộ nhớ. Có thể cung cấp một **supplier mở stream mới**:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

public final class ReplayableDocumentRequest {
    public static HttpRequest createPut(Path file, String etag) {
        HttpRequest.BodyPublisher body =
            HttpRequest.BodyPublishers.ofInputStream(() -> {
                try {
                    // Tạo một stream mới từ đầu cho mỗi lần publish.
                    return Files.newInputStream(file);
                } catch (IOException ex) {
                    throw new UncheckedIOException(ex);
                }
            });

        return HttpRequest.newBuilder()
            .uri(URI.create("https://api.partner.example/v1/documents/42"))
            .timeout(Duration.ofSeconds(20))
            .header("Content-Type", "application/octet-stream")
            .header("If-Match", etag)
            .PUT(body)
            .build();
    }
}
```

Supplier phải **tạo stream mới cho mỗi lần gọi**. Viết `() -> existingInputStream` sẽ trả về cùng luồng đã đọc dở và **không** làm nó replayable. Để đảm bảo payload giữ nguyên, không cho phép file bị thay đổi trong lúc upload/retry; có thể lấy bản snapshot tạm, kiểm tra checksum/kích thước trước khi gửi và quản lý vòng đời tệp.

JDK còn cung cấp `BodyPublishers.ofFile(path)` cho nội dung tệp, `ofString(...)` và `ofByteArray(...)` cho payload có sẵn. Với `BodyPublishers.fromPublisher(...)` hoặc publisher tự triển khai, cần kiểm chứng **subscription mới có tạo lại đúng bytes hay không**; không mặc định mọi `Flow.Publisher` đều phát lại được.

**Quan trọng:** ví dụ chỉ tạo request, chưa tự định nghĩa retry. Thư viện có thể thực hiện những thao tác gửi lại nội bộ theo cấu hình/protocol, nhưng không được dựa vào hành vi không được xác minh. Quyết định retry ở tầng nghiệp vụ phải kiểm tra **PUT được server hỗ trợ**, idempotency thực tế, precondition, lỗi và deadline.

### 7.3. Dấu hiệu body một lần sử dụng

```java
// Không nên làm thế này nếu request có thể cần gửi lại:
InputStream once = Files.newInputStream(file);
var body = HttpRequest.BodyPublishers.ofInputStream(() -> once);
```

Supplier không biến một nguồn dữ liệu thành có thể tái sử dụng nếu nó luôn trả lại cùng một stream. Khi một lần gửi lỗi giữa chừng, lần sau có thể đọc từ vị trí hiện tại, gặp stream đã đóng hoặc nhận EOF.

## 8. Spring `RestClient` và `WebClient`: replay phụ thuộc cách cung cấp body

Spring hỗ trợ chuyển object thành JSON, truyền `byte[]`, `Resource` hoặc một publisher. Nhưng **tên API gửi HTTP không tự bảo đảm** rằng nguồn body đọc lại được trong mọi tình huống.

### 8.1. `RestClient` với body ổn định

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

// byte[] này phải được giữ nguyên trong suốt vòng đời request/retry.
byte[] fullDocument = loadDocumentSnapshot();
ResponseEntity<Void> result = client.put()
    .uri("/v1/documents/{id}", "42")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .header("If-Match", previousEtag)
    .body(fullDocument)
    .retrieve()
    .toBodilessEntity();
```

Ví dụ giả định `loadDocumentSnapshot()` và `previousEtag` do ứng dụng cung cấp. Trong hệ thống thật, cấu hình transport, timeout và giới hạn bộ nhớ cần được xác nhận. Với dữ liệu lớn, cân nhắc `FileSystemResource`/streaming theo khả năng của `ClientHttpRequestFactory` và kiểm tra cách body được đọc lại; **`InputStreamResource` gắn với một stream đang mở thường không thể tiêu thụ lần thứ hai**.

Mỗi khi dùng HTTP stack có auto-retry, redirect hoặc auth handshake, cần kiểm chứng **message converter, request factory và nguồn dữ liệu** có thể phát lại body hay không. Không suy ra một API `body(resource)` luôn rewind được mọi loại `Resource`.

### 8.2. `WebClient`: cold publisher và subscription mới

Trong Reactor, **cold publisher** có thể tạo lại dữ liệu khi có subscription mới. **Hot publisher** có thể đã phát dữ liệu trước subscription và không replay được. `retryWhen(...)` thường làm publisher được **subscribe lại**, nhưng nguồn body cũng phải hỗ trợ việc đó.

Ví dụ body nhỏ giữ trong `byte[]`:

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

byte[] payload = loadDocumentSnapshot();
Mono<ResponseEntity<Void>> response = webClient.put()
    .uri("/v1/documents/{id}", "42")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .header("If-Match", previousEtag)
    .bodyValue(payload)
    .retrieve()
    .toBodilessEntity();
```

Khi `response` được subscribe, request mới thực hiện I/O. Nếu gắn retry operator, nó có thể subscribe lại và phát request lần nữa. **Chỉ sử dụng retry đó sau khi đã xác minh tính idempotent, nguồn body và loại lỗi cho phép**, không thêm `retryWhen` cho mọi HTTP request.

Ví dụ luồng đọc tệp tạo mới cho mỗi subscription (minh họa Spring WebFlux):

```java
import java.nio.file.Path;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Path file = Path.of("/data/uploads/document.bin");

Flux<DataBuffer> chunks = Flux.defer(() ->
    DataBufferUtils.read(file, new DefaultDataBufferFactory(), 8192));

Mono<Void> upload = webClient.put()
    .uri("/v1/documents/{id}", "42")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .body(BodyInserters.fromDataBuffers(chunks))
    .retrieve()
    .bodyToMono(Void.class);
```

`Flux.defer(...)` ở đây tạo publisher đọc tệp mới cho mỗi subscription. Vẫn cần bảo đảm tệp không đổi, xử lý hủy/cancellation và giải phóng `DataBuffer` đúng quy ước Spring/WebFlux; không giữ `DataBuffer` đã sử dụng để phát lại. Đoạn mã chỉ mô tả **nguồn dữ liệu có thể phát lại**, không áp đặt retry hay chỉ ra chính sách buffer của HTTP connector.

Với `Flux` lấy từ camera, socket hoặc message stream có side effect, subscribe lại có thể cho nội dung khác hoặc không còn nội dung. Đừng đánh đồng “publisher có thể subscribe lại” với “cùng bytes chắc chắn được gửi lại”.

## 9. Retry an toàn cần nhiều điều kiện hơn safe/idempotent

Một hàm quyết định retry có thể được mô tả như sau:

```text
mayRetry =
    operationPermitsReplay
    AND requestCanBeRecreated
    AND failureIsRetryable
    AND retryBudgetRemains
    AND authenticationAndPreconditionsRemainValid
```

Ở đây `operationPermitsReplay` phải dựa trên **ngữ nghĩa thực tế**:

- Với GET/HEAD thực sự safe, retry lỗi tạm thời thường hợp lý nếu còn ngân sách thời gian.
- Với PUT/DELETE idempotent, có thể retry khi body (nếu có) replayable và điều kiện phiên bản phù hợp; cần xử lý `412`/`404` đúng hợp đồng.
- Với POST/PATCH, chỉ retry khi **hợp đồng** đảm bảo không nhân tác dụng (idempotency key, thao tác thật sự idempotent hoặc cơ chế đối soát đã định nghĩa).
- Nếu service thực tế dùng GET gây side effect nghiệp vụ, cần coi nó là thao tác rủi ro và xử lý riêng dù method trên dây là GET.

### Phân biệt lỗi trước, trong và sau khi gửi

| Tình huống | Có thể khẳng định điều gì? | Hành động |
| --- | --- | --- |
| Lỗi DNS khi chưa kết nối | Client không giao tiếp được với origin theo lần thử đó | Có thể retry nếu hợp đồng và budget cho phép |
| Không thiết lập được kết nối TCP/TLS | Chưa có HTTP request hoàn chỉnh được gửi qua kết nối thất bại đó | Có thể retry khi lỗi tạm thời, kiểm tra nguyên nhân bảo mật |
| Timeout/connection reset trong lúc upload | Không rõ server đã nhận/ghi bao nhiêu hoặc có xử lý phần nào | Cần body replayable và idempotency/đối soát |
| Timeout sau khi gửi hết body | **Không rõ server đã xử lý xong chưa** | Không gửi lại POST có side effect nếu thiếu chống trùng |
| `429` hoặc `503` có HTTP response | Có status/header từ phía phản hồi, nhưng không tự suy ra mọi side effect đều chưa xảy ra | Dựa vào hợp đồng, `Retry-After` và loại thao tác |
| `409`/`412` | Có xung đột hoặc precondition không còn đúng | Đọc lại/tranh chấp trạng thái; không retry y nguyên vô hạn |

`Retry-After` có thể là số giây hoặc ngày giờ HTTP; phải áp dụng giới hạn tổng thời gian và cân nhắc quota, không chờ vô hạn. Exponential backoff có jitter làm giảm tình trạng đồng loạt thử lại khi downstream gặp sự cố. Một số server có thể trả lỗi tạm thời nhưng không hứa request chưa xử lý; đây vẫn là lý do cần idempotency khi retry tác vụ có side effect.

### Retry chồng tầng làm nhân số request

Nếu wrapper ứng dụng thử tối đa ba lần gọi SDK, và SDK thử tối đa ba HTTP request cho mỗi lần gọi, một ý định nghiệp vụ có thể tạo **đến chín request** ở downstream. Gateway có thể có thêm chính sách retry nữa. Cần cấu hình một chiến lược có giới hạn xuyên suốt và đo **số HTTP request thực tới server**, thay vì chỉ đếm lần method được gọi.

### Idempotency key, chữ ký và dữ liệu cần ổn định

Giữa các lần retry của **cùng ý định nghiệp vụ**:

- Giữ nguyên idempotency key khi API hỗ trợ, cùng tham số và cùng payload theo điều kiện của hợp đồng.
- Nếu chữ ký gồm timestamp/nonce có hạn, cần ký lại theo quy tắc của nhà cung cấp **mà không đổi ý định và payload**. Không dùng chữ ký cũ quá hạn hoặc gửi token sang origin không được tin cậy.
- Nếu body được nén hoặc là multipart, kiểm chứng nội dung hợp đồng, các phần dữ liệu, checksum, metadata và quy tắc canonicalization. Có thể cần cố định bytes hoặc dùng cách ký được API hỗ trợ.
- Bảo đảm deadline và token vẫn hợp lệ; `401` do token hết hạn không phải lý do retry vô hạn.
- Không đặt `Authorization`, token hoặc body nhạy cảm vào log để “chứng minh hai request giống nhau”. Có thể dùng hash của payload khi được phép, cùng mã correlation/trace và số lần thử để quan sát.

## 10. Hiệu năng: lưu body trong RAM, tệp hay tái tạo khi cần?

Khả năng replay có giá phải trả. Lựa chọn phụ thuộc dung lượng, nguồn dữ liệu và giới hạn vận hành:

| Giải pháp | Điểm mạnh | Rủi ro |
| --- | --- | --- |
| Giữ `byte[]` trong RAM | Dễ bảo toàn bytes, nhanh khi thử lại | Payload lớn tạo áp lực heap và GC |
| Tệp snapshot trên đĩa | Dữ liệu lớn, có thể mở stream mới | I/O, quyền truy cập, dung lượng đĩa, tệp bị thay đổi hoặc chưa xóa |
| Nguồn tính toán lại | Ít lưu trữ nếu hàm tạo deterministic | CPU tăng; kết quả có thể đổi nếu dùng thời gian/trạng thái động |
| Streaming một lần | RAM thấp, latency tốt cho nguồn live | Không replay nếu mất kết nối; không thích hợp cho retry tự động |

Tệp spool/snapshot cần quản lý vòng đời: tạo file an toàn, hạn chế quyền đọc, mã hóa khi phù hợp, giới hạn dung lượng, dọn dẹp khi xong hoặc bị hủy và tránh lưu credential trong tệp tạm. Không giữ payload nhạy cảm vô hạn chỉ để có thể retry.

Với body không biết trước độ dài, transport có thể dùng chunked transfer trong HTTP/1.1 hoặc cơ chế framing của HTTP/2. Một số endpoint yêu cầu `Content-Length` hoặc hash trước khi gửi; phải đọc hợp đồng. **Chunked streaming không tự quyết định replayability**, và việc biết `Content-Length` cũng không chứng minh nội dung có thể đọc lần nữa.

## 11. Kiểm thử tình huống “đã xử lý nhưng mất phản hồi”

Để kiểm chứng tính tin cậy, test phải chạy qua **HTTP client và adapter thật** tới HTTP stub kiểm soát được cách đọc body, response và lỗi mạng. Chỉ mock method Java không phát hiện được body chỉ đọc một lần hoặc request thực bị nhân đôi.

| Ca kiểm thử | Kỳ vọng cần quan sát |
| --- | --- |
| GET lỗi kết nối tạm thời, lần sau `200` | Retry giới hạn, đúng method/URI/header, có metric lần thử |
| PUT với `byte[]`, lỗi sau khi gửi body | Nếu chính sách cho retry, body ở các lần thử giống nhau |
| PUT với tệp snapshot | Luồng mới đọc từ byte đầu, content hash không đổi |
| PUT với một `InputStream` dùng một lần | Không âm thầm gửi payload rỗng/thiếu; phát hiện không replayable |
| POST thanh toán, response mất sau commit | Nếu server không hỗ trợ dedup thì không tự gửi lại; báo trạng thái chưa rõ/đối soát |
| POST + idempotency key hợp lệ | Retry dùng cùng key/payload và phía server chỉ có một tác dụng nghiệp vụ |
| PATCH thêm phần tử vào mảng | Không thêm trùng do retry thiếu hợp đồng |
| PUT với `If-Match` cũ sau thành công lần đầu | Xử lý `412` và tra cứu trạng thái; không tự bỏ điều kiện |
| Redirect `307`/`308` | Chỉ follow khi cấu hình cho phép và body đọc lại được; kiểm soát credential giữa origin |
| `401`/`407` cần xác thực bổ sung | Nguồn body có thể tạo lại; không lặp vô hạn và không làm rò bí mật |
| `429` với `Retry-After` | Tôn trọng giới hạn tốc độ và deadline, không retry tác vụ gây side effect khi thiếu an toàn |
| Cạn pool, client cancellation, upload bị ngắt | Stream/buffer được giải phóng, không kẹt kết nối, có quan sát lỗi |

### Ví dụ thiết kế stub

Đối với `POST /payments`, lập trình một stub thực hiện:

1. Nhận và ghi nhận **đúng request body cùng idempotency key**.
2. Mô phỏng nghiệp vụ server đã ghi giao dịch.
3. Ngắt kết nối **trước khi trả response** để client thấy lỗi mạng.
4. Theo dõi xem adapter có thử lại request hay không, key và bytes có được giữ nguyên không.
5. Nếu hệ thống có chống trùng, kiểm tra **chỉ một giao dịch** được tạo dù stub nhận nhiều request. Nếu không có chống trùng, kiểm tra adapter **không tự động gửi lại** và kích hoạt luồng tra cứu/đối soát.

Tiếp theo lặp lại thử nghiệm với stream chỉ dùng một lần và stream có supplier mở lại. Test phải chứng minh được **cả điều kiện nghiệp vụ lẫn khả năng phát lại body**, không chỉ chứng minh rằng code đã gọi hàm `retry`.

### Ví dụ assertion để kiểm tra body không đổi

```java
// Mã minh họa ý tưởng assertion trong HTTP stub test.
// capturedRequests là danh sách request mà server stub thật nhận.
assertEquals(2, capturedRequests.size());
assertArrayEquals(
    capturedRequests.get(0).body(),
    capturedRequests.get(1).body()
);
assertEquals(
    capturedRequests.get(0).header("Idempotency-Key"),
    capturedRequests.get(1).header("Idempotency-Key")
);
```

Đây **không phải chỉ tiêu phải đạt cho mọi endpoint**. Với POST không được phép retry, kỳ vọng đúng có thể là **chỉ một request**. Với PUT conditional đã thành công ở lần đầu nhưng response mất, lần thử sau có thể nhận `412`; test phải chấp nhận kết quả theo hợp đồng sau khi đối soát.

## 12. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “Có `byte[]` nên POST retry an toàn” | Tạo nhiều thanh toán/đơn hàng | Xác minh idempotency contract hoặc đối soát |
| “PUT idempotent nên stream nào cũng retry được” | Đọc stream đã hết, gửi sai body | Dùng nguồn có thể mở lại hoặc snapshot |
| Gắn retry vào toàn bộ `WebClient` pipeline | Replay cả tác vụ có side effect | Lọc theo method, hợp đồng, lỗi và budget |
| Dùng `() -> sameInputStream` | Supplier trả stream cũ đã tiêu thụ | Factory phải tạo stream mới từ đầu |
| Tệp nguồn thay đổi giữa các lần gửi | Cùng request key nhưng body khác | Freeze snapshot, hash/đối chiếu dữ liệu |
| Tạo idempotency key mới mỗi lần thử | Server không nhận biết giao dịch trùng | Giữ key cho cùng ý định qua retry |
| Xem `412` sau retry là thất bại chắc chắn | Bỏ sót lần ghi đầu đã thành công | Kiểm tra trạng thái cuối theo API |
| Không tính retry của SDK/gateway | Số request vượt dự toán | Đo request thật và giới hạn tổng số lần thử |
| Log toàn bộ request để debug retry | Rò token hoặc dữ liệu khách hàng | Log metadata, hash khi phù hợp, trace ID |

## 13. Bài tập tự kiểm tra

1. **GET có phải lúc nào cũng “không có tác dụng phụ” không?** Không. Server có thể ghi log/metric; safe nghĩa là client không **yêu cầu** tác dụng nghiệp vụ làm thay đổi trạng thái.
2. **DELETE lần đầu trả `204`, lần sau `404` có vi phạm idempotent không?** Không nhất thiết. Trạng thái cuối vẫn có thể là tài nguyên đã bị xóa, dù status khác.
3. **PUT body lấy từ stream socket chỉ nhận được một lần có thể retry ngay vì idempotent không?** Không. Phải tái tạo được nguồn body và đáp ứng điều kiện retry; ngữ nghĩa idempotent không giúp rewind stream.
4. **POST có body JSON bất biến và được lưu trong `byte[]` thì có retry an toàn không?** Chưa đủ; cần hợp đồng chống trùng hoặc cơ chế đối soát.
5. **`Flux.defer(...)` có đảm bảo một luồng live phát ra bytes giống nhau ở mọi subscribe không?** Không. Nó chỉ trì hoãn việc tạo publisher; nguồn dữ liệu phải deterministic hoặc có snapshot.
6. **Tại sao PUT với `If-Match` có thể nhận `412` ở lần retry dù lần đầu đã thành công?** ETag đã thay đổi sau lần ghi đầu; precondition cũ không còn đạt.
7. **Body có thể gửi lại nhưng request timeout, phải kiểm tra thêm gì?** Tính an toàn nghiệp vụ, server đã xử lý hay chưa, lỗi có thể retry, retry budget/deadline, credential/chữ ký và status cuối.

## 14. Checklist khi xây cơ chế retry HTTP

- [ ] Phân biệt **safe**, **idempotent**, **replayable body** cho từng endpoint; không suy ra thuộc tính từ tên hàm.
- [ ] Đọc API contract để biết POST/PATCH có idempotency key hoặc quy tắc chống trùng không.
- [ ] Với body lớn, dùng nguồn đọc lại được hoặc snapshot bất biến; không trả lại cùng `InputStream` đã dùng.
- [ ] Khi dùng Spring reactive, biết publisher là cold/hot và mỗi subscription có tạo lại **cùng payload** không.
- [ ] Không retry mù quáng sau timeout khi không biết server đã nhận/xử lý request chưa.
- [ ] Kiểm tra `If-Match`, ETag, chữ ký, thời hạn token và điều kiện redirect trước khi gửi lại.
- [ ] Dùng số lần thử hữu hạn, backoff + jitter, `Retry-After` khi phù hợp và deadline đầu-cuối.
- [ ] Tính cả retry của SDK, HTTP transport, gateway và ứng dụng; quan sát tổng số request thật.
- [ ] Test body bytes, key, kết quả nghiệp vụ và response/lỗi của mạng, kể cả mất phản hồi sau commit.
- [ ] Không giữ/log payload hoặc credential nhạy cảm quá mức cần thiết khi thiết kế replay.

**Ghi nhớ:** **Safe** mô tả ý định đọc; **idempotent** mô tả tác dụng của các lần gọi lặp; **replayable body** mô tả khả năng client phát lại dữ liệu request. Chỉ khi cả **ngữ nghĩa nghiệp vụ**, **nguồn body**, **loại lỗi** và **ngân sách retry** phù hợp mới nên gửi lại một request HTTP.
