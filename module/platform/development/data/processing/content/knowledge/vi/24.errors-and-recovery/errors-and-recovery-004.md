# Thử lại có giới hạn, giãn cách và độ ngẫu nhiên

> **Chương:** Lỗi và khôi phục  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại lỗi thành **tạm thời có thể thử lại**, **vĩnh viễn cần sửa dữ liệu/cấu hình** và **kết quả thực thi không xác định**; quyết định retry theo **hợp đồng của thao tác**, không theo cảm tính.
2. Giải thích sự khác nhau giữa **số lần thử tối đa** (`maxAttempts`), **số lượt thử lại tối đa** (`maxRetries`), timeout một lần gọi và **deadline/budget tổng**.
3. Tính **exponential backoff có trần**; hiểu full jitter, equal jitter, decorrelated jitter và cách tránh **thundering herd/retry storm**.
4. Xử lý gợi ý `Retry-After` của server cùng giới hạn deadline, cancellation, interruption và các nguồn gây lệch đồng hồ.
5. Bảo vệ tính đúng trước **timeout sau commit**, duplicate delivery, ghi lại vào sink, checkpoint/offset và các cập nhật đa khóa; phân biệt **retry an toàn** với **idempotent effect**.
6. Viết chương trình **Java 17** có `RetryPolicy`, classifier, full jitter, retry budget, đồng hồ giả và kiểm thử cụ thể cho thành công sau lỗi tạm, lỗi vĩnh viễn, 429 có `Retry-After`, cạn lượt thử, cùng thao tác ghi có idempotency.
7. Áp dụng retry cho **batch, micro-batch, stream, join, window, state backend, distributed workers** và thiết kế dead-letter/quarantine/backfill không làm mất sự kiện hợp lệ.
8. Xây dựng metric, ma trận kiểm thử, tiêu chí vận hành và các bất biến để chứng minh **không retry vô hạn, không tự làm quá tải nguồn/sink và không nhân bản hiệu ứng nghiệp vụ**.

## 2. Bài toán: khi dependency chập chờn trong pipeline

Một pipeline DATA_PROCESSING đọc sự kiện thanh toán, chuẩn hóa và lọc `CAPTURED`, tra bảng tham chiếu có phiên bản, gom theo `(accountId, minuteStartUtc)` và ghi kết quả.

Giả sử sink tạm thời trả `503 Service Unavailable` hoặc một endpoint enrichment trả `429 Too Many Requests`. Người viết code có thể muốn:

~~~java
while (true) {
    try {
        writeToSink(event);
        break;
    } catch (Exception error) {
        // thử lại ngay lập tức
    }
}
~~~

**Đây là phản ví dụ, không dùng trong production.** Nó không giới hạn số lần, không giãn cách, không phân loại lỗi, có thể bỏ qua interruption và có thể **áp dụng cùng một khoản tiền nhiều lần** nếu lần ghi trước đã thành công nhưng phản hồi bị mất.

Cần thiết kế để đạt đồng thời:

- **Tính đúng dữ liệu:** mỗi payment hợp lệ có đúng một đóng góp logic theo business event/revision, bất kể số delivery/attempt.
- **Tính sẵn sàng:** chịu được lỗi tạm vài giây mà không dừng toàn bộ hệ khi phù hợp SLA.
- **Tính bền vững:** không đánh dấu đã hoàn tất trước khi hiệu ứng đã commit hoặc sự kiện được đưa vào tuyến lỗi có kiểm soát.
- **Tính hữu hạn:** có giới hạn số lần gọi, tổng thời gian và ngân sách tải.
- **Tính công bằng:** khi nhiều worker đều gặp lỗi, không đồng loạt bắn request vào dependency lúc nó vừa hồi phục.
- **Khả năng điều tra:** biết rõ lỗi gì, thử bao nhiêu lần, vì sao dừng và bản ghi đi đâu tiếp theo.

Ví dụ kết quả nghiệp vụ đúng trước khi retry:

| eventId | Account | occurredAt UTC | amountVnd | KPI |
| --- | --- | --- | ---: | --- |
| E01 | A | 10:00:05 | 100000 | CAPTURED |
| E02 | A | 10:00:45 | 50000 | CAPTURED |
| E03 | B | 10:00:50 | 70000 | CAPTURED |
| E04 | A | 10:01:05 | 30000 | FAILED, không cộng |
| E05 | B | 10:01:20 | 20000 | CAPTURED |

Tổng kỳ vọng của 4 CAPTURED phân biệt là **240000 VND**. Nếu E03 bị áp dụng lại sau timeout, tổng sai có thể thành **310000 VND** dù mọi lần gửi request đều “đã chạy”.

## 3. Phân loại lỗi trước khi quyết định retry

### 3.1. Không phải mọi exception đều có thể khôi phục bằng thử lại

| Tình huống | Khả năng retry | Hành động phù hợp |
| --- | --- | --- |
| HTTP `503` do dependency quá tải tạm thời | Thường có, nếu thao tác an toàn | Bounded retry + backoff/jitter, giới hạn tải |
| HTTP `429` có `Retry-After` | Có theo quota và deadline | Tôn trọng thời gian chờ, giảm concurrency |
| Gateway `502`/`504` | Có điều kiện | Chỉ khi request có idempotency hoặc đọc thuần |
| Connection reset trước khi ghi nhận kết quả | Kết quả có thể không rõ | Retry với cùng operation ID, kiểm tra trạng thái |
| Read timeout **sau khi server có thể commit** | **Không xác định effect đã xảy ra** | Không retry mù bằng ID mới; cần idempotency |
| HTTP `400` do schema sai | Thường **không** | Validate/quarantine, sửa producer/contract |
| HTTP `401`/`403` | Không retry y nguyên liên tục | Xử lý credentials/quyền, cảnh báo |
| HTTP `404` | Tùy hợp đồng | Có thể là chưa đồng bộ reference; không mặc định retry |
| HTTP `409` | Tùy protocol | Phân biệt version conflict, idempotency conflict và retryable contention |
| Không tìm thấy field bắt buộc | Không | Quarantine với lỗi dữ liệu rõ |
| Mất mạng lâu dài, DNS sai cấu hình | Có thể cần dừng sớm | Retry hữu hạn, health alert, sửa cấu hình |
| `InterruptedException` hoặc cancellation | **Không tiếp tục retry** | Dừng và truyền interruption/cancellation |
| Source hết retention / dữ liệu nguồn bị xóa | Retry không khôi phục bản ghi đã mất | Backfill/archive, báo sự cố |
| Quá giới hạn bộ nhớ do lưu toàn dữ liệu | Retry cùng thuật toán thường vô ích | Đổi thuật toán, bounded state, spill |
| Số học tràn khi tổng hợp `long` | Không | `Math.addExact`, sửa data/type/contract |

**Classifier là một phần của hợp đồng**, không chỉ danh sách status codes. Có API trả 409 do lock contention tạm thời, nhưng cũng có API trả 409 vì **business revision sai**; hai trường hợp phải xử lý khác.

### 3.2. Phân biệt transient, permanent và ambiguous outcome

**Transient failure:** nguyên nhân có thể tự hết trong thời gian ngắn, ví dụ gateway tạm ngưng, quota gần được làm mới, một node vừa restart. Retry có giãn cách có thể tăng xác suất thành công.

**Permanent failure:** nguyên nhân vẫn tồn tại khi gửi cùng payload, như JSON thiếu trường bắt buộc hoặc currency không hỗ trợ. Retry nhiều lần chỉ tạo tải và log.

**Ambiguous outcome:** client không biết server **đã commit hay chưa**, thường gặp khi timeout/đứt kết nối sau lúc request gửi đi. Đây không phải “lỗi an toàn để gửi lại bằng một operation mới”. Cần **idempotency key cố định** hoặc query/reconciliation.

### 3.3. HTTP status chỉ là tín hiệu, không đủ quyết định

Trong một ứng dụng cụ thể, có thể mặc định xem một số `5xx`, `429` hoặc `408` là có thể retry **nếu**:

- Endpoint hỗ trợ retry an toàn; `GET` đọc thuần hoặc `PUT/UPSERT` có version thường dễ bảo vệ hơn một `POST` tạo side effect không khóa.
- Payload được cố định, không tự thay đổi trong mỗi attempt.
- Deadline cho phép đợi đủ.
- Tổng retry budget và quota chưa cạn.
- Không có cancellation hoặc circuit breaker đang mở.
- Kết quả/ACK của lần trước không rõ nhưng **same idempotency key** được giữ.

Một số HTTP `500` có thể vẫn xảy ra **sau khi transaction commit**, vì vậy không đánh đồng “server báo 500” với “chưa có effect”.

### 3.4. Poison record và nhánh lỗi có kiểm soát

Một sự kiện sai schema không trở nên đúng sau 100 retries. Cần:

1. Gắn mã lỗi `INVALID_SCHEMA` hoặc `INVALID_CURRENCY`.
2. Ghi metadata nguồn: source snapshot/partition/offset, eventId, schema version, rule version.
3. Quarantine/DLQ **theo chính sách đã phê duyệt**, tránh ghi nguyên dữ liệu nhạy cảm không cần thiết.
4. Chỉ xác nhận nguồn khi **tuyến xử lý lỗi đã được commit bền vững** nếu policy cho phép coi đó là xử lý hoàn tất.
5. Có quy trình reprocess/backfill sau khi sửa nguyên nhân.

DLQ không mặc nhiên có nghĩa “khoản thu CAPTURED đã được tính đúng”. Báo cáo phải tách **accepted, filtered, rejected, quarantined, pending retries**.

## 4. Giới hạn số lần, tổng thời gian và retry budget

### 4.1. `maxAttempts` khác `maxRetries`

Giả sử quy định:

~~~text
maxAttempts = 4:
  attempt #1 = lần gọi ban đầu
  attempt #2 = retry thứ 1
  attempt #3 = retry thứ 2
  attempt #4 = retry thứ 3
~~~

Khi đó:

\[
\mathrm{maxRetries}=\max(0,\mathrm{maxAttempts}-1)=3.
\]

Nếu cấu hình ghi “3 lần” nhưng không nói **đã tính lần đầu chưa**, hai team có thể tạo các hành vi khác nhau. Hợp đồng phải dùng một thuật ngữ nhất quán.

**Không retry lần thứ năm** sau khi đã thực hiện `maxAttempts=4`, dù lỗi vẫn là 503. Sau đó pipeline cần quyết định **fail, giữ nguồn chưa ACK, quarantine, gửi nhánh retry bền vững hoặc cảnh báo**, tùy yêu cầu dữ liệu.

### 4.2. Giới hạn tổng elapsed/deadline

Một operation có thể có:

