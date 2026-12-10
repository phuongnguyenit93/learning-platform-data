# Liên kết metric, log và trace theo cùng phiên thử nghiệm

Trong một bài kiểm thử độ tin cậy, metric có thể cho thấy p99 tăng, log ghi nhận nhiều timeout và trace chỉ ra một dependency đang chậm. Nếu ba nguồn này không thể liên kết với cùng lần chạy, nhóm phải dò tìm thủ công và có thể ghép nhầm dữ liệu từ các phiên thử khác nhau. Khi đó, việc xác định nguyên nhân, phạm vi ảnh hưởng và thời điểm phục hồi trở nên khó tin cậy.

Để phân tích được một lần chạy, cần tạo một **định danh phiên thử nghiệm dùng chung** và truyền ngữ cảnh đó qua các thành phần. Metric cho biết xu hướng và mức độ; log ghi lại sự kiện chi tiết; trace mô tả đường đi và thời gian của một request qua nhiều service. Ba loại telemetry bổ sung cho nhau khi có các khóa liên kết, timestamp và metadata nhất quán.

Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, cách liên kết này hỗ trợ kiểm tra SLI/SLO, lỗi dependency, quá tải, chạy dài hạn, fault injection, failover và phục hồi theo RTO/RPO. Bài học này hướng dẫn cách tổ chức định danh, truyền context, thiết kế telemetry và dựng lại timeline cho cùng một phiên thử.

## 1. Vai trò của metric, log và trace

Ba tín hiệu quan sát trả lời những câu hỏi khác nhau:

| Tín hiệu | Trả lời câu hỏi | Ví dụ trong reliability test |
|---|---|---|
| **Metric** | Điều gì đang thay đổi, mức độ và xu hướng ra sao? | Request rate, error rate, p95/p99 latency, queue depth, CPU, replication lag |
| **Log** | Sự kiện cụ thể nào đã xảy ra và có ngữ cảnh gì? | Timeout tới inventory, circuit breaker mở, node được thăng cấp, transaction bị rollback |
| **Trace** | Một thao tác đi qua những thành phần nào, chờ ở đâu và mất bao lâu? | Gateway → checkout → inventory → database; thời gian từng span và lỗi từng dependency |

Metric thường được tổng hợp theo cửa sổ và nhãn có số lượng giá trị hữu hạn. Log là bản ghi sự kiện có cấu trúc, có thể chứa định danh request và chi tiết lỗi. Trace gồm các span liên kết theo quan hệ nhân quả, giúp phân rã latency và tìm service tạo ra lỗi.

Không nguồn nào thay thế hoàn toàn nguồn còn lại. Metric có thể phát hiện p99 tăng nhưng không giải thích request nào chậm. Log có thể ghi timeout nhưng không cho thấy tổng số request bị ảnh hưởng. Trace có thể giải thích một request nhưng không tự đại diện cho toàn bộ lưu lượng. Cần dùng metric để tìm khoảng thời gian và phạm vi, trace để lần theo đường đi, log để xác minh sự kiện chi tiết.

## 2. Phân biệt các định danh cần dùng

Không nên dùng một ID duy nhất cho mọi mục đích. Một phiên thử nghiệm có thể tạo ra hàng nghìn request và mỗi request có một trace riêng. Nên phân biệt các định danh sau:

| Định danh | Phạm vi | Công dụng |
|---|---|---|
| `test_run_id` | Toàn bộ một phiên thử nghiệm | Gom tất cả workload, fault event, metric context, log và trace thuộc cùng lần chạy |
| `scenario_id` | Một kịch bản trong kế hoạch test | Phân biệt thử nghiệm dependency latency, node failure, overload hoặc recovery |
| `attempt_id` | Một lần thực thi hoặc lần lặp của kịch bản | Phân biệt các lần chạy lại và các lần thử độc lập |
| `request_id` | Một request hoặc thao tác đầu-cuối | Tìm log và kết quả của một thao tác cụ thể |
| `trace_id` | Một distributed trace | Liên kết các span thuộc cùng đường xử lý phân tán |
| `span_id` | Một thao tác bên trong trace | Xác định service, lời gọi hoặc bước xử lý cụ thể |
| `fault_id` | Một lần tiêm lỗi có kiểm soát | Liên kết sự kiện bắt đầu/kết thúc fault với dữ liệu bị ảnh hưởng |
| `entity_id` | Một thực thể nghiệp vụ thử nghiệm | Đối soát đơn hàng, payment, event hoặc bản ghi sau phục hồi |

