# Quan sát tỷ lệ lỗi và thời gian xử lý theo phiên bản hoặc nhóm gọi

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, serverless cho phép phát hành phiên bản hàm mới mà không phải tự quản lý máy chủ. Tuy nhiên, việc một function version được publish hoặc alias được cập nhật chưa chứng minh bản phát hành an toàn. Nhóm vận hành cần biết phiên bản nào thực sự xử lý invocation, nhóm caller nào bị ảnh hưởng, tỷ lệ lỗi thay đổi ra sao và thời gian xử lý có tăng ở phần đuôi phân phối hay không.

Quan sát ở mức tổng hợp toàn function có thể che khuất lỗi chỉ xuất hiện trên version mới hoặc một nhóm caller cụ thể. Ví dụ, candidate chỉ nhận 5% invocation nhưng gây timeout cho một nhóm đối tác có payload lớn; error rate toàn hệ thống vẫn có thể thấp. Ngược lại, traffic của một caller group tăng đột biến có thể làm latency trung bình tăng dù từng phiên bản không thay đổi.

Bài học này hướng dẫn xây dựng telemetry để phân tích **theo phiên bản thực thi (executed version)** và **theo nhóm gọi (caller group)**. Người học sẽ phân biệt lỗi ứng dụng với lỗi nền tảng, đo error rate và latency đúng mẫu số, nhận diện cold start/throttling/retry, kiểm soát label cardinality, so sánh stable và candidate trong cùng điều kiện, rồi dùng kết quả để quyết định tiếp tục, giữ, dừng hoặc rollback một đợt serverless rollout.

## 1. Mục tiêu quan sát và các chiều phân tích

Một dashboard serverless phục vụ release cần trả lời:

1. Version nào thực sự xử lý request hoặc event?
2. Tỷ lệ lỗi của từng version là bao nhiêu, dựa trên bao nhiêu request/invocation?
3. Lỗi tập trung ở caller group, route, region hay trigger type nào?
4. Thời gian xử lý p50/p95/p99 thay đổi thế nào giữa stable và candidate?
5. Phần latency tăng đến từ cold start, handler, queue wait, downstream hay gateway?
6. Có throttling, concurrency saturation, retry hoặc event backlog không?
7. Dữ liệu có đủ mới, đủ nhãn và đủ mẫu để đưa ra quyết định không?

Các chiều cơ bản nên có:

| Dimension | Ý nghĩa | Ví dụ |
|---|---|---|
| `function` | Tên function/service | `checkout-authorizer` |
| `executed_version` | Version thực tế xử lý invocation | `41`, `42` |
| `alias` / `release_channel` | Alias hoặc kênh phát hành được gọi | `prod`, `candidate` |
| `caller_group` | Nhóm caller đã chuẩn hóa | `web`, `mobile`, `partner`, `internal` |
| `trigger_type` | Nguồn kích hoạt | `http`, `queue`, `schedule`, `stream` |
| `route` / `operation` | Nhóm thao tác nghiệp vụ | `/checkout`, `authorize_payment` |
| `region` | Vùng triển khai | `region-a`, `region-b` |
| `environment` | Môi trường | `production`, `staging` |

Không phải metric nào cũng cần mọi dimension. Chỉ thêm chiều khi nó giúp trả lời câu hỏi vận hành; tránh đưa định danh từng user, request hoặc payload vào metric label.

## 2. Phân biệt function, version, alias và caller group

### 2.1. Function và published version

Function là đơn vị thực thi logic. Một published version thường đại diện cho snapshot bất biến của code và một số cấu hình tại thời điểm publish. Khi phát hành, nhóm có thể giữ version cũ làm stable và tạo version mới làm candidate.

Version được publish không đồng nghĩa nó đang nhận traffic. Có thể có nhiều version tồn tại nhưng chỉ một version được gọi trực tiếp hoặc được alias trỏ tới.

### 2.2. Alias và weighted routing

Alias là tên ổn định mà client gọi, ví dụ `prod`. Alias có thể trỏ đến một version hoặc phân phối một tỷ lệ invocation đến version bổ sung nếu nền tảng hỗ trợ weighted routing.

Ví dụ:

- Alias `prod` trỏ chính đến version `41`.
- Candidate version `42` nhận 5% invocation qua weighted routing.
- Khi guardrail đạt, tăng tỷ lệ candidate theo checkpoint.

