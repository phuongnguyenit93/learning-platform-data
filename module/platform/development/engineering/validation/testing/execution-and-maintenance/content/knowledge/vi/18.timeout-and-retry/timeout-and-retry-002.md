# Phân biệt thời gian chờ kết nối, phản hồi và chờ điều kiện

Một test gọi API có thể thất bại vì không kết nối được tới server, kết nối được nhưng server phản hồi quá chậm, hoặc request đã hoàn tất nhưng trạng thái nghiệp vụ mà test cần vẫn chưa xuất hiện. Ba tình huống này cần ba cách đặt timeout và xử lý khác nhau.

**Connection timeout** giới hạn thời gian thiết lập kết nối. **Response/read timeout** giới hạn thời gian chờ phản hồi hoặc chờ dữ liệu theo semantics của HTTP client. **Condition wait** giới hạn tổng thời gian chờ một điều kiện nghiệp vụ đạt trạng thái mong đợi, thường bằng cách polling hoặc nhận event. Nhầm lẫn các loại timeout khiến test khó chẩn đoán, retry sai chỗ và có thể treo CI.

## 1. Ba loại thời gian chờ giải quyết ba vấn đề khác nhau

| Loại chờ | Câu hỏi cần trả lời | Ví dụ lỗi | Cách kiểm tra phù hợp |
|---|---|---|---|
| Connection timeout | Client có thiết lập được kết nối tới endpoint trong thời gian cho phép không? | TCP connect bị timeout, route không tới được host hoặc server không nhận kết nối. `Connection refused` thường là lỗi tức thời, không nhất thiết là timeout. | Giới hạn thời gian connect; ghi lại host/port và lỗi kết nối. |
| Response/read timeout | Sau khi gửi request, client có nhận được response hoặc dữ liệu tiếp theo trong thời gian cho phép không? | Server xử lý lâu, upstream treo hoặc response stream ngừng gửi dữ liệu. | Giới hạn thời gian chờ response/read theo client; ghi status, latency và phase. |
| Condition wait | Trạng thái nghiệp vụ mà test đang chờ có xuất hiện trước deadline tổng không? | Job vẫn `PROCESSING`, event chưa được consumer xử lý hoặc read model chưa đồng bộ. | Poll điều kiện hoặc chờ notification với deadline tổng. |

Một HTTP request có thể thành công ở hai loại chờ đầu nhưng vẫn chưa đạt điều kiện thứ ba. Ví dụ `POST /exports` trả `202 Accepted` rất nhanh, nhưng job export cần thêm 12 giây để hoàn thành. Ngược lại, nếu status endpoint không kết nối được, condition wait không nên tiếp tục polling mù quáng cho tới khi hết deadline mà không ghi nhận lỗi kết nối.

```text
Test bắt đầu
    |
    v
Thiết lập kết nối ----------------------> Connection timeout
    |
    | Kết nối thành công
    v
Gửi request và nhận response ----------> Response/read timeout
    |
    | HTTP response đã nhận
    v
Đọc trạng thái / chờ event --------------> Condition-wait deadline
    |
    +--> Điều kiện đạt: PASS
    +--> Terminal failure: FAIL ngay
    +--> Hết deadline: TIMEOUT có diagnostics
```

## 2. Connection timeout

Connection timeout giới hạn thời gian client chờ để thiết lập kết nối tới server. Với HTTP qua TCP, phần này thường bao gồm thao tác mở socket TCP; chi tiết DNS, proxy và TLS handshake phụ thuộc HTTP client và cách cấu hình.

Các tình huống thường gặp:

- Host hoặc port không thể truy cập từ runner.
- Firewall, network policy hoặc route chặn kết nối.
- Server không lắng nghe tại port đã cấu hình.
- Server quá tải và không nhận kết nối mới.
- Connection pool không cấp được connection nếu pool acquisition timeout được cấu hình riêng.

### 2.1. Connection timeout không phải thời gian server xử lý

