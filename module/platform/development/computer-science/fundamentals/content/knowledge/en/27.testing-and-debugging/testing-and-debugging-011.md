# Nhật ký có mục đích, giả thuyết nguyên nhân và kiểm chứng cách sửa

> **Chương:** Kiểm thử và gỡ lỗi  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một lỗi phần mềm hiếm khi tự giải thích nguyên nhân. Người dùng báo “đơn hàng bị tính tiền hai lần”; màn hình giám sát cho thấy một số request chậm; log có dòng `Payment completed`; một lập trình viên nghi database, người khác nghi retry, người thứ ba muốn tăng timeout. Nếu nhóm lập tức sửa theo phỏng đoán, chương trình có thể **tạm hết triệu chứng nhưng lỗi gốc vẫn tồn tại**, thậm chí phát sinh lỗi mới.

Cách làm có hệ thống là xem debugging như một **quá trình kiểm chứng giả thuyết dựa trên bằng chứng**. Đầu tiên, mô tả hành vi sai một cách kiểm tra được. Tiếp đó thu thập dữ liệu tối thiểu nhưng đủ liên quan: đầu vào, trạng thái, đường đi điều khiển, mốc thời gian, quyết định của chương trình và kết quả thực tế. Từ dữ liệu này hình thành những giả thuyết có khả năng bị bác bỏ; thiết kế phép thử phân biệt chúng; thay đổi đúng phần gây sai; cuối cùng chứng minh lỗi đã được sửa trong điều kiện từng gây lỗi và **các hành vi đúng khác chưa bị phá**.

~~~mermaid
flowchart TD
    A["Nhận báo cáo lỗi"] --> B["Mô tả kỳ vọng và thực tế"]
    B --> C["Tái hiện hoặc thu bằng chứng"]
    C --> D["Đặt giả thuyết có thể bác bỏ"]
    D --> E["Chọn phép thử phân biệt"]
    E --> F{"Kết quả có ủng hộ giả thuyết?"}
    F -->|"Không"| D
    F -->|"Có, có bằng chứng"| G["Khoanh vùng nguyên nhân"]
    G --> H["Thay đổi nhỏ, có chủ đích"]
    H --> I["Test lỗi cũ + hồi quy"]
    I --> J{"Đạt mọi điều kiện?"}
    J -->|"Chưa"| C
    J -->|"Đạt"| K["Theo dõi và đóng lỗi với bằng chứng"]
~~~

Điểm quan trọng: mũi tên `F → G` **không có nghĩa một phép thử PASS đã chứng minh duy nhất một nguyên nhân**. Trong khoa học thực nghiệm, một kết quả có thể phù hợp với nhiều giả thuyết. Ta cần thử nghiệm giúp loại các giải thích cạnh tranh, xác minh quan hệ nhân quả và đánh giá các điều kiện có thể làm lỗi tái xuất hiện.

## 1. Mục tiêu học tập và phạm vi

Sau bài học, người học có thể:

1. Phân biệt **triệu chứng, dấu hiệu quan sát, lỗi lập trình (fault/defect), trạng thái lỗi (error) và thất bại quan sát được (failure)**.
2. Viết một **báo cáo lỗi có thể tái hiện** với input, version, môi trường, bước thực hiện, expected/actual và mức ảnh hưởng.
3. Phân biệt **log có mục đích** với việc rải `print()` ngẫu nhiên; chọn được sự kiện, trường dữ liệu, level và thời điểm ghi phù hợp.
4. Thiết kế **structured logging**, request/correlation ID và context propagation để ghép các sự kiện liên quan mà không log dữ liệu nhạy cảm.
5. Hiểu **log levels, sampling, cardinality, rotation, retention và chi phí vận hành**, gồm việc log có thể thay đổi timing/performance.
6. Kết hợp **logs, metrics, traces, exceptions và debugger** theo câu hỏi đang cần giải đáp thay vì dùng một công cụ cho tất cả.
7. Đặt giả thuyết nguyên nhân theo dạng **có thể bác bỏ**, kèm dự đoán đo được và thử nghiệm phân biệt.
8. Thu nhỏ input và xây **minimal reproducible example** mà không làm mất điều kiện kích hoạt lỗi.
9. Sử dụng **delta debugging, binary search, invariant, assertions, boundary-value analysis và state-transition reasoning** để khoanh vùng lỗi.
10. Xác định **nguyên nhân trực tiếp, điều kiện kích hoạt, nguyên nhân hệ thống và yếu tố góp phần**, không nhầm tương quan với nhân quả.
11. Viết **regression test** thất bại trước khi sửa và PASS sau sửa; kết hợp unit, integration, property-based và end-to-end tests phù hợp.
12. Phân biệt **kiểm chứng sửa đúng triệu chứng** với **xác minh hợp đồng nghiệp vụ, tính đúng và không tái diễn ở biến thể lân cận**.
13. Debug lỗi phụ thuộc **thời gian, đồng thời, cache, mạng, database và môi trường** mà không dựa hoàn toàn vào một log thiếu bối cảnh.
14. Thiết kế **feature flag/canary/rollback/monitoring** cho bản sửa ở môi trường thực, với điều kiện phê duyệt và bảo vệ dữ liệu.
15. Biết khi nào phải **ngừng thao tác và bảo toàn bằng chứng** trong sự cố an toàn, dữ liệu hoặc production.
16. Áp dụng quy trình **báo cáo → bằng chứng → giả thuyết → thử nghiệm → sửa → kiểm chứng → theo dõi** cho một bài toán hoàn chỉnh.

Trong bài, ví dụ Python, SQL, cấu hình JSON và pseudocode dùng để giải thích. Chúng là **ví dụ giáo dục**, không có lệnh nào được thực thi trên hệ thống của người học hoặc môi trường production khi viết tài liệu. Nếu tự chạy ví dụ có ghi file/tạo dữ liệu, chỉ dùng môi trường thử nghiệm và dữ liệu giả. Không thu thập thông tin cá nhân, secrets hoặc request bodies thực tế chỉ để debug.

## 2. Tư duy khoa học trong gỡ lỗi: từ quan sát đến giải thích

### 2.1. Một triệu chứng có thể có nhiều nguyên nhân

Giả sử endpoint `GET /orders/42` đôi khi trả trạng thái `pending` dù người dùng đã nhận thông báo `completed`. Các khả năng:

- **Replica lag:** read được định tuyến tới bản sao chưa nhận cập nhật.
- **Cache stale:** cache còn entry `pending` theo TTL.
- **Event chưa được xử lý:** service nhận thông báo chưa cập nhật database.
- **Race condition:** bước ghi `pending` hoàn tất sau bước ghi `completed`.
- **Mapping lỗi:** database đúng nhưng serializer chọn trường cũ.
- **Hiểu sai hợp đồng:** thông báo `completed` thực chất chỉ nghĩa là “đã nhận yêu cầu”.

Nếu chỉ thấy một `pending` response, ta **chưa thể quyết định** nguyên nhân. Một phép kiểm tra có giá trị là phép kiểm tra **dự đoán khác nhau** dưới các giả thuyết.

### 2.2. Fault, error và failure

Các thuật ngữ thường được phân biệt trong kỹ thuật độ tin cậy:

| Thuật ngữ | Trực giác | Ví dụ |
| --- | --- | --- |
| Fault/defect | Sai sót trong code, dữ liệu, cấu hình hoặc thiết kế | Dùng `<=` thay cho `<` trong điều kiện |
| Error state | Trạng thái nội bộ lệch khỏi trạng thái đúng dự kiến | Index âm/giá trị tổng sai đã được tạo |
| Failure | Hành vi quan sát được không đáp ứng đặc tả | API trả sai kết quả cho người dùng |
| Symptom | Dấu hiệu để người quan sát nhận thấy vấn đề | Exception, log warning, màn hình trống |
| Trigger | Điều kiện làm fault đi vào đường thực thi có lỗi | Input rỗng, ngày chuyển mùa, tải đồng thời |

Một fault có thể **tồn tại lâu mà không gây failure** cho đến khi có trigger. Một failure có thể là kết quả của nhiều faults liên tiếp. “Có exception” chỉ là một symptom nếu ta chưa biết **exception nào là lỗi gốc** và exception nào chỉ là hậu quả.

### 2.3. Expected behavior phải có nguồn

Không thể debug đúng nếu không biết **điều nào được coi là đúng**. Nguồn kỳ vọng có thể là:

- Đặc tả nghiệp vụ hoặc API contract.
- Bất biến toán học, ví dụ \(\sum\) số lượng không được âm.
- Một test đã được review.
- Quy tắc giao thức/định dạng dữ liệu.
- Quy định xử lý thời gian, tiền tệ hoặc dữ liệu nhất quán.

Không nên coi “phiên bản cũ từng trả thế này” là chân lý tuyệt đối: phiên bản cũ có thể có bug hoặc hợp đồng đã thay. Khi kỳ vọng chưa rõ, bước đầu tiên là **làm rõ đặc tả**, không sửa code cho hợp ảnh chụp màn hình.

### 2.4. Mẫu báo cáo lỗi tốt

~~~text
Mã vấn đề: ORDER-RETRY-001
Môi trường: staging, build 2026.11.29-r7 (ví dụ)
Chức năng: tạo đơn hàng với idempotency key
Input: request_id="REQ-42", product="P-1", quantity=1
Điều kiện: giả lập mất response sau database commit
Bước tái hiện:
  1. Gửi create-order với request_id=REQ-42.
  2. Cho server commit, nhưng làm client nhận timeout trong test harness.
  3. Retry với cùng request_id.
Expected: đúng một order, trả lại kết quả đã lưu.
Actual: xuất hiện hai orders khác IDs.
Tần suất trong lab: 8/8 lần với điều kiện fault injection đã nêu.
Evidence: trace ID T-01, DB order count trước/sau.
Ảnh hưởng: có thể tạo order trùng nếu client retry.
~~~

Đây là **kịch bản giả lập**, không phải sự cố của hệ thống có thật. Các trường giúp người khác tái hiện mà **không cần hỏi người báo lỗi thêm nhiều lần**. Không chép token, địa chỉ khách hàng hoặc request body chứa dữ liệu cá nhân vào ticket.

### 2.5. Quan sát, suy luận và giả thuyết khác nhau

| Phát biểu | Loại | Độ chắc chắn |
| --- | --- | --- |
| “Request A trả HTTP 500 lúc 10:03:04” | Quan sát | Có thể kiểm chứng từ response/log |
| “Database connection pool đã dùng 100/100 slots” | Quan sát từ metric | Phụ thuộc metric chính xác |
| “Vì hết connection nên request A lỗi” | Giả thuyết nhân quả | Cần trace/thử nghiệm |
| “Tăng pool size sẽ sửa lỗi” | Dự đoán của phương án sửa | Chưa được kiểm chứng |
| “Sau tăng pool, lỗi không xuất hiện trong 100 lần chạy” | Quan sát thử nghiệm | Chưa chứng minh lỗi không bao giờ tái phát |

Một log như `database is slow` có thể chứa **diễn giải của người viết log**, không nhất thiết là bằng chứng rằng database là nguyên nhân. Nên ưu tiên trường đo được như **query duration, queue wait, timeout type, connection ID** trước khi suy nhân quả.

### 2.6. Ví dụ nhân quả sai: log xuất hiện cuối cùng

~~~text
10:00:00.000 request started
10:00:00.020 user loaded
10:00:00.025 inventory checked
10:00:00.110 failed to send email
10:00:00.115 request returned 500
~~~

Có thể email là nguyên nhân; cũng có thể email failure chỉ được log trên đường xử lý lỗi do một bước trước đã fail nhưng bị bắt exception/ẩn đi. **Dòng log cuối trước failure không tự là root cause**. Cần xem control flow, exception chaining, trạng thái và trace giữa các bước.

### 2.7. Debugging là một vòng học có điều kiện dừng

Một vòng tốt:

1. **Dự đoán trước** nếu giả thuyết H đúng sẽ quan sát gì.
2. Chọn thay đổi hoặc phép đo có thể **phân biệt H và giả thuyết khác**.
3. Ghi lại kết quả, kể cả khi **không ủng hộ H**.
4. Cập nhật mô hình nguyên nhân.
5. Chỉ sửa khi đã có lý do đủ mạnh; sau sửa, thử cả điều kiện gây lỗi và biến thể lân cận.

Nếu liên tục “thêm timeout 1 giây, rồi 2 giây” mà không đo điều kiện timeout, đó là **tối ưu theo cảm giác**, không phải một phép kiểm chứng nguyên nhân có kiểm soát.

### 2.8. Không thể tái hiện ngay vẫn có thể điều tra

Lỗi production hiếm có thể phụ thuộc traffic, dữ liệu, concurrency hoặc hạ tầng không có ở lab. Khi không tái hiện:

- Thu **phiên bản artifact, config an toàn, request/correlation ID, timestamps, metrics và stack trace** trong giới hạn chính sách.
- So sánh các request thành công và thất bại.
- Tìm các điều kiện chung: platform, region, endpoint, feature flag, dependency version.
- Bổ sung instrumentation có mục tiêu và **giới hạn thời gian/phạm vi**.
- Tránh thay dữ liệu production để “thử trực tiếp” nếu không có quy trình an toàn.

Không tái hiện được **không có nghĩa người dùng báo sai**; nhưng cũng không là lý do để đưa một fix chưa có kiểm chứng vào production.

## 3. Nhật ký có mục đích là gì?

### 3.1. Log phải trả lời một câu hỏi

**Nhật ký (log)** là bản ghi sự kiện về hành vi của chương trình. Một log có mục đích được thiết kế để giúp trả lời một hoặc nhiều câu hỏi cụ thể:

- Request nào bị lỗi và **ở bước nào**?
- Input đã qua **kiểm tra ràng buộc nào**?
- Tại thời điểm quyết định, **giá trị biến điều khiển** là gì?
- Chương trình chọn **nhánh điều kiện nào** và dựa trên version/state nào?
- Dependency trả mã lỗi gì, sau bao lâu, attempt thứ mấy?
- Transaction đã **commit/rollback** hay kết quả còn không chắc chắn?
- Có dấu hiệu retry, duplicate message hoặc cache stale không?

So sánh:

~~~text
LOG TỐI:
print("here")
print("something wrong")

LOG HỮU ÍCH:
event="order.validate"
request_id="REQ-42"
quantity=0
decision="rejected"
reason="quantity_must_be_positive"
~~~

Log thứ hai đưa ra **trạng thái liên quan và quyết định có thể kiểm chứng**. Tuy nhiên vẫn cần tránh lộ sensitive fields và chỉ ghi những dữ liệu cần thiết theo chính sách.

### 3.2. Log khác debugger và trace

Một debugger có thể cho phép dừng tại breakpoint, xem stack/variables, bước từng lệnh trong môi trường kiểm soát. Logs lưu lại các **mốc sự kiện**, phù hợp quan sát hệ không thể dừng tùy ý. Traces gắn nhiều spans thành **hành trình của một request** xuyên các services. Metrics tóm lược xu hướng của rất nhiều requests.

Không công cụ nào tự đủ:

- Log mọi biến có thể tạo khối lượng dữ liệu khổng lồ.
- Breakpoint có thể làm thay đổi timing của race condition.
- Tracing sampling có thể bỏ qua request lỗi hiếm.
- Metric trung bình có thể che tail latency.

Chọn công cụ theo **câu hỏi và chi phí quan sát**, không chọn vì quen tay.

### 3.3. Sự kiện, trạng thái và quyết định

Trong debug, ba kiểu log thường có giá trị:

**Sự kiện:** request accepted, retry scheduled, transaction committed, cache invalidated.

**Trạng thái đủ liên quan:** item count, queue size, version number, attempt count, elapsed_ms — những giá trị giúp giải thích sự kiện, không phải dump toàn bộ object.

**Quyết định:** `cache_hit=false`, `policy_result=deny`, `selected_replica=R2`, `reason=deadline_exceeded`.

Không cần log mọi dòng code. Cần log **mốc thay đổi trạng thái hoặc ranh giới ra quyết định** đủ để dựng lại diễn biến.

### 3.4. Trước/sau ranh giới I/O

Một mẫu hữu ích:

~~~text
Before DB call: operation="reserve", request_id="R7", expected_version=4
After DB call:  operation="reserve", request_id="R7",
                result="conflict", observed_version=5,
                elapsed_ms=18
~~~

Ghi `before` giúp nhận biết nơi xử lý đang dừng. Ghi `after` giúp biết kết quả. Nhưng:

- Nếu process chết giữa hai log, không thể kết luận DB **chắc không commit**.
- Nếu log được buffer/asynchronous, thứ tự xuất hiện có thể không trùng hoàn toàn với thời điểm thực.
- Nếu có nhiều workers, cần `request_id/span_id` để phân biệt cặp before/after.

### 3.5. Một log nên có mục đích và tuổi thọ

Với instrumentation tạm thời để điều tra bug, trước khi thêm hãy ghi:

~~~text
Câu hỏi: cache có trả bản cũ sau khi update không?
Trường ghi: cache_key_hash, entry_version, source_version, cache_hit
Phạm vi: 1% requests của endpoint X ở staging, không chứa PII
Thời gian: chỉ trong khoảng điều tra đã phê duyệt
Điều kiện tắt: giả thuyết được xác minh hoặc dữ liệu đủ
~~~

Log tạm không nên biến thành **thu thập dữ liệu mãi mãi** do không ai nhớ xóa. Log production ổn định cần schema, retention, access controls và owner rõ.

### 3.6. Không đồng nhất “nhiều log” với “quan sát tốt”

Một service ghi 50.000 dòng/giây nhưng không có request ID, event type hoặc outcome thường khó debug hơn service ghi ít sự kiện cấu trúc có ý nghĩa. Quá nhiều log có thể:

- Tăng CPU/I/O và chi phí lưu trữ.
- Làm chìm các sự kiện quan trọng.
- Gây backpressure hoặc thất thoát log.
- Tạo rủi ro lộ dữ liệu.
- Thay đổi timing của lỗi đồng thời.

Nguyên tắc: **giá trị thông tin trên mỗi log event**, không phải số dòng log, là điều cần tối ưu.

### 3.7. Logging phải bảo toàn đường lỗi

Mẫu xấu:

~~~python
try:
    process_payment()
except Exception as exc:
    print("failed:", exc)
    return {"success": True}  # Cố tình minh họa hành vi sai.
~~~

Code bắt mọi exception, log một dòng rồi **nói dối caller rằng thành công**. Logging không tự chữa lỗi. Nếu exception ảnh hưởng contract, cần propagate/translate đúng, cập nhật trạng thái phù hợp và có cơ chế tránh side effects trùng.

### 3.8. Phân biệt log mô tả và log chứng minh

Một dòng `"write succeeded"` có thể được ghi **trước khi DB commit thực sự**, hoặc sau khi gửi request tới DB nhưng chưa nhận response. Khi debug, phải đối chiếu log placement với **điểm cam kết thực**. Ví dụ:

~~~text
event="payment.request_sent"    chưa chứng minh payment đã xử lý
event="payment.provider_acked"  cần hiểu provider ACK có nghĩa gì
event="payment.local_committed" local DB đã commit theo contract DB
~~~

Tên sự kiện nên phản ánh **điều có bằng chứng**, không phản ánh kết quả mong muốn.

## 4. Structured logging: sự kiện có schema và bối cảnh

### 4.1. Tại sao nên dùng trường có tên?

Một log text:

~~~text
R7 0 18 fail
~~~

khó xác định `0` là số lượng, mã trả về hay số lần retry. Một sự kiện có trường:

~~~json
{
  "timestamp": "2026-11-29T10:00:00.123Z",
  "level": "WARNING",
  "event": "order.validation_rejected",
  "service": "order-api",
  "request_id": "req-lab-7",
  "order_type": "standard",
  "quantity": 0,
  "reason_code": "QUANTITY_NOT_POSITIVE",
  "duration_ms": 2
}
~~~

cho phép lọc theo `event`, `reason_code`, `service` và tổng hợp phân phối `duration_ms`. Các ID và thời gian đều là **giá trị giả định minh họa**, không đến từ hệ thật.

### 4.2. Các trường có giá trị cao

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `timestamp` | Mốc sự kiện theo đồng hồ được chỉ định | Ghi timezone/UTC, không suy causal order từ clock chưa đồng bộ |
| `severity` hoặc `level` | Mức chú ý của sự kiện | Quy tắc thống nhất cho toàn service |
| `event` | Tên loại sự kiện có nghĩa nghiệp vụ/kỹ thuật | Stable, machine-readable |
| `service`, `version` | Component/artifact đã tạo log | Giúp so thay đổi trước/sau deploy |
| `environment`, `region` | Nơi thực thi | Không chứa secret/network topology nhạy cảm quá mức |
| `request_id` | Ghép các bước của một request | Không phải authentication token |
| `trace_id`, `span_id` | Liên kết qua nhiều spans/services | Cần propagate đúng, tránh collision trong phạm vi |
| `operation` | Tác vụ đang thực hiện | Không log raw URL chứa PII |
| `outcome` | Success/reject/retry/unknown theo contract | Không ghi success quá sớm |
| `reason_code` | Nhóm lý do có cấu trúc | Ổn định để lọc/tổng hợp |
| `duration_ms` | Khoảng thời gian đã đo | Dùng đồng hồ monotonic |
| `attempt` | Lần thử thứ mấy | Tránh nhầm retry với request độc lập |
| `component_version` | Phiên bản dependency có liên quan | Có thể lấy từ build metadata |
| `error_type` | Loại lỗi/exception | Tránh đưa secret qua exception string |