`test_run_id` nên được tạo trước khi bắt đầu workload và giữ nguyên trong toàn bộ phiên thử. `attempt_id` thay đổi khi chạy lại. `trace_id` thường thay đổi theo từng request hoặc trace; không nên ép tất cả request của một phiên dùng cùng một trace ID vì trace sẽ quá lớn và mất ranh giới giữa các thao tác.

Một `request_id` có thể trùng với định danh do client tạo hoặc được gateway sinh ra, nhưng phải có quy tắc rõ ràng. `trace_id` phục vụ truy vết phân tán; `request_id` phục vụ liên kết nghiệp vụ hoặc request ở các hệ thống không hỗ trợ tracing. Có thể lưu cả hai nếu chúng có ý nghĩa khác nhau.

## 3. Tạo metadata chung cho phiên thử nghiệm

Trước khi chạy, tạo một manifest hoặc bản ghi metadata chứa thông tin đủ để xác định lần thử:

- `test_run_id`, `scenario_id`, `attempt_id`.
- Thời điểm bắt đầu/kết thúc dự kiến và múi giờ chuẩn, thường dùng UTC.
- Tên kịch bản, giả thuyết, phạm vi service/tenant/region và môi trường.
- Phiên bản ứng dụng, build/image digest, revision cấu hình và topology.
- Workload: tốc độ đến, concurrency, dữ liệu và thời lượng.
- Fault: `fault_id`, thành phần mục tiêu, loại lỗi, cường độ, thời điểm bắt đầu và kết thúc.
- SLI/SLO, ngưỡng pass/fail và nguồn dữ liệu cần thu.

Manifest là mốc đối chiếu độc lập. Nếu metric dashboard ghi p99 tăng từ 10:05 đến 10:08, nhóm có thể dùng thời gian và `test_run_id` trong manifest để lọc log/trace cùng phiên, sau đó so sánh với thời điểm fault injector báo lỗi.

Không đưa secret, token, password, payload nhạy cảm hoặc thông tin cá nhân vào metadata. Các ID nên là giá trị ngẫu nhiên hoặc định danh test không chứa dữ liệu có thể nhận diện người dùng. Chỉ ghi thông tin cần thiết cho việc liên kết và điều tra.

## 4. Truyền context qua các service

Với luồng đồng bộ HTTP/gRPC, context cần được truyền từ client qua gateway và các service tiếp theo. Distributed tracing thường sử dụng W3C Trace Context, trong đó header `traceparent` mang trace ID, parent span ID và cờ trace. `tracestate` có thể mang thông tin vendor-specific theo chuẩn. Các hệ thống có thể dùng thêm header riêng cho `test_run_id`, `scenario_id` hoặc `request_id`.

Ví dụ luồng request:

```mermaid
sequenceDiagram
    participant T as Test Runner
    participant G as API Gateway
    participant C as Checkout
    participant I as Inventory
    participant D as Database
    T->>G: Request + test_run_id + trace context
    G->>C: Propagate trace context
    C->>I: Child span + trace context
    I->>D: Database span
    D-->>I: Result
    I-->>C: Result + span status
    C-->>G: Response
    G-->>T: Response + request_id
```

Mỗi service tạo span cho thao tác của mình, ghi parent/child relationship và giữ trace context xuyên suốt. Khi một service nhận request nhưng không tiếp tục truyền context, trace sẽ bị đứt thành nhiều phần; nhóm có thể thấy gateway và inventory riêng rẽ nhưng không biết chúng thuộc cùng một thao tác.

Context propagation cần được xác minh ở cả đường thành công và đường lỗi. Middleware có thể vô tình bỏ header khi retry, redirect, gọi qua proxy hoặc chuyển sang client library khác. Hãy kiểm tra trace ID không đổi trong cùng một trace, span ID thay đổi theo từng span và parent relationship phản ánh đúng lời gọi.

Không tin tưởng mù quáng các header định danh do request bên ngoài cung cấp. Gateway có thể tạo hoặc xác thực `request_id` theo chính sách của hệ thống để tránh giả mạo, va chạm hoặc chèn giá trị không phù hợp vào log. `test_run_id` chỉ nên được chấp nhận từ nguồn test runner hoặc một kênh nội bộ đã xác thực.

## 5. Liên kết luồng bất đồng bộ và message broker

