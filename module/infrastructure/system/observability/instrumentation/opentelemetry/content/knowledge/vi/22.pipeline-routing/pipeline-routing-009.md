# Phân phối trace nhất quán cho nhóm Collector lấy mẫu cuối luồng

Tail sampling là cách chọn giữ hay loại một trace sau khi Collector đã quan sát các span của trace đó. Chính sách có thể dựa trên kết quả cuối cùng như có span lỗi, thời gian xử lý dài hoặc thuộc tính nghiệp vụ. Để quyết định chính xác, các span thuộc cùng một trace phải đến cùng một Collector có `tail_sampling` processor. Nếu các span bị phân tán ngẫu nhiên qua nhiều Collector, mỗi instance chỉ nhìn thấy một phần trace và có thể đưa ra quyết định sai.

Với ứng dụng Java/Spring Boot, kiến trúc thường dùng một nhóm Collector nhận telemetry ở tầng đầu, định tuyến traces theo trace ID tới một nhóm Collector chuyên tail sampling, rồi xuất trace đã được chọn tới backend. Điểm cốt lõi là dùng định tuyến nhất quán theo `traceID`; load balancing theo round-robin thông thường không bảo đảm các span của cùng trace đi cùng một instance.

## 1. Vì sao tail sampling cần phân phối nhất quán?

Một trace xuyên dịch vụ có thể gồm server span ở API gateway, client span ở service A, server span ở service B và span truy vấn database. Các span này được tạo ở nhiều tiến trình và có thể tới Collector vào những thời điểm khác nhau.

Tail sampling cần quan sát đủ các span liên quan trước khi quyết định. Ví dụ, chỉ span database ở service B mới có status ERROR; nếu span đó tới Collector 2 còn các span khác tới Collector 1, hai tail sampler sẽ nhìn thấy hai trace không đầy đủ. Collector 1 có thể giữ trace vì thấy request nhanh và không lỗi; Collector 2 có thể chỉ thấy một span lỗi mà thiếu ngữ cảnh cha/con.

```mermaid
flowchart TD
    A[Service A spans] --> E[Edge Collector]
    B[Service B spans] --> E
    C[Database spans] --> E
    E -->|hash trace ID| F{Tail-sampling Collector group}
    F --> G[Collector 1: trace 7A]
    F --> H[Collector 2: trace 9C]
    G --> I[Tail sampling]
    H --> J[Tail sampling]
    I --> K[Trace backend]
    J --> K
```

Định tuyến nhất quán bảo đảm mọi span có cùng trace ID được chuyển tới cùng thành viên trong nhóm tail sampling trong điều kiện topology ổn định. Nhờ đó, một processor có đủ dữ liệu để áp dụng chính sách trên toàn trace.

## 2. Vì sao round-robin hoặc random load balancing không phù hợp?

Load balancing thông thường phân phối từng request hoặc connection tới các backend theo vòng tròn, random hoặc least-connections. Một trace gồm nhiều batch OTLP và nhiều lần gửi trong suốt vòng đời. Nếu mỗi lần gửi được chọn một backend độc lập, span của cùng trace có thể rơi vào nhiều Collector.

| Cách phân phối | Kết quả với nhiều span của một trace | Phù hợp cho tail sampling? |
|---|---|---|
| Round-robin theo request | Các batch kế tiếp có thể tới Collector khác nhau | Không bảo đảm |
| Random theo request | Mỗi batch có thể tới instance bất kỳ | Không bảo đảm |
| Sticky theo TCP connection | Có thể giữ một connection ở một instance, nhưng trace có thể đi qua nhiều connection | Chưa đủ |
| Hash nhất quán theo trace ID | Cùng trace ID được ánh xạ tới cùng instance trong topology ổn định | Phù hợp |

Không nên đặt một Kubernetes Service hoặc load balancer L4 round-robin trước nhóm tail-sampling Collector rồi giả định trace sẽ được gom đúng. Cần thành phần hiểu routing key là trace ID, hoặc một cơ chế phân vùng tương đương theo trace ID.