Không nên suy ra version xử lý request chỉ từ alias hiện tại. Alias có thể đổi sau khi request đã được định tuyến; một số nền tảng ghi nhận version thực thi trong invocation context hoặc metric dimension. Hãy lưu **executed version** tại thời điểm thực thi.

### 2.3. Caller group

Caller group là nhóm caller được xác định bằng thuộc tính tin cậy và có số lượng nhóm hữu hạn, ví dụ:

- `web`, `ios`, `android`.
- `partner`, `internal-service`, `batch-worker`.
- `free-tier`, `business-tier`, `enterprise-tier` nếu phân loại này phù hợp policy.
- Nhóm API operation hoặc loại integration đã đăng ký.

Caller group không nên được lấy trực tiếp từ một header tùy ý do client tự gửi mà không xác thực. Hãy ánh xạ từ API key/client registration, authorizer, service identity hoặc metadata đã được gateway kiểm chứng. Với event bất đồng bộ, có thể dùng `producer_group` hoặc `source_service` đã chuẩn hóa.

Không dùng `user_id`, email, số điện thoại, session ID, access token hoặc customer ID làm metric label. Nếu cần điều tra một request cụ thể, dùng log/trace có kiểm soát quyền truy cập và retention phù hợp.

## 3. Phân biệt các loại lỗi trong serverless

Không phải mọi lỗi invocation đều có cùng nguyên nhân hoặc cách xử lý:

| Loại lỗi | Ví dụ | Ý nghĩa vận hành |
|---|---|---|
| Handler/application error | Exception không được xử lý, validation lỗi, dependency trả lỗi | Code hoặc nghiệp vụ không hoàn thành invocation như mong đợi |
| Timeout | Handler vượt execution timeout hoặc downstream call không trả kịp | Có thể do code, dependency, payload, cold start hoặc timeout cấu hình |
| Initialization error | Module import, extension hoặc init hook thất bại | Function không hoàn tất khởi tạo môi trường thực thi |
| Platform/runtime error | Runtime crash, execution environment error | Có thể liên quan runtime, package, extension hoặc nền tảng |
| Throttle | Không được cấp execution capacity do concurrency/quota | Invocation bị từ chối hoặc phải retry tùy trigger |
| Resource exhaustion | Memory limit, out-of-memory, file descriptor hoặc ephemeral storage | Cấu hình tài nguyên hoặc workload không phù hợp |
| Dependency error | Database, API, DNS, secret manager hoặc broker lỗi | Function có thể khỏe nhưng không hoàn thành công việc nghiệp vụ |
| Retry/duplicate effect | Event được gọi lại sau lỗi hoặc timeout | Một event có thể tạo nhiều invocation; cần idempotency |
| Mapping/batch failure | Một record làm batch/stream processing thất bại | Có thể gây retry hoặc chặn tiến độ shard/partition |

Nên giữ cả `error_class` và `error_code` đã chuẩn hóa. Không dùng toàn bộ exception message làm label vì nội dung tự do có thể chứa dữ liệu nhạy cảm và tạo cardinality lớn.

### 3.1. Lỗi handler và lỗi nền tảng

Đối với synchronous invocation, cần phân biệt request bị từ chối trước khi handler chạy với lỗi do handler trả về. Với asynchronous invocation, event có thể được nhận vào hàng đợi thành công nhưng xử lý thất bại sau đó; request producer ban đầu không nhất thiết nhận được lỗi xử lý.

Một số nền tảng báo `Errors` theo invocation thất bại, nhưng định nghĩa metric và cách tính retry khác nhau theo trigger. Hãy đối chiếu metric provider với application outcome. Không coi `Throttles = 0` là bằng chứng handler không có lỗi, và không coi handler success là bằng chứng event đã được xử lý đúng nghiệp vụ.

### 3.2. Throttle khác với application error

Throttling thường xảy ra trước hoặc ngoài phần handler code. Nếu chỉ tính exception trong ứng dụng, dashboard có thể bỏ sót invocation không được chạy. Theo dõi riêng:

- Số lần throttle và tỷ lệ throttle trên request/invocation attempts.
- Concurrent executions và reserved/provisioned concurrency usage.
- Queue age, event age hoặc retry count nếu trigger bất đồng bộ.
- Thời gian chờ/retry và tỷ lệ request cuối cùng thất bại ở phía caller.

## 4. Định nghĩa error rate và chọn đúng mẫu số

Error rate chỉ có ý nghĩa khi numerator và denominator được định nghĩa nhất quán.

### 4.1. Invocation error rate