Nếu TCP connection đã được thiết lập, sau đó server xử lý request mất 10 giây, connection timeout không nhất thiết giới hạn 10 giây đó. Cần response/read timeout hoặc overall call timeout để kiểm soát giai đoạn sau.

### 2.2. DNS, proxy và TLS có thể có timeout riêng

Không phải mọi thư viện đều tính DNS lookup, proxy negotiation và TLS handshake vào cùng một connection timeout. Một số client dùng resolver riêng; một số có timeout cho pool lease hoặc handshake; một số chỉ cung cấp timeout ở mức request tổng.

Khi điều tra timeout, ghi rõ client và version, protocol (HTTP/1.1 hoặc HTTP/2), proxy có sử dụng không, endpoint đã resolve tới đâu và connection có được tái sử dụng từ pool không. Không kết luận “connect timeout” đồng nghĩa chắc chắn TCP handshake đã bắt đầu.

### 2.3. Connection pool acquisition là một bước khác

Client có thể cần mượn connection từ pool trước khi gửi request. Nếu pool đã hết connection, request phải chờ một connection được trả lại. Đây là pool-acquisition/connection-request timeout, không phải TCP connect timeout.

Khi test chạy song song, pool cạn có thể làm request timeout dù server vẫn khỏe. Cần phân biệt:

- Chờ connection có sẵn trong pool.
- Mở một TCP connection mới.
- Chờ response từ server sau khi request được gửi.

### 2.4. Ví dụ với Java HttpClient

JDK `HttpClient` cho phép cấu hình connection timeout ở client:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();
```

Nếu không thiết lập `connectTimeout`, JDK HttpClient có thể chờ kết nối theo mặc định của implementation/OS. Trong test, nên đặt giá trị tường minh để giới hạn thời gian thất bại khi endpoint không truy cập được.

Lưu ý: `connectTimeout` chỉ áp dụng khi cần thiết lập kết nối mới. Nếu client tái sử dụng connection đã có, bước connect mới có thể không xảy ra. Muốn kiểm tra connect timeout, cần fixture/network setup bảo đảm test thực sự tạo kết nối mới.

## 3. Response timeout và read timeout

Sau khi kết nối và gửi request, client chờ server phản hồi. Một số thư viện gọi giới hạn này là response timeout; một số gọi là read timeout; một số cung cấp cả hai hoặc chỉ có request/call timeout tổng.

Hai semantics phổ biến:

- **Response timeout:** giới hạn thời gian chờ response bắt đầu hoặc response headers theo định nghĩa của thư viện.
- **Read timeout:** giới hạn thời gian một thao tác đọc hoặc khoảng thời gian client không nhận được dữ liệu mới. Với streaming, response có thể kéo dài lâu hơn read timeout tổng nếu dữ liệu vẫn đến đều.

Tên gọi giữa các HTTP client không hoàn toàn thống nhất. Luôn đọc tài liệu đúng thư viện/version và kiểm tra timeout có bao phủ việc đọc hết response body hay chỉ tới khi nhận headers.

### 3.1. Ví dụ response chậm

Một API nhận request ngay nhưng xử lý trong database hoặc chờ service khác trước khi gửi response. TCP connection đã thành công, do đó connection timeout không còn là giới hạn phù hợp. Client cần response timeout hoặc overall request timeout.

### 3.2. Ví dụ response stream bị ngắt quãng

Một endpoint trả file lớn hoặc event stream có thể gửi headers sớm rồi gửi body theo từng chunk. Read timeout thường quan tâm khoảng thời gian chờ một lần đọc hoặc khoảng im lặng giữa các chunk, tùy thư viện. Nếu server gửi một chunk mỗi vài giây, tổng thời gian tải có thể vượt read timeout theo cách hiểu “thời gian giữa các lần đọc” nhưng không vi phạm inactivity timeout.

Nếu cần giới hạn tổng thời gian tải, đặt overall call/request deadline bên ngoài read timeout.

### 3.3. Request body write timeout

Upload request body cũng có thể bị chậm. Một số client có write timeout riêng để giới hạn thời gian ghi dữ liệu lên socket. Write timeout không thay thế connect/read timeout. Với upload lớn, cần kiểm soát cả thời gian gửi body và thời gian server xử lý.

## 4. Overall request/call timeout

Nhiều thư viện có timeout tổng cho toàn bộ một HTTP call. Timeout này thường bao trùm nhiều giai đoạn: DNS, connect, ghi request, server xử lý và đọc response body; phạm vi chính xác tùy thư viện.

Overall timeout là lớp bảo vệ để một request không kéo dài vô hạn khi các timeout thành phần không đủ hoặc một giai đoạn chưa được giới hạn riêng.

Ví dụ, client có:

- Connection timeout: 2 giây.
- Read timeout: 4 giây.
- Write timeout: 3 giây.
- Call timeout: 8 giây.

Nếu tổng các giai đoạn vượt 8 giây, call timeout có thể kết thúc request trước khi một timeout thành phần riêng lẻ hết hạn. Timeout tổng không nhất thiết bằng tổng các timeout thành phần; chúng có thể chồng lấp và được áp dụng trên cùng một timeline.

### 4.1. Ví dụ với OkHttp

OkHttp 4.x/5.x cung cấp timeout cho connect, read, write và toàn bộ call. Ví dụ dùng các overload nhận `Duration`:

```java
import java.time.Duration;