## 3. Kiến trúc hai tầng Collector

Một mô hình phổ biến gồm hai tầng:

1. **Edge/ingest Collector:** nhận OTLP từ ứng dụng, thực hiện xử lý nhẹ như memory limiting và batching, sau đó định tuyến trace theo trace ID.
2. **Tail-sampling Collector:** nhận các span đã được định tuyến nhất quán, giữ trạng thái trace trong bộ nhớ, đợi đủ thời gian quan sát và áp dụng sampling policies.

Không đặt `tail_sampling` processor ở edge tier trước loadbalancing exporter. Nếu edge tier tự đưa ra quyết định hoặc loại span trước khi chuyển tiếp, tail-sampling tier phía sau sẽ không còn nhìn thấy đầy đủ dữ liệu để quyết định trên toàn trace.

```mermaid
flowchart LR
    A[Java / Spring Boot services] -->|OTLP| B[Edge Collector]
    B --> C[Load-balancing exporter<br/>routing_key: traceID]
    C --> D1[Tail Collector 1]
    C --> D2[Tail Collector 2]
    C --> D3[Tail Collector 3]
    D1 --> E[Tail sampling processor]
    D2 --> E2[Tail sampling processor]
    D3 --> E3[Tail sampling processor]
    E --> F[Trace backend]
    E2 --> F
    E3 --> F
```

Mỗi tail-sampling Collector có thể export kết quả tới cùng backend hoặc gateway. Số lượng edge Collector và tail-sampling Collector có thể mở rộng độc lập theo throughput, network và bộ nhớ. Tuy nhiên, thay đổi thành viên trong nhóm tail sampling có thể làm thay đổi hash mapping; cần xem xét quá trình rollout và các trace đang được giữ trong bộ nhớ.

## 4. Load-balancing exporter định tuyến theo trace ID

OpenTelemetry Collector Contrib cung cấp `loadbalancing` exporter để phân phối telemetry tới một nhóm Collector đích dựa trên routing key. Với traces, cấu hình `routing_key: traceID` yêu cầu exporter chọn đích dựa trên trace ID thay vì từng request một cách ngẫu nhiên.

Ví dụ edge Collector dùng resolver tĩnh:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 1s

exporters:
  loadbalancing/tail_sampling:
    routing_key: traceID
    protocol:
      otlp:
        timeout: 5s
        tls:
          insecure: true
    resolver:
      static:
        hostnames:
          - tail-sampling-collector-1:4317
          - tail-sampling-collector-2:4317
          - tail-sampling-collector-3:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [loadbalancing/tail_sampling]
```

Đây là ví dụ cho edge Collector. `loadbalancing` exporter phải có trong Collector distribution đang chạy; thường cần bản Contrib hoặc bản phân phối có đóng gói component này. Cấu hình `insecure: true` chỉ dùng trong môi trường thử nghiệm có kiểm soát; production cần TLS và xác thực giữa hai tầng.

`resolver.static` liệt kê các endpoint tail-sampling Collector. Mọi edge Collector trong cùng nhóm cần có cùng tập thành viên và cấu hình routing tương thích để cùng trace ID được ánh xạ nhất quán. Nếu mỗi edge dùng tập thành viên khác nhau hoặc thuật toán/cấu hình hash không tương thích, cùng một trace có thể bị định tuyến khác nhau tùy edge nhận span.

## 5. Tail-sampling Collector

Tầng tail sampling nhận OTLP từ edge Collector. `tail_sampling` processor giữ các span theo trace ID trong khoảng `decision_wait`, rồi áp dụng các policy để quyết định giữ hoặc loại trace.

Ví dụ cấu hình một tail-sampling Collector:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
  tail_sampling:
    decision_wait: 15s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch:
    timeout: 2s

exporters:
  otlp/traces_backend:
    endpoint: traces-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/traces_backend]
```

