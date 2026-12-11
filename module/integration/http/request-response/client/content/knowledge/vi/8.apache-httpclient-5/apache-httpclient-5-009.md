# Kiểm soát retry tự động và điều kiện phát lại entity

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client tin cậy cần tạo đúng URI, method, header, body, xác thực và phản hồi; đồng thời xử lý timeout, lỗi mạng và quản lý kết nối có giới hạn. **Apache HttpClient 5** hỗ trợ cơ chế retry ở tầng HTTP client, nhưng việc *có thể gửi lại* và việc *nên gửi lại* là hai quyết định khác nhau.

Bài này thuộc chương **Apache HttpClient 5** và tập trung vào **kiểm soát retry tự động và điều kiện phát lại entity**. Ta sẽ phân biệt `HttpRequestRetryStrategy` với `HttpEntity.isRepeatable()`, thực hành `disableAutomaticRetries()`, cấu hình chiến lược retry, thiết kế retry có ngân sách và kiểm thử lỗi mạng bằng server thật.

> Một HTTP request có thể phát lại body đầy đủ mà **vẫn không được phép retry** vì tạo tác dụng phụ. Ngược lại, một HTTP method idempotent có thể phù hợp để retry về nghiệp vụ nhưng **không thể phát lại request body** nếu entity chỉ đọc được một lần.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Xác định các tầng có thể thực hiện retry và tránh tình trạng nhiều tầng cùng thử lại một yêu cầu.
2. Phân biệt **lỗi I/O** với **HTTP status** như `429` hoặc `503`.
3. Hiểu cách `CloseableHttpClient` dùng `HttpRequestRetryStrategy` và các lựa chọn `disableAutomaticRetries()`, `setRetryStrategy(...)`.
4. Giải thích `HttpEntity.isRepeatable()`, nhận biết entity từ byte array, chuỗi, file và stream.
5. Đánh giá **idempotency**, **replayability**, tính tạm thời của lỗi và **deadline** trước khi retry.
6. Thiết kế retry có backoff, jitter, giới hạn số lần, thời gian chờ `Retry-After` và bảo vệ thao tác POST.
7. Thử nghiệm server trả lỗi, ngắt kết nối, nhận body một phần hoặc hoàn tất xử lý nhưng mất response.
8. Quan sát số lần gửi request thực tế, lý do dừng retry và khả năng giải phóng tài nguyên.

## 2. Retry tự động nằm ở đâu?

Giả sử một service gọi `GET /orders/42` qua Apache HttpClient 5. Nếu kết nối bị reset hoặc upstream trả lỗi tạm thời, client *có thể* thử lại tùy policy và loại request. Nhưng ứng dụng cũng có thể đã đặt retry ở tầng service hoặc thông qua một thư viện resilience.

~~~mermaid
flowchart TD
    A["Ứng dụng yêu cầu lấy đơn hàng"] --> B["Retry nghiệp vụ?"]
    B --> C["CloseableHttpClient.execute(...)"]
    C --> D["Retry của Apache HTTP client?"]
    D --> E["Connection pool / TCP / TLS"]
    E --> F["Gateway / dịch vụ đối tác"]
    F --> G["Response HTTP hoặc lỗi I/O"]
    G --> D
    D --> H["Handler / kết quả cuối"]
    H --> B
~~~

Giả sử tầng ứng dụng cho tối đa **3 lần gọi** và Apache client âm thầm thử tối đa **2 lần bổ sung** trong mỗi lần gọi. Trong trường hợp xấu, một thao tác nghiệp vụ có thể sinh tới **9 lần gửi ở tầng HTTP** nếu các điều kiện retry được kích hoạt. Con số này chỉ là minh họa (3 × 3), không phải hành vi mặc định của Apache.

Những thứ cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Attempt** | Một lần thử thực hiện yêu cầu trên mạng | Thử gửi GET đến server |
| **Retry** | Một lần thử bổ sung sau attempt trước | Chờ 300 ms rồi thử lại |
| **Redirect** | Yêu cầu mới tới URI theo `Location` | `307` chuyển POST sang URI khác |
| **Replay body** | Cung cấp lại đầy đủ bytes cho một lần phát request | Mở lại file, phát lại JSON |
| **Idempotency** | Gửi cùng thao tác nhiều lần có cùng hiệu ứng mong muốn như một lần | PUT thay thế tài nguyên; POST có khóa chống trùng theo hợp đồng |
| **Deadline** | Ngân sách thời gian cho toàn bộ thao tác | Cả connect, response, retry, backoff không vượt 8 giây |

Đếm **số lần gọi API ở mã Java** chưa đủ để biết số request thật đến upstream. Cần đo ở client transport hoặc test server, vì retry tự động có thể diễn ra bên trong `execute(...)`.

## 3. Apache HttpClient 5 quyết định retry như thế nào?

Ở API classic của Apache HttpClient 5, `CloseableHttpClient` có một chiến lược retry, thường được cấu hình qua builder `HttpClients.custom()`:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

// Tắt retry tự động của Apache để tự điều phối ở tầng ứng dụng.
CloseableHttpClient client = HttpClients.custom()
        .disableAutomaticRetries()
        .build();
~~~

Khi không tự retry, một response `503` được đưa đến response handler để ứng dụng phân loại; lỗi I/O được báo theo API thay vì được tự động thử lại bởi retry executor tương ứng. Tắt retry **không** đồng nghĩa vô hiệu hóa mọi hành vi khác như xử lý authentication, redirect hay việc proxy/intermediary tự thực hiện lại một yêu cầu. Cần xác nhận từng hành vi bằng kiểm thử.

Nếu muốn dùng chiến lược có sẵn:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.DefaultHttpRequestRetryStrategy;
import org.apache.hc.core5.util.TimeValue;

CloseableHttpClient client = HttpClients.custom()
        .setRetryStrategy(
                new DefaultHttpRequestRetryStrategy(
                        2, TimeValue.ofSeconds(1)))
        .build();

// Đóng client khi ứng dụng dừng.
~~~

Trong ví dụ, `2` là số lần **retry bổ sung tối đa** mà chiến lược được cấu hình cho phép theo các điều kiện riêng, không có nghĩa mọi request chắc chắn sẽ được gửi ba lần. `TimeValue.ofSeconds(1)` là khoảng chờ mặc định của chiến lược, không phải deadline tổng. Hành vi cuối cùng còn phụ thuộc lỗi/status, request và khả năng phát lại entity.