- `perAttemptTimeout`: tối đa cho từng request.
- `maxAttempts`: giới hạn số lời gọi.
- `maxElapsed`: ngân sách thời gian của **toàn operation** bao gồm thời gian thực thi và chờ giữa các lần.
- `parentDeadline`: thời hạn của cả micro-batch/job/HTTP request; không được vượt.
- `retryBudget` cấp service/worker: quota số retry requests trong một khoảng thời gian.

Ví dụ một request mỗi lần timeout sau 10 giây, `maxAttempts=6` và tổng sleep 30 giây có thể vượt 90 giây; nếu SLA cho operation chỉ là 20 giây, **đếm attempts thôi chưa đủ**.

Một điều kiện vận hành thường là:

\[
T_{\mathrm{spent}}+T_{\mathrm{nextWait}}+
T_{\mathrm{minNextAttempt}}\le T_{\mathrm{deadline}}.
\]

Nếu không còn đủ thời gian cho **một lần thử có ý nghĩa**, dừng hoặc chuyển sang cơ chế xử lý tiếp theo, không ngủ vượt deadline rồi lại gửi request thất bại.

### 4.3. Monotonic clock và thời hạn tuyệt đối

Trong ứng dụng thực:

- Đo **thời gian trôi qua** bằng nguồn monotonic như `System.nanoTime()`, không lấy `System.currentTimeMillis()` rồi trừ bừa khi đồng hồ hệ thống có thể chỉnh.
- Dùng `Instant`/UTC khi diễn giải **ngày giờ HTTP Retry-After** hoặc lịch vận hành; chuyển sang duration không âm.
- Khi xây deadline tổng, truyền deadline từ upstream xuống những lời gọi lồng nhau để tránh mỗi tầng tự cấp thêm ngân sách.
- Mỗi lần retry phải kiểm tra **cancellation/interrupt**.
- Deadline có thể bị tiêu tốn ngay cả khi không sleep: DNS, connection, TLS, serialization và thời gian server xử lý đều tính.

### 4.4. Retry budget chống khuếch đại tải

Giả sử API A gọi B, B gọi C. Nếu mỗi tầng có `maxAttempts=4` mà không phối hợp, một yêu cầu A có thể kích hoạt tới \(4\times4=16\) requests từ B tới C; với thêm một tầng, về lý thuyết có thể tăng tới \(4^3=64\) attempts ở lá cho một yêu cầu ban đầu trong tình huống retry lồng nhau phù hợp.

Đây là **retry amplification**. Khi C đang quá tải, các retries có thể làm nó hồi phục chậm hơn.

Biện pháp:

- Chọn **một tầng chịu trách nhiệm retry** cho từng failure mode nếu có thể.
- Truyền deadline từ tầng trên xuống tầng dưới.
- Giới hạn **retry token budget** trên tổng số request của service, không chỉ từng operation.
- Không retry ở cả client library, HTTP gateway và job scheduler một cách độc lập mà không biết nhau.
- Đếm attempts/thành công/thất bại **theo từng tầng** để tìm nguyên nhân tăng tải.

## 5. Exponential backoff có trần

### 5.1. Trì hoãn tăng theo số lần thất bại

Với base delay \(B>0\), multiplier \(m>1\), cap \(C\), lần thất bại thứ \(n\) (bắt đầu từ 1), khoảng đợi *chưa thêm jitter* là:

\[
D_n=\min\left(C,\ Bm^{n-1}\right).
\]

Với `B=200ms`, `m=2`, `C=1600ms`:

| Thất bại thứ n | Backoff thô | Backoff có trần |
| ---: | ---: | ---: |
| 1 | 200 ms | 200 ms |
| 2 | 400 ms | 400 ms |
| 3 | 800 ms | 800 ms |
| 4 | 1600 ms | 1600 ms |
| 5 | 3200 ms | 1600 ms |
| 6 | 6400 ms | 1600 ms |

Nếu `maxAttempts=4`, sau attempt 4 **không sleep để thử lần 5**: có ba khoảng đợi tối đa. Công thức trên mô tả quy luật thời gian nhưng thực tế vẫn bị **attempt limit, deadline và retry budget** chi phối.

### 5.2. Vì sao không retry ngay?

Trong tình huống 10.000 workers cùng gặp `503`, retry tức thì có thể:

- Tạo spike request mới trước khi server dọn hàng đợi.
- Tăng CPU và lock contention của dependency.
- Làm mạng/sink queue đầy hơn.
- Kích hoạt lại timeout, gây **positive feedback loop**.
- Kéo dài thời gian hồi phục và làm source lag tăng.

Backoff cho dependency **cơ hội hồi phục** và giảm tải trong thời gian lỗi. Nhưng backoff **không tự đủ** nếu tất cả workers chờ chính xác cùng một lịch; cần **jitter**.

### 5.3. Tránh overflow trong công thức

Không tính `base * (1L << attempt)` với attempt tùy ý vì có thể **tràn `long` hoặc tràn phép dịch**. Một cách an toàn hơn là nhân có kiểm tra/saturation:

~~~java
long delay = baseMs;
for (int i = 1; i < failedAttempt; i++) {
    if (delay >= capMs / 2L) {
        delay = capMs;
        break;
    }
    delay = Math.min(capMs, delay * 2L);
}
~~~

Đoạn trên áp dụng `m=2` với `baseMs>0` và `capMs>=baseMs`. Trong code Java hoàn chỉnh ở phần sau, chúng ta dùng biến thể tương đương để giới hạn thời gian mà không tràn.

**Lưu ý:** Đây mới là độ trễ mục tiêu. Thời gian sleep thực tế có thể lớn hơn do scheduler/GC; mọi deadline phải đo lại sau khi thức.

## 6. Jitter: phá đồng bộ giữa nhiều worker

### 6.1. Cùng backoff nhưng không có jitter vẫn gây thundering herd

Giả sử 1000 workers cùng fail ở mốc 10:00:00, cùng base 200ms. Nếu tất cả chọn dãy `200,400,800,...` một cách cứng nhắc, chúng sẽ retry gần như cùng lúc: 10:00:00.200, 10:00:00.600, 10:00:01.400, v.v.

**Jitter** thêm ngẫu nhiên để rải các lần thử trong một khoảng, giảm xung tải tập trung vào một điểm thời gian. Nó không làm tăng tổng capacity của sink, nhưng giúp không đồng bộ hóa retry traffic.

### 6.2. Full jitter

Với \(D_n\) là exponential backoff có cap:

\[
W_n \sim \mathrm{Uniform}(0,D_n).
\]

Nghĩa là chọn một giá trị ngẫu nhiên trong khoảng từ 0 đến \(D_n\). Nếu số ngẫu nhiên \(u\) nằm trong \([0,1)\), một cách tính integer milliseconds là:

\[
W_n=\left\lfloor u(D_n+1)\right\rfloor.
\]

Với `D=400ms`:

- `u=0.25` → `W=100ms` (với cách lấy floor).
- `u=0.50` → `W=200ms`.
- `u=0.90` → `W=360ms`.

Trong code, khi dùng `double`, số mili giây chỉ là giá trị rời rạc gần phân bố đều, phù hợp demo. Trong production dùng random source phù hợp, tránh tạo cùng một seed cố định cho mọi worker để không tái đồng bộ chúng.

**Đặc điểm:** full jitter có thể chọn **0ms**, nên không thể dựa vào mỗi lần thử nhất định phải chờ một khoảng tối thiểu. Nếu server yêu cầu minimum delay (`Retry-After`), phải tôn trọng riêng.

### 6.3. Equal jitter

Một biến thể giữ ít nhất nửa khoảng:

\[
W_n=\frac{D_n}{2}+
\mathrm{Uniform}\left(0,\frac{D_n}{2}\right).
\]

Ví dụ `D=400ms` thì `W∈[200,400]ms`. Equal jitter giảm khả năng retry quá sớm nhưng có kỳ vọng thời gian chờ lớn hơn full jitter khi cùng `D`.

Không có một lựa chọn “tốt nhất cho mọi hệ thống”: cần đo mức tải, delay, thundering herd và tính chất dependency. Full jitter thường là phương án đơn giản để mở đầu khi không có yêu cầu minimum delay riêng.

### 6.4. Decorrelated jitter

Một biến thể có trạng thái dựa trên khoảng đợi trước:

\[
W_{\mathrm{next}}
=\min\big(C,\ \mathrm{Uniform}(B,3W_{\mathrm{previous}})\big).
\]

Nó tạo nhịp retry thay đổi theo lịch sử của mỗi operation, thay vì chỉ phụ thuộc số attempt. Chi tiết clamp và phân bố cần được định nghĩa, kiểm thử để không tạo range sai khi `previous` nhỏ hoặc overflow.

Đừng trộn các thuật toán trong config mà không viết rõ: “exponential backoff with jitter” chưa cho biết **full**, **equal** hay **decorrelated**.

### 6.5. Jitter không thay được giới hạn tải

Jitter rải thời điểm thử, nhưng nếu 1 triệu requests bị lỗi và mỗi request đều retry 10 lần, tổng lưu lượng vẫn có thể quá lớn. Phải kết hợp:

- Max attempts/deadline.
- Retry budget/token bucket theo service.
- Concurrency limit/bulkhead và bounded queues.
- Circuit breaker/open/half-open khi dependency lỗi lan rộng.
- `Retry-After` và rate-limit policy.
- Autoscaling/throttle nguồn khi phù hợp.

## 7. `Retry-After`, quota và các tín hiệu điều tiết

### 7.1. Retry-After có thể là số giây hoặc ngày HTTP

Một response `429` hoặc `503` có thể cung cấp `Retry-After`:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

Nó cũng có thể là **ngày HTTP**; khi parse cần biết clock và làm tròn/giới hạn sai lệch hợp lý. Không giả định mọi API đều cung cấp đúng định dạng hoặc đúng giá trị; nếu header sai, theo policy lỗi/giới hạn an toàn đã định.

Nếu server yêu cầu chờ **ít nhất 3 giây**, không nên áp dụng full jitter rồi thử sau 100ms chỉ vì random nhỏ hơn 3000ms.

Một chính sách minh họa:

\[
W_{\mathrm{effective}}
=\max(W_{\mathrm{jitter}}, W_{\mathrm{serverMinimum}}).
\]

Với `jitter=100ms` và `Retry-After=700ms`, chờ **700ms** nếu deadline/operation budget cho phép.

### 7.2. Nếu Retry-After vượt deadline

Ví dụ operation có 500ms còn lại nhưng server yêu cầu chờ 30 giây. Đừng:

- Bỏ qua header rồi bắn lại ngay.
- Chờ 30 giây vượt SLA rồi mới phát hiện operation đã hết hạn.
- Tiếp tục giữ vô hạn event trong heap chờ.

Thay vào đó, dừng vòng retry **tại lớp hiện tại**; báo lý do rõ `DEADLINE`/`RETRY_DEFERRED` và chuyển yêu cầu sang **delayed durable queue/retry topic** nếu nghiệp vụ cho phép. Khi không có đường retry bền vững, để nguồn chưa ACK/khôi phục phù hợp và cảnh báo; không tự coi event đã được xử lý thành công.

