# Tôn trọng Retry-After, rate limit và thời hạn còn lại

Một HTTP client có thể đã xử lý timeout, retry và connection pool đúng kỹ thuật nhưng vẫn làm dịch vụ phía sau quá tải. Ví dụ, khi API trả **429 Too Many Requests** với `Retry-After: 30`, một client lập tức gửi lại ba lần vì đặt backoff 200 ms có thể làm quota càng cạn. Ngược lại, nếu lời gọi chỉ còn 4 giây trong ngân sách nghiệp vụ, việc chờ 30 giây rồi thử lại cũng không đáp ứng được yêu cầu của người dùng.

**Retry an toàn không chỉ là chọn số lần thử.** Mỗi lần thử tiếp theo phải thỏa đồng thời ba điều kiện: request có thể gửi lại an toàn, chính sách rate limit và yêu cầu chờ của server được tôn trọng, **và vẫn còn đủ thời gian** để lần thử đó có ích.

Bài thuộc chương **Thử lại an toàn** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, đặt vấn đề trong ngữ cảnh tích hợp HTTP client sử dụng JDK HttpClient, Spring RestClient/WebClient và những transport phổ biến khác. Nội dung kết hợp ngữ nghĩa HTTP, logic phân phối ngân sách timeout, điều tiết tải, cancellation, quan sát và kiểm thử sự cố mạng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **429**, **503**, **Retry-After**, **rate-limit quota**, **backoff**, **retry budget** và **overall deadline**.
2. Đọc `Retry-After` ở hai dạng hợp lệ: **delta-seconds** và **HTTP-date**; xử lý giá trị lỗi, ngày quá hạn và lệch đồng hồ.
3. Không nhầm `Retry-After` với những header giới hạn tốc độ riêng của nhà cung cấp.
4. Tính thời điểm sớm nhất được gửi lại và từ chối retry khi thời hạn còn lại không đủ.
5. Phối hợp exponential backoff, jitter và retry budget mà không vi phạm thời gian server yêu cầu chờ.
6. Áp dụng quy tắc idempotency, request-body repeatability và cancellation trước mọi retry.
7. Thực hiện ví dụ Java 11+ và Reactor WebClient, phân biệt response HTTP với lỗi mạng.
8. Kiểm thử giới hạn tốc độ, header HTTP-date, retry storm, clock skew và deadline bằng môi trường giả lập.

## 2. Bốn câu hỏi trước khi quyết định retry

Hãy đi theo luồng quyết định thay vì chỉ viết `retryWhen(...)` hoặc vòng lặp for:

~~~text
Nhận response HTTP hoặc lỗi transport
                  |
                  v
    [1] Lỗi này có thể thử lại không?
                  |
            Không--+--> Trả lỗi/kết quả cho caller
                  |
                 Có
                  v
    [2] Request có an toàn để phát lại không?
                  |
            Không--+--> Dừng, đối soát trạng thái
                  |
                 Có
                  v
    [3] Server yêu cầu chờ bao lâu?
            Retry-After / quota / backoff
                  |
                  v
    [4] Còn đủ deadline, attempts, retry budget?
                  |
            Không--+--> Dừng hoặc trả deferred result
                  |
                 Có
                  v
       Chờ không chặn event loop
                  |
                  v
       Tạo request/attempt mới
~~~

**Điều quan trọng:** `Retry-After` nói về **thời gian chờ**, không cấp quyền vượt qua tính an toàn của request. Một POST tạo thanh toán không trở nên idempotent chỉ vì server trả 503. Cũng không có bảo đảm server sẽ phục vụ request ngay sau thời gian đó.

## 3. Phân biệt 429, 503 và các status thường gặp

| Tín hiệu | Ý nghĩa chính | Có nên retry? |
| --- | --- | --- |
| **429 Too Many Requests** | Client/nhóm client vượt giới hạn tần suất hoặc quota | Thường cân nhắc chờ theo `Retry-After`/quota, nếu request có thể phát lại và còn deadline |
| **503 Service Unavailable** | Dịch vụ tạm không thể phục vụ; có thể quá tải/bảo trì | Có thể thử lại sau thời gian server yêu cầu, không phải mọi request đều an toàn |
| **502 Bad Gateway** | Gateway nhận response lỗi từ upstream | Có thể cân nhắc cho request idempotent, có giới hạn |
| **504 Gateway Timeout** | Gateway không nhận upstream đúng hạn | Trạng thái xử lý phía server có thể chưa rõ; đặc biệt thận trọng với thao tác ghi |
| **408 Request Timeout** | Server không nhận toàn bộ request trong thời gian cho phép | Xem RFC và khả năng phát lại; không áp dụng máy móc |
| **500 Internal Server Error** | Lỗi nội bộ, chưa rõ tính tạm thời | Không tự động retry tất cả 500 |
| **401/403** | Lỗi xác thực hoặc quyền | Không retry tức thời; cần sửa token/permission hoặc dừng |
| **400/422** | Request/validation không hợp lệ | Thường không retry cùng payload |
| **409/412** | Xung đột/trạng thái hoặc precondition | Theo logic nghiệp vụ, không phải retry transport đơn giản |
| **3xx + Retry-After** | Server yêu cầu đợi tối thiểu trước khi theo redirect | Xử lý ở chính sách redirect; không coi mọi 3xx là lỗi retry |

Theo RFC 6585, **429** cho biết có quá nhiều request trong một khoảng thời gian; server **có thể** gửi `Retry-After` chứ không bắt buộc. RFC 9110 quy định `Retry-After` cho **503** và **3xx**. Header này có thể xuất hiện với status khác tùy API, nhưng client cần chính sách tương ứng chứ không coi nó là lệnh tự động retry mọi response.

**Rate limit** khác **concurrency limit**. Một dịch vụ có thể cho tối đa 100 request/phút *và* chỉ 10 request đồng thời. Dù tuân thủ 100 request/phút, gửi bùng 100 request trong một giây vẫn có thể gây quá tải. Cần kết hợp giới hạn tốc độ, giới hạn số request đang chạy, retry budget và backoff.

## 4. Retry-After theo RFC 9110

Trường `Retry-After` biểu diễn thời gian tối thiểu user agent nên chờ trước khi gửi request tiếp theo trong ngữ cảnh mà server yêu cầu. Cú pháp là:

~~~text
Retry-After = HTTP-date / delay-seconds
delay-seconds = 1*DIGIT
~~~

### Dạng 1: delta-seconds

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{"title":"Quota exhausted","status":429}
~~~

`Retry-After: 30` nghĩa là yêu cầu chờ **30 giây sau khi nhận response**, không phải timestamp Unix hay thời gian tính theo mili giây. Giá trị `0` là hợp lệ, nhưng vẫn nên tuân thủ backoff/jitter và admission control để tránh retry storm. Giá trị âm, số thập phân, đơn vị như `30ms` hoặc chuỗi `30 seconds` **không hợp lệ** theo ngữ pháp này.

### Dạng 2: HTTP-date

~~~http
HTTP/1.1 503 Service Unavailable
Date: Fri, 11 Dec 2026 08:00:00 GMT
Retry-After: Fri, 11 Dec 2026 08:01:30 GMT
~~~

