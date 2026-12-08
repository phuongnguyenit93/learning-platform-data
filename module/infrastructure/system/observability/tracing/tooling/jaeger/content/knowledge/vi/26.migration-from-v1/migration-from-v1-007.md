# Kiểm tra remote sampling, truyền ngữ cảnh và tính liên tục của trace

## Mục tiêu và bối cảnh

Khi chuyển từ Jaeger v1 sang Jaeger v2, trace có thể vẫn được gửi đến backend nhưng bị chia thành nhiều trace nhỏ, thiếu span ở một service, hoặc có tỷ lệ thu thập khác trước. Những vấn đề này thường đến từ hai cơ chế độc lập: **sampling** quyết định span nào được ghi và export; **context propagation** mang Trace ID, Span ID và sampling flags qua ranh giới service. Exporter/protocol là đường vận chuyển dữ liệu, không thay thế hai cơ chế đó.

Jaeger v1 client cổ điển thường dùng head sampling và có thể lấy sampling policy từ Jaeger remote sampling API. Jaeger v2 được xây dựng trên OpenTelemetry Collector, hỗ trợ OTLP và vẫn có `remote_sampling` extension nói giao thức remote sampling của Jaeger. Vì vậy, không nên mặc định remote sampling biến mất khi nâng server; cần xác minh client nào có thể nói giao thức đó, endpoint nào đang phục vụ policy và cách SDK mới đưa sampling decision vào context.

Song song, OpenTelemetry dùng W3C Trace Context làm propagator mặc định trong nhiều SDK. Hệ thống cũ có thể vẫn truyền `uber-trace-id` hoặc B3. Nếu service A inject W3C nhưng service B chỉ extract Jaeger format, B có thể tạo root trace mới. Nếu các service tạo cùng Trace ID nhưng không ghi được span cha hoặc span trung gian, trace sẽ có khoảng trống dù các phần vẫn nằm trong cùng một trace.

Bài học này thuộc chương **Chuyển đổi từ v1** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là kiểm tra remote sampling policy, lựa chọn sampler tương thích, duy trì propagation trong giai đoạn chuyển đổi, kiểm chứng quan hệ parent-child và phát hiện khoảng trống dữ liệu trước khi chuyển toàn bộ workload sang OTLP.

## Phân biệt sampling, propagation và export

Ba cơ chế thường bị nhầm lẫn:

| Cơ chế | Câu hỏi nó trả lời | Dữ liệu/đầu ra chính | Lỗi điển hình |
|---|---|---|---|
| Sampling | Trace này có được ghi/export không? | Quyết định sampled/not sampled, có thể kèm recording decision | Một service giữ trace, service khác bỏ span; trace thiếu dữ liệu. |
| Context propagation | Span mới thuộc trace nào và có parent nào? | Trace ID, parent Span ID, flags, tracestate | Trace bị tách thành nhiều root hoặc có orphan span. |
| Export | Span đã ghi được chuyển đến đâu và bằng giao thức nào? | OTLP, Jaeger Thrift, Zipkin hoặc transport khác | Span bị timeout, queue drop hoặc exporter từ chối. |

Một request có thể truyền đúng Trace ID nhưng không có span ở backend vì SDK không sample hoặc exporter thất bại. Ngược lại, hai service đều export span thành công nhưng nếu context không được truyền, backend sẽ hiển thị hai trace riêng. Do đó, kiểm tra từng cơ chế theo thứ tự: context, sampling decision, export result và storage/query.

## Remote sampling trong Jaeger v1

### Cách hoạt động

Jaeger v1 client cổ điển có thể sử dụng remote sampler. Thay vì cố định tỷ lệ trong từng ứng dụng, client định kỳ lấy sampling strategy từ Jaeger backend. Policy có thể được đặt theo service và operation, nhờ đó nhóm vận hành thay đổi sampling mà không cần rebuild hoặc rollout mọi ứng dụng.

Các loại strategy thường gặp:

- **Probabilistic:** chọn trace theo xác suất, ví dụ `0.1` tương đương khoảng 10% trace.
- **Rate limiting:** giới hạn số trace được sample mỗi giây theo cơ chế leaky bucket.
- **Per-operation strategy:** đặt xác suất riêng cho operation; strategy theo operation trong giao thức Jaeger hỗ trợ probabilistic, không dùng rate limiting.

Trong Jaeger v1, collector có thể đọc file strategy qua `--sampling.strategies-file`; file được reload theo cấu hình. Agent/client sampling endpoint thường được truy cập qua HTTP port `5778` và path `/sampling`. SDK dùng cấu hình remote sampler để truy vấn policy cho đúng service.

### Ví dụ file strategy Jaeger v1

```json
{
  "service_strategies": [
    {
      "service": "checkout-api",
      "type": "probabilistic",
      "param": 0.1,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 0.5
        },
        {
          "operation": "GET /health",
          "type": "probabilistic",
          "param": 0.0
        }
      ]
    },
    {
      "service": "payment-worker",
      "type": "ratelimiting",
      "param": 5
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.01
  }
}
```

Trong ví dụ:

- `checkout-api` sample mặc định 10% trace.
- `POST /checkout` được nâng lên 50% để điều tra luồng quan trọng.
- `GET /health` bị loại bằng xác suất 0.
- `payment-worker` giới hạn khoảng 5 trace/giây.
- Service không có policy riêng dùng default 1%.

Giá trị là ví dụ cho cách đọc strategy, không phải policy production khuyến nghị. Cần kiểm tra service/operation name thực tế vì sampler đối chiếu theo tên được client gửi.

### Kiểm tra remote sampler của client v1

Tìm các cấu hình như:

```text
JAEGER_SAMPLER_TYPE=remote
JAEGER_SAMPLER_MANAGER_HOST_PORT=jaeger-agent.observability.svc:5778
JAEGER_SAMPLER_REFRESH_INTERVAL=60
```

Tên biến và khả năng hỗ trợ có thể khác theo ngôn ngữ/phiên bản Jaeger client. Hãy xác minh trong tài liệu đúng SDK và runtime environment. Không kết luận remote sampling đang hoạt động chỉ vì `JAEGER_SAMPLER_TYPE=remote` tồn tại trong Deployment; kiểm tra client có truy vấn endpoint thành công và policy trả về có đúng service name không.

Có thể kiểm tra endpoint từ mạng của workload:

```bash
curl -fsS \
  'http://jaeger-agent.observability.svc:5778/sampling?service=checkout-api'
```

Response là JSON mapping của Jaeger Sampling API. Nếu endpoint không truy cập được, kiểm tra DNS, Service/EndpointSlice, port, network policy và log của agent/collector. Nếu client có fallback sampler khi remote policy lỗi, ghi lại fallback đó vì tỷ lệ thu thập thực tế có thể khác policy trung tâm.

## Remote sampling trong Jaeger v2

### Giao thức vẫn được hỗ trợ

Jaeger v2 có `remote_sampling` extension hỗ trợ Jaeger Remote Sampling protocol. API mặc định được tài liệu hóa gồm:

| Port mặc định | Giao thức | Endpoint |
|---:|---|---|
| `5778` | HTTP | `/sampling` |
| `5779` | gRPC | `jaeger.api_v2.SamplingManager` |

Đây là API riêng để client lấy policy, không phải OTLP ingest endpoint. OTLP/gRPC mặc định thường dùng `4317`; OTLP/HTTP thường dùng `4318`. Bật remote sampling không tự bật receiver OTLP và ngược lại.

### File-based policy trong Jaeger v2

Ví dụ cấu hình extension:

```yaml
extensions:
  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json

service:
  extensions: [remote_sampling]
```

Đặt file strategy cùng release/config revision với Jaeger. Extension tự reload khi nội dung file thay đổi theo cơ chế được tài liệu hóa. Ví dụ JSON strategy tương tự Jaeger v1:

```json
{
  "service_strategies": [
    {
      "service": "checkout-api",
      "type": "probabilistic",
      "param": 0.1,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 0.5
        }
      ]
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.01
  }
}
```

