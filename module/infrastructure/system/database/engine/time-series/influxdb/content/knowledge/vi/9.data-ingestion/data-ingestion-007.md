# Thử lại có giới hạn, thời gian chờ tăng dần và độ trễ ngẫu nhiên

> **Chương:** Ghi dữ liệu  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Trọng tâm:** Thiết kế retry cho luồng ingest metrics, cảm biến và sự kiện: giới hạn số lần thử/thời gian, exponential backoff, jitter, phân loại lỗi, xử lý batch một phần, buffer và bảo đảm không vô tình tạo dữ liệu sai khi request bị gửi lại. Ví dụ phân biệt **InfluxDB 2.x, InfluxDB 3 Core và Telegraf** theo tài liệu từng sản phẩm.

## 1. Vì sao retry cần có giới hạn?

Một gateway IoT gửi 500 điểm đo mỗi 10 giây tới InfluxDB. Trong vài phút, mạng nội bộ chập chờn hoặc server đang flush dữ liệu; request ghi bị timeout. Nếu client gửi lại ngay lập tức và liên tục, số request có thể tăng nhanh đúng lúc hệ thống đang quá tải. Một lỗi tạm thời nhỏ biến thành **retry storm**: nhiều client đồng loạt gửi lại, chiếm kết nối và CPU, làm hàng đợi dài hơn và khiến server càng khó phục hồi.

Retry là cần thiết vì timeout, reset kết nối và một số lỗi server chỉ xảy ra tạm thời. Nhưng **thử lại vô hạn hoặc không có khoảng nghỉ** gây ra các vấn đề:

- **Tăng tải khi server đang suy giảm:** một request gốc có thể biến thành hàng chục request mới.
- **Dồn đợt ghi:** hàng nghìn gateway khởi động lại hoặc mất mạng cùng lúc có thể gửi lại đồng thời.
- **Làm trễ dữ liệu mới:** batch cũ liên tục chiếm kết nối, bộ nhớ và dung lượng buffer.
- **Ghi trùng hoặc sai thứ tự:** client không biết server đã nhận batch trước khi kết nối đứt hay chưa.
- **Che lỗi cấu hình:** token sai, database không tồn tại hoặc schema sai sẽ không tự sửa bằng cách gửi lại.

Một chính sách retry tốt phải trả lời được năm câu hỏi: **lỗi nào được thử lại**, **thử tối đa bao nhiêu lần**, **chờ bao lâu giữa hai lần**, **khi hết ngân sách thì lưu/đưa dữ liệu đi đâu**, và **làm thế nào để gửi lại không tạo tác dụng phụ ngoài ý muốn**.

Sau bài này, người học có thể thiết kế retry có giới hạn cho API ghi InfluxDB; tính thời gian chờ theo exponential backoff và jitter; phân biệt lỗi tạm thời với lỗi dữ liệu/quyền; hiểu partial write của InfluxDB 3 Core; và cấu hình buffer Telegraf phù hợp với thời gian gián đoạn mà hệ thống cần chịu được.

## 2. Luồng ingest và nơi đặt trách nhiệm retry

Một pipeline phổ biến:

```mermaid
flowchart LR
  A["Sensor / App / Host"] --> B["Collector / Gateway / Telegraf"]
  B --> C["Queue hoặc output buffer"]
  C --> D["HTTP write client"]
  D --> E["InfluxDB API"]
  E --> F["WAL / storage"]
  D -->|Timeout / 429 / 5xx| G["Retry policy"]
  G -->|Retryable, còn ngân sách| D
  G -->|Hết ngân sách| H["Durable queue / DLQ / alert"]
  E -->|4xx do dữ liệu/quyền| H
```

Retry có thể nằm ở:

1. **Client ứng dụng/gateway:** kiểm soát request, deadline, mã lỗi, batch và chính sách retry của nghiệp vụ.
2. **Message queue/stream consumer:** giữ thông điệp chưa xác nhận, retry theo lịch hoặc chuyển sang dead-letter queue (DLQ).
3. **Telegraf output:** mỗi output có buffer riêng, giữ metrics khi ghi thất bại và thử lại ở lần flush sau.
4. **HTTP/client library:** một số thư viện có cơ chế retry riêng; phải đọc tài liệu của đúng ngôn ngữ và phiên bản.

**Chọn một lớp làm chủ chính sách retry cho mỗi chặng.** Nếu ứng dụng thử 5 lần, SDK thử 4 lần và proxy thử 3 lần, một lỗi có thể tạo tới `5 × 4 × 3 = 60` lần gửi. Nên tắt retry trùng lặp hoặc đặt ngân sách tổng để không nhân số lần thử ngoài dự kiến.

Retry không thay thế buffer bền vững. Nếu dữ liệu cần giữ qua sự cố kéo dài, hãy ghi vào hàng đợi hoặc buffer có lưu đĩa trước khi gửi. Khi retry hết ngân sách, dữ liệu cần **được giữ để xử lý tiếp**, không âm thầm bỏ đi.

## 3. Phân loại lỗi trước khi thử lại

Không phải mọi phản hồi thất bại đều là lỗi tạm thời. Một chính sách thực tế phân loại theo **HTTP status + body + ngữ cảnh endpoint/edition**:

| Tình huống | Có nên retry? | Hành động |
| --- | --- | --- |
| DNS tạm thời, connection reset/refused, timeout, socket đóng trước khi nhận response | Thường có, có giới hạn | Dùng backoff+jitter; nếu không rõ server đã nhận hay chưa, gửi lại payload có timestamp ổn định |
| HTTP **408 Request Timeout** | Thường có | Chờ theo backoff; giảm batch/concurrency nếu lặp lại |
| HTTP **429 Too Many Requests** | Có, tôn trọng `Retry-After` nếu có | Giảm tốc độ, dùng jitter, không gửi dồn ngay khi hết thời gian |
| HTTP **500/502/503/504** | Thường có, có giới hạn | Đọc body/header; với `503` hãy tôn trọng `Retry-After` |
| HTTP **400 Bad Request** do line protocol/type/schema | Không retry nguyên payload chưa sửa | Đưa dòng lỗi vào nơi sửa dữ liệu; phân biệt partial write ở v3 `write_lp` |
| HTTP **401/403** | Không retry liên tục | Kiểm tra token, scope/quyền, header và thời hạn bí mật |
| HTTP **404** | Không retry liên tục | Kiểm tra URL, database/bucket, organization hoặc route |
| HTTP **413 Request Entity Too Large** | Không gửi lại nguyên batch | Chia nhỏ batch, kiểm tra giới hạn request |
| HTTP **422** do vượt giới hạn schema/tài nguyên | Không retry y nguyên | Sửa schema hoặc cấu hình, rồi mới phát lại phần hợp lệ |
| Lỗi parse/field type conflict | Không retry y nguyên | Sửa kiểu dữ liệu hoặc serializer; giữ lại dòng lỗi để điều tra |
| Lỗi hệ thống cục bộ: hết bộ nhớ/đĩa, queue đầy, worker bị dừng | Không giải quyết bằng retry nóng | Tạo backpressure, dừng nhận có kiểm soát, giải phóng tài nguyên hoặc cảnh báo |

### 3.1. Mã lỗi phụ thuộc phiên bản InfluxDB

**InfluxDB OSS 2.x — `POST /api/v2/write`:**

- Tài liệu OSS mô tả server xác thực và xử lý ghi đồng bộ; nếu toàn bộ điểm ghi thành công thì trả HTTP 2xx, nếu có lỗi thì phản hồi chỉ ra dòng đầu tiên thất bại.
- **InfluxDB Cloud (TSM)** có giới hạn dịch vụ và có thể trả **429** kèm `Retry-After` cho quota tự hồi phục; tài liệu API nêu **OSS không trả 429** cho trường hợp quota Cloud này.
- **503 Service Unavailable** có thể báo server tạm thời không nhận ghi; nếu có `Retry-After` thì dùng giá trị đó làm thời gian chờ tối thiểu.

**InfluxDB 3 Core — `POST /api/v3/write_lp`:**

- **204 No Content:** batch được ingest thành công.
- **400 Bad Request:** một phần hoặc toàn bộ dòng bị từ chối; response body mô tả dòng lỗi. Mặc định `accept_partial=true`: dòng hợp lệ có thể **đã được ghi** còn dòng lỗi bị từ chối. Nếu `accept_partial=false`, toàn batch bị từ chối.
- **401/403/404:** lỗi xác thực/quyền/tài nguyên, cần sửa cấu hình.
- **413:** request quá lớn, chia batch.
- **422:** có thể là giới hạn schema/tài nguyên; retry y nguyên không giúp.
- **503:** server tạm thời không nhận ghi; đọc `Retry-After`.
- Ở **InfluxDB 3 Core 3.12+**, khi write buffer đạt giới hạn được cấu hình, server trả **429** với thông điệp buffer WAL đầy và yêu cầu thử lại sau một khoảng ngắn. Đây là trường hợp retryable; hãy giảm tốc độ ghi và theo dõi tình trạng flush.

**Các API tương thích v1/v2 trên InfluxDB 3:** `/write` và `/api/v2/write` là **all-or-nothing** khi có dòng lỗi; tham số `accept_partial` không làm chúng xử lý partial write. Với batch cần khả năng chấp nhận dòng hợp lệ và báo riêng dòng lỗi, dùng endpoint native `/api/v3/write_lp` và xử lý response đúng cách.

Không lấy bảng mã lỗi của Cloud, OSS 2.x và Core 3.x rồi áp nguyên xi cho mọi sản phẩm. Cùng một status có thể xuất phát từ quota Cloud, giới hạn WAL hoặc cấu hình server khác nhau.

### 3.2. Phân biệt lỗi không nhận được response và response từ server

Khi client timeout, có hai khả năng:

1. Request chưa tới server hoặc bị ngắt trước khi server xử lý.
2. Server đã nhận và ghi dữ liệu, nhưng response bị mất hoặc về trễ sau deadline client.

Vì vậy, timeout là **kết quả không xác định**, không đồng nghĩa với “chắc chắn chưa ghi”. Thiết kế retry phải xét khả năng replay và danh tính điểm dữ liệu (mục 7). Với HTTP response rõ ràng như 401 hoặc 400, không được giả vờ đó là timeout rồi gửi lại vô hạn.

## 4. Exponential backoff: tăng dần thời gian chờ

**Exponential backoff** là tăng thời gian chờ sau mỗi lần thử thất bại. Gọi:

- `B`: thời gian chờ cơ sở (*base delay*).
- `C`: giới hạn thời gian chờ (*maximum delay/cap*).
- `n`: số thứ tự lần retry, bắt đầu từ 1 sau lần gửi đầu.

Thời gian chờ chưa có jitter:

```text
D(n) = min(C, B × 2^(n - 1))
```

Ví dụ `B = 500 ms`, `C = 8 s`:

| Lần gửi | Vai trò | Khoảng chờ sau lần gửi trước |
| ---: | --- | ---: |
| 1 | Gửi ban đầu | 0 |
| 2 | Retry 1 | 0,5 giây |
| 3 | Retry 2 | 1 giây |
| 4 | Retry 3 | 2 giây |
| 5 | Retry 4 | 4 giây |
| 6 | Retry 5 | 8 giây (đã chạm cap) |
| 7 | Retry 6 | 8 giây (không tăng thêm) |

Backoff làm chậm tốc độ thử lại khi lỗi kéo dài, nhưng **chưa đủ để tránh hàng nghìn client gửi đồng thời**. Nếu mọi gateway cùng khởi động lại tại một thời điểm và đều dùng đúng lịch 0,5 s → 1 s → 2 s, chúng vẫn tạo các đợt request đồng bộ. Cần thêm **jitter**.