Đây là một **ngày giờ tuyệt đối**, không phải khoảng cách chờ tính từ client. Nếu đồng hồ client khớp với server và response được nhận gần 08:00:00 GMT, client cần đợi khoảng 90 giây.

**Cần chú ý clock skew:** nếu đồng hồ máy client chạy nhanh hoặc chậm so với server, phép lấy `Retry-After date - Instant.now()` có thể ước lượng sai. Header `Date` của response có thể hỗ trợ ước lượng sai lệch; trong mạng thật còn có độ trễ truyền và bộ nhớ đệm. Không giả định đồng hồ hai phía luôn đồng bộ tuyệt đối. Với API quan trọng, ưu tiên **delta-seconds** khi server cung cấp, hoặc chuẩn hóa việc chuyển HTTP-date thành duration tại thời điểm nhận response rồi sử dụng **monotonic clock** để chờ.

### Giá trị nào không nên dùng để tính trực tiếp?

| Header nhận được | Xử lý khuyến nghị |
| --- | --- |
| `Retry-After: 12` | Chờ tối thiểu 12 giây; xét deadline |
| `Retry-After: 0` | Cho phép cân nhắc retry ngay theo server, nhưng vẫn áp jitter/admission |
| HTTP-date tương lai | Tính khoảng chờ và kiểm soát clock skew |
| HTTP-date đã qua | Khoảng chờ tối thiểu 0; vẫn áp local backoff nếu cần |
| Giá trị âm/decimal/chuỗi rác | Xem là không hợp lệ; không tự tính wait=0 để retry ồ ạt |
| Số rất lớn gây overflow | Không ép về số âm/0; tốt nhất không lên lịch retry trong workflow hiện tại |
| Nhiều giá trị mâu thuẫn | Không chọn tùy tiện một giá trị; coi là không đáng tin và theo chính sách fail-closed |

**Nguyên tắc:** `Retry-After` là một **minimum wait** chứ không phải deadline của chính client. Nếu server bảo chờ lâu hơn deadline nghiệp vụ, phải **dừng retry hiện tại**, trả thông tin cho caller hoặc chuyển sang luồng xử lý trì hoãn có cơ chế phù hợp. Tuyệt đối không cắt `Retry-After: 120` thành 5 giây chỉ vì client có `maxBackoff=5s`, rồi gửi lại sau 5 giây.

## 5. Parse Retry-After bằng Java một cách có kiểm soát

Ví dụ Java 11+ dưới đây chuyển giá trị hợp lệ thành `Duration`. Đối với cú pháp HTTP-date, ví dụ hỗ trợ **IMF-fixdate** phổ biến; RFC 9110 còn yêu cầu recipient nhận biết hai kiểu HTTP-date cũ trong một số trường hợp tương thích, nên hệ thống cần hỗ trợ server legacy có thể bổ sung parser riêng theo đúng đặc tả.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    /**
     * Empty nghĩa là header thiếu hoặc không thể phân tích.
     * Caller PHẢI phân biệt hai trường hợp này.
     */
    public static Optional<Duration> parse(
            String rawHeader, Instant receivedAt) {

        if (rawHeader == null || rawHeader.trim().isEmpty()) {
            return Optional.empty();
        }

        String value = rawHeader.trim();
        if (value.matches("[0-9]+")) {
            try {
                return Optional.of(
                        Duration.ofSeconds(Long.parseLong(value)));
            } catch (NumberFormatException tooLarge) {
                // Số vượt long: không thể lên lịch an toàn ở ví dụ này.
                return Optional.empty();
            }
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration delay = Duration.between(receivedAt, retryAt);
            return Optional.of(delay.isNegative()
                    ? Duration.ZERO : delay);
        } catch (DateTimeParseException invalidDate) {
            return Optional.empty();
        }
    }
}
~~~

Ví dụ:

~~~java
Instant receivedAt = Instant.parse("2026-12-11T08:00:00Z");

System.out.println(RetryAfterParser.parse("120", receivedAt));
// Optional[PT2M]

System.out.println(RetryAfterParser.parse(
        "Fri, 11 Dec 2026 08:01:30 GMT", receivedAt));
// Optional[PT1M30S]

System.out.println(RetryAfterParser.parse("-1", receivedAt));
// Optional.empty
~~~

**Cảnh báo:** `Optional.empty` là “thiếu **hoặc** lỗi parse” ở helper đơn giản này. Tầng gọi phải biết header có hiện diện hay không. Chính sách an toàn có thể là: nếu **vắng mặt**, áp dụng local backoff; nếu **có nhưng không parse được**, dừng retry hoặc báo lỗi cấu hình upstream, **không** diễn giải thành chờ 0 giây. Trước khi dùng parser ở production, nên hỗ trợ HTTP-date legacy nếu cần, kiểm thử nhiều header, cực trị numeric và các tình huống timezone/clock skew.

## 6. Rate limit là một ngân sách được chia theo phạm vi

Server thường áp quota không chỉ theo địa chỉ IP. Giới hạn có thể tách theo:

- **API key** hoặc credential của ứng dụng tích hợp.
- **User/tenant** hoặc tài khoản của khách hàng.
- **Endpoint, resource, HTTP method** hoặc nhóm API.
- **Cụm dịch vụ/region** hay tổ hợp nhiều cửa sổ (1 giây, 1 phút, 1 ngày).
- **Chi phí request**: một request tìm kiếm nặng có thể tiêu tốn nhiều quota units hơn một GET nhẹ.

Vì vậy, client cần biết **key của rate limiter**. Một limiter toàn JVM có thể quá chặt khi các tenant có quota độc lập. Ngược lại, mỗi instance tự chạy limiter 50 req/s có thể tạo **500 req/s** nếu triển khai 10 replicas cùng dùng một API key có quota 50 req/s.

### Rate vs burst vs concurrency

| Cơ chế | Đơn vị | Bảo vệ |
| --- | --- | --- |
| **Token bucket** | Tokens bổ sung theo thời gian, có burst capacity | Số request/quota units theo tốc độ và burst |
| **Leaky bucket / pacing** | Tốc độ thoát hàng đợi ổn định | Giảm đỉnh lưu lượng tới upstream |
| **Fixed/sliding window** | Request theo cửa sổ thời gian | Quota theo giây/phút/giờ |
| **Semaphore/concurrency limiter** | Số request đang hoạt động | Tài nguyên đồng thời của cả client và server |
| **Retry budget** | Lượt thử lại trong cửa sổ hoặc tỷ lệ so với calls chính | Tránh lưu lượng retry khuếch đại sự cố |

Rate limit từ server và limiter chủ động ở client **bổ trợ lẫn nhau**. Một client tốt không đợi tới khi bị trả 429 mới học cách điều tiết tốc độ.

## 7. Những header rate limit có thể gặp

Nhiều API hiện dùng các header riêng như:

~~~http
HTTP/1.1 200 OK
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 7
X-RateLimit-Reset: 1796976000
~~~

**Không suy ra đơn vị của `X-RateLimit-Reset` từ tên header.** Một nhà cung cấp có thể dùng Unix epoch seconds, nhà cung cấp khác dùng số giây còn lại, thời gian ở milliseconds hoặc một timestamp dạng chuỗi. Cả `X-RateLimit-*` lẫn quy tắc partition có thể khác giữa các API. Đọc **hợp đồng của nhà cung cấp** và viết adapter cho đúng API.