### 7.3. Cap backoff khác cap deadline

`maxBackoff=1600ms` giới hạn **thành phần exponential+jitter**. `Retry-After=3000ms` là **minimum wait từ server**; một implementation có thể cần đợi 3000ms nếu còn budget, hoặc defer/stop nếu không đủ. **Không được cắt minimum server xuống 1600ms rồi retry trái chỉ dẫn**.

Ngược lại, nếu policy của tổ chức cấm bất kỳ wait nào vượt 2000ms trong một request đồng bộ, thì operation phải dừng/defer khi gặp `Retry-After=3000ms`, không sleep ngoài SLA.

### 7.4. Quota dùng chung ở nhiều workers

Rate limit có thể áp dụng trên **API key, tenant, region hoặc account**, không phải mỗi JVM độc lập. Nếu 100 workers có mỗi worker một token bucket riêng nhưng đều gọi chung cùng API key, tổng requests vẫn vượt quota toàn cục.

Cân nhắc:

- Shared/distributed rate limiter hoặc chia quota theo worker.
- Concurrency cap theo tenant/endpoint.
- Điều chỉnh batch size và số lookup trước khi retry.
- Cache/reference snapshot cho join để tránh gọi API với mỗi record.
- Monitoring `429Rate`, `RetryAfter`, outstanding requests và queued bytes.

## 8. Retry an toàn: idempotency và kết quả commit không rõ

### 8.1. Một timeout có thể xảy ra sau khi side effect đã thành công

Giả sử consumer gửi lệnh ghi một event E03 (+70000 VND) tới sink:

~~~text
Attempt 1:
    client -> sink: record E03 / 70000
    sink: COMMIT thành công
    response: mất hoặc client timeout

Client nghĩ "thất bại":
    retry cùng operation
~~~

Nếu sink xử lý bằng `total += 70000` thiếu idempotency, E03 có thể được cộng hai lần. Retry có giới hạn và jitter **không sửa được lỗi nhân tiền**.

**Bài học:** trả về timeout/503 không phải bằng chứng “không có hiệu ứng”.

### 8.2. Giữ ID ổn định qua mọi attempt

Khi retry cùng một business operation:

- Giữ **`operationId/eventId`** ổn định.
- Giữ payload đã canonical hóa; nếu payload khác cùng ID, báo conflict hoặc áp dụng revision semantics được định nghĩa.
- Không tạo một random UUID mới trong mỗi retry rồi trông chờ sink dedup.
- Nếu sink dùng idempotency ledger, kiểm tra ledger còn trong retention horizon của retries/replay.
- Nếu gọi API ngoài, xác minh server **thực sự hỗ trợ** idempotency key và phạm vi/TTL của nó.

Một request có thể được gửi lại nhiều lần nhưng effect cuối vẫn chỉ **một** nếu có transaction/unique key/conditional upsert phù hợp.

### 8.3. Ghi canonical event trước, aggregate có kiểm soát

Một pattern với DB giao dịch:

~~~text
BEGIN TRANSACTION
  INSERT INTO canonical_events(namespace, eventId, fingerprint, payload)
      ON CONFLICT: so sánh fingerprint và bỏ duplicate

  IF là event mới:
      UPDATE aggregate_by_account_minute
      SET count = count + 1,
          totalVnd = totalVnd + amountVnd

  IF conflict cùng ID khác payload:
      ROLLBACK và route conflict

COMMIT TRANSACTION
Sau durable commit:
  commit source progress / ACK
~~~

**Dedup marker và cập nhật aggregate phải cùng ranh giới transaction** nếu dùng cách này. Nếu đánh dấu ID xong rồi crash trước khi cộng tiền, replay thấy ID cũ và có thể **bỏ mất** đóng góp. Nếu cộng tiền trước rồi mới đánh dấu ID và crash, replay có thể **cộng hai lần**.

### 8.4. Retry với UPDATE/DELETE hoặc temporal data

Một payment `P1` có `revision=1, amount=100000` và `revision=2, amount=80000`. Nếu revision 2 là **snapshot thay thế**, phải rút 100000 rồi cộng 80000, không tính hai revision như hai khoản thu độc lập.

- Delivery lặp cùng `(paymentId,revision)` phải idempotent.
- Revision mới phải được xử lý theo before/after và ordering policy.
- Nếu correction đổi account/window, có thể chạm **hai group keys**; một per-key atomic merge không đủ cho transaction nhiều key.
- Retry rev1 đến muộn sau rev2 không được ghi đè rev2 chỉ vì attempt đến sau.
- Join enrichment có thể thay đổi nếu tra `latest`; pin reference version hoặc temporal/as-of policy để replay xác định.

### 8.5. Idempotency cũng cần ở ranh giới publish

Với aggregate output:

~~~text
UPSERT:
    key=(accountId, minuteStartUtc)
    value=(count, totalVnd, outputRevision)
~~~

Retry cùng revision không nên sinh thêm một dòng “tổng mới”. Consumer phải **thay thế** kết quả theo revision, không cộng các revision như các khoản thu.

Với delta:

~~~text
changeId=C101
key=A@10:00
delta=+70000
~~~

Phải áp dụng `changeId=C101` **một lần**, kể cả producer gửi lại sau timeout.

### 8.6. Phân biệt retries và business compensation

Retry là thực hiện lại **cùng operation** sau lỗi tạm. **Compensation** là một nghiệp vụ mới được định danh để đảo hoặc sửa một effect đã commit; nó cần business key/version riêng.

Không dùng “retry” để tùy tiện phát một sự kiện hoàn tiền mới khi request gửi báo cáo timeout. Khi external effect không thể bảo đảm idempotency, phải dùng reconciliation/manual review hoặc một cơ chế giao dịch/bù đúng hợp đồng.

## 9. Thuật toán retry theo chính sách có thể kiểm chứng

### 9.1. Luồng xử lý

~~~mermaid
flowchart TB
    A["Nhận operation + stable ID + deadline"] --> B{"Budget/cancellation còn hợp lệ?"}
    B -->|Không| Z["Dừng / defer / error route"]
    B -->|Có| C["Thực hiện một attempt"]
    C --> D{"Thành công?"}
    D -->|Có| S["Ghi nhận thành công, commit effect/progress"]
    D -->|Không| E{"Lỗi được phân loại retryable?"}
    E -->|Không| F["Fail nhanh, quarantine/escalate"]
    E -->|Có| G{"Còn attempt và elapsed budget?"}
    G -->|Không| Z
    G -->|Có| H["Tính capped backoff + jitter"]
    H --> I["Áp Retry-After minimum + kiểm tra deadline"]
    I --> J{"Còn đủ thời gian?"}
    J -->|Không| Z
    J -->|Có| K["Sleep có cancellation, rồi thử lại"]
    K --> B
~~~

### 9.2. Pseudocode chuẩn

~~~text
operationId = stableBusinessOperationId
attempts = 0
deadline = monotonicStart + maxElapsed

while attempts < maxAttempts:
    if cancelled or deadline exceeded:
        stop(DEADLINE_OR_CANCELLED)

    attempts += 1
    result = callWithTimeoutAndSameOperationId()

    if success(result):
        return SUCCESS

    if not retryable(result):
        stop(NON_RETRYABLE)

    if attempts == maxAttempts:
        stop(ATTEMPT_LIMIT)

    jitter = fullJitter(cappedExponential(attempts))
    serverMin = parseRetryAfterOrZero(result)
    wait = max(jitter, serverMin)

    if wait + minimumNextAttemptTime > remainingBudget:
        stop(DEADLINE)

    waitInterruptibly(wait)
~~~

Trong thực tế cần quản lý exception/transport outcome. **Không catch `InterruptedException` rồi nuốt**, không retry exception phân loại unknown một cách mù quáng, và không commit offset nếu thao tác nghiệp vụ chưa hoàn tất.

### 9.3. Các stop reasons cần tách

| Stop reason | Giải thích | Hành động tiếp |
| --- | --- | --- |
| `SUCCESS` | Đã nhận xác nhận thành công hợp lệ | Ghi metric, checkpoint/ACK đúng phạm vi |
| `NON_RETRYABLE` | Lỗi dữ liệu/contract/permission không phù hợp retry | Quarantine/alert |
| `ATTEMPT_LIMIT` | Đã gọi đủ số lần cho phép | Defer bền vững, fail hoặc escalte |
| `DEADLINE` | Không còn thời gian cho attempt tiếp theo | Trả upstream/queue deferred |
| `CANCELLED` | Job shutdown hoặc task bị hủy | Dừng, giữ trạng thái nguồn phù hợp |
| `RETRY_BUDGET` | Quota retries cấp worker/service đã hết | Ngừng tạo tải bổ sung |
| `CIRCUIT_OPEN` | Dependency được bảo vệ khỏi làn sóng request | Fail fast/defer có kiểm soát |
| `UNKNOWN_COMMIT` | Không thể xác định side effect | Query/reconcile cùng ID trước retry |

Không gộp mọi lý do vào một `IOException` chung rồi tự động retry vô hạn vì dashboard sẽ không biết hệ đang hỏng chỗ nào.


## 10. Java 17: retry policy với exponential full jitter và deadline

### 10.1. Hợp đồng của chương trình minh họa

Ví dụ tự chứa trong **một tệp `BoundedRetryExample.java`**, yêu cầu Java 17. Nó dùng:

- `Policy(maxAttempts=4, baseDelayMs=200, capDelayMs=1600, maxElapsedMs=3000)`.
- Phân loại `200..299` là thành công; `429`, `502`, `503`, `504` là các trạng thái có thể retry **trong mô hình này**; 400 không retry.
- Full jitter sử dụng một nguồn số giả **cố định, kiểm thử được**: không dựa vào lịch scheduling hay seed random của JVM.
- `VirtualClock` tích lũy thời gian **ngủ giả**, không gọi `Thread.sleep()`; do đó ví dụ chạy nhanh và có output định trước.
- `Retry-After` được mô hình hóa bằng `retryAfterMs` như **minimum wait**.
- Một fake sink giữ `operationId` để minh họa ghi thành công nhưng phản hồi từ gateway lại là **503 giả lập**; retry cùng ID không tạo effect lần hai.

Giới hạn minh bạch:

1. Ví dụ **không đo thời gian chạy thật của request**; ở production phải dùng monotonic deadline và tính cả request duration.
2. Chưa xử lý parse HTTP-date `Retry-After`, DNS/connection timeout, hệ thống hủy job hoặc exception hierarchy của một HTTP client cụ thể.
3. Không có broker, DB bền vững hay phân tán giữa JVM; `HashMap` của fake sink **không phải** idempotency ledger production.
4. Không kiểm chứng trạng thái giao dịch ở server thật; nó chỉ minh họa vấn đề **kết quả commit không xác định**.
5. Khi request thực sự tạo effect tài chính, idempotency key/transaction phải do **server/sink** bảo vệ, không chỉ client tự nhớ ID đã gửi.