\[
InvocationErrorRate=\frac{FailedInvocations}{TotalInvocations}\times100\%
\]

Trong đó `FailedInvocations` là số invocation thất bại theo semantics của nền tảng và `TotalInvocations` là tổng invocation được tính trong cùng cửa sổ, cùng function/version/trigger scope.

Luôn hiển thị cả số lỗi và tổng invocation. Ví dụ `2/40 = 5%` khác về độ tin cậy với `200/4.000 = 5%` dù tỷ lệ giống nhau.

### 4.2. Caller request failure rate

Đối với HTTP/API, tỷ lệ lỗi ở phía caller có thể được tính theo request mà client nhìn thấy:

\[
RequestFailureRate=\frac{FailedClientRequests}{EligibleClientRequests}\times100\%
\]

Metric này có thể khác invocation error rate do gateway retry, function retry, cache hit, request bị từ chối trước khi function chạy hoặc một request tạo nhiều invocation.

### 4.3. Event processing failure rate

Với queue/stream/schedule, cần phân biệt invocation attempts với event cuối cùng không xử lý được:

\[
EventFailureRate=\frac{UniqueEventsNotCompleted}{UniqueEventsAccepted}\times100\%
\]

Nếu một event được retry 3 lần rồi thành công, invocation attempt có thể ghi nhận 2 lần thất bại nhưng event cuối cùng không phải failed event. Nếu event bị gửi trùng, cần event ID và idempotency để không đếm một nghiệp vụ nhiều lần.

### 4.4. Tách lỗi theo loại

Không nên gộp tất cả vào một error rate duy nhất. Dashboard nên có `application_error_rate`, `timeout_rate`, `throttle_rate`, `init_error_rate`, `platform_error_rate`, `dependency_error_rate` và `event_final_failure_rate` cho trigger bất đồng bộ.

Các nhóm có thể chồng lấp nếu cùng một invocation vừa timeout vừa ghi nhận lỗi dependency. Taxonomy cần quy định rõ một lỗi được gán nhóm chính nào và các nguyên nhân phụ được lưu ở đâu.

## 5. Đo thời gian xử lý đúng nghĩa

Serverless có nhiều mốc latency khác nhau. Chỉ nhìn duration của handler có thể bỏ sót cold start, queue wait hoặc gateway overhead.

| Thời gian | Đo phần nào | Khi hữu ích |
|---|---|---|
| Client end-to-end latency | Từ lúc caller gửi request đến lúc nhận kết quả | Đo trải nghiệm người gọi |
| Gateway/integration latency | Thời gian gateway xử lý và chờ function/backend | Phân biệt gateway với function |
| Invocation duration | Thời gian function xử lý một invocation theo định nghĩa provider | So sánh hiệu năng code |
| Initialization/cold-start duration | Thời gian khởi tạo execution environment/runtime/package | Phân tích cold start |
| Queue/event age | Thời gian event nằm chờ trước khi được xử lý | Phân tích backlog async/stream |
| Downstream latency | Thời gian database/API/broker được gọi | Xác định dependency bottleneck |

Một số nền tảng báo `Duration` riêng với initialization; một số công cụ APM đo cả init hoặc end-to-end. Hãy ghi rõ metric definition và kiểm tra semantics của provider trước khi so sánh.

### 5.1. Percentile quan trọng hơn chỉ số trung bình

Latency thường có phân phối lệch phải: phần lớn request nhanh nhưng một số request rất chậm. Trung bình có thể che giấu phần đuôi.

- p50: trải nghiệm điển hình của request ở giữa phân phối.
- p95: 5% request chậm hơn ngưỡng này.
- p99: 1% request chậm hơn ngưỡng này.
- max: nhạy với một ngoại lệ đơn lẻ; hữu ích điều tra nhưng không đại diện cho xu hướng.

Khi so sánh stable và candidate, hiển thị p50/p95/p99 cùng sample count và histogram. Không lấy trung bình p99 của từng instance để tạo p99 toàn function; nếu dùng histogram có thể merge bucket rồi tính percentile trên phân phối tổng hợp.

### 5.2. Tách cold start khỏi warm invocation

Cold start có thể bao gồm cấp execution environment, runtime initialization, tải package/extension và init code. Candidate có thể có handler duration tốt hơn nhưng cold start p95 xấu hơn, làm client latency tăng.

Theo dõi riêng cold-start count/rate, initialization duration, warm invocation duration, client end-to-end latency, provisioned concurrency utilization/spillover và runtime restore duration nếu nền tảng hỗ trợ.

