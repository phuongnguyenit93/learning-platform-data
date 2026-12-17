# Thiết kế retry an toàn, idempotency và khôi phục theo checkpoint

## 1. Độ tin cậy vận hành bắt đầu từ khả năng chạy lại

Một pipeline **Data Engineering** có thể xử lý đúng dữ liệu trong điều kiện bình thường nhưng vẫn gây sai số nghiêm trọng khi gặp lỗi mạng, worker bị dừng hoặc job được chạy lại. Những tình huống phổ biến gồm:

- Ingestion lấy được một trang dữ liệu từ API, ghi xuống lakehouse rồi mất kết nối trước khi ghi nhận trang đã hoàn thành.
- Tác vụ Spark ghi thành công một micro-batch nhưng process chết trước khi checkpoint được cập nhật.
- Airflow retry một task làm mới bảng theo ngày; lệnh `INSERT INTO` chạy lần hai tạo bản ghi trùng.
- Consumer Kafka xử lý xong sự kiện thanh toán nhưng chưa commit offset; sau restart nó nhận lại sự kiện đó.
- Một job gửi thông báo tới hệ thống ngoài nhưng timeout: không biết bên nhận đã tiếp nhận yêu cầu hay chưa.
- Một thay đổi mã xử lý khiến trạng thái checkpoint cũ không còn tương thích với state schema mới.

**Retry an toàn** là thử lại sau lỗi trong những điều kiện không làm sai dữ liệu hoặc tăng tác dụng phụ ngoài dự kiến. **Idempotency** là thuộc tính khiến việc thực hiện lại cùng một thao tác logic không làm thay đổi kết quả sau lần áp dụng thành công đầu tiên. **Checkpoint** lưu trạng thái tiến độ hoặc trạng thái xử lý để khôi phục từ một điểm đã biết, tùy khả năng của engine và nguồn/sink.

Bài học thuộc chương **Độ tin cậy vận hành** của module `DATA_ENGINEERING`: thiết kế kho dữ liệu và lakehouse, xây dựng pipeline batch/streaming, điều phối, kiểm tra chất lượng, lineage và vận hành với dbt, Spark cùng các công cụ DataOps.

Sau bài học, người học có thể:

1. Mô tả những khoảng lỗi giữa đọc, biến đổi, ghi dữ liệu và xác nhận tiến độ.
2. Phân loại lỗi có thể retry, chọn backoff, timeout và ngân sách retry hợp lý.
3. Thiết kế khóa idempotency, thao tác ghi có thể chạy lại và kiểm soát dữ liệu trễ/ngoài thứ tự.
4. Phân biệt checkpoint với transaction, snapshot, backup, source offset và data contract.
5. Xây runbook phục hồi Spark/streaming/batch và kiểm chứng kết quả bằng đối soát dữ liệu.
6. Đặt kiểm tra CI/CD, cảnh báo và diễn tập lỗi để đo khả năng vận hành thực tế.

## 2. Mô hình lỗi: tại sao “task thành công” không đủ?

Một thao tác xử lý thường đi qua các bước:

```mermaid
sequenceDiagram
    participant S as Source
    participant W as Worker
    participant D as Data sink
    participant C as Checkpoint/offset
    S->>W: Đọc tập bản ghi B
    W->>W: Kiểm tra và biến đổi B
    W->>D: Ghi kết quả B
    D-->>W: Xác nhận commit
    W->>C: Lưu tiến độ B đã hoàn thành
    C-->>W: Xác nhận checkpoint
```

Sự cố có thể xảy ra ở bất kỳ ranh giới nào. Nếu sink đã commit nhưng checkpoint chưa lưu, hệ thống sẽ có lý do đọc lại cùng dữ liệu trong lần chạy sau. Nếu checkpoint được nâng quá sớm trước khi sink bền vững, hệ thống có thể **bỏ sót dữ liệu**. Vì vậy thiết kế phải quyết định rõ **đâu là điểm commit**, điều gì có thể được lặp lại và làm sao phát hiện kết quả đã tồn tại.

### Các mốc lỗi cần phân biệt

| Thời điểm lỗi | Trạng thái có thể xảy ra | Nguy cơ khi restart | Kiểm soát cần có |
| --- | --- | --- | --- |
| Trước khi đọc dữ liệu | Không có tác dụng | Đọc từ điểm an toàn | Bảo đảm nguồn còn dữ liệu |
| Sau khi đọc, trước khi ghi | Chưa ghi sink | Đọc/biến đổi lại | Hàm transform xác định, input ổn định |
| Trong lúc ghi | Commit có thể xảy ra một phần hoặc chưa rõ | Ghi thiếu hoặc ghi trùng | Transaction, staging, kiểm tra trạng thái commit |
| Sau khi sink commit, trước checkpoint | Dữ liệu đã tồn tại, tiến độ chưa ghi | Lặp thao tác ghi | Idempotent upsert/merge, ledger, dedup |
| Sau checkpoint, trước tác dụng phụ khác | Dữ liệu xong nhưng gửi thông báo chưa xong | Bỏ sót tác dụng phụ | Transactional outbox hoặc workflow bù trừ |
| Sau khi hoàn tất mọi bước | Kết quả ổn định | Retry do tín hiệu thất lạc | Kết quả truy vấn theo operation ID, không thực thi lặp |

Một nguồn lỗi quan trọng là **timeout không xác định kết quả** (*ambiguous outcome*). Khi ứng dụng timeout chờ warehouse hoặc API, thao tác có thể đã commit. Không được coi timeout đồng nghĩa “chưa xảy ra gì”.

## 3. Phân biệt delivery guarantee và thuộc tính của kết quả

Những thuật ngữ sau liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **At-most-once** | Có thể mất sự kiện nhưng không cố phát lại | Không phù hợp khi không được phép bỏ sót bản ghi |
| **At-least-once** | Có thể nhận/xử lý lại; tránh bỏ sót nếu nguồn còn dữ liệu và hệ thống chạy đúng | Consumer/sink phải xử lý trùng |
| **Exactly-once processing** | Một engine bảo đảm một số giai đoạn nội bộ có kết quả như xử lý một lần trong các điều kiện xác định | Không tự mở rộng sang API, email hay mọi sink ngoài engine |
| **Idempotency** | Áp dụng lại cùng thao tác logic cho cùng đối tượng có kết quả như lần đầu | Không đảm bảo thứ tự, tính nguyên tử hay loại bỏ dữ liệu thiếu |
| **Atomic transaction** | Một tập ghi cùng thành công hoặc cùng rollback trong ranh giới transaction | Không tự bao phủ hai hệ lưu trữ độc lập |
| **Checkpoint** | Ghi tiến độ/state để restart | Có thể lưu trạng thái tiến độ trước/sau sink, tùy connector/engine |
| **Reconciliation** | Đối chiếu bằng chứng nguồn/đích để phát hiện thiếu, trùng, sai lệch | Phải xác định phạm vi thời gian, khóa và chuẩn dữ liệu |

**“Exactly-once end-to-end” cần được chứng minh theo đường dữ liệu cụ thể.** Spark checkpoint hoặc Kafka transaction không làm mọi thao tác ghi HTTP, gửi email, ghi file và cập nhật database khác trở thành một transaction. Khi đi qua nhiều hệ thống, nên giả định có thể retry và thiết kế **kết quả idempotent**, cộng với đối soát định kỳ.

## 4. Đặt bất biến nghiệp vụ trước khi thiết kế retry

Thay vì bắt đầu bằng số lần thử, hãy xác định những điều **luôn phải đúng** sau khi retry hay khôi phục.

Ví dụ pipeline đơn hàng:

```text
PostgreSQL orders
    -> CDC/Kafka hoặc batch ingestion
    -> Spark làm sạch
    -> lakehouse.silver.orders_current
    -> dbt/warehouse.mart.fct_orders
    -> dashboard
```