Các policy trong ví dụ minh họa cách giữ trace lỗi, trace chậm và lấy mẫu một tỷ lệ trace nền. Cách kết hợp policy, các trường cấu hình và tên component cần được kiểm tra theo phiên bản `tail_sampling` processor trong Collector distribution đang dùng. Hãy xác minh policy thực tế bằng trace mẫu trước khi áp dụng production.

`batch` được đặt sau `tail_sampling` để gom các trace đã được quyết định giữ trước khi export. Nếu đặt processor xử lý theo batch trước tail sampling, cần kiểm tra tác động tới thời điểm span tới sampler và khả năng hoàn tất trace trong `decision_wait`.

## 6. `decision_wait`: đợi đủ span trước khi quyết định

`decision_wait` là khoảng thời gian tail sampler chờ thêm span của trace trước khi đưa ra quyết định, tính từ khi processor nhận được span đầu tiên của trace đó. Một trace phân tán có thể có span đến muộn vì downstream call, queue, retry hoặc batch consumer. Nếu thời gian chờ quá ngắn, sampler có thể quyết định trước khi span lỗi hoặc span chậm tới nơi.

Nếu `decision_wait` dài hơn, khả năng thu thập đủ trace tăng nhưng có các chi phí:

- Span phải được giữ trong bộ nhớ lâu hơn.
- Trace xuất hiện ở backend muộn hơn.
- Số trace đồng thời trong trạng thái chờ tăng.
- Khi traffic tăng đột ngột, bộ nhớ có thể tăng nhanh.

Chọn `decision_wait` dựa trên phân bố thời gian hoàn tất trace và độ trễ truyền span tới Collector, không chỉ dựa trên latency HTTP của service đầu tiên. Cần đo p95/p99 thời gian span cuối cùng tới tail-sampling Collector và dành khoảng đệm phù hợp.

## 7. `num_traces` và năng lực bộ nhớ

`num_traces` giới hạn số trace mà tail-sampling processor giữ trong bộ nhớ để chờ và ra quyết định. Giá trị cần đủ lớn cho số trace đồng thời tại tốc độ nhận thực tế.

Một ước lượng ban đầu cho số trace đang chờ là:

\[
N_{active} \approx R_{trace} \times T_{wait}
\]

Trong đó:

- `R_trace` là số trace mới mỗi giây được định tuyến tới một tail-sampling Collector.
- `T_wait` là `decision_wait` tính bằng giây.
- `N_active` là số trace đồng thời ước tính trong cửa sổ chờ.

Ví dụ, một instance nhận 800 trace mới mỗi giây và chờ 15 giây có thể cần giữ khoảng 12.000 trace đang hoạt động, chưa tính burst, trace kéo dài, metadata và overhead nội bộ. Vì vậy `num_traces` phải có khoảng đệm; không đặt đúng bằng ước lượng trung bình.

Mỗi trace có thể chứa nhiều span và attributes. Bộ nhớ thực tế phụ thuộc số span mỗi trace, kích thước attributes/events/links và implementation của processor. Theo dõi memory usage và các telemetry nội bộ của Collector; điều chỉnh `num_traces`, `decision_wait`, số replica và giới hạn container cùng nhau.

`expected_new_traces_per_sec` cung cấp thông tin về tốc độ trace mới dự kiến để processor chuẩn bị tài nguyên nội bộ. Giá trị này nên gần với tốc độ trace mới mà một instance thực sự nhận, không phải tổng toàn cluster. Khi phân phối không đều hoặc thay đổi số replica, cập nhật ước lượng và kiểm tra lại capacity.

## 8. Sampling policy dựa trên trace hoàn chỉnh

Tail sampling có thể áp dụng policy theo nhiều tiêu chí, tùy component/version:

| Loại policy | Mục đích ví dụ |
|---|---|
| `status_code` | Giữ trace có span status ERROR |
| `latency` | Giữ trace vượt ngưỡng thời gian |
| `probabilistic` | Lấy một tỷ lệ trace nền |
| `string_attribute` / `numeric_attribute` | Giữ trace theo thuộc tính đã chuẩn hóa |
| `span_count` | Giữ trace theo số lượng span |
| `rate_limiting` | Giới hạn tốc độ trace được giữ |