### 4.1. Jitter là gì?

**Jitter** thêm độ ngẫu nhiên vào thời gian chờ để các client phân tán thời điểm retry. Một cách phổ biến là **full jitter**:

```text
ceiling(n) = min(C, B × 2^(n - 1))
wait(n)    = random(0, ceiling(n))
```

`random(0, x)` chọn một thời gian ngẫu nhiên trong khoảng từ 0 tới x. Với ví dụ `B=500 ms`, `C=8 s`, các cửa sổ retry lần lượt là:

| Lần retry | Cửa sổ full jitter | Ví dụ nếu random trả 0,5 |
| ---: | ---: | ---: |
| 1 | 0–0,5 s | 0,25 s |
| 2 | 0–1 s | 0,5 s |
| 3 | 0–2 s | 1 s |
| 4 | 0–4 s | 2 s |
| 5 | 0–8 s | 4 s |

Các số ở cột cuối chỉ minh họa một lần lấy mẫu; lần chạy khác sẽ có lịch khác. Với full jitter, **không phải mọi retry đều chờ đúng một nửa cửa sổ**. Điều này giúp giảm xác suất nhiều client hội tụ vào cùng một thời điểm.

### 4.2. Một số chiến lược jitter

| Chiến lược | Công thức minh họa | Đặc điểm |
| --- | --- | --- |
| Full jitter | `random(0, D(n))` | Phân tán rộng, giảm đồng bộ mạnh; thời gian chờ trung bình thấp hơn backoff thuần |
| Equal jitter | `D(n)/2 + random(0, D(n)/2)` | Luôn chờ ít nhất nửa cửa sổ; phân tán hẹp hơn |
| Decorrelated jitter | Chọn ngẫu nhiên dựa trên lần chờ trước, có cap | Hữu ích cho một số client phân tán; cần giữ trạng thái lần chờ trước |

Chọn **một chiến lược rõ ràng**, đặt cap và đo hành vi khi tải cao. Đừng cộng nhiều lớp jitter không có lý do; kết quả có thể vượt deadline hoặc làm thời gian phản hồi khó dự đoán.

### 4.3. Tôn trọng `Retry-After`

Khi server trả `Retry-After`, giá trị có thể là **số giây** hoặc **HTTP-date**. Hãy diễn giải đúng header, kiểm tra thời gian hệ thống và coi đó là **thời gian tối thiểu trước khi gửi lại**. Một cách áp dụng:

```text
backoff = full_jitter_delay(...)
server_minimum = parse_retry_after(response)
wait = max(backoff, server_minimum) + small_positive_jitter
```

Không retry sớm hơn thời điểm server yêu cầu. Nếu `Retry-After` dài hơn deadline hoặc ngân sách của request, **đưa batch về queue để xử lý sau** thay vì bỏ qua header và gửi lại ngay. Nếu server không cung cấp header, dùng lịch backoff của client.

### 4.4. Giới hạn cả số lần thử lẫn tổng thời gian

**Max attempts** và **total deadline** là hai giới hạn khác nhau:

- `max_attempts = 5` thường tính **cả lần gửi đầu tiên**: một lần gửi gốc và tối đa bốn lần retry.
- `deadline = 30 s` giới hạn toàn bộ thời gian chờ và xử lý. Nếu lần retry kế tiếp khiến deadline bị vượt, dừng request hiện tại và chuyển batch sang queue/worker khác.
- `max_delay = 8 s` giới hạn một lần chờ; không có nghĩa toàn bộ retry chỉ kéo dài tối đa 8 giây.

Ví dụ một chính sách ban đầu có thể là `max_attempts=5`, `base_delay=500ms`, `max_delay=8s`, `total_deadline=30s`. Đây là **giá trị minh họa để benchmark**, không phải mặc định được InfluxDB khuyến nghị cho mọi workload. Chọn giá trị theo latency SLA, tốc độ phát sinh dữ liệu, dung lượng queue và thời gian sự cố cần chịu được.

## 5. Thuật toán retry có giới hạn

Một vòng retry an toàn có các bước:

1. Ghi lại thời điểm bắt đầu và số lần gửi; mỗi request có **deadline tổng**.
2. Gửi batch; nếu thành công hoàn toàn, đánh dấu batch đã được xác nhận.
3. Nếu nhận lỗi, phân loại theo status/body/endpoint. Nếu lỗi vĩnh viễn, chuyển sang luồng sửa dữ liệu hoặc DLQ.
4. Nếu là lỗi tạm thời, kiểm tra số lần thử còn lại; tính backoff + jitter và đọc `Retry-After`.
5. Nếu còn đủ ngân sách thời gian, chờ rồi gửi lại **cùng batch có timestamp ổn định**.
6. Nếu hết ngân sách, lưu batch và metadata lỗi vào queue/DLQ hoặc báo vận hành. Không âm thầm xóa batch.

### 5.1. Pseudocode

```text
started_at = monotonic_clock()
attempt = 0

while attempt < max_attempts:
    if monotonic_clock() >= deadline:
        defer_to_durable_queue(batch, reason="deadline_exceeded")
        stop

    attempt += 1
    response = send(batch)

    if response.is_full_success:
        acknowledge(batch)
        stop

    if response.is_partial_write:
        accepted = response.accepted_lines
        rejected = response.rejected_lines
        acknowledge_only(accepted)
        send_to_repair_or_retry_queue(rejected)
        stop

    if not is_transient(response):
        send_to_dead_letter_queue(batch, response)
        stop

    if attempt == max_attempts:
        defer_to_durable_queue(batch, reason="attempts_exhausted")
        stop

    delay = full_jitter(base_delay, cap, attempt)
    delay = max(delay, response.retry_after_if_present)

    if monotonic_clock() + delay >= deadline:
        defer_to_durable_queue(batch, reason="deadline_exhausted")
        stop

    sleep(delay)
```