### 3.1. HttpRequestRetryStrategy xét những tín hiệu nào?

Một `HttpRequestRetryStrategy` có thể đưa ra quyết định dựa trên:

- **Lỗi I/O/transport:** ví dụ kết nối bị đóng, socket hỏng, timeout hoặc lỗi TLS. Không phải mọi `IOException` đều nên retry; một số lỗi mang tính cấu hình hoặc không thể phục hồi bằng cách gửi lại.
- **HTTP response:** ví dụ một số status báo quá tải/tạm thời như `429 Too Many Requests` hoặc `503 Service Unavailable` theo cấu hình chiến lược.
- **Số lần thực thi:** có giới hạn retry để tránh vòng lặp.
- **Yêu cầu hiện tại:** method, trạng thái entity và các điều kiện hỗ trợ phát lại.
- **Thời gian chờ:** khoảng mặc định hoặc chỉ dẫn từ response, như `Retry-After`, tùy chiến lược/phiên bản.

`DefaultHttpRequestRetryStrategy` có các quy tắc riêng cho exception, status và khoảng đợi. **Không suy diễn** rằng mọi lỗi I/O đều retry, mọi 5xx đều retry, POST luôn retry hoặc chỉ GET mới retry. Cần kiểm tra behavior của **phiên bản HttpClient 5 đang sử dụng** và viết test cho những request của ứng dụng.

### 3.2. Hai đường dẫn quyết định khác nhau

~~~mermaid
flowchart TD
    A["Gửi HTTP request"] --> B{"Nhận kết quả gì?"}
    B -- "Lỗi I/O" --> C["Đánh giá lỗi có thể phục hồi?"]
    B -- "HTTP response" --> D["Xem status, Retry-After, policy"]
    C --> E{"Request an toàn và có thể phát lại?"}
    D --> E
    E -- "Không" --> F["Trả lỗi/response, không retry"]
    E -- "Có" --> G{"Còn attempt và deadline?"}
    G -- "Không" --> F
    G -- "Có" --> H["Backoff + jitter phù hợp"]
    H --> A
~~~

Sơ đồ là **quy tắc thiết kế của ứng dụng**, không khẳng định đây là từng nhánh trong source code của `DefaultHttpRequestRetryStrategy`. Quyết định retry ở tầng nghiệp vụ nên kiểm tra đầy đủ hơn những gì một engine có thể suy ra chỉ từ request/status.

## 4. Phân biệt lỗi HTTP với IOException

Một response `503` đã có **HTTP status**, headers và có thể có body. `SocketTimeoutException` xảy ra khi HTTP exchange gặp trục trặc và có thể **không** có response hoàn chỉnh. Chúng khác nhau ở cách quan sát và xử lý.

| Kết quả | Có HTTP response hợp lệ? | Cách đánh giá retry |
| --- | --- | --- |
| `200 OK` | Có | Thành công theo HTTP; kiểm tra nghiệp vụ nếu có |
| `400 Bad Request` | Có | Thường sửa input; không retry y nguyên |
| `401/403` | Có | Sửa credential/quyền; không retry mù quáng |
| `404 Not Found` | Có | Có thể là kết quả nghiệp vụ hợp lệ; retry chỉ khi contract cho phép |
| `408 Request Timeout` | Có | Có thể cân nhắc nếu operation an toàn/idempotent và còn deadline |
| `409 Conflict` | Có | Xử lý trạng thái/xung đột theo contract, không retry đại trà |
| `425 Too Early` | Có | Xem ngữ nghĩa request và giao thức, tránh phát lại thao tác không an toàn |
| `429 Too Many Requests` | Có | Tôn trọng `Retry-After`, giới hạn concurrency và retry budget |
| `500` | Có | Không tự động coi mọi lỗi 500 là tạm thời |
| `502/503/504` | Có | Có thể tạm thời; cần idempotency, giới hạn và kiểm thử |
| DNS không phân giải được | Không | Có thể là cấu hình sai hoặc sự cố ngắn hạn; phân loại nguyên nhân |
| TLS certificate invalid | Không | Thường không thể sửa bằng retry y nguyên |
| Connection reset | Có thể chưa có response | Không biết chắc server đã xử lý request hay chưa |
| Timeout sau upload | Có thể chưa có response | **Không** suy ra server chưa nhận body |

**Nguyên tắc quan trọng:** exception không cho biết chính xác **mốc xử lý của server**. Một POST có thể đã được ghi vào database rồi response bị mất. Thử lại cùng POST có thể tạo bản ghi thứ hai.

## 5. Hai điều kiện độc lập: idempotency và entity repeatability

### 5.1. Idempotency là quy tắc nghiệp vụ/giao thức

Một method idempotent có cùng **hiệu ứng mong muốn ở server** khi áp dụng một hay nhiều request tương đương. Theo ngữ nghĩa HTTP, GET/HEAD thuộc nhóm safe; PUT và DELETE là idempotent. Tuy nhiên, server vẫn có thể ghi metric/log theo từng lần nhận, và response có thể khác nhau.

| Method/tác vụ | Đặc tính liên quan | Nên retry? |
| --- | --- | --- |
| `GET /orders/42` | Safe, idempotent theo HTTP | Thường có thể với lỗi tạm thời, có giới hạn |
| `HEAD /orders/42` | Safe, idempotent | Tương tự GET |
| `PUT /orders/42` với representation ổn định | Idempotent theo ngữ nghĩa HTTP | Có thể phù hợp nhưng body phải phát lại được; xem contract |
| `DELETE /orders/42` | Idempotent theo hiệu ứng mong muốn | Có thể phù hợp; status lần sau có thể thành 404 |
| `POST /orders` tạo đơn mới | Không mặc nhiên idempotent | **Không retry tự do** khi kết quả không rõ |
| `POST /payments` có `Idempotency-Key` | Có thể chống trùng nếu **server triển khai đúng contract** | Cân nhắc dựa trên scope, TTL, trạng thái và khả năng phát lại |
| `PATCH` tăng số lượng thêm 1 | Thường không idempotent | Không retry khi chưa có cơ chế chống trùng |
| `PATCH` gán trường thành giá trị cố định | Có thể được thiết kế idempotent | Kiểm tra semantics và contract cụ thể |