Hợp đồng giả định:

- Mỗi `order_id` có **đúng một bản ghi hiện hành** trong bảng `orders_current`.
- Bản cập nhật mới hơn được nhận diện bằng `source_version` tăng đơn điệu theo từng `order_id`, không chỉ dựa vào giờ xử lý của worker.
- Mỗi sự kiện có `event_id` ổn định và có thể phát lại; nếu cùng `event_id` nhưng payload khác, đó là xung đột cần điều tra.
- `net_amount_vnd` lưu kiểu decimal, tính theo contract nghiệp vụ; không để retry thay đổi cách làm tròn.
- Mỗi partition ngày phải có dữ liệu hợp lệ, kiểm thử khóa và số lượng trước khi công bố.
- Tác dụng phụ như thông báo cho consumer được ghi nhận bằng event/operation ID và có cơ chế gửi lại mà không tạo tác động lặp.

Bất biến có thể viết thành test tự động:

```sql
-- Minh họa trên SQL có COUNT và GROUP BY phổ biến.
SELECT order_id, COUNT(*) AS n
FROM silver.orders_current
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Kỳ vọng **0 dòng** cho bảng snapshot hiện hành. Với bảng lịch sử nhiều phiên bản, phép kiểm tra đúng phải gồm `order_id` và `source_version`, không áp dụng máy móc truy vấn trên.

Nếu không định nghĩa rõ “khi nào hai lần chạy là cùng thao tác”, việc gắn `retries=5` chỉ khiến lỗi lặp xảy ra nhanh hơn.

## 5. Phân loại lỗi trước khi retry

| Loại lỗi | Ví dụ | Hành động phù hợp |
| --- | --- | --- |
| **Tạm thời (transient)** | Kết nối bị reset, HTTP 503, throttling 429, deadlock có thể chạy lại | Retry giới hạn, backoff + jitter, quan sát |
| **Ổn định/không thể sửa bằng retry** | Schema bắt buộc thiếu, credential sai quyền, SQL syntax lỗi, contract không khớp | Dừng, cảnh báo/đưa vào hàng chờ xử lý |
| **Kết quả không rõ (ambiguous)** | Client timeout sau `COMMIT`, API mất response | Tra cứu operation ID/trạng thái; retry chỉ khi idempotent |
| **Dữ liệu riêng lẻ không hợp lệ** | Một event sai kiểu, không đạt quality rule | Quarantine/DLQ có đủ ngữ cảnh, không quay vô hạn cả batch |
| **Giới hạn tài nguyên** | OOM vì skew, partition quá lớn | Điều chỉnh partition/tài nguyên hoặc logic; retry giống hệt có thể thất bại mãi |
| **Vi phạm tính tương thích** | Checkpoint state không đọc được sau nâng cấp | Phục hồi phiên bản tương thích hoặc migration state có kiểm chứng |
| **Hệ phụ thuộc mất dịch vụ lâu** | Sink không sẵn sàng, dịch vụ ngoài quá tải | Dừng theo retry budget/circuit breaker và cảnh báo |

Một lỗi HTTP 400 do payload sai thường không tự khỏi. HTTP 429 thường có thể retry nhưng cần tôn trọng `Retry-After` khi bên cung cấp trả về. Lỗi database serialization hoặc deadlock có thể thử lại **toàn bộ transaction**, sau khi đã đảm bảo tác dụng phụ bên ngoài không chạy lại vô kiểm soát.

### Những nguyên tắc bắt buộc

- **Timeout cho từng attempt:** không để một request treo vô hạn.
- **Số lần thử/hạn mức tổng:** không retry vô hạn trên worker.
- **Backoff và jitter:** tránh nhiều worker cùng bắn lại một thời điểm gây *retry storm*.
- **Phân loại exception:** không bắt tất cả lỗi rồi thử lại.
- **Idempotency trước retry:** ưu tiên bảo đảm kết quả ghi; nếu chưa biết commit thì tra cứu trạng thái.
- **Dừng khi hết ngân sách:** báo lỗi rõ để orchestration hoặc on-call xử lý.
- **Giữ nguyên operation identity:** số attempt có thể đổi; khóa idempotency của thao tác gốc không được đổi.

## 6. Thiết kế exponential backoff, jitter và retry budget

Với retry theo cấp số nhân, thời gian chờ cơ bản trước attempt tiếp theo có thể là:

\[
d_k = \min(d_{\mathrm{max}}, d_{\mathrm{base}} \times 2^{k-1})
\]

Trong đó `k = 1,2,...` là số lần retry sau lần thử đầu, `d_base` là thời gian cơ bản và `d_max` giới hạn trên. Với **full jitter**, lấy chờ ngẫu nhiên `U(0,d_k)`, giúp phân tán các yêu cầu cạnh tranh.

Ví dụ `d_base = 0,5s`, `d_max = 8s`: các trần chờ lần lượt là **0,5s; 1s; 2s; 4s; 8s**. Đó là **trần của mỗi lần chờ**, không phải thời gian chờ thực khi có jitter. Hãy tính cả timeout xử lý trong ngân sách tổng.

### Ví dụ Python retry cho thao tác đọc

Đoạn code dưới minh họa wrapper cho tác vụ **đọc từ một nguồn có thể gọi lại**, với lỗi tạm thời đã được client phân loại. Lệnh `fetch_page` phải có timeout ở tầng HTTP/database client.

```python
import random
import time

class TemporarySourceError(Exception):
    pass

def fetch_with_retry(fetch_page, max_attempts=5):
    for attempt in range(1, max_attempts + 1):
        try:
            return fetch_page()
        except TemporarySourceError:
            if attempt == max_attempts:
                raise
            cap_seconds = min(8.0, 0.5 * (2 ** (attempt - 1)))
            time.sleep(random.uniform(0.0, cap_seconds))

    raise RuntimeError("Không thể tới trạng thái này")