### RateLimit và RateLimit-Policy của IETF

Tính đến **20/11/2026**, tài liệu **draft-ietf-httpapi-ratelimit-headers-12** vẫn là **Internet-Draft đang hoạt động**, *chưa phải RFC chuẩn đã phát hành*. Bản dự thảo mô tả hai field `RateLimit-Policy` (chính sách quota) và `RateLimit` (mức có thể dùng ở thời điểm hiện tại). Ví dụ cú pháp của bản -12:

~~~http
HTTP/1.1 200 OK
RateLimit-Policy: "burst";q=100;w=60
RateLimit: "burst";a=7;w=12
~~~

Ở bản dự thảo này:

- `q` trong **RateLimit-Policy** biểu diễn số quota units được cấp.
- `w` trong policy mô tả cửa sổ, thường tính bằng giây.
- `a` trong **RateLimit** biểu diễn quota còn khả dụng cho policy tương ứng.
- `w` trong RateLimit mô tả effective window; **không nên tự diễn giải nó thành timestamp reset tuyệt đối**.
- Cú pháp sử dụng **HTTP Structured Fields**, không phải chuỗi `X-RateLimit-Remaining` đổi tên.

Các phiên bản dự thảo trước có thể dùng tên tham số khác. Đừng triển khai một parser chung rồi tự nhận là “tuân chuẩn” khi API server thực tế dùng bản dự thảo khác hoặc header riêng. Nếu dùng field theo dự thảo, phải **pin version ngữ nghĩa** theo hợp đồng và có test tương thích.

### Khi có cả Retry-After và RateLimit

Dự thảo -12 quy định **Retry-After được ưu tiên** nếu cùng hiện diện với RateLimit. Ý nghĩa thực tế: nếu `RateLimit` còn quota nhưng server yêu cầu `Retry-After: 30`, client **không được** coi quota dương là lý do gửi lại trong 30 giây đó.

Ngược lại, `RateLimit: ...;a=0;w=30` **không phải cùng một cú pháp** với `Retry-After: 30`. Một client nên chủ động giảm tốc độ/đợi theo chính sách quota đã xác nhận, không tự chuyển mọi `w` thành Retry-After.

## 8. Khi nào được gửi request tiếp theo?

Giả sử lần thử thứ \(k\) vừa nhận response. Gọi:

- \(D_s\): minimum wait do server đưa ra qua `Retry-After`, nếu có.
- \(D_b\): local exponential backoff có jitter.
- \(D_q\): thời gian chờ do local rate limiter/quota policy tính ra.
- \(T_r\): **remaining budget** của workflow tính theo monotonic clock.
- \(T_m\): **minimum useful execution margin**, một khoảng dự phòng thực tế cho attempt mới.

Khi ba giá trị delay đều hợp lệ và cùng áp dụng, một chiến lược bảo thủ là:

\[
D_{\text{wait}} = \max(D_s, D_b, D_q)
\]

Nếu `Retry-After` không có, bỏ \(D_s\) khỏi phép tính; nếu header hiện diện nhưng không hợp lệ, áp chính sách lỗi riêng. Không lấy `min(D_s, D_b)` vì có thể khiến request đến **sớm hơn** server cho phép.

Chỉ thử lại khi:

\[
D_{\text{wait}} + T_m < T_r
\]

và vẫn còn attempts, retry budget, quyền concurrency và request có thể phát lại an toàn.

Đây là **điều kiện khả thi**, không phải lời hứa attempt tiếp theo thành công trong thời gian còn lại. Với upstream có P95 response 3 giây, một remaining budget 500 ms hầu như không hữu ích dù `Retry-After` bằng 0.

### Ví dụ quyết định

| Retry-After | Backoff/jitter | Quota wait | Remaining | Margin | Quyết định |
| ---: | ---: | ---: | ---: | ---: | --- |
| 2 s | 0,4 s | 0 s | 10 s | 1 s | Đợi ít nhất 2 s, thử lại |
| 30 s | 1 s | 0 s | 5 s | 1 s | **Không retry** trong lời gọi này |
| Không có | 0,8 s | 3 s | 8 s | 1 s | Đợi ít nhất 3 s |
| 0 s | 0,2 s | 0 s | 0,15 s | 0,1 s | **Không retry** |
| 5 s | 1 s | 0 s | 5 s | 0,5 s | **Không retry**, dù cùng 5 s |

Nếu phía server cung cấp timestamp reset nhưng client không biết rõ đơn vị, không được đoán thời gian chờ để vượt quota. Dùng adapter có test hoặc giữ yêu cầu tại hàng đợi điều tiết theo contract đã biết.

## 9. Deadline tuyệt đối và đồng hồ monotonic

**Overall deadline** là thời điểm cuối cùng caller còn chấp nhận kết quả. **Request timeout** của một lần gửi và **read timeout** của transport không nhất thiết bao trùm thời gian đợi retry/backoff hoặc các bước xử lý khác.

~~~text
Workflow: deadline tổng 8 giây

0 s        1 s          4 s        6 s       8 s
|----------|------------|----------|---------|
  Attempt 1   Retry-After=3 s       Attempt 2
                   |
           Nếu còn < minimum margin:
           không bắt đầu attempt mới
~~~

Giữ ngân sách bằng đồng hồ monotonic:

~~~java
long startedNanos = System.nanoTime();
long budgetNanos = java.time.Duration.ofSeconds(8).toNanos();

// Đo elapsed trên cùng process bằng System.nanoTime(),
// không dùng System.currentTimeMillis() để đo khoảng chờ.
long elapsedNanos = System.nanoTime() - startedNanos;
long remainingNanos = budgetNanos - elapsedNanos;

if (remainingNanos <= 0L) {
    // Đã quá hạn: không gửi attempt mới.
}
~~~

`System.nanoTime()` không phải timestamp UTC và không được truyền trực tiếp qua network. Nếu một deadline được chuyển giữa các dịch vụ, sử dụng một định dạng nhất quán (ví dụ một timestamp UTC + biên độ clock skew hoặc duration remaining được tính lại tại từng hop) rồi thiết lập mốc monotonic tại process nhận. Không dùng `Thread.sleep` trên event loop của Spring WebClient; nên dùng `Mono.delay`/scheduler hoặc timer bất đồng bộ.

### Trừ dần ngân sách qua từng lượt thử

Một cách thường dùng:

1. Lấy overall deadline trước khi request đầu tiên bắt đầu.
2. Trước mỗi attempt, tính remaining budget.
3. Chọn connect/response timeout của attempt **không vượt** remaining budget, nhưng nhớ rằng timeout thành phần không cộng thành deadline tổng.
4. Khi nhận 429/503, đọc `Retry-After`, kiểm tra khả năng gửi lại và tính wait.
5. Nếu wait + minimum margin vượt remaining, không lập lịch retry.
6. Sau khi chờ, **tính lại remaining**; timer và scheduling có thể trễ hơn dự kiến.
7. Khi caller cancel hoặc deadline hết, ngừng backoff và không tạo request tiếp.