Đây là **pseudocode**, không phải API có sẵn của InfluxDB. `acknowledge_only` chỉ xác nhận những dòng đã được server chấp nhận; không được áp dụng nếu endpoint trả kết quả all-or-nothing. `monotonic_clock` dùng để đo deadline vì đồng hồ hệ thống có thể được đồng bộ/điều chỉnh; timestamp của điểm đo là dữ liệu nghiệp vụ riêng.

### 5.2. Ví dụ helper bằng JavaScript

Ví dụ sau giả định hàm `sendBatch` ném lỗi có `status`, `headers` và body; hàm `isRetryable` cùng `parseRetryAfterMs` do ứng dụng triển khai theo endpoint:

```javascript
const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));

function fullJitterMs(retryNumber, baseMs, capMs, random = Math.random) {
  const ceiling = Math.min(capMs, baseMs * (2 ** (retryNumber - 1)));
  return Math.floor(random() * ceiling);
}

async function writeWithRetry(sendBatch, batch, options) {
  const {
    maxAttempts = 5,       // includes the first request
    baseMs = 500,
    capMs = 8000,
    deadlineMs = 30000,
    isRetryable,
    parseRetryAfterMs,
  } = options;

  const started = Date.now();
  let lastError;

  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    try {
      return await sendBatch(batch);
    } catch (error) {
      lastError = error;

      if (!isRetryable(error) || attempt === maxAttempts) {
        throw error;
      }

      const backoff = fullJitterMs(attempt, baseMs, capMs);
      const serverWait = parseRetryAfterMs(error);
      const delay = serverWait == null
        ? backoff
        : Math.max(backoff, serverWait) + Math.floor(Math.random() * 250);

      if (Date.now() - started + delay >= deadlineMs) {
        throw new Error("Retry deadline exhausted", { cause: lastError });
      }

      await sleep(delay);
    }
  }

  throw lastError;
}
```

**Phần cần bổ sung trước production:** `sendBatch` phải đặt timeout cho từng request; `isRetryable` phải phân biệt lỗi partial write với lỗi tạm thời; `parseRetryAfterMs` phải xử lý cả dạng số giây và HTTP-date; khi deadline hết, caller phải **đưa batch vào durable queue**. Đoạn helper chỉ ném lỗi khi hết deadline, không tự lưu queue. Với môi trường có đồng hồ bị chỉnh, thay phép đo deadline bằng monotonic clock của runtime.

## 6. Batch và partial write: không gửi lại toàn bộ một cách mù quáng

Batch giúp giảm overhead HTTP, nhưng một batch có thể chứa nhiều điểm không cùng tình trạng hợp lệ. **Hành vi partial write khác nhau theo endpoint**:

| Endpoint/sản phẩm | Khi một dòng trong batch không hợp lệ | Retry đúng |
| --- | --- | --- |
| InfluxDB OSS 2.x `/api/v2/write` | OSS xử lý đồng bộ; nếu batch có lỗi, phản hồi chỉ ra dòng lỗi đầu tiên thất bại | Kiểm tra phản hồi và sửa dòng lỗi; không retry vô hạn batch chưa sửa |
| InfluxDB 3 Core `/api/v3/write_lp`, `accept_partial=true` mặc định | Dòng hợp lệ được ghi; dòng lỗi bị từ chối; response `400` liệt kê chi tiết dòng bị từ chối (tối đa số lỗi được trả trong body) | Chỉ giữ/đưa **các dòng bị từ chối** sang bước sửa và retry |
| InfluxDB 3 Core `/api/v3/write_lp`, `accept_partial=false` | Toàn bộ batch bị từ chối nếu có lỗi | Sau khi sửa, gửi lại cả batch vì chưa dòng nào được ghi |
| InfluxDB 3 Core `/api/v2/write` hoặc `/write` tương thích | All-or-nothing; có dòng lỗi thì cả batch không được ghi; `accept_partial` bị bỏ qua | Sửa batch rồi gửi lại toàn batch |

### 6.1. Vì sao retry nguyên batch có thể tạo dữ liệu trùng?

Giả sử batch 100 dòng gửi đến `/api/v3/write_lp` với mặc định `accept_partial=true`. Server ghi thành công 98 dòng, từ chối 2 dòng do sai kiểu field và trả **400 partial write**. Nếu client coi mọi 400 là “chưa ghi gì” rồi gửi lại cả 100 dòng, 98 dòng hợp lệ bị gửi lần nữa. Trong InfluxDB 3 Core, việc ghi lại điểm trùng có những giới hạn về xác định giá trị field khi cùng khóa (mục 7); không được dựa vào hành vi overwrite để sửa một quy trình retry thiếu chính xác.

Xử lý chuẩn:

1. Đọc body của 400 và xác định các dòng bị từ chối.
2. Xác nhận endpoint đang dùng có **partial write** hay **all-or-nothing**.
3. Đánh dấu những dòng được xác nhận đã ghi; lưu riêng các dòng lỗi kèm nguyên nhân.
4. Sửa dữ liệu hoặc schema, sau đó gửi lại đúng tập dòng hợp lệ.

### 6.2. Chia batch khi gặp 413

HTTP `413 Request Entity Too Large` không phải lỗi để gửi lại cùng payload. Nếu batch có `N` dòng, chia thành các phần nhỏ hơn (ví dụ hai nửa) và gửi theo giới hạn kích thước đã biết. Giữ nguyên thứ tự/metadata cần thiết, không cắt chuỗi line protocol giữa một dòng và ghi nhận phần nào đã được xác nhận. Nếu server liên tục trả 413, tiếp tục giảm kích thước hoặc sửa giới hạn cấu hình; đừng lặp lại cùng kích thước.