Không được đánh đồng tên method với độ an toàn thực tế của một API sai contract. Một GET có side effect sẽ không còn đáp ứng ngữ nghĩa safe thông thường; một POST cũng có thể được thiết kế an toàn với idempotency key, nhưng **chỉ khi server cam kết**.

### 5.2. Entity repeatability là thuộc tính kỹ thuật

Apache HttpClient 5 classic dùng `HttpEntity` làm request body. Phương thức:

~~~java
boolean replayable = entity.isRepeatable();
~~~

cho biết entity **có thể cung cấp body cho nhiều lần ghi** theo hợp đồng implementation hay không. Nó không trả lời câu hỏi server có an toàn khi nhận body nhiều lần không.

| Loại entity | Khả năng phát lại thông thường | Lưu ý quan trọng |
| --- | --- | --- |
| `StringEntity` | Repeatable | Dùng cho text/JSON nhỏ, charset phải đúng |
| `ByteArrayEntity` | Repeatable | Bytes đã sẵn có; cẩn thận thay đổi mảng nguồn nếu code có thể sửa |
| `FileEntity` | Repeatable theo implementation | File phải tồn tại, đọc được và không đổi giữa các lần gửi |
| `InputStreamEntity` | **Thường không repeatable** | InputStream một lần có thể đã bị tiêu thụ |
| Multipart entity | **Phụ thuộc các part** | Có part stream một lần thì toàn entity có thể không repeatable |
| Entity wrapper, compressed/custom | Phụ thuộc thiết kế | Kiểm tra `isRepeatable()` và thực nghiệm body bytes |

Đây là mô tả về các implementation thông dụng. Với entity tùy chỉnh, giá trị `isRepeatable()` phải **phù hợp thực tế**; báo `true` nhưng không tạo được nội dung giống nhau trong lần phát tiếp theo là lỗi contract của entity.

**Không phải mọi entity có content length xác định đều repeatable.** Một stream có thể biết trước số byte nhưng vẫn chỉ đọc được một lần. Ngược lại, entity repeatable có thể chưa biết độ dài cho đến khi sinh dữ liệu, tùy implementation.

### 5.3. Ví dụ kiểm tra các entity

~~~java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.StringEntity;
import org.apache.hc.core5.http.io.entity.ByteArrayEntity;
import org.apache.hc.core5.http.io.entity.InputStreamEntity;

String json = "{\"orderId\":\"A-42\"}";
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

HttpEntity stringBody =
        new StringEntity(json, ContentType.APPLICATION_JSON);

HttpEntity bytesBody =
        new ByteArrayEntity(bytes, ContentType.APPLICATION_JSON);

HttpEntity streamBody = new InputStreamEntity(
        new ByteArrayInputStream(bytes),
        bytes.length,
        ContentType.APPLICATION_JSON);

System.out.println("String: " + stringBody.isRepeatable());
System.out.println("Bytes: " + bytesBody.isRepeatable());
System.out.println("Stream: " + streamBody.isRepeatable());
~~~

`ByteArrayInputStream` ở đây tình cờ có dữ liệu nằm trong bộ nhớ và có khả năng đọc lại nếu **người gọi quản lý riêng**, nhưng khi được bọc trong `InputStreamEntity`, entity thường vẫn là loại **không repeatable**. Không nên tự giả định HttpClient sẽ gọi `reset()` để phát lại.

Với file, cần kiểm tra cả **tính toàn vẹn của nguồn**. Nếu `FileEntity` đọc cùng path trong hai lần thử nhưng file bị thay giữa chừng, entity có thể nói repeatable trong khi **bytes thay đổi**. Với yêu cầu ký số/idempotency, cần cố định hoặc snapshot nội dung trong thời gian thực hiện.

## 6. Vì sao retry còn phụ thuộc việc body đã được gửi đến đâu?

Hãy xét ba tình huống với `POST /payments`:

**Tình huống A: lỗi trước khi ghi body.** Client không mở được TCP connection. Về trực giác, request chưa đi tới server đích. Nhưng cần xem proxy, gateway và điểm phát lỗi thực tế; khi chưa chắc, vẫn tuân thủ policy của thao tác.

**Tình huống B: lỗi giữa lúc upload.** Server có thể nhận 30% hoặc 100% body. Kết quả tùy giao thức ứng dụng: server có thể chờ đủ body, xử lý streaming, lưu phần dữ liệu hoặc hủy request. Phát lại có thể tốn băng thông và gây side effect.

**Tình huống C: server xử lý xong, response bị mất.** Client thấy timeout hoặc connection reset, nhưng giao dịch **có thể đã hoàn tất**. Đây là trường hợp nguy hiểm nhất nếu tự retry POST không có chống trùng.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as Server thanh toán
    C->>S: POST /payments, Idempotency-Key: K
    S->>S: Ghi nhận giao dịch K
    S--xC: Response 201 bị mất
    Note over C: Timeout không chứng minh chưa thanh toán
    C->>S: Retry POST cùng K (chỉ khi contract bảo đảm)
    S-->>C: Trả lại kết quả của K / xử lý chống trùng
~~~

Không một thuộc tính `isRepeatable()` nào giải quyết được sự không chắc chắn về side effect này. **Replayability là điều kiện kỹ thuật cần, nhưng không phải điều kiện nghiệp vụ đủ**.

### 6.1. Idempotency key đúng cách

Nếu đối tác hỗ trợ `Idempotency-Key`:

1. Tạo một khóa **duy nhất cho một thao tác nghiệp vụ**.
2. Dùng **cùng khóa** trong mọi attempt của cùng thao tác.
3. Giữ **cùng payload và ngữ nghĩa** (hoặc tuân thủ quy tắc server khi payload khác).
4. Biết rõ thời hạn, phạm vi key, response khi key đã xử lý và xử lý xung đột.
5. Khi hết khả năng xác định trạng thái, truy vấn kết quả theo transaction ID thay vì phát lại vô hạn.

Không tạo key mới ở mỗi lần retry; làm vậy có thể vô hiệu hóa cơ chế chống trùng. Và cũng không dùng lại cùng key cho **hai** thao tác kinh doanh độc lập.

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: payment-order-A42-req01