### Khi deadline nhỏ hơn Retry-After

Đừng ghi đè header hoặc âm thầm chờ qua deadline. Tùy hợp đồng ứng dụng, có thể:

- Trả lỗi “tạm thời không thể hoàn tất trong ngân sách” cho caller, kèm `retryAfter` đã chuẩn hóa **nếu việc tiết lộ an toàn**.
- Trả kết quả từ cache nếu nghiệp vụ cho phép độ cũ đó.
- Đẩy công việc sang **durable queue** có quy trình retry/backoff mới và theo dõi trạng thái, chỉ khi kiến trúc và quyền nghiệp vụ cho phép.
- Tạm ngừng gọi API tại shared rate limiter để các yêu cầu khác không tạo thêm 429.

**Không** giữ một HTTP request mở 30 phút chỉ để đợi Retry-After nếu hợp đồng người dùng chỉ cho 3 giây.

## 10. Backoff có jitter nhưng không vi phạm server minimum

Nếu không có hướng dẫn từ server, exponential backoff giúp giảm tốc độ retry khi lỗi tạm thời:

\[
B_k = \min(B_{\max}, B_0 \times 2^{k-1})
\]

Trong đó \(B_0\) là base delay cho lần retry đầu tiên, \(B_{\max}\) là trần backoff cục bộ. Không dùng exponential không giới hạn làm tràn số khi k lớn; thực tế phải giới hạn attempts.

**Full jitter** chọn ngẫu nhiên một giá trị trong \([0, B_k]\), giảm nguy cơ nhiều client retry cùng một thời điểm. Với traffic lớn, nên cân nhắc một giá trị sàn nhỏ (ví dụ vài chục mili giây) nếu policy cho phép để tránh hàng nghìn client có delay gần 0.

Khi server có Retry-After hợp lệ:

~~~text
serverWait   = 30 giây
localBackoff = 800 ms (đã thêm jitter)
quotaWait    = 0

effectiveWait = max(30s, 800ms, 0) = 30 giây
~~~

Có thể cộng thêm **positive jitter** sau 30 giây (ví dụ 0–500 ms) để tránh thundering herd; không được trừ jitter khiến request đến trước minimum wait. Tuy nhiên, việc cộng thêm vẫn phải nằm trong deadline.

### Tại sao không dùng min(Retry-After, maxBackoff)?

~~~text
Retry-After: 120
maxBackoff: 5 giây

SAI: chờ min(120, 5) = 5 giây rồi retry
ĐÚNG: hoặc chờ >= 120 giây (nếu có ngân sách),
      hoặc DỪNG retry trong workflow hiện tại.
~~~

`maxBackoff` thường là trần của **backoff do client tự thiết kế**, không phải quyền sửa hướng dẫn tối thiểu do server trả về.

## 11. Retry budget và chống retry storm

Giả sử một cụm gồm **100 instances**, mỗi instance có **20 request đang chạy** và mỗi request retry tối đa **3 lần**. Nếu tất cả gặp 503 rồi retry cùng nhịp, hệ thống có thể tạo thêm hàng nghìn attempt đúng lúc server đang thiếu tài nguyên.

Các lớp bảo vệ nên kết hợp:

| Cơ chế | Chống lại |
| --- | --- |
| **maxAttempts** | Một request logic retry vô hạn |
| **overall deadline** | Retry/backoff kéo dài hơn SLA của caller |
| **exponential backoff + jitter** | Retry đồng bộ sau một sự cố |
| **rate limiter theo quota partition** | Các request mới + retry cùng vượt hạn mức upstream |
| **concurrency limiter/semaphore** | Quá nhiều in-flight requests |
| **retry budget** | Số retry quá lớn so với traffic gốc |
| **circuit breaker** | Tiếp tục gọi khi upstream lỗi hàng loạt |
| **load shedding/bounded queue** | Hàng đợi chờ retry tăng vô hạn |

Một ví dụ policy là “retry attempts trong cửa sổ 1 phút không vượt 10% số primary calls được chấp nhận”, nhưng **10% chỉ là giá trị minh họa** cần đo đạc. Retry budget nên dùng chung theo ranh giới dịch vụ/quota chứ không bị nhân lên vô ý khi ứng dụng có nhiều tầng.

### Tránh retry ở nhiều tầng cùng lúc

~~~text
API Gateway: retry 2 lần
    |
Service A: retry 2 lần
    |
HTTP Client B: retry 2 lần

Số lần gửi tới downstream trong tình huống xấu nhất:
3 x 3 x 3 = 27 attempts cho một thao tác logic
~~~

Chọn **một tầng có trách nhiệm retry chính** hoặc quản lý retry budget/deadline xuyên tầng. Nếu có retry nội bộ từ HTTP client, load balancer hoặc proxy, phải tính cả các lần thử đó trong kế hoạch. Một response 429 có thể là tín hiệu cần **giảm** concurrency/rate, không phải tín hiệu “cứ thử thêm”.

## 12. Không retry khi request không thể phát lại an toàn

Tính an toàn phụ thuộc vào **HTTP method**, **hợp đồng API**, **body** và **tình trạng xử lý ở server**:

| Tình huống | Quy tắc thực tế |
| --- | --- |
| GET/HEAD truy vấn | Thường thích hợp để retry lỗi tạm thời, nhưng kiểm tra API có side effect không |
| PUT thay thế tài nguyên | Idempotent theo HTTP semantics khi server tuân thủ; vẫn cần xem version/ETag và xử lý cạnh tranh |
| DELETE | Idempotent theo ngữ nghĩa, nhưng response cho lần gọi sau có thể khác |
| POST tạo đơn/thanh toán | Không retry mù; cần **Idempotency-Key** hoặc đối soát trạng thái |
| PATCH cập nhật một phần | Không mặc nhiên idempotent; phụ thuộc patch operation |
| Upload dùng InputStream một lần | Có thể không **repeatable**; retry có thể gửi body rỗng/không đầy đủ |
| Request với token hết hạn | Phải xử lý xác thực/token, không retry như một 503 thông thường |

### Tình huống thanh toán

~~~text
Client POST /payments  -> Server đã ghi payment thành công
Client <- TCP reset trước response

Client không nhận được 201 nhưng server đã xử lý.
Nếu client retry với payment mới không chống trùng:
     nguy cơ trừ tiền lần thứ hai.
~~~

Một thiết kế an toàn thường:

1. Tạo **idempotency key** bền vững cho một thao tác thanh toán logic.
2. Gửi cùng key khi thử lại **chỉ theo hợp đồng server**.
3. Nếu timeout, truy vấn trạng thái qua request ID/business key hoặc quy trình đối soát.
4. Không tự gửi lại với key mới cho cùng một nghiệp vụ.
5. Đảm bảo server lưu kết quả/idempotency record đủ lâu và đúng phạm vi tenant.

`Retry-After` không giải quyết được tính nhất quán của giao dịch; nó chỉ điều tiết thời gian thử tiếp theo.

## 13. Ví dụ JDK HttpClient: Retry-After + deadline còn lại