Nếu không cung cấp policy file, Jaeger v2 remote sampling extension dùng default probabilistic sampling probability `0.001` (0,1%) theo tài liệu phiên bản hiện tại. Không để mặc định này trở thành production policy ngoài ý muốn; đặt `default_strategy` rõ ràng và kiểm tra policy được trả cho từng service.

Khi triển khai Kubernetes, cần mount strategy file và expose sampling port trong mạng nội bộ cho client được phép. Không cần công bố port `5778/5779` ra Internet. Ví dụ Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-sampling
  namespace: observability
spec:
  selector:
    app: jaeger
  ports:
    - name: sampling-http
      port: 5778
      targetPort: 5778
    - name: sampling-grpc
      port: 5779
      targetPort: 5779
```

Service chỉ hoạt động nếu Jaeger v2 instance đã bật `remote_sampling` extension và listener đang bind đúng interface. Kiểm tra cả port container, Service targetPort, NetworkPolicy và DNS từ namespace ứng dụng.

### Adaptive sampling

Jaeger v2 còn hỗ trợ adaptive sampling thông qua `remote_sampling` extension. Extension quan sát spans đã nhận, ước lượng traffic theo service/endpoint và điều chỉnh xác suất để hướng tới `target_samples_per_second`. Service/operation mới có thể dùng `initial_sampling_probability` cho đến khi đủ dữ liệu để tính policy.

Adaptive sampling cần `sampling_store` để lưu traffic observations và xác suất đã tính. Backend được hỗ trợ trong tài liệu hiện tại gồm memory cho all-in-one và các backend như Cassandra, Badger, Elasticsearch và OpenSearch. Chọn storage phù hợp với topology và tính bền vững mong muốn; memory state sẽ mất khi process restart.

Không bật adaptive sampling mà chưa xác định target, initial probability, sampling storage, retention của state và hành vi khi storage không sẵn sàng. Theo dõi sampling rate thực tế theo service/operation để phát hiện policy dao động hoặc không đạt mục tiêu.

## Remote sampling và OpenTelemetry SDK

Remote sampling protocol của Jaeger và sampler API chuẩn của OpenTelemetry là hai hợp đồng khác nhau. Jaeger v2 có thể phục vụ Jaeger Remote Sampling API, nhưng điều đó không có nghĩa mọi OpenTelemetry SDK tự động gọi endpoint này. Một SDK chỉ dùng được endpoint nếu nó có remote sampler hoặc bridge tương thích Jaeger protocol được hỗ trợ trong ngôn ngữ/runtime đó.

Với OpenTelemetry SDK chuẩn, head sampler thường được cấu hình trong SDK hoặc qua biến môi trường. Ví dụ dùng parent-based trace ID ratio sampler:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4317
```

Ý nghĩa:

- Root trace được quyết định theo xác suất 10%.
- Span con tôn trọng sampled decision của parent theo nhánh parent-based mặc định.
- Context được truyền bằng W3C Trace Context và Baggage.
- Span được export qua OTLP/gRPC đến Jaeger v2.

Đây là cấu hình local/head sampling; nó không tự động lấy policy từ `remote_sampling` extension. Nếu cần quản lý tập trung, có ba lựa chọn:

1. Dùng Jaeger Remote Sampling protocol với SDK/bridge tương thích.
2. Quản lý cấu hình sampler của OTel SDK tập trung qua platform config, environment hoặc agent distribution.
3. Dùng tail sampling trong OpenTelemetry Collector/Jaeger pipeline nếu quyết định cần dựa trên toàn bộ trace sau khi nhận span.

Không trộn các lựa chọn mà chưa xác định nơi ra quyết định cuối cùng. Ví dụ head sampling ở SDK 10% rồi tail sampling ở Collector không thể khôi phục 90% trace đã bị SDK loại.

## Phân biệt head sampling và tail sampling