Không suy ra cold start chỉ từ duration cao; downstream chậm hoặc throttling cũng có thể làm request lâu. Kết hợp init log/trace, concurrency và downstream spans để xác định nguyên nhân.

## 6. Gắn đúng executed version và caller group

Một request gọi alias `prod` có thể được định tuyến đến stable hoặc candidate. Nếu log chỉ ghi alias, nhóm không biết version nào thực thi.

Nên ghi alias/channel được caller gọi, version thực tế xử lý invocation, release/build ID, region/environment, trigger type và caller group đã xác thực. Request ID/trace ID chỉ dùng trong log/trace, không dùng làm metric label.

Trong AWS Lambda, có thể dùng version context hoặc metric dimension `ExecutedVersion` để phân tích version thực thi; nền tảng khác có trường tương đương hoặc cần instrumentation. Luôn xác minh dimension này có mặt trên metric đang sử dụng.

Caller group nên được thiết lập tại gateway/authorizer hoặc service identity layer. Ví dụ API key đã đăng ký thuộc nhóm `partner`, OIDC client đã xác thực thuộc nhóm `mobile`, workload identity thuộc nhóm `internal-service`. Không tin trực tiếp header do client tự đặt nếu chưa xác thực.

### 6.1. Kiểm soát cardinality và privacy

Metric label nên là tập giá trị hữu hạn. Dùng `caller_group=partner` thay vì `caller_id=partner-19384` nếu có hàng chục nghìn caller. Tránh user ID, email, tenant ID riêng lẻ, request ID, trace ID, session ID, URL đầy đủ, exception message, payload tự do, token và secret.

Thông tin chi tiết có thể nằm trong log/trace có access control, redaction và retention phù hợp. Dùng exemplars hoặc trace link để chuyển từ metric tổng hợp đến mẫu điều tra nếu hệ thống hỗ trợ.

## 7. So sánh theo version và caller group

Một bảng phân tích cơ bản nên có hai chiều chính:

| Version | Caller group | Invocations | Errors | Error rate | p95 duration | Cold-start rate |
|---|---|---:|---:|---:|---:|---:|
| 41 (stable) | web | 12.000 | 24 | 0,20% | 180 ms | 1,2% |
| 42 (candidate) | web | 650 | 4 | 0,62% | 205 ms | 4,5% |
| 41 (stable) | partner | 2.000 | 10 | 0,50% | 420 ms | 1,0% |
| 42 (candidate) | partner | 110 | 8 | 7,27% | 1.100 ms | 5,0% |

Candidate có dấu hiệu xấu rõ ở nhóm partner: error rate và p95 đều tăng. Nếu chỉ xem tổng function, nhóm web có traffic lớn có thể che khuất tác động ở partner.

Để so sánh công bằng, giữ cùng caller group, route/operation, region, trigger type và khoảng thời gian. Kiểm tra payload size/workload class nếu chúng ảnh hưởng đáng kể; hiển thị cả kết quả tổng hợp và kết quả phân tầng.

### 7.1. Tránh Simpson's paradox

Nếu stable nhận phần lớn request từ nhóm web nhanh còn candidate nhận nhiều request từ partner chậm, kết quả tổng hợp có thể làm candidate trông chậm hơn ngay cả khi candidate nhanh hơn trong từng nhóm. Điều ngược lại cũng có thể xảy ra.

Luôn xem tổng hợp toàn function, theo caller group, theo route/operation và region khi cần, cùng tỷ trọng traffic của từng nhóm ở mỗi version. Nếu kết luận tổng hợp và phân tầng trái ngược nhau, xác định nhóm nào thay đổi traffic mix trước khi promote.

## 8. Metric, log và trace cần thu thập

### 8.1. Metric tối thiểu

| Metric minh họa | Labels gợi ý | Mục đích |
|---|---|---|
| `serverless_invocations_total` | function, executed_version, caller_group, trigger_type, region | Denominator invocation |
| `serverless_errors_total` | function, executed_version, error_class, caller_group, region | Đếm invocation thất bại |
| `serverless_duration_seconds_bucket` | function, executed_version, caller_group, route, le | Histogram duration |
| `serverless_throttles_total` | function, region, alias nếu có | Phát hiện throttling |
| `serverless_cold_starts_total` | function, executed_version, runtime, region | Đếm cold start |
| `serverless_init_duration_seconds` | function, executed_version, runtime | Phân tích startup |
| `serverless_concurrent_executions` | function, region, version nếu provider hỗ trợ | Theo dõi concurrency |
| `serverless_event_age_seconds` | function, trigger_type, source_group, region | Độ trễ async/stream |
| `serverless_retries_total` | function, executed_version, trigger_type, error_class | Theo dõi retry |
| `serverless_events_dropped_total` | function, trigger_type, region | Phát hiện event bị bỏ |