### 10.2. Code hoàn chỉnh

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.function.Supplier;

public class BoundedRetryExample {

    record Policy(
        int maxAttempts,
        long baseDelayMs,
        long capDelayMs,
        long maxElapsedMs
    ) {
        Policy {
            if (maxAttempts < 1
                    || baseDelayMs <= 0L
                    || capDelayMs < baseDelayMs
                    || maxElapsedMs <= 0L) {
                throw new IllegalArgumentException(
                    "Invalid retry policy"
                );
            }
        }
    }

    record Response(int status, long retryAfterMs) {
        Response {
            if (status < 100 || status > 599
                    || retryAfterMs < 0L) {
                throw new IllegalArgumentException(
                    "Invalid response"
                );
            }
        }
    }

    enum StopReason {
        SUCCESS, NON_RETRYABLE, ATTEMPT_LIMIT, DEADLINE
    }

    record Result(
        Response lastResponse,
        int attempts,
        StopReason reason,
        List<Long> delaysMs
    ) {
        Result {
            delaysMs = List.copyOf(delaysMs);
        }
    }

    // Một abstraction nhỏ để test không phải chờ thật.
    interface ClockAndSleeper {
        long nowMs();
        void sleepMs(long delayMs) throws InterruptedException;
    }

    static final class VirtualClock
        implements ClockAndSleeper {

        private long currentMs;

        @Override
        public long nowMs() {
            return currentMs;
        }

        @Override
        public void sleepMs(long delayMs) {
            if (delayMs < 0L) {
                throw new IllegalArgumentException(
                    "Negative sleep"
                );
            }
            currentMs = Math.addExact(currentMs, delayMs);
        }
    }

    interface FractionSource {
        double nextFraction();
    }

    // Các giá trị 0..1 cố định giúp kiểm chứng delay.
    static final class FixedFractions
        implements FractionSource {

        private final double[] samples;
        private int cursor;

        FixedFractions(double... samples) {
            this.samples = samples.clone();
            for (double sample : this.samples) {
                if (!Double.isFinite(sample)
                        || sample < 0.0
                        || sample >= 1.0) {
                    throw new IllegalArgumentException(
                        "Fraction must be in [0,1)"
                    );
                }
            }
        }

        @Override
        public double nextFraction() {
            if (cursor >= samples.length) {
                throw new IllegalStateException(
                    "No remaining test fractions"
                );
            }
            return samples[cursor++];
        }
    }

    static final class RetryEngine {
        private final Policy policy;
        private final ClockAndSleeper clock;
        private final FractionSource random;

        RetryEngine(
            Policy policy,
            ClockAndSleeper clock,
            FractionSource random
        ) {
            this.policy = policy;
            this.clock = clock;
            this.random = random;
        }

        private static boolean successful(int status) {
            return status >= 200 && status <= 299;
        }

        private static boolean retryable(int status) {
            return status == 429
                || status == 502
                || status == 503
                || status == 504;
        }

        // failedAttempt=1 => base;
        // tránh nhân quá trần và overflow trong ví dụ.
        private long cappedExponential(int failedAttempt) {
            long delay = policy.baseDelayMs();
            for (int i = 1; i < failedAttempt; i++) {
                if (delay >= policy.capDelayMs() / 2L) {
                    return policy.capDelayMs();
                }
                delay = Math.min(
                    policy.capDelayMs(), delay * 2L
                );
            }
            return delay;
        }

        private long fullJitter(long capMs) {
            double fraction = random.nextFraction();

            // Chọn số nguyên gần-uniform trong [0, capMs].
            // Mô hình demo sử dụng cỡ milliseconds nhỏ.
            return (long) Math.floor(
                fraction * (capMs + 1.0)
            );
        }

        Result execute(Supplier<Response> operation)
            throws InterruptedException {

            long startedAt = clock.nowMs();
            List<Long> delays = new ArrayList<>();
            Response last = null;
            int attempts = 0;

            while (true) {
                if (Thread.currentThread().isInterrupted()) {
                    throw new InterruptedException(
                        "Retry cancelled"
                    );
                }

                // Deadline toàn operation, không chỉ riêng sleep.
                if (attempts > 0
                        && clock.nowMs() - startedAt
                            >= policy.maxElapsedMs()) {
                    return new Result(
                        last, attempts,
                        StopReason.DEADLINE, delays
                    );
                }

                attempts++;
                last = operation.get();

                if (successful(last.status())) {
                    return new Result(
                        last, attempts,
                        StopReason.SUCCESS, delays
                    );
                }

                if (!retryable(last.status())) {
                    return new Result(
                        last, attempts,
                        StopReason.NON_RETRYABLE, delays
                    );
                }

                if (attempts >= policy.maxAttempts()) {
                    return new Result(
                        last, attempts,
                        StopReason.ATTEMPT_LIMIT, delays
                    );
                }

                long exponential = cappedExponential(
                    attempts
                );
                long jitter = fullJitter(exponential);

                // Retry-After là minimum wait từ server.
                long delay = Math.max(
                    jitter, last.retryAfterMs()
                );

                long elapsed = clock.nowMs() - startedAt;
                long remaining =
                    policy.maxElapsedMs() - elapsed;

                // Cần còn thời gian > 0 cho lần gọi sau.
                if (remaining <= 0L || delay >= remaining) {
                    return new Result(
                        last, attempts,
                        StopReason.DEADLINE, delays
                    );
                }

                // Với clock thật: sleep có thể bị interrupt
                // và phải kiểm tra lại deadline sau khi dậy.
                clock.sleepMs(delay);
                delays.add(delay);
            }
        }
    }

    static Supplier<Response> scripted(
        Response... responses
    ) {
        Queue<Response> pending = new ArrayDeque<>(
            List.of(responses)
        );

        return () -> {
            if (pending.isEmpty()) {
                throw new IllegalStateException(
                    "No more scripted responses"
                );
            }
            return pending.remove();
        };
    }

    // Fake gateway minh họa: lần đầu sink ĐÃ commit
    // nhưng client chỉ thấy 503. Lần 2 dùng cùng ID.
    static final class FakeIdempotentSink {
        private final Map<String, Long> byOperationId =
            new HashMap<>();
        private int requests;

        Response apply(
            String stableOperationId,
            long amountVnd
        ) {
            requests++;
            Long before = byOperationId.putIfAbsent(
                stableOperationId, amountVnd
            );
            if (before != null
                    && before.longValue() != amountVnd) {
                throw new IllegalStateException(
                    "Conflicting operation ID"
                );
            }

            // Mô phỏng response lỗi sau khi commit.
            return new Response(requests == 1 ? 503 : 200, 0);
        }

        long appliedCount() {
            return byOperationId.size();
        }

        long totalVnd() {
            return byOperationId.values().stream()
                .reduce(0L, Math::addExact);
        }
    }

    static void require(boolean condition, String name) {
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    public static void main(String[] args)
        throws InterruptedException {

        Policy policy = new Policy(
            4, 200L, 1_600L, 3_000L
        );

        // 503 -> 503 -> 200.
        // full jitter: 200*0.5 ~=100;
        //              400*0.25 ~=100.
        Result transientResult = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions(0.50, 0.25)
        ).execute(scripted(
            new Response(503, 0),
            new Response(503, 0),
            new Response(200, 0)
        ));

        require(
            transientResult.reason() == StopReason.SUCCESS
                && transientResult.attempts() == 3
                && transientResult.delaysMs().equals(
                    List.of(100L, 100L)
                ),
            "Transient recovery"
        );

        // HTTP 400: không retry.
        Result permanent = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions()
        ).execute(scripted(
            new Response(400, 0)
        ));

        require(
            permanent.reason() == StopReason.NON_RETRYABLE
                && permanent.attempts() == 1
                && permanent.delaysMs().isEmpty(),
            "Permanent failure"
        );