```

Code này không có retry budget tính theo đồng hồ và không xử lý `Retry-After`; sản phẩm thực tế cần bổ sung nếu phù hợp. Với orchestrator, nên tận dụng cơ chế retry của task và lịch trình để không chiếm worker chỉ nhằm `sleep` lâu. Đừng đặt **retry lồng nhiều tầng** (HTTP client × task × DAG × consumer) mà không tính giới hạn chung: 5 lần ở mỗi trong ba tầng có thể dẫn tới tối đa 125 attempt với cùng lỗi.

### Quy tắc chọn số lần thử

- Lỗi tạm thời kéo dài vài giây: số attempt ít với backoff thường phù hợp.
- Lỗi thiếu quyền, schema mismatch: fail fast và mở ticket.
- API có rate limit: tính dựa vào quota, `Retry-After`, số worker và concurrency.
- Job đã gần deadline freshness: quyết định dừng/retry theo **remaining retry budget**, không kéo dài vô hạn.
- Thao tác ghi có side effect: phải có idempotency key hoặc cơ chế tra cứu trạng thái trước khi tự động retry.

Không có cấu hình backoff “chuẩn” cho mọi hệ thống; sử dụng SLO và dữ liệu lỗi thực tế để hiệu chỉnh.

## 7. Thiết kế khóa idempotency ổn định

**Khóa idempotency** định danh một thao tác logic, để nhiều lần thực hiện lại cùng thao tác được nhận ra là tương đương.

Ví dụ:

| Hoạt động | Khóa phù hợp | Khóa dễ gây lỗi |
| --- | --- | --- |
| Nhận sự kiện CDC | `source_system + event_id` hoặc identifier CDC ổn định | `current_timestamp` lúc consumer nhận |
| Upsert đơn hiện hành | `order_id` cùng điều kiện `source_version` mới hơn | `task_attempt_id` |
| Ghi dữ liệu ngày | `data_product + business_date + contract_version` hoặc khóa snapshot được quản lý | Một UUID ngẫu nhiên mới ở mỗi retry |
| Gửi sự kiện downstream | `business_operation_id + event_type + revision` | ID mới được sinh mỗi lần HTTP retry |
| Batch streaming | `query_identity + batch_id` có thể hỗ trợ đánh dấu batch nếu checkpoint ổn định | Chỉ `batch_id` khi đổi checkpoint/query hoặc replay nguồn |

Một khóa idempotency **phải ổn định qua attempt**. Nếu lấy `run_id` mới của Airflow cho mỗi lần backfill cùng partition, hai lần chạy có thể trở thành hai thao tác khác nhau và ghi trùng dữ liệu. Ngược lại, nếu cố ý sửa dữ liệu lịch sử vì có phiên bản nghiệp vụ mới, cần **version/revision** rõ để không bị coi là duplicate cần bỏ qua.

### Ba thành phần cần đi cùng khóa

1. **Phạm vi uniqueness:** theo tenant, môi trường, nguồn, loại thao tác và tài sản đích; tránh đụng khóa giữa `dev`/`prod`.
2. **Payload fingerprint:** phát hiện cùng khóa nhưng payload khác (do nguồn sửa hay lỗi producer). Không dùng hash như cơ chế xác thực nguồn nếu thiếu chữ ký/quyền.
3. **Trạng thái bền vững:** `pending`, `applied`, `failed` hoặc ledger tương ứng được cập nhật theo transaction của effect nếu có thể.

Ví dụ hai request cùng `event_id=E102`: nếu cùng payload, bản sau có thể được xác nhận là duplicate; nếu một request có `amount=200000` và request khác `amount=300000` với cùng ID, không được âm thầm nhận request nào đến cuối. Cần ghi nhận xung đột, quarantine và điều tra nguồn.

### Idempotency khác deduplication

- **Deduplication** lọc các bản ghi cùng định danh ở một cửa sổ hoặc kho dữ liệu.
- **Idempotency** đảm bảo hiệu ứng của một thao tác lặp không làm thay đổi kết quả đã cam kết.
- Dedup trong RAM theo cửa sổ 10 phút có thể không loại được sự kiện phát lại sau 3 ngày.
- Một lệnh `UPSERT` có thể idempotent với cùng phiên bản, dù bản ghi vẫn đi qua pipeline nhiều lần.

Tùy bài toán, cần cả dedup trong micro-batch **và** merge có điều kiện ở sink. Bộ nhớ dedup cần chiến lược giữ trạng thái phù hợp thời hạn replay; đặt TTL quá ngắn có thể khiến bản phát lại xa hơn TTL tạo tác dụng phụ mới.

## 8. Bảo đảm nguyên tử với inbox/ledger và transaction

Một pattern phổ biến là lưu bằng chứng đã áp dụng sự kiện **trong cùng transaction** với thay đổi dữ liệu ở sink. Ví dụ bảng trong một cơ sở dữ liệu quan hệ hỗ trợ transaction:

```sql
-- SQL minh họa theo PostgreSQL, lược bớt index và policy.
CREATE TABLE processed_events (
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_system, event_id)
);

CREATE TABLE orders_current (
    order_id TEXT PRIMARY KEY,
    source_version BIGINT NOT NULL,
    net_amount_vnd NUMERIC(18,2) NOT NULL
);
```

Luồng xử lý sự kiện nên là:

```text
BEGIN TRANSACTION
  1. INSERT processed_events(source_system,event_id,payload_hash)
     với ON CONFLICT DO NOTHING.
  2. Nếu INSERT không tạo hàng mới:
       - đọc payload_hash đã lưu;
       - cùng hash -> duplicate, bỏ qua effect;
       - khác hash -> lỗi xung đột ID, không áp dụng.
  3. Nếu INSERT tạo hàng mới:
       - UPSERT orders_current theo order_id;
       - chỉ ghi khi source_version mới hơn bản hiện tại;
       - nếu có thông báo downstream, INSERT vào outbox trong transaction.
COMMIT
  4. Sau khi commit bền vững mới xác nhận nguồn/offset (theo connector).
```

**Điều kiện then chốt:** các bước ledger và cập nhật `orders_current` phải cùng một transaction của **một hệ lưu trữ** để rollback đồng thời. Nếu ghi ledger ở database A còn ghi bảng ở lakehouse B, đây không tự trở thành một transaction phân tán. Cần dùng sink có idempotency riêng, mô hình outbox hoặc giao thức commit được hệ thống hỗ trợ, sau đó đối soát.

Không nên chỉ đánh dấu `processed_events` trước rồi ghi sink ở transaction khác: process chết giữa hai bước sẽ khiến lần retry bị bỏ qua dù dữ liệu chưa được ghi.

### UPSERT có điều kiện với phiên bản nguồn

```sql
-- PostgreSQL: áp dụng bản mới hơn, tránh bản đến muộn ghi đè.
INSERT INTO orders_current (order_id, source_version, net_amount_vnd)
VALUES ('A02', 12, 200000.00)
ON CONFLICT (order_id) DO UPDATE
SET source_version = EXCLUDED.source_version,
    net_amount_vnd = EXCLUDED.net_amount_vnd
WHERE orders_current.source_version < EXCLUDED.source_version;
```

Chạy lại cùng `order_id=A02`, `source_version=12` không đổi kết quả. Một bản đến muộn với `source_version=11` cũng không ghi đè bản 12. Tuy nhiên, cần có quy tắc **bản cùng version nhưng payload khác**; query này tự nó không phát hiện xung đột, vì vậy ledger/fingerprint hoặc kiểm tra bổ sung vẫn cần.

Cột `source_version` chỉ có giá trị khi producer bảo đảm thứ tự tăng có ý nghĩa. Dùng một `updated_at` không chuẩn hóa, có timestamp trùng hoặc đồng hồ lệch có thể làm cơ chế chống ghi đè sai. Với CDC, ưu tiên offset/LSN/sequence và khóa phù hợp semantics của nguồn.

## 9. Transactional outbox cho tác dụng phụ ngoài sink

Một pipeline có thể cần ghi bảng rồi phát sự kiện “orders.updated” hoặc gọi dịch vụ bên ngoài. Nếu gửi trước khi commit DB, consumer nhận thông báo về dữ liệu chưa tồn tại. Nếu gửi sau commit nhưng process chết, thông báo có thể bị bỏ sót.

**Transactional outbox** giải quyết khoảng hở giữa thay đổi trong database và yêu cầu phát thông báo:

```mermaid
flowchart LR
    A["Xử lý sự kiện"] --> T["Một DB transaction"]
    T --> D["Cập nhật bảng nghiệp vụ"]
    T --> O["Ghi outbox với message_id ổn định"]
    O --> P["Relay đọc outbox"]
    P --> Q["Broker hoặc API"]
    Q --> C["Consumer dedup theo message_id"]
    P --> R["Đánh dấu trạng thái phát sau khi có xác nhận"]