Với message queue, context phải đi cùng message qua header hoặc metadata được hỗ trợ. Producer ghi trace context khi publish; consumer đọc context và tạo span xử lý message. Nhờ vậy, nhóm có thể nối thời điểm publish, thời gian nằm trong queue, thời điểm consumer bắt đầu xử lý và kết quả commit.

Trong luồng đơn giản, span consumer có thể tiếp tục trace context từ producer. Với xử lý kéo dài, fan-out hoặc fan-in nhiều message, quan hệ nhân quả có thể không còn là một cây parent-child đơn giản. Khi đó, tracing hỗ trợ span link để liên kết consumer span với một hoặc nhiều span nguồn.

Các trường nên được giữ trong message metadata gồm:

- Trace context theo chuẩn đang dùng, chẳng hạn `traceparent` và `tracestate`.
- `test_run_id`, `scenario_id`, `attempt_id` nếu consumer cần phân nhóm theo phiên thử.
- `event_id`, `correlation_id` hoặc khóa nghiệp vụ để đối soát.
- Timestamp tạo event và version/schema nếu cần phân tích thứ tự hoặc tương thích.

Không nhúng toàn bộ trace hoặc payload nhạy cảm vào message chỉ để phục vụ quan sát. Context cần nhỏ, có giới hạn và không làm thay đổi semantics nghiệp vụ. Nếu message được retry hoặc chuyển dead-letter, cần giữ định danh gốc và ghi thêm attempt/retry metadata để phân biệt lần xử lý.

## 6. Ghi log có cấu trúc và khóa liên kết

Log dạng văn bản tự do khiến việc tìm kiếm và ghép dữ liệu khó hơn. Nên dùng structured logging với các trường nhất quán. Một bản ghi có thể chứa:

```json
{
  "timestamp": "2026-12-10T03:15:24.125Z",
  "severity": "ERROR",
  "service.name": "checkout-service",
  "service.version": "2026.12.10.3",
  "deployment.environment.name": "reliability-test",
  "test_run_id": "run-7f3a",
  "scenario_id": "inventory-latency",
  "attempt_id": "attempt-02",
  "request_id": "req-91d2",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "fault_id": "fault-inventory-01",
  "event": "dependency_timeout",
  "dependency.name": "inventory-service",
  "duration_ms": 1800,
  "retry_attempt": 2
}
```

Đây là ví dụ cấu trúc minh họa; tên trường thực tế phụ thuộc logging schema và quy ước telemetry của tổ chức. Điều quan trọng là các service dùng cùng ý nghĩa và định dạng cho trường liên kết.

Các nguyên tắc thực hành:

- Ghi timestamp theo UTC và định dạng nhất quán; giữ độ chính xác đủ để dựng timeline.
- Ghi `trace_id` và `span_id` khi có trace context để từ log mở được trace tương ứng.
- Ghi `test_run_id` và `scenario_id` để tìm tất cả log thuộc phiên/kịch bản.
- Dùng `request_id`, `event_id`, `transaction_id` hoặc `entity_id` khi cần nối với kết quả nghiệp vụ.
- Ghi tên service, version, environment, region và instance để phân biệt nguồn phát sinh.
- Dùng severity và event name có cấu trúc; tránh nhét mọi thông tin vào một chuỗi message.
- Không ghi token, credential, nội dung cá nhân hoặc payload nhạy cảm; che hoặc loại bỏ trường không cần thiết.

Log nên ghi các sự kiện quan trọng của fault injection và recovery: fault bắt đầu, fault kết thúc, breaker đổi trạng thái, failover được kích hoạt, primary mới được xác nhận, queue drain hoàn tất và đối soát kết thúc. Những sự kiện này giúp gắn số liệu metric và trace vào timeline chung.

## 7. Thiết kế metric để lọc được phiên thử mà không tạo cardinality bùng nổ

Metric thường dùng labels/attributes để phân nhóm như service, endpoint, region, status class hoặc dependency. Tuy nhiên, mỗi tổ hợp nhãn tạo thêm time series. Đưa một ID duy nhất như `test_run_id`, `request_id` hoặc `trace_id` vào label của mọi metric có thể tạo cardinality rất lớn, làm tăng chi phí lưu trữ và truy vấn, thậm chí khiến hệ thống metrics quá tải.

Nên phân chia trách nhiệm:

- Dùng metric labels có số lượng giá trị hữu hạn và ổn định: `service`, `environment`, `region`, `endpoint`, `status_class`, `dependency` hoặc `scenario_type`.
- Theo dõi histogram cho latency, counter cho request/error/retry và gauge cho queue depth, pool utilization hoặc replication lag.
- Dùng dashboard annotation hoặc metadata của test run để đánh dấu thời điểm bắt đầu/kết thúc workload và fault.
- Nếu backend hỗ trợ **exemplars**, gắn một mẫu quan sát với trace ID để người xem metric có thể mở trace đại diện mà không biến trace ID thành label của mọi time series.
- Lưu `test_run_id` trong log/trace và manifest; chỉ đưa vào metric dimension nếu backend có cơ chế quản lý cardinality riêng và phạm vi sử dụng đã được kiểm soát.

Ví dụ, histogram `http_server_request_duration` có thể được phân nhóm theo service, route và status class. Khi p99 tăng, dashboard hiển thị exemplar có trace ID; người điều tra mở trace, rồi tìm log bằng `trace_id` và lọc toàn bộ log cùng `test_run_id`. Cách này liên kết ba nguồn mà không tạo một time series riêng cho từng request.

## 8. Chuẩn hóa resource metadata và tên thuộc tính

Các nguồn telemetry cần cùng cách gọi tên những thuộc tính chung. Có thể áp dụng OpenTelemetry semantic conventions hoặc một schema nội bộ tương thích để chuẩn hóa:

- `service.name`: tên service phát sinh telemetry.
- `service.version`: phiên bản đang chạy.
- `deployment.environment.name`: môi trường.
- `service.instance.id`: instance hoặc replica cụ thể.
- `cloud.region` hoặc thuộc tính vùng tương đương.
- `test_run_id`, `scenario_id`, `attempt_id`: metadata thử nghiệm.
- `trace_id`, `span_id`, `request_id`: khóa liên kết thao tác.

Không nhất thiết mọi backend dùng đúng cú pháp trường giống nhau, nhưng pipeline cần có mapping rõ ràng. Nếu log dùng `traceId`, trace backend dùng `trace_id`, còn dashboard tìm theo `TraceID`, người điều tra sẽ không thể nối dữ liệu tự động nếu thiếu bước chuẩn hóa.

Nên định nghĩa schema chung, kiểu dữ liệu và quy tắc đặt tên. ID phải có định dạng ổn định; timestamp phải cùng chuẩn; giá trị service/environment phải thống nhất giữa metric, log và trace. Khi đổi schema, cập nhật parser, dashboard, alert và tài liệu truy vấn đồng thời.

## 9. Đồng bộ thời gian và dựng timeline

Ngay cả khi các ID đã đúng, timestamp lệch giữa máy có thể làm timeline sai. Nếu đồng hồ một node chạy nhanh hơn vài giây, log có thể cho thấy consumer xử lý event trước khi producer gửi, hoặc failover xảy ra trước khi fault được tiêm.

Các biện pháp cần có:

- Đồng bộ đồng hồ máy bằng NTP hoặc cơ chế phù hợp với hạ tầng; kiểm tra drift trước và sau test.
- Ghi timestamp dạng UTC, có độ chính xác phù hợp và quy ước rõ thời điểm sự kiện được ghi.
- Phân biệt event time (thời điểm nghiệp vụ xảy ra), observed time (thời điểm collector nhận) và ingest time (thời điểm backend lưu) nếu pipeline có độ trễ.
- Dùng monotonic clock để đo duration trong cùng tiến trình; wall clock UTC để đối chiếu giữa các hệ thống.
- Ghi start/end event của fault injector và workload runner với cùng `test_run_id`.

Timeline chung có thể gồm:

1. `T0`: test runner bắt đầu workload và ghi manifest.
2. `T1`: fault injector bắt đầu gây latency hoặc lỗi dependency.
3. `T2`: metric ghi nhận p99/error rate thay đổi.
4. `T3`: trace cho thấy span dependency chậm hoặc timeout.
5. `T4`: log ghi circuit breaker mở hoặc failover bắt đầu.
6. `T5`: fault kết thúc; dependency trở lại khỏe.
7. `T6`: queue drain và SLI trở lại ngưỡng.
8. `T7`: đối soát dữ liệu hoàn tất, xác nhận invariant và RPO.

Không nên chỉ dựa vào thứ tự log đã ingest để suy ra quan hệ nhân quả. Dùng trace parent/link, event ID, timestamp nguồn và dữ liệu đối chiếu để xác định trình tự thực tế.

## 10. Sampling và bảo toàn bằng chứng