{"orderId":"A-42","amount":250000}
~~~

Header này **không tự làm POST idempotent**. Server phải triển khai lưu trạng thái/chống trùng theo hợp đồng.

## 7. Tắt retry tự động khi chính sách nghiệp vụ cần toàn quyền quyết định

Nếu ứng dụng có retry tập trung, chẳng hạn ở service layer hoặc framework resilience, lựa chọn thường dễ kiểm soát là **tắt retry trong Apache**:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient apache = HttpClients.custom()
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

// Quản lý apache như tài nguyên dùng chung; đóng khi ứng dụng shutdown.
~~~

Lợi ích của việc quyết định rõ ràng retry ở tầng nào:

- Một nơi duy nhất biết **số attempt tối đa**, **deadline**, **idempotency key** và **circuit breaker**.
- Có thể phân loại lỗi nghiệp vụ từ response body và HTTP status; transport chỉ nhìn thấy một phần bối cảnh.
- Dễ thống kê số lần đã gửi và đo hiệu quả retry.
- Giảm nguy cơ retry lồng nhau khi Spring RestClient hoặc thư viện resilience cũng đang retry.
- Có thể không retry đối với request có body chỉ sử dụng một lần.

**Đánh đổi:** sau khi tắt automatic retries, ứng dụng phải tự thiết kế các cơ chế cần thiết. Không phải mọi lỗi có tính tạm thời đều được thử lại; điều này có thể chấp nhận và thậm chí cần thiết với API có side effect.

## 8. Cấu hình DefaultHttpRequestRetryStrategy khi muốn retry tại client

Đối với các lời gọi an toàn có khối lượng lớn, có thể chọn strategy của Apache:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.DefaultHttpRequestRetryStrategy;
import org.apache.hc.core5.util.TimeValue;

CloseableHttpClient client = HttpClients.custom()
        .setRetryStrategy(
                new DefaultHttpRequestRetryStrategy(
                        2, TimeValue.ofSeconds(1)))
        .build();
~~~

**Đừng đánh giá chỉ bằng constructor.** Một chiến lược retry gồm **quy tắc chọn lỗi**, **giới hạn số lần** và **khoảng đợi**. Với các phiên bản HttpClient 5, `DefaultHttpRequestRetryStrategy` có thể xử lý một số response như 429/503 và áp dụng `Retry-After` theo quy tắc tương ứng; exception không retry và tính đủ điều kiện của request phải được kiểm chứng trên phiên bản cụ thể.

Các vấn đề cần quyết định trước khi bật:

| Câu hỏi | Hệ quả thiết kế |
| --- | --- |
| Retry response nào? | `429`/`503` khác `400`; `500` không mặc nhiên retry |
| Retry exception nào? | Timeout đọc, lỗi chứng chỉ, refused connection có nguyên nhân khác nhau |
| Số retry hay số attempt? | `2 retries` thường cho phép tối đa 3 attempts nếu mọi điều kiện thỏa |
| Khoảng chờ ra sao? | Tránh retry dồn dập; xem `Retry-After`, exponential backoff và jitter |
| Request nào có body? | Entity phải phát lại đúng bytes nếu attempt mới cần gửi body |
| POST có side effect? | Cần idempotency key hoặc xác minh trạng thái |
| Có lớp retry khác không? | Tránh làm số attempt nhân lên |
| Deadline toàn thao tác? | Không để backoff cộng dồn vượt SLA |
| Có thể quan sát các attempt không? | Cần đo request thật đến upstream, không chỉ số lần gọi Java |

### 8.1. Những gì strategy không thể tự biết

HttpClient không thể tự suy ra `POST /payments` có được thực thi đúng một lần ở đối tác không; cũng không biết tổ chức bạn cho phép latency bao nhiêu cho *toàn bộ nghiệp vụ*. Một retry policy chung ở tầng HTTP không thay thế được policy chuyên biệt của từng endpoint.

Đặc biệt, `isRepeatable()` không thể chứng minh rằng một thao tác **semantically** idempotent. Ngược lại, server có idempotency key cũng không đảm bảo entity stream tự động có thể phát lại.

### 8.2. Không dựa vào “mặc định” như một hợp đồng

Default policy, retryable status/exception và API cấu hình có thể thay đổi theo phiên bản phụ thuộc. Khi hành vi có ảnh hưởng nghiệp vụ, nên dùng `disableAutomaticRetries()` hoặc `setRetryStrategy(...)` tường minh; khóa phiên bản `httpclient5`/`httpcore5` qua BOM và viết tests quan sát **số request thực** trên server.

Tài liệu và code examples của HttpClient 4.x dùng `HttpRequestRetryHandler` hoặc package `org.apache.http.*` là API **khác nhánh**, không copy vào chương trình HttpClient 5 nếu chưa chuyển sang interfaces đúng.

## 9. Xử lý response và kết nối khi retry

Thư viện có thể quyết định thử lại **trước khi** ứng dụng nhận response cuối. Nếu tắt auto retry và điều phối thủ công, bạn phải đọc/đóng response của attempt trước khi chờ và gửi attempt mới.

Với classic API, ưu tiên `HttpClientResponseHandler<T>` để xử lý body và trả connection lại pool đúng vòng đời:

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.HttpClientResponseHandler;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import java.nio.charset.StandardCharsets;

record AttemptResult(int status, String body) {}

HttpClientResponseHandler<AttemptResult> handler = response -> {
    HttpEntity entity = response.getEntity();

    String text = entity == null
            ? ""
            : EntityUtils.toString(entity, StandardCharsets.UTF_8);

    return new AttemptResult(response.getCode(), text);
};

AttemptResult result = client.execute(
        new HttpGet("https://api.partner.example/v1/orders/42"),
        handler);
~~~

Handler này đọc **toàn bộ body thành String**, chỉ phù hợp khi đã giới hạn body và biết đây là text/JSON. Với file hoặc response lớn, cần đọc theo luồng, giới hạn bytes và xử lý trong phạm vi sở hữu response. **Không trả `InputStream` đang mở từ handler** để đọc sau khi `execute` hoàn tất.