import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
    .connectTimeout(Duration.ofSeconds(2))
    .readTimeout(Duration.ofSeconds(4))
    .writeTimeout(Duration.ofSeconds(3))
    .callTimeout(Duration.ofSeconds(8))
    .build();
```

Trong OkHttp, `callTimeout` giới hạn toàn bộ call từ khi bắt đầu tới khi hoàn tất, bao gồm DNS, kết nối, ghi request và đọc response body. `readTimeout` áp dụng cho thao tác đọc/độ im lặng khi đọc, không phải tổng thời gian tải file. `connectTimeout` điều khiển thời gian mở kết nối mới; connection đã có trong pool không cần mở lại TCP connection.

Ví dụ gọi request và đóng response body:

```java
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
    .url("https://api.example.test/v1/orders")
    .get()
    .build();

try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IllegalStateException(
            "Unexpected HTTP status: " + response.code()
        );
    }
    String body = response.body().string();
    // Parse và kiểm tra body.
}
```

Đóng `Response` là cần thiết để giải phóng body và cho phép connection được tái sử dụng. Không giữ response mở trong khi test chờ một điều kiện không liên quan.

### 4.2. Ví dụ với JDK HttpClient

JDK HttpClient có `connectTimeout` ở cấp client và `HttpRequest.timeout` ở cấp request:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/orders"))
    .timeout(Duration.ofSeconds(6))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
```

`HttpRequest.timeout` giới hạn thời gian xử lý request theo semantics của JDK HttpClient; với `BodyHandlers.ofString()`, completion bao gồm việc nhận body để tạo String. JDK HttpClient không cung cấp một API `readTimeout` độc lập giống OkHttp. Nếu cần timeout theo từng thao tác đọc stream, cần thiết kế riêng cho `BodySubscriber`/stream hoặc chọn client có read timeout rõ ràng.

### 4.3. Ví dụ Python Requests

Python Requests cho phép truyền một tuple `(connect, read)`:

```python
import requests

response = requests.get(
    "https://api.example.test/v1/orders",
    timeout=(2, 5),
)
response.raise_for_status()
```

Giá trị đầu là connect timeout; giá trị thứ hai là read timeout. Read timeout của Requests là thời gian chờ dữ liệu giữa các lần nhận, không phải deadline tổng tuyệt đối cho toàn bộ download. Nếu cần giới hạn tổng thời gian, phải thêm deadline ở lớp gọi hoặc cơ chế cancellation phù hợp.