Batch quá lớn cũng khiến một lỗi dữ liệu ảnh hưởng nhiều điểm hơn, tăng số dòng phải phân tích và làm thời gian phản hồi khó dự đoán. Chọn batch size bằng thử nghiệm với độ rộng point, payload nén, latency và thông lượng thật.

## 7. Gửi lại có an toàn không? Timestamp, điểm trùng và idempotency

**Idempotency** là tính chất gửi lại cùng một thao tác không tạo thêm tác dụng ngoài ý muốn. Với InfluxDB, điều này phụ thuộc vào **table/measurement, tag set, timestamp và field set**, chứ không chỉ vào HTTP method.

### 7.1. Giữ nguyên timestamp khi retry

Line protocol cho phép bỏ timestamp; khi đó server dùng thời gian hệ thống UTC tại máy nhận. Với một cảm biến, nếu mỗi lần retry tạo lại payload **không có timestamp**, server có thể gắn thời gian mới cho mỗi lần nhận. Một lần đo được gửi ba lần có thể trở thành ba điểm khác nhau.

Ví dụ **không phù hợp để retry một phép đo đã phát sinh ở nguồn**:

```text
sensor_temp,device_id=p07 temperature_c=38.4
```

Nếu gửi lại dòng trên nhiều giây sau đó, timestamp server gắn có thể khác nhau. Thay vào đó, nguồn/gateway tạo timestamp lúc quan sát và giữ nguyên trong queue:

```text
sensor_temp,device_id=p07 temperature_c=38.4 1735689600000000000
```

Mọi lần retry cho **cùng một phép đo** dùng đúng payload, tag set và timestamp đó. Đơn vị timestamp phải khớp precision của endpoint/client. Không tạo timestamp mới tại mỗi lần gửi lại.

### 7.2. Quy tắc điểm trùng khác nhau giữa các thế hệ

| Phiên bản | Danh tính điểm | Khi ghi cùng danh tính |
| --- | --- | --- |
| InfluxDB 1.x/2.x (TSM) | Measurement + tag set + timestamp | Field set cũ/mới được hợp nhất; nếu cùng field key, giá trị mới ghi đè giá trị cũ theo tài liệu 1.x/2.x |
| InfluxDB 3 Core | Table + tag set + timestamp | Field set được hợp nhất; nếu hai lần ghi đặt **cùng field** với giá trị khác nhau, giá trị nào được giữ **không được bảo đảm** |

Với InfluxDB 3 Core, **không dùng duplicate overwrite để duy trì trạng thái mới nhất**. Snapshot/flush/compaction và ingest node có thể khiến kết quả không theo thứ tự mà ứng dụng mong muốn. Dùng mẫu **append-only**: mỗi trạng thái thay đổi là một điểm với timestamp mới; khi cần xem trạng thái cuối, truy vấn theo thời gian. Với 1.x/2.x, overwrite theo điểm trùng được định nghĩa rõ hơn, nhưng vẫn phải giữ timestamp và field set đúng nếu muốn retry có thể lặp lại.

### 7.3. Field `event_id` không tự tạo khóa duy nhất

Trong InfluxDB, `event_id` được ghi thành **field** không làm danh tính điểm khác đi. Nếu cùng table, tag set và timestamp, hai event có `event_id` khác nhau vẫn có thể là điểm trùng. Đưa event ID thành tag có thể tạo định danh khác, nhưng cần cân nhắc số lượng giá trị tag, kích thước khóa và mẫu truy vấn; nó không thay thế được idempotency ở tầng message queue.

Với sự kiện cần đếm chính xác:

- Lưu event ID và offset/sequence ở nguồn hoặc message queue.
- Consumer chỉ ACK message sau khi write được xác nhận theo semantics của endpoint.
- Có kho dedup hoặc cơ chế idempotency ở pipeline khi cần bảo đảm mỗi event chỉ được áp dụng một lần.
- Ghi timestamp sự kiện ổn định, phân biệt event time với ingest time.
- Không coi InfluxDB là hệ thống unique constraint cho `event_id` dạng field.

### 7.4. Timeout không rõ kết quả: replay cùng payload, không tái tạo phép đo

Giả sử client gửi batch rồi timeout. Cách xử lý:

1. **Không tạo lại metric từ nguồn** nếu việc đó làm đổi timestamp hoặc giá trị; dùng lại batch đã lưu.
2. Giữ nguyên precision, measurement/table, tags, fields và timestamp.
3. Nếu endpoint báo partial write, chỉ phát lại dòng bị từ chối sau khi xử lý nguyên nhân.
4. Nếu dùng InfluxDB 3 Core, tránh hai batch cạnh tranh ghi giá trị khác nhau vào cùng khóa và field; dùng điểm mới theo thời gian cho thay đổi trạng thái.

### 7.5. Xác nhận ghi và durability ở InfluxDB 3 Core

Mặc định, InfluxDB 3 Core chờ dữ liệu được flush từ WAL ra object storage trước khi xác nhận write. Tùy chọn `no_sync=true` trả lời sớm hơn, trước khi WAL persistence hoàn tất; giảm latency nhưng tăng nguy cơ mất dữ liệu nếu server gặp sự cố trước khi dữ liệu được lưu bền vững. Với dữ liệu không thể tái tạo, **không bật no_sync chỉ để giảm số lần timeout**. Hãy phân biệt `204` với bảo đảm durability mà ứng dụng cần và kiểm tra chế độ write đã cấu hình.

## 8. Cấu hình Telegraf: retry, buffer và jitter

Telegraf có cơ chế delivery riêng: mỗi output giữ buffer, gửi batch theo `metric_batch_size`/`flush_interval`, và thử lại batch lỗi ở lần flush kế tiếp. Một cấu hình tham khảo cho **Telegraf 1.38+ ghi vào InfluxDB 3 Core**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "3s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  buffer_strategy = "disk"
  buffer_directory = "C:/ProgramData/telegraf/buffer"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "ops_metrics"