| Đặc điểm | Head sampling | Tail sampling |
|---|---|---|
| Thời điểm quyết định | Khi trace/span bắt đầu | Sau khi Collector nhận đủ trace hoặc hết decision window |
| Nơi thường chạy | SDK hoặc remote sampler | Collector processor |
| Tài nguyên ứng dụng | Chỉ ghi/export trace được chọn theo quyết định đầu | Có thể phải record/export toàn bộ ứng viên đến Collector |
| Có thể giữ trace lỗi/slow dựa trên kết quả cuối | Hạn chế nếu chưa biết kết quả lúc đầu | Có thể đặt policy theo status, latency, attributes |
| Chi phí backend | Ít dữ liệu hơn ngay từ đầu | Tốn memory/CPU/network trước khi loại trace |
| Yêu cầu topology | Parent-based decision giúp giữ trace nhất quán | Các span cùng trace cần đến cùng tail sampler instance hoặc cơ chế state/routing phù hợp |

Jaeger v2 hỗ trợ tail sampling thông qua OpenTelemetry Collector tail sampling processor. Nếu dùng nhiều Collector replica, cần route span theo Trace ID hoặc dùng topology đảm bảo tất cả span của cùng trace đến cùng decision state. Nếu span của một trace bị phân tán giữa các instance độc lập, tail sampler có thể ra quyết định thiếu dữ liệu.

Remote sampling của Jaeger là một cách phân phối head sampling policy; nó không phải tail sampling. Không dùng hai thuật ngữ thay thế nhau trong runbook hoặc migration design.

## Truyền ngữ cảnh bằng W3C Trace Context

### Cấu trúc `traceparent`

W3C Trace Context truyền context qua HTTP header `traceparent`, có cấu trúc:

```text
<version>-<trace-id>-<parent-id>-<trace-flags>
```

Ví dụ:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

Các phần:

- `version`: phiên bản định dạng, ví dụ `00`.
- `trace-id`: 16 byte (32 ký tự hex), dùng chung cho toàn trace.
- `parent-id`: 8 byte (16 ký tự hex), là Span ID của operation gọi trực tiếp.
- `trace-flags`: bit flags; bit thấp nhất biểu thị sampled flag. `01` thường biểu thị sampled, `00` biểu thị chưa sampled.
- `tracestate`: metadata vendor-specific tùy chọn, không thay thế Trace ID hoặc parent ID.

Trace ID và Span ID toàn số 0 không hợp lệ. Propagator phải validate header trước khi dùng. Không tự sửa header sai định dạng bằng cách cắt chuỗi hoặc thêm ký tự tùy tiện.

### Cấu trúc Jaeger `uber-trace-id`

Jaeger propagation cũ dùng header:

```http
uber-trace-id: 4bf92f3577b34da6a3ce929d0e0e4736:00f067aa0ba902b7:0000000000000000:1
```

Các trường lần lượt là:

```text
trace-id:span-id:parent-span-id:flags
```

Format Jaeger có lịch sử hỗ trợ trace ID 64-bit và 128-bit. W3C Trace Context yêu cầu trace ID 128-bit. Khi chuyển format, dùng propagator/bridge đã được kiểm chứng để ánh xạ ID; không tự thêm số 0 hoặc đổi ID trong middleware riêng nếu chưa hiểu semantics của client cũ.

Flags của Jaeger và trace-flags của W3C không nên được copy nguyên byte một cách mù quáng. Cần map sampled/debug semantics theo đúng propagator implementation. Debug flag của Jaeger không có bit tương đương trực tiếp trong W3C Trace Context.

### B3 propagation

Một số service mesh hoặc thư viện Zipkin dùng B3:

```http
X-B3-TraceId: 4bf92f3577b34da6a3ce929d0e0e4736
X-B3-SpanId: 00f067aa0ba902b7
X-B3-Sampled: 1
```

B3 cũng có single-header form `b3`. Trong migration, kiểm kê cả single và multi-header format; không chỉ tìm `X-B3-*`.

### Dùng dual propagation trong giai đoạn chuyển đổi

Một chiến lược chuyển tiếp thường là:

1. Các service mới extract được cả W3C và format legacy đang còn dùng.
2. Service mới inject W3C làm format chuẩn.
3. Chỉ inject thêm Jaeger/B3 nếu còn downstream chưa thể extract W3C.
4. Xác định rõ thứ tự ưu tiên khi request chứa nhiều header.
5. Kiểm tra các format cùng mang một Trace ID và parent context tương đương.
6. Theo dõi tỷ lệ request chỉ có legacy header; ngừng dual-write sau khi toàn bộ downstream đã chuyển.