Tên policy và trường cấu hình phụ thuộc phiên bản processor. Nếu kết hợp nhiều policy, cần hiểu cách processor kết hợp quyết định; trong cấu hình thông dụng, trace được giữ nếu một policy phù hợp theo cơ chế OR của policy set, nhưng các policy tổng hợp hoặc composite có semantics riêng.

Ví dụ thực tế có thể giữ mọi trace lỗi, trace có latency trên 1 giây và một tỷ lệ nhỏ trace bình thường. Để policy dựa trên status code hoạt động, span báo lỗi cần đặt status đúng và được gửi tới tail sampler. Nếu lỗi chỉ được ghi trong log nhưng không có span status/attribute tương ứng, policy status code sẽ không tự suy ra lỗi từ log.

## 9. SDK head sampling phải cho phép trace tới Collector

Tail sampling chỉ có thể quyết định trên span mà Collector thực sự nhận được. Nếu Java Agent hoặc SDK đã loại trace bằng head sampler trước khi export, tail sampler không thể khôi phục span bị bỏ.

Với các ứng dụng gửi tới tail-sampling tier, cần cấu hình sampler upstream để không loại bỏ sớm những trace mà Collector cần đánh giá. Ví dụ với Java Agent:

```bash
OTEL_TRACES_SAMPLER=always_on
```

Với SDK tự cấu hình, dùng sampler tương đương `AlwaysOn` cho pipeline gửi tới tail sampling. Nếu nhiều service tham gia cùng trace, cần thống nhất chính sách upstream; parent-based sampler có thể kế thừa sampled flag từ remote parent và làm mất một phần trace nếu parent đã được đánh dấu không sampled.

Đây là đánh đổi quan trọng: gửi mọi span tới Collector làm tăng network, CPU, memory và chi phí ingest ở tầng đầu. Tail sampling giảm lượng trace được lưu ở backend cuối, nhưng không loại bỏ chi phí vận chuyển và xử lý trước quyết định. Hãy sizing edge Collector và tail-sampling Collector theo lưu lượng chưa sample.

## 10. Propagation phải giữ nguyên trace ID xuyên dịch vụ

Định tuyến nhất quán chỉ hoạt động nếu các span liên quan có cùng trace ID. Java Agent hoặc SDK cần inject/extract trace context qua các ranh giới HTTP, messaging và RPC. Nếu một service tạo trace mới ngoài ý muốn hoặc không truyền `traceparent`, trace bị tách thành nhiều trace ID và loadbalancing exporter sẽ định tuyến chúng tới các instance khác nhau.

Kiểm tra:

- HTTP client inject W3C Trace Context vào request headers.
- HTTP server extract context và tạo server span con trong trace hiện tại.
- Messaging producer inject context vào message headers.
- Consumer extract context từ từng message.
- Async executor giữ context khi chuyển thread.
- Không tự tạo root span mới ở giữa một request đang có parent hợp lệ.
- Proxy/gateway không xóa hoặc ghi đè `traceparent` ngoài ý muốn.

Một trace ID nhất quán là điều kiện để các span được hash về cùng tail-sampling Collector. Propagation sai không thể được sửa chỉ bằng thay đổi resolver hoặc tăng số replica.

## 11. Resolver và danh sách thành viên

Loadbalancing exporter cần biết các endpoint tail-sampling Collector. Resolver cung cấp danh sách thành viên và cập nhật khi topology thay đổi.

Các lựa chọn thường gặp:

- **Static resolver:** danh sách hostname/port khai báo trực tiếp; dễ dùng cho môi trường nhỏ hoặc nhóm endpoint ổn định.
- **DNS resolver:** lấy danh sách địa chỉ từ DNS service name; phù hợp khi hạ tầng có DNS service discovery và TTL/refresh được quản lý.
- **Kubernetes resolver:** dùng discovery theo Kubernetes service/pod khi Collector distribution và version hỗ trợ component đó.