```

Đây là **ví dụ cấu hình lab/điểm bắt đầu**, không phải sizing production. Thư mục buffer phải được cấp quyền ghi cho tài khoản dịch vụ Telegraf, có dung lượng đủ lớn và được giám sát. Nếu server dùng TLS, cấu hình CA/chứng chỉ đúng; không tắt xác thực TLS chỉ để retry thành công.

Với **InfluxDB OSS 2.x**, chọn output `[[outputs.influxdb_v2]]` và cấu hình `organization`, `bucket`, `token` thay cho `database` của v3. Phải chọn output plugin tương ứng với phiên bản server; không sao chép nguyên cấu hình v3 sang 2.x.

### 8.1. Telegraf flush jitter không phải exponential backoff

`flush_jitter = "3s"` làm lệch thời điểm flush một khoảng ngẫu nhiên để các agent không gửi đồng thời. Đây là **jitter của lịch gửi định kỳ**; không phải một lịch backoff tăng dần cho từng request lỗi. Ví dụ nếu 5.000 Telegraf agent cùng flush mỗi 10 giây, jitter giúp phân tán đợt gửi, nhưng khi server trả lỗi nhiều lần, Telegraf vẫn xử lý theo buffer và chu kỳ flush của nó.

Tương tự, `startup_error_behavior = "retry"` (nếu plugin hỗ trợ) khiến Telegraf thử khởi động plugin lại ở mỗi chu kỳ gather/write; không nên mô tả nó như exponential backoff có cap/max attempts.

### 8.2. Buffer memory và disk

| Chiến lược | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- |
| `memory` (mặc định) | Nhanh, không cần volume riêng | Mất buffer khi Telegraf dừng; khi buffer đầy, drop metrics cũ nhất |
| `disk` | Ghi buffer của từng output vào WAL trong `buffer_directory`; có thể tiếp tục flush sau khi tiến trình khởi động lại | Dung lượng đĩa có thể tăng không giới hạn; cần theo dõi volume và tốc độ backlog |

Khi buffer đầy, Telegraf **loại bỏ metrics cũ nhất để nhường chỗ cho metrics mới**. Vì thế buffer không đồng nghĩa với delivery guarantee tuyệt đối. Muốn chịu outage lâu hơn, hãy tăng buffer có tính toán, bật disk buffer, dùng queue bền vững hoặc hạ tốc độ input; cần có cảnh báo khi buffer tăng và khi có metric bị drop.

Ở `buffer_strategy = "disk"`, Telegraf lưu buffer từng output thành write-ahead log trong `buffer_directory`; các mục được loại khỏi buffer khi write thành công. Sau khi khởi động lại, Telegraf ưu tiên flush dữ liệu đã tồn tại trước khi gửi dữ liệu mới. Tài liệu hiện hành lưu ý disk buffer **không tự giới hạn dung lượng đĩa**. Vì vậy:

- Theo dõi dung lượng và tốc độ tăng của `buffer_directory`.
- Đặt cảnh báo dung lượng còn trống và thời gian tồn đọng ước tính.
- Không đặt buffer trên volume tạm hoặc nơi bị xóa khi restart.
- Lập kế hoạch khi đĩa đầy: backpressure, thêm dung lượng, chuyển sang queue khác hoặc dừng thu thập có kiểm soát.
- Thử restart Telegraf trong lab và xác nhận backlog được gửi lại trước khi tin cậy cấu hình.

### 8.3. Startup retry khác retry khi write thất bại

Tùy plugin, `startup_error_behavior` điều khiển cách Telegraf xử lý lỗi lúc plugin khởi động:

| Giá trị | Hành vi |
| --- | --- |
| `error` | Mặc định; Telegraf dừng khi plugin không khởi động được |
| `ignore` | Vô hiệu hóa plugin và tiếp tục các plugin khác |
| `retry` | Thử khởi động lại plugin ở mỗi chu kỳ gather/write cho đến khi thành công |
| `probe` | Thử probe nếu plugin hỗ trợ; nếu không hỗ trợ, hành vi tương tự ignore |

`startup_error_behavior = "retry"` không đồng nghĩa có exponential backoff theo số lần thử; tài liệu mô tả retry ở mỗi chu kỳ gather/write. Phân biệt lỗi **plugin không khởi động được** với lỗi **một batch output không ghi được** khi thiết kế giám sát.

### 8.4. Ước tính thời gian buffer chịu được outage

Giả sử một output nhận `R = 200 metrics/giây`, `metric_buffer_limit = 10.000 metrics`. Bỏ qua biến động batch, thời gian buffer có thể giữ dữ liệu xấp xỉ:

```text
buffer_horizon ≈ metric_buffer_limit / incoming_rate
               ≈ 10,000 / 200
               ≈ 50 seconds