Không phải mọi event cần đủ toàn bộ trường. Schema quá cồng kềnh làm logs khó bảo trì và chi phí cao; chọn **minimum context để trả lời câu hỏi**.

### 4.3. Tên sự kiện và reason code nên ổn định

Nếu lúc đầu ghi `"db error"`, sau lại ghi `"database broke"`, rồi `"sql failure"`, các dashboard lọc chuỗi có thể bị đứt. Tốt hơn:

~~~text
event="db.query_failed"
reason_code="CONNECTION_TIMEOUT"
dependency="orders-db"
~~~

Thông điệp con người đọc có thể diễn giải thêm, nhưng **machine-readable fields** nên có convention và versioning. Khi đổi schema, cần lưu ý alert, parser và dashboards đang dùng.

### 4.4. Log levels là công cụ vận hành, không thay taxonomy

| Level thường gặp | Ý nghĩa trong chính sách minh họa | Ví dụ |
| --- | --- | --- |
| DEBUG | Thông tin chi tiết phục vụ điều tra | Chọn nhánh rule, cache hit |
| INFO | Sự kiện vận hành bình thường quan trọng | Batch completed, service ready |
| WARNING | Trạng thái bất thường có thể hồi phục | Retry do dependency timeout |
| ERROR | Một operation thất bại hoặc không đáp ứng contract | Request rejected vì lỗi server |
| CRITICAL | Vấn đề rộng làm nguy hại mục tiêu chính | Mất khả năng phục vụ theo threshold đã xác định |

Các framework có tên/level khác nhau; đây là một **quy ước khả thi**, không phải định nghĩa quốc tế duy nhất. Một input không hợp lệ từ client có thể là **kết quả dự kiến** và không nhất thiết cần `ERROR`, nếu không sẽ tạo noise.

### 4.5. Exception cần stack trace nhưng không dump secrets

Khi một exception bất ngờ xảy ra, cần biết **loại, vị trí, stack/cause và context tối thiểu**. Python `logging.exception` giúp ghi traceback khi đang trong `except`:

~~~python
import logging

logger = logging.getLogger("orders")


def process_order(order):
    try:
        return validate_and_store(order)
    except DatabaseUnavailable:
        logger.exception(
            "order.db_unavailable request_id=%s",
            order.request_id,
        )
        raise
~~~

Ví dụ là đoạn ghép vào ứng dụng có `validate_and_store` và `DatabaseUnavailable` được định nghĩa ở nơi khác; **không chạy độc lập**. Không ghi toàn bộ `order`, connection string, password hoặc token. Nếu exception có thể chứa dữ liệu nhạy cảm, cần **sanitize/redact ở lớp logging** và kiểm thử việc đó.

### 4.6. Không lạm dụng exception cho điều kiện nghiệp vụ bình thường

Đối với kiểm tra `quantity > 0`, một yêu cầu có số lượng 0 nên được phản hồi theo validation contract. Log một full stack trace cho mọi user input sai có thể làm:

- Tăng noise và chi phí.
- Che các exception thực sự bất thường.
- Kích hoạt false alarms.
- Gây rò input dữ liệu nhạy cảm.

Thường có thể dùng **structured rejection event/metric counter** cho validation failures, dành traceback cho lỗi cần điều tra.

### 4.7. Sampling và chi phí dữ liệu

Giả sử service nhận \(r=2000\) requests/s, mỗi request ghi 5 events, trung bình 400 bytes/event. Lượng dữ liệu trước compression/indexing:

\[
B=r\times 5\times 400
=4\,000\,000\ \mathrm{bytes/s}.
\]

Một giờ theo mô hình:

\[
B_{\mathrm{hour}}=4\,000\,000\times 3600
=14\,400\,000\,000\ \mathrm{bytes}
=14{,}4\ \mathrm{GB}.
\]

Chi phí lưu/index/network thực tế có thể khác. Nếu sample 1% bình thường thì giảm volume tương ứng, **nhưng request lỗi hiếm có thể bị bỏ sót**. Cần chiến lược phù hợp: lưu chắc chắn những error events quan trọng trong quota, metrics tổng hợp và sampling traces/logs có kiểm soát.

### 4.8. Cardinality nguy hiểm ở labels

Một `request_id` riêng cho từng request hữu ích trong **logs/traces**, nhưng không nên biến thành **label của metric time series** như `http_errors{request_id="..."}`, vì số chuỗi tăng theo số request.

Tốt hơn: metric gắn các chiều **ít giá trị** như `route`, `status_class`, `region`, `service`; request IDs để **drill-down qua log/trace**. Số lượng nhãn lớn có thể làm hệ metrics quá tải.

### 4.9. Logs có thể bị mất hoặc đến trễ

Khi process crash, buffer log chưa flush có thể mất. Khi log shipper quá tải, một số events có thể bị delay/drop theo policy. Do đó:

- Không xem “không thấy log COMMIT” là bằng chứng **COMMIT chưa xảy ra**.
- Không lấy log thường làm **nguồn duy nhất xác nhận giao dịch tiền tệ**.
- Gắn sự kiện với durable business state khi cần chính xác.
- Theo dõi **log ingestion lag/drop rate**, không chỉ số log đã nhận.

### 4.10. Rotation và retention

Logs có thể chiếm đầy disk nếu không giới hạn. Một hệ vận hành cần:

- File rotation hoặc log shipping.
- Retention phù hợp nhu cầu debug và policy.
- Quyền truy cập theo vai trò.
- Mã hóa ở những nơi có yêu cầu.
- Quy tắc xóa dữ liệu nhạy cảm khi quá thời hạn.
- Không để logging gây **mất khả dụng dịch vụ chính**.

### 4.11. Thiết kế sự kiện từ hypothesis

Giả thuyết: **“cache trả sai vì invalidation xảy ra trước khi transaction commit”**. Log quan trọng không phải 200 dòng cache internals, mà là:

~~~text
event=inventory.transaction_started
item_key_hash=K
db_version_before=7

event=inventory.cache_invalidated
item_key_hash=K
cache_version=7

event=inventory.transaction_committed
item_key_hash=K
db_version_after=8
~~~

Từ thứ tự logic và phiên bản, người điều tra có thể xem invalidation đã xảy ra ở mốc nào. Nhưng cần **tracing/sequence IDs và hiểu clock/commit semantics** trước khi kết luận chỉ dựa trên timestamps.

## 5. Correlation ID, tracing và dữ liệu nhạy cảm

### 5.1. Khi log nằm ở nhiều process

Một request:

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway"]
    G --> O["Order service"]
    O --> I["Inventory"]
    O --> P["Payment"]
    I --> D["DB"]
    P --> Q["External provider"]
~~~

Nếu Gateway log `500`, Order log `retry`, Payment log `timeout`, cần biết **những sự kiện nào thuộc cùng logical request**. Một `request_id` hoặc trace context được propagate đúng giúp ghép hành trình mà không dựa vào timestamp gần nhau.

### 5.2. Request ID và business ID không giống nhau

`request_id` thường đại diện một lần gửi/yêu cầu đi qua API; `order_id`, `payment_id` hay `idempotency_key` có thể đại diện một thực thể hoặc **logical operation lâu hơn một attempt**.

~~~text
Logical payment ID: PAY-9
  Attempt 1 request_id=REQ-A → timeout
  Attempt 2 request_id=REQ-B → status fetched successfully
~~~

Nếu chỉ dùng request ID, không thấy mối quan hệ giữa retry và logical payment. Nếu chỉ dùng business ID, khó xác định mỗi attempt/trace. Kết hợp **ID có phạm vi rõ** và tránh biến ID chứa dữ liệu cá nhân thành khóa có thể lộ trong logs.

### 5.3. Trace/span và parent–child

Ví dụ timeline:

~~~text
Trace T1
  Span G1 gateway 0–550 ms
    Span O1 order 10–530 ms
      Span I1 inventory 20–50 ms
      Span P1 payment 52–500 ms
        Span Q1 provider 60–480 ms
~~~

Số liệu là giả định. Một trace có cấu trúc giúp khoanh vùng thời gian chờ, **nhưng không tự chứng minh dependency là root cause**: provider chậm có thể do caller gửi nhiều retries, payload quá lớn, pool nghẽn hoặc network.

### 5.4. Context propagation qua async tasks

Một request có thể tạo background job:

~~~text
HTTP request T1 → enqueue job J-27 → worker xử lý sau 10 phút.
~~~

Worker có thể có **trace mới** nhưng nên lưu `job_id` và liên kết nguồn hợp lệ với request ban đầu, không sao chép những trace credentials hoặc toàn bộ HTTP headers vào message. Những thao tác bất đồng bộ cần **correlation link** thay vì giả định vẫn cùng stack/connection.

### 5.5. Thứ tự đồng hồ không phải thứ tự nhân quả

Nếu hai services có clock lệch:

~~~text
Service A log 10:00:00.120 "event published"
Service B log 10:00:00.100 "event consumed"
~~~

Không được kết luận B tiêu thụ trước A publish chỉ từ wall-clock timestamps. Message IDs, broker offsets, vector/causal context hoặc parent-span links có thể cho bằng chứng **thứ tự logic** theo giao thức. Dùng **monotonic clock** để đo duration trong một process; monotonic values từ hai máy khác nhau không nên so trực tiếp trừ khi có contract đặc biệt.

### 5.6. Tránh lộ dữ liệu trong log

**Không log trực tiếp**:

- Password, access/refresh tokens, API keys, cookies, authorization headers.
- Số thẻ, mã bảo mật, dữ liệu thanh toán nhạy cảm.
- Dữ liệu cá nhân không cần thiết: email đầy đủ, số điện thoại, địa chỉ, giấy tờ.
- Nội dung request/response chứa bí mật hoặc dữ liệu của khách hàng.
- Credentials DB, private keys, session material.

Thay vào đó, dùng **mã lỗi, loại event, độ dài, số lượng, hash/keyed fingerprint có threat model**, hoặc các ID giả/đã được phép. Hash thuần của email/số điện thoại vẫn có thể bị **đoán bằng từ điển**, nên không tự biến PII thành “vô danh” chỉ bằng SHA-256.

### 5.7. Redaction phải được kiểm thử

Không đủ để phát biểu “chúng ta sẽ không log token” nếu:

- Exception message tự chứa full URL có query token.
- SDK debug logger tự log headers.
- Error middleware dump toàn bộ request.
- Stack trace chứa arguments nhạy cảm.

Cần kiểm tra test logs cho các patterns nhạy cảm và cấu hình log sink/retention. Một công cụ redaction có thể bỏ sót định dạng khác; **giảm thu thập ngay từ nguồn** thường an toàn hơn ghi toàn bộ rồi hy vọng filter bỏ hết.

### 5.8. ID untrusted cần được xử lý như dữ liệu

Một client có thể cung cấp `X-Request-ID` tùy ý. Nếu server tin giá trị ấy hoàn toàn hoặc nối thẳng vào log text, attacker có thể gây **log injection/confusion** (ví dụ thêm ký tự xuống dòng hoặc giả entry).

Biện pháp:

- Validate/normalize ID theo schema và giới hạn độ dài.
- Tự sinh ID nội bộ nếu không có trusted context.
- Encode JSON/structured fields thay vì concatenate raw strings.
- Không coi correlation ID là **bằng chứng authentication/authorization**.

### 5.9. Một trace ID không chứng minh giao dịch đã commit

Trace cho thấy payment call trả success? Cần hiểu **success ở tầng nào**. Nếu response rơi sau DB commit, trace của client có thể ghi timeout, trong khi durable state cho biết đã commit. Kết luận outcome phải dựa **business ID + nguồn trạng thái có thẩm quyền**, không dựa vào một log line hoặc một span state.

### 5.10. Bảo vệ log pipeline

Logs là tài sản vận hành và có thể chứa business identifiers. Cần:

- Authorization theo role, audit truy cập, bảo vệ transport/storage.
- Retention/delete policy và mục đích thu thập rõ.
- Giới hạn dữ liệu nhạy cảm được nhập vào hệ logs.
- Tách môi trường staging/production và người dùng phù hợp.
- Quan sát log exporter failure/drop backlog.

Không yêu cầu người học gửi production logs chưa redacted vào hệ thống ngoài tổ chức chỉ để nhờ debug; có thể dùng **mẫu dữ liệu giả hoặc tóm tắt đã khử nhạy cảm**.

### 5.11. Liên kết logs–metrics–traces

Một mô hình vận hành:

~~~text
Metric: P99 latency tăng ở endpoint /orders.
    ↓
Trace: span payment-provider chiếm phần lớn thời gian.
    ↓
Log với trace_id: retry_count=4, reason=connection_timeout.
    ↓
Giả thuyết: per-attempt timeout + retry budget cấu hình sai.
    ↓
Test: fault injection có cùng deadline với client, so attempts.
~~~

Metric **phát hiện phạm vi**, trace **khoanh vùng hành trình**, log **giải thích sự kiện/decision**, và test **phân biệt nguyên nhân**. Đây là một cách phối hợp hiệu quả hơn việc grep ngẫu nhiên mọi log của cluster.

## 6. Ví dụ Python: biến log thành công cụ kiểm chứng

### 6.1. Bắt đầu bằng một yêu cầu có thể kiểm tra

Một cửa hàng tính tổng giá:

~~~python
def total_price(prices: list[int], discount_percent: int) -> int:
    """Giá được đo bằng đơn vị nguyên; discount_percent từ 0 tới 100."""
    if not 0 <= discount_percent <= 100:
        raise ValueError("Invalid discount_percent")
    if any(price < 0 for price in prices):
        raise ValueError("Negative price")
    subtotal = sum(prices)
    discount = subtotal * discount_percent // 100
    return subtotal - discount
~~~

Hàm trên dùng chia nguyên `//`. Nếu đặc tả yêu cầu **làm tròn khác** (ví dụ làm tròn về số nguyên gần nhất theo một quy tắc), công thức có thể sai dù code chạy không exception. Bài học: trước khi debug “kết quả tiền không đúng”, hãy xác định **đơn vị tiền, quy tắc làm tròn, thứ tự áp chiết khấu và cách xử lý giá trị âm**. Không đổ lỗi cho Python float khi bài toán thực sự do **đặc tả chưa rõ**.

### 6.2. Một lỗi nhỏ nhưng có thể quan sát

Giả sử lập trình viên viết:

~~~python
def buggy_total(prices: list[int], discount_percent: int) -> int:
    subtotal = sum(prices)
    # BUG: dùng 100 - discount rồi lại trừ từ subtotal.
    discount = subtotal * (100 - discount_percent) // 100
    return subtotal - discount
~~~

Với `prices=[100, 200]`, `discount_percent=10`:

- `subtotal=300`.
- Discount đúng theo đặc tả: `300*10//100=30`.
- Expected total: `270`.
- Bug tính discount `300*90//100=270`.
- Actual total: `30`.

Đây là lỗi **nhầm phần trăm cần giảm với phần trăm cần giữ**, không phải lỗi mạng, SQL hay bất thường runtime.

### 6.3. Ghi log theo quyết định

Mẫu dùng thư viện `logging`:

~~~python
import logging

logger = logging.getLogger("price-calculator")


def calculate_with_logs(
    prices: list[int], discount_percent: int, request_id: str
) -> int:
    subtotal = sum(prices)
    discount = subtotal * (100 - discount_percent) // 100  # BUG
    total = subtotal - discount

    logger.debug(
        "event=price.calculated request_id=%s "
        "item_count=%d subtotal=%d discount_percent=%d "
        "discount_amount=%d total=%d",
        request_id,
        len(prices),
        subtotal,
        discount_percent,
        discount,
        total,
    )
    return total
~~~

Log này đủ dữ liệu để hỏi **phần nào của công thức sai** nhưng vẫn không ghi danh sách sản phẩm/khách hàng đầy đủ. Nếu `prices` chứa thông tin tài chính nhạy cảm theo chính sách, cũng phải cân nhắc **chỉ bật trong lab hoặc sample/aggregate**; không mặc định subtotal là dữ liệu vô hại.

### 6.4. Log theo hypothesis, không theo sự ngẫu hứng

Giả thuyết \(H_1\): subtotal sai vì danh sách thiếu một item.  
Giả thuyết \(H_2\): discount tính bằng **tỷ lệ giữ lại** thay cho tỷ lệ giảm.

Thử `prices=[100,200]`, `discount_percent=10`:

~~~text
item_count=2
subtotal=300
discount_percent=10
discount_amount=270
total=30
~~~

Log có `item_count=2` và `subtotal=300` phù hợp với expected input/subtotal, làm \(H_1\) ít phù hợp hơn trong trường hợp này. `discount_amount=270` đối lập với expected `30`, ủng hộ \(H_2\). Để khẳng định và sửa, còn cần **đọc biểu thức, xác định contract và thêm test**.

### 6.5. Fix tối thiểu và regression test

~~~python
def fixed_total(prices: list[int], discount_percent: int) -> int:
    if not 0 <= discount_percent <= 100:
        raise ValueError("discount_percent must be 0..100")
    if any(price < 0 for price in prices):
        raise ValueError("price must be non-negative")

    subtotal = sum(prices)
    discount_amount = subtotal * discount_percent // 100
    return subtotal - discount_amount


assert fixed_total([100, 200], 10) == 270
assert fixed_total([100, 200], 0) == 300
assert fixed_total([100, 200], 100) == 0
assert fixed_total([], 10) == 0
~~~

Các assertions kiểm tra **case gây lỗi, hai biên 0/100 và danh sách rỗng**. Chúng chưa đầy đủ cho tất cả miền đầu vào, nhưng tốt hơn việc chỉ thấy một log “đã chạy qua”.

### 6.6. Dùng Python logging thay `print` bừa bãi

Trong một ứng dụng Python điển hình:

~~~python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

logger = logging.getLogger(__name__)
logger.info("event=service.started version=%s", "lab-1")
logger.debug("event=internal.state step=%d", 1)
~~~

Ví dụ này ghi ra **text logging** và dùng placeholder formatting. `DEBUG` sẽ không xuất khi root level `INFO` theo cấu hình ví dụ; điều đó giúp điều chỉnh độ chi tiết. Với production structured JSON logs, cần **formatter/library tương ứng** và cấu hình handlers phù hợp; `format=` ở đây chưa tạo JSON thật.

### 6.7. Không cấu hình root logger tùy tiện trong thư viện

Một thư viện tái sử dụng nên thường:

~~~python
import logging
logger = logging.getLogger(__name__)


def parse_count(text: str) -> int:
    logger.debug("event=parse.started text_length=%d", len(text))
    return int(text)
~~~

Nó **không gọi `logging.basicConfig()`** mỗi lần import; application/entrypoint chịu trách nhiệm chọn handlers, levels và sink. Làm vậy tránh một dependency ép log settings của toàn chương trình.

### 6.8. Đừng sử dụng logging để thay invariant validation

Sai:

~~~python
def withdraw(balance: int, amount: int) -> int:
    if amount > balance:
        logger.warning("insufficient balance")
    return balance - amount  # BUG: vẫn trừ dù không đủ tiền.
~~~

Đúng theo contract đơn giản “không cho số dư âm”:

~~~python
def withdraw_checked(balance: int, amount: int) -> int:
    if balance < 0 or amount <= 0:
        raise ValueError("Invalid balance or amount")
    if amount > balance:
        raise ValueError("Insufficient balance")
    return balance - amount


assert withdraw_checked(100, 60) == 40
~~~

Log không làm điều kiện sai trở nên an toàn; **guard/invariant** mới giữ correctness. Trong hệ đa request đồng thời, kiểm tra và update cần nằm trong **transaction/atomic operation** phù hợp: hàm local trên chưa tự bảo đảm tránh hai lần rút cùng số dư.

### 6.9. Một structured logger tối giản cho lab

Để hình dung JSON event mà không cần bên thứ ba, có thể viết:

~~~python
import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger("lab")


def emit_event(event: str, **fields: object) -> None:
    safe_fields = {
        key: value
        for key, value in fields.items()
        if key in {"request_id", "attempt", "result", "duration_ms"}
    }
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        **safe_fields,
    }
    logger.info("%s", json.dumps(record, ensure_ascii=False))


emit_event(
    "calculation.finished",
    request_id="R-LAB-1",
    result="success",
    duration_ms=4,
)
~~~