```

- Bảng nghiệp vụ và outbox được ghi **cùng transaction**.
- Relay có thể bị crash sau khi gửi thành công nhưng trước khi đánh dấu đã gửi, nên nó sẽ **gửi lại**.
- Vì vậy đích nhận cần chấp nhận at-least-once, dedup theo `message_id` và xử lý hiệu ứng idempotent.
- Nếu outbox được đẩy sang hai hệ khác nhau, không mặc nhiên có commit nguyên tử ở bên ngoài.
- Outbox cần giám sát backlog, thời gian trễ, retry, dead-letter và retention.

Pattern này đặc biệt quan trọng khi pipeline data engineering kích hoạt downstream API, cập nhật data share hay xuất bản sự kiện cho hệ vận hành. **Đừng gửi email, gọi webhook hoặc thực hiện thanh toán trực tiếp trong một hàm Spark có thể bị engine chạy lại** nếu chưa có cơ chế bảo vệ thích hợp.

## 10. Checkpoint ghi gì và không ghi gì?

Checkpoint có thể là:

- **Source offset/cursor:** Kafka partition-offset, API page token, CDC LSN hoặc batch watermark.
- **Tiến độ xử lý:** batch ID, task state, partition đã commit.
- **State của phép biến đổi:** key-value state phục vụ streaming aggregation, join, dedup và watermark.
- **Metadata khôi phục:** schema state, phiên bản query và thông tin sink theo cách engine triển khai.

Checkpoint **không tự động là bản sao dữ liệu nguồn**, cũng không thay thế snapshot/backup của bảng đích. Nó là một phần của trạng thái khôi phục. Nếu nguồn xóa dữ liệu trước khi job kịp replay, dù checkpoint còn nguyên cũng có thể không phục hồi được.

### Điều kiện để checkpoint đáng tin cậy

| Điều kiện | Lý do |
| --- | --- |
| Lưu ở nơi bền vững, không nằm trong thư mục tạm của worker | Worker mất không đồng nghĩa mất tiến độ |
| Prefix riêng theo môi trường và identity của query | Ngăn dev/staging/prod ghi đè state nhau |
| Quyền ghi/đọc hạn chế, audit xóa/sửa | Tránh mất tiến độ hoặc truy cập trái phép |
| Có version/compatibility với state schema | Query đổi operator/state có thể không đọc checkpoint cũ |
| Có lịch sử/source retention đủ dài cho khả năng replay | Không thể khôi phục sự kiện đã bị xóa khỏi nguồn |
| Có kế hoạch khôi phục checkpoint hoặc rebuild từ nguồn | Hỏng/mất checkpoint không nên dẫn đến xóa và chạy thử tùy tiện |
| Gắn với code/config release và query identity | Biết checkpoint thuộc phiên bản xử lý nào |

Một checkpoint path của Spark Structured Streaming không nên dùng lại cho query khác một cách tùy tiện. Thay toán tử trạng thái, schema state, nguồn đọc, sink hoặc một số cấu hình có thể khiến restart không được hỗ trợ hoặc tạo kết quả sai; cần kiểm tra tính tương thích theo engine/version đang dùng và thử trên staging.

## 11. Cửa sổ lỗi giữa sink commit và checkpoint

Xét micro-batch `B57`:

| Thời điểm (UTC giả định) | Hành động | Trạng thái bền vững |
| --- | --- | --- |
| 08:00:00 | Đọc `B57` từ Kafka | Checkpoint vẫn ở `B56` |
| 08:00:10 | Transform `B57` | Chưa có commit đích |
| 08:01:10 | Sink commit dữ liệu `B57` | Bảng đích đã cập nhật |
| 08:01:11 | Worker bị dừng trước khi ghi checkpoint mới | Checkpoint còn ở `B56` |
| 08:03:00 | Restart, engine phát lại `B57` | Đầu vào được xử lý lại |
| 08:03:20 | Sink xử lý idempotent, checkpoint tiến lên `B57` | Dữ liệu cuối đúng một lần về mặt hiệu ứng |

Nếu sink dùng `INSERT APPEND` không có khóa, bản phát lại có thể ghi trùng. Nếu dùng transactional MERGE có điều kiện trên khóa ổn định, kết quả sau retry giữ nguyên.

**Lưu ý:** thứ tự lưu state và checkpoint thực tế khác nhau theo engine/connector/sink. Bảng chỉ diễn tả một *failure window* phổ biến, không phải mô tả mọi triển khai Spark/Kafka. Kết quả chính xác phụ thuộc protocol commit của sink và cách engine quản lý batch.

### Các chiến lược xử lý

- **Sink idempotent:** thao tác ghi được xác định bằng khóa nghiệp vụ và phiên bản nguồn.
- **Batch ledger:** lưu `(query_id,batch_id)` đã hoàn tất theo ranh giới transaction nếu sink hỗ trợ.
- **Transactional sink/commit protocol:** dùng cơ chế atomically publish/replace theo engine và table format, không tự giả định nhiều đích ghi cùng nguyên tử.
- **Reconciliation:** sau restart đối chiếu số sự kiện duy nhất, khóa và aggregate; phát hiện sai lệch do bug hoặc nguồn đến muộn.

## 12. Spark Structured Streaming với `foreachBatch`

`foreachBatch` cho phép dùng DataFrame micro-batch để ghi ra một hệ lưu trữ. Callback có thể được gọi lại cho cùng batch khi có lỗi. Vì vậy **người viết callback phải bảo đảm tính idempotent của sink**.

Ví dụ giả định:

- DataFrame đầu vào `events` đã được parse và kiểm tra schema.
- Có `order_id`, `event_id`, `source_version` (số nguyên tăng cho từng order), `net_amount_vnd`.
- Sink là một bảng Delta có giao diện `MERGE`; cột nguồn và bảng đích tương thích.
- Cùng một `order_id, source_version` không có payload mâu thuẫn; xung đột được kiểm tra/quarantine ở tầng trước.
- Toán tử logic cập nhật một bản ghi hiện hành, không xử lý delete event trong ví dụ.

```python
# Ví dụ minh họa: PySpark + Delta Lake; cần kiểm tra bản hỗ trợ MERGE.
from delta.tables import DeltaTable
from pyspark.sql import Window
from pyspark.sql import functions as F

TARGET = "prod_silver.orders_current"
CHECKPOINT = "s3a://lake-prod/checkpoints/orders_current_v1"

def apply_microbatch(micro_batch_df, batch_id: int):
    # Mỗi khóa tối đa một dòng nguồn cho MERGE trong một micro-batch.
    window = Window.partitionBy("order_id").orderBy(
        F.col("source_version").desc(),
        F.col("event_id").desc(),
    )
    latest = (
        micro_batch_df
        .withColumn("_rank", F.row_number().over(window))
        .filter(F.col("_rank") == 1)
        .drop("_rank")
    )

    target = DeltaTable.forName(micro_batch_df.sparkSession, TARGET)
    (
        target.alias("t")
        .merge(latest.alias("s"), "t.order_id = s.order_id")
        .whenMatchedUpdateAll(
            condition="s.source_version > t.source_version"
        )
        .whenNotMatchedInsertAll()
        .execute()
    )