Đây là tên metric minh họa theo mô hình Prometheus, không phải tên bắt buộc của mọi cloud provider. Khi dùng metric gốc, lưu mapping giữa metric gốc và định nghĩa nội bộ.

### 8.2. Log có cấu trúc

```json
{
  "timestamp": "2026-11-30T10:15:22.481Z",
  "function": "checkout-authorizer",
  "executed_version": "42",
  "alias": "prod",
  "release_id": "rel-checkout-20261130-0042",
  "caller_group": "partner",
  "trigger_type": "http",
  "route": "/checkout/authorize",
  "region": "region-a",
  "outcome": "error",
  "error_class": "dependency_timeout",
  "duration_ms": 1100,
  "cold_start": false,
  "trace_id": "trace-id-from-tracing-system"
}
```

Không log access token, API key, payload nhạy cảm hoặc dữ liệu cá nhân không cần thiết. Trace ID dùng để tra cứu trace, không dùng làm metric label.

### 8.3. Trace và downstream

Trace giúp phân rã end-to-end latency thành API gateway, queue wait/event source polling, function invocation/init, database/cache/broker/external API và retry/compensation. Với async trigger, truyền trace context trong message metadata theo convention của hệ thống.

Sampling trace có thể bỏ sót request thành công hoặc lỗi hiếm. Dùng metric đầy đủ làm cơ sở tỷ lệ; dùng trace sampling có ưu tiên lỗi/latency cao để điều tra. Không tính error rate bằng số trace được sample.

## 9. Truy vấn phân tích mẫu

Ví dụ PromQL dưới đây dùng tên metric minh họa. Thay bằng metric thực tế và kiểm tra semantics của exporter trước khi dùng production.

### 9.1. Invocation error rate theo version và caller group

```promql
sum by (executed_version, caller_group) (rate(serverless_errors_total[5m]))
/
sum by (executed_version, caller_group) (rate(serverless_invocations_total[5m]))
```

Nếu một nhóm không có invocation trong cửa sổ, mẫu số bằng 0 hoặc không có series; dashboard cần hiển thị `no data` thay vì gán error rate bằng 0%.

### 9.2. p95 duration theo version và caller group

```promql
histogram_quantile(
  0.95,
  sum by (le, executed_version, caller_group) (
    rate(serverless_duration_seconds_bucket[5m])
  )
)
```

Tính p99 tương tự bằng cách thay `0.95` thành `0.99`. Chỉ diễn giải percentile khi số quan sát đủ và histogram bucket có độ phân giải phù hợp.

### 9.3. Throttle rate

```promql
sum by (function, region) (rate(serverless_throttles_total[5m]))
```

Để có throttle rate theo request attempts, cần denominator phù hợp từ gateway hoặc trigger. Không chia throttle count cho invocation count nếu hai metric đếm hai loại sự kiện khác nhau mà chưa xác định semantics.

### 9.4. So sánh candidate với stable

Tạo dashboard có cùng time window và cùng caller group cho hai version. Có thể hiển thị delta:

\[
ErrorRateDelta=ErrorRate_{candidate}-ErrorRate_{stable}
\]

\[
LatencyRegression=\frac{p95_{candidate}-p95_{stable}}{p95_{stable}}\times100\%
\]

Nếu baseline p95 gần 0 hoặc sample rất nhỏ, phần trăm regression có thể không ổn định; hãy hiển thị cả chênh lệch tuyệt đối và giá trị gốc.

## 10. Serverless-specific: concurrency, cold start và retry

### 10.1. Concurrency và throttling

Serverless platform có thể giới hạn concurrency theo function, account, region hoặc provisioned/reserved allocation. Candidate mới có thể tăng memory/CPU demand, thời gian xử lý hoặc concurrency đồng thời.

Theo dõi concurrent executions và mức sử dụng quota, throttles theo function/region, duration cùng concurrency, provisioned concurrency utilization/spillover nếu dùng, và downstream connection count/rate limit.

Tăng concurrency có thể giảm queue wait nhưng cũng làm database hoặc downstream quá tải. Hãy đặt guardrail cho cả function và dependency.