Đây là ví dụ **allowlist fields tĩnh**, không phải bộ redaction production hoàn chỉnh. `request_id` vẫn cần được validate/sinh an toàn; `result` có thể chứa PII nếu caller cung cấp tùy ý, nên trong production cần schema/typing/validation. Timestamps dạng ISO-8601 có timezone; duration phải đo bằng **monotonic clock** chứ không lấy hiệu hai wall-clock timestamps.

### 6.10. Đo duration bằng monotonic clock

~~~python
import time

start = time.perf_counter()
try:
    result = fixed_total([100, 200], 10)
finally:
    elapsed_ms = (time.perf_counter() - start) * 1000
    logger.debug("event=price.duration elapsed_ms=%.3f", elapsed_ms)
~~~

`time.perf_counter` phù hợp đo khoảng thời gian theo đồng hồ monotonic/performance của Python. Thời gian chạy mẫu rất ngắn dễ bị nhiễu bởi interpreter, scheduler hoặc logging; **không dùng một mẫu đơn** để kết luận performance. Khi benchmark cần warm-up, nhiều lần đo, phân phối và môi trường kiểm soát.

### 6.11. Đặt log trong vòng lặp có thể biến đổi timing

Nếu hàm chạy 1 triệu vòng, thêm `logger.info` ở **mỗi vòng** có thể khiến thời gian thực thi tăng mạnh hoặc thay scheduling. Một race condition có thể “biến mất” sau khi log thêm, vì log thêm mutex/I/O và làm thứ tự thread khác trước.

Giải pháp có thể là log **mẫu hiếm, counter tổng hợp, buffer riêng, trace snapshot hoặc deterministic test harness**, thay vì kết luận “thêm log đã chữa race”.

### 6.12. Quy tắc chọn mức chi tiết

Trước khi ghi một biến vào log, hãy hỏi:

1. Biến có giúp **phân biệt giả thuyết** nào không?
2. Có thể log **một giá trị tổng hợp** thay vì raw object không?
3. Sự kiện cần ghi **mỗi lần hay chỉ khi lỗi/đổi trạng thái**?
4. Có thể liên kết bằng request/span ID không?
5. Có nguy cơ PII/secrets hoặc cardinality quá cao không?
6. Có ảnh hưởng timing/availability không?

Nhật ký có mục đích thường có **ít trường, tên rõ, kiểm soát scope và giá trị chẩn đoán cao**.

## 7. Tái hiện lỗi và thu nhỏ bài toán

### 7.1. Vì sao reproduction quan trọng?

Khi một bug xảy ra một lần, ta chưa biết:

- Đầu vào nào thực sự cần thiết.
- Phiên bản nào đang chạy.
- Trạng thái ban đầu nào kích hoạt bug.
- Có yếu tố ngẫu nhiên, thời gian hay concurrency không.
- Test nào sẽ chứng minh fix đúng.

**Reproduction** biến mô tả mơ hồ thành **quy trình tạo lại một failure có thể quan sát**. Càng tái hiện ổn định, việc phân biệt nguyên nhân và kiểm chứng sửa càng dễ.

### 7.2. Một minimal reproducible example (MRE)

Giả sử ứng dụng 20.000 dòng báo lỗi khi nhập danh sách:

~~~python
def average(values: list[float]) -> float:
    return sum(values) / len(values)


# average([]) -> ZeroDivisionError.
~~~

Một MRE chỉ cần `values=[]` và hàm `average`, không cần server, database hay UI. Nó làm rõ **điều kiện biên danh sách rỗng**, từ đó xem đặc tả yêu cầu raise `ValueError`, trả `None` hay bỏ qua dữ liệu rỗng.

### 7.3. Đừng thu nhỏ quá mức làm mất nguyên nhân

Nếu bug chỉ xảy ra khi hai requests đồng thời sửa một row, một MRE chỉ còn một lời gọi tuần tự có thể **không tái hiện được race**. Một MRE đúng cần giữ **tất cả điều kiện cần**:

- Số workers/threads.
- Mốc synchronization.
- Database isolation level.
- Delay/timeout đặc biệt.
- Cache hoặc network state.

Nguyên tắc: **loại bỏ thành phần không cần**, không loại bỏ điều kiện kích hoạt.

### 7.4. Ghi chính xác đầu vào và môi trường

Một test tái hiện nên cố định:

~~~text
Source revision: S
Runtime: Python 3.x theo version cụ thể dùng trong test
OS/platform: lab machine/container image digest H
Config: feature_x=on, timezone=UTC
Input: chính xác các byte của payload thử nghiệm
Initial DB state: seed dataset v3
Random seed: 4242 (nếu dùng randomness)
Expected/actual: rõ ràng
~~~

Không phải mọi lỗi cần tất cả trường. Với lỗi format ngày giờ, **timezone/locale** quan trọng hơn số CPU. Với lỗi race, **concurrency/scheduler state** quan trọng hơn giao diện trình duyệt.

### 7.5. Delta debugging

**Delta debugging** là ý tưởng **rút gọn input hoặc điều kiện** vẫn giữ hiện tượng lỗi. Ví dụ một file cấu hình 200 dòng làm parser crash:

1. Chia input thành hai nửa.
2. Thử từng nửa hoặc các tập bổ sung theo chiến lược.
3. Giữ phần vẫn tái hiện lỗi.
4. Lặp lại tới khi không thể rút gọn theo phép biến đổi đang xét.

Không phải lúc nào chỉ thử “nửa trái/nửa phải” cũng đủ: bug có thể cần **tương tác giữa hai dòng ở hai nửa**, nên thuật toán delta debugging đầy đủ còn xét các subsets/complements và mức chia khác nhau.

### 7.6. Ví dụ rút gọn lỗi nhập liệu

Payload ban đầu:

~~~json
{
  "user": "lab-user",
  "items": [
    {"sku": "A", "quantity": 1},
    {"sku": "B", "quantity": 0}
  ],
  "coupon": null,
  "notes": "",
  "metadata": {"source": "demo"}
}
~~~

Nếu lỗi do **quantity=0** và logic chia cho quantity, có thể rút còn:

~~~json
{"items": [{"sku": "B", "quantity": 0}]}
~~~

Nhưng phải xác minh **đầu vào rút gọn vẫn tạo cùng failure type/stack/root cause**, không chỉ tạo một exception khác do thiếu các trường bắt buộc.

### 7.7. Golden input và dữ liệu tái hiện

Một test fixture có thể lưu input tối thiểu dưới dạng dữ liệu giả, với expected output và version. Nó hỗ trợ:

- Chạy lại sau khi sửa.
- Kiểm tra phiên bản sau không tái phát.
- Chia sẻ với reviewer mà không lộ production records.

Nếu bug được kích hoạt bằng dữ liệu người dùng thật, hãy **khử nhạy cảm hoặc tạo dữ liệu tổng hợp tương đương** trước khi đưa vào repository. Anonymization phải được đánh giá; xóa tên/email chưa chắc loại bỏ mọi thông tin nhận dạng.

### 7.8. Flaky reproduction và xác suất

Một race chỉ xuất hiện 1/20 lần chạy không có nghĩa “không thể tái hiện”. Hãy ghi:

~~~text
Test condition: 8 workers, seeded synthetic input
20 trials: 1 failure
200 trials: 12 failures
After synchronization fix: 0 failures in 2000 trials
~~~

Các số trên là ví dụ. Với một xác suất lỗi \(p\) độc lập giữa các lần thử, xác suất **không thấy lỗi trong n lần** là:

\[
P(\mathrm{zero\ failures})=(1-p)^n.
\]

Nếu \(p=0{,}01\), \(n=100\), thì \((0{,}99)^{100}\approx0{,}366\). Nghĩa khoảng **36,6%** khả năng không thấy lỗi dù tỷ lệ lỗi thực là 1% theo mô hình độc lập. Vì vậy **100 lần PASS không chứng minh lỗi đã hết**.

### 7.9. Giữ một test thất bại trước khi sửa

Quy trình:

~~~text
1. Viết test mô tả expected behavior.
2. Chạy với code cũ → FAIL theo lý do dự kiến.
3. Áp fix tối thiểu.
4. Chạy test cũ → PASS.
5. Chạy tests lân cận/toàn hệ → PASS theo scope.
6. Kiểm tra logs và behavior ngoài test nếu cần.
~~~

Nếu test **PASS ngay trước fix**, có thể test chưa chạm bug, expected sai, hoặc bug chỉ xuất hiện dưới điều kiện chưa mô phỏng. Đừng dùng một test như vậy để tuyên bố fix được xác minh.

### 7.10. Tái hiện không chỉ bằng unit test

Một vấn đề có thể cần:

- **Unit test:** thuật toán thuần.
- **Integration test:** transaction, cache invalidation, parser/serializer.
- **Contract test:** tương thích giữa client/server.
- **End-to-end test:** trải nghiệm nghiệp vụ qua nhiều thành phần.
- **Fault-injection test:** timeout, crash, message duplicate.
- **Concurrency test:** interleaving/atomicity.

Chọn **lớp thấp nhất vẫn giữ nguyên cơ chế gây lỗi** để test nhanh và ổn định, rồi thêm một test ở lớp cao khi cần bảo đảm các thành phần tích hợp đúng.

### 7.11. Tái hiện từ thời điểm production

Nếu có request/trace ID, artifact version và dữ liệu đã được khử nhạy cảm, có thể dựng lab tương đương. Không nên:

- Replay raw payment request vào production.
- Dùng dữ liệu thật trong test môi trường không được phép.
- Tắt security controls để “cho tái hiện nhanh”.
- Cố tái hiện bằng cách phá dữ liệu production.

Nếu cần test production có tác động, phải có **ủy quyền, giới hạn phạm vi, rollback plan và giám sát**; thường ưu tiên staging/lab với dữ liệu tổng hợp.

## 8. Đặt giả thuyết nguyên nhân có thể bác bỏ

### 8.1. “Có lẽ database” chưa phải một giả thuyết tốt

Một giả thuyết cần **đủ cụ thể để dự đoán dữ liệu**. So sánh:

| Phỏng đoán mơ hồ | Giả thuyết có thể thử |
| --- | --- |
| “Database lỗi.” | “Connection pool hết slot khi concurrency vượt 32; request chờ pool lâu hơn deadline 500 ms.” |
| “Cache sai.” | “Invalidate event phát trước commit nên cache được nạp lại từ row version cũ.” |
| “Code có race.” | “Hai workers cùng đọc counter=5 rồi cùng ghi counter=6 vì update không atomic.” |
| “Timezone gây lỗi.” | “Hàm so ngày dùng local midnight trong khi database lưu UTC, gây lệch ở boundary.” |
| “User nhập sai.” | “API chấp nhận quantity=0 dù contract yêu cầu quantity≥1.” |

Giả thuyết tốt nêu **cơ chế, điều kiện kích hoạt và quan sát dự đoán**. Nó phải có thể **bị bác bỏ** bởi một phép thử có ý nghĩa.

### 8.2. Viết theo mẫu H–P–E

Một mẫu:

~~~text
H (hypothesis):
  Request lỗi vì cache vẫn chứa version 7 sau khi DB commit version 8.

P (prediction):
  Với key K sau commit, DB version=8, cache entry version=7
  và response trả version=7.

E (experiment):
  Trong lab, cố định key K, commit version 8,
  đọc cache/DB version và lặp request theo cùng đường routing.

Falsifier:
  Nếu cache đã version=8 trước response nhưng response vẫn sai,
  H không giải thích được failure này.
~~~

Mẫu giúp buộc người điều tra nêu **dữ liệu nào sẽ làm mình đổi ý**. Không nên sửa một biến rồi gọi đó là kiểm chứng nếu không biết **trước đó dự đoán gì**.

### 8.3. Một giả thuyết có thể giải thích triệu chứng nhưng không là gốc

H: “API chậm vì database query mất 2 giây.” Bằng chứng trace có query 2 giây. Điều đó chưa chứng minh query execution là nguyên nhân gốc. Có thể:

- Query chờ lock vì transaction khác giữ lock lâu.
- N+1 queries làm pool nghẽn.
- Retry storm tạo tải bất thường.
- Network tới DB mất gói.
- Disk I/O đã bão hòa do backup chạy cùng lúc.

Ta có thể xác định **điểm chờ trực tiếp** rồi tiếp tục hỏi cơ chế nào tạo ra nó. Dừng ở “database chậm” có thể dẫn tới tăng resources nhưng không giải quyết lock contention.

### 8.4. Phân loại giả thuyết

Một bug có thể nằm ở:

1. **Input/validation:** assumptions đầu vào không đúng.
2. **Control flow:** điều kiện/nhánh/exception sai.
3. **State transition:** cập nhật thiếu/bị ghi đè.
4. **Algorithm:** công thức hoặc invariant sai.
5. **Data representation:** integer/float/encoding/timezone.
6. **Resource:** memory, CPU, disk, pool/queue.
7. **Concurrency:** race, lost update, ordering.
8. **Environment:** config, permissions, dependency version.
9. **Network/distributed behavior:** timeout, retry, duplicate, stale replica.
10. **Specification mismatch:** code đúng với một yêu cầu cũ nhưng hợp đồng mới khác.

Phân nhóm giúp tạo danh sách kiểm tra, nhưng không nên biến thành “checklist dài vô hạn”: ưu tiên từ bằng chứng gần nhất.

### 8.5. Evidence update: tăng/giảm độ tin tưởng

Giả sử hai giả thuyết:

- \(H_A\): cache stale.
- \(H_B\): serializer đọc nhầm trường.

Thử đọc trực tiếp database và cache:

| Quan sát | Tác động tới giả thuyết |
| --- | --- |
| DB version 8, cache version 7, API trả 7 | Ủng hộ \(H_A\), nhưng chưa loại hết lỗi serializer |
| DB version 8, cache version 8, API trả 7 | Chống lại \(H_A\) thuần túy, tăng nhu cầu kiểm tra serializer |
| Bỏ qua cache mà API vẫn trả 7 | Chống lại giả thuyết cache là điều kiện cần |
| Trả response từ DTO mới thì ra 8 | Ủng hộ giả thuyết mapping/serializer |

Không có phép thử nào **phải** chốt ngay root cause nếu các giả thuyết chưa độc lập. Tiến bộ là **thu hẹp tập giải thích phù hợp**.

### 8.6. Tránh bias xác nhận

**Confirmation bias** khiến lập trình viên chỉ tìm logs ủng hộ nghi ngờ ban đầu. Cách giảm:

- Liệt kê ít nhất **một giải thích cạnh tranh** có khả năng.
- Ghi rõ điều kiện **bác bỏ** giả thuyết.
- Chủ động tìm negative evidence.
- Nhờ người khác review khi bug ảnh hưởng dữ liệu quan trọng.
- Giữ nguyên dữ liệu/quan sát trước khi thử nhiều fixes.

Ví dụ nếu nghi database, hãy xác minh **có cùng lỗi khi thay DB bằng test double** không, hoặc **query nào** tạo chờ, thay vì chỉ grep từ `ERROR DB`.

### 8.7. So sánh trường hợp thành công và thất bại

Một bảng khác biệt có thể giúp:

| Thuộc tính | Case thành công | Case thất bại |
| --- | --- | --- |
| App revision | A7 | A7 |
| Region | X | Y |
| Runtime version | 3.x | 3.x |
| Cache TTL | 30 s | 30 s |
| DB replica lag | 0 ms | 1800 ms |
| Request class | Read | Read |

Replica lag là **biến khác biệt đáng thử**, nhưng region Y còn có thể có network/config khác. So sánh nhiều cases hoặc tạo thử nghiệm có kiểm soát để tách yếu tố.

### 8.8. Cần xem dữ liệu trái ngược

Nếu một hypothesis dự đoán **mọi request lỗi đều có cache miss**, nhưng 30% request lỗi ghi `cache_hit=true`, hypothesis đang thiếu hoặc sai. Có thể có hai loại lỗi chung một symptom. Đừng bỏ 30% dữ liệu để giữ một lời giải đơn giản.

### 8.9. Quyết định ưu tiên thử nghiệm

Thử nghiệm nên có:

- **Giá trị phân biệt:** kết quả A/B dẫn tới hai hướng xử lý khác nhau.
- **Rủi ro thấp:** không phá production data.
- **Chi phí thấp:** dễ dựng trong lab/test harness.
- **Tái lập:** có input/seed/initial state rõ.
- **Quan sát được:** có phép đo chuẩn, expected vs actual.

Một cách ra quyết định hữu ích là thử **điều kiện đơn giản, an toàn và có sức loại trừ cao** trước: xác nhận version/config, đọc stack trace, xem contract, tái hiện input biên.

### 8.10. Một phép thử âm tính có giới hạn

Thử 100 requests đều PASS sau khi tắt cache chưa đủ chứng minh “cache chắc là root” nếu cùng lúc tắt cache cũng:

- Đổi timing.
- Đổi route.
- Đổi concurrency.
- Tránh một code path khác.

Cần kiểm soát các biến thay đổi hoặc bổ sung instrumentation để xác định **cơ chế cache cụ thể**. Một intervention thường tác động nhiều yếu tố, đặc biệt trong hệ phân tán.

### 8.11. Khi nào một giả thuyết đủ mạnh để sửa?

Không cần chứng minh toán học hoàn toàn trong mọi bug, nhưng cần lý do đủ thuyết phục:

1. Tái hiện failure bằng điều kiện/đầu vào cụ thể.
2. Chỉ ra **câu lệnh/state transition** trái contract.
3. Giải thích vì sao nó sinh observed failure.
4. Một test hoặc phép thử phân biệt cho thấy **nếu cơ chế sai được thay đổi thì failure biến mất**.
5. Cân nhắc những nguyên nhân khác còn phù hợp.

Mục tiêu là **bằng chứng có thể phản biện/review**, không phải cảm giác “chắc mình đã tìm ra”.

## 9. Thử nghiệm phân biệt: thay một biến và quan sát

### 9.1. Thiết kế phép thử trước khi sửa code

Giả sử bug chỉ xuất hiện khi đọc từ cache, có hai giả thuyết:

- \(H_1\): entry được invalidated quá sớm.
- \(H_2\): serializer bỏ qua field `version`.

Một phép thử:

~~~text
Giữ cùng DB version=8 và cùng request payload.
Case A: response đi qua cache.
Case B: response bỏ qua cache, dùng DB trực tiếp.

Nếu A=7, B=8 → hỗ trợ cache-related explanation.
Nếu A=7, B=7 → cần xét serializer hoặc nguồn dữ liệu chung.
~~~

Điều kiện cần: case A/B chỉ khác cache path theo mức kiểm soát đạt được. Nếu bypass cache còn thay version ứng dụng hoặc môi trường, kết luận bị confound.

### 9.2. Control group và baseline

Khi đo độ trễ sau fix, phải có baseline:

~~~text
Baseline: build S1, config C, workload W.
Candidate: build S2, config C, workload W.
~~~

Nếu candidate chạy lúc traffic nhẹ hơn hoặc DB cache nóng hơn, **latency giảm** có thể không do fix. So sánh tốt hơn dùng **môi trường, workload, warm-up và cấu hình tương đương**, hoặc canary/control chạy song song với các giới hạn thống kê.

### 9.3. Thay một biến không luôn khả thi

Một build thay cả dependency version và runtime version, nên nếu test PASS không biết thay đổi nào giúp. Hãy:

- Thu nhỏ patch.
- Tách update thành hai PR.
- Dùng feature flag một yếu tố khi an toàn.
- Chạy matrix các tổ hợp version/config.

Khi không thể cô lập, ghi **những biến cùng đổi** và giới hạn mức kết luận; đừng tuyên bố quan hệ nhân quả mạnh hơn bằng chứng.

### 9.4. Kiểm tra giới hạn biên

Đối với hàm xử lý `n` phần tử:

~~~text
n = 0
n = 1
n = 2
n = max supported
n = max supported + 1
~~~

Các case này thường phát hiện **off-by-one, chia cho 0, vòng lặp không chạy, overflow và việc kiểm soát input size**. Với dữ liệu số, thêm giá trị âm, cực lớn, `None`/null, NaN nếu miền dữ liệu cho phép; không tự gửi tải cực lớn vào production.

### 9.5. Binary search trên phạm vi lỗi

Nếu bug xuất hiện sau một commit nào đó trong 64 commits liên tiếp, có thể dùng **binary search/bisection** qua các revision để tìm commit đầu tiên làm test thất bại, nếu:

- Build/test của từng revision có thể chạy.
- Test đủ ổn định.
- Tồn tại một ranh giới tương đối đơn điệu giữa pass và fail.

Mô hình nửa khoảng có thể cần khoảng \(\lceil\log_2 64\rceil=6\) lần thử để phân đôi; thực tế còn cost build, flaky tests và trường hợp bug xuất hiện rồi biến mất ở revision sau. Bisection tìm **điểm thay đổi tương quan**, vẫn cần kiểm tra nguyên nhân.

### 9.6. Delta debugging và binary search khác nhau

**Binary search** thường tìm ngưỡng/ràng buộc trong chuỗi có tính chất đơn điệu, ví dụ commit đầu tiên làm regression.