## 5. Condition wait: chờ trạng thái nghiệp vụ

Condition wait không phải timeout của một HTTP request. Đây là deadline tổng cho test chờ một điều kiện bên ngoài đạt trạng thái mong muốn. Điều kiện có thể được quan sát bằng polling status API, đọc database, nhận event hoặc chờ webhook.

Ví dụ:

1. Test gửi `POST /exports`.
2. API trả `202 Accepted` và `jobId`.
3. Test poll `GET /exports/{jobId}`.
4. Trạng thái chuyển `QUEUED` → `RUNNING` → `SUCCEEDED`.
5. Test xác minh file export đã tồn tại và tải được.

HTTP request tạo job có thể chỉ mất 200 ms. Mỗi lần poll status có thể mất 100 ms. Nhưng toàn bộ job có thể mất 15 giây. Test cần deadline condition wait, không đặt một response timeout 15 giây cho request tạo job rồi hiểu rằng nó sẽ chờ job hoàn tất.

### 5.1. Một condition wait phải có deadline tổng

Một vòng chờ có thể diễn đạt như sau:

```text
deadline = monotonic_now() + 20 seconds
last_state = unknown

while time_remaining(deadline) > 0:
    request_timeout = min(per_request_limit, time_remaining(deadline))
    response = read_job_status(request_timeout)

    if response.state == SUCCEEDED:
        verify_final_result()
        return PASS

    if response.state in [FAILED, CANCELLED, REJECTED]:
        return FAIL immediately with failure details

    wait(min(poll_interval, time_remaining(deadline)))

return TIMEOUT with last_state and attempt_count
```

Dùng monotonic clock để tính deadline. Mỗi request poll phải có timeout riêng không vượt quá thời gian còn lại. Nếu không, một request cuối có thể treo lâu hơn condition-wait deadline.

### 5.2. Poll interval không phải response timeout

Poll interval là khoảng nghỉ giữa hai lần kiểm tra. Ví dụ poll mỗi 250 ms. Response timeout của từng poll có thể là 2 giây. Condition-wait deadline có thể là 20 giây.

Ba giá trị này có mục đích khác nhau:

- Poll interval kiểm soát tần suất truy vấn.
- Response timeout kiểm soát thời gian chờ một lần truy vấn.
- Condition-wait deadline kiểm soát tổng thời gian chờ trạng thái.

Không đặt poll interval bằng response timeout hoặc dùng sleep cố định một lần thay cho condition wait.

### 5.3. Dừng ngay khi gặp trạng thái terminal

Không coi mọi trạng thái chưa thành công là đang chờ. `FAILED`, `CANCELLED`, `REJECTED` thường là trạng thái kết thúc. Poll tới hết deadline trong khi job đã thất bại chỉ làm mất thông tin nguyên nhân thật.

Phân loại cả HTTP status:

- `401`/`403`: thường dừng ngay vì lỗi xác thực/quyền.
- `400`/`422`: thường dừng ngay vì request sai.
- `429`: xử lý theo `Retry-After` và deadline.
- `502`/`503`/`504`: chỉ retry nếu policy xác định là lỗi tạm thời.
- `404` cho job vừa tạo: chỉ retry ngắn nếu contract cho phép read-after-write delay; nếu không thì coi là lỗi.

## 6. Đặt timeout theo từng lớp

Một test có thể có nhiều timeout lồng nhau. Cần thiết kế sao cho lớp bên ngoài đủ thời gian thu thập evidence và cleanup sau khi lớp bên trong kết thúc.