        // 429 yêu cầu ít nhất 700ms:
        // jitter=100ms nên effective delay=700ms.
        Result rateLimit = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions(0.50)
        ).execute(scripted(
            new Response(429, 700),
            new Response(200, 0)
        ));

        require(
            rateLimit.reason() == StopReason.SUCCESS
                && rateLimit.attempts() == 2
                && rateLimit.delaysMs().equals(
                    List.of(700L)
                ),
            "Retry-After minimum"
        );

        // 503 kéo dài: tối đa 4 attempts, 3 lần sleep.
        Result exhausted = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions(0.50, 0.50, 0.50)
        ).execute(scripted(
            new Response(503, 0),
            new Response(503, 0),
            new Response(503, 0),
            new Response(503, 0)
        ));

        require(
            exhausted.reason() == StopReason.ATTEMPT_LIMIT
                && exhausted.attempts() == 4
                && exhausted.delaysMs().equals(
                    List.of(100L, 200L, 400L)
                ),
            "Attempt limit"
        );

        // Retry-After > tổng deadline còn lại:
        // không sleep/truy vấn tiếp.
        Result deadline = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions(0.50)
        ).execute(scripted(
            new Response(429, 3_500L)
        ));

        require(
            deadline.reason() == StopReason.DEADLINE
                && deadline.attempts() == 1
                && deadline.delaysMs().isEmpty(),
            "Deadline"
        );

        // Request đầu: sink đã lưu E03 nhưng client thấy 503.
        // Request tiếp theo: VẪN dùng ID E03, chỉ 1 effect.
        FakeIdempotentSink sink = new FakeIdempotentSink();
        Result ambiguous = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions(0.50)
        ).execute(
            () -> sink.apply("E03", 70_000L)
        );

        require(
            ambiguous.reason() == StopReason.SUCCESS
                && ambiguous.attempts() == 2
                && sink.appliedCount() == 1L
                && sink.totalVnd() == 70_000L,
            "Idempotent retry"
        );

        System.out.printf(
            "TRANSIENT attempts=%d delays=%s status=%d%n",
            transientResult.attempts(),
            transientResult.delaysMs(),
            transientResult.lastResponse().status()
        );
        System.out.printf(
            "PERMANENT attempts=%d delays=%s status=%d%n",
            permanent.attempts(),
            permanent.delaysMs(),
            permanent.lastResponse().status()
        );
        System.out.printf(
            "RATE_LIMIT attempts=%d delays=%s status=%d%n",
            rateLimit.attempts(),
            rateLimit.delaysMs(),
            rateLimit.lastResponse().status()
        );
        System.out.printf(
            "EXHAUSTED attempts=%d delays=%s status=%d%n",
            exhausted.attempts(),
            exhausted.delaysMs(),
            exhausted.lastResponse().status()
        );
        System.out.printf(
            "DEADLINE attempts=%d delays=%s%n",
            deadline.attempts(), deadline.delaysMs()
        );
        System.out.printf(
            "IDEMPOTENT attempts=%d applied=%d sumVnd=%d%n",
            ambiguous.attempts(),
            sink.appliedCount(), sink.totalVnd()
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Lưu tệp Java theo tên class:

~~~text
BoundedRetryExample.java
~~~

Sau đó có thể biên dịch/chạy trong một môi trường Java 17 riêng:

~~~text
javac BoundedRetryExample.java
java BoundedRetryExample
~~~

Kết quả **dự kiến** dựa trên những fractions cố định và đồng hồ giả:

~~~text
TRANSIENT attempts=3 delays=[100, 100] status=200
PERMANENT attempts=1 delays=[] status=400
RATE_LIMIT attempts=2 delays=[700] status=200
EXHAUSTED attempts=4 delays=[100, 200, 400] status=503
DEADLINE attempts=1 delays=[]
IDEMPOTENT attempts=2 applied=1 sumVnd=70000
RECONCILIATION=PASS
~~~

### 10.3. Điều gì làm ví dụ có tính xác định?

- `FixedFractions(0.5,0.25)` là nguồn mẫu kiểm thử, không phải RNG để triển khai thật.
- `VirtualClock` tính tổng **milliseconds đã sleep**; không chờ wall-clock nên không bị scheduler làm lệch expected values.
- `Result` ghi `attempts`, `stopReason` và danh sách `delaysMs`; không chỉ trả boolean thành công/thất bại.
- Sau attempt không được retry hoặc đã chạm maxAttempts, engine **không sleep thừa**.
- `Retry-After=700ms` được coi là minimum nên 100ms jitter được nâng thành 700ms.
- `Retry-After=3500ms` lớn hơn deadline 3000ms nên **dừng trước lần sleep tiếp theo**.
- Fake sink dùng **stable operation ID E03** nên dù request được gửi hai lần thì `appliedCount=1`.

Chỉ nên dùng một seed cố định/ngẫu nhiên giả cho **test**. Trong production, các workers phải có **nguồn jitter không đồng bộ hóa cùng một lịch**, và clock dùng để đo elapsed nên là monotonic.

### 10.4. Những phần cố ý không đưa vào ví dụ

Một client production cần thêm:

- **Timeout từng attempt**, connection/read timeout phù hợp deadline.
- **Cancellation token** và propagation của `InterruptedException`.
- `IOException`/HTTP error classifier theo **API contract**; transport có thể thất bại trước hoặc sau commit.
- HTTP `Retry-After` parser cho số giây hoặc ngày HTTP; validate và guard overflow.
- Retry budget cấp service, circuit breaker và rate limiter dùng chung.
- Correlation ID, stable idempotency key, traces và metric theo attempt.
- Ghi nguồn/offset/checkpoint/sink với cơ chế durable và transactional phù hợp.
- Chính sách xử lý khi hết attempts, hết deadline hoặc lâu hơn retention của nguồn.
- Cách tránh deadline overflow khi lấy `System.nanoTime()`, kiểm tra thời gian trôi qua thay vì so tùy ý clock từ hai máy.

**Không được thay `VirtualClock` bằng `Thread.sleep` trong cùng code rồi kết luận nó xử lý được mọi trường hợp production.** Hạ tầng thực cần tests có tiêm lỗi trước/sau commit, tải cao và restart nhiều process.

## 11. Diễn giải các ca kiểm thử và những quyết định cần nhớ

### 11.1. Thành công sau hai lỗi 503

Ở ca `TRANSIENT`:

~~~text
Attempt 1: 503
  exponential cap=200ms
  fraction=0.50 -> sleep=100ms

Attempt 2: 503
  exponential cap=400ms
  fraction=0.25 -> sleep=100ms

Attempt 3: 200
  stop SUCCESS
~~~

Có **3 attempts**, trong đó **2 retries**, thời gian sleep giả lập **200ms**. Không có sleep sau response 200.

### 11.2. HTTP 400: fail fast

Ở ca `PERMANENT`, response 400 không thuộc tập retryable của ví dụ. Engine dừng ngay **sau một attempt**. Nếu đó là schema sai của event tài chính, bước tiếp theo là **quarantine và báo lỗi dữ liệu**, không đánh dấu một CAPTURED hợp lệ đã ghi thành công vào sink.

### 11.3. HTTP 429 với Retry-After

Ở ca `RATE_LIMIT`, jitter chọn 100ms nhưng server yêu cầu ít nhất 700ms, nên client đợi **700ms**. Đợi đúng minimum không đảm bảo quota sẽ đủ cho mọi worker cùng lúc; còn cần **rate limiter và concurrency cap**.

### 11.4. Cạn số lần

Ở ca `EXHAUSTED`, lần thất bại thứ tư làm dừng ngay. Ba khoảng sleep là **100, 200, 400ms**, tổng **700ms**. Stop reason là `ATTEMPT_LIMIT`, không phải SUCCESS.

Một batch/stream worker không nên nuốt kết quả này rồi **ACK source như đã ghi**. Phải giữ nguồn có thể replay, đưa sang nhánh deferred/durable retry hoặc chuyển tuyến lỗi theo hợp đồng.

### 11.5. Deadline và server minimum delay

Ở ca `DEADLINE`, response 429 yêu cầu chờ 3500ms, nhưng operation chỉ cho tối đa 3000ms. Engine không thể thực hiện một lần retry khác **trong deadline**, nên dừng với `DEADLINE`.

Điểm quan trọng là **không** cắt 3500ms xuống maxBackoff 1600ms rồi gửi lại sớm trái server minimum.

### 11.6. Ghi thành công nhưng phản hồi bị lỗi

Ở ca `IDEMPOTENT`, fake sink ghi E03 ở lần gọi đầu, sau đó trả 503 mô phỏng phía client **không biết một commit đã diễn ra**. Lần gọi sau dùng **cùng E03**, nên ghi nhận một effect duy nhất.

Mã này chứng minh ngữ nghĩa **idempotency theo operation ID trong mô hình**, không chứng minh độ bền qua crash JVM thật. Trong production cần unique key hoặc transaction ở sink, retention ledger và kiểm thử duplicate đồng thời giữa nhiều workers.

### 11.7. Cơ chế retry không tự tạo đúng nghiệp vụ

Giả sử có 5 CAPTURED hợp lệ và tổng 240000 VND trong bài toán mục 2. Retry được lập lịch tốt đến đâu thì KPI vẫn sai nếu:

- Cùng eventId bị cộng thêm khi response thất lạc.
- Dedup marker được commit trước aggregate state rồi process crash.
- Retry đọc lại bảng tham chiếu `latest` nên gán sai phân khúc.
- Source event time bị thay bằng processing time khi nhận lại.
- Một correction snapshot được cộng như một sự kiện CAPTURED mới.
- Chỉ một phần output partitions được publish.
- HTTP timeout sau commit bị coi là chắc chắn rollback.

**Retry là cơ chế độ tin cậy/liveness. Tính đúng kết quả cần thêm hợp đồng dữ liệu, idempotency, state/checkpoint và đối soát.**


## 12. Retry trong batch, micro-batch và streaming

### 12.1. Ba phạm vi retry dễ bị nhầm

| Phạm vi | Ví dụ | Điều có thể được chạy lại |
| --- | --- | --- |
| **Một I/O operation** | Gọi HTTP enrichment hoặc sink cho E03 | Cùng request/operation ID |
| **Một chunk/micro-batch** | Ghi 1000 records rồi checkpoint | Có thể replay **toàn bộ chunk** |
| **Một job/partition** | Worker chết sau xử lý file part-02 | Một source partition hoặc run attempt |

Ví dụ nếu batch gồm E01..E03 đã được ghi sink nhưng crash trước checkpoint của **toàn micro-batch**, khi chạy lại có thể gặp **cả E01, E02, E03**, không chỉ record cuối.

Retry trong client **và** retry lại micro-batch **và** retry task của scheduler có thể chồng lên nhau. Cần phân bổ deadline và idempotency ở **đúng đơn vị effect**.

### 12.2. Batch: staging, attempt ID và commit winner

Với immutable source snapshot `S100` và run `R42`:

~~~text
Input partition P02
  attempt A:
      compute aggregate
      write staging/R42/P02-A
      crash trước coordinator commit

  attempt B:
      recompute cùng source cut
      write staging/R42/P02-B
      success

Coordinator:
  validate source position, row count, digest, rule version
  accept ONE committed attempt cho P02
  publish report manifest sau khi đủ mọi input partitions
~~~

Nếu reducer merge **cả hai partial summaries** từ attempts A và B, nó có thể **nhân đôi count/sum** dù từng attempt đúng. Một commit protocol phải phân biệt:

- **Retry của cùng task:** cùng source partition và logical result.
- **Một partition dữ liệu khác:** đóng góp độc lập cần merge.
- **Backfill có phiên bản quy tắc mới:** một output version khác, không tự cộng vào snapshot cũ.
- **Business correction:** rút trước/cộng sau theo revision, không chỉ append một event mới.

Nếu job đã đạt **deadline**, có thể dừng run hiện tại và để scheduler retry ở một **run/epoch mới có kiểm soát**. Không để stale worker của run cũ tiếp tục publish sau khi run mới đã thắng.

### 12.3. Micro-batch: state xuyên lô và replay tại checkpoint

Một micro-batch có thể chứa nhiều source partitions, nhiều GroupKeys và events thuộc nhiều phút **event time**. Khi retry:

1. Khôi phục source positions đã commit.
2. Khôi phục state/dedup/window timers phù hợp checkpoint.
3. Reprocess các records chưa được commit.
4. Dùng sink transaction/upsert/change IDs để không nhân output.
5. Đối soát số accepted/duplicate/error và count/sum theo key.

**Kết thúc một micro-batch không đồng nghĩa cửa sổ event-time đã chốt.** Một event muộn có thể cập nhật window trước đó; retry một delivery lặp không được coi là event nghiệp vụ mới chỉ vì nó đến ở batch sau.

### 12.4. Streaming at-least-once: ACK đúng ranh giới

Giả sử source có offsets 10, 11, 12 cùng partition; offset 11 ghi sink thất bại, offset 12 xử lý xong. Không được commit một position nói rằng **mọi record tới offset 12 đã hoàn tất** nếu 11 còn lỗ hổng.

Với asynchronous processing, cần:

- Theo dõi **highest contiguous completed offset** của mỗi partition.
- Không ACK các khoảng trống chưa có effect bền vững.
- Với stream engine, dùng checkpoint/source-progress semantics chính thức thay vì tự cộng số offset.
- Khi lỗi, quyết định có pause partition, retry deferred hay route quarantine theo hợp đồng.

Khi nhiều partitions cùng ghi vào một sink, **offset riêng của từng partition** không đủ chứng minh sink đã commit toàn bộ một snapshot; cần output version/run manifest hoặc giao thức transaction.

### 12.5. Không buộc một partition “nghẽn” vô hạn

Một poison record ở offset 11 có thể **chặn mọi offset sau nó** nếu hệ yêu cầu thứ tự trong partition. Retry vô hạn tại một record không tạo tiến triển.

Giải pháp phải có điều kiện rõ:

- Retry tạm thời **hữu hạn** với backoff/jitter.
- Sau đó pause và cảnh báo, hoặc chuyển sang **durable retry topic/quarantine** cùng metadata nguồn.
- Chỉ ACK khi việc chuyển tuyến đã được **commit bền vững** và chính sách nghiệp vụ cho phép.
- Với dữ liệu tài chính hợp lệ nhưng sink đang sập, thường nên **giữ khả năng replay/durable retry** thay vì bỏ bản ghi.
- Có quy trình reprocess và reconciliation để không biến DLQ thành nơi dữ liệu bị bỏ quên.

Một retry topic có thời hạn delay không có nghĩa dữ liệu tự động được xử lý đúng: bản ghi còn cần ID, version, số attempts, nextDueTime và retention tương thích.

### 12.6. Thiết kế retry cho join và enrichment

Khi join fact với dimension qua remote API:

- **Pin reference snapshot** hoặc as-of join theo event time khi cần tái lập báo cáo.
- Không để attempt thứ nhất tra dimension version v1, lần thứ hai tra v2 rồi coi hai output là cùng effect nếu không có contract.
- Batch/cache lookup theo key và version khi phù hợp để giảm QPS.
- Tách lỗi “dimension key không tồn tại” khỏi lỗi “service dimension 503”; retry cái sau có thể hợp lý, cái trước có thể là dữ liệu sai hoặc chưa đồng bộ, tùy SLA.
- Dùng retry budget và circuit breaker vì mỗi fact có thể kích hoạt nhiều lookups.
- Nếu join làm fan-out một fact thành N outputs, mỗi child output cần **ID ổn định** khi replay, ví dụ `(sourceEventId, joinedEntityId, ruleVersion)`.

### 12.7. Session window và retry sau watermark

Một event hợp lệ đến muộn có thể **gộp hai phiên** trong session window. Đó là correction dữ liệu, không phải “delivery retry”; nhưng một retry của event cầu nối có thể làm thuật toán merge được gọi lại.

Stateful operator cần:

- Dedup ID và revision của event.
- Mergeable session state, start/end, timer và retention.
- Changelog/retraction cho các phiên cũ nếu đã publish.
- Upsert output mới theo revision/change ID ổn định.
- Checkpoint state, source position và sink effect cùng ranh giới khôi phục hợp lệ.

Watermark chỉ hỗ trợ quyết định tiến triển event time/retention, **không tự cung cấp idempotency**.

## 13. Retry trong xử lý phân tán

### 13.1. Mỗi tầng retry có thể khuếch đại số request

Một hệ có worker, HTTP client library, proxy và orchestrator. Nếu cả bốn tầng đều có retry mặc định, một lỗi dependency có thể kích hoạt một lượng requests lớn hơn tưởng tượng.

Ví dụ mô hình hóa:

~~~text
Scheduler:    3 attempts / task
Worker:       3 attempts / I/O unit
HTTP client:  3 attempts / request
=> tối đa 3 * 3 * 3 = 27 lời gọi ở downstream
   cho một logical operation trong điều kiện phù hợp.
~~~

Đây là **upper-bound minh họa cho retry lồng nhau**, không phải mọi job luôn tạo 27 calls. Mục tiêu là xác định **ai chịu trách nhiệm retry ở tầng nào** và đặt shared retry budget.

Nếu gateway cũng tự retry mà client không biết, tổng attempts còn tăng. Hãy đo attempts tại **actual dependency** chứ không chỉ số vòng lặp trong worker.

### 13.2. Đồng bộ retry là một failure mode riêng

Khi 10.000 workers cùng nhìn thấy dependency 503:

~~~text
Không jitter:
    tất cả retry sau 200ms
    tất cả retry sau thêm 400ms
    tất cả retry sau thêm 800ms

Có full jitter:
    worker A:  30ms,  75ms, 700ms
    worker B: 150ms, 120ms, 280ms
    worker C:  90ms, 330ms, 450ms
~~~

Dãy có jitter chỉ là ví dụ về phân tán thời điểm, không phải kết quả RNG cố định. Cần thêm **rate limiter và concurrency limit** vì tổng số requests vẫn có thể vượt khả năng sink.

### 13.3. Rebalance, stale worker và fencing

Khi partition đổi owner, worker cũ có thể đang trong **sleep trước retry**. Nếu worker mới đã được giao partition mà worker cũ tỉnh dậy rồi tiếp tục ghi sink, cả hai có thể phát một effect.

Cần:

1. Cancellation tín hiệu cho worker cũ và **đánh thức** các waits có thể interrupt.
2. Source partition ownership/epoch rõ ràng.
3. Sink idempotency hoặc **fencing token** để writer cũ không thể commit ở epoch không hợp lệ.
4. Restore keyed state/dedup ID trước khi owner mới xử lý.
5. Chốt committed offsets/checkpoint và output revision nhất quán.

`synchronized` trong một JVM không bảo vệ hai JVM chạy ở hai hosts. Jitter **cũng không bảo vệ** race giữa old/new owner.

### 13.4. Timeout không có nghĩa worker đã chết

Một coordinator có thể chưa nhận phản hồi từ worker do network chậm, rồi khởi động **speculative/retry attempt**. Attempt cũ vẫn có thể tiếp tục và ghi sink.

Với batch output, dùng `(runId, sourcePartitionId, attemptId)` và commit winner. Với streaming, dùng ownership epoch và sink version. Không để cả hai attempts được merge như hai phần nguồn khác nhau.

### 13.5. Single-writer keyed state có giới hạn

Phân hoạch theo `GroupKey` để một worker sở hữu state giúp tránh data race heap tại key, nhưng:

- Hot key vẫn có thể giới hạn throughput.
- Checkpoint và restore quyết định replay behavior.
- Khi worker failover, duplicate delivery vẫn có thể xảy ra.
- Output sang database hoặc API cần idempotency riêng.
- Timer của window/session cũng phải đi cùng ownership.

Không dùng retry với số attempts rất lớn để giải quyết một hot key không thể song song hóa; cần local combine/two-stage aggregation hoặc thay đổi kiến trúc theo semantics.

## 14. Retry storm, backpressure, circuit breaker và load shedding

### 14.1. Retry làm tăng arrival rate thực tế

Giả sử source có **12000 events/giây**, sink commit bền vững được **9000 events/giây**. Ngay cả khi không retry, backlog tăng:

\[
12000-9000=3000\ \text{events/giây}.
\]

Sau 60 giây:

\[
3000\times60=180000\ \text{events}.
\]

Nếu thêm 20% request retry traffic mà sink vẫn chỉ chịu 9000 requests/giây, độ nghẽn có thể tăng. Không hiểu `retry` là một phương pháp tăng năng lực xử lý.

### 14.2. Bounded queue và giới hạn by bytes

Các giới hạn nên thiết lập:

- Số messages đang chờ retry, **kích thước byte** tối đa và record-size contract.
- Số concurrent attempts tới mỗi dependency.
- Tổng bytes in-flight, chunk size và batch writer buffer.
- Số outstanding HTTP connections và số token trong retry budget.
- Max source lag và retention safety margin.
- Deadline theo operation và theo cả run.

Một queue giới hạn **10000 records** chưa có giới hạn byte nếu mỗi record có thể 100 MiB. Khi queue đầy, cần **backpressure/pause/durable spool**, không tiếp tục tăng heap vô hạn.

### 14.3. Circuit breaker và retry có vai trò khác nhau

**Retry** giải quyết một vài lỗi tạm của một operation.

**Circuit breaker** quan sát lỗi gần đây; khi dependency suy giảm rõ, nó có thể **open** để không tiếp tục tạo calls trong một khoảng; khi **half-open**, chỉ cho một số probe có kiểm soát.

**Rate limiter** giữ request rate theo quota.

**Bulkhead/concurrency limiter** không để một dependency chậm chiếm hết threads/connections của pipeline.

Một kiến trúc thường phối hợp:

~~~mermaid
flowchart LR
    I["Operation + stable ID"] --> B["Retry budget + deadline"]
    B --> C["Circuit breaker"]
    C --> R["Rate/concurrency limit"]
    R --> Q["One attempt to sink"]
    Q --> O{"Outcome"}
    O -->|Success| S["Commit effect/progress"]
    O -->|Retryable| W["Backoff+jitter, bounded wait"]
    W --> B
    O -->|Permanent/exhausted| E["Defer/quarantine/alert policy"]
~~~

Nếu circuit đã open, **không** nên để 100000 operations mỗi cái tự schedule một vòng retry trong heap cho tới khi circuit đóng. Có thể fail/defer sớm, đặt vào durable backlog và điều tiết tốc độ thử lại.

### 14.4. Retry budget theo token

Một ví dụ chính sách định lượng:

~~~text
Trong cửa sổ 60 giây:
    Cho tối đa 10000 requests lần đầu
    Cấp ngân sách tối đa 1000 retry requests

Mỗi lần retry cần lấy một retry token.
Khi hết token:
    stop(RETRY_BUDGET)
    hoặc defer qua durable queue theo hợp đồng.
~~~

Đây là **chính sách giả định** để minh họa. Token refill/cấp quota thực tế phải tương thích throughput, SLA và thống kê lỗi, có thể per-endpoint/tenant/region. Budget dùng chung nhiều workers cần chia hoặc điều phối thực sự, không chỉ mỗi worker nghĩ mình có toàn bộ 1000 tokens.

### 14.5. Load shedding phải tôn trọng nghiệp vụ

Có thể drop hoặc sample **metric/log debug không quan trọng** khi hệ overload theo policy, nhưng **không âm thầm làm mất giao dịch CAPTURED hợp lệ**.

Nếu phải từ chối input do quá tải, cần:

- Phát tín hiệu retryable hoặc không nhận ACK một cách đúng contract.
- Giữ input trong durable source đủ retention.
- Báo trạng thái pending/backlog, không tuyên bố đã xử lý.
- Có cảnh báo, kế hoạch phục hồi và reconciliation sau khi dependency ổn định.

Một hệ có backpressure đúng vẫn có thể chậm tạm thời; thước đo quan trọng là **không mất dữ liệu**, không tạo tải vô hạn và **khôi phục backlog trong SLA**.

## 15. Observability và cấu hình chính sách

### 15.1. Metric cần có

| Metric/metadata | Ý nghĩa | Dấu hiệu bất thường |
| --- | --- | --- |
| `attempts_total` | Số calls thật tới dependency | Tăng không tương ứng input |
| `retry_attempts_total` | Calls sau lần đầu | Retry storm |
| `operations_succeeded` | Logical operations thành công | Tỷ lệ giảm |
| `operations_non_retryable` | Lỗi vĩnh viễn | Schema/auth/contract |
| `operations_attempt_exhausted` | Chạm maxAttempts | Dependency lỗi kéo dài |
| `operations_deadline_exceeded` | Hết time budget | SLA/timeout không phù hợp |
| `retry_delay_ms` | Delay thực tế và phân bố | Jitter bị đồng bộ/cấu hình lệch |
| `retry_after_ms` | Chỉ dẫn server | API đang throttle |
| `429_rate`, `503_rate` | Dependency congestion | Rate/breaker |
| `circuit_state`, `retry_budget_remaining` | Mức bảo vệ tải | Open thường xuyên, hết token |
| `inflight_calls`, `queue_bytes` | Concurrency/backpressure | Dần tới giới hạn |
| `source_lag`, `oldest_offset_age` | Khả năng còn replay trong retention | Nguy cơ mất do hết hạn |
| `checkpoint_duration`, `restore_count` | Phục hồi state | Chậm/hỏng |
| `dedup_hits`, `id_conflicts` | Duplicate và conflict | Double-apply risk |
| `sink_commit_latency` | Thời gian commit bền vững | Timeout sau commit |
| `reconciliation_mismatch` | Sai count/sum theo key | KPI sai dù handler không lỗi |

Không dùng metric **số attempts** làm KPI số giao dịch hợp lệ. Với 5 events, 7 attempts vẫn có thể đúng nếu accepted unique=5.

### 15.2. Log và trace cần phân biệt operation với attempt

Nên ghi theo structured metadata:

~~~text
traceId=...
operationId=E03
source=payments/P0/offset=2
attempt=2
maxAttempts=4
status=503
retryable=true
computedBackoffMs=400
jitterDelayMs=175
retryAfterMs=0
remainingDeadlineMs=2100
decision=RETRY
outputRevision=R42
~~~

**Không** ghi nguyên token, thông tin thanh toán hay payload định danh không cần thiết. Dùng masking, namespace bảo vệ và quyền truy cập log.

Khi theo dõi nhiều tiers, cần phân biệt **logical operation ID** với **attempt ID**. Nếu mỗi retry tạo một trace hoàn toàn không liên quan, rất khó phát hiện một operation đã bắn 20 calls.

### 15.3. Cấu hình cần mô tả đủ nghĩa

Một policy mẫu có thể là:

~~~yaml
retry:
  maxAttempts: 4
  perAttemptTimeoutMs: 800
  maxElapsedMs: 3000
  backoff:
    algorithm: exponential
    multiplier: 2
    baseMs: 200
    capMs: 1600
    jitter: full
  retryableStatuses: [429, 502, 503, 504]
  retryAfter:
    respectServerMinimum: true
  downstream:
    idempotencyKey: stableOperationId
  exhaustedAction: durableDeferredRetryOrFail
~~~

Đây là **ví dụ cấu hình**, không phải schema của một framework cụ thể. Cần có config validation:

- `maxAttempts≥1`; `baseMs>0`; `capMs≥baseMs`.
- `maxElapsedMs` không vượt SLA/parent deadline.
- `perAttemptTimeout` không dài hơn remaining budget.
- Không bật retry cho operations không idempotent mà không có điều kiện bảo vệ.
- Retry-After vượt budget dẫn tới defer/stop, không im lặng bỏ minimum.
- Đổi policy có version và kiểm thử canary theo dependency.
- Không áp dụng policy chung cho auth 401, schema 400 và timeout unknown commit.

### 15.4. Cảnh báo phải đo cả liveness và correctness

Hai cảnh báo khác nhau:

- **Liveness:** retry exhausted cao, p99 latency tăng, source lag dài, breaker open liên tục, retention sắp hết.
- **Correctness:** dedup conflict, output duplicate IDs, count/sum lệch oracle, stale revision, checkpoint mismatch, source partition chưa commit nhưng output đã publish.

Một pipeline có thể đạt throughput cao nhưng sai tiền do replay; ngược lại một pipeline có thể đúng từng event nhưng quá chậm khiến source bị xóa trước khi kịp xử lý. Cần theo dõi **cả hai loại**.

## 16. Ma trận kiểm thử và bất biến

### 16.1. Bất biến của một retry policy

**Bất biến 1 — Số attempt hữu hạn.**

\[
1\le attempts\le maxAttempts.
\]

Nếu một operation bị cancellation trước lần gọi đầu, có thể có **0 attempts**; phải biểu diễn riêng trạng thái đó trong contract thực tế. Java demo ở mục 10 bắt đầu ít nhất một attempt khi không bị interrupt.

**Bất biến 2 — Không sleep sau thành công hoặc lỗi permanent.** Một response 200/400 không sinh thêm retry trong classifier của ví dụ.

**Bất biến 3 — Không vượt số retry tối đa.** Với `maxAttempts=4`, tối đa **3 sleeps/retry requests**.

**Bất biến 4 — Jitter nằm trong miền.** Với full jitter và cap D, `0≤W≤D`.

**Bất biến 5 — Retry-After minimum.** Nếu server yêu cầu chờ tối thiểu S, mọi retry được tiến hành phải đáp ứng `wait≥S` hoặc phải defer/stop.

**Bất biến 6 — Deadline không bị bỏ qua.** Không chủ động sleep vượt remaining operation budget rồi tự gửi lần tiếp theo. Production còn phải bao gồm duration request và thời gian scheduling.

**Bất biến 7 — Identity ổn định.** Mọi attempt cho cùng logical operation có cùng idempotency key và canonical request semantics.

**Bất biến 8 — Không nhân effect.** Một CAPTURED phân biệt góp vào aggregate đúng một lần, dù có nhiều delivery/attempt.

**Bất biến 9 — Không commit source quá sớm.** Không ACK/advance checkpoint vượt event chưa có kết quả bền vững hoặc tuyến lỗi bền vững được phê duyệt.

**Bất biến 10 — Không mất dữ liệu khi exhausted.** Event đang pending vẫn có thể replay/defer hoặc được chuyển tuyến lỗi theo contract, không bị nuốt im lặng.

**Bất biến 11 — Rule/time/partition ổn định khi replay.** Cùng event không tự đổi GroupKey vì retry tới vào phút khác.

**Bất biến 12 — Không cộng partials trùng.** Hai task attempts cho cùng source partition không cùng được reducer chấp nhận.

**Bất biến 13 — Bound resources.** Queue, in-flight bytes, connections, retry rate và state bytes có ngân sách rõ.

### 16.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần phát hiện |
| --- | --- | --- |
| 503, 503, 200 | 3 attempts, delay có jitter, cuối SUCCESS | Retry quá ít/quá nhiều |
| 400 schema sai | 1 attempt, NON_RETRYABLE | Vòng retry vô ích |
| 429 với Retry-After 700ms | Không thử trước 700ms | Jitter vi phạm server minimum |
| 429 với Retry-After > deadline | DEFER/DEADLINE, không sleep vượt | Chờ quá SLA |
| 503 không hồi phục, maxAttempts=4 | Dừng sau 4 attempts | Vòng vô hạn |
| Cùng một lỗi retry có jitter ngẫu nhiên | Delays trong miền và phân tán | Dùng cùng fixed seed cho mọi worker |
| Base/cap rất lớn | Không overflow/số âm | Nhân exponential thiếu guard |
| Thread bị interrupt lúc sleep | Dừng/propagate interruption | Nuốt cancellation |
| Parent request hết deadline | Không gửi request mới | Retry độc lập vượt parent SLA |
| Client timeout sau sink commit | Retry cùng ID, một effect | Double write |
| Same ID payload khác | Conflict theo contract | Bỏ âm thầm hoặc cộng hai |
| Hai workers cùng retry eventId | Unique key/transaction bảo vệ | Race check-then-act |
| Crash sau dedup marker trước aggregate | Không mất contribution | Marker/total lệch |
| Crash sau sink trước offset commit | Replay idempotent | Double-apply |
| Retry nguyên micro-batch | Không nhân tổng | Partial checkpoint sai |
| Hai task attempts cùng file partition | Một commit winner | Merge hai partials |
| Source offset 12 xong, 11 chưa xong | Không commit vượt lỗ hổng | Bỏ sót 11 |
| 429 nhiều workers đồng thời | Có rate/concurrency cap và jitter | Thundering herd |
| Retry budget cấp service hết | Dừng/defer | Retry amplification |
| Breaker open | Không tiếp tục bắn requests | Quá tải dependency |
| Source retention gần hết | Alert và archive/backfill | Mất record không thể replay |
| Permanent poison record | Quarantine có metadata | Retry vô hạn |
| Event time 10:00, retry lúc 10:06 | Vẫn ở window 10:00 | Sai processing-time |
| Business rev2 thay rev1 | Rút before/cộng after đúng | Cộng cả hai snapshot |
| Lỗi join dimension 503 | Retry có hạn và cùng version | Data drift |
| Kết quả tất cả attempts thành công | Accepted unique/sum vẫn đúng | Dùng attempts làm count |

### 16.3. Kiểm thử xác định thay vì dựa vào sleep thật

Test logic nên inject:

- Một **fake clock/sleeper** để không chờ wall time.
- Một **fixed random source** để tính đúng delay mong đợi.
- Một **scripted dependency** phát status theo kịch bản.
- Một **idempotent fake sink** để tạo commit-then-error.
- Một **cancellation flag/interrupt** để kiểm tra stop semantics.
- Một **failure injector** tại các điểm trước/giữa/sau write, checkpoint và ACK.

Kiểm thử với clock thật cũng cần, nhưng nên để trong **integration/performance testing**, nơi chấp nhận độ trễ scheduling và timeouts. Không viết unit test giả định `Thread.sleep(100)` chắc chắn trả về sau đúng 100ms đến từng mili giây.

### 16.4. Test end-to-end có tiêm lỗi

1. Pin **source cut S1** và schema/rule/reference versions.
2. Tạo **oracle tuần tự** từ canonical events, tính count/sum theo GroupKey.
3. Chạy pipeline không lỗi, so output.
4. Inject lỗi 503 tạm tại sink; xác nhận số attempts, delay và cuối cùng success.
5. Inject 400 permanent; xác nhận fail nhanh/quarantine, không ACK nhầm như success.
6. Inject timeout **sau khi sink commit**; xác nhận replay cùng ID không nhân effect.
7. Inject crash **sau ghi idempotency marker nhưng trước aggregate**, xác nhận transaction rollback/recovery.
8. Inject crash sau output nhưng trước source checkpoint, xác nhận replay an toàn.
9. Thay đổi chunk size, micro-batch size, số workers và skew; kết quả cuối phải khớp oracle.
10. Inject 429 với Retry-After > deadline, circuit open và retry budget exhausted.
11. Thử old/new owner khi rebalance, stale worker bị fencing.
12. Đo throughput, p99 latency, queue/state bytes, source lag, retry rate và recovery duration; chỉ publish khi đối soát thành công.

## 17. Bài tập vận dụng

**Bài 1 — Số lần thử.** Với `maxAttempts=4`, tối đa có bao nhiêu retries và sleeps sau lỗi?

**Đáp án:** **3 retries** và tối đa 3 sleeps; attempt đầu được tính trong 4 attempts.

**Bài 2 — Backoff.** Base 200ms, multiplier 2, cap 1600ms. Dãy độ trễ chưa jitter của sáu lần thất bại liên tiếp?

**Đáp án:** **200, 400, 800, 1600, 1600, 1600ms**. Nhưng chỉ dùng các khoản đợi có attempt tiếp theo trong budget.

**Bài 3 — Full jitter.** Với `D=800ms` và random fraction `u=0.25`, delay xấp xỉ bao nhiêu?

**Đáp án:** Theo công thức integer `floor(0.25×801)` là **200ms**.

**Bài 4 — Không jitter.** Vì sao 1000 workers cùng exponential backoff cố định có thể vẫn tạo spike?

**Đáp án:** Nếu cùng fail một lúc, chúng sẽ **đồng bộ thời điểm retry**. Jitter rải các attempts trong miền cho phép.

**Bài 5 — Retry-After.** Server yêu cầu tối thiểu 900ms, full jitter cho 120ms. Có được thử sau 120ms không?

**Đáp án:** Không nếu tôn trọng server minimum. Chờ ít nhất **900ms** hoặc dừng/defer nếu không đủ deadline.

**Bài 6 — Deadline.** Operation còn 500ms nhưng server yêu cầu `Retry-After=3s`. Quyết định hợp lý?

**Đáp án:** **Không retry tại operation hiện tại**; trả stop/defer và giữ dữ liệu trên durable source/retry queue nếu nghiệp vụ yêu cầu.

**Bài 7 — Retryable 400?** JSON thiếu field bắt buộc, endpoint trả 400. Thử thêm 10 lần có ích không?

**Đáp án:** Không nếu payload/contract không đổi. Validate/quarantine và sửa nguồn.

**Bài 8 — Kết quả không rõ.** Client POST thành công ở server rồi timeout trước khi nhận response. Retry bằng UUID mới có an toàn không?

**Đáp án:** Không. Phải giữ **stable operation ID**, dùng server-side idempotency/query trạng thái hoặc reconciliation.

**Bài 9 — Tính sum.** Tập mẫu có 4 CAPTURED tổng 240000 VND. E03 +70000 bị áp dụng hai lần do retry. Tổng sai?

**Đáp án:** **310000 VND**.

**Bài 10 — Khác biệt count.** Một operation được gọi 3 attempts nhưng chỉ có 1 eventId hợp lệ. KPI giao dịch cần đếm 3 hay 1?

**Đáp án:** **1**, nếu effect/ledger hợp đồng là một sự kiện phân biệt; attempts là metric vận hành.

**Bài 11 — Retry amplification.** Scheduler, worker và HTTP client đều max 3 attempts. Upper-bound ví dụ của downstream calls?

**Đáp án:** Có thể tới **27 calls** cho một logical operation trong tình huống retry lồng nhau; cần phân bổ tầng retry/budget.

**Bài 12 — Commit source.** Offset 12 đã ghi sink, offset 11 chưa. Commit một position nói rằng mọi offset đến 12 đã xong có an toàn không?

**Đáp án:** Không; phải giữ mốc liên tục hoặc dùng checkpoint/ack protocol đúng của engine.

**Bài 13 — DLQ.** Sau khi retry exhausted, bản ghi CAPTURED vẫn hợp lệ nhưng sink 503 nhiều giờ. Có thể bỏ và ACK như đã thu tiền không?

**Đáp án:** Không. Giữ durable retry/source chưa ACK hoặc tuyến lỗi được phê duyệt kèm reconciliation; không công bố KPI đã đủ.

**Bài 14 — Worker rebalance.** Worker cũ đang sleep trước retry, worker mới đã sở hữu key. Nguy cơ?

**Đáp án:** Hai writers có thể cùng ghi. Cần cancellation, fencing/epoch, checkpoint và sink idempotency.

**Bài 15 — Per-attempt timeout.** Mỗi attempt timeout 10 giây, max 5 attempts, còn deadline tổng 20 giây. Có thể luôn thực hiện đủ 5 attempts không?

**Đáp án:** Không. Tổng deadline phải giới hạn cả các calls và sleep; dừng khi không còn thời gian cho attempt tiếp theo.

**Bài 16 — Window.** E03 xảy ra lúc 10:00 nhưng retry lúc 10:06. Nếu báo cáo theo event time, group nào đúng?

**Đáp án:** **10:00**, không phải 10:06; retry không làm đổi thời gian nghiệp vụ.

**Bài 17 — Retry budget.** Mỗi request đều được retry tối đa 4 attempts nhưng sink đã quá tải. Vì sao vẫn cần retry budget toàn service?

**Đáp án:** Giới hạn trên từng operation không chặn được **tổng tải** từ hàng nghìn operations cùng retry. Budget/breaker/rate limiter bảo vệ dependency.

**Bài 18 — Business revision.** Payment P1 rev1=100000, rev2=80000 là snapshot thay thế. Retry rev2 có được cộng thêm 80000 lần nữa không?

**Đáp án:** Không. Áp dụng đúng revision một lần, rút before/cộng after nếu cần và chặn replay cùng revision.

**Bài 19 — Average.** Retry cả một chunk mà reducer merge cả partial attempt cũ và mới. Điều gì sai?

**Đáp án:** Double contribution; count/sum và cả average có thể sai. Chọn một **commit winner** cho mỗi source partition/run hoặc có idempotent merge protocol.

**Bài 20 — Quan sát.** Chỉ nhìn tỷ lệ HTTP 200 cuối cùng có đủ chứng minh retry thành công không?

**Đáp án:** Không. Cần số attempts, deadline, retry storm, source lag và **reconciliation theo eventId/GroupKey** để bảo đảm đúng dữ liệu.

## 18. Checklist triển khai và tổng kết

### 18.1. Checklist trước khi bật retry

1. **Operation nào?** Đọc thuần, lookup, upsert, append, transaction hay external side effect?
2. **Lỗi nào retryable?** Status/exception classifier dựa trên endpoint contract, có phân biệt permanent/ambiguous không?
3. **Idempotency key là gì?** Stable eventId, business operation ID, payment revision hay change ID? Có sống qua restarts không?
4. **Giới hạn attempts?** Có nói rõ lần đầu được tính trong maxAttempts và khi exhausted đi đâu không?
5. **Deadline tổng?** Có dùng monotonic elapsed, timeout từng lần và parent deadline không?
6. **Backoff formula?** Base, multiplier, cap và jitter algorithm đã mô tả chính xác chưa?
7. **Random?** Production không dùng cùng fixed seed tạo lịch đồng bộ cho mọi workers?
8. **Retry-After?** Có parse đúng, tôn trọng minimum và dừng/defer khi vượt budget không?
9. **Cancellation?** Có propagate interruption và ngừng stale workers sau rebalance không?
10. **Retry budget?** Có giới hạn cấp service/tenant/endpoint và tránh retry nested amplification không?
11. **Load protection?** Có rate limiter, circuit breaker, concurrency caps và bounded queues không?
12. **Source progress?** ACK/offset/checkpoint chỉ đi sau durable result hoặc error-route commit đúng contract?
13. **State?** Dedup ledger, keyed aggregates, timers và window state sống qua retry/failover không?
14. **Sink?** Ghi effect có transaction/upsert/unique key và xử lý timeout-after-commit không?
15. **Batch attempts?** Mỗi source partition/run chỉ có một committed result, không merge trùng partial?
16. **Business correction?** Phân biệt duplicate delivery với UPDATE/DELETE/revision?
17. **Retention?** Source log, dedup IDs, output ledger và retry queue giữ đủ horizon?
18. **Poison records?** Có quarantine/DLQ, metadata lỗi và quy trình reprocess thay vì retry vô hạn?
19. **Observability?** Có stop reasons, latency, retry budget, source lag, sink commit và reconciliation mismatch?
20. **Failure injection?** Đã kiểm thử các điểm trước/sau effect, ACK, timeout, deadline, breaker và rebalance chưa?

### 18.2. Ví dụ hợp đồng retry cụ thể

> “Đối với một operation ghi CAPTURED vào sink, client được thử **tối đa 4 attempts** (bao gồm lần đầu), dùng exponential backoff base 200ms, multiplier 2, cap 1600ms và **full jitter**. Tổng deadline tối đa 3000ms, gồm request duration và sleep, chịu parent deadline. Chỉ retry những lỗi tạm được classifier của sink chấp nhận; `Retry-After` là minimum wait, nếu không đủ deadline thì dừng/defer. Mọi attempt dùng cùng business operation ID và canonical payload. Sink bảo đảm unique idempotency key và commit dedup+effect cùng transaction. Khi exhausted, dữ liệu được giữ trên nguồn có thể replay hoặc durable retry queue; không ACK như thành công. Quyết định được ghi với stop reason, attempts và metrics; kết quả được đối soát theo event ID và GroupKey trước publish.”

Đây là **policy minh họa**, không phải cấu hình mặc định của bất kỳ thư viện nào. Trong hệ thật, deadline/attempt timeout, retry budget, quota và các loại exception phải đo/điều chỉnh theo SLA của dependency.

### 18.3. Những nguyên tắc không được đánh đổi

- **Retry hữu hạn:** cả số lần thử, tổng thời gian, concurrency và tổng tải đều phải có giới hạn.
- **Giãn cách đúng:** exponential backoff có cap giảm khả năng dồn tải; jitter phá đồng bộ, nhưng không tăng capacity vật lý.
- **Tôn trọng dependency:** `Retry-After` và rate limit là tín hiệu điều tiết, không bỏ qua bằng cách random một delay ngắn hơn.
- **Idempotent effect:** retries có thể xảy ra sau khi sink đã commit; không áp dụng lại cùng business operation như effect mới.
- **Nguồn có thể phục hồi:** hết attempts/deadline không đồng nghĩa bỏ event hoặc ACK như xử lý thành công.
- **Tái lập dữ liệu:** event time, rule, reference version, business revision và output identity không tự đổi theo thời điểm retry.
- **Đo tính đúng:** kiểm tra accepted unique, count/sum theo key, source progress, output revisions và thời gian phục hồi, không chỉ số HTTP 200.

**Kết luận:** Với DATA_PROCESSING, retry an toàn phải là **một chính sách có ranh giới**: **phân loại lỗi → giới hạn attempts/deadline/budget → capped exponential backoff + jitter → tôn trọng Retry-After → bảo vệ idempotent effect → checkpoint/ACK đúng phạm vi → đối soát**. Một vòng lặp thử lại “cho đến khi thành công” không phải bảo đảm khôi phục; nó có thể làm hệ quá tải, mắc kẹt hoặc âm thầm nhân bản số liệu.