### 10.2. Cold start và provisioned concurrency

Cold start có thể khác theo runtime, package size, dependency initialization, memory, extension và region. Candidate có thể thêm thư viện hoặc init code làm cold start tăng dù warm duration không đổi.

Nếu dùng provisioned concurrency, theo dõi số execution environment đã provision, mức utilization, spillover và cold-start rate còn lại. Provisioned concurrency làm thay đổi capacity/cost; không nên coi nó là giải pháp thay thế tối ưu code hoặc dependency startup.

### 10.3. Retry và at-least-once delivery

Với asynchronous invocation hoặc event source mapping, lỗi có thể dẫn đến retry. Một event có thể tạo nhiều invocation attempt; nếu handler đã thực hiện side effect trước khi timeout, retry có thể tạo duplicate.

Thiết kế handler idempotent bằng event ID/operation key, lưu trạng thái xử lý và kiểm tra side effect. Với batch/stream, cân nhắc partial batch response, bisect batch, retry policy, visibility timeout, checkpoint và dead-letter/on-failure destination theo nền tảng.

Quan sát riêng invocation attempts, unique events accepted, unique events completed, retry attempts/age, events gửi DLQ và event age/iterator age. Không dùng invocation count làm số lượng nghiệp vụ hoàn tất nếu trigger có retry hoặc batch.

## 11. Thiết kế canary theo version và caller group

Một canary serverless có thể dùng weighted alias, routing rule ở API gateway, stage/route version hoặc cơ chế traffic split của nền tảng. Mục tiêu là giới hạn exposure của candidate và quan sát chất lượng trước khi mở rộng.

Quy trình:

1. Publish version bất biến và lưu artifact/build metadata.
2. Xác nhận metric/log/trace ghi được executed version và caller group.
3. Chụp baseline stable theo route, region, trigger và caller group.
4. Cấu hình candidate nhận tỷ lệ nhỏ; ghi desired weight và observed invocation share.
5. Chờ đủ cửa sổ dữ liệu, freshness và sample size.
6. So sánh error rate, p95/p99, cold start, throttle, event age và business outcome theo từng nhóm.
7. Promote, Hold hoặc Abort theo guardrail đã định.
8. Sau mỗi lần tăng weight, chạy analysis mới; không tái sử dụng kết quả cũ cho traffic mix khác.

Ví dụ cấu hình alias minh họa theo mô hình AWS Lambda:

```json
{
  "FunctionVersion": "41",
  "RoutingConfig": {
    "AdditionalVersionWeights": {
      "42": 0.05
    }
  }
}
```

Ở ví dụ này version 41 là primary và version 42 nhận weight bổ sung 5%. Đây là cấu hình routing mong muốn; phải đo invocation thực tế theo executed version để biết exposure quan sát được. Các nền tảng khác có mô hình alias/traffic split khác nhau.

### 11.1. Weighted alias không phải exposure chính xác

Alias đặt candidate 5% không đảm bảo mỗi caller group đều có đúng 5% invocation đến candidate. Với traffic nhỏ, sai khác ngẫu nhiên có thể lớn; retry, sticky routing hoặc rule theo client cũng có thể làm tỷ lệ thực tế khác cấu hình.

Ghi nhận desired candidate weight, observed invocation count/share theo executed version và observed share theo caller group/region/route. Nếu nhóm partner chỉ có 20 invocation trong cửa sổ, weighted routing có thể không tạo đủ mẫu candidate để đánh giá. Không kết luận candidate an toàn cho partner chỉ vì nhóm web đã có hàng nghìn mẫu.

### 11.2. Phân phối candidate theo cohort

Nếu muốn thử nghiệm theo nhóm caller cố định, cần cơ chế routing deterministic và có thể truy vết, chẳng hạn phân nhóm theo client registration hoặc cohort key đã chuẩn hóa. Giữ assignment ổn định trong thời gian thử nghiệm để tránh một caller chuyển qua lại giữa stable/candidate gây nhiễu.

Không dùng thông tin định danh cá nhân trực tiếp làm metric label. Có thể dùng cohort code có cardinality thấp hoặc assignment ID trong log/experiment store với quyền truy cập phù hợp.

## 12. Cỡ mẫu và độ tin cậy của kết luận

Tỷ lệ lỗi có thể dao động mạnh khi mẫu số nhỏ. Một lỗi trong 20 invocation là 5%; một lỗi trong 2.000 invocation là 0,05%. Dashboard phải hiển thị numerator và denominator cùng tỷ lệ.