query = (
    events.writeStream
    .foreachBatch(apply_microbatch)
    .option("checkpointLocation", CHECKPOINT)
    .start()
)
```

Đoạn code **chỉ minh họa cơ chế merge idempotent**, chưa phải production-ready: cần có streaming source `events`, dependency Delta Lake, schema tương ứng, quyền trên table storage, xử lý null, xóa, kiểm tra xung đột event version, dữ liệu đến muộn, giám sát và error handling. Với một số cấu hình, cần materialize/caching đúng cách để tránh tính lại DataFrame khi MERGE chạy nhiều bước; đo performance trên phiên bản engine đang dùng.

Tại sao ví dụ **không** dùng riêng `batch_id` để quyết định bỏ qua? `batch_id` có ý nghĩa trong phạm vi một query/checkpoint nhất định, có thể lặp lại hoặc không còn tương ứng với cùng dữ liệu nếu checkpoint bị thay, nguồn/logic bị chỉnh hoặc replay được khởi tạo theo cách khác. Đối với bảng hiện hành, `order_id + source_version` mới là điều kiện giữ trạng thái cuối khi batch được xử lý lại.

Nếu thực hiện **append-only event ledger**, cần khóa `event_id` ổn định thay vì dùng điều kiện `source_version` ghi đè bản hiện hành. Nếu dữ liệu có nhiều event cho một khóa trong cùng batch, hãy giải quyết thứ tự và kiểm tra conflict trước `MERGE`.

### Những điểm dễ nhầm của `foreachBatch`

- Callback được gọi với `batch_id`; chỉ viết `print(batch_id)` không tạo idempotency.
- Nếu sink thứ nhất thành công nhưng sink thứ hai thất bại, lần chạy lại cần hai sink đều chịu được retry hoặc có workflow giao dịch/bù trừ.
- Gọi API không idempotent trong callback làm tăng rủi ro tác dụng phụ nhiều lần.
- Xóa checkpoint để “chạy lại từ đầu” có thể làm replay cùng dữ liệu; phải chắc chắn nguồn còn sự kiện, sink xử lý trùng và state đã được chuẩn bị.
- State của streaming aggregation/join và nguồn offset có những hạn chế riêng khi thay query; cần test restart trên đúng engine và connector.
- Trạng thái `query.isActive` chỉ cho biết query đang chạy, không chứng minh mọi event đã nằm trong sink hoặc chất lượng đúng.

## 13. Kafka offset, transaction và sink bên ngoài

Kafka consumer có thể commit offset theo từng partition. Nhưng việc ghi dữ liệu vào một database/lakehouse bên ngoài **không tự động** nằm trong cùng transaction với Kafka offset.

Ví dụ consumer lấy event `E102`:

```text
1. poll E102
2. ghi E102 vào warehouse
3. commit Kafka offset
```

Nếu crash sau bước 2, trước bước 3, event được giao lại. Giải pháp thường là sink idempotent. Nếu chuyển thứ tự để commit offset trước bước 2, crash có thể làm mất dữ liệu tại sink.

Một số công cụ Kafka hỗ trợ transaction cho **đọc/xử lý/ghi giữa Kafka topics** trong điều kiện cụ thể; điều đó **không kéo theo** một transaction với HTTP API, email hay warehouse bên ngoài. Nếu dùng Kafka Streams hoặc framework khác, cần xác định rõ giới hạn bảo đảm của connector và cấu hình đang sử dụng.

### Offset không phải khóa nghiệp vụ

Kafka offset là vị trí trong một partition của topic. Nó có ích cho replay, nhưng:

- Cùng một sự kiện nghiệp vụ có thể bị producer gửi hai lần ở **hai offset khác nhau**.
- Tái tạo topic hoặc thay partition có thể đổi offset của dữ liệu tương đương.
- Event được chuyển qua nhiều topic sẽ không giữ cùng `topic/partition/offset`.
- Nếu consumer group thay đổi, tập offset khởi đầu có thể khác; phải chủ động chọn và kiểm tra.

Do đó cần cả **offset để khôi phục tiến độ** và **event/business ID để chống tác dụng phụ trùng** khi đúng với ngữ nghĩa dữ liệu.

## 14. Batch ingestion và backfill idempotent

Không chỉ streaming mới cần retry an toàn. Một job batch đọc `orders` vào ngày `2027-04-08` có thể thất bại sau khi ghi một phần partition.

### Mẫu xử lý an toàn theo partition

```text
Chọn business_date = 2027-04-08 và source snapshot/cursor đã xác nhận
    -> đọc dữ liệu cùng phạm vi
    -> transform bằng phiên bản code/contract cụ thể
    -> kiểm tra khóa, schema, số lượng, aggregate
    -> ghi vào staging hoặc transaction riêng
    -> atomic publish/replace partition nếu table format hỗ trợ
    -> đánh dấu partition hoàn tất cùng run metadata
    -> phát thông báo downstream qua cơ chế an toàn
```

Điểm quan trọng:

- **Phạm vi xử lý cố định:** dùng `business_date`/source snapshot do orchestrator cấp, không dựa vào `today()` bên trong task nếu đang backfill.
- **Không append vô điều kiện:** retry sẽ ghi trùng các hàng đã commit.
- **Đừng coi mọi `INSERT OVERWRITE` là nguyên tử:** phụ thuộc engine, table format, concurrent writers và cơ chế catalog. Ưu tiên thao tác transaction có hỗ trợ atomic replacement/merge.
- **Dữ liệu đến muộn:** nếu partition được cập nhật thêm sau khi chốt, cần quy tắc reprocess/merge và cách xác định bản hợp lệ cuối.
- **Không đánh dấu hoàn tất sớm:** metadata “partition done” phải được ghi sau khi output đã publish thành công hoặc cùng ranh giới transaction được hỗ trợ.
- **Có khóa và kiểm thử:** đối chiếu với nguồn theo bản snapshot xác định; ghi số lượng input/output, checksum/aggregate và window.

### Tham số cho lần chạy có thể tái lập

| Trường | Ví dụ | Vì sao cần |
| --- | --- | --- |
| `business_date` | `2027-04-08` | Phạm vi dữ liệu không đổi qua attempt |
| `source_snapshot_id` | `snap-1042` | Chạy lại đọc cùng dữ liệu nguồn nếu khả thi |
| `transform_version` | `orders-clean-v3` | Biết logic đã dùng |
| `target_partition` | `dt=2027-04-08` | Ghi đúng nơi, tránh phân vùng theo ngày thực thi |
| `operation_key` | `orders:prod:2027-04-08:v3` | Định danh thao tác logic |
| `task_attempt` | `2` | Phục vụ observability, **không** thay operation key |

Nếu cùng partition cần được sửa bởi phiên bản logic mới, phải có kế hoạch migration/revision; không làm “vô hình” bản sửa bằng cách tái sử dụng mù quáng khóa thao tác cũ.

### dbt incremental và retry

Với dbt, materialization `incremental` có thể sử dụng chiến lược `merge`, `delete+insert`, `insert_overwrite` hoặc append tùy adapter/phiên bản. Khai báo `unique_key` giúp một số chiến lược nhận diện dòng đích nhưng **không tự kiểm tra dữ liệu nguồn đã duy nhất**, cũng không bảo đảm mọi adapter/strategy đều idempotent.

Ví dụ ý tưởng:

```sql
-- SQL logic của model, cú pháp template do dbt giải quyết.
SELECT
    order_id,
    completed_at,
    net_amount_vnd,
    source_version
FROM {{ source('silver', 'orders_clean') }}
```

Một model incremental cần được kết hợp với chiến lược materialization phù hợp, test uniqueness trên dữ liệu nguồn, điều kiện window/late data và kiểm thử replay. Không chỉ thêm `unique_key: order_id` rồi kết luận chạy lại sẽ an toàn.

Với rebuild/full refresh, cần xét việc publish bảng mới, quyền, downstream cache và snapshot/restore. Nếu cần giữ dữ liệu cũ cho consumer, sử dụng versioned table/view hoặc quy trình cutover có kiểm soát.

## 15. Orchestrator: retry một task không có nghĩa retry an toàn

Airflow hoặc hệ điều phối tương đương quản lý số attempt, lịch backoff, trạng thái DAG và dependency. Tuy nhiên nó không biết câu lệnh SQL hoặc API bên trong có idempotent hay không.

### Một thiết kế task phù hợp

| Trách nhiệm | Đề xuất |
| --- | --- |
| Xác định phạm vi | Orchestrator truyền logical date/window và source snapshot/cursor |
| Xác thực cấu hình | Kiểm tra environment, resource, identity, contract và sink |
| Thực thi | Job thực hiện phép biến đổi và ghi bền vững có idempotency |
| Retry | Chỉ lỗi được phân loại, có budget/backoff và quan sát |
| Đánh dấu kết quả | Sau khi commit và test tối thiểu đã đạt |
| Downstream | Chỉ mở khi sản phẩm dữ liệu được công bố đạt tiêu chí |
| Backfill | Phê duyệt phạm vi và kiểm tra ảnh hưởng downstream |
| Sự cố | Lưu run ID/attempt, input/output, state và hành động xử lý |

Ví dụ một DAG chạy hàng ngày có ba task:

```mermaid
flowchart LR
    A["extract(date, snapshot)"] --> B["transform_and_publish(date)"]
    B --> C["validate_and_release(date)"]
    C --> D["notify_consumers qua outbox"]