| Lớp | Ví dụ minh họa | Phạm vi |
|---|---:|---|
| Pool acquisition | 1 giây | Chờ mượn connection từ pool. |
| Connection timeout | 2 giây | Thiết lập kết nối mới. |
| Read/response timeout | 4 giây | Chờ response hoặc dữ liệu theo semantics client. |
| Overall HTTP call timeout | 8 giây | Toàn bộ một HTTP call. |
| Condition-wait deadline | 25 giây | Chờ job/event/trạng thái nghiệp vụ. |
| Test method timeout | 35 giây | Bao gồm setup, action, wait, assertion và cleanup. |
| CI job timeout | Theo pipeline, ví dụ vài phút | Toàn bộ job và thu thập artifact. |

Đây chỉ là số minh họa. Giá trị thật cần dựa vào latency bình thường, SLA/SLO, môi trường CI, kích thước payload và thời gian cleanup. Không để test method timeout ngắn hơn condition wait bên trong.

### 6.1. Timeout tổng không phải tổng số học đơn giản

Nếu connect timeout là 2 giây và read timeout là 4 giây, không có nghĩa mỗi call luôn có timeout 6 giây. Client có thể tái sử dụng connection, retry nội bộ, follow redirect hoặc áp dụng overall call timeout. Các giai đoạn có thể chồng lấp hoặc lặp lại.

Đặt timeout theo semantics thư viện và xác minh bằng test có kiểm soát. Không dựa vào việc cộng các giá trị cấu hình để đoán thời gian thực tế.

### 6.2. Chừa ngân sách cho cleanup

Nếu test method có deadline 35 giây và condition wait được phép dùng 25 giây, phần còn lại dành cho tạo dữ liệu, xác minh kết quả, lưu evidence và cleanup. Nếu condition wait timeout, vẫn cần thời gian lưu last observation và dọn tài nguyên.

## 7. Retry: chỉ thử lại khi có lý do

Timeout và retry liên quan nhưng không giống nhau. Timeout xác định khi nào dừng chờ; retry xác định có thực hiện lại thao tác hay không.

### 7.1. Retry an toàn và không an toàn

| Thao tác | Có thể retry? | Điều kiện |
|---|---|---|
| GET trạng thái job | Thường có | Request không tạo side effect và policy cho phép lỗi transient. |
| GET resource | Thường có | Resource read có semantics ổn định và không có side effect. |
| POST tạo đơn hàng | Không mặc định | Chỉ retry khi có idempotency key/deduplication được contract bảo đảm. |
| PUT cập nhật cùng một representation | Có thể | Endpoint thực sự idempotent và version/precondition được xử lý đúng. |
| DELETE resource | Có thể | API định nghĩa hành vi lặp lại an toàn; kiểm tra `404`/`204` theo contract. |
| Upload file | Tùy API | Có upload session, checksum hoặc idempotency token để tránh tạo bản sao. |

Nếu client timeout sau khi gửi POST, server có thể đã commit dữ liệu nhưng response bị mất. Retry POST có thể tạo bản ghi trùng. Trước khi retry, xác định thao tác đã được server thực hiện hay chưa; dùng idempotency key nếu API hỗ trợ.

### 7.2. Exponential backoff và jitter

Một retry policy thường tăng dần thời gian chờ:

\[
delay_n = \min(base \times 2^n, maxDelay)
\]

Ví dụ: 200 ms, 400 ms, 800 ms, rồi giữ tối đa 2 giây. Jitter thêm biến thiên nhỏ để nhiều client không đồng loạt retry cùng thời điểm.

Trong test suite, lịch retry xác định có thể giúp tái lập tốt hơn; jitter thường chỉ cần khi kiểm tra hành vi dưới tải hoặc khi muốn mô phỏng client production. Dù dùng policy nào, tổng retry phải nằm trong deadline tổng.

### 7.3. Tôn trọng Retry-After

Khi server trả `429` hoặc `503` kèm `Retry-After`, client nên tuân thủ nếu hợp đồng yêu cầu. Giá trị có thể là số giây hoặc HTTP-date. Nếu thời gian được yêu cầu vượt deadline còn lại, dừng và báo timeout thay vì gửi request sớm trái chỉ dẫn server.

### 7.4. Giới hạn retry budget