Tracing và logging có thể áp dụng sampling để kiểm soát chi phí. Tuy nhiên, sampling quá thấp có thể loại bỏ chính các request chậm hoặc lỗi cần điều tra. Trong reliability test, cần chọn chính sách phù hợp với mục tiêu:

- Giữ trace cho request lỗi, timeout hoặc vượt ngưỡng latency nếu hệ thống hỗ trợ tail-based sampling.
- Giữ một tỷ lệ trace bình thường để có baseline so sánh.
- Không lấy mẫu metric histogram theo cách làm mất phân phối cần tính p95/p99.
- Nếu log bị sampling hoặc rate limit, ghi rõ chính sách và bộ đếm số log bị loại.
- Đảm bảo sampling decision nhất quán qua các service trong cùng trace; nếu mỗi service tự quyết định độc lập, trace có thể bị thiếu span.
- Với phiên thử quan trọng, cân nhắc tăng sampling có thời hạn và giới hạn phạm vi để không làm telemetry backend quá tải.

Lưu trữ bằng chứng cần gắn với `test_run_id`, khoảng thời gian, scenario và phiên bản. Giữ dữ liệu đủ lâu để phục vụ phân tích, nhưng tuân thủ chính sách retention và quyền truy cập. Không tăng sampling hoặc log toàn bộ payload mà không đánh giá chi phí và dữ liệu nhạy cảm.

## 11. Quy trình liên kết telemetry trong một phiên reliability test

Có thể triển khai theo trình tự sau:

1. **Tạo run metadata:** sinh `test_run_id`, `scenario_id`, `attempt_id`; lưu version, config revision, topology, workload và mục tiêu SLI/SLO.
2. **Kiểm tra pipeline:** xác minh metrics, logs, traces, collector và đồng bộ thời gian hoạt động trước khi thử.
3. **Phát context:** test runner gửi run/scenario ID và trace context; gateway xác thực hoặc chuẩn hóa request ID.
4. **Propagate qua service:** middleware và client library chuyển trace context; log ghi cùng khóa liên kết.
5. **Propagate qua queue:** producer đưa context vào message metadata; consumer tạo span xử lý và giữ correlation/event ID.
6. **Đánh dấu fault:** injector phát sự kiện start/end có `fault_id`, `test_run_id`, mục tiêu, cường độ và thời lượng.
7. **Thu metric:** theo dõi SLI/SLO, latency, error, saturation, queue, dependency và trạng thái phục hồi; dùng exemplar hoặc dashboard annotation để nối đến trace.
8. **Dựng timeline:** lọc log/trace theo run ID và khoảng thời gian; đối chiếu fault event với thay đổi metric.
9. **Xác minh nghiệp vụ:** dùng transaction/entity ID để đối soát dữ liệu, xác nhận không mất/trùng và đo RTO/RPO.
10. **Lưu báo cáo:** gắn kết luận PASS/FAIL/INCONCLUSIVE với metric, log, trace, manifest và dữ liệu đối soát có thể truy xuất.

## 12. Ví dụ thực hành: dependency chậm trong checkout

Giả sử test runner tạo phiên `run-7f3a` cho kịch bản `inventory-latency`, chạy checkout với tải cố định. Sau khi baseline được ghi, fault injector tạo độ trễ ở inventory service trong một cửa sổ xác định.

**Metric** cho thấy p99 của checkout tăng và timeout rate của dependency tăng sau thời điểm fault bắt đầu. Dashboard có annotation chứa `test_run_id` và `fault_id` để khoanh đúng cửa sổ.

**Trace** của một request chậm cho thấy gateway và checkout xử lý nhanh, nhưng span gọi inventory chiếm phần lớn thời gian và kết thúc bằng deadline exceeded. Trace có `test_run_id`/`scenario_id` để lọc các trace cùng phiên; `trace_id` giúp tìm log tương ứng.

**Log** của checkout ghi request ID, trace ID, span ID, dependency, retry attempt và trạng thái circuit breaker. Log của inventory ghi fault window và latency thực tế. Log của fault injector cho biết `fault_id` được kích hoạt đúng mục tiêu và kết thúc khi nào.

Sau khi fault kết thúc, metric cho thấy p99 giảm, queue trở về mức bình thường. Trace của request mới xác nhận dependency đã phản hồi trong ngưỡng. Cuối cùng, nhóm dùng order ID và idempotency key để đối soát reservation/payment/order, rồi ghi thời điểm SLI phục hồi và xác minh dữ liệu.