```

Nếu `B` chạy lại, nó phải nhận **cùng logical date** và cùng nguồn snapshot/cursor được kiểm soát. Nếu `C` thất bại sau khi bảng đã publish, retry `C` không nên làm `B` tự ghi chồng thêm dữ liệu trừ khi workflow yêu cầu và an toàn.

### Chú ý side effect theo attempt

Một số task gửi email/Slack/webhook trong cùng hàm transform. Retry hoặc backfill có thể gửi nhiều lần. Hãy tách tác dụng phụ khỏi bước biến đổi và dùng outbox/operation key hoặc trạng thái giao dịch có thể đối chiếu. Retry của orchestrator cũng không thay thế việc kiểm tra duplicate **bên trong sink**.

## 16. Khôi phục theo checkpoint: runbook có thể thực hiện

Khi một streaming job thất bại, **không xóa checkpoint theo phản xạ**. Trước tiên xác định phạm vi và giữ nguyên bằng chứng:

1. **Cô lập phạm vi:** môi trường, query/job ID, version code, topic/source, sink và checkpoint path.
2. **Đánh giá sự cố:** process chết tạm thời, permission lỗi, source retention hết hạn, state schema thay đổi, checkpoint bị hỏng hay sink data sai?
3. **Bảo toàn bằng chứng:** giữ log run, checkpoint manifest/backup khả dụng, source offsets, sink snapshot, code/config revision. Không ghi secret vào incident.
4. **Đo điểm bền vững:** batch/offset nào đã commit tại sink, checkpoint nào xác nhận, có giao dịch dở dang hoặc output trùng không?
5. **Chọn chiến lược phục hồi:** restart cùng query và checkpoint; rollback code tương thích; restore checkpoint đã kiểm chứng; hoặc tạo pipeline/replay mới với nguồn có đủ dữ liệu.
6. **Kiểm tra điều kiện:** source events còn trong retention? state schema còn đọc được? sink có idempotent? có consumer nhạy cảm với việc dữ liệu đổi?
7. **Chạy có giám sát:** giới hạn phạm vi/tốc độ nếu cần, kiểm tra lag, throughput, lỗi parse, DLQ và kết quả MERGE.
8. **Đối soát sau phục hồi:** count distinct event ID, business keys, source versions, tổng tiền, freshness, lineage và downstream.
9. **Xác nhận owner và đóng incident:** lưu nguyên nhân, khoảng thời gian ảnh hưởng, dữ liệu khôi phục và lỗ hổng cần sửa.

### Ma trận chọn cách phục hồi

| Tình huống | Phương án thường phù hợp | Điều cần tránh |
| --- | --- | --- |
| Worker bị restart, checkpoint hợp lệ | Restart cùng query/config tương thích từ checkpoint cũ | Reset offset tùy tiện |
| Sink đã ghi nhưng checkpoint chưa cập nhật | Replay và dùng sink idempotent, sau đó đối soát | Append thêm các bản ghi đã có |
| Checkpoint bị hỏng | Khôi phục từ bản backup nhất quán hoặc rebuild có kế hoạch | Xóa checkpoint rồi cho rằng dữ liệu vẫn đủ |
| Thay stateful operator/schema không tương thích | Rollback code hoặc migration state/replay có kiểm chứng | Buộc engine đọc state không tương thích |
| Kafka retention đã xóa offset cần replay | Tìm nguồn CDC/snapshot/backfill khác, xác định khoảng không thể phục hồi | Khẳng định “đã khôi phục đủ” chỉ vì job chạy lại |
| Sink có dữ liệu sai lịch sử | Snapshot/restore hoặc correction/backfill với owner phê duyệt | Chỉ rollback code mà không sửa dữ liệu |
| External API đã xử lý nhưng response thất lạc | Tra cứu trạng thái bằng idempotency key; retry an toàn | Tạo operation ID mới ở lần retry |

**Điểm cần phân biệt:** checkpoint thường ghi **trạng thái để tiếp tục**, còn backup/snapshot dùng **khôi phục dữ liệu/trạng thái đã mất**. Cần kế hoạch kiểm thử cả hai, kể cả quyền truy cập bản backup và thời gian khôi phục.

### RPO và RTO

- **RPO (Recovery Point Objective):** lượng dữ liệu hoặc khoảng thời gian mất mát tối đa có thể chấp nhận theo mục tiêu phục hồi.
- **RTO (Recovery Time Objective):** thời gian khôi phục dịch vụ tối đa theo mục tiêu.
- **Freshness SLO:** thời gian dữ liệu phải được cập nhật để consumer sử dụng; liên quan nhưng không đồng nghĩa RTO/RPO.

Ví dụ giả định: job streaming đặt mục tiêu RPO = 0 đối với các event còn lưu trong nguồn và được bảo đảm replay, RTO = 30 phút, freshness chậm tối đa 10 phút trong trạng thái bình thường. Đây là **mục tiêu minh họa**; để đạt được phải có retention phù hợp, sink idempotent, failover và diễn tập, không tự suy từ việc đã cấu hình checkpoint.

## 17. Dữ liệu đến muộn, out-of-order và watermark

Retry có thể giao lại event cũ; **late event** có thể là dữ liệu mới hợp lệ nhưng có event time cũ; hai tình huống không hoàn toàn giống nhau.

Ví dụ một đơn hàng:

| Sự kiện | `event_id` | `source_version` | Thời điểm đến | Ý nghĩa |
| --- | --- | ---: | --- | --- |
| E100 | `e100` | 10 | 08:00 | Giá trị ban đầu |
| E102 | `e102` | 12 | 08:02 | Cập nhật mới |
| E101 | `e101` | 11 | 08:05 | Bản đến muộn |
| E102 retry | `e102` | 12 | 08:06 | Bản phát lại |

Sau khi xử lý đủ dữ liệu, `orders_current` phải giữ **version 12**. Nếu chỉ chọn dòng “đến sau cùng”, event version 11 sẽ ghi đè sai. Nếu chỉ dedup theo event ID, vẫn phải giải quyết **thứ tự các phiên bản**.

**Watermark** trong Spark Structured Streaming thường hỗ trợ quản lý state liên quan event-time và xử lý giới hạn lateness đối với các phép toán nhất định. Nó **không thay** quy tắc chọn bản cập nhật mới nhất ở sink. Một sự kiện quá muộn có thể bị loại theo query/operation đã cấu hình; cần giám sát số lượng bị bỏ/quarantine và xem liệu contract cho phép điều đó.

Với backfill nguồn có record được sửa, cần ghi nhận source version/CDC order hoặc snapshot ID. Không nên lấy thời điểm ingestion làm thước đo duy nhất của tính mới nếu nghiệp vụ phân biệt event time với processing time.

## 18. Quan sát và phát hiện sai lệch sau retry

Pipeline có thể báo “RUNNING” trong khi liên tục replay cùng batch hoặc đang bỏ qua sự kiện lỗi. Để vận hành tin cậy, cần cả **hệ thống metrics** lẫn **kiểm tra chất lượng dữ liệu**.

| Nhóm | Chỉ số / tín hiệu | Ý nghĩa |
| --- | --- | --- |
| Retry | Attempts theo loại lỗi; tỷ lệ thành công sau retry | Biết nguồn lỗi tạm thời hoặc hồi phục kém |
| Retry budget | Tổng thời gian/attempt còn lại; số task vượt ngưỡng | Ngăn job kéo dài vô hạn |
| Checkpoint | Lần commit/checkpoint gần nhất; tuổi checkpoint | Phát hiện tiến độ bị kẹt |
| Source backlog | Consumer lag/offset lag, dữ liệu API chưa đọc | Biết lượng dữ liệu chờ xử lý |
| Sink progress | Số batch/partition đã commit; commit latency | Không chỉ tin trạng thái process |
| Data quality | Duplicate business keys, nulls, amount parity, missing ranges | Kiểm chứng hiệu ứng idempotent |
| Data freshness | Thời gian dữ liệu nghiệp vụ cập nhật cuối | Phân biệt dữ liệu mới với heartbeat |
| Dead-letter/quarantine | Số event lỗi và tuổi lâu nhất | Tránh mất dữ liệu âm thầm |
| Conflict | Cùng idempotency key nhưng payload khác | Phát hiện lỗi producer/sửa nguồn ngoài quy trình |
| State resources | Kích thước checkpoint/state, lỗi state store, chi phí | Biết nguy cơ phục hồi chậm hoặc không tương thích |
| Recovery | RTO thực tế, lượng dữ liệu replay, kết quả reconciliation | Đánh giá khả năng ứng cứu |

Ví dụ mục tiêu nội bộ (không phải tiêu chuẩn chung):

- 100% batch/partition production có trạng thái commit truy vết được.
- Không phát sinh duplicate business key trong bảng snapshot hiện hành.
- Mọi event lỗi bị quarantine có thông tin nguồn, reason code và chính sách xử lý.
- 99% sự kiện đến sink trong 10 phút khi nguồn hoạt động theo contract.
- Có thể hoàn tất diễn tập restart từ checkpoint trong 30 phút với dữ liệu mẫu đại diện.

Cần đo rõ thời gian theo nguồn, môi trường và tính chất workload. Nếu event nguồn đã trễ nhiều giờ trước khi ingestion, metric ingestion lag và freshness nghiệp vụ phải được tách riêng.

### Phân biệt “replay xảy ra” và “có tác động trùng”

Số sự kiện bị phát lại **có thể lớn hơn 0** trong một hệ thống khỏe mạnh, vì at-least-once là hành vi thiết kế. Thứ cần giữ ở mức 0 (theo contract phù hợp) là **tác dụng phụ không mong muốn**, ví dụ hai bản ghi hiện hành cùng khóa hoặc hai lần gửi yêu cầu thanh toán cùng operation.

## 19. Kiểm thử lỗi có chủ đích và kiểm tra khi phát hành

### Ma trận kiểm thử khôi phục

| Bài test | Cách gây lỗi trong môi trường an toàn | Kỳ vọng |
| --- | --- | --- |
| Restart trước sink commit | Dừng worker trước write | Retry ghi đúng một hiệu ứng |
| Crash sau sink commit, trước checkpoint | Giả lập failure window với sink kiểm soát được | Replay không tăng số bản ghi/tiền |
| Duplicate event cùng ID/payload | Phát lại cùng event hai lần | Ledger/dedup nhận ra duplicate |
| Same ID, different payload | Tạo payload xung đột có kiểm soát | Reject/quarantine và alert |
| Out-of-order version | Gửi 12 trước 11 | State cuối giữ version 12 |
| Sink timeout | Cố ý timeout sau giao dịch đã commit | Tra cứu hoặc retry idempotent, không nhân hiệu ứng |
| Batch lỗi một record | Event sai schema/quality | Có DLQ và tiêu chí ack rõ, không quay lặp vô hạn |
| Checkpoint incompatible | Dùng bản thay state schema trên staging | Fail có thông điệp, không xóa state tự động |
| Source retention gap | Giả lập offset không còn trong nguồn test | Cảnh báo thiếu dữ liệu, dùng phương án backfill |
| Two writers cùng ghi | Đẩy concurrent writers với cùng business keys | Transaction/conflict handling giữ invariant |
| Backfill chạy lại | Chạy cùng partition/snapshot hai lần | Count, key, checksum và tổng tiền không đổi |
| Outbox relay retry | Dừng relay sau publish, trước ack | Consumer dedup; không phát tác dụng phụ lặp |

Không cố gây lỗi trên production chỉ để kiểm tra giả định. Dùng staging có quyền riêng, dữ liệu test tổng hợp, và inject lỗi ở những điểm commit được thiết kế rõ.

### Các gate có thể đưa vào CI/CD

1. Unit test cho transform thuần, schema/data contract và logic chọn bản mới nhất.
2. Integration test trên sink tương ứng: chạy lại cùng dữ liệu và khẳng định kết quả cuối không đổi.
3. Kiểm tra idempotency key/operation scope không chứa attempt ID ngẫu nhiên.
4. Test fault injection tại ranh giới commit–checkpoint và recovery từ state đã lưu.
5. Test parser với duplicate, event đến muộn, conflict và DLQ.
6. Kiểm tra quyền truy cập checkpoint, namespace môi trường, retention và secret.
7. Đối chiếu tính tương thích state/schema trước khi nâng cấp Spark hoặc query stateful.
8. Chạy smoke test sau deploy: tiến độ checkpoint, số liệu, consumer lag và freshness.

Với thay đổi rủi ro cao như đổi checkpoint/state schema hay cơ chế dedup, cần **approval theo mức tác động**, kế hoạch migration, rollback và người trực vận hành phù hợp. Một CI xanh nhưng thiếu thử nghiệm khôi phục trên sink thật chưa chứng minh hệ thống an toàn khi retry.

## 20. Tình huống thực tế: crash sau commit một micro-batch

### Dữ kiện

Pipeline Spark Structured Streaming tiêu thụ event đơn hàng và ghi vào bảng snapshot `silver.orders_current`. Mỗi bản ghi có `event_id`, `order_id`, `source_version`, `net_amount_vnd`; mọi giá trị tiền là VND theo Decimal(18,2). Giả định `source_version` tăng theo từng order, source giữ sự kiện đủ lâu để replay.

Micro-batch `B57` lúc 08:00 UTC có **4 message**:

| Message | Event ID | Order ID | Source version | Giá trị ròng (VND) |
| --- | --- | --- | ---: | ---: |
| 1 | E101 | A01 | 1 | 100.000 |
| 2 | E102 | A02 | 1 | 200.000 |
| 3 | E103 | A03 | 1 | 50.000 |
| 4 | E102 | A02 | 1 | 200.000 |

Có **3 sự kiện duy nhất**; E102 xuất hiện hai lần với cùng payload. Sink đã commit `B57` lúc 08:01:10, rồi process chết lúc 08:01:11 trước khi checkpoint tiến từ `B56` lên `B57`. Đến 08:03, job restart và đọc lại `B57`.

### Kết quả kỳ vọng

Nếu sink thực hiện dedup/merge idempotent đúng theo contract:

- Bảng snapshot có **3 khóa hiện hành**: A01, A02, A03.
- Số lần E102 được đọc là 2 trong B57 và có thể tăng khi replay; **không sinh thêm A02**.
- Tổng giá trị ròng hiện hành là **350.000 VND**.
- Sau replay, checkpoint có thể tiến tới B57 (khi engine ghi hoàn tất hợp lệ).
- Log thể hiện ít nhất một batch replay, nhưng **không có duplicate effect** trong bảng.

Nếu job dùng append không có khóa, lần chạy đầu có thể ghi 4 dòng và lần replay ghi thêm 4 dòng, tổng **8 dòng vật lý** cho cùng 3 business keys, dù dashboard chỉ cần 3 bản ghi hiện hành. Với chính dữ liệu này, nếu cộng thẳng 8 dòng thì số tiền ghi trong các dòng là `(100.000 + 200.000 + 50.000 + 200.000) × 2 = 1.100.000 VND`, khác xa 350.000 VND kỳ vọng. Ví dụ minh họa tác động của **duplicate trong cùng batch lẫn duplicate do replay**, hai lỗi cần kiểm soát ở các lớp khác nhau.

### Một chuỗi khôi phục có kiểm soát

1. Kiểm tra trạng thái sink và checkpoint của B57; xác định sink đã commit.
2. Xác nhận connector/engine sẽ replay B57, không đổi checkpoint path.
3. Đảm bảo thao tác `MERGE` lọc duplicate source và chỉ nhận version mới hơn.
4. Restart cùng query và code/config tương thích, theo dõi lỗi, lag và số record.
5. Đối chiếu ba business keys, tổng 350.000 VND, không có event conflict.
6. Theo dõi lần checkpoint tiến lên và upstream/downstream freshness.
7. Ghi run ID, commit/snapshot ID, source offsets và kết quả kiểm tra vào incident.
8. Nếu bảng đã bị append trùng trước khi sửa code, xử lý correction/backfill riêng, không coi restart thành công là đủ.

## 21. Bài thực hành tự giải

### Đề bài

Một nhóm Data Engineering vận hành ba thành phần:

```text
orders.events (Kafka)
    -> Spark Structured Streaming
    -> lakehouse.silver.orders_current
    -> dbt mart.fct_orders (batch mỗi giờ)
    -> dashboard