```

Đây là ước tính đơn giản. Nếu một metric chứa nhiều field, byte/metric thay đổi; nhiều output có buffer riêng; input burst hoặc flush thành công một phần làm thời gian thực tế khác đi. Muốn chịu outage 30 phút ở tốc độ 200 metrics/giây, chỉ 10.000 metrics là không đủ; cần khoảng `200 × 1.800 = 360.000 metrics` (chưa tính headroom), hoặc một queue/buffer bền vững khác.

Không tăng buffer tùy tiện nếu không đo RAM/đĩa. Với disk buffer, giới hạn thực tế là dung lượng volume, chính sách vận hành và tốc độ flush backlog sau khi server hồi phục.

## 9. Thiết kế retry production cho luồng InfluxDB

Một chính sách production không chỉ là công thức backoff. Cần kết hợp retry, rate limit, concurrency, queue, batch, timestamp và giám sát.

### 9.1. Mẫu quyết định

| Tình huống | Retry client | Hành động song song |
| --- | --- | --- |
| Timeout/reset mạng, server 503 | Backoff + full jitter, tối đa số lần và deadline | Giữ batch; giảm concurrency nếu nhiều request cùng timeout |
| 429 do rate limit hoặc WAL buffer đầy | Tôn trọng `Retry-After`; retry sau thời gian server yêu cầu | Giảm tốc độ gửi, theo dõi queue và WAL/flush |
| 400 partial write ở `/api/v3/write_lp` | Không retry toàn batch | Xác nhận dòng được ghi, sửa và phát lại chỉ dòng bị từ chối |
| 400 ở endpoint all-or-nothing | Không retry khi chưa sửa | Sửa dòng lỗi; sau khi batch hợp lệ mới gửi lại toàn batch |
| 401/403 | Dừng retry | Cảnh báo cấu hình token/quyền; cập nhật secret |
| 413 | Không retry nguyên payload | Chia batch nhỏ hơn; giữ trạng thái từng phần |
| Hết attempts/deadline | Dừng request nóng | Chuyển durable queue/DLQ, cảnh báo backlog |
| Queue/buffer vượt ngưỡng | Không tạo thêm retry nóng | Backpressure, rate limit input hoặc tạm dừng consumer |

### 9.2. Circuit breaker và giới hạn đồng thời

Nếu tỷ lệ lỗi vượt ngưỡng trong một cửa sổ, **circuit breaker** có thể chuyển sang trạng thái open: tạm dừng gửi request mới trong một khoảng, giữ dữ liệu ở queue và chỉ cho một số request probe khi thử phục hồi. Khi probe thành công, chuyển half-open rồi đóng circuit. Điều này tránh tất cả worker liên tục đập vào server đang hỏng.

Kết hợp với:

- **Concurrency limit:** giới hạn số request đang bay cùng lúc; không để số worker tăng theo backlog vô hạn.
- **Rate limiter/token bucket:** giới hạn điểm/byte mỗi giây, giảm burst và giữ tải trong khả năng server.
- **Backpressure:** khi queue gần đầy, giảm tốc độ nhận từ upstream hoặc trả tín hiệu để upstream chậm lại.
- **Batch sizing:** batch đủ lớn để amortize HTTP overhead nhưng đủ nhỏ để giảm payload lỗi và thời gian xử lý.
- **Retry budget:** giới hạn tổng tỷ lệ request retry so với request gốc; khi vượt ngân sách, ưu tiên giữ dữ liệu và giảm tải thay vì thử thêm.

### 9.3. Không nhân retry qua nhiều tầng

Ví dụ một gateway có:

- HTTP client: tối đa 5 attempts.
- SDK: tự retry tối đa 3 attempts cho mỗi lần gọi.
- Proxy: tự thử lại 2 lần.

Một lỗi kéo dài có thể tạo tới `5 × 3 × 2 = 30` request tới server cho một batch. Để tránh, chọn một lớp sở hữu retry chính; các lớp khác chỉ timeout/propagate lỗi hoặc có retry budget tổng. Ghi rõ trong tài liệu vận hành **số lần thử hiệu dụng**, không chỉ cấu hình của một thư viện.

### 9.4. Theo dõi các chỉ số retry

Nên có ít nhất các chỉ số và log sau:

| Chỉ số | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| `write_attempts_total` theo status/endpoint | Tổng số lần gửi và phân loại lỗi | Tỷ lệ retry tăng đột ngột |
| `write_retries_total` | Số request gửi lại | Retry chiếm tỷ lệ cao so với write gốc |
| `retry_exhausted_total` | Batch hết attempts/deadline | Bất kỳ tăng trưởng bất thường hoặc vượt SLO |
| `write_latency` p50/p95/p99 | Thời gian phản hồi ghi | Tail latency tăng liên tục |
| `queue_depth` và `oldest_message_age` | Backlog và tuổi dữ liệu chờ | Queue tăng không giảm hoặc tuổi vượt SLA |
| `telegraf_buffer_size`/drop count | Buffer output và dữ liệu bị loại | Buffer gần đầy hoặc có drop |
| `partial_write_rejected_lines` | Số dòng bị từ chối trong partial write | Lỗi schema/serializer tăng |
| `http_429_total` / `http_503_total` | Tín hiệu throttling và server unavailable | Tăng đồng thời với backlog |

Log retry cần có `batch_id`, endpoint, database/bucket, số lần thử, status, thời gian chờ, số dòng trong batch và kết quả partial. Không ghi token, payload nhạy cảm hoặc dữ liệu cá nhân vào log. Một batch cần ID ổn định xuyên suốt retry để điều tra.

## 10. Bài lab: mô phỏng lỗi ghi và kiểm tra chính sách

Lab này là **bài thiết kế/thử nghiệm có kiểm soát**, không yêu cầu tạo lỗi trên server production. Dùng một database thử nghiệm, một client viết được và một batch có timestamp cố định. Chỉ thử trên InfluxDB phiên bản/endpoint mà bạn có quyền vận hành.

### 10.1. Chuẩn bị batch có timestamp cố định

Ví dụ line protocol:

```text
sensor_retry_lab,site=hn01,device_id=p07 temperature_c=38.4 1735689600000000000
sensor_retry_lab,site=hn01,device_id=p08 temperature_c=39.1 1735689600000000000
```

Lưu payload này trong một file/queue trước khi gửi. Nếu client timeout, **dùng lại cùng nội dung**; không tạo timestamp mới cho lần retry.

### 10.2. Cấu hình một chính sách minh họa

```yaml
retry:
  max_attempts: 5       # gồm cả lần gửi đầu tiên
  base_delay_ms: 500
  max_delay_ms: 8000
  jitter: full
  total_deadline_ms: 30000
  retryable_status:
    - 408
    - 429
    - 500
    - 502
    - 503
    - 504
  respect_retry_after: true
  exhausted_action: durable_queue