Không cấu hình nhiều propagator theo kiểu “cứ extract cái nào cũng được” mà không xác định precedence. Nếu `traceparent` và `uber-trace-id` cùng tồn tại nhưng chứa hai Trace ID khác nhau, ứng dụng có thể chọn context khác nhau ở mỗi hop và chia trace. Ghi log diagnostic có redaction khi phát hiện conflict; không log toàn bộ baggage.

Các OTel SDK không nhất thiết đóng gói Jaeger hoặc B3 propagator giống nhau. Kiểm tra package/integration cụ thể trước khi đặt `OTEL_PROPAGATORS`; W3C `tracecontext,baggage` là baseline phổ biến, còn legacy propagator phải được thêm bằng implementation tương thích.

## Propagation qua HTTP và message broker

### HTTP/RPC

Ở phía caller:

1. Lấy current span context.
2. Inject trace context vào request headers hoặc RPC metadata.
3. Gửi request.

Ở phía server:

1. Extract context từ incoming carrier.
2. Tạo server span với remote parent vừa extract.
3. Gắn service/resource attributes và kết thúc span đúng lifecycle.

Nếu server tạo root span mới dù request có `traceparent`, kiểm tra middleware order, propagator registration và context scope. Một số framework cần instrumentation được khởi tạo trước router/client để intercept đúng.

### Kafka và xử lý bất đồng bộ

HTTP header propagation không tự động truyền context vào Kafka message. Producer phải inject context vào message headers; consumer phải extract context từ headers khi bắt đầu xử lý.

Với batch consumer nhận nhiều message từ các trace khác nhau, một span xử lý batch có thể dùng span links để liên kết tới nhiều producer contexts thay vì ép tất cả thành một parent duy nhất. Chọn parent/link theo semantics của operation và OpenTelemetry messaging conventions.

Khi retry hoặc dead-letter message, giữ hoặc tạo context theo chính sách rõ ràng. Không tạo trace mới mà không có link/reference nếu cần điều tra nguồn gốc message.

### Baggage không phải trace parent

W3C Baggage header truyền key/value context bổ sung. Nó không quyết định Trace ID, Span ID hoặc quan hệ parent-child. Không dùng `baggage` thay cho `traceparent`; cũng không đưa password, access token, email hoặc payload nhạy cảm vào baggage vì header có thể đi qua nhiều service và proxy.

## Kiểm chứng tính liên tục của trace

### Các bất biến cần kiểm tra

Một trace phân tán liên tục thường thỏa các điều kiện:

- Các span thuộc cùng một request chain có cùng Trace ID.
- Mỗi span có Span ID duy nhất trong trace.
- Với quan hệ parent-child, `ParentSpanId` của span con bằng `SpanId` của span cha.
- Sampling flags và quyết định recording nhất quán theo policy đã chọn.
- `service.name` xác định đúng service tạo span.
- Span không bị mất do exporter queue, timeout, processor filter hoặc storage rejection.

Context propagation chỉ truyền SpanContext (ID, flags, tracestate); nó không truyền toàn bộ span, timestamp, attributes, events hoặc status. Vì vậy, downstream có thể có đúng Trace ID nhưng span trung gian vẫn không xuất hiện nếu process đó không record/export span.

### Trace mẫu để kiểm tra

Tạo một request thử nghiệm đi qua ít nhất ba service:

```text
client
  └── frontend (server span A)
        └── checkout (server span B)
              └── payment (server span C)
```

Kết quả mong đợi:

| Span | Trace ID | Span ID | Parent Span ID | Service |
|---|---|---|---|---|
| A | T | A | root/empty | frontend |
| B | T | B | A | checkout |
| C | T | C | B | payment |

Các giá trị `T`, `A`, `B`, `C` là ký hiệu. Trong dữ liệu thực, Trace ID phải giống nhau, Span ID khác nhau và parent IDs nối đúng quan hệ.