Ví dụ Java 11+ sau minh họa **GET idempotent**, chỉ thử lại status **429/503**. Mỗi lượt sử dụng `sendAsync()` nhưng method bao ngoài chờ kết quả có timeout theo **remaining budget**. Ví dụ chỉ quan sát status/headers nên sử dụng `BodyHandlers.discarding()`, giúp tiêu thụ body mà không gom vào RAM.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class SafeJdkRetry {

    public static HttpResponse<Void> get(
            HttpClient client,
            URI uri,
            Duration budget,
            int maxAttempts) throws IOException, InterruptedException {

        if (maxAttempts < 1
                || budget.isNegative()
                || budget.isZero()
                || budget.compareTo(Duration.ofMinutes(10)) > 0) {
            throw new IllegalArgumentException("Retry policy không hợp lệ");
        }

        final long budgetNanos = budget.toNanos();
        final long startedNanos = System.nanoTime();
        final long minimumMarginNanos =
                Duration.ofMillis(100).toNanos();

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = budgetNanos
                    - (System.nanoTime() - startedNanos);
            if (remaining <= 0L) {
                throw new HttpTimeoutException("Hết deadline chung");
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofNanos(remaining))
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            CompletableFuture<HttpResponse<Void>> pending =
                    client.sendAsync(
                            request,
                            HttpResponse.BodyHandlers.discarding());

            HttpResponse<Void> response;
            try {
                response = pending.get(
                        remaining, TimeUnit.NANOSECONDS);
            } catch (TimeoutException timeout) {
                pending.cancel(true);
                throw new HttpTimeoutException("Hết deadline chung");
            } catch (InterruptedException interrupted) {
                pending.cancel(true);
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (ExecutionException failure) {
                Throwable cause = failure.getCause();
                if (cause instanceof IOException) {
                    throw (IOException) cause;
                }
                throw new IOException("HTTP exchange thất bại", cause);
            }

            int status = response.statusCode();
            boolean retryable = status == 429 || status == 503;
            if (!retryable || attempt == maxAttempts) {
                return response;
            }

            List<String> values = response.headers()
                    .allValues("Retry-After");
            if (values.size() > 1) {
                // Nhiều giá trị: không đoán phải chọn cái nào.
                return response;
            }

            String raw = values.isEmpty() ? null : values.get(0);
            Optional<Duration> serverWait =
                    RetryAfterParser.parse(raw, Instant.now());
            if (raw != null && !serverWait.isPresent()) {
                // Header có mặt nhưng sai: fail closed.
                return response;
            }

            long exp = Math.min(2_000L, 200L << Math.min(attempt - 1, 3));
            long jitterMillis =
                    ThreadLocalRandom.current().nextLong(50L, exp + 1);
            Duration backoff = Duration.ofMillis(jitterMillis);
            Duration wait = serverWait.isPresent()
                    && serverWait.get().compareTo(backoff) > 0
                    ? serverWait.get()
                    : backoff;

            remaining = budgetNanos
                    - (System.nanoTime() - startedNanos);
            if (remaining <= minimumMarginNanos
                    || wait.compareTo(
                            Duration.ofNanos(
                                    remaining - minimumMarginNanos)) >= 0) {
                // Không rút ngắn Retry-After để cố gửi lại.
                return response;
            }

            TimeUnit.NANOSECONDS.sleep(wait.toNanos());
        }

        throw new IllegalStateException("Không thể đến nhánh này");
    }
}
~~~

**Phạm vi ví dụ cần hiểu đúng:**

- `RetryAfterParser` là helper đầy đủ ở phần 5, đặt cùng package khi chạy.
- Mã chỉ retry **HTTP 429/503 cho GET**; cố ý không tự retry lỗi kết nối hoặc POST.
- `pending.get(remaining, ...)` giới hạn **thời gian chờ của caller** cho mỗi attempt; `pending.cancel(true)` yêu cầu hủy exchange nhưng không chứng minh server đã dừng xử lý.
- Khi `Retry-After` quá dài hoặc không hợp lệ, code **trả lại response 429/503** cho caller, không gửi lại quá sớm. Tầng service có thể ánh xạ response thành lỗi nghiệp vụ hoặc thông báo deferred retry.
- Ví dụ không tính thời gian xử lý DTO sau khi return; nếu SLA bao gồm bước đó, outer deadline phải bao quanh toàn bộ workflow.
- Nếu cần đọc error body, phải chọn BodyHandler khác, giới hạn kích thước và bảo đảm tiêu thụ/đóng body. `discarding()` cố ý không lưu body.
- Việc dùng thread chờ `pending.get` phù hợp minh họa client đồng bộ; trong pipeline reactive, nên dùng timer bất đồng bộ thay vì chặn event loop.

### Vì sao cần kiểm tra deadline trước và sau backoff?

Timer thực tế có thể chạy trễ do GC, thread scheduling hoặc máy đang quá tải. Sau khi hoàn tất một lượt thử, còn 5 giây chưa chắc sau khi chờ 4 giây hệ thống còn đúng 1 giây. **Phải tính lại remaining budget** trước attempt kế tiếp, không chỉ trừ giá trị backoff dự kiến trên giấy.

## 14. Spring WebClient: retry không chặn event loop