Nếu chỉ nhìn metric, nhóm biết có suy giảm nhưng khó tìm span gây chậm. Nếu chỉ đọc log, nhóm có thể thấy một số timeout nhưng không biết mức độ toàn hệ thống. Nếu chỉ xem trace, nhóm biết một số request chậm nhưng không biết chúng đại diện cho bao nhiêu phần trăm lưu lượng. Liên kết cả ba nguồn cho phép giải thích đầy đủ sự kiện và tác động.

## 13. Mẫu metadata và quy ước telemetry

Mẫu dưới đây minh họa metadata tối thiểu cho một phiên thử nghiệm. Tên trường có thể điều chỉnh theo schema nội bộ, nhưng cần giữ ý nghĩa thống nhất.

```yaml
test_run:
  test_run_id: run-7f3a
  scenario_id: inventory-latency
  attempt_id: attempt-02
  started_at: "2026-12-10T03:15:00Z"
  environment: reliability-test
  application_version: "2026.12.10.3"
  config_revision: config-4d21
  topology_revision: topology-09
  workload:
    arrival_rate: approved-rate
    duration: approved-duration
  fault:
    fault_id: fault-inventory-01
    target: inventory-service
    type: injected-latency
    started_at: "2026-12-10T03:16:00Z"
    ended_at: "2026-12-10T03:21:00Z"
  telemetry:
    metrics_dashboard: dashboard-reference
    log_query_context: test_run_id
    trace_context: w3c-trace-context
    exemplar_linking: enabled-if-supported
  acceptance:
    success_rate: approved-slo
    p99_latency: approved-threshold
    data_invariants: required
    recovery_target: approved-rto
```

Ví dụ log có thể được tìm theo `test_run_id=run-7f3a`; sau đó dùng `trace_id` để mở trace cụ thể. Trên dashboard, tìm khoảng thời gian của `run-7f3a` và `fault-inventory-01`, rồi chọn exemplar nếu có để đi đến trace đại diện. Truy vấn cần dùng đúng cú pháp của backend đang triển khai.

## 14. Các lỗi thường gặp khi liên kết metric, log và trace

- **Dùng `test_run_id` làm trace ID.** Một phiên thử có nhiều request; mỗi trace cần ranh giới riêng, còn run ID dùng để nhóm chúng.
- **Đưa `trace_id` hoặc request ID vào mọi metric label.** Cardinality tăng rất nhanh; dùng exemplar hoặc liên kết qua log/trace.
- **Không truyền context qua một service hoặc message queue.** Trace bị đứt và không thể dựng đường đi đầu-cuối.
- **Mỗi service đặt tên trường khác nhau.** `traceId`, `trace_id` và `TraceID` không tự động liên kết nếu pipeline không chuẩn hóa.
- **Không ghi metadata phiên thử vào log/trace.** Khó phân biệt dữ liệu test với traffic nền hoặc các lần chạy khác.
- **Đồng hồ các node lệch nhau.** Timeline có thể đảo thứ tự hoặc tính sai detection/recovery time.
- **Sampling loại bỏ request lỗi.** Trace thiếu span đúng lúc cần điều tra; metric cũng có thể mất phân phối nếu lấy mẫu sai.
- **Không ghi sự kiện fault injector.** Không biết fault bắt đầu/kết thúc khi nào để đối chiếu với SLI.
- **Chỉ lưu dashboard ảnh chụp.** Không có truy vấn, run metadata hoặc dữ liệu gốc để tái kiểm chứng.
- **Ghi dữ liệu nhạy cảm vào telemetry.** Có thể làm lộ token, thông tin cá nhân hoặc payload; chỉ lưu ID an toàn và trường tối thiểu.

Một phiên reliability test có thể được điều tra nhanh khi mọi tín hiệu cùng chia sẻ metadata và có quy tắc liên kết rõ ràng. `test_run_id` gom toàn bộ phiên; `scenario_id` và `attempt_id` phân biệt kịch bản/lần chạy; `trace_id` và `span_id` lần theo request; `request_id`, `fault_id` và khóa nghiệp vụ nối với sự kiện và dữ liệu. Khi metric, log và trace được chuẩn hóa, đồng bộ thời gian và lưu cùng manifest, nhóm có thể đi từ dấu hiệu suy giảm đến nguyên nhân, tác động và bằng chứng phục hồi mà không nhầm lẫn giữa các lần thử.