Retry vô hạn có thể biến một outage thành tải lớn hơn. Đặt số lần thử tối đa hoặc deadline tổng, ghi attempt count và phân biệt lỗi cuối cùng với các lỗi trước đó. Không retry `400`, `401` hoặc lỗi contract như thể chúng là lỗi mạng tạm thời.

## 8. Ví dụ condition wait bằng Awaitility

Awaitility phù hợp để chờ trạng thái bất đồng bộ trong Java test. Ví dụ đơn giản:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

await()
    .pollDelay(Duration.ZERO)
    .pollInterval(Duration.ofMillis(250))
    .atMost(Duration.ofSeconds(20))
    .untilAsserted(() -> {
        JobStatus status = jobClient.getStatus(jobId);
        assertEquals("SUCCEEDED", status.value());
    });
```

Ví dụ giả định `jobId` đã được tạo trước đó và `jobClient.getStatus()` có timeout riêng cho từng HTTP request. Nếu request poll có thể mất 5 giây, condition wait 20 giây không thể bảo đảm deadline nếu HTTP call không bị giới hạn.

Nếu trạng thái `FAILED` cần dừng ngay, viết predicate có phân loại terminal state:

```java
await()
    .pollInterval(Duration.ofMillis(250))
    .atMost(Duration.ofSeconds(20))
    .until(() -> {
        JobStatus status = jobClient.getStatus(jobId);
        if (status.isFailed() || status.isCancelled()) {
            throw new AssertionError(
                "Job reached terminal state: " + status.value()
            );
        }
        return status.isSucceeded();
    });