Nếu service B không export span nhưng vẫn propagate context B đến C, Jaeger có thể hiển thị A và C cùng Trace ID nhưng C tham chiếu parent B không có trong storage. Đây là trace gap, không phải trace ID discontinuity. Cần phân biệt gap do sampling/export failure với gap do instrumentation không tạo span.

### Kiểm tra bằng Trace Search/API

1. Gửi request với một correlation ID nghiệp vụ thử nghiệm không nhạy cảm.
2. Lấy Trace ID từ response/header hoặc instrumentation debug output đã được phê duyệt.
3. Query trace bằng Jaeger UI hoặc Query API v3.
4. Kiểm tra danh sách service, span IDs, parent IDs, start/end timestamps và status.
5. So sánh span tại từng hop với application/collector exporter metrics.
6. Lặp lại với request sampled và unsampled để xác nhận policy.

Không dùng endpoint nội bộ của UI làm integration contract. Với tự động hóa, dùng Query API v3 được Jaeger tài liệu hóa.

## Runbook kiểm tra remote sampling

1. Xác định client là Jaeger v1 SDK, OTel SDK chuẩn hay SDK có remote sampler riêng.
2. Xác định policy source: Jaeger v1 collector file, Jaeger v2 `remote_sampling` extension, adaptive sampling hoặc config OTel SDK.
3. Kiểm tra extension/server đang lắng nghe đúng port HTTP `5778` hoặc gRPC `5779`.
4. Query policy cho đúng `service.name` và kiểm tra `default_strategy`.
5. So sánh policy trả về với sampler type/parameter được runtime client sử dụng.
6. Kiểm tra client refresh interval, timeout, retry và fallback khi endpoint không truy cập được.
7. Gửi test traffic có tỷ lệ đủ lớn để ước lượng sampling thực tế.
8. So sánh sampled traces với policy kỳ vọng theo cửa sổ đủ dài; xác suất không bảo đảm đúng tỷ lệ ở mẫu nhỏ.
9. Kiểm tra root và downstream spans có tôn trọng parent sampled decision.
10. Ghi nhận thay đổi policy, thời điểm hiệu lực và service bị ảnh hưởng.

### Ước lượng tỷ lệ sampling

Nếu gửi `N` request độc lập qua một probabilistic sampler có xác suất `p`, số trace giữ lại kỳ vọng:

\[
E[Sampled] = N \times p
\]

Ví dụ 100.000 request với `p = 0.1` cho kỳ vọng khoảng 10.000 trace. Số thực tế có thể dao động quanh giá trị này; không báo lỗi chỉ vì một cửa sổ ngắn lệch vài phần trăm. Dùng cửa sổ đủ lớn và tách theo service/operation.

Với rate-limiting sampler, tỷ lệ phụ thuộc traffic đầu vào. Nếu sampler giới hạn 5 trace/s và traffic chỉ có 2 request/s, có thể giữ gần 100%; khi traffic tăng lên 100 request/s, tỷ lệ sẽ giảm gần 5%.

## Runbook kiểm tra propagation và trace continuity

1. Chọn một luồng request có ít nhất ba service và một trace ID dễ tìm.
2. Kiểm tra incoming headers ở gateway/service đầu tiên: `traceparent`, `tracestate`, `uber-trace-id`, `b3` hoặc `X-B3-*`.
3. Kiểm tra propagator được cấu hình ở service đầu và service downstream.
4. So sánh Trace ID trước/sau mỗi boundary; không để middleware tạo root mới ngoài ý muốn.
5. Kiểm tra outbound header của caller và inbound extracted context của callee.
6. Với messaging, kiểm tra context nằm trong message headers và được consumer extract.
7. Query trace và so sánh `SpanId`/`ParentSpanId` theo từng hop.
8. Kiểm tra sampled flag, sampler policy và exporter result của từng service.
9. Kiểm tra collector accepted/refused spans, exporter sent/failed spans và queue drops.
10. Kiểm tra storage write và retention nếu span đã export nhưng không query được.
11. Lặp lại với legacy-only header, W3C-only header và request có cả hai format trong staging.
12. Lưu trace ID, service versions, propagator config và kết quả kiểm chứng làm migration evidence.

## Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Mỗi service hiển thị một trace riêng | Downstream không extract đúng propagation format | Kiểm tra headers, propagator và Trace ID từng hop. |
| Trace ID giống nhau nhưng thiếu span giữa | Service không record/export span, sampling hoặc exporter drop | Kiểm tra sampled flag, instrumentation và exporter metrics. |
| Downstream tự tạo root span | Context không active hoặc middleware không extract | Kiểm tra framework instrumentation order và context scope. |
| Sampling rate đột ngột về 0,1% | Jaeger v2 remote_sampling không có policy file nên dùng default | Kiểm tra `default_strategy` và response `/sampling`. |
| Một service sample nhưng downstream không sample | Parent-based behavior hoặc sampled flag bị mất/đổi | Kiểm tra `traceparent` flags, propagator và sampler. |
| Remote sampler báo timeout | Sai endpoint/port, network policy, extension chưa bật hoặc auth/TLS | Kiểm tra 5778/5779, DNS, Service và logs. |
| Chỉ service cũ có remote policy | OTel SDK mới không dùng Jaeger remote sampling protocol | Kiểm tra SDK implementation; cấu hình OTel sampler hoặc bridge tương thích. |
| Trace bị chia sau Kafka | Producer không inject hoặc consumer không extract message headers | Kiểm tra messaging instrumentation/conventions. |
| Trace có parent ID không tồn tại | Parent span không được export hoặc bị sampling/drop | Kiểm tra span ở parent service và collector/exporter. |
| W3C và Jaeger header có ID khác nhau | Dual propagation conflict hoặc middleware tạo context hai lần | Xác định extraction precedence và chỉ giữ một context hợp lệ. |
| Baggage mất nhưng trace vẫn liên tục | Baggage propagator không bật hoặc proxy lọc header | Kiểm tra riêng `baggage`; không nhầm với Trace ID. |
| Trace search không tìm thấy dù exporter báo success | Query nhầm environment, retention, clock skew hoặc storage write semantics | Query đúng backend/time range và kiểm tra storage. |

## Kế hoạch chuyển đổi theo giai đoạn

### Giai đoạn 1: Baseline hệ thống v1

- Ghi sampling strategy theo service/operation và remote endpoint.
- Ghi propagation formats ở ingress, service-to-service và message broker.
- Chọn trace mẫu có đủ các hop và lưu quan hệ parent-child.
- Đo tỷ lệ trace giữ lại, số span/trace và exporter failure baseline.

### Giai đoạn 2: Chuẩn hóa propagation

- Bật W3C Trace Context extraction ở các service có khả năng hỗ trợ.
- Giữ extraction legacy trong thời gian chuyển tiếp.
- Chọn W3C làm format inject chuẩn cho service mới.
- Kiểm thử dual headers không xung đột và không tạo trace mới.
- Chuyển message producers/consumers sang inject/extract context trong message metadata.

### Giai đoạn 3: Chuyển sampling

- Nếu client cũ dùng Jaeger remote sampling, kiểm tra Jaeger v2 `remote_sampling` extension và API compatibility.
- Với OTel SDK chuẩn, đặt sampler rõ ràng bằng SDK/env hoặc triển khai remote sampler tương thích nếu thực sự cần policy protocol tập trung.
- Nếu dùng tail sampling, thiết kế collector routing theo Trace ID, decision wait, memory limits và failure behavior.
- So sánh tỷ lệ sampling và trace completeness giữa v1/v2 trong staging.

### Giai đoạn 4: Chuyển export sang OTLP

- Cấu hình OTLP/gRPC `4317` hoặc OTLP/HTTP `4318` trên Jaeger v2/Collector.
- Xác minh TLS, auth, retry, timeout và queue.
- Chuyển một service canary, kiểm tra trace continuity và storage/query.
- Mở rộng theo nhóm service sau khi đạt tiêu chí.

### Giai đoạn 5: Ngừng legacy propagation và endpoint

- Đếm request còn gửi `uber-trace-id` hoặc B3.
- Xác nhận mọi downstream đã extract W3C.
- Ngừng dual inject theo từng nhóm.
- Chỉ đóng legacy receiver/sampling endpoint khi không còn client phụ thuộc.
- Lưu migration evidence và rollback path.