Với **WebClient**, có thể dùng `retrieve().onStatus(...)` để biến HTTP 429/503 thành tín hiệu lỗi chứa metadata retry, sau đó điều phối bằng Reactor `Retry.from(...)`. Phần quan trọng là **đặt `timeout(total)` ngoài `retryWhen(...)`**, bảo đảm delay/backoff đều nằm trong ngân sách.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class CatalogRetryClient {
    private final WebClient webClient;

    public CatalogRetryClient(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<String> fetchProduct(long id) {
        final Duration total = Duration.ofSeconds(8);

        return Mono.defer(() -> {
            final long startedNanos = System.nanoTime();

            return webClient.get()
                    .uri("/v1/products/{id}", id)
                    .retrieve()
                    .onStatus(status ->
                                    status.value() == 429
                                            || status.value() == 503,
                            response -> {
                                int code = response.statusCode().value();
                                String raw = response.headers()
                                        .asHttpHeaders()
                                        .getFirst(HttpHeaders.RETRY_AFTER);
                                return response.releaseBody().thenReturn(
                                        new Throttled(code, raw));
                            })
                    .bodyToMono(String.class)
                    .retryWhen(Retry.from(signals ->
                            signals.concatMap(signal -> {
                                Throwable error = signal.failure();
                                if (!(error instanceof Throttled)
                                        || signal.totalRetries() >= 2) {
                                    return Mono.error(error);
                                }

                                Throttled throttled = (Throttled) error;
                                String raw = throttled.retryAfter;
                                Optional<Duration> serverWait =
                                        RetryAfterParser.parse(raw, Instant.now());
                                if (raw != null && !serverWait.isPresent()) {
                                    return Mono.error(error);
                                }

                                // Backoff local mẫu: 200 ms rồi 400 ms.
                                Duration backoff = signal.totalRetries() == 0
                                        ? Duration.ofMillis(200)
                                        : Duration.ofMillis(400);
                                Duration delay = serverWait.isPresent()
                                        && serverWait.get().compareTo(backoff) > 0
                                        ? serverWait.get() : backoff;

                                long remain = total.toNanos()
                                        - (System.nanoTime() - startedNanos);
                                long margin = Duration.ofMillis(200).toNanos();
                                if (remain <= margin ||
                                        delay.compareTo(
                                                Duration.ofNanos(
                                                        remain - margin)) >= 0) {
                                    return Mono.error(error);
                                }
                                // Mono.delay sử dụng scheduler, không Thread.sleep.
                                return Mono.delay(delay);
                            })))
                    // Timeout nằm NGOÀI retry: giới hạn cả backoff.
                    .timeout(total);
        });
    }

    private static final class Throttled extends RuntimeException {
        private final String retryAfter;

        private Throttled(int status, String retryAfter) {
            super("HTTP " + status + " cần điều tiết");
            this.retryAfter = retryAfter;
        }
    }
}
~~~

**Giới hạn của ví dụ:**

- `RetryAfterParser` là helper ở phần 5. `Mono.defer` tạo deadline riêng **theo subscription**, tránh chia sẻ timestamp giữa các caller.
- `onStatus` tiêu thụ/release body ở nhánh 429/503 rồi tạo lỗi đã chuẩn hóa. Đừng đọc body một lần để log rồi trả lại `ClientResponse` cho downstream decode lần hai.
- `Retry.from` ở đây dùng backoff cố định **không jitter** cho ngắn gọn; production phải bổ sung jitter và local quota limiter.
- Những status khác vẫn được WebClient xử lý theo cơ chế mặc định của `retrieve()`. Lỗi DNS/TLS không bị retry ở snippet này.
- `timeout(total)` phát tín hiệu lỗi khi toàn Mono không hoàn tất trong ngân sách, yêu cầu cancellation downstream; nó không rollback nghiệp vụ đã thực hiện tại server.
- Nếu server yêu cầu 30 giây trong workflow 8 giây, filter trả lỗi 429/503 thay vì gửi lại sau 8 giây hoặc vượt deadline.

### Vì sao không retry HTTP 429 bằng retryWhen trực tiếp sau exchange?

Ở tầng `ExchangeFilterFunction`, `next.exchange(request)` thường phát `ClientResponse` bằng **onNext** cho 429 hoặc 503, không phải onError. Một `retryWhen` chỉ xử lý **onError** sẽ không tự retry HTTP status này. Phải có logic phân loại và chuyển status thành tín hiệu lỗi ở tầng phù hợp; cách dùng `retrieve().onStatus(...)` ở trên là một lựa chọn.

## 15. Spring RestClient, Apache HttpClient 5, OkHttp và OpenFeign

Trách nhiệm tuân thủ Retry-After là **chính sách ứng dụng/HTTP integration**, không phải mặc định được bảo đảm bởi mọi thư viện.

| Client | Lấy status/header | Nơi đặt chính sách retry |
| --- | --- | --- |
| **JDK HttpClient** | `HttpResponse.statusCode()`, `headers().firstValue(...)` | Wrapper đồng bộ/bất đồng bộ, deadline + scheduler |
| **Spring RestClient** | `exchange(...)` hoặc status handler, `ClientHttpResponse.getHeaders()` | Decorator/call policy riêng; xác định lifecycle body rõ ràng |
| **Spring WebClient** | `ClientResponse.statusCode()`, `headers()` | `onStatus` + `retryWhen`, deadline ngoài toàn pipeline |
| **Apache HttpClient 5** | Classic/async response code và headers | Retry strategy/custom execution layer; xác minh transport và body repeatability |
| **OkHttp** | `Response.code()`, `Response.header("Retry-After")` | Interceptor/call coordinator có timeout budget; tránh `Thread.sleep` sai tầng |
| **Spring Cloud OpenFeign** | `FeignException`/`Response`, ErrorDecoder/Retryer | Retryer hoặc tầng service có cơ chế Retry-After, tôn trọng cấu hình Spring Cloud |

Một số bẫy điển hình:

- **Spring RestClient** synchronous: không giữ `ClientHttpResponse` hay body stream sau khi `exchange` hoàn tất. Nếu cần trả status và Retry-After, trích xuất metadata trong callback.
- **OpenFeign**: Spring Cloud OpenFeign thường cấu hình `Retryer.NEVER_RETRY` mặc định, khác với Feign thuần. Đừng tưởng mọi Feign client tự honor 429/Retry-After.
- **Apache HttpClient 5** có retry strategy tùy chỉnh và có thể tự retry vài trường hợp transport/status theo cấu hình. Kiểm tra số attempt **thực tế** để tránh chồng lên retry của tầng ứng dụng.
- **OkHttp** có thể tự phục hồi một số lỗi kết nối và redirect theo cấu hình. `callTimeout` là budget của một `Call` OkHttp, nhưng retry ở **vòng lặp bên ngoài bằng cách tạo nhiều Call mới** cần một overall deadline khác nếu muốn giới hạn cả chuỗi đó.
- Với tất cả thư viện, nếu delay lấy từ server vượt thời hạn còn lại, không được rút ngắn để tự thử sớm. Hãy trả trạng thái hoặc đặt công việc vào một quy trình khác có quyền và hạn mức phù hợp.

## 16. Ví dụ tính toán: ba timeline retry

### A. HTTP 429, server chờ 12 giây, caller còn 5 giây

~~~text
T0          Server: HTTP 429, Retry-After: 12
T0+0.1s     Client chỉ còn khoảng 5 giây ngân sách
            -> Nếu chờ 12 giây sẽ vượt deadline
            -> KHÔNG retry ngay, không rút xuống 4 giây
            -> Trả trạng thái lỗi/deferred có metadata hữu ích
~~~

Đây là trường hợp phải **chọn deadline và không retry**, không phải tối ưu hóa cho thêm một request.

### B. HTTP 503, server chờ 2 giây, còn 9 giây

~~~text
Attempt 1:  1,0 giây -> 503 + Retry-After: 2
Wait:       max(2 s, jitter 0,3 s, quotaWait 0) = 2 s
Remaining:  còn khoảng 6 giây
Attempt 2:  có thể thử nếu request replay-safe và margin đủ
~~~

Nếu các request từ hàng nghìn instance đều chờ đúng 2 giây, nên **thêm positive jitter** sau minimum wait và giữ local limiter để tránh tạo một đỉnh traffic mới.

### C. Không có Retry-After, quota còn 0, deadline 20 giây

Nếu API công bố quota reset còn 15 giây **theo hợp đồng rõ ràng**, client có thể lên lịch chờ ít nhất 15 giây cộng bảo vệ burst. Nếu policy cần minimum margin 6 giây thì:

\[
15 + 6 = 21 > 20
\]

Không retry trong workflow đó, dù không có header Retry-After và dù backoff local chỉ 500 ms. **Quota wait** cũng là một ràng buộc thời gian cần tôn trọng.

## 17. Quy trình điều tiết lưu lượng chủ động

Không chờ 429 mới bắt đầu giảm tải. Một chiến lược phối hợp:

1. **Phân vùng limiter:** theo API key/tenant/endpoint hoặc quota partition mà provider quy định.
2. **Trước khi gửi:** xin token/quota và slot concurrency; nếu không có, xếp hàng có giới hạn hoặc từ chối sớm.
3. **Khi nhận 2xx:** cập nhật ước lượng quota còn lại nếu header đáng tin và contract rõ.
4. **Khi nhận 429:** ghi nhận mức quá tải, áp Retry-After và giảm tốc độ request mới cho partition liên quan.
5. **Khi nhận 503:** hạn chế retry, dùng backoff+jitter và circuit breaker nếu lỗi lan rộng.
6. **Khi deadline sắp hết:** không lấy quota token cho một request không thể hoàn tất hữu ích.
7. **Khi client cancel:** giải phóng permit concurrency và kết thúc timer/hàng đợi.
8. **Khi quota thay đổi:** cập nhật rate limiter mà không tăng đột ngột số request vượt chính sách mới.

### Một số quy tắc quan trọng khi có nhiều replicas

Giả sử **quota API key = 600 request/phút**, ứng dụng chạy 5 replicas:

- Năm limiter độc lập, mỗi limiter đặt 600 req/phút, có thể cho tổng **3.000 req/phút** và gây 429.
- Nếu chia cứng 120 req/phút mỗi instance, khi một instance tạm ngừng hoạt động có thể bỏ phí quota.
- Có thể dùng **distributed limiter**, quota allocator hoặc cơ chế phân phối ngân sách có giám sát; lựa chọn tùy chi phí, độ tin cậy và yêu cầu nghiệp vụ.

Rate limiter phân tán không giải quyết hoàn toàn network races hoặc quota thay đổi động; nên giữ một mức an toàn, dùng Retry-After như feedback và đo 429 theo từng partition.

## 18. Testing: header, deadline, quota và idempotency

Dùng mock HTTP server/proxy có thể kiểm soát response, thời gian và tốc độ gửi. Với logic parse/backoff, nên thiết kế **Clock**, monotonic ticker và scheduler có thể thay thế bằng fake/virtual time để tránh test chờ 30 giây thật.

| Tình huống | Dữ liệu mô phỏng | Kỳ vọng |
| --- | --- | --- |
| 429 có delta-seconds | `Retry-After: 5` | Không retry sớm hơn 5 giây |
| 503 có HTTP-date | Date và Retry-After hợp lệ | Chuyển ngày thành wait, bù clock skew theo chính sách |
| 429 thiếu header | Không có Retry-After | Dùng local backoff + quota limiter, không spam |
| 429 có malformed header | `Retry-After: banana` | Không diễn giải bằng 0 rồi retry ngay |
| Header số cực lớn | Số giây gây overflow | Không overflow sang giá trị âm; từ chối retry |
| Header date đã qua | Ngày trước response | Wait tối thiểu 0 nhưng vẫn tôn trọng backoff |
| Header trùng/mâu thuẫn | Hai Retry-After khác nhau | Fail closed hoặc chính sách xác định rõ |
| Header Retry-After 120 | Deadline còn 4 giây | Không retry |
| Header Retry-After 0 | Backoff 200 ms | Chờ ít nhất theo local backoff |
| 2xx quota còn thấp | `a=2` hoặc X-RateLimit-Remaining=2 | Giảm rate trước khi gặp 429 nếu contract hỗ trợ |
| Có cả RateLimit và Retry-After | Quota dương, Retry-After 30 | Không vượt yêu cầu chờ 30 giây |
| Header reset mơ hồ | Giá trị không rõ timestamp/seconds | Không đoán đơn vị |
| Nhiều replicas dùng một API key | Quota dùng chung | Không để tổng traffic gấp số replicas |
| Retry sau TCP reset của POST | Server đã ghi giao dịch | Không duplicate khi không có idempotency |
| Retry khi request body không repeatable | InputStream chỉ đọc một lần | Không gửi lại body lỗi |
| Caller cancel lúc đang backoff | Cancel Mono/future | Không có request mới xuất hiện sau cancel |
| Hết retry budget | Quá ngưỡng retry toàn cụm | Từ chối attempt mới, primary traffic được ưu tiên |
| HTTP 429 lặp lại | Response 429 liên tiếp | Max attempts/deadline được giữ |
| HTTP 401/403 | Token hoặc quyền không hợp lệ | Không retry như rate limit |
| Response body lớn | 429 có body lớn | Đọc/giải phóng body có giới hạn, không rò connection |

### Test tính thời gian mà không phụ thuộc Internet

Với code thuần tính wait, truyền `Instant` cố định và fake monotonic ticker. Với Reactor, có thể dùng `StepVerifier.withVirtualTime` cho các thao tác `Mono.delay`/backoff do scheduler của Reactor điều khiển. Với transport timeout/DNS/TLS thật, cần mock server hoặc test tích hợp; fake exchange không mô phỏng chính xác TCP, proxy và flow control.

Đừng chỉ assert “có retry 3 lần”. Cần assert **khoảng cách giữa attempts không nhỏ hơn Retry-After**, không gửi request vượt deadline, không trùng side effects, không rò body/connection và tất cả attempts được thống kê.

## 19. Observability và chẩn đoán retry storm

Theo dõi các chỉ số sau:

- **Primary calls** và **retry attempts** riêng biệt; tỷ lệ retry theo endpoint/quota partition.
- **HTTP status** 429/503/502/504; đừng ghi mọi timeout thành HTTP 500.
- **Delay nguồn server** (`Retry-After`) và **delay local** (backoff/quota wait), đều được chuẩn hóa thành duration.
- **Deadline remaining** khi quyết định retry và lý do dừng: deadline, max attempts, invalid header, unsafe request, quota, cancellation.
- **Queue depth**, concurrent in-flight, số permits rate limiter đang dùng và số request bị shed.
- **Thời gian tới response headers**, thời gian đọc body và pool wait.
- **Circuit-breaker state**, retry budget, số lần retry do client transport thực hiện ngầm.

Metric tags nên sử dụng endpoint template, service và nhóm lỗi **ít cardinality**, không đưa raw URL/query, user ID, token hay idempotency key vào tag. Log lỗi nên ghi request/correlation ID **đã kiểm soát** cùng status và loại retry decision. Không ghi `Authorization`, `Cookie`, `Proxy-Authorization` hay body chứa thông tin cá nhân.

Một cảnh báo có ích là: **429 tăng + retry rate tăng + pending pool tăng**. Nếu chỉ tăng max connections hoặc giảm backoff để “giải quyết” cảnh báo, hệ thống có thể đẩy nhiều request hơn vào dịch vụ đang quá tải.

## 20. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Bỏ qua Retry-After khi gặp 429 | Vi phạm yêu cầu chờ; tăng rate limit errors | Parse và áp minimum wait |
| Chỉ nhận Retry-After ở dạng số | Bỏ qua HTTP-date hợp lệ | Hỗ trợ RFC 1123 date và các legacy form cần thiết |
| Coi Retry-After là Unix epoch | Đọc sai delta-seconds hoặc HTTP-date | Phân biệt hai ngữ pháp |
| Cắt Retry-After dài về maxBackoff ngắn | Gửi lại sớm hơn server yêu cầu | Nếu deadline không đủ thì dừng |
| Lấy min(server wait, jitter) | Có thể vượt minimum wait | Lấy max; có thể thêm positive jitter |
| Tự chuyển X-RateLimit-Reset thành giây | Nhà cung cấp có thể dùng epoch/milliseconds | Dùng adapter theo contract |
| Xem bản IETF RateLimit draft là RFC đã chuẩn hóa | Cú pháp/semantics vẫn có thể đổi | Pin draft version và kiểm thử |
| Chỉ giới hạn retry trên từng instance | Tổng replicas vẫn quá quota | Dùng distributed quota/coordination |
| Retry mọi POST khi 503 | Có thể tạo giao dịch trùng | Idempotency/đối soát |
| Retry request streaming không repeatable | Body lượt sau không còn hợp lệ | Chỉ retry khi body có thể phát lại |
| Đặt timeout riêng mỗi attempt rồi coi là total | Tổng attempts + backoff vượt SLA | Overall deadline ngoài retry |
| Thread.sleep trong Reactor event loop | Chặn I/O, tạo timeout dây chuyền | Mono.delay hoặc scheduler |
| Không giải phóng body 429 | Giữ kết nối/stream, pool bị nghẽn | Consume/release/close đúng lifecycle |
| Có quota dương thì bỏ qua Retry-After | Có thể vi phạm server minimum wait | Ưu tiên Retry-After |
| Retry nhiều tầng không phối hợp | Số attempts nhân lên | Một chủ sở hữu retry hoặc shared budget |
| Hủy client rồi cho rằng server rollback | Kết quả nghiệp vụ có thể đã ghi | Idempotency và đối soát |

## 21. Checklist production

- [ ] Policy phân biệt 429/503 với lỗi vĩnh viễn, 3xx redirect và lỗi transport.
- [ ] Retry-After chấp nhận delta-seconds và HTTP-date; xử lý invalid, multiple, overflow và clock skew.
- [ ] Khi server yêu cầu chờ lớn hơn deadline, **không** gửi lại sớm.
- [ ] Có overall deadline monotonic và recheck remaining trước mỗi attempt.
- [ ] Có minimum useful margin, max attempts, retry budget và backoff+jitter.
- [ ] Local rate limiter tính cả primary calls lẫn retries.
- [ ] Quota partition đúng API key/tenant/route và không bị nhân theo replicas.
- [ ] Đã phân biệt RateLimit draft, X-RateLimit headers và contract cụ thể của provider.
- [ ] Khi có Retry-After đồng thời quota hint, ưu tiên yêu cầu chờ của server.
- [ ] POST/PATCH/streaming có policy replay-safety rõ ràng; giao dịch ghi có idempotency hoặc đối soát.
- [ ] Đã xử lý cancellation và đóng/release response body trong tất cả nhánh.
- [ ] Không retry toàn bộ lỗi DNS/TLS/authorization một cách mù quáng.
- [ ] Có test 429/503 với header hợp lệ, không hợp lệ, ngày quá khứ, deadline sát hạn và traffic nhiều replicas.
- [ ] Metrics tách primary/retry, serverWait/localBackoff/quotaWait và nguyên nhân dừng.
- [ ] Logs/metrics che token, cookie, raw body và các tham số nhạy cảm.

## 22. Câu hỏi tự kiểm tra

1. Server trả HTTP 429 và `Retry-After: 30`. Client còn 5 giây tới deadline: có nên retry sau 5 giây không?
2. `Retry-After: Fri, 11 Dec 2026 08:01:30 GMT` là timestamp Unix hay HTTP-date?
3. Vì sao `Retry-After: -2` không nên được hiểu là “retry ngay”?
4. Nếu backoff với jitter là 0,5 giây còn Retry-After là 8 giây, wait ít nhất bao nhiêu?
5. Nếu RateLimit quota còn dương nhưng Retry-After = 20 giây, tín hiệu nào cần ưu tiên?
6. `X-RateLimit-Reset: 1796976000` chắc chắn là giây từ lúc nhận response không?
7. Tại sao 10 replicas mỗi cái giới hạn 100 req/s chưa chắc tuân thủ quota 100 req/s của cùng API key?
8. Vì sao retry budget và concurrency limiter vẫn cần thiết khi đã dùng Retry-After?
9. POST mất response sau khi server đã ghi dữ liệu: thông tin nào cần có trước khi quyết định retry?
10. Vì sao phải xem request body có repeatable hay không?
11. Mono.timeout đặt **trước** retryWhen khác gì đặt **sau** retryWhen?
12. `Retry-After` có áp dụng với redirection 3xx trong RFC 9110 không?
13. `RateLimit-Policy` là một RFC hoàn chỉnh ở thời điểm 11/12/2026 chưa?
14. Vì sao kết quả `429 + Retry-After` vẫn phải giải phóng HTTP response body?
15. Khi nào nên trả lỗi/deferred response thay vì chờ Retry-After trong HTTP request đang mở?

**Đáp án gợi ý:** (1) Không; không đủ ngân sách, dừng retry. (2) HTTP-date. (3) Giá trị âm không hợp lệ và retry ngay có thể gây storm. (4) Ít nhất 8 giây, có thể thêm positive jitter. (5) Retry-After. (6) Không; phải đọc hợp đồng của provider. (7) Tổng traffic có thể gấp 10 lần quota. (8) Để kiểm soát burst, slots và traffic retry trên toàn hệ thống. (9) Idempotency key hoặc trạng thái đối soát, không chỉ timeout. (10) Body không phát lại được có thể thành request sai. (11) Trước retry thường giới hạn từng attempt, sau retry giới hạn tổng Mono. (12) Có. (13) Chưa; vẫn là Internet-Draft -12. (14) Tránh rò connection/HTTP2 stream slots. (15) Khi minimum wait + execution margin vượt deadline hoặc workflow yêu cầu bất đồng bộ.

## 23. Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics, mục 10.2.3 Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): cú pháp HTTP-date/delta-seconds; ngữ nghĩa với 503 và 3xx; idempotency và HTTP semantics.
- [RFC 6585 — Additional HTTP Status Codes, mục 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): 429 Too Many Requests và khả năng dùng Retry-After.
- [IETF Internet-Draft draft-ietf-httpapi-ratelimit-headers-12, ngày 20/11/2026](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-ratelimit-headers-12): RateLimit-Policy/RateLimit, quota partition, Structured Fields và precedence của Retry-After. **Đây là dự thảo, không phải RFC đã ban hành**.
- [JDK 21 HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers và body lifecycle.
- [JDK 21 HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request timeout theo từng attempt.
- [Spring WebClient — retrieve](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html): onStatus, body decoder và response error.
- [Reactor — Retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): retryWhen, backoff và xử lý lỗi reactive.
- [OkHttp — Calls](https://square.github.io/okhttp/features/calls/): vòng đời một call, retry/redirect và bất đồng bộ.

**Ghi nhớ:** Retry an toàn phải đồng thời đáp ứng **tính phát lại an toàn**, **minimum wait/giới hạn tốc độ của server** và **deadline còn lại của caller**. Khi `Retry-After` lớn hơn ngân sách, hành vi đúng thường là **không retry**, thay vì rút ngắn thời gian chờ để “cố thử”. Thêm retry budget, jitter, quota partition, cancellation và quan sát đầy đủ sẽ giúp HTTP client phục hồi khi sự cố tạm thời mà không khuếch đại sự cố đó thành retry storm.