```

Giả định:

- `orders_current` giữ một bản hiện hành trên mỗi `order_id`.
- `source_version` tăng theo từng order; `event_id` ổn định.
- Kafka giữ event đủ để replay toàn bộ khoảng lỗi trong bài.
- Spark ghi vào transactional table format hỗ trợ MERGE.
- dbt dùng model incremental; chiến lược ghi cần được chọn/kiểm chứng theo adapter.
- Không có payment API hoặc tác dụng phụ bên ngoài trong luồng chính.

Các sự kiện nguồn:

| Thời điểm xử lý (UTC) | Event | Order | Version | Net VND | Ghi chú |
| --- | --- | --- | ---: | ---: | --- |
| 09:00 | E201 | A10 | 1 | 120.000 | Lần đầu |
| 09:01 | E202 | A11 | 1 | 80.000 | Lần đầu |
| 09:02 | E203 | A10 | 3 | 150.000 | Cập nhật mới |
| 09:03 | E204 | A10 | 2 | 130.000 | Đến muộn |
| 09:04 | E202 | A11 | 1 | 80.000 | Retry cùng payload |
| 09:05 | E205 | A12 | 1 | 50.000 | Lần đầu |

Giả định thêm: micro-batch chứa E203 đã ghi sink thành công nhưng job chết trước khi checkpoint hoàn tất; sau restart, E203 được xử lý lại. Tất cả event có payload khớp với cùng event ID; không có delete event.

**Yêu cầu:**

1. Phân loại các lần phát lại và đến muộn; nêu vì sao dedup theo `event_id` thôi chưa đủ.
2. Đề xuất `MERGE`/idempotency key để dữ liệu hiện hành không bị trùng hoặc ghi đè bởi version cũ.
3. Tính `source_version` và `net_amount_vnd` cuối cho A10, A11, A12; tổng giá trị ròng hiện hành.
4. Giải thích cách xử lý khi sink commit nhưng checkpoint chưa lưu, và vì sao không nên xóa checkpoint.
5. Đề xuất retry policy cho lỗi mạng tạm thời và hành động khác nếu lỗi do schema không hợp lệ.
6. Nếu job dbt được chạy lại cùng hourly window, cần những điều kiện gì để không tạo duplicate trong mart?
7. Nếu phát hiện E202 ở lần retry mang giá trị 90.000 VND thay vì 80.000 với cùng event ID, phải làm gì?
8. Đề xuất các metric, một bài test crash và một quy trình đối soát sau khi khôi phục.
9. Nếu đổi checkpoint path khi lên production vì lỡ cấu hình staging, mô tả điều kiện phải kiểm tra trước khi restart query.
10. Viết một runbook ngắn gồm trigger, cách kiểm tra điểm commit, phục hồi, data quality và đóng incident.

### Gợi ý tự đối chiếu

| Order | Version cuối | Net VND | Lý do |
| --- | ---: | ---: | --- |
| A10 | 3 | 150.000 | E203 mới hơn E204; replay E203 không tạo tác động lặp |
| A11 | 1 | 80.000 | E202 retry cùng nội dung được nhận diện là trùng |
| A12 | 1 | 50.000 | Event duy nhất |

Tổng bảng snapshot sau xử lý là **280.000 VND**, **3 hàng hiện hành**. Nếu A10 bị ghi về 130.000 thì hệ thống chọn sai “bản đến sau cùng” thay vì phiên bản nguồn mới nhất.

Điều kiện thiết kế cần có:

- Khóa `event_id` ở tầng inbox/dedup; khóa `order_id` và điều kiện `source_version` ở tầng bảng hiện hành.
- Kiểm tra **same ID, different payload** thành lỗi xung đột/quarantine; không tự chọn một giá trị.
- Restart cùng checkpoint/logic tương thích, cho phép replay và sink idempotent.
- Với dbt incremental, có business key, dữ liệu nguồn duy nhất sau dedup, strategy ghi phù hợp và test chạy lại cùng window.
- Retry lỗi mạng có timeout, backoff/jitter, budget; schema invalid cần dừng và sửa contract/nguồn.
- Sau khôi phục đối chiếu khóa, số tiền, version, nguồn events/offset, checkpoint progress, SLA freshness và output downstream.

**Không cộng dồn các sự kiện của A10 như các giao dịch riêng**: bài toán mô tả **snapshot hiện hành**, nên chỉ giữ version cao nhất cho mỗi order. Nếu thiết kế bảng event history, phép đếm và aggregate phải theo semantics khác và có contract riêng.

## 22. Checklist thiết kế retry và khôi phục

### Trước khi triển khai

- [ ] Biết ranh giới transaction và failure window của từng nguồn/sink.
- [ ] Mô tả at-least-once, exactly-once scope và tác dụng phụ ngoài engine.
- [ ] Xác định operation ID/event ID/business key ổn định, không phụ thuộc attempt.
- [ ] Có luật xung đột cùng khóa khác payload và luật out-of-order.
- [ ] Có sink write idempotent, transaction/merge/ledger hoặc quy trình bù trừ hợp lệ.
- [ ] Chỉ retry lỗi có thể tự khỏi, có timeout, exponential backoff, jitter và budget.
- [ ] Checkpoint và source retention phù hợp môi trường, bảo mật và thời hạn replay.
- [ ] Có test duplicate, replay, crash sau sink commit, event đến muộn và backfill.

### Khi vận hành

- [ ] Mỗi run ghi code/config revision, checkpoint/offset, commit và quality result.
- [ ] Theo dõi checkpoint age, lag, retry attempts, DLQ, conflicts và dữ liệu trùng.
- [ ] Không coi trạng thái RUNNING là bằng chứng dữ liệu đúng và đầy đủ.
- [ ] Có snapshot/restore hoặc rebuild plan cho checkpoint và sink.
- [ ] Khi restart, kiểm tra tương thích phiên bản code/state và khả năng replay nguồn.
- [ ] Sau khôi phục đối soát khóa, tổng hợp, số lượng và freshness với nguồn có phạm vi rõ.
- [ ] Tác dụng phụ ngoài sink đi qua outbox/idempotency khi cần.
- [ ] Thay checkpoint, dedup, event key hoặc backfill lớn đi qua review và approval phù hợp.

## 23. Ghi nhớ cốt lõi

Một pipeline chịu lỗi tốt được thiết kế với giả định **mọi thao tác có thể bị thực hiện lại** sau khi hệ thống không nhận được xác nhận. Retry quyết định **khi nào thử lại**; idempotency quyết định **thử lại có làm sai kết quả không**; checkpoint quyết định **tiếp tục từ trạng thái nào**; còn reconciliation cho biết **kết quả sau phục hồi có thực sự đúng**.

Với dbt, Spark, ingestion batch/streaming, warehouse và lakehouse, hãy bắt đầu bằng khóa và bất biến nghiệp vụ, xác định rõ ranh giới commit, thử nghiệm failure window, bảo vệ checkpoint và quan sát tiến độ theo dữ liệu thực. Khi các điều kiện này có thể kiểm chứng trong CI/CD và runbook DataOps, việc restart, retry hoặc backfill mới trở thành thao tác vận hành được kiểm soát.