Không tắt remote sampling endpoint chỉ vì trace ingest đã chuyển sang OTLP. Sampling policy và export protocol có thể được chuyển ở hai thời điểm khác nhau; phải xác nhận client cuối cùng đã ngừng gọi endpoint trước khi retire.

## Checklist hoàn tất kiểm chứng

- [ ] Đã xác định client dùng Jaeger remote sampler hay OTel SDK sampler.
- [ ] Đã xác minh Jaeger v1/v2 sampling endpoint, port và policy source.
- [ ] `remote_sampling` extension được bật nếu cần Jaeger Remote Sampling protocol trên v2.
- [ ] `default_strategy` được khai báo rõ, không vô tình dùng default 0,1%.
- [ ] Đã xác minh service/operation policy và refresh/fallback behavior.
- [ ] Đã phân biệt Jaeger remote head sampling với OTel tail sampling.
- [ ] Đã ghi inbound/outbound propagation formats ở mọi service boundary.
- [ ] W3C `traceparent` được extract/inject đúng; `tracestate` được giữ theo policy.
- [ ] Legacy `uber-trace-id`/B3 chỉ được duy trì trong giai đoạn có owner và thời hạn.
- [ ] Không có conflict giữa nhiều propagation headers.
- [ ] Kafka/message producer và consumer truyền context qua message metadata.
- [ ] Trace ID thống nhất, Span IDs duy nhất và parent IDs nối đúng quan hệ.
- [ ] Sampling flags nhất quán theo parent-based policy.
- [ ] Đã phân biệt missing span do sampling, instrumentation, exporter hay storage.
- [ ] Đã kiểm thử sampled/unsampled, legacy-only và W3C-only request.
- [ ] Có trace mẫu, version/config evidence và tiêu chí rollback cho từng migration wave.

## Ghi nhớ

Remote sampling, propagation và export là ba cơ chế khác nhau. Jaeger v1 classic clients có thể lấy policy tập trung; Jaeger v2.23 vẫn hỗ trợ Jaeger Remote Sampling protocol qua `remote_sampling` extension, HTTP `5778/sampling` và gRPC `5779`. Tuy nhiên, OTel SDK chuẩn không tự động trở thành Jaeger remote sampler; phải xác minh implementation của từng ngôn ngữ hoặc cấu hình sampler OTel riêng. Jaeger v2 cũng hỗ trợ tail sampling qua Collector processor, nhưng đó là quyết định sau khi nhận trace, khác với remote head sampling.

Để giữ trace liên tục, các service phải truyền đúng Trace ID, Span ID parent và sampling flags. W3C `traceparent` là format mục tiêu phổ biến; `uber-trace-id` và B3 có thể được giữ trong giai đoạn dual propagation nếu mọi SDK có propagator tương thích. Kiểm tra cả HTTP lẫn message metadata, đối chiếu Trace ID/Span ID/ParentSpanId ở từng hop và phân biệt trace gap do span không export với trace bị tách do context không được truyền. Chỉ retire legacy sampling/propagation sau khi có bằng chứng runtime rằng không còn workload phụ thuộc.

## Tài liệu tham khảo

- [Jaeger v1.76 – Sampling](https://www.jaegertracing.io/docs/1.76/architecture/sampling/): head sampling, Jaeger client remote sampler, strategies file và adaptive sampling ở v1.
- [Jaeger v2.23 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/): head/tail sampling, `remote_sampling` extension, file-based và adaptive sampling.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): remote sampling HTTP `5778` và gRPC `5779`, cùng các API ingest/query.
- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): các role Jaeger và cách dùng OpenTelemetry Collector.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): định dạng `traceparent`, sampled flag và tracestate.
- [OpenTelemetry – Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): truyền context giữa service và process.
- [OpenTelemetry – Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/): Trace ID, Span ID, parent relationship, links và trace gaps.
- [OpenTelemetry – SDK Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/): sampler, parent-based sampling và recording/sampled flags.
- [OpenTelemetry – Propagators API](https://opentelemetry.io/docs/specs/otel/context/api-propagators/): W3C Trace Context và B3 propagator requirements.