Một số handler tiện ích như `BasicHttpClientResponseHandler` ném exception khi status từ 300 trở lên, làm caller khó đọc `Retry-After` và phân loại response nếu chỉ bắt exception. Với retry chủ động, dùng handler tùy chỉnh để lấy **status, headers cần thiết và body giới hạn**, rồi quyết định ngoài handler.

## 10. Một retry loop thủ công có giới hạn cho GET

Ví dụ sau minh họa một **GET idempotent** với Apache automatic retry đã tắt. Để dễ học, chính sách chỉ thử lại các response `429`/`503`, tổng tối đa ba attempt và dùng backoff ngắn. Trong code production cần đọc `Retry-After`, tính deadline và thêm jitter phù hợp.

~~~java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

record FetchResult(int status, String body) {}

public static FetchResult fetchWithRetry(URI uri) throws Exception {
    try (CloseableHttpClient client = HttpClients.custom()
            .disableAutomaticRetries()
            .disableRedirectHandling()
            .build()) {

        final int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            // Tạo request mới cho từng attempt.
            HttpGet request = new HttpGet(uri);
            request.setHeader("Accept", "application/json");

            FetchResult result = client.execute(request, response -> {
                HttpEntity entity = response.getEntity();
                String body = entity == null
                        ? ""
                        : EntityUtils.toString(
                                entity, StandardCharsets.UTF_8);
                return new FetchResult(response.getCode(), body);
            });

            boolean retryableStatus =
                    result.status() == 429 || result.status() == 503;

            if (!retryableStatus || attempt == maxAttempts) {
                return result;
            }

            long backoffMillis = 200L * (1L << (attempt - 1));
            Thread.sleep(backoffMillis);
        }
        throw new IllegalStateException("Không tới được nhánh này");
    }
}
~~~

**Giới hạn của đoạn mã minh họa:**

- Chỉ xử lý **HTTP responses** với status 429/503, chưa retry **IOException**. Exception I/O được đưa lên caller để phân loại theo policy khác.
- `Thread.sleep` chiếm một thread. Với tải lớn/reactive code, cần cơ chế schedule/backoff phù hợp; không chặn event loop.
- Chưa kiểm tra `Retry-After`; trong hệ thống thật cần tôn trọng thời gian server yêu cầu trong giới hạn cho phép.
- Chưa có **deadline tổng**, **jitter** và các chính sách bảo vệ quá tải. Không coi timeout cho mỗi attempt là đủ.
- Mỗi `execute` dùng handler và consume response trước attempt tiếp theo.
- Tạo/đóng client trong method chỉ phù hợp **demo ngắn**; trong service chạy lâu dài phải inject một `CloseableHttpClient` dùng chung.

Nếu muốn retry lỗi I/O, cần chọn đúng nhóm lỗi có thể phục hồi, giữ nguyên ngữ nghĩa request và không vượt deadline. Đừng dùng `catch (Exception e) { retry; }` vì nó sẽ thử lại cả lỗi parse dữ liệu, lỗi xác thực hoặc bugs lập trình.

## 11. Backoff, Retry-After và deadline toàn thao tác

### 11.1. Exponential backoff và jitter

Một chính sách phổ biến là:

\[
\mathrm{backoff}(n) = \min(B_{\max}, B_0 \times 2^{n-1})
\]

Trong đó `n` là số retry bổ sung, `B0` là thời gian chờ ban đầu và `Bmax` là ngưỡng tối đa. Ví dụ với `B0 = 200 ms`, các khoảng cơ bản lần lượt là 200 ms, 400 ms, 800 ms, ... trước khi bị chặn ở `Bmax`.

**Jitter** là độ ngẫu nhiên có giới hạn thêm vào lịch retry để nhiều client không đồng loạt gửi lại sau cùng một sự cố. Ví dụ “full jitter” chọn ngẫu nhiên từ 0 đến giá trị backoff đã tính. Cần giới hạn cả số attempt lẫn tổng thời gian để không biến jitter thành sự trì hoãn không kiểm soát.

### 11.2. Retry-After không phải luôn là số giây

Server có thể trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

hoặc một **HTTP-date**:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
~~~

`Retry-After` là **delta-seconds hoặc HTTP-date**. Cần parse cả hai dạng, tính theo thời gian hiện tại và chú ý lệch đồng hồ. Một giá trị thiếu/hỏng hoặc quá dài phải được xử lý theo policy; không sleep vô hạn hoặc giữ thread/pool đang chiếm connection. Không nên đọc response handler chưa consume body rồi sleep, vì connection bị giữ không cần thiết.

Khi server yêu cầu chờ lâu hơn **deadline** của caller, hãy trả kết quả lỗi/đã quá hạn thay vì chờ rồi gửi lại khi không còn tác dụng.

### 11.3. Deadline phải bao phủ mọi attempt

Giả sử latency budget là 5 giây, trong khi mỗi attempt có `responseTimeout = 4s`, ba attempts và backoff. Nếu không có deadline, thời gian có thể vượt quá 12 giây.

Một flow có kiểm soát cần:

1. Xác định `deadline = now + totalBudget` trước attempt đầu.
2. Trước mỗi attempt, tính **remaining budget**.
3. Không chờ backoff dài hơn thời gian còn lại.
4. Giới hạn connect, pool acquire, response timeout theo remaining budget và khả năng của client.
5. Dừng khi còn quá ít thời gian để attempt mới có ích.
6. Ghi nhận lý do kết thúc: không retryable, hết số lần, hết deadline, bị hủy, hoặc thành công.

Với các thread bị interrupt, đừng nuốt `InterruptedException`; thường cần phục hồi interrupt flag và hủy workflow đúng cách. Timeout chỉ là một trong các điều kiện dừng, không tự quyết định side effect có xảy ra hay chưa.

## 12. Kiểm soát repeatable entity trong một thao tác POST

Xét request tạo đơn hàng:

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpPost;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.entity.ByteArrayEntity;

String payload = "{\"sku\":\"CA-PHE\",\"quantity\":2}";
byte[] bytes = payload.getBytes(StandardCharsets.UTF_8);

HttpPost post = new HttpPost(
        "https://api.partner.example/v1/orders");

post.setEntity(new ByteArrayEntity(
        bytes, ContentType.APPLICATION_JSON));