```

Đây là **cấu hình minh họa của ứng dụng**, không phải cấu hình InfluxDB hay Telegraf. Thêm phân loại lỗi mạng, xử lý 400 partial, auth/permission và 413 theo đúng endpoint; đừng đưa 400 vào danh sách retry chung.

### 10.3. Các tình huống cần thử

| Kịch bản | Cách tạo trong lab | Kết quả mong đợi |
| --- | --- | --- |
| Server tạm thời không sẵn sàng | Dùng endpoint thử nghiệm không có server, hoặc dừng service lab có kiểm soát | Client retry theo lịch jitter, hết ngân sách thì queue giữ batch |
| Server trả 429/503 và `Retry-After` | Dùng mock HTTP server trả status/header tương ứng | Client không gửi trước thời gian server yêu cầu |
| Token sai | Dùng token thử nghiệm không có quyền ghi | Dừng retry nóng; ghi nhận 401/403 và cảnh báo cấu hình |
| Một dòng sai kiểu trong `/api/v3/write_lp` | Gửi một batch có một field type conflict với `accept_partial=true` | Phân tích response 400; chỉ dòng lỗi đi vào luồng sửa |
| Payload quá lớn | Tăng kích thước batch trong mock/lab tới khi nhận 413 | Chia nhỏ batch; không gửi lại nguyên kích thước |
| Timeout sau khi server nhận request | Mock server ghi nhận body nhưng trì hoãn response vượt timeout client | Client replay **cùng payload/timestamp**, không tạo timestamp mới |
| Telegraf mất kết nối | Dừng Core lab, giữ Telegraf hoạt động với buffer có giám sát, rồi khởi động lại Core | Buffer tăng, flush sau khi server hồi phục; kiểm tra không có drop |

### 10.4. Tiêu chí đánh giá

1. Số request tối đa không vượt `max_attempts` ở client sở hữu retry.
2. Thời gian chờ tăng theo cap và được phân tán bởi jitter; không có vòng lặp retry tức thời.
3. `Retry-After` được tôn trọng; deadline hết thì dữ liệu vẫn còn trong queue.
4. 400 partial không khiến toàn bộ batch được gửi lại một cách mù quáng.
5. Timestamp của cùng một phép đo không thay đổi giữa các lần retry.
6. 401/403/404 và lỗi schema được phân loại là lỗi cần sửa, không retry vô hạn.
7. Buffer/queue có chỉ số giám sát và cảnh báo khi gần đầy.

## 11. Bài tập tình huống

Một nhà máy có 4.000 gateway, mỗi gateway gửi 200 metrics mỗi 10 giây. Sau một đợt bảo trì, nhiều gateway đồng thời kết nối lại. Server InfluxDB 3 Core trả 429 trong giai đoạn WAL buffer đầy; một số batch cũng có dòng sai kiểu field. Client hiện tại retry nguyên batch mỗi 100 ms, không có giới hạn.

Hãy đề xuất:

1. Phân loại 429 và lỗi type conflict; lỗi nào retry, lỗi nào phải sửa?
2. Chọn `max_attempts`, `base_delay`, `cap`, `total_deadline` và jitter. Giải thích vì sao đây chỉ là giá trị khởi đầu cần benchmark.
3. Xử lý `Retry-After` nếu server gửi; làm gì khi giá trị đó vượt deadline?
4. Thiết kế queue/disk buffer và backpressure để giữ dữ liệu qua outage dài hơn ngân sách retry.
5. Nếu dùng `/api/v3/write_lp` với `accept_partial=true`, làm sao tránh gửi lại 98 dòng đã ghi khi 2 dòng bị từ chối?
6. Timestamp nào phải giữ ổn định khi retry? Vì sao field `event_id` không đủ để deduplicate event?
7. Chỉ số nào chứng minh retry storm đã được kiểm soát và dữ liệu không bị drop?

**Một phương án đạt yêu cầu** phải có retry có giới hạn và jitter, tôn trọng header, xử lý partial write theo dòng, giữ timestamp, và chuyển dữ liệu chưa thành công sang buffer/queue có giám sát. Chỉ tăng số lần retry mà không giảm tốc độ khi server quá tải chưa giải quyết được nguyên nhân.

## 12. Tài liệu chính thức để kiểm chứng

1. [Telegraf — The data pipeline and buffering/delivery](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/): output buffer, retry ở flush kế tiếp, memory/disk buffer và hành vi khi đầy.
2. [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): batch, flush, buffer limit và partial write theo output plugin.
3. [Telegraf — Common plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/): `flush_jitter`, `metric_batch_size`, `metric_buffer_limit` và `startup_error_behavior`.
4. [InfluxDB OSS 2.x — Write API](https://docs.influxdata.com/influxdb/v2/api/write/): `/api/v2/write`, HTTP status, Cloud quota và `Retry-After`.
5. [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/): endpoint, status và tùy chọn ghi.
6. [InfluxDB 3 Core — v3 write_lp API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/): `accept_partial`, `no_sync`, precision và response partial.
7. [InfluxDB 3 Core — Troubleshoot write failures](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/): HTTP status, `Retry-After`, lỗi schema và write performance.
8. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): giới hạn WAL buffer và phản hồi 429 trong Core 3.12+.
9. [InfluxDB 3 Core — Duplicate points in line protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): danh tính điểm và tính không xác định khi ghi trùng field.
10. [InfluxDB OSS 2.x — Duplicate points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/): cách hợp nhất field set khi ghi điểm trùng ở 2.x.

**Ghi nhớ:** Retry chỉ dành cho lỗi có khả năng tạm thời. Hãy **giới hạn số lần và tổng thời gian**, tăng backoff, thêm jitter, tôn trọng `Retry-After`, xử lý partial write đúng endpoint và giữ payload/timestamp ổn định. Khi retry hết ngân sách, **giữ dữ liệu trong queue/buffer và phát tín hiệu vận hành**; đừng biến sự cố ghi thành mất dữ liệu âm thầm hoặc retry storm.