**Delta debugging** tìm tập con input/config tối thiểu vẫn tái hiện bug, có thể cần các phép thử nhiều subsets nếu lỗi phụ thuộc tương tác.

Không gọi mọi việc “chia đôi file” là binary search đúng, nếu điều kiện cần không đơn điệu hoặc một phần input thiếu làm test vô nghĩa.

### 9.7. Sử dụng assertions tại bất biến

Trong lab:

~~~python
def insert_sorted(values: list[int], item: int) -> list[int]:
    result = values + [item]
    result.sort()
    assert all(
        result[i] <= result[i + 1]
        for i in range(len(result) - 1)
    )
    return result
~~~

Assertion nêu **hậu điều kiện** của thuật toán trong môi trường test. Nhưng Python `assert` có thể bị loại khi chạy với optimization flags; không dùng `assert` thay cho **validation an toàn hoặc chính sách authorization** trong code production. Invariant nghiệp vụ bắt buộc phải được enforce bằng logic không thể bỏ qua.

### 9.8. Dùng một test để phân biệt hai công thức

Hai công thức:

\[
f_1(x)=x(x-1)/2,\qquad
f_2(x)=x(x+1)/2.
\]

Nếu một hàm supposed to tính \(\sum_{i=0}^{x-1}i\), công thức đúng là \(f_1\). Với \(x=0\), cả hai đều bằng 0, test **không phân biệt được**. Với \(x=3\):

\[
f_1(3)=3,\qquad f_2(3)=6.
\]

Một test có input chọn đúng có **sức phân biệt** cao hơn nhiều test chỉ ở \(x=0\).

### 9.9. Thử lỗi thời gian bằng clock giả

Code phụ thuộc `datetime.now()` có thể khó tái hiện bug lúc chuyển ngày. Một thiết kế dễ test nhận **clock/now** qua dependency injection:

~~~python
from datetime import datetime, timezone


def is_expired(expires_at: datetime, now: datetime) -> bool:
    if expires_at.tzinfo is None or now.tzinfo is None:
        raise ValueError("Need timezone-aware datetimes")
    return now >= expires_at


deadline = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
assert not is_expired(
    deadline, datetime(2026, 11, 30, 23, 59, tzinfo=timezone.utc)
)
assert is_expired(deadline, deadline)
~~~

Thay vì chờ đúng nửa đêm hoặc chỉnh clock máy production, test điều kiện biên **bằng đầu vào thời gian được kiểm soát**.

### 9.10. Thử lỗi concurrent bằng lịch có điều khiển

Một lost update:

~~~text
Initial counter = 0
Worker A reads 0
Worker B reads 0
Worker A writes 1
Worker B writes 1
Actual final = 1; expected after two increments = 2
~~~

Đây là lịch **giả lập interleaving**, không chứng minh một database cụ thể luôn xảy ra lỗi. Một phép thử có barrier/scheduler có thể ép lịch để tái hiện. Một fix cần **atomic increment/transaction/lock phù hợp**, không phải thêm log giữa read/write vì log làm chậm và có thể thay thứ tự.

### 9.11. Fault injection có phạm vi

Để kiểm tra retry logic, có thể dùng **test double** phản hồi timeout ở attempt 1 rồi success ở attempt 2. Để kiểm tra message duplication, gửi cùng event ID hai lần trong môi trường thử. Để kiểm tra DB conflict, có thể thiết lập two-worker interleaving có kiểm soát.

Không thực hiện network partition, xóa dữ liệu, kill service hay làm chậm production mà không có **quy trình chaos testing được cho phép**, phạm vi, metrics và rollback.

### 9.12. Kết quả phải được lưu dưới dạng có thể review

Một experiment record ngắn:

~~~text
Hypothesis: retry creates duplicate order because no idempotency key.
Prediction: two deliveries of same logical request create two rows.
Control: one delivery → one row.
Treatment: same delivery repeated → two rows in buggy version.
Fix: unique key + transaction handling; repeated delivery → one row.
Version: source revision and DB schema revision recorded.
Limitations: single DB, no region failover test.
~~~

Khẳng định mạnh nhất là điều test **thực sự đo**. Nếu chưa test failover, đừng ghi “exactly-once guaranteed in all distributed cases”.

## 10. Khoanh vùng nguyên nhân: control flow, data flow và trạng thái

### 10.1. Một lỗi có thể nằm ở đâu trên đường dữ liệu?

~~~text
Raw input
   ↓ parse
Validated input
   ↓ normalize
Domain model
   ↓ business rule
State transition
   ↓ persistence
Database record
   ↓ query/cache
Response model
   ↓ serialization
Client output
~~~

Khi client thấy giá sai, có thể dùng **checkpoints theo ranh giới** để tìm mốc đầu tiên giá lệch:

1. Raw/validated input đúng chưa?
2. Domain model tính đúng chưa?
3. DB đã lưu đúng chưa?
4. Cache/query trả đúng chưa?
5. Serializer/UI format đúng chưa?

Thay vì log toàn bộ stack ở mọi tầng, ghi **giá trị/version tối thiểu tại các ranh giới** với cùng correlation ID.

### 10.2. First bad state

Một chiến lược mạnh là tìm **thời điểm trạng thái đầu tiên vi phạm invariant**. Ví dụ:

~~~text
T0: balance=500
T1: withdrawal request amount=300 accepted
T2: withdrawal request amount=300 accepted
T3: balance=-100  <- failure observed
~~~

Vấn đề không nhất thiết nằm ở T3, nơi ta thấy số âm. Nó có thể nằm ở **bước xác nhận withdrawal thứ hai** thiếu atomicity. Cần tìm transition trước tiên khiến hệ **không còn bảo toàn invariant**.

### 10.3. Control-flow debugging

Với cấu trúc:

~~~python
def shipping_cost(weight: int, premium: bool) -> int:
    if weight <= 0:
        raise ValueError("Invalid weight")
    if premium:
        return 0
    if weight < 10:
        return 5
    return 10
~~~

Nếu người dùng báo `weight=10` đáng ra phí 5 nhưng thực trả 10, cần hỏi **đặc tả ranh giới**. Code dùng `weight < 10`; nếu yêu cầu là `weight <= 10`, đây là **off-by-one tại branch boundary**. Một log `selected_rule="heavy"` ở đầu ra có thể xác nhận branch chọn, nhưng không tự quyết định branch nào đúng nếu thiếu specification.

### 10.4. Data-flow debugging

Một biến có thể bị đổi ở nhiều nơi:

~~~text
input quantity=2
validated quantity=2
normalized quantity=2
mapped order.quantity=0
DB saved quantity=0
~~~

Nếu giá trị sai xuất hiện đầu tiên ở mapping, tập trung vào mapper/DTO/default values. Sửa database để “tự thay 0 thành 2” sẽ che một bug upstream và làm mất khả năng giải thích.

### 10.5. Stack trace: đọc từ điểm phát sinh và chuỗi nguyên nhân

Exception thường có:

- Loại exception.
- Đường gọi (call stack).
- File/line.
- Chained cause nếu được bảo toàn.

Với wrapper exception, log chỉ outer error có thể che original cause. Trong Python có thể dùng:

~~~python
def parse_quantity(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("quantity must be an integer") from exc
    if value < 1:
        raise ValueError("quantity must be positive")
    return value
~~~

Chaining giữ thông tin nguyên nhân kỹ thuật cho debugging. Nhưng log/caller không nên trả **full internal stack trace** cho end user nếu nó lộ cấu trúc nội bộ, đường dẫn file hoặc dữ liệu nhạy cảm.

### 10.6. Cause khác correlation

Một lỗi tăng sau khi triển khai revision S2. Có thể S2 gây bug, nhưng cũng có thể:

- Traffic đột ngột tăng cùng thời gian.
- Database migration riêng được chạy.
- Feature flag được bật.
- Nhà cung cấp bên ngoài gặp outage.
- Monitoring thay đổi cách đếm.

Cần **release timeline, diff, canary/control, traceback và thử lại dưới điều kiện tương đương**. “Sau khi deploy” là một đầu mối quan trọng, không phải bằng chứng nguyên nhân duy nhất.

### 10.7. Root cause và contributing factors

Một hệ hết memory:

~~~text
Immediate trigger: lượng request tăng 3 lần.
Mechanism: queue không có giới hạn, consumer chậm.
Latent design defect: không có backpressure/admission control.
Contributing factor: monitoring không cảnh báo queue depth.
Observed failure: process OOM/restart.
~~~

Nếu chỉ tăng memory limit, có thể trì hoãn failure nhưng **queue vẫn tăng không giới hạn**. Để sửa bền vững, cần xử lý cơ chế và phát hiện sớm, không chỉ thay điều kiện kích hoạt.

### 10.8. Không lạm dụng “5 whys”

Hỏi “tại sao?” nhiều lần giúp tìm lớp nguyên nhân, nhưng kết quả có thể bị bias nếu mọi câu trả lời chỉ theo một nhánh. Hệ phức tạp thường có **nhiều contributing factors**. Nên kết hợp timeline, event graph, change history, fault tree và bằng chứng định lượng, tránh quy về một cá nhân “đã mắc lỗi” mà bỏ qua hệ thống kiểm soát.

### 10.9. Khi một fix là workaround

Ví dụ tăng timeout từ 1 giây lên 10 giây làm một vài requests thành công. Đây có thể là:

- **Giải pháp đúng** nếu contract mới cho phép 10 giây và workload thực cần thời gian đó.
- **Workaround** nếu nguyên nhân là query thiếu index hoặc retry amplification.
- **Làm vấn đề xấu hơn** nếu nó khiến requests giữ connections/threads 10 lần lâu hơn.

Cần ghi rõ “đã giảm symptom” hay “đã sửa cơ chế nguyên nhân”, và kế hoạch theo dõi rủi ro còn lại.

### 10.10. Dùng invariant để kiểm tra causal story

Nếu bug là double charge, invariant có thể là:

\[
\forall r,\ \mathrm{chargeCount}(r)\le1
\]

trong phạm vi một logical request ID. Một giả thuyết giải thích được response timeout nhưng không giải thích vì sao \(\mathrm{chargeCount}=2\) là **chưa đủ**. Root-cause story phải nối được từ trigger qua state transition đến violation của invariant.

## 11. Kiểm chứng cách sửa: regression test và test oracle

### 11.1. Một patch “hết lỗi trong máy mình” chưa đủ

Người viết bug có thể chạy thử một input không còn lỗi, chỉ thấy exception không xuất hiện, không kiểm tra output có đúng nghiệp vụ, chưa chạy các trường hợp biên, không kiểm tra tác dụng phụ hoặc không xác nhận production đang dùng artifact vừa sửa.

Một **fix được kiểm chứng** cần bằng chứng rằng **hành vi sai cụ thể đã chuyển thành đúng**, đồng thời không gây lỗi mới trong phạm vi kiểm thử hợp lý.

### 11.2. Test oracle là gì?

**Test oracle** là nguồn quyết định kết quả nào đúng. Nó có thể là giá trị kỳ vọng tính từ đặc tả, implementation độc lập đủ đơn giản, property/bất biến toán học, API contract, golden fixture đã review hoặc một mô hình trạng thái nghiệp vụ.

Nếu expected được tính bằng **chính hàm bị lỗi**, test có thể luôn PASS:

~~~python
actual = buggy_total([100, 200], 10)
expected = buggy_total([100, 200], 10)
assert actual == expected  # Không kiểm chứng correctness.
~~~

Ví dụ đúng theo đặc tả giảm 10%:

~~~python
assert buggy_total([100, 200], 10) == 270
# FAIL: buggy_total trả 30.
~~~

### 11.3. Red → Green → Refactor

Một quy trình:

1. **Red:** viết test mô tả failure đã tái hiện; thấy FAIL với code cũ vì đúng bug cần sửa.
2. **Green:** sửa tối thiểu, chạy test cũ thấy PASS.
3. **Refactor:** nếu cần, dọn code giữ behavior, chạy lại tests.

Đây không phải luật mọi bug buộc phải viết test trước fix, nhất là incident khẩn cấp, nhưng là **phương pháp tăng giá trị chứng minh** và ngăn lỗi tái xuất hiện trong future updates.

### 11.4. Test phải kiểm tra outcome, không chỉ return code

Với API tạo order:

~~~text
Request create order with stable idempotency key K.
API returns HTTP 200.
~~~

Chỉ assert `HTTP 200` không chứng minh:

- Có đúng **một** order được commit không?
- Có hai payment side effects không?
- Response có đúng order ID sau retry không?
- Trạng thái DB/cache có nhất quán theo contract không?
- Event outbox có được ghi bền không?

Regression test tốt kiểm tra **outcome và invariants**, không chỉ “không exception”.

### 11.5. Test các boundary lân cận

Khi sửa lỗi ở `quantity=0`, không chỉ test `quantity=0`:

| Input | Mục đích |
| --- | --- |
| `-1` | Đầu vào dưới biên |
| `0` | Điều kiện từng gây lỗi |
| `1` | Giá trị hợp lệ nhỏ nhất |
| `2` | Giá trị bình thường |
| Giá trị rất lớn theo contract | Overflow/memory/resource limits |
| Không phải số | Type/schema validation |
| Null/missing | Required-field semantics |

Không gửi input cực lớn tới production để “test tải” nếu chưa có quyền và giới hạn. Trong lab, chọn values được kiểm soát để bảo vệ tài nguyên.

### 11.6. Metamorphic testing khi khó biết expected exact value

Một số bài toán không dễ tính kết quả chính xác nhưng có **quan hệ giữa nhiều đầu vào và đầu ra**. Ví dụ hàm sắp xếp:

- Output không giảm.
- Output chứa cùng multiset phần tử như input.
- Sắp xếp lần hai không đổi kết quả.

~~~python
from collections import Counter


def check_sort_properties(values: list[int]) -> None:
    result = sorted(values)
    assert all(
        result[i] <= result[i + 1]
        for i in range(len(result) - 1)
    )
    assert Counter(result) == Counter(values)
    assert sorted(result) == result


check_sort_properties([3, 1, 3, -2, 0])
~~~

Những properties có giá trị nhưng có giới hạn: đoạn code trên dùng `sorted` làm implementation, chưa thử một implementation tự viết. Trong dự án thực, gọi hàm cần test rồi kiểm các properties để tránh oracle chỉ lặp lại cùng thuật toán.

### 11.7. Property-based testing

Thay vì vài input định sẵn, property-based testing phát sinh nhiều inputs theo miền và kiểm bất biến:

\[
\forall x\in D,\quad P(f(x)).
\]

Ví dụ trong miền giá không âm và discount 0–100:

\[
0\le\mathrm{fixedTotal}(\mathrm{prices},d)\le\sum\mathrm{prices}.
\]

~~~python
def check_total_properties(
    prices: list[int], discount_percent: int
) -> None:
    assert all(x >= 0 for x in prices)
    assert 0 <= discount_percent <= 100
    value = fixed_total(prices, discount_percent)
    assert 0 <= value <= sum(prices)


check_total_properties([100, 200], 10)
check_total_properties([], 100)
~~~

Đây là **hai input minh họa**, chưa phải generator tự động. Công cụ property-based (nếu dùng trong dự án) còn có thể sinh dữ liệu và **shrink input** khi phát hiện failure; phải mô tả đúng domain.

### 11.8. Mutation testing

Sau khi sửa một phép so sánh `<`, có thể cố ý tạo mutation thành `<=`. Nếu bộ test vẫn PASS, có thể **chưa bao phủ ranh giới** khiến mutation thay đổi kết quả.

Mutation testing giúp đánh giá **độ nhạy phát hiện lỗi** của test suite, không chứng minh tất cả bug đều được bắt. Một mutation tương đương về ngữ nghĩa có thể không bị “kill” dù test tốt.

### 11.9. Không sửa bằng cách xóa test

~~~text
Bug report: expected 270, actual 30.
Developer sửa expected test từ 270 thành 30.
Test chuyển FAIL → PASS.
~~~

Đây không phải fix nếu specification vẫn yêu cầu 270. Có thể **đặc tả thật đã đổi**, nhưng cần review/biện minh bằng contract, không chỉ sửa expected để CI xanh.

### 11.10. Kiểm lỗi ở đúng lớp

Với parse input sai, unit test có thể đủ. Với transaction/locking, cần integration test với DB thật trong lab hoặc môi trường mô phỏng fidelity phù hợp. Với serialization giữa services, cần contract/end-to-end test.

Đặt quá nhiều tests ở end-to-end có thể gây chậm/flaky; đặt **mọi test ở unit** có thể bỏ qua config/network/database semantics. Lựa chọn **test nhỏ nhất vẫn chứa failure mechanism**.

### 11.11. Tránh “test passing because feature disabled”

Giả sử bug ở `feature_x=true`, nhưng sau fix test suite dùng config mặc định `feature_x=false`. Test PASS không liên quan bug. Regression test cần:

~~~text
feature_x=true
input gây lỗi
environment/version liên quan
assert kết quả đúng
~~~

Có thể thêm test `feature_x=false` để kiểm tương thích nhưng không thay test ở nhánh gây lỗi.

### 11.12. Kiểm chứng negative path

Đối với order API:

- Input hợp lệ tạo một order.
- Input không hợp lệ không tạo order.
- Retry cùng ID không tạo thêm order.
- Retry cùng ID nhưng payload khác trả conflict.
- DB timeout sau commit trả unknown/recoverable result theo contract.
- Hết quota thì request bị từ chối không giữ resource vô hạn.

Một fix cần kiểm cả **điều được phép và điều tuyệt đối không được xảy ra**.

### 11.13. So sánh trước/sau

~~~text
Bug: duplicate orders after response timeout.
Before: 10/10 trials create 2 rows with same logical request.
After: 0/1000 trials create duplicates in deterministic lab test.
Invariant: unique(order.request_id) enforced by DB.
Performance: latency P99 measured against baseline under test load.
Limitations: multi-region failover not exercised.
~~~

Các số là minh họa. Bằng chứng mạnh nhất là **invariant được enforce** kèm tests cho interleavings liên quan; số lần PASS bổ trợ chứ không tự chứng minh mọi lịch chạy.

### 11.14. Side effects cũng phải test

Nếu fix sửa response JSON nhưng vẫn âm thầm gửi hai emails, người dùng tiếp tục gặp lỗi. Kiểm writes DB, events trong broker/outbox, external provider calls qua IDs ổn định, final state và metrics. Trong test, dùng **test doubles/sandbox** thay vì payment/email thật.

### 11.15. Test coverage không bằng correctness

Line coverage 100% vẫn có thể thiếu giá trị biên, tổ hợp điều kiện, timeout/retry, concurrency, input độc hại và exception ở ranh giới commit.

Coverage chỉ cho biết **đường nào đã chạy**, không nói assertions đã đúng hoặc protocol giữ invariant.

## 12. Kiểm chứng nhiều lớp và điều kiện đóng bug

### 12.1. Thang kiểm chứng

Một fix quan trọng có thể đi qua:

~~~mermaid
flowchart TD
    A["Unit regression: bug cũ"] --> B["Boundary / property tests"]
    B --> C["Integration / contract tests"]
    C --> D["CI full suite + static/security checks"]
    D --> E["Staging reproduction + fault cases"]
    E --> F["Canary/feature flag"]
    F --> G["Production SLO & invariant monitoring"]
~~~

Không phải mọi typo cần toàn bộ chuỗi, nhưng bug ảnh hưởng tiền tệ/dữ liệu hoặc concurrency nên có **bằng chứng phù hợp hậu quả**.

### 12.2. Mỗi lớp trả lời câu hỏi khác

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Unit | Hàm thuật toán có đúng với input đã chọn? | Chiết khấu 10% cho 300 |
| Boundary/property | Có giữ invariant trên miền rộng? | Không âm, monotonicity |
| Integration | Components phối hợp đúng? | Transaction + cache invalidation |
| Contract | Client/server hiểu cùng schema? | Error code và field types |
| End-to-end | User journey đạt expected outcome? | Đặt một đơn hàng |
| Fault injection | Có giữ invariant khi timeout/crash/duplicate? | Không tạo order thứ hai |
| Performance | Fix có vi phạm latency/throughput budget? | P99 dưới threshold |
| Canary | Có regression trong traffic thực ở phạm vi nhỏ? | Error rate/invariant alerts |

### 12.3. Những điều cần chốt trước khi merge

- Có **mô tả bug**, cơ chế và expected behavior.
- Có test tái hiện lỗi cũ hoặc lý do cụ thể vì sao chưa tái hiện được.
- Có patch **đủ nhỏ và review được**.
- Có kiểm tra những case biên và side effects.
- Có thể trả lời “vì sao fix này đúng?” bằng **logic, test và bằng chứng**.
- Không còn debug logs nhạy cảm hoặc feature flags tạm thời không kiểm soát.
- Có kế hoạch rollout/rollback nếu production ảnh hưởng.

### 12.4. Change review cần chú ý bề rộng patch

Một developer nhân tiện refactor 15 module trong PR sửa một bug nhỏ làm khó xác định đường thay đổi nào thực sự xử lý nguyên nhân, test PASS vì fix hay refactor và rollback phần nào nếu canary lỗi.

Nên ưu tiên **small focused change**, giữ refactor lớn cho PR khác trừ khi refactor là điều kiện cần. Có thể cần thay nhiều module cho một invariant phân tán, nhưng phải **giải thích quan hệ giữa thay đổi**.

### 12.5. Rollback không tự là bằng chứng đúng

Một fix mới có thể lỗi, nên cần rollback. Nhưng rollback về bản cũ mang lại **bug cũ** và có thể không tương thích database schema mới. Một số thay đổi dữ liệu hoặc external side effects không đảo bằng đổi binary.

Kế hoạch có thể gồm rollback artifact nếu data tương thích, disable feature flag có điều kiện, roll-forward bằng hotfix, hoặc recover/reconcile state. Đừng tự hứa “rollback luôn an toàn” nếu chưa test chiều ngược dữ liệu.

### 12.6. Production verification sau deploy

Sau khi deploy fix, cần xác minh:

1. **Đúng artifact/version** đã qua test thực sự đang chạy.
2. Traffic đến những instances mới theo kế hoạch.
3. Log/trace cho những code paths liên quan thể hiện behavior mới.
4. Metric lỗi và business invariants cải thiện/đạt SLO.
5. Không tăng bất thường P95/P99, CPU, memory, queue depth, retries.
6. Không có regression từ related user journeys.
7. Có owner theo dõi cửa sổ quan sát phù hợp **tần suất bug cũ**.

Nếu bug trước đây chỉ xảy ra một lần mỗi tháng, quan sát 10 phút sau deploy không đủ tuyên bố “không thể tái diễn”. Có thể cần tests chủ động và đánh giá invariant mạnh hơn.

### 12.7. Kiểm chứng theo thống kê với lỗi hiếm

Nếu mỗi lần thử độc lập có xác suất failure \(p\), quan sát 0 failures trong \(n\) lần không loại bỏ \(p>0\). Một ước lượng giới hạn trên thô ở mức tin cậy xấp xỉ 95% khi 0 failures là **quy tắc 3/n** trong điều kiện Bernoulli độc lập, \(n\) đủ lớn:

\[
p_{\mathrm{upper}}\approx\frac{3}{n}.
\]

Nếu 0 failures trong 1000 trials, cận trên xấp xỉ **0,3%**, không phải 0%. Quy tắc này có giả định độc lập/đồng nhất xác suất; với concurrency tests, các lần chạy có thể **tương quan và không đại diện production**, nên không được dùng con số như chứng minh độ tin cậy thực.

### 12.8. Phân biệt fixed, mitigated và unresolved

Một ticket có thể được phân loại:

- **Fixed:** nguyên nhân được xác định và thay đổi có kiểm chứng hợp đồng.
- **Mitigated:** symptom/risk giảm nhờ biện pháp tạm, root cause chưa loại bỏ.
- **Cannot reproduce:** chưa tái hiện trong phạm vi thử và thiếu bằng chứng kết luận.
- **Monitoring:** đã triển khai candidate fix, đang chờ tín hiệu của một lỗi hiếm.
- **Not a bug/spec change:** hành vi phù hợp hoặc hợp đồng đã được làm rõ.

Không đóng lỗi rủi ro cao bằng nhãn `fixed` chỉ vì **không còn thấy log lỗi**, đặc biệt nếu logging bị tắt hoặc đổi sampling sau patch.

### 12.9. Definition of Done cho một bản sửa

Mẫu có thể đưa vào PR:

~~~text
Issue: <id>
Expected vs actual: <explicit>
Root cause / evidence: <state transition or code line>
Reproduction: <steps, input, version>
Before-fix test: FAIL (same mechanism)
After-fix test: PASS
Other tests: <scope/results>
Risk/side effects: <assessed>
Observability: <metrics/logs, privacy checked>
Rollout: <environment, canary, owner>
Rollback: <known-good artifact and data-compatibility notes>
Remaining uncertainties: <stated>
~~~

Mục đích không phải tạo thủ tục dài cho mọi typo, mà là **biến quyết định “đã sửa” thành kết luận có thể kiểm tra bởi người khác**.

### 12.10. Fix đúng cục bộ nhưng sai tổng thể

Ví dụ một hàm mới xử lý timeouts bằng retry 10 lần và unit test thấy thành công. Nhưng khi production có 1000 requests/s, mỗi request retry 10 lần có thể gây **tải gấp mười**, làm dependency quá tải sâu hơn.

Do đó cần kiểm tra **properties của toàn workflow**: deadline budget, maximum attempts, idempotency, backpressure và tải, không chỉ một function trả value mong muốn.

### 12.11. Regression test sống lâu hơn debug log tạm

Một debug log để tìm bug có thể cần xóa/tắt sau điều tra vì privacy/performance. Ngược lại, **regression test đáng tin** nên ở lại codebase để bảo vệ behavior. Đừng giữ log verbose vô hạn chỉ vì sợ bug quay lại; dùng tests, metrics và event logs có chủ đích.

### 12.12. Công bố hạn chế chưa kiểm thử

~~~text
PASS: 1000 repeated requests, one DB instance, no duplicates.
NOT TESTED: regional failover, duplicate payment provider webhooks.
~~~

Đây là mô tả **trung thực hơn** “đã sửa mọi duplicate bug”. Nếu vùng chưa kiểm chứng có rủi ro lớn, cần kế hoạch bổ sung tests hoặc mitigation trước khi rollout rộng.

## 13. Gỡ lỗi đồng thời, mạng và hệ phân tán

### 13.1. Tại sao log thời gian chưa đủ

Hai threads/services có thể thực hiện thao tác đan xen. Timestamps của hai process có thể lệch, log buffers có thể flush trễ, và việc thêm logging có thể **thay scheduler**. Một trace thời gian không phải bằng chứng tuyệt đối về thứ tự read/write nếu không có **version, lock/transaction IDs, sequence hoặc causal links**.

### 13.2. Lost update

Mô hình:

~~~text
Initial DB counter=10.
Worker A SELECT counter → 10.
Worker B SELECT counter → 10.
A UPDATE counter=11.
B UPDATE counter=11.
Expected after 2 increments=12; actual=11.
~~~

Giả thuyết: hai workers **read–modify–write** mà không có cơ chế atomicity/serialization phù hợp. Log có mục đích nên ghi **logical operation ID, read version, expected version, commit result**. Test cần ép interleaving bằng barrier/test DB transactions.

Một hướng sửa trong DB hỗ trợ câu lệnh update nguyên tử:

~~~sql
UPDATE counters
SET value = value + 1
WHERE id = :counter_id;
~~~

Câu lệnh này thay read–modify–write rời nhau bằng update được DB xử lý theo transaction/isolation contract của hệ cụ thể. Nếu invariant phức tạp qua nhiều rows, còn cần transaction/constraint/locking thích hợp; câu SQL **không chứng minh mọi giao dịch đa khóa an toàn**.

### 13.3. Optimistic concurrency control

Một cách tránh stale overwrite là dùng version:

~~~sql
UPDATE items
SET quantity = :new_quantity,
    version = version + 1
WHERE id = :item_id
  AND version = :expected_version;
~~~

Sau update, kiểm tra **số rows affected**. Nếu 0 có thể là **không tồn tại hoặc version conflict**, cần phân biệt theo contract. Với phiên bản cũ, update nên thất bại thay vì ghi đè im lặng.

Log có ích:

~~~text
event=item.update_conflict
item_key_hash=K
expected_version=7
observed_version=8
request_id=R2
~~~

Không chỉ log `"update failed"`; version giúp thử giả thuyết stale write. Hãy tránh in key gốc nếu nó nhạy cảm.

### 13.4. Deadlock khác slow query

Một deadlock có thể xảy ra khi:

~~~text
Transaction A giữ lock row 1, đợi row 2.
Transaction B giữ lock row 2, đợi row 1.
~~~

Hệ DB có thể phát hiện và abort một transaction. Đừng giải thích mọi transaction timeout là “DB bị chậm”. Thu bằng chứng như **deadlock error code, transaction IDs, lock waits, thứ tự truy cập rows**. Sửa có thể cần đổi **lock acquisition order**, giảm transaction scope hoặc retry với backoff nếu contract cho phép.

### 13.5. Heisenbug do logging

Một race có thể xảy ra khi hai threads cùng increment một counter thiếu đồng bộ. Sau khi thêm `print()` giữa read/write, lỗi “biến mất” vì I/O lock và scheduling thay đổi.

Không kết luận “print sửa race”. Hãy:

- Xem trạng thái shared mutable.
- Dùng scheduler/test harness có ràng buộc để ép interleaving.
- Tạo invariant như **count cuối phải bằng số increments hợp lệ**.
- Sửa bằng atomicity/locking hoặc message passing phù hợp.
- Giữ tests có thể phát hiện race dù không thêm logs chậm.

### 13.6. Timeout không chứng minh remote operation failed

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as DB
    C->>S: Create order K
    S->>D: COMMIT order K
    D-->>S: Commit success
    Note over S,C: Response lost
    C--xS: Timeout
~~~

Client thấy timeout nhưng operation **có thể đã commit**. Nếu retry với ID mới, có nguy cơ duplicate. Debug cần **business request ID và durable state query**, không chỉ log “request failed” ở client.

### 13.7. Hypothesis cho duplicate side effects

H: “Một logical operation không dùng stable idempotency key khi retry.”

Prediction:

- Hai attempts có cùng business intent nhưng **hai IDs khác nhau**.
- DB/provider ghi hai side effects.
- Nếu dùng cùng stable ID có durable deduplication, side effect chỉ xảy ra một lần theo contract.

Experiment nên dùng **mock/sandbox provider hoặc DB test**, không charge tiền thật. Tái hiện response-loss sau commit và thử hai trường hợp ID giống/khác.

### 13.8. Retry storm và lỗi lan rộng

Khi dependency chậm, clients retry đồng loạt. Mỗi request có 3 attempts ở Gateway và 3 attempts ở Service A có thể tạo tối đa **9 attempts** ở dependency dưới theo mô hình nhân attempts.

Một log có ích nên chứa:

~~~text
event=dependency.retry
logical_request_id=K
attempt=3
elapsed_ms=420
deadline_remaining_ms=80
reason=UPSTREAM_TIMEOUT
~~~

Nếu chỉ log mỗi attempt là một `ERROR`, dashboard có thể **đếm 9 lỗi cho một logical request** mà không thấy cơ chế khuếch đại. Cần metric cho both **logical failures** và **attempt failures** với nhãn đúng.

### 13.9. Replication lag và stale reads

Trong một hệ primary–replica:

~~~text
T1: Primary accepts write status=completed at log position 88.
T2: Client reads Replica B still at log position 86.
T3: B returns status=pending.
~~~

Nếu API hứa read-your-writes, đây là một violation theo contract. Hypothesis: read được route tới replica chưa đạt log position đã xác nhận. Có thể kiểm bằng **commit position, replica applied position, route, read token** thay vì chỉ ghi `"read stale"`.

Sửa có thể là route read tới leader hoặc replica đủ mốc, chờ catch-up trong deadline, hoặc điều chỉnh **consistency contract và response state** nếu nghiệp vụ cho phép. Không chọn replica nhanh nhất nhưng stale khi API yêu cầu mới nhất.

### 13.10. Message duplicate và consumer idempotency

Một broker at-least-once có thể giao lại event khi ACK mất. Nếu consumer ghi DB xong rồi crash trước ACK, event được xử lý lại là **hành vi hợp lệ của delivery model**.

Test cần gửi **cùng event ID nhiều lần**, kiểm side effect chỉ xảy ra một lần nhờ durable deduplication/transaction. Log phải phân biệt:

~~~text
event=consumer.delivery_received event_id=E attempt=2
event=consumer.duplicate_skipped event_id=E
~~~

Không coi mọi duplicate delivery là lỗi broker; lỗi có thể là consumer **không thiết kế idempotency** theo giao nhận đã cam kết.

### 13.11. Không nhầm correlation với consistency

Một trace ID nối được client, API và DB, nhưng không chứng minh **linearizable reads, transactional atomicity hay exactly-once side effects**. Những thuộc tính ấy cần protocol và kiểm chứng riêng. Logs/traces chỉ đưa ra **dấu vết quan sát** trong scope ghi nhận.

### 13.12. Giới hạn kiểm thử phân tán

Một test với hai containers chạy trên một máy có thể tái hiện một số message orders, nhưng không bao phủ **region failure, network partition phức tạp, disk/fsync behavior, clock drift, multi-version rollout**. Báo cáo phải ghi fault model được test.

Hãy kết hợp **deterministic simulations, integration tests, model checking khi phù hợp và fault injection được cấp phép**. Không dùng kết quả của một happy path test làm bằng chứng safety toàn cluster.

### 13.13. Lỗi cạnh tranh tài nguyên có thể nhìn giống bug logic

Một parser trả sai khi memory pressure cao có thể là:

- Code không xử lý allocation failure.
- Shared state bị sửa bởi worker khác.
- Timeout khiến trả fallback stale.
- Input bị truncate trong upstream proxy.

Đo **memory, GC pause, network status, payload length/checksum, exact code path** để phân biệt. Tăng RAM có thể thay symptom nhưng không đảm bảo đúng dữ liệu.

### 13.14. Tổng kết debug concurrency

Với lỗi đồng thời, hãy chỉ rõ:

1. **Trạng thái chia sẻ** nào bị truy cập.
2. Những thao tác nào **cần atomic**.
3. Interleaving nào gây invariant violation.
4. Log/trace/DB version nào hỗ trợ lịch đó.
5. Test nào ép lại lịch đó.
6. Fix nào làm interleaving xấu **không thể gây vi phạm** theo assumptions.

Sự biến mất của race sau một lần chạy chậm hơn không tương đương một **lập luận an toàn về mọi lịch thực thi**.

## 14. Debug dữ liệu, thời gian, môi trường và biểu diễn

### 14.1. Sai khác môi trường

Một bug chỉ xảy ra ở production có thể do:

- Config/feature flag khác.
- Runtime/OS/library version khác.
- Locale/timezone khác.
- File permissions/working directory khác.
- Data volume hoặc schema migration khác.
- Traffic pattern, thread count hoặc pool size khác.

Một **environment diff** có kiểm soát thường mang lại giá trị hơn việc thêm `print` vào mọi hàm. Nên ghi **version và các cấu hình không nhạy cảm** theo whitelist, không dump toàn bộ environment variables vì có thể chứa secrets.

### 14.2. Encoding và bytes

Một biểu thức hiển thị giống nhau có thể có **chuỗi Unicode code points khác nhau**, hoặc dữ liệu bị decode sai encoding. Khi cần debug:

- Xác định encoding ở boundary.
- Kiểm tra số bytes, số code points, normalization nếu nghiệp vụ cần.
- Test với ký tự có dấu/emoji/multibyte.
- Tránh log raw user text chứa PII.

Ví dụ:

~~~python
text = "Tiếng Việt"
raw = text.encode("utf-8")
assert raw.decode("utf-8") == text
assert len(raw) >= len(text)
~~~

Không dùng `len(text)` thay số bytes để áp giới hạn network payload. Python strings là chuỗi Unicode code points theo representation, còn UTF-8 có byte length khác.

### 14.3. Số thực và tiền tệ

~~~python
assert 0.1 + 0.2 != 0.3
~~~

Điều này minh họa biểu diễn floating-point nhị phân không biểu diễn chính xác mọi số thập phân. Nếu ứng dụng so tiền tệ bằng phép `==` của float hoặc cộng hàng triệu giá trị, cần xét **Decimal/đơn vị nguyên và quy tắc rounding** theo yêu cầu. Không sửa bằng việc tùy ý làm tròn mọi intermediate result nếu đặc tả yêu cầu khác.

### 14.4. Off-by-one

Ví dụ:

~~~python
def has_at_least_n_items(items: list[object], n: int) -> bool:
    return len(items) > n  # BUG nếu ý nghĩa là "ít nhất n".
~~~

Với `n=3`, danh sách ba phần tử phải trả `True`; code dùng `> 3` lại `False`. Bản sửa `>=` cần test `n-1, n, n+1`, cùng chính sách `n=0` và `n<0`.

### 14.5. Timezone, DST và đồng hồ

Một ngày lịch trong múi giờ người dùng không tương đương một khoảng UTC 24 giờ trong mọi trường hợp có **Daylight Saving Time**. Trong hệ thống:

- Dùng timestamp có timezone/UTC khi lưu các thời điểm tuyệt đối.
- Dùng `zoneinfo` hoặc thư viện phù hợp để chuyển **civil time**.
- Phân biệt **elapsed duration** với **calendar interval**.
- Kiểm tra ngày/giờ ambiguous/nonexistent trong vùng có DST.

Không sửa bug timezone chỉ bằng cộng thêm một giờ cố định, vì quy tắc DST có thể thay theo thời điểm/vùng.

### 14.6. Database NULL khác chuỗi rỗng hoặc số 0

Một query:

~~~sql
SELECT *
FROM orders
WHERE paid_at = NULL;
~~~

Trong SQL thông thường, so sánh `= NULL` không tạo `TRUE` theo three-valued logic; dùng `IS NULL` khi tìm các dòng chưa có giá trị:

~~~sql
SELECT *
FROM orders
WHERE paid_at IS NULL;
~~~

Nếu lỗi là “không thấy đơn chưa thanh toán”, log cần ghi **query shape, parameters đã redact và row counts**, không log toàn bộ dữ liệu bảng. Kiểm thử phải giữ SQL dialect/DB semantics thực tế.

### 14.7. Cache và invalidation

Khi cache sai, cần xác định:

- Source-of-truth là gì?
- Cache key được tạo thế nào?
- Entry version/TTL/last update?
- Ai invalidate, khi nào so với transaction commit?
- Có stale-while-revalidate/fallback policy không?
- Cache là shared hay per process?

Chỉ thấy cache hit cao hoặc miss thấp không cho biết **giá trị trả có đủ mới**. Thêm logging của `key_version`, `source_version` theo scope phù hợp giúp phân biệt cache invalidation lỗi với DB chưa commit.

### 14.8. Input bị sửa giữa các lớp

Một proxy có thể nén/giải nén, giới hạn body size hoặc thay headers; serializer có thể đổi `null` thành missing field; DB driver có thể chuyển integer thành decimal/string tùy mapping.

Nếu lỗi “input đã bị thay”, hãy đo **input length/type/schema/checksum ở boundary** với dữ liệu giả an toàn, không dump raw PII. Xác định **first bad representation** giống cách tìm first bad state.

### 14.9. Những biến môi trường có thể bí mật

Không ghi:

~~~text
logger.debug("env=%s", os.environ)
~~~

trong production vì `os.environ` có thể chứa API keys, DB passwords, tokens hoặc identifiers. Thay bằng:

~~~python
config_summary = {
    "feature_x_enabled": True,
    "worker_count": 8,
    "app_version": "lab-v2",
}
logger.info("config.summary %s", config_summary)
~~~

Đây là ví dụ whitelist các trường không nhạy cảm; trong hệ thật, ngay cả metadata môi trường cũng cần được đánh giá theo chính sách threat model.

### 14.10. Thay đổi dependency có thể tạo regression

Khi bug xuất hiện sau nâng package:

1. Xác minh **resolved version** và lockfile.
2. Xem changelog/breaking changes có liên quan.
3. Lập test chạy với hai versions trong lab.
4. Xác định behavior diff.
5. Không downgrade bất chấp security advisory nếu bản cũ có vấn đề nghiêm trọng.
6. Đề xuất compatibility fix hoặc bản đã được xác minh phù hợp.

Một build PASS chỉ chứng minh compile/test đã qua trong scope, chưa chắc mọi runtime paths với package mới tương thích.

### 14.11. Dùng diff có trọng điểm

Nếu hai environments khác hàng trăm biến, đừng đưa toàn bộ secrets ra một diff công khai. Có thể so **allowlisted config keys, version hashes, feature flags, runtime versions, schema versions** và các phép kiểm tra thiếu an toàn. Khi cần so secret rotation, ghi **trạng thái/phiên bản secret** trong hệ quản lý bảo mật thay vì giá trị secret.

### 14.12. Bản sửa biểu diễn cần giữ contract

Sửa encode từ Latin-1 sang UTF-8 có thể đúng cho text hiện đại, nhưng nếu dữ liệu legacy đã lưu bytes theo encoding cũ, chỉ thay decoder sẽ tạo ký tự sai. Cần **data migration, backward compatibility và tests với historical fixtures**; không “sửa” bằng cách bỏ dữ liệu không parse được.

## 15. Điều tra sự cố thực tế: ưu tiên an toàn và giữ bằng chứng

### 15.1. Không phải mọi bug đều có thể xử lý theo tốc độ bình thường

Một lỗi UI hiển thị khoảng trắng có thể sửa theo sprint. Nhưng lỗi mất dữ liệu, xử lý thanh toán trùng, rò secrets hoặc dịch vụ không phục vụ được nhiều người cần **incident response** và ưu tiên containment.

Một cách xếp phạm vi:

| Loại sự cố | Câu hỏi trước tiên |
| --- | --- |
| UI cosmetic | Ảnh hưởng người dùng nào, có workaround không? |
| Business correctness | Có vi phạm invariant hoặc tính tiền sai không? |
| Data integrity | Có dữ liệu bị mất/hỏng và phải giữ bằng chứng không? |
| Security/privacy | Có lộ secret/PII, phải cô lập/revoke access không? |
| Availability/performance | Có user-facing SLO đang bị ảnh hưởng không? |

Sự phân loại không phải chính sách severity tuyệt đối; phải xem **phạm vi ảnh hưởng và rủi ro thực tế**.

### 15.2. Một vòng điều tra production có kiểm soát

~~~mermaid
flowchart TD
    A["Detect / report"] --> B["Assess severity + blast radius"]
    B --> C["Contain harm when needed"]
    C --> D["Preserve evidence, assign owner"]
    D --> E["Form & test hypotheses safely"]
    E --> F["Fix / mitigate + verify in lab"]
    F --> G["Approved rollout / canary"]
    G --> H["Monitor + reconcile state"]
    H --> I["Post-incident review"]
~~~

Không phải cứ “ưu tiên log đầy đủ trước” trong mọi incident: nếu có **lỗ hổng đang bị khai thác hoặc rò dữ liệu**, cần containment theo quy trình an toàn để giảm thiệt hại, đồng thời bảo tồn bằng chứng hợp lý.

### 15.3. Đặt ownership và đường ra quyết định

Một incident hữu ích có:

- **Incident owner** điều phối ưu tiên/quyết định.
- **Investigator** kiểm tra evidence và hypotheses.
- **Fix owner** chuẩn bị thay đổi có test.
- **Communicator** cập nhật ảnh hưởng/trạng thái theo quy tắc.
- **Reviewer/approver** xem những thay đổi production nguy hiểm.

Trong nhóm nhỏ một người có thể đảm nhiệm nhiều vai, nhưng cần tránh mọi người cùng sửa config trên production **không có ghi nhận thay đổi**.

### 15.4. Incident timeline có ba loại thông tin

~~~text
09:00:00  OBSERVED  P99 /orders tăng 300ms→1500ms.
09:01:10  OBSERVED  Connection pool wait tăng.
09:02:00  CHANGE    Bật circuit breaker mitigation.
09:02:30  OBSERVED  HTTP 5xx giảm, nhưng payment pending tăng.
09:03:00  HYPOTHESIS Retry amplification từ tầng Gateway.
09:04:00  TEST      Lab fault injection tái hiện 9 attempts/call.
09:10:00  CHANGE    Giới hạn retry owner theo bản hotfix đã review.
09:13:00  OBSERVED  Attempts/logical request về ngưỡng expected.
~~~

Đây là timeline **minh họa**, không phải sự kiện thực. Phân biệt **OBSERVED, CHANGE, HYPOTHESIS, TEST** ngăn sự lẫn lộn giữa bằng chứng và lời kể.

### 15.5. Điều tra không nên tự làm lỗi nặng hơn

Rủi ro từ debugging production:

- Bật DEBUG logs trên toàn cluster gây I/O saturation.
- Dump memory chứa secrets/PII.
- Chạy query full-table scan trên database đang bão hòa.
- Dùng `SELECT ... FOR UPDATE` để “xem thử” rồi giữ lock lâu.
- Restart voters đồng loạt làm mất quorum.
- Thử lại payment với ID mới gây double charge.

Trước phép thử có tác động, cần đánh giá **load, authorization, dữ liệu, khả năng rollback và phương án thu bằng chứng ít xâm lấn**.

### 15.6. Canary với điều kiện dừng

Một bản sửa có thể được bật cho 1% traffic theo kế hoạch đã duyệt. Phải quyết định trước:

- Metric/trace/log nào quan sát?
- So với baseline/control ở cùng điều kiện ra sao?
- Mức tăng error rate/latency nào phải dừng?
- Business invariant nào **không được vi phạm dù tỷ lệ nhỏ**?
- Ai có quyền rollback/disable?
- Artifact nào là **known-good** và có tương thích dữ liệu không?

Không để 1% traffic đồng nghĩa **có thể thử lỗi tiền tệ trên người dùng thật**. Với rủi ro cao, cần test trước bằng sandbox/staging và kiểm soát riêng.

### 15.7. Monitor “root mechanism” không chỉ triệu chứng

Nếu bug do retry storm, sau fix không chỉ theo dõi `5xx rate` mà còn:

- Attempts per logical request.
- Retry budget exhaustion.
- Dependency queue wait.
- Request timeout rate.
- Circuit breaker state.
- Business completion latency.

5xx có thể giảm vì lỗi được biến thành `pending`, trong khi backlog tăng nguy hiểm. Một phép sửa tốt phải làm **cơ chế khuếch đại biến mất/được giới hạn**, không chỉ thay một status code.

### 15.8. Khi dữ liệu đã sai cần reconciliation

Nếu đã phát sinh duplicate orders hoặc bị ghi sai trạng thái, sửa code **không tự sửa historical rows**. Cần:

1. Xác định phạm vi/time window và IDs bị ảnh hưởng.
2. Đối chiếu với nguồn trạng thái có thẩm quyền.
3. Quyết định xử lý theo business rules.
4. Chạy migration/reconciliation có tính idempotent trong môi trường được kiểm soát.
5. Audit mỗi thay đổi và xác minh không làm hỏng trạng thái khác.

Không tự xóa duplicates trong production dựa vào một câu query chưa được review; có thể có đơn hợp lệ có vẻ giống nhau nhưng là giao dịch khác.

### 15.9. Postmortem không phải tìm người để trách

Một post-incident review nên giải thích:

- Customer impact và timeline.
- Technical mechanism/root cause.
- Trigger và contributing factors.
- Detection/recovery time và blind spots.
- Điều gì đã làm tốt/chưa tốt trong response.
- Code/test/observability/architecture actions cụ thể.
- Owner, due date và cách xác minh action hoàn tất.

Tập trung vào **cơ chế và controls** giúp tránh lặp lại lỗi; chỉ nói “developer bất cẩn” ít tạo ra một biện pháp phòng ngừa có thể kiểm chứng.

### 15.10. Giao tiếp trạng thái cần độ chắc chắn

Không nên thông báo “đã khắc phục hoàn toàn” khi mới bật mitigation. Có thể tách:

~~~text
Detected: triệu chứng được xác nhận.
Investigating: có hypotheses, chưa kết luận.
Mitigated: ảnh hưởng đã giảm, root cause chưa chắc đã loại.
Fix deployed: bản sửa được triển khai trên phạm vi xác định.
Monitoring: đang quan sát SLO/invariants.
Resolved: điều kiện đóng theo quy trình được đáp ứng.
~~~

Không phải mọi tổ chức dùng cùng status names; điều cốt lõi là **mỗi trạng thái gắn với bằng chứng và phạm vi**.

### 15.11. Log an toàn trong điều tra security

Khi nghi compromise, không tự đưa evidence logs vào một dịch vụ bên ngoài chưa được phê duyệt. Cần:

- Bảo toàn bằng chứng, metadata, access logs theo incident process.
- Hạn chế truy cập logs chứa credentials/PII.
- Không chạy payload độc hại để “xem nó làm gì” trên máy production/developer có secrets.
- Dùng isolated sandbox/investigation environment khi cần.
- Hợp tác với người phụ trách security/forensics nếu phạm vi vượt năng lực nhóm.

### 15.12. Chi phí sửa một lần và chi phí bảo trì

Một fix cần:

- Regression test để bảo vệ behavior.
- Monitoring phù hợp để phát hiện sớm.
- Documentation về contract/threat model khi cần.
- Cleanup debug logs và feature flags tạm.
- Kiểm soát việc rollback/deploy.

Nếu code đã sửa nhưng **test không giữ, logs quá ồn và alert không được cập nhật**, chi phí sự cố tương tự có thể lặp lại ở lần triển khai sau.

## 16. Ví dụ đầy đủ: truy tìm lỗi tạo đơn hàng trùng khi retry

### 16.1. Bài toán và bất biến

Một API:

~~~text
POST /orders
Input: request_id, product_id, quantity
Output: order_id, processing_status
~~~

Hợp đồng giả định:

- `request_id` định danh **một logical operation** trong phạm vi customer/tenant.
- Gửi lại **cùng ID + cùng payload** không tạo order thứ hai.
- Gửi cùng ID nhưng payload khác phải báo **conflict**, không âm thầm xử lý yêu cầu mới.
- Một request có thể nhận **unknown/pending** khi timeout; có API tra kết quả bằng ID.

Bất biến:

\[
\forall k,\ \mathrm{countCommittedOrders}(k)\le1.
\]

Đây là **mô hình lab**, không phải lời hứa rằng một endpoint thực nào có behavior tương tự.

### 16.2. Symptom đầu tiên

Khách hàng báo có hai orders sau khi app hiển thị “kết nối gián đoạn”. Log client:

~~~text
attempt=1 request_id=REQ-A result=timeout
attempt=2 request_id=REQ-B result=success
~~~

DB inventory sau đó có hai orders cùng product/quantity, nhưng khác `request_id`. Có thể là **hai lần người dùng chủ động bấm**; cũng có thể là retry không giữ stable ID. Chưa có đủ bằng chứng chỉ từ hai rows tương tự.

### 16.3. Liệt kê giả thuyết cạnh tranh

- \(H_1\): client retry tạo request ID mới mỗi lần.
- \(H_2\): client giữ ID nhưng server không dùng unique constraint.
- \(H_3\): broker giao duplicate event và consumer không deduplicate.
- \(H_4\): user thật sự chủ động tạo hai logical orders riêng.

**Cần phân biệt** một duplicate về nghiệp vụ với hai giao dịch hợp lệ, không được xóa rows chỉ vì cùng product và thời điểm gần nhau.

### 16.4. Thu log có mục đích

Đề xuất sự kiện:

~~~text
event=order.request_received
logical_request_id=K
attempt_id=A1
payload_fingerprint=F

event=order.db_commit
logical_request_id=K
order_id=O1
db_transaction_id=TX1

event=order.response_send_attempted
logical_request_id=K
attempt_id=A1
result=connection_closed
~~~

**Payload fingerprint** là một mã đại diện có chính sách phù hợp; nếu input thấp entropy chứa PII, hash không key có thể bị suy ngược bằng từ điển. Không cần log raw customer data để phân biệt payload giống/khác.

### 16.5. Dự đoán của từng hypothesis

| Hypothesis | Dấu hiệu dự đoán |
| --- | --- |
| H1 | Hai attempts được liên kết với một user action nhưng dùng hai logical IDs |
| H2 | Hai rows cùng logical ID hoặc concurrent insert conflict bị xử lý sai |
| H3 | Broker event ID xuất hiện nhiều lần, side effect được commit nhiều lần |
| H4 | Có hai user actions độc lập, IDs và intents hợp lệ |

Nếu log shows hai ID phát sinh từ **cùng UI action ID** và client retry helper luôn gọi `new_request_id()`, \(H_1\) có bằng chứng mạnh. Tuy vậy server vẫn nên có **idempotency protection** vì client có thể khác hoặc mạng gửi trùng.

### 16.6. Test tái hiện response loss

Một harness trong lab:

~~~text
1. Seed DB empty.
2. Client gửi create order với logical ID K.
3. Server COMMIT order K thành công.
4. Test harness cắt response cho client.
5. Client retry cùng intended operation K.
6. Query DB bằng K và kiểm count + payload.
~~~

Expected \(\mathrm{countCommittedOrders}(K)=1\). Nếu test harness tạo ID mới cho step 5, nó đang kiểm **bug của client identity strategy**, không còn kiểm server deduplication theo cùng key. Nên có **hai tests riêng** cho client giữ ID và server xử lý duplicate ID.

### 16.7. Một implementation lỗi trong môi trường tuần tự

~~~python
class BuggyOrderStore:
    def __init__(self):
        self.orders = []

    def create(self, request_id: str, product_id: str, quantity: int):
        new_order = {
            "order_id": len(self.orders) + 1,
            "request_id": request_id,
            "product_id": product_id,
            "quantity": quantity,
        }
        self.orders.append(new_order)
        return new_order


store = BuggyOrderStore()
store.create("K", "P", 1)
store.create("K", "P", 1)
assert len(store.orders) == 2  # Vi phạm invariant của lab.
~~~

Bug là **không kiểm tra logical ID trước side effect**, chưa liên quan network hay DB; demonstration cho thấy vấn đề ngay ở mô hình tuần tự.

### 16.8. Sửa mô hình local với dữ liệu đã lưu

~~~python
class ToyIdempotentOrderStore:
    def __init__(self):
        self.orders_by_request = {}

    def create(self, request_id: str, product_id: str, quantity: int):
        if not request_id or not product_id or quantity < 1:
            raise ValueError("Invalid order request")

        payload = (product_id, quantity)
        if request_id in self.orders_by_request:
            previous_payload, old_result = self.orders_by_request[request_id]
            if payload != previous_payload:
                raise ValueError("ID reused with different payload")
            return old_result

        new_order = {
            "order_id": len(self.orders_by_request) + 1,
            "request_id": request_id,
            "product_id": product_id,
            "quantity": quantity,
        }
        self.orders_by_request[request_id] = (payload, new_order)
        return new_order


store = ToyIdempotentOrderStore()
first = store.create("K", "P", 1)
second = store.create("K", "P", 1)
assert first == second
assert len(store.orders_by_request) == 1
~~~

Hạn chế quan trọng: đây là **object lưu trong bộ nhớ một process và xử lý tuần tự**. Hai processes với hai dict riêng hoặc crash/restart sẽ làm deduplication không bền; không dùng toy code để khẳng định exactly-once payment/order trên production.

### 16.9. Một hướng thiết kế production

Trong DB transactional được cấu hình phù hợp:

1. Dùng `(tenant_id, request_id)` làm unique key cho logical request.
2. Gắn **payload identity/hash theo chính sách** và status/result được lưu bền.
3. Thực hiện **claim request ID và create order trong cùng transaction** hoặc workflow có invariant tương đương.
4. Concurrent retries phải nhận cùng result/pending hoặc conflict theo contract.
5. Gửi side effects ngoài DB qua outbox/worker idempotent, không gọi payment provider tùy tiện hai lần.
6. Khi client timeout, tra lại bằng ID; không kết luận rollback.

**Unique constraint trên order ID thôi chưa đủ** nếu mỗi retry tạo order ID mới. Cần unique key nằm ở **logical operation boundary**.

### 16.10. Regression test phân tầng

| Test | Setup | Assertion |
| --- | --- | --- |
| Unit toy store | Cùng ID hai lần | Một record/result |
| Payload conflict | Cùng ID, khác quantity | Reject conflict |
| DB integration | Hai transactions đồng thời cùng ID | Một committed order |
| Response loss | Commit rồi drop response | Retry không tạo record mới |
| Broker duplicate | Event ID delivered twice | Side effect không lặp |
| Process restart | Retry sau restart | Durable result vẫn được nhận diện |
| Canary monitoring | Traffic thật theo policy | Duplicate business ID violations = 0 |

Không tự chạy payment requests thật khi test; dùng sandbox/test doubles được phép.

### 16.11. Kiểm chứng không lạm dụng logs

Ngay cả khi `order.db_commit` log biến mất, cần kiểm **database rows và source-of-truth state**. Nếu log bị sampling hoặc exporter drop, một số commits không xuất hiện trong log nhưng vẫn có thật. Với invariant nghiêm trọng, cần transaction constraints và reconciliation/audit, không dựa toàn bộ vào log aggregator.

### 16.12. Viết kết luận có phạm vi

Một báo cáo kỹ thuật tốt:

~~~text
Root mechanism:
  Client retry generated a new logical ID after response timeout.
  Server had no durable idempotency constraint at business operation scope.

Evidence:
  Same UI action produced two request IDs.
  Test harness reproduced response loss after commit.
  Both requests created distinct DB records.

Fix:
  Stable logical ID at client + durable DB uniqueness/result reuse.

Validation:
  Before-fix reproduction failed invariant.
  After-fix unit/integration/response-loss/concurrent tests passed.
  Staging monitored without duplicate results in tested workload.

Limitations:
  Multi-region failover and external provider webhooks require separate tests.
~~~

Đừng ghi “đã chữa mọi lỗi retry” nếu chưa kiểm mọi delivery/commit path. **Một bản sửa được tin cậy là bản sửa có cơ chế, bằng chứng và giới hạn được công bố.**

## 17. Quy trình thực hành hằng ngày và bàn giao bằng chứng

### 17.1. Một vòng debug 10 bước

Một nhóm có thể dùng khung sau khi nhận bug:

1. **Định nghĩa failure:** expected vs actual, độ nghiêm trọng, điều kiện kích hoạt.
2. **Xác định phạm vi:** version, môi trường, affected users, đường nghiệp vụ.
3. **Thu bằng chứng ban đầu:** error/trace/request IDs, logs, metrics và code path.
4. **Tái hiện:** tạo input/state/test harness nhỏ nhưng giữ điều kiện cần.
5. **Đặt tối thiểu hai giả thuyết khi phù hợp:** cơ chế, prediction, falsifier.
6. **Chọn phép thử:** giá trị phân biệt cao, rủi ro thấp, ghi kết quả.
7. **Tìm first bad state/branch:** liên kết input tới invariant violation.
8. **Sửa nhỏ và rõ:** thay cơ chế sai, không chỉ che symptom.
9. **Kiểm chứng:** red-before/green-after, boundary/regression, integration/fault path.
10. **Triển khai và theo dõi:** đúng artifact, canary, outcome/SLO, cleanup và record.

Khung này **không có nghĩa mọi bug đơn giản phải làm đủ 10 buổi họp**. Nó là chuỗi suy luận có thể thu gọn, nhưng không nên bỏ **bằng chứng và kiểm chứng** ở lỗi quan trọng.

### 17.2. Chọn công cụ theo câu hỏi

| Câu hỏi | Công cụ/biện pháp thường hữu ích | Cạm bẫy |
| --- | --- | --- |
| Dòng nào raise exception? | Stack trace, debugger | Exception có thể là hậu quả |
| Input nào kích hoạt? | Deterministic fixture, property-based test | Fixture mất điều kiện lỗi |
| Biến lệch ở đâu? | Boundary logs, assertions, watch expressions | Log quá nhiều/thay timing |
| Request chậm ở dịch vụ nào? | Distributed tracing, latency metrics | Span chậm không chắc root cause |
| Vì sao workflow retry? | Attempt/logical IDs + retry reason | Đếm attempts như logical errors |
| State bị ghi đè lúc nào? | DB versions, transaction/audit logs | Wall-clock ordering không đủ |
| Bug bắt đầu từ commit nào? | Version bisection/test harness | Flaky/non-monotonic test |
| Lỗi ngẫu nhiên? | Repeated trials, deterministic scheduler | Một lần PASS không chứng minh |
| Fix có đúng không? | Regression test + invariant proof | Test oracle từ chính code lỗi |
| Production đã chạy fix? | Artifact/deployment inventory | Chỉ nhìn merge status |

### 17.3. Biên bản giả thuyết

Một bản ghi đơn giản:

~~~text
Issue: CACHE-008
Observed: response version=7 after successful version=8 write.
Context: staging, build S, one cache and primary DB.

H1: Cache invalidation fires before DB transaction commit.
Prediction: cache reload in interval sees DB version=7.
Experiment: instrument commit position + cache version;
            test controlled ordering in integration lab.
Observed: reload query executes before commit.
Conclusion: H1 supported in reproduced path.

Alternative H2: serializer uses old field.
Falsifier: serialized DTO reflects current cache value;
           bypass cache after commit returns version=8.

Fix: invalidate after commit via appropriate coordination.
Before: test FAIL with stale response.
After: test PASS under the reproduced schedule.
Limitations: message delays and multi-region paths not tested.
~~~

Biên bản giúp reviewer thấy **kết luận đến từ quan sát nào**, không chỉ “mình thấy đúng”. Cần mô tả **idempotency/delivery** nếu invalidation được phát bất đồng bộ, vì after-commit event có thể delay hoặc duplicate; không tự tuyên bố cache luôn tức thì mới.

### 17.4. Nhật ký điều tra khác nhật ký ứng dụng

**Application log** là sự kiện hệ thống phát ra trong vận hành. **Investigation note** ghi:

- Giả thuyết đã thử.
- Phép thử và điều kiện.
- Kết quả.
- Vì sao bác bỏ/giữ giả thuyết.
- Quyết định sửa và giới hạn.

Không nên biến mọi suy đoán điều tra thành `logger.error("ROOT CAUSE DATABASE")` trong source. Hệ thống phải log **sự kiện đo được**; suy luận và kết luận nằm trong ticket/incident record có reviewer.

### 17.5. Bản sửa nhỏ cần ghi lý do

Một commit message hoặc PR description:

~~~text
Fix: avoid duplicate order creation after retry timeout

Symptom: same logical request created two DB rows.
Mechanism: retry generated new key; server lacked durable dedupe.
Change: preserve key across attempts and enforce uniqueness.
Regression: forced response loss after commit + concurrent retry.
Risks: migration of existing duplicate records handled separately.
~~~

Không cần viết chuyện dài; cần **giữ đường dây giải thích từ symptom đến fix và test**.

### 17.6. Một lỗi có nhiều “fixes” ở các tầng

Khi thấy duplicate messages, có thể chọn:

- Tắt retry hoàn toàn → giảm duplicates nhưng tăng mất requests.
- Thêm delay → thay timing, chưa loại cơ chế trùng.
- Thêm idempotency key → xử lý duplicate delivery có chủ đích.
- Dùng transaction/unique constraint → bảo đảm uniqueness bền.
- Thêm outbox → giữ event publication với consumer deduplication.

Không có lựa chọn nào nên áp dụng ngoài bối cảnh. Cần **xem tầng nào giữ invariant cuối cùng**; nếu dữ liệu cần chính xác, không dựa vào client luôn xử lý tốt.

### 17.7. Khi các giả thuyết đều chưa phân biệt được

Một quá trình điều tra tốt có thể kết luận “chưa đủ bằng chứng”. Bước tiếp theo:

1. Chọn **một phép đo mới** giúp chia tập giả thuyết.
2. Giới hạn sự kiện và sampling trong phạm vi an toàn.
3. Tăng fidelity của test harness với điều kiện thực.
4. Chỉ triển khai mitigation nếu cần và mô tả rõ là mitigation.
5. Định lịch/owner theo dõi với điều kiện quay lại điều tra.

Việc **không tự tin đoán một root cause** tốt hơn đưa một patch ngẫu nhiên vào production khi dữ liệu quan trọng đang chịu rủi ro.

### 17.8. Thông tin đáng giữ dài hạn

Sau khi issue đóng, lưu:

- Regression test và fixture đã khử nhạy cảm.
- Contract/invariant được làm rõ.
- Root-cause explanation đủ để người mới hiểu.
- Quyết định thiết kế giúp ngăn tái phát.
- Links tới change/test/rollout evidence phù hợp policy.
- Metric/alert cần giữ nếu rủi ro còn tồn tại.

Không cần giữ mọi debug log chứa raw inputs mãi mãi; retention cần dựa **mục đích và quyền riêng tư**.

### 17.9. Khi nên dừng thêm instrumentation

Sau khi hypothesis được xác minh, hãy đánh giá:

- Có event mới cần giữ làm **operational visibility lâu dài** không?
- Event có chứa PII/secret hay gây cardinality cao không?
- Có làm I/O/performance chậm đáng kể không?
- Có thể thay bằng metric/aggregate không?
- Cần xóa/tắt **verbose logging tạm** bằng một issue cleanup không?

Một instrumentation ban đầu có ích có thể trở thành **technical debt và privacy risk** nếu không quản lý vòng đời.

### 17.10. Một checklist bàn giao cho đồng nghiệp

Người tiếp nhận một bug nên nhận được:

~~~text
WHAT: behavior wrong, expected behavior, severity.
WHERE: source revision, environment, components involved.
WHEN: timestamps/time window with timezone, not assumed causality.
HOW TO REPRODUCE: exact sanitized input and setup.
EVIDENCE: trace/log IDs, metrics, DB versions, tests.
HYPOTHESES: predictions and tested/falsified alternatives.
CHANGE: patch and why it addresses mechanism.
VALIDATION: before/after tests and their limitations.
OPERATIONS: rollout state, monitoring, rollback plan.
OWNER: next action and condition for closure.
~~~

Một báo cáo có cấu trúc giúp giảm **thời gian người kế nhiệm phải khám phá lại những điều đã biết**.

## 18. Ngộ nhận và anti-pattern khi ghi log, tìm nguyên nhân, sửa lỗi

### 18.1. Bảng ngộ nhận

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Càng nhiều log càng dễ debug.” | Cần logs có context, schema, tính riêng tư và giá trị phân biệt cao. |
| “Dòng log cuối là root cause.” | Có thể là symptom/hậu quả; phải kiểm causal chain. |
| “Không có log lỗi nghĩa không có lỗi.” | Logs có thể bị sampling, drop, buffer; code có thể sai không exception. |
| “Một HTTP 200 chứng minh workflow đúng.” | Cần kiểm dữ liệu, side effects và invariant. |
| “Exception nói database timeout nghĩa database bug.” | Có thể pool, network, lock hoặc retries gây timeout. |
| “Tăng timeout là sửa mọi timeout.” | Có thể chỉ che vấn đề và tăng resource contention. |
| “Restart làm lỗi hết tức root cause là RAM.” | Restart đổi nhiều trạng thái: memory, cache, connections, leader. |
| “Tắt cache giúp thì chắc cache code sai.” | Cache bypass có thể đổi timing/route, cần kiểm cơ chế. |
| “Một correlation ID là bằng chứng transaction commit.” | ID chỉ liên kết sự kiện, không là durable state. |
| “Timestamps trên nhiều máy chứng minh thứ tự nhân quả.” | Clock skew và buffers có thể làm sai thứ tự hiển thị. |
| “Bật DEBUG trên toàn cluster là cách nhanh nhất.” | Có thể tạo overload và lộ dữ liệu. |
| “Log raw request body giúp debug chính xác nhất.” | Có thể lộ PII/secrets; dùng fields an toàn, minimization. |
| “Hash email là ẩn danh hoàn toàn.” | Hash không key dễ bị dictionary attack; còn rủi ro liên kết dữ liệu. |
| “Bắt exception và log là xử lý xong.” | Có thể che failure, trả success giả hoặc làm mất context. |
| “Flaky test PASS một lần nghĩa bug biến mất.” | Các lịch chạy ngẫu nhiên; cần điều kiện tái hiện và invariant. |
| “Thêm sleep giải quyết race.” | Sleep thay scheduling, không tạo atomicity. |
| “Một test PASS đã chứng minh mọi trường hợp.” | Test chỉ bảo đảm phạm vi input/setup và oracle đã chọn. |
| “Coverage 100% nghĩa không còn bug.” | Coverage không đo correctness của expected/invariants. |
| “Regression test phải dùng thật toàn bộ production.” | Chọn tầng nhỏ nhất giữ mechanism, dùng fixtures/sandbox. |
| “Bisection tìm được commit thì root cause đã rõ.” | Commit chỉ là điểm thay đổi; cần hiểu behavior gây lỗi. |
| “Lỗi chỉ ở production nên phải sửa trực tiếp trên production.” | Ưu tiên tái hiện lab, thu evidence không xâm lấn, phê duyệt khi thử production. |
| “Rollback image sửa mọi dữ liệu đã bị ghi sai.” | Data migrations/side effects có thể không thể đảo. |
| “Patch không còn exception thì bug fixed.” | Output/business invariant có thể vẫn sai. |
| “Không tái hiện được nghĩa user báo nhầm.” | Có thể thiếu dữ liệu, timing, scope hoặc environment. |
| “Sau deploy không còn alert nghĩa đã sửa.” | Alert có thể tắt/sampling khác; cần business outcome/SLO. |
| “Một instance đúng là cả hệ đúng.” | Race, network, replicas và phối hợp có thể khác. |
| “Một bản sửa nhanh nhất luôn tốt nhất.” | Có thể tăng load/risk hoặc phá contract. |
| “Tất cả vấn đề có một root cause duy nhất.” | Có thể có nhiều faults, triggers và contributing factors. |
| “Một đồng nghiệp có lý thì không cần phép thử.” | Giả thuyết cần bằng chứng và điều kiện bác bỏ, bất kể thâm niên. |

### 18.2. Anti-pattern: log và trả success giả

~~~python
try:
    charge_payment()
except Exception as exc:
    logger.error("Payment failed: %s", type(exc).__name__)
    return {"status": "paid"}  # Sai: nói paid khi chưa có bằng chứng.
~~~

Phải có API contract cho **success/rejected/pending/unknown** và idempotency; logging error mà trả status thành công là một failure nghiệp vụ nghiêm trọng.

### 18.3. Anti-pattern: sửa symptoms bằng retry vô hạn

~~~text
while not success:
    retry()
~~~

Nếu lỗi là permission denied/input sai, vòng lặp vô hạn không giúp. Nếu dependency overload, retries làm tình hình nặng hơn. Nên có **error classification, maximum attempts, deadline, exponential backoff/jitter, rate limits và stable logical ID** khi có side effect.

### 18.4. Anti-pattern: thay đồng thời nhiều biến để “thử hết”

Thay runtime version, database driver, cache TTL và timeout trong một lần; hệ hết lỗi. Không biết điều gì tạo cải thiện và không có cách duy trì fix khi một thay đổi bị rollback. Hãy **thử từng yếu tố hoặc test matrix** khi chi phí cho phép, ghi rõ nếu có confounders.

### 18.5. Anti-pattern: đếm dòng log thay số giao dịch

Một logical request có 5 retries có thể tạo 5 log errors, trong khi user-facing failure chỉ xảy ra một lần. Khi phân tích SLO, cần **định nghĩa đơn vị đo** (requests, attempts, users, payments), tránh alert “500 errors” không giải thích 500 attempts hay 500 distinct users.

### 18.6. Anti-pattern: sửa expected để test xanh

Nếu specification yêu cầu \(f(3)=6\) nhưng code trả 3, đổi expected từ 6 sang 3 mà không làm rõ contract là **ẩn lỗi dưới test**. Một expected hợp lệ phải có nguồn: đặc tả, invariant hoặc quyết định sản phẩm được review.

### 18.7. Anti-pattern: kết luận từ tương quan

“Lỗi xảy ra khi CPU > 80% nên CPU là root cause.” Có thể CPU tăng do vòng retry vô hạn **sau khi** dependency lỗi. Cần timestamp/causal events, scope CPU theo process/host, trace và controlled interventions để biết CPU là **nguyên nhân hay hậu quả**.

### 18.8. Anti-pattern: bỏ regression test sau fix

Một bug ngày hôm nay được sửa nhưng không có test; sáu tháng sau refactor làm nó quay lại. Những logs tạm thời có thể đã bị xóa, nên team mất cả **reproduction và oracle**. Giữ regression test đủ nhỏ, ổn định là một trong những lợi ích lớn nhất của debugging có hệ thống.

### 18.9. Câu hỏi phản biện trước khi tuyên bố “đã sửa”

1. Test nào **thất bại trước fix và PASS sau fix**?
2. Có cùng input/state/scheduling gây lỗi không?
3. Có test **biên và negative path** không?
4. Fix có bảo toàn **invariant dữ liệu** không?
5. Có race/network/timeout/duplicate paths liên quan chưa xét?
6. Logs hiện tại có đủ context, không lộ secrets và không gây quá tải?
7. Production đã deploy đúng artifact/version?
8. Monitoring nào sẽ phát hiện lỗi quay lại?
9. Rollback có an toàn với dữ liệu sau deploy không?
10. Còn điểm nào **chưa được kiểm chứng** và ai sở hữu?

### 18.10. Mục tiêu không phải chứng minh mình đoán đúng

Debugging tốt là khả năng **thay đổi giả thuyết theo bằng chứng**. Một experiment bác bỏ giả thuyết ban đầu vẫn có giá trị vì loại bỏ một đường sai. Một patch được review có thể dựa trên một **lập luận nhân quả rõ ràng** thay vì “mình đã thấy ba lần như vậy”. Đây là tinh thần của tư duy tính toán và phương pháp khoa học trong phát triển phần mềm.

## 19. Bài tập thực hành, câu hỏi tình huống và lời giải

### Bài 1 — Phân biệt triệu chứng và nguyên nhân

**Đề:** Endpoint `/orders` trả HTTP 500. Log cuối có dòng `payment service unavailable`. Một lập trình viên kết luận “payment service là root cause”. Kết luận đã đủ bằng chứng chưa?

**Giải:** **chưa**. HTTP 500 và log là quan sát; payment unavailable có thể là nguyên nhân trực tiếp hoặc hệ quả của retry storm/network/pool. Cần trace, loại timeout, attempt count, health và các bước trước; định nghĩa hypothesis và test để phân biệt.

### Bài 2 — Log nào có mục đích?

**Đề:** Chọn log hữu ích hơn cho lỗi reject đơn hàng.

~~~text
A: "bad order"
B: event=order.validation_rejected request_id=R1
   reason_code=QUANTITY_NOT_POSITIVE quantity=0
~~~

**Đáp án:** B, vì nêu **sự kiện, ID, điều kiện và lý do có cấu trúc**. Tuy nhiên cần kiểm `quantity` có phù hợp privacy policy, validate `request_id`, và không log payload khách hàng không cần thiết.

### Bài 3 — Authentication và logging

**Đề:** API developer định ghi nguyên giá trị `Authorization` header để debug request 401. Điều gì sai?

**Đáp án:** header có thể chứa **access token**, giúp người đọc log chiếm session/quyền. Nên ghi **auth failure reason code, token type hợp lệ, issuer category hoặc request ID** theo policy, không log raw token. Kiểm tra log formatter/SDK có tự ghi headers không.

### Bài 4 — Một HTTP 200 đã đủ?

**Đề:** API trả `200 OK` sau khi tạo order. Test chỉ assert status code. Bug được báo là tạo hai orders. Test có giá trị chứng minh fix không?

**Đáp án:** không đủ. Phải kiểm **count records theo logical request ID**, payload consistency và các side effects; nếu có retry, thử response loss/concurrent same-ID submissions.

### Bài 5 — Đọc stack trace

**Đề:** Một exception `ValueError("invalid integer")` phát sinh từ `int(raw_quantity)`, nhưng logger chỉ ghi `"request failed"`. Nên bổ sung gì?

**Đáp án:** tại exception boundary được phép, ghi **exception type/stack (sanitize), operation, sanitized input metadata (type/length), request ID**. Không dump raw data/secret; phân biệt validation error do user input với lỗi server bất ngờ.

### Bài 6 — Giả thuyết có thể bác bỏ

**Đề:** Chuyển câu “Cache bị lỗi” thành một giả thuyết H, prediction và falsifier.

**Một lời giải:**

~~~text
H: Cache invalidation phát trước DB commit làm cache reload version cũ.
Prediction: trong lịch tái hiện, cache reload thấy DB version=V,
            rồi DB commit version=V+1, response trả V.
Falsifier: reload sau commit nhận V+1 nhưng response vẫn trả V.
Experiment: controlled integration test với commit/cache events.
~~~

Falsifier chỉ bác bỏ **phiên bản giải thích cụ thể** của H, không chứng minh mọi dạng cache bug đều bị loại.

### Bài 7 — Phép thử nào phân biệt hai công thức?

**Đề:** Hàm cần tính tổng \(0+1+\ldots+(n-1)\). Hai công thức ứng viên: \(n(n-1)/2\) và \(n(n+1)/2\). Chọn n=0 hay n=3 để phân biệt?

**Giải:** n=0 hai công thức đều 0; n=3 cho **3 và 6**, phân biệt. Test nên chọn input làm **các giả thuyết dự đoán khác nhau**, không chỉ happy path.

### Bài 8 — Tái hiện bug danh sách rỗng

**Đề:** Hàm `sum(xs)/len(xs)` có lỗi với `xs=[]`. Viết expected behavior có thể kiểm tra.

**Gợi ý:** xác định contract, ví dụ yêu cầu **raise `ValueError` rõ ràng**:

~~~python
def safe_average(xs: list[float]) -> float:
    if not xs:
        raise ValueError("average requires nonempty input")
    return sum(xs) / len(xs)
~~~

Test cần assert nonempty case, empty case và dữ liệu hợp lệ. Một contract khác (trả `None`) có thể phù hợp cho bài toán khác; không tự quyết định expected nếu chưa có đặc tả.

### Bài 9 — Delta debugging

**Đề:** Một payload 100 trường làm parser crash. Sau khi bỏ 99 trường, parser vẫn crash với một trường `quantity=0`. Có thể kết luận nguyên nhân chắc là chia cho 0 không?

**Đáp án:** chưa. MRE cho thấy **điều kiện nhỏ gây failure**; cần xem stack/code path và xác minh failure sau rút gọn cùng cơ chế với lỗi gốc. Có thể parser crash vì missing required fields hoặc lỗi khác.

### Bài 10 — Red/Green

**Đề:** Developer sửa bug rồi viết test; test PASS. Có đủ làm bằng chứng bug đã được sửa không?

**Đáp án:** yếu hơn test thất bại trước sửa. Cần xem test có đúng điều kiện failure, và nếu có thể chạy trên commit cũ để chứng minh **Red**, rồi trên patch mới **Green**. Nếu không thể, ghi lý do và bổ sung evidence từ reproduction.

### Bài 11 — Regression test cho off-by-one

**Đề:** Hàm báo `True` khi danh sách có ít nhất n phần tử nhưng dùng `len(xs)>n`. Chọn bộ test tối thiểu cho n=3.

**Giải:** `len=2 → False`, `len=3 → True`, `len=4 → True`. Case n=3 ở đúng biên sẽ FAIL trước fix, PASS sau khi đổi thành `>=`.

### Bài 12 — Test oracle bị phụ thuộc implementation

**Đề:** Tại sao `assert f(x)==f(x)` là test kém?

**Đáp án:** nó kiểm **tính nhất quán tự thân** mà có thể đúng khi f sai. Expected cần nguồn **độc lập** từ contract/property/reference implementation; cũng cần kiểm side effects nếu hàm không thuần.

### Bài 13 — Log timestamp trên hai máy

**Đề:** A ghi `10:00:00.120 publish E`; B ghi `10:00:00.100 consumed E`. Có chứng minh B xử lý event trước khi A publish không?

**Đáp án:** không. Wall clocks có thể lệch. Dùng **message/event ID, broker offset/causal links** và giao thức để biết thứ tự send/receive. Không so raw monotonic clocks ở hai máy.

### Bài 14 — Concurrency lost update

**Đề:** Counter ban đầu 7. Hai threads đều đọc 7 rồi ghi 8. Expected nếu hai increments hợp lệ là bao nhiêu? Điều gì thiếu?

**Giải:** expected **9**; actual **8**. Thiếu atomicity giữa read–modify–write. Sửa có thể dùng **atomic increment/DB transaction/locking**; thêm sleep/log chỉ làm thay timing.

### Bài 15 — HTTP timeout sau commit

**Đề:** Server đã commit order, nhưng response tới client mất. Client kết luận “chưa tạo order” và gửi lại với ID mới. Rủi ro là gì?

**Đáp án:** **duplicate side effect**. Timeout là outcome unknown ở client. Dùng **stable logical ID**, durable deduplication/result lookup và test loss-after-commit, không retry bằng ID mới vô điều kiện.

### Bài 16 — Debug dependency timeout

**Đề:** Khi service B chậm, Gateway retry 3 lần và service A cũng retry 3 lần tới B. Một logical request có thể tạo tối đa bao nhiêu attempts tới B theo mô hình nhân attempts?

**Giải:**

\[
3\times3=9.
\]

Phải ghi cả **logical request ID, per-attempt ID, retry reason, deadline remaining**; retry budget có thể cần được đặt ở một tầng để tránh amplification.

### Bài 17 — Flaky test và xác suất không thấy lỗi

**Đề:** Một bug xảy ra độc lập mỗi lần thử với xác suất \(p=0{,}01\). Chạy 100 lần không thấy failure. Xác suất xảy ra kết quả ấy theo mô hình là bao nhiêu?

**Giải:**

\[
P(\mathrm{zero})=(1-0{,}01)^{100}
=0{,}99^{100}\approx0{,}366.
\]

Khoảng **36,6%**. Không thấy failure trong 100 lần vẫn khá có thể xảy ra; không được tuyên bố bug đã hết dựa trên kết quả này. Giả định độc lập giữa trials thường **không hoàn toàn đúng** với race/concurrency thực.

### Bài 18 — Quy tắc 3/n

**Đề:** Sau fix, 0 failures trong 2000 lần thử độc lập theo một mô hình Bernoulli. Cận trên xấp xỉ 95% theo quy tắc 3/n là bao nhiêu?

**Giải:**

\[
p_{\mathrm{upper}}\approx\frac{3}{2000}
=0{,}0015=0{,}15\%.
\]

Nó không chứng minh \(p=0\), và cận chỉ phù hợp với **giả định mô hình** của trials; không tự áp dụng cho production workload khác.

### Bài 19 — Lượng log mỗi giờ

**Đề:** Service có 1000 requests/s, mỗi request ghi 4 events, trung bình 500 bytes/event. Tính volume mỗi giờ trước overhead.

**Giải:**

\[
B=1000\times4\times500
=2\,000\,000\ \mathrm{bytes/s},
\]

\[
B_{\mathrm{hour}}=2\,000\,000\times3600
=7\,200\,000\,000\ \mathrm{bytes}
=7{,}2\ \mathrm{GB}.
\]

Chưa tính index/compression/redundancy. Bật DEBUG trên toàn cluster có thể tốn dung lượng và ảnh hưởng performance; cần sampling/retention/metrics hợp lý.

### Bài 20 — Cardinality trong metrics

**Đề:** Một metric dùng `request_id` làm label, trong một giờ có 500.000 request IDs khác nhau. Nguy cơ gì?

**Đáp án:** **high-cardinality time series**, tiêu tốn memory/storage/query capacity của metrics platform. Dùng labels ổn định như route/status/region, giữ request ID trong logs/traces để drill-down.

### Bài 21 — Log trước và sau transaction

**Đề:** Log `"write requested"` xuất hiện, không thấy `"write completed"`, client timeout. Có thể kết luận DB chắc chưa commit không?

**Đáp án:** không. Process có thể commit nhưng response/log bị mất; async logs có thể delay/drop. Cần **tra trạng thái bền** bằng business ID/transaction ID theo contract, không dựa vào việc thiếu một dòng log.

### Bài 22 — Race biến mất khi thêm logging

**Đề:** Một counter bị lost update 1/50 lần. Sau khi thêm `print()` trong critical section, 1000 lần không thấy lỗi. Tại sao chưa được coi là fix?

**Đáp án:** logging thay scheduling/lock/I/O và có thể che race. Cần **atomicity/lock/transaction** để loại cơ chế mất update, và test interleavings có điều khiển. Sự vắng mặt failure trong test sau logging không chứng minh mọi lịch an toàn.

### Bài 23 — Database NULL

**Đề:** Truy vấn `WHERE paid_at = NULL` không tìm được đơn chưa thanh toán trong SQL thông thường. Vì sao?

**Đáp án:** SQL dùng **three-valued logic**; so sánh với NULL qua `=` thường cho unknown, không TRUE. Dùng `IS NULL` theo yêu cầu, rồi kiểm test trên đúng SQL dialect/data schema.

### Bài 24 — Timezone boundary

**Đề:** Hệ thống lưu thời điểm hết hạn UTC nhưng backend dùng local midnight cố định để tính ngày. Bug chỉ xảy ra quanh ngày chuyển giờ DST. Sửa bằng cộng 1 giờ cho mọi ngày được không?

**Đáp án:** không. DST/offset thay đổi theo vùng/thời điểm, đôi khi thời gian local ambiguous hoặc nonexistent. Dùng timezone-aware timestamps, zone rules, clock injection và tests ở đúng các boundary.

### Bài 25 — Fix làm giảm symptom nhưng tăng tải

**Đề:** Tăng số retry mỗi request từ 2 lên 10 khiến một số API calls thành công hơn trong lab, nhưng production bị overload. Phân loại fix?

**Đáp án:** có thể là **mitigation sai hướng hoặc regression về toàn hệ**, chưa chứng minh root cause. Kiểm `attempts per logical request`, queue/load/deadline/side effects. Cần retry budget, backoff, idempotency và xử lý nguyên nhân dependency chậm.

### Bài 26 — Test không chạm nhánh lỗi

**Đề:** Bug ở `feature_x=true`. Test sau fix PASS khi `feature_x=false`. Nó chứng minh được gì?

**Đáp án:** chỉ rằng branch `feature_x=false` đạt những assertions đó. Nó **không kiểm** nhánh lỗi. Cần test cấu hình `true`, input/initial state liên quan và expected outcome; thêm test cho false để giữ compatibility nếu cần.

### Bài 27 — Binary search commits

**Đề:** Bug xuất hiện sau một trong 128 commits với một test pass/fail đơn điệu, build/test mỗi revision đáng tin. Số bước phân đôi lý tưởng là bao nhiêu?

**Giải:**

\[
\lceil\log_2 128\rceil=7.
\]

Đây là tính cho mô hình phân nửa; thực tế cost build, flaky tests và nonmonotonic behavior có thể thay đổi. Commit tìm được cần **đọc diff và giải thích cơ chế**, không tự là root cause.

### Bài 28 — Tracing không chứng minh causality

**Đề:** Trace cho thấy một HTTP request chờ payment provider 900 ms. Có đủ kết luận “provider bug” không?

**Đáp án:** chưa. Latency có thể từ network, client retry, connection pool, DNS, TLS handshake hoặc provider. Cần **phân pha spans/metrics, attempt count và controlled test**, xác định mốc đầu tiên bị trễ.

### Bài 29 — Fix một cache bug

**Đề:** API đôi khi trả value version=7 sau khi write version=8 thành công. Nêu hai giả thuyết và một phép thử phân biệt.

**Gợi ý:**

- \(H_1\): cache chưa invalidated/catch-up sau commit.
- \(H_2\): serializer lấy field cũ dù cache/DB đã version=8.
- Experiment: trong lab cố định DB version=8, so response khi đi **qua cache** với response **đọc authoritative source**, đồng thời đo cache version và serialized DTO. Nếu bypass cache trả 8 nhưng cache trả 7, nghi cache path; nếu cả hai trả 7 dù source version 8, điều tra mapping.

Cần kiểm soát route/config và không suy kết luận chỉ từ một timestamp.

### Bài 30 — Thiết kế log cho bug rate limiting

**Đề:** API trả 429 sai cho một số requests. Đề xuất trường log đủ giúp phân biệt policy nhầm, đồng hồ sai và state stale, nhưng không lộ token/user PII.

**Gợi ý:** `event=rate_limit.decision`, hashed/keyed bucket ID theo policy, rule version, window start, remaining quota, evaluated count, decision, reason code, monotonic elapsed duration, request/trace ID đã sanitize, service/region/version. Không log Authorization header, raw IP/user identifier nếu không có cơ sở/quyền; tránh high-cardinality metrics labels.

### Bài 31 — Bài tập tổng hợp: debugging một lần thanh toán lặp

**Đề:** Một ứng dụng báo hai khoản thanh toán sau client timeout. Team có log:

~~~text
Client attempt 1: request_id=A, timeout
Client attempt 2: request_id=B, 200
Payment provider: two successful charges, different keys
Database: one order row
~~~

Hãy lập giả thuyết, phép thử và tiêu chí fix.

**Gợi ý lời giải:**

1. Symptom: **hai charge**, không chỉ HTTP status; invariant “một logical payment chỉ charge một lần”.
2. H1: retry tạo **idempotency key mới**, provider coi hai charges là giao dịch khác.
3. H2: backend gửi hai requests độc lập do queue delivery duplicate.
4. H3: UI nhận hai user actions thật; cần phân biệt.
5. Thu **logical payment ID, provider request IDs, attempts, event IDs, commit status** đã redacted.
6. Test sandbox provider với response-loss sau successful charge.
7. Verify client/back-end giữ stable operation ID qua retries; kiểm durable mapping và provider idempotency contract.
8. Sau fix, test một charge trong các trường hợp retry, concurrent duplicate, process restart; xác minh outcomes bằng provider sandbox, không tiền thật.
9. Thêm metric duplicate business payment IDs và reconciliation cho sự cố lịch sử.
10. Báo rõ phạm vi test và đường webhook/region chưa kiểm.

### Bài 32 — Bài tập tổng hợp: lỗi chỉ xuất hiện sau deploy

**Đề:** API mới có P99 tăng từ 150 ms lên 1000 ms, request errors tăng. Cùng thời điểm có nâng DB driver và bật feature flag mới. Hãy thiết kế điều tra không kết luận vội.

**Gợi ý lời giải:**

1. Ghi version/time window của deploy, metrics/error scope và baseline.
2. Có hai variables thay: DB driver và feature flag; không thể quy ngay cho một yếu tố.
3. Thu traces cho đường chậm, pool wait, query duration, retry counts và error types.
4. Trong staging/canary có kiểm soát, test matrix **old/new driver × feature off/on** với cùng workload.
5. Dùng release diff/lockfile và config review, xác định first bad state.
6. Nếu một tổ hợp gây failure, tạo integration regression test.
7. Sửa cơ chế, kiểm kết quả có biên, load và side effects.
8. Rollout digest đã test với threshold, rollback compatibility và monitoring.
9. Không ghi “driver là root cause” nếu kết quả chỉ chứng minh feature cùng driver tạo tương tác.

### 19.1. Câu hỏi tự kiểm tra nhanh

**1. Logging có thể làm lỗi race biến mất không?**  
Có; logging đổi timing nhưng không thay atomicity.

**2. Dòng log cuối trước exception luôn là root cause?**  
Không; có thể là hậu quả hoặc event không liên quan.

**3. Không thấy log COMMIT có nghĩa DB chưa commit?**  
Không; response/log có thể mất sau commit.

**4. Correlation ID thay thế business idempotency key?**  
Không; scope và chức năng khác nhau.

**5. Red-before/green-after giúp gì?**  
Chứng minh test thực sự phát hiện failure cũ và candidate fix xử lý case ấy.

**6. 100% line coverage chứng minh code đúng?**  
Không; còn oracle, data, interleavings và side effects.

**7. Một lần test PASS chứng minh lỗi hiếm đã hết?**  
Không; cần reasoning và thử nghiệm phù hợp fault model.

**8. Unit test có luôn bắt được DB lost update không?**  
Không; thường cần transaction/concurrency integration test.

**9. Lỗi chỉ xuất hiện production có thể do môi trường?**  
Có; config, versions, traffic, timezone, data, concurrency.

**10. Log request body đầy đủ có an toàn mặc định?**  
Không; có thể chứa PII/secrets.

**11. Có thể dùng wall-clock timestamps ở hai máy để chứng minh thứ tự nhân quả?**  
Không; cần causal context/protocol evidence.

**12. Thêm sleep là sửa race?**  
Không; có thể che scheduler interleaving.

**13. HTTP 200 chứng minh một payment không bị charge hai lần?**  
Không; cần source-of-truth và idempotency/invariant.

**14. Rollback image có luôn rollback dữ liệu?**  
Không; migrations/external side effects có thể không thể đảo.

**15. Không tái hiện được có nghĩa bug report sai?**  
Không; có thể thiếu điều kiện kích hoạt.

**16. “Fixed” và “mitigated” là một trạng thái?**  
Không; mitigation có thể chỉ giảm ảnh hưởng mà root mechanism còn.

## 20. Tổng kết: điều tra như một phép kiểm chứng, không như một trò đoán lỗi

### 20.1. Mười hai nguyên tắc quan trọng

**Một — Bắt đầu từ hành vi có thể kiểm tra.** “Ứng dụng có vẻ sai” chưa đủ; cần expected/actual, input, version, environment và phạm vi ảnh hưởng. Khi specification chưa rõ, hãy làm rõ trước khi sửa.

**Hai — Phân biệt triệu chứng và nguyên nhân.** Exception, HTTP 500, P99 tăng hay log warning là **quan sát**, không tự chỉ ra fault gốc. Cần tìm first bad state hoặc state transition vi phạm invariant.

**Ba — Nhật ký có mục đích trả lời câu hỏi.** Chọn sự kiện, thông tin trạng thái và quyết định đủ để phân biệt giả thuyết; tránh rải `print()` tùy tiện hoặc dump toàn bộ objects.

**Bốn — Sử dụng structured context.** Event name, request/trace ID, attempt, version, reason code và elapsed time có thể giúp nối hành trình. Một ID chỉ có ích nếu **phạm vi/propagation** đúng; ID không chứng minh commit.

**Năm — Bảo vệ dữ liệu và khả dụng khi log.** Không ghi tokens/PII/secret, kiểm tra redaction, sampling, retention, log drop, I/O và high-cardinality metrics. Logging có thể thay timing của bug.

**Sáu — Reproduction là tài sản.** Một minimal example giữ đúng điều kiện kích hoạt và expected outcome giúp điều tra nhanh. Nếu bug phụ thuộc concurrency/network, phải giữ điều kiện ấy trong test harness.

**Bảy — Giả thuyết phải có điều kiện bác bỏ.** Nêu **cơ chế, prediction và phép thử phân biệt**, chủ động tìm giải thích cạnh tranh. Một phép thử ủng hộ chưa nhất thiết chứng minh nhân quả duy nhất.

**Tám — Tìm state đầu tiên sai.** Theo dõi dữ liệu qua parse, validation, business rules, persistence, cache/query và serialization; tập trung vào mốc đầu tiên khác expected, không tự sửa tầng hiển thị để che dữ liệu sai.

**Chín — Fix phải sửa cơ chế.** Tăng timeout, thêm sleep, restart hoặc tắt logs có thể làm symptom biến mất mà invariant vẫn bị phá. Cần giải thích vì sao thay đổi ngăn bug xảy ra trong phạm vi xác định.

**Mười — Test cần một oracle độc lập.** Regression test tốt FAIL trước fix, PASS sau fix; kiểm boundary, negative path, side effects và contracts, không chỉ “không có exception”.

**Mười một — Kiểm chứng đúng lớp và đúng fault model.** Unit tests cho thuật toán, integration/fault tests cho DB/mạng/concurrency; production canary với SLO/invariant monitoring theo rủi ro. Không suy từ 100 lần PASS ra “không bao giờ lỗi”.

**Mười hai — Kết luận cần giới hạn minh bạch.** Nêu những gì đã kiểm, chưa kiểm, điều kiện rollout, dữ liệu phải reconcile và owner theo dõi. **“Fixed” chỉ nên dùng khi có bằng chứng đủ theo contract**, không phải khi log tạm ngừng xuất hiện.

### 20.2. Ba mẫu suy nghĩ cần thuộc

**Mẫu quan sát:**

~~~text
What happened?       (dữ liệu quan sát)
What should happen?  (đặc tả/oracle)
Under what context?  (input, version, config, state)
How often?           (reproduction frequency/method)
What evidence?       (trace, logs, DB state, tests)
~~~

**Mẫu giả thuyết:**

~~~text
Hypothesis H: <cơ chế cụ thể>
If H is true, then <dự đoán có thể đo>.
If <kết quả bác bỏ>, revise/reject H.
Alternative: <một cơ chế khác cũng giải thích symptom>.
Experiment: <thử nghiệm an toàn phân biệt hai cơ chế>.
~~~

**Mẫu xác minh fix:**

~~~text
Before: reproduced test FAIL (same mechanism).
Change: focused patch addresses incorrect transition.
After: regression test PASS, boundary/integration tests PASS.
Business: invariant preserved, side effects checked.
Operations: correct artifact deployed, SLO monitored.
Limits: untested scenarios identified, owner assigned.
~~~

### 20.3. Một bảng “câu hỏi → bằng chứng”

| Câu hỏi muốn trả lời | Bằng chứng có ích | Điều không tự chứng minh |
| --- | --- | --- |
| Chương trình đi nhánh nào? | Event/branch code và input đã validate | Nhánh được chọn là nhánh đúng |
| Dữ liệu đổi từ đúng sang sai ở đâu? | Các checkpoint/version theo data flow | Đã xác định mọi nguyên nhân sâu xa |
| Vì sao request chậm? | Trace spans, queue/pool wait, dependency metrics | Dependency chậm là root cause duy nhất |
| Có race? | Controlled interleaving, state/version, invariant violation | Thêm sleep/log đã sửa race |
| Request timeout có commit không? | Durable DB/business state theo ID | Client timeout là rollback |
| Cache stale? | Entry version, source version, cache route | Cache là nguyên nhân gốc duy nhất |
| Fix đúng? | Red/green test, property/integration assertions | Mọi lịch/input tương lai đều đúng |
| Production hết lỗi? | Artifact versions, SLO/invariant monitoring | Không thấy alert = không còn bug |
| Có cần lưu log này không? | Diagnostic value, privacy, cost, retention policy | Càng nhiều log càng tốt |

### 20.4. Checklist trước khi bật một log mới

1. Tôi đang kiểm tra **giả thuyết nào**?
2. Sự kiện nên xuất hiện **trước/sau điều kiện hoặc thao tác** nào?
3. Cần trường nào để phân biệt **thành công, thất bại, retry và unknown**?
4. Có request/trace/business IDs với scope rõ không?
5. Có thể log **reason code/version/count** thay cho raw payload không?
6. Có dữ liệu nhạy cảm hoặc nguy cơ log injection không?
7. Event có tần suất cao làm tăng I/O/cardinality/storage không?
8. Tôi sẽ kiểm chứng log có thật sự ghi đúng điều kiện nào?
9. Logger có thể buffer/drop/reorder không?
10. Sau điều tra, event này nên **giữ, sample, giảm level hay xóa**?

### 20.5. Checklist trước khi chốt một giả thuyết

1. Expected behavior có đặc tả rõ không?
2. Tình huống lỗi có tái hiện hoặc có bằng chứng đáng tin không?
3. Giả thuyết mô tả **một cơ chế thực thi cụ thể** không?
4. Tôi đã dự đoán được **điều sẽ thấy nếu nó đúng** chưa?
5. Có kết quả nào có thể bác bỏ giả thuyết không?
6. Có ít nhất một giải thích cạnh tranh hợp lý không?
7. Phép thử đã kiểm soát các biến khác tới mức nào?
8. Có điểm sai đầu tiên trên data/control flow không?
9. Tôi có nhầm correlation/last log với causation không?
10. Kết luận có giới hạn nào chưa được kiểm chứng không?

### 20.6. Checklist trước khi đóng lỗi

1. Có **regression test** cho điều kiện gây lỗi không?
2. Test ấy FAIL trước sửa và PASS sau sửa, hoặc có evidence tương đương không?
3. Fix bảo vệ invariant, không chỉ che symptom?
4. Có test biên, negative paths và side effects liên quan?
5. Với concurrency/distributed bug, test có đúng interleaving/fault model không?
6. Logs/metrics/traces có được cấu hình an toàn và còn hữu ích không?
7. Có kiểm performance/retry/load regressions không?
8. Production đã nhận **đúng artifact/version đã duyệt** chưa?
9. Rollback/data migration/compensation có kế hoạch phù hợp không?
10. Những giới hạn chưa kiểm được ghi rõ và có owner không?

### 20.7. Liên hệ với kiến thức nền tảng khoa học máy tính

Chủ đề này nối nhiều khái niệm:

- **Logic và suy luận:** giả thuyết, phản ví dụ, điều kiện bác bỏ, invariant.
- **Thuật toán và cấu trúc dữ liệu:** binary search, delta debugging, graph/data-flow, complexity.
- **Lập trình:** functions, contracts, exceptions, stack traces, scoping.
- **Biểu diễn thông tin:** encoding, integer/float, JSON, timestamps, byte length.
- **Hệ điều hành:** processes/threads, scheduling, files, memory, I/O và logging buffers.
- **Mạng:** timeouts, retries, correlation IDs, loss/delay.
- **Cơ sở dữ liệu:** transactions, locks, versions, NULL, stale data.
- **Hệ phân tán:** replica lag, idempotency, unknown commit và causal order.
- **An toàn thông tin:** least privilege, secrets/PII protection, secure incident response.
- **Kiểm thử:** test oracle, regression, properties, deterministic reproduction và fault injection.

Không phải những mảng này tách rời. Một bug hiển thị sai tiền có thể bắt đầu từ **đơn vị số**, một bug trùng order đến từ **retry qua mạng**, và một bug không tái hiện đến từ **scheduler**; cách điều tra đều dựa trên **mô tả trạng thái, quan sát, giả thuyết, phép thử và invariant**.

### 20.8. Kết luận cuối cùng

**Gỡ lỗi giỏi không phải đoán nhanh một dòng code cần sửa.** Đó là khả năng đặt câu hỏi có thể kiểm chứng: điều gì thực sự đã xảy ra, trạng thái đầu tiên sai ở đâu, bằng chứng nào phân biệt những nguyên nhân cạnh tranh, và phải thay cơ chế nào để hành vi đáp ứng đặc tả. Nhật ký có mục đích giúp giữ lại các **sự kiện và quyết định quan trọng**; giả thuyết có thể bác bỏ giúp tránh sửa theo cảm giác; regression tests và invariant checks giúp biến một fix thành **bằng chứng có thể lặp lại và review**.

Trong hệ thống thực, việc xác minh còn cần chú ý **side effects, dữ liệu bền, thời gian, concurrency, versions, môi trường và quyền riêng tư**. Một request timeout có thể đã commit; một race có thể biến mất khi thêm log; một build đã merge có thể chưa chạy ở mọi production instances; và một test PASS có thể chưa bao phủ cơ chế gây lỗi. Vì thế người kỹ sư nên giữ được **chuỗi giải thích minh bạch từ báo cáo lỗi đến kết quả triển khai**, không vượt quá phạm vi bằng chứng.

Khi áp dụng nhất quán, quy trình **quan sát → tái hiện → giả thuyết → thử nghiệm → sửa → hồi quy → theo dõi** không chỉ giúp giải quyết một bug hiện tại, mà còn tạo ra hệ thống **dễ hiểu, dễ vận hành, ít lỗi lặp lại và đáng tin hơn**.