post.setHeader(
        "Idempotency-Key", "create-order-A42-once");

boolean bodyCanReplay = post.getEntity().isRepeatable();
// bodyCanReplay thường là true.
~~~

Ngay cả khi `bodyCanReplay == true`, ứng dụng **không được** tự suy rằng có thể resend POST: phải biết server có hỗ trợ `Idempotency-Key` đúng semantics không, và response trước đang ở trạng thái nào.

Nếu entity là stream chỉ đọc một lần:

~~~java
import java.io.InputStream;
import org.apache.hc.core5.http.io.entity.InputStreamEntity;

// inputStream đến từ file/socket/caller và không chắc có thể đọc lại.
InputStream stream = obtainUploadStream();

post.setEntity(new InputStreamEntity(
        stream, -1, ContentType.APPLICATION_OCTET_STREAM));

boolean bodyCanReplay = post.getEntity().isRepeatable();
// Với InputStreamEntity thông thường: false.
~~~

Hàm `obtainUploadStream()` là hàm minh họa của ứng dụng. Khi đang dùng stream chỉ đọc một lần, cần quyết định có thể tạo nguồn mới cho attempt khác không. Có thể thay bằng `FileEntity` (nếu file ổn định), một entity tự mở nguồn mới đúng contract hoặc upload theo giao thức resumable. Không nên buffer file nhiều GB vào RAM chỉ để đổi `isRepeatable` thành `true`.

### 12.1. Entity repeatable có cần kiểm tra bytes không?

**Có**, khi request được ký hoặc có idempotency key:

- Byte array nên được tạo một lần, không sửa trong khi gửi.
- File nên được snapshot, khóa/kiểm tra ổn định hoặc tạo checksum trước và sau, tùy yêu cầu.
- Serializer dùng ngày giờ hiện tại, random nonce hoặc field động không được tự tạo payload mới dưới cùng idempotency key.
- Compressed/multipart entity có thể thay bytes giữa các lần phát nếu boundary, timestamp, chunk ordering hoặc nguồn thay đổi; cần tuân thủ contract nếu endpoint yêu cầu byte-for-byte consistency.

`isRepeatable() == true` thể hiện khả năng entity phát lại, **không phải bằng chứng mật mã rằng bytes tuyệt đối giống nhau**. Với API phụ thuộc chữ ký, hash hoặc deduplication theo payload, test SHA-256 ở endpoint đích là phép thử có giá trị.

## 13. Retry và redirect đều có thể cần phát lại body

Ngoài lỗi và status, **redirect `307/308`** yêu cầu client giữ method/body nếu follow. Về kỹ thuật, đó cũng có thể là một lần phải phát lại entity. Redirect `301/302` có thể chuyển POST thành GET theo client policy, còn `303` thường chuyển sang GET để truy xuất kết quả.

Do vậy, nếu `HttpPost` mang entity chỉ đọc một lần và client tự follow 307/308, bạn có thể gặp lỗi khi phát lại body hoặc request đích không nhận được nội dung đúng, tùy implementation.

Khi API có side effect hoặc body nhạy cảm:

- Có thể **tắt redirect tự động** bằng `disableRedirectHandling()`, kiểm tra `Location` và quyết định thủ công.
- Xác minh URI đích có cùng trust boundary không: scheme, host, port, allowlist và credential scope.
- Không tự copy `Authorization`, cookie hay nội dung bí mật sang origin khác.
- Chỉ phát lại body khi nguồn có thể replay và nghiệp vụ cho phép.
- Đếm redirect hop và retry chung trong ngân sách thời gian/số lần gửi thực tế.

Phân biệt **retry một request tại cùng URI** với **redirect tới URI khác** để quan sát đúng nguyên nhân tăng traffic. Một HTTP response cuối 200 không chứng minh các lần gửi trước không gây tác dụng phụ.

## 14. Tích hợp Spring RestClient và tránh retry hai tầng

Apache HttpClient 5 có thể làm transport của `Spring RestClient` thông qua `HttpComponentsClientHttpRequestFactory`. Điều này rất hữu ích khi ứng dụng Spring muốn API fluent nhưng vẫn cần connection pool/transport của Apache.

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CloseableHttpClient apache = HttpClients.custom()
        .disableAutomaticRetries() // Retry do service layer kiểm soát.
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();
~~~

Trong ví dụ:

- `RestClient` chịu trách nhiệm API xây request, message conversion và xử lý status ở tầng Spring.
- `HttpComponentsClientHttpRequestFactory` là cầu nối đến Apache classic client.
- `apache` thực hiện HTTP exchange, quản lý connection và retry tự động nếu được bật.
- Nếu service layer dùng Resilience4j `Retry` hoặc cơ chế khác, **tránh bật đồng thời** Apache retries nếu chưa có giới hạn chung.
- Quản lý vòng đời `apache` và connection manager khi ứng dụng shutdown.

Lưu ý `RestClient.retrieve()` mặc định ánh xạ 4xx/5xx thành exception của Spring. Ứng dụng cần phân loại status từ exception hoặc dùng `exchange(...)`; không giả định trực tiếp nhận `ClassicHttpResponse`/`HttpClientResponseHandler` của Apache qua Spring facade.

**Đặc biệt với WebClient:** Spring `WebClient` có các connector/transport khác nhau; không áp dụng máy móc `HttpClientResponseHandler` classic vào reactive pipeline. Retry ở Reactor cũng có semantics subscription/replay riêng, cần thiết kế theo nguồn body và idempotency tương ứng.

## 15. Kiểm thử retry bằng server thật, không chỉ mock method

Test phải xác định **bao nhiêu request tới server**, **method và body từng attempt**, **thời gian chờ**, cùng **trạng thái sau cùng**. Chỉ mock `HttpClientResponseHandler` hoặc thấy final result 200 không chứng minh Apache đã retry đúng.

### 15.1. Local HTTP server trả 503 lần đầu, 200 lần sau

Ví dụ Java 17+ dùng JDK `HttpServer` và Apache HttpClient 5 classic. Ta chủ động chọn strategy retry, chạy **GET** và đếm số request tại server:

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.DefaultHttpRequestRetryStrategy;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.util.TimeValue;