Ví dụ static resolver đã trình bày ở trên. Với DNS hoặc Kubernetes resolver, hãy dùng đúng schema của loadbalancing exporter trong phiên bản Contrib đang triển khai; không sao chép cấu hình resolver giữa các version mà chưa validate.

Tất cả edge Collector phải nhìn thấy cùng một tập thành viên và cập nhật membership theo cách nhất quán. Nếu một edge có danh sách `[A, B, C]` còn edge khác chỉ có `[A, C]`, cùng trace ID có thể đi tới instance khác nhau tùy edge nhận span.

## 12. Scale và thay đổi membership

Loadbalancing exporter thường dùng consistent hashing để giảm số lượng key phải remap khi membership thay đổi. Tuy nhiên, thay đổi số replica vẫn có thể làm một phần trace ID được ánh xạ sang instance khác.

Điều này đặc biệt quan trọng với trace đang nằm trong bộ nhớ của tail sampler. Nếu span đầu đã tới Collector A nhưng sau khi topology thay đổi, span tiếp theo được định tuyến tới Collector B, hai instance sẽ giữ hai phần của trace và đưa ra quyết định trên dữ liệu không đầy đủ.

Quy trình scale nên cân nhắc:

1. Theo dõi số trace mới/giây, số trace đang chờ và memory của từng instance.
2. Thêm capacity trước khi vượt giới hạn `num_traces` hoặc bộ nhớ.
3. Thay đổi membership theo từng bước, tránh thay đổi nhiều lần trong cửa sổ `decision_wait`.
4. Dùng graceful shutdown/drain cho instance sắp loại bỏ nếu deployment hỗ trợ.
5. Chờ các trace đang chờ được quyết định hoặc hết thời gian xử lý trước khi dừng instance.
6. Đồng bộ membership của mọi edge Collector.
7. Kiểm thử trace đang chạy trong lúc scale để đánh giá số trace bị phân tách.

Consistent hashing giảm remapping nhưng không tạo trạng thái tail-sampling dùng chung giữa các Collector. Tail sampler vẫn là stateful per-instance. Nếu cần thay đổi membership thường xuyên, hãy thiết kế rollout và drain phù hợp hoặc xem xét cơ chế phân vùng có trạng thái được quản lý.

## 13. Failure và khả năng chịu lỗi

Nếu một tail-sampling Collector dừng đột ngột, các trace đang được giữ trong bộ nhớ instance đó có thể mất. Khi resolver loại instance khỏi membership, các span tiếp theo của trace có thể được định tuyến sang instance còn lại; instance mới không có những span đã nhận trước đó nên quyết định tail sampling có thể thiếu dữ liệu.

Các rủi ro chính:

- Instance chết trước khi hết `decision_wait`.
- Network giữa edge và tail tier gián đoạn.
- Queue của exporter đầy hoặc hết retry.
- Membership thay đổi trong lúc trace còn đang mở.
- Một instance nhận quá nhiều trace do phân phối lệch hoặc traffic burst.
- Trace kéo dài hơn cửa sổ chờ và gửi span muộn sau quyết định.

Tail sampling trong bộ nhớ không phải hệ thống lưu trạng thái bền vững. Muốn tăng khả năng chịu lỗi, cần đánh giá kiến trúc buffer/queue, cơ chế partition có tính bền vững và cách khôi phục state. Không giả định restart Collector sẽ tự khôi phục các trace đang chờ.

## 14. Bảo đảm các span đến trong cửa sổ quyết định

Định tuyến đúng instance vẫn chưa đủ nếu span đến sau khi sampler đã đưa ra quyết định. `decision_wait` phải phù hợp với độ trễ lớn nhất có ý nghĩa của các span trong trace.

Các nguyên nhân làm span đến muộn:

- Downstream service xử lý lâu.
- Message queue giữ message hoặc consumer batch chậm.
- Retry và backoff ở client.
- Async task chạy sau khi request gốc kết thúc.
- Network congestion hoặc exporter queue ở edge Collector.
- Batch processor giữ dữ liệu trước khi loadbalancing exporter gửi đi.

Đo thời gian từ span đầu tiên tới span cuối cùng của trace tại tail tier. Chọn `decision_wait` lớn hơn phân vị mục tiêu cộng khoảng đệm. Nếu đặt quá dài, memory và thời gian xuất tăng; nếu quá ngắn, trace bị thiếu span tại thời điểm quyết định.

## 15. Metrics và logs không nhất thiết dùng cùng routing key

Yêu cầu tail sampling áp dụng cho traces vì quyết định được đưa ra trên toàn trace. Metrics và logs có mô hình dữ liệu khác:

- Metrics thường cần aggregation theo Resource và attributes; phân phối theo trace ID không phải lựa chọn tự nhiên.
- Logs có thể cần routing theo tenant, service hoặc partition key khác tùy backend.
- Traces cần tất cả span của cùng trace ID về một tail-sampling instance.

Không dùng `routing_key: traceID` cho metrics hoặc logs chỉ vì chúng đi cùng ứng dụng. Có thể tạo pipeline riêng, exporter riêng hoặc Collector group riêng theo mục tiêu dữ liệu. Nếu muốn log liên kết với trace, giữ `trace_id`/`span_id` trong log record; việc routing logs vẫn cần chính sách riêng.

## 16. Kiểm thử tính nhất quán của routing

Trước production, tạo trace thử nghiệm có nhiều span từ nhiều service và xác nhận tất cả span tới cùng tail-sampling Collector.

Quy trình kiểm thử:

1. Gửi một request đi qua ít nhất hai service và một downstream dependency.
2. Xác nhận các span có cùng trace ID và parent span ID hợp lý.
3. Ghi nhận edge Collector nhận từng span và loadbalancing exporter chọn cùng endpoint cho cùng trace ID.
4. Gửi nhiều batch OTLP của cùng trace qua nhiều connection để kiểm tra routing không phụ thuộc connection.
5. Tạo trace có một span ERROR và xác nhận policy giữ toàn bộ trace đã nhận.
6. Tạo trace chậm vượt latency threshold và xác nhận policy tương ứng.
7. Tạo trace bình thường để kiểm tra baseline sampling.
8. Thử trace có span đến muộn và điều chỉnh `decision_wait`.
9. Thêm hoặc loại một tail-sampling Collector trong môi trường test; quan sát trace đang mở và remapping.
10. Dừng một instance để xác nhận hành vi queue, retry và dữ liệu mất có thể xảy ra.
11. So sánh số span tại edge, tail tier và backend để phát hiện thiếu hoặc trùng.

Không chỉ kiểm tra một trace đơn. Cần kiểm thử đồng thời nhiều trace, nhiều service, nhiều edge Collector và nhiều kết nối để xác nhận mọi node dùng cùng membership và routing configuration.

## 17. Theo dõi hoạt động của nhóm tail sampling

Theo dõi từng tail-sampling Collector và toàn nhóm:

- Trace mới nhận mỗi giây theo instance.
- Số trace đang được giữ và tỷ lệ trace được sample/drop.
- Bộ nhớ heap/RSS và hoạt động của memory limiter.
- Số span nhận theo trace và tỷ lệ span đến sau decision window.
- Queue occupancy, export latency và lỗi ở loadbalancing exporter.
- Phân phối trace giữa các instance; phát hiện node nóng hơn rõ rệt.
- Số trace bị drop do capacity hoặc timeout.
- Membership/resolver changes và thời điểm rollout.

Tên internal metrics của Collector thay đổi theo phiên bản và distribution. Kiểm tra telemetry nội bộ của binary đang dùng và dashboard theo các metric có sẵn. Không dựa vào một tên metric từ ví dụ cũ mà chưa xác minh.