```

Không cấu hình ignore exception rộng khiến `AssertionError` hoặc lỗi lập trình bị nuốt. Nếu cần retry exception tạm thời, chỉ ignore đúng exception đã xác định và bảo đảm terminal failure thoát ngay.

## 9. Kiểm thử riêng từng loại timeout

Test timeout nên chứng minh đúng phase. Một test chỉ assert “request timeout” mà không xác định connect, response hay condition wait sẽ khó phát hiện regression.

### 9.1. Kiểm thử connection timeout

Các cách tạo tình huống:

- Dùng test network namespace/container với route hoặc firewall rule kiểm soát.
- Dùng địa chỉ/port không có listener để kiểm tra lỗi connection refused nhanh, nhưng lưu ý đây thường là lỗi tức thời chứ không phải timeout.
- Dùng proxy hoặc network fault tool để tạo kết nối bị drop có kiểm soát.

Không dựa vào một IP ngoài internet được cho là “không phản hồi”; routing và firewall khác nhau giữa runner có thể làm test không ổn định. Test phải có timeout ngắn, cleanup network rule và chạy trong môi trường cô lập.

### 9.2. Kiểm thử response timeout

Dùng mock HTTP server hoặc test server có endpoint:

- Trì hoãn gửi response headers.
- Gửi headers rồi trì hoãn body.
- Gửi body theo chunk với khoảng im lặng dài hơn read timeout.
- Gửi response chậm nhưng vẫn có dữ liệu định kỳ để phân biệt inactivity timeout với overall timeout.

Mỗi endpoint nên có tên thể hiện tình huống và delay được cấu hình rõ. Không dùng sleep trong test client để giả định server đã tới đúng phase; server fixture nên ghi nhận request và phát tín hiệu khi bắt đầu xử lý.

### 9.3. Kiểm thử condition-wait timeout

Dùng job giả lập có trạng thái không bao giờ chuyển sang success, hoặc một test fixture giữ trạng thái `PROCESSING` cho tới khi test hết deadline. Xác minh:

- Test dừng trong giới hạn tổng.
- Số lần poll phù hợp với interval.
- Last observed state được ghi nhận.
- Không còn thread/timer/connection đang chạy sau khi test kết thúc.
- Terminal failure dừng sớm hơn timeout.

### 9.4. Không dùng sleep cố định làm bằng chứng

Test server có thể trì hoãn response có chủ đích, nhưng test client không nên `sleep(5)` rồi đoán request đã timeout. Hãy assert exception/status theo timeout thực, dùng server latch hoặc event để đồng bộ phase và đặt upper bound rõ ràng.

## 10. Phân loại lỗi timeout trong báo cáo

Timeout exception khác nhau giữa thư viện. Có thể gặp `ConnectException`, `SocketTimeoutException`, `HttpTimeoutException`, `InterruptedIOException`, `UnknownHostException`, lỗi pool acquisition hoặc exception wrapper của framework.

Không phân loại chỉ bằng tên exception tổng quát. Ghi nhận:

- Phase đang thực hiện: DNS, pool acquisition, connect, TLS, write, wait response, read body hay condition polling.
- Client và version.
- URL host/port đã redact path/query nhạy cảm.
- Timeout cấu hình và thời gian thực tế đã trôi qua.
- HTTP status nếu đã nhận response.
- Attempt number, retry reason và Retry-After.
- Connection mới hay connection tái sử dụng từ pool.
- Job ID/correlation ID và last observed state nếu là condition wait.

### 10.1. Bảng chẩn đoán

| Triệu chứng | Có thể là | Kiểm tra tiếp |
|---|---|---|
| Lỗi xảy ra trước khi server log nhận request | DNS/connect/pool/proxy | Resolver, route, port, pool metrics và proxy. |
| Kết nối thành công nhưng không có response headers | Server xử lý chậm hoặc upstream treo | Server trace, queue depth, response timeout. |
| Headers đã về nhưng body dừng giữa chừng | Read/inactivity timeout hoặc stream bị ngắt | Chunk interval, body size và read timeout semantics. |
| HTTP `202` trả nhanh nhưng job chưa hoàn tất | Condition wait chưa đạt | Job state, worker, event và read model. |
| Nhiều request poll timeout cùng lúc | Status service/dependency đang suy giảm | Service health, pool saturation và rate limit. |
| Chỉ fail khi chạy song song | Pool cạn, worker contention hoặc global deadline quá ngắn | Pool lease timeout, concurrency và CI resource. |
| Timeout xảy ra sau khi POST có thể đã commit | Kết quả command không xác định với client | Idempotency key, tra cứu theo request/business ID trước retry. |

## 11. Những anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Dùng một timeout lớn cho mọi phase | Không biết lỗi ở connect, response hay business wait. | Cấu hình timeout theo phase và deadline tổng. |
| Chỉ đặt connect timeout | Request có thể treo sau khi đã kết nối. | Đặt response/read và overall call timeout. |
| Chỉ đặt read timeout | Kết nối mới hoặc pool acquisition có thể chờ quá lâu. | Đặt connect và pool timeout riêng. |
| Xem poll interval là timeout | Một lần poll có thể treo vô hạn. | Timeout mỗi request và condition deadline. |
| Retry mọi exception | Che lỗi contract/auth và tăng tải. | Retry allowlist cho transient failures. |
| Retry POST sau timeout không có idempotency | Tạo side effect trùng. | Idempotency key hoặc reconciliation trước retry. |
| Tăng timeout sau mỗi lần retry | Tổng thời gian không giới hạn. | Một deadline/retry budget xuyên suốt. |
| Dùng sleep cố định để chờ job | Chậm và flaky. | Poll condition hoặc nhận event. |
| Không đóng response body | Connection pool bị cạn. | Đóng response/stream trong mọi đường kết thúc. |
| Không lưu phase/last state | Timeout khó điều tra. | Ghi diagnostics có cấu trúc và redact dữ liệu. |

## 12. Ví dụ thiết kế timeout cho một luồng API bất đồng bộ

Giả sử test tạo báo cáo, sau đó chờ worker xử lý và tải file kết quả.

### Bước 1: Gửi command

`POST /v1/reports` có connect timeout 2 giây, call timeout 5 giây. Request dùng idempotency key riêng của test run. Test xác minh response `202` và lưu `jobId`.

### Bước 2: Poll trạng thái

Mỗi `GET /v1/reports/{jobId}` có connect timeout 1 giây, read timeout 2 giây và overall call timeout 3 giây. Condition-wait deadline là 30 giây; poll interval bắt đầu 250 ms và tăng tối đa 1 giây.

### Bước 3: Phân loại trạng thái

- `QUEUED`/`RUNNING`: chờ tiếp.
- `SUCCEEDED`: xác minh `fileId` và metadata.
- `FAILED`/`CANCELLED`: dừng ngay, lưu failure reason.
- `429`/`503`: xử lý theo retry policy và deadline.
- `401`/`403`/`422`: dừng ngay.

### Bước 4: Tải file

Download request có timeout riêng phù hợp kích thước file, đồng thời có overall download deadline. Nếu stream lớn, phân biệt inactivity/read timeout và tổng thời gian tải.

### Bước 5: Cleanup

Đóng response body, lưu evidence đã redact, xóa report/file thuộc run ID và kết thúc context. Test method timeout phải lớn hơn tổng ngân sách của command, condition wait, download và cleanup.

## 13. Checklist review timeout và retry

### Connection và response

- [ ] Connection timeout được cấu hình cho kết nối mới.
- [ ] Pool acquisition timeout được phân biệt nếu client dùng connection pool.
- [ ] DNS/proxy/TLS timeout được hiểu theo client/version.
- [ ] Response/read timeout phù hợp với kiểu response và streaming behavior.
- [ ] Write timeout được cân nhắc cho request body lớn.
- [ ] Overall call/request timeout giới hạn toàn bộ một HTTP operation.
- [ ] Response body/stream luôn được đóng hoặc hủy đúng cách.

### Condition wait

- [ ] Có điều kiện thành công rõ ràng và deadline tổng.
- [ ] Poll interval không bị nhầm với request timeout.
- [ ] Mỗi request poll có timeout không vượt thời gian còn lại.
- [ ] Terminal failure dừng ngay; không chờ tới timeout.
- [ ] Last observation, attempts và elapsed time được lưu.
- [ ] Event/poll được lọc theo job ID hoặc correlation ID.

### Retry và CI

- [ ] Chỉ retry lỗi transient đã được xác định.
- [ ] Command có side effect chỉ retry khi idempotency được bảo đảm.
- [ ] Backoff, jitter và Retry-After được áp dụng đúng policy.
- [ ] Retry budget nằm trong deadline tổng.
- [ ] Test method và CI job có ngân sách lớn hơn timeout bên trong.
- [ ] Có test riêng cho connect, response/read và condition-wait timeout.
- [ ] Diagnostics có phase, client version và cấu hình timeout, không chứa secret.

## 14. Duy trì timeout policy trong CI/CD

Timeout nên được quản lý tại cấu hình HTTP client và helper test dùng chung, không rải các con số tùy tiện trong từng test. Đặt giá trị mặc định theo loại dependency, cho phép override có kiểm soát khi test cần kiểm tra tình huống đặc biệt. Ghi lại version HTTP client vì semantics timeout có thể khác giữa thư viện và phiên bản.

Theo dõi latency theo phase: thời gian connect, thời gian nhận headers, thời gian đọc body, thời gian hoàn tất job và số lần poll. Khi CI chậm, các số liệu này giúp phân biệt runner thiếu tài nguyên, connection pool cạn, server xử lý chậm hay condition wait có deadline không phù hợp.

Không chữa flaky test bằng cách tăng mọi timeout hoặc retry cả suite. Xác định phase gây chậm, kiểm tra trạng thái cuối và chọn timeout đúng mục đích. Khi timeout và retry được thiết kế theo từng lớp, test kết thúc có giới hạn, lỗi được phân loại rõ và kết quả vận hành có thể tái lập, phân tích và truy vết.