public class RetryProbe {
    public static void main(String[] args) throws Exception {
        AtomicInteger received = new AtomicInteger();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/orders", exchange -> {
            int count = received.incrementAndGet();
            int status = count == 1 ? 503 : 200;
            byte[] payload = (count == 1 ? "busy" : "ok")
                    .getBytes(StandardCharsets.UTF_8);

            exchange.sendResponseHeaders(status, payload.length);
            try (var output = exchange.getResponseBody()) {
                output.write(payload);
            }
        });

        server.start();
        try (CloseableHttpClient client = HttpClients.custom()
                .setRetryStrategy(
                        new DefaultHttpRequestRetryStrategy(
                                1, TimeValue.ofMilliseconds(50)))
                .build()) {

            String url = "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/orders";

            HttpGet get = new HttpGet(url);

            String result = client.execute(get, response -> {
                if (response.getCode() != 200) {
                    throw new IllegalStateException(
                            "Unexpected status: " + response.getCode());
                }
                return EntityUtils.toString(
                        response.getEntity(), StandardCharsets.UTF_8);
            });

            System.out.println("Response: " + result);
            System.out.println("Server received: " + received.get());

            if (!"ok".equals(result) || received.get() != 2) {
                throw new AssertionError(
                        "Cấu hình retry không đúng kỳ vọng");
            }
        } finally {
            server.stop(0);
        }
    }
}
~~~

Ví dụ kiểm chứng một hành vi điển hình của `DefaultHttpRequestRetryStrategy` với `503` trên một GET; **đừng suy rộng** kết quả sang POST hoặc lỗi I/O bất kỳ. Với Java module system, ví dụ dùng module `jdk.httpserver`. Nếu dự án dùng phiên bản HttpClient khác hoặc cấu hình custom, kết quả phải được xem là một phần của test xác nhận chứ không phải định luật chung.

### 15.2. Các ca thử cần có

| Kịch bản | Cách dựng lỗi | Khẳng định cần kiểm tra |
| --- | --- | --- |
| Retry được cấu hình cho GET/503 | Server trả `503` một lần rồi `200` | Số request đúng giới hạn, kết quả cuối đúng |
| Retry bị tắt | Cùng scenario nhưng `disableAutomaticRetries()` | Server chỉ nhận một request, handler thấy `503` |
| Request trả 400 | Server trả `400` liên tục | Không retry theo policy, tránh tăng traffic vô ích |
| Throttling 429 | `429` cùng `Retry-After` | Respect wait, không vượt deadline/concurrency |
| Connect failure | Port không lắng nghe | Exception được phân loại; không giả định có server-side processing |
| Timeout sau khi gửi POST | Server đọc hết body rồi giữ response | **Không** phát lại ngoài policy; trạng thái nghiệp vụ không chắc chắn |
| Connection reset giữa body | Server ngắt socket khi đang upload | Phân loại lỗi, đo bytes nhận, giới hạn retry |
| Entity repeatable | `ByteArrayEntity`, `StringEntity` | Các attempts nhận body đúng bytes |
| Entity không repeatable | `InputStreamEntity` | Không âm thầm gửi lại body rỗng; kết thúc có kiểm soát |
| File nguồn thay đổi | Cùng `FileEntity`, file sửa giữa attempts | Phát hiện body khác nếu yêu cầu bytes ổn định |
| Retry + redirect | `307` rồi `503` rồi `200` | Đếm mọi HTTP hop/attempt, check method/body/credential |
| Retry lồng nhau | Apache + service retry | Không vượt giới hạn request thực của toàn hệ thống |
| Pool nhỏ | Một connection, nhiều task cùng retry | Không tạo retry storm/pending vô hạn |
| Deadline hết | Backoff hoặc `Retry-After` dài | Dừng thay vì gửi attempt mới sau deadline |

**Quan trọng:** `HttpServer` trong ví dụ giúp tạo response thật và đếm request, nhưng mô phỏng **TCP reset, half-close, TLS handshake và partial body** chính xác có thể cần một server/proxy chuyên dụng như WireMock/MockWebServer hoặc network test harness. Unit test bằng mock không kiểm chứng được tất cả trạng thái socket.

### 15.3. Hai phép thử để phân biệt replay và idempotency

**Bài thử A — replayability:** gửi POST với `ByteArrayEntity` tới test server mà lần đầu trả 307, lần sau trả 200. Xác nhận byte body ở endpoint đích giống byte body ban đầu khi transport follow redirect theo policy. Thử lại với `InputStreamEntity` và quan sát cách client xử lý khi không thể phát lại. Điều này kiểm tra **khả năng tái tạo body**, chưa kiểm tra side effect.

**Bài thử B — idempotency:** test server ghi nhận POST thanh toán có `Idempotency-Key`, lần đầu thực hiện nghiệp vụ nhưng cố tình ngắt response; lần sau cùng key phải trả kết quả đã ghi nhận, **không tạo thanh toán mới**. Lặp lại với key khác để thấy rủi ro tạo trùng. Điều này kiểm tra **semantics ở server**, vượt ra ngoài thuộc tính `isRepeatable()` của client.

## 16. Quan sát và vận hành

Một retry policy hữu ích phải có khả năng giải thích vì sao request được gửi lại hoặc vì sao dừng. Những chỉ số nên quan sát:

| Chỉ số / thông tin | Ý nghĩa |
| --- | --- |
| Attempt count theo downstream/route template | Có bao nhiêu HTTP attempt thực sự phát sinh |
| Retry count và lý do | Retry vì I/O, 429, 503 hoặc lý do khác |
| Final status / exception class | Trạng thái cuối cùng được trả về cho ứng dụng |
| Số hop redirect | Phân biệt retry và chuyển hướng |
| Backoff và `Retry-After` áp dụng | Có tạo thêm tải quá nhanh hay không |
| Deadline remaining tại attempt | Có retry sau khi budget hết không |
| Pool leased/available/pending | Retry có khiến connection pool bão hòa không |
| Body size và replayability | Upload lớn, nguồn one-shot hay có thể phát lại |
| Idempotency-key reuse (dạng an toàn) | Có giữ cùng khóa trong một thao tác không |
| Trace/correlation ID | Nối các attempt với một thao tác nghiệp vụ |