Phân phối không đều có thể do traffic thực tế không đều, resolver membership khác nhau hoặc hash key không được cấu hình giống nhau. So sánh số trace mới theo từng instance với tổng số trace và kiểm tra config trên tất cả edge Collector.

## 18. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Trace bị tách thành nhiều phần | Dùng round-robin hoặc random LB trước tail tier | Dùng loadbalancing exporter theo `traceID` |
| Mỗi tail Collector chỉ thấy một phần trace | Các edge Collector có membership/resolver khác nhau | Đồng bộ danh sách thành viên và routing config |
| Trace lỗi không được giữ | Span lỗi không tới sampler, upstream head sampling đã drop hoặc policy không khớp | Kiểm tra sampler upstream, status và policy |
| Trace chậm bị drop | `decision_wait` quá ngắn hoặc span tới muộn | Đo span arrival window và tăng wait có kiểm soát |
| Tail sampler dùng quá nhiều memory | `num_traces`/wait quá lớn hoặc trace rate tăng | Sizing theo trace/sec, wait, spans/trace và scale out |
| Một Collector quá tải | Routing lệch, membership không đồng nhất hoặc một node thiếu capacity | Kiểm tra resolver/hash distribution và capacity |
| Scale làm trace bị thiếu span | Mapping thay đổi trong khi trace còn đang mở | Rollout từng bước, drain và hạn chế membership churn |
| Không thấy trace ở backend | Policy drop, exporter lỗi hoặc pipeline sai | Kiểm tra decision metrics, exporter và backend ingest |
| Span bị thiếu dù routing đúng | Upstream sampler hoặc exporter queue đã loại span | Kiểm tra Java sampler, OTLP exporter và edge queue |
| Loadbalancing exporter không khởi tạo | Collector binary thiếu component hoặc schema không khớp version | Dùng distribution có component và validate config |

## 19. Checklist production

- [ ] Ứng dụng gửi trace tới edge Collector qua OTLP.
- [ ] Upstream Java Agent/SDK không head-sample bỏ những trace cần tail decision.
- [ ] Trace context được propagation đúng qua HTTP, messaging và async boundaries.
- [ ] Edge Collector dùng loadbalancing exporter với `routing_key: traceID`.
- [ ] Mọi edge Collector có cùng resolver membership và routing configuration.
- [ ] Tail-sampling Collector nhận traces qua OTLP và chạy `tail_sampling` processor.
- [ ] `decision_wait` phù hợp với độ trễ span cuối của trace.
- [ ] `num_traces` và memory limit đủ cho trace rate và burst.
- [ ] Policy status, latency và baseline đã được kiểm thử với trace mẫu.
- [ ] Tail sampling chạy trước batch/exporter cuối trong pipeline.
- [ ] Membership changes có rollout/drain plan.
- [ ] Có giám sát per-instance, exporter queue, dropped spans và memory.
- [ ] Đã thử một Collector lỗi, backend lỗi và scale trong lúc trace đang chạy.
- [ ] Đã xác minh trace completeness tại backend.

## 20. Nguyên tắc thiết kế

Tail sampling cần nhìn thấy đủ span của một trace trên cùng một instance trước khi quyết định. Dùng Collector tier đầu với `loadbalancing` exporter và `routing_key: traceID` để định tuyến nhất quán tới nhóm tail-sampling Collector. Ở tầng đích, `tail_sampling` processor giữ trace trong `decision_wait`, áp dụng policies rồi chuyển trace được giữ tới backend.

Không dùng round-robin hoặc random load balancing cho các span trước tail sampling. Bảo đảm upstream SDK không loại span cần thiết, trace context được propagation xuyên dịch vụ, mọi edge Collector dùng cùng membership và tail tier đủ capacity. Khi scale hoặc thay đổi membership, quản lý rollout/drain vì consistent hashing không chia sẻ trạng thái tail sampler giữa các instance. Kiểm thử trace completeness, span đến muộn, lỗi node và memory dưới tải thực tế trước khi triển khai rộng.