Với tỷ lệ nhị phân, nên hiển thị khoảng tin cậy phù hợp, ví dụ Wilson interval, đặc biệt khi số lỗi ít hoặc tỷ lệ gần 0. Không kết luận “0 lỗi nghĩa là không có rủi ro”; nếu không quan sát thấy lỗi trong `n` mẫu, giới hạn trên 95% theo quy tắc gần đúng rule of three là:

\[
p_{upper}\approx\frac{3}{n}
\]

Với latency p95/p99, cần đủ quan sát ở phần đuôi. Ước lượng số mẫu ở tail:

\[
TailSamples\approx n\times(1-q)
\]

Trong đó `q` là percentile dưới dạng tỷ lệ, ví dụ p99 thì `q=0.99`. Với 100 invocation, p99 gần như phụ thuộc vào một quan sát nên rất không ổn định.

Không nên tăng candidate weight chỉ để đạt sample size nếu đã có dấu hiệu lỗi nghiêm trọng. Giữ traffic ở mức hiện tại hoặc abort theo hard guardrail; bảo vệ người dùng quan trọng hơn hoàn thành phép đo.

## 13. Quality gate và quyết định rollout

Trước khi promote serverless candidate, kiểm tra bốn lớp:

| Gate | Ví dụ điều kiện | Nếu không đạt |
|---|---|---|
| Error | Error rate, timeout, throttle và dependency failure trong ngưỡng | Hold hoặc Abort tùy hard/soft threshold |
| Latency | p95/p99 và end-to-end latency không regression quá mức cho phép | Hold, phân tích cold start/downstream hoặc Abort |
| Data quality | Version/caller labels đầy đủ, freshness đạt, sample đủ | Insufficient Data; không coi là Pass |
| Business | Giao dịch hoàn tất, duplicate, reconciliation hoặc conversion đạt | Dừng promote; xử lý nghiệp vụ và dữ liệu |

Ví dụ trạng thái:

- **PROMOTE:** guardrail đạt, data quality đạt và sample đủ trong các caller group quan trọng.
- **HOLD:** dữ liệu còn đến chậm, sample chưa đủ hoặc một nhóm cần quan sát thêm; giữ exposure.
- **PAUSE:** metric pipeline hoặc attribution bị lỗi, không thể so sánh tin cậy.
- **ABORT:** hard error/latency/business guardrail bị vi phạm hoặc có rủi ro dữ liệu/bảo mật.

Không dùng một ngưỡng global duy nhất nếu caller group có SLO khác nhau. Ví dụ internal batch có thể chấp nhận latency dài hơn API synchronous; partner payment route có thể có hard guardrail chặt hơn route đọc dữ liệu thông thường.

## 14. Dashboard và alert đề xuất

Dashboard nên có bộ lọc function, executed version, caller group, alias, trigger type, route, region và environment.

Các panel chính:

1. Invocations và observed traffic share theo version.
2. Error count và error rate theo version/caller group.
3. Error breakdown: handler, timeout, init, throttle, platform, dependency.
4. p50/p95/p99 invocation duration và client end-to-end latency.
5. Cold-start rate/init duration theo version/runtime/region.
6. Concurrency, throttles, provisioned concurrency utilization và spillover.
7. Retry count, event age, DLQ/on-failure count và backlog.
8. Business outcome theo caller group/route.
9. Data freshness, missing version/caller labels và sample count.
10. Candidate vs stable delta và quyết định Promote/Hold/Abort.

Alert nên phân biệt hard alert (payment/data corruption, authorization failure, event drop), SLO alert (error budget burn, latency regression), capacity alert (concurrency gần quota, spillover, downstream saturation) và data quality alert (thiếu label, telemetry stale, sample không đủ).

Với nhóm traffic nhỏ, dùng cửa sổ dài hơn hoặc cảnh báo theo số lỗi tuyệt đối khi lỗi nghiêm trọng. Không để minimum sample threshold trì hoãn cảnh báo hard failure.

## 15. Ví dụ thực hành: candidate lỗi ở nhóm partner

Giả sử function `checkout-authorizer` có stable version `41` và candidate version `42`. Alias `prod` được cấu hình candidate weight 5% tại Region A. Sau 15 phút, dashboard hiển thị:

| Version | Caller group | Invocations | Errors | Error rate | p95 duration |
|---|---|---:|---:|---:|---:|
| 41 | web | 12.000 | 24 | 0,20% | 180 ms |
| 42 | web | 650 | 4 | 0,62% | 205 ms |
| 41 | partner | 2.000 | 10 | 0,50% | 420 ms |
| 42 | partner | 110 | 8 | 7,27% | 1.100 ms |

Candidate có regression rõ ở partner. Nhưng 110 invocation là mẫu nhỏ; nhóm cần điều tra lỗi và payload/route trước khi kết luận chính xác độ lớn của regression.

Quy trình xử lý:

1. **Xác minh attribution:** kiểm tra log/context để chắc chắn version 42 thực sự xử lý invocation candidate và `caller_group=partner` được gateway xác thực.
2. **Kiểm tra error taxonomy:** phân loại 8 lỗi partner là timeout, dependency error hay handler exception; kiểm tra trace và downstream span.
3. **Kiểm tra latency:** xem p95 theo operation và payload class; tách init/cold start khỏi warm handler duration.
4. **Kiểm tra retry/side effect:** nếu trigger có retry, đối chiếu unique event/operation ID và trạng thái nghiệp vụ để tránh duplicate.
5. **Giữ exposure:** không tăng candidate weight; nếu lỗi chạm hard payment/auth guardrail thì Abort ngay theo runbook.
6. **Sửa và kiểm thử:** tạo candidate version mới, tái hiện payload/route partner và chạy regression test.
7. **Canary lại:** mở candidate sửa ở tỷ lệ nhỏ, theo dõi riêng partner và web; chỉ promote khi error/latency/data quality đều đạt.

Nếu chỉ nhìn error rate toàn function, nhóm web có traffic lớn có thể lấn át vấn đề ở partner. Bảng theo version/caller group giúp phát hiện đúng nhóm bị ảnh hưởng.

## 16. Checklist quan sát serverless theo version và caller group

### Attribution và dữ liệu

- [ ] Ghi executed version thực tế, không chỉ alias hoặc version hiện tại trong config.
- [ ] Ghi release/build ID để liên kết version với artifact.
- [ ] Caller group được xác định từ identity/registration đáng tin cậy.
- [ ] Có trigger type, route/operation, region và environment khi cần.
- [ ] Không dùng user ID, request ID, token hoặc payload tự do làm metric label.
- [ ] Metric/log/trace có schema và timestamp nhất quán.

### Error rate và latency

- [ ] Phân biệt invocation error, caller request failure và event final failure.
- [ ] Hiển thị numerator/denominator cùng error rate.
- [ ] Tách handler, timeout, init, throttle, platform và dependency errors.
- [ ] Hiển thị p50/p95/p99 cùng sample count và histogram.
- [ ] Phân biệt invocation duration, cold start, queue age và end-to-end latency.
- [ ] So sánh stable/candidate trong cùng caller group, route, region và time window.

### Serverless capacity và retry

- [ ] Theo dõi concurrency, throttles, provisioned concurrency và downstream saturation.
- [ ] Theo dõi cold-start rate/init duration theo version/runtime/region.
- [ ] Theo dõi retry, event age, backlog và DLQ/on-failure destination.
- [ ] Handler có idempotency cho trigger có retry/at-least-once delivery.
- [ ] Không nhầm invocation attempts với unique business events.

### Quyết định phát hành

- [ ] Candidate weight và observed exposure được ghi riêng.
- [ ] Quality gate có điều kiện error, latency, data quality và business.
- [ ] Sample size và confidence được kiểm tra theo từng caller group quan trọng.
- [ ] Có trạng thái Promote/Hold/Pause/Abort và người/automation chịu trách nhiệm.
- [ ] Hard guardrail có thể dừng rollout ngay cả khi sample chưa đủ.
- [ ] Có runbook rollback/roll-forward và kiểm tra tương thích dữ liệu/side effect.

Quan sát tỷ lệ lỗi và thời gian xử lý theo version hoặc caller group giúp phát hiện regression mà metric toàn function có thể che khuất. Hãy gắn đúng executed version, phân loại caller ở ranh giới tin cậy, định nghĩa rõ mẫu số cho từng loại trigger và đo cả duration lẫn trải nghiệm end-to-end. Khi so sánh stable với candidate, phân tầng theo caller group/route/region, hiển thị sample count và freshness, đồng thời theo dõi cold start, concurrency, throttle và retry. Chỉ promote khi dữ liệu đủ tin cậy và các nhóm caller quan trọng đều nằm trong guardrail.