Không log nguyên `Authorization`, `Cookie`, payload thanh toán, token trong URL hoặc idempotency key nhạy cảm. Với metrics, ưu tiên route template và error code đã chuẩn hóa; không dùng nguyên URL hoặc mỗi giá trị user ID làm nhãn gây cardinality lớn.

Một retry storm có thể xuất hiện khi rất nhiều clients đồng loạt nhận `503` rồi retry cố định mỗi một giây. Jitter, giới hạn in-flight, backpressure, circuit breaker và load shedding phải được xem xét cùng retry policy. **Retry là chi phí bổ sung cho downstream**: một lỗi đang diễn ra có thể nặng hơn nếu mọi client tiếp tục gửi lại.

## 17. Sai lầm phổ biến

**“Entity isRepeatable() là true nên POST an toàn để retry.”** Sai. `isRepeatable()` chỉ nói về khả năng phát lại body; server có thể đã thực hiện side effect và response bị mất.

**“POST không bao giờ được retry.”** Quá tuyệt đối. Một POST có idempotency key được server bảo đảm hoặc có contract đặc biệt có thể phù hợp để thử lại có kiểm soát.

**“Mọi IOException đều là lỗi tạm thời.”** Sai. Sai chứng chỉ TLS hoặc host/configuration không tồn tại có thể không phục hồi nếu thử lại y nguyên.

**“429/503 là IOException.”** Không. Đây là HTTP response status; handler hoặc retry strategy có thể phân loại và tạo exception riêng sau đó.

**“Có contentLength thì entity phát lại được.”** Không. Stream một lần có thể biết độ dài nhưng vẫn không repeatable.

**“FileEntity repeatable luôn phát ra bytes giống nhau.”** Chưa chắc nếu file bị chỉnh sửa giữa attempts. Tính repeatable không thay thế checksum/snapshot.

**“Mỗi lần gọi Java execute là một request trên mạng.”** Không nhất thiết. Redirect, retry tự động và một số cơ chế xác thực có thể phát sinh thêm HTTP exchange.

**“Chỉ cần đặt response timeout là toàn thao tác không vượt SLA.”** Sai. Backoff, pool wait, redirect, connection setup và các retries có thể cộng dồn; cần deadline tổng.

**“BasicHttpClientResponseHandler đủ để điều phối mọi retry.”** Không hẳn: nó có chính sách ném exception cho các status không thành công, không giúp caller chủ động đọc `Retry-After` và phân loại lỗi theo contract nếu không xử lý bổ sung.

**“Bật Apache retry và cả Spring/Resilience retry để an toàn hơn.”** Có thể tạo số attempt nhân lên và gây tải lớn. Phải xác định tầng sở hữu retry và budget chung.

## 18. Bài thực hành tổng hợp

Bạn đang xây HTTP client lấy đơn hàng, tạo đơn hàng và upload chứng từ qua Apache HttpClient 5. Hãy thực hiện:

1. Tạo một `CloseableHttpClient` dùng chung với pool và timeout được cấu hình tường minh; tạo hai biến thể để so sánh: **không auto retry** và **retry strategy giới hạn**.
2. Gửi `GET /orders/{id}` vào server giả lập `503, 503, 200`; đo request count, latency và thử các giá trị maxRetries khác nhau.
3. Thử `429` với `Retry-After: 2` và một HTTP-date; xác minh client/strategy thực sự áp dụng lịch chờ nào.
4. Gửi `POST /orders` bằng `ByteArrayEntity`; kiểm tra `isRepeatable()`, hash body từng attempt và cách giữ idempotency key.
5. Thử `InputStreamEntity` dùng nguồn stream một lần, rồi đổi sang nguồn repeatable phù hợp; không buffer tệp rất lớn vào RAM.
6. Mô phỏng server đọc hết body nhưng cắt response; giải thích vì sao lỗi network không chứng minh yêu cầu chưa được thực hiện.
7. Bật đồng thời một retry ở service layer để thấy nguy cơ retry lồng nhau; sau đó chọn một tầng điều phối và thêm deadline tổng, backoff có jitter.
8. Đưa Apache client vào Spring RestClient qua `HttpComponentsClientHttpRequestFactory`, kiểm tra status mapping và số request thực tế trên server.

**Câu hỏi tự kiểm tra**

**1.** `disableAutomaticRetries()` có nghĩa Apache không thể nhận HTTP 503 không?  
**Đáp án:** Không. Client vẫn nhận response 503; chỉ tắt phần retry tự động tương ứng để handler hoặc ứng dụng quyết định.

**2.** `ByteArrayEntity.isRepeatable() == true` có bảo đảm an toàn retry POST tạo thanh toán không?  
**Đáp án:** Không. Body phát lại được nhưng server có thể đã thanh toán; cần idempotency hoặc xác minh trạng thái.

**3.** Có thể dùng lại một `InputStreamEntity` đã đọc hết trong attempt trước không?  
**Đáp án:** Thường không. Một input stream một lần không tự rewind; phải dùng nguồn có thể mở lại hoặc cơ chế upload phù hợp.

**4.** `DefaultHttpRequestRetryStrategy(2, interval)` có nghĩa mọi request luôn được thực hiện ba lần không?  
**Đáp án:** Không. Hai lần bổ sung là giới hạn trong những trường hợp được strategy cho phép; kết quả phụ thuộc exception/status, request và replayability.

**5.** Vì sao retry ở cả Apache và service layer cần được kiểm soát?  
**Đáp án:** Các retry có thể nhân số HTTP attempts, vượt deadline, làm bão hòa pool và tạo tác dụng phụ ngoài ý muốn.

**6.** Nếu server trả `Retry-After: 10` nhưng caller chỉ còn hai giây đến deadline, client nên làm gì?  
**Đáp án:** Không chờ 10 giây rồi gửi attempt sau deadline. Dừng theo budget, trả kết quả hoặc lỗi có cấu trúc cho caller.

> **Ghi nhớ:** Quyết định retry đúng cần kết hợp **lỗi tạm thời**, **ngữ nghĩa/idempotency**, **entity repeatability**, **giới hạn attempt** và **deadline tổng**. Apache HttpClient 5 cung cấp công cụ thực hiện retry; ứng dụng phải bảo đảm mỗi lần gửi lại hợp lý, phát đúng body và không gây tác dụng phụ trùng.
