# Remote sampling và SDK có hỗ trợ giao thức Jaeger

Remote sampling cho phép quản lý chính sách lấy mẫu tập trung tại Jaeger và phân phối chính sách đó đến các SDK đang tạo trace. Thay vì phải sửa tỷ lệ sampling trong từng ứng dụng, đội vận hành có thể định nghĩa chính sách theo service hoặc operation ở backend; SDK định kỳ lấy cấu hình và quyết định trace nào được ghi nhận ngay khi trace bắt đầu.

Jaeger v2 cung cấp Remote Sampling API qua HTTP và gRPC bằng extension `remote_sampling`. API này dùng giao thức Jaeger Remote Sampling, được mô tả trong `sampling.proto`. Đây là giao thức lấy cấu hình sampling, tách biệt với giao thức gửi trace. Ứng dụng có thể lấy chính sách qua cổng remote sampling 5778 hoặc 5779, đồng thời gửi span đến OTLP receiver trên cổng 4317 hoặc 4318.

Không phải mọi OpenTelemetry SDK đều tích hợp Jaeger Remote Sampler. OpenTelemetry Java có extension riêng `JaegerRemoteSampler`; các SDK khác cần được kiểm tra theo phiên bản và khả năng hỗ trợ thực tế. Jaeger clients/SDK nguyên bản đã được retired; với ứng dụng mới, nên ưu tiên OpenTelemetry API/SDK và chỉ giữ giao thức Jaeger cũ khi cần tương thích có kế hoạch.

Bài học này trình bày kiến trúc remote sampling, cách cấu hình chiến lược theo service và operation, endpoint HTTP/gRPC của Jaeger v2, cấu hình Java SDK, phân biệt sampling API với trace ingestion, tích hợp qua Collector và chẩn đoán khi SDK không lấy được chính sách.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích remote sampling và phân biệt nó với head sampling cục bộ, tail sampling.
- Mô tả luồng SDK truy vấn Jaeger Remote Sampling API.
- Cấu hình Jaeger v2 `remote_sampling` extension với file chiến lược.
- Định nghĩa probabilistic và rate-limiting strategy theo service.
- Định nghĩa operation strategy và hiểu giới hạn của rate limiting theo operation.
- Phân biệt HTTP Remote Sampling API ở cổng 5778 và gRPC API ở cổng 5779.
- Cấu hình OpenTelemetry Java `JaegerRemoteSampler` qua environment variables hoặc system properties.
- Xác định SDK nào có hỗ trợ giao thức Jaeger và tránh giả định mọi SDK đều tương thích.
- Tích hợp OpenTelemetry Collector làm proxy hoặc điểm phân phối chính sách.
- Chẩn đoán lỗi lấy chính sách, sai service name, sampling rate ngoài dự kiến và trace không xuất hiện.

## 1. Remote sampling giải quyết vấn đề gì?

Head-based sampling đưa ra quyết định ngay khi trace bắt đầu. Nếu mỗi service tự cấu hình tỷ lệ sampling khác nhau, việc quản lý trong hệ thống nhiều microservice trở nên khó khăn. Thay đổi chính sách có thể yêu cầu cập nhật cấu hình, triển khai lại hoặc khởi động lại nhiều ứng dụng.

Remote sampling tách chính sách khỏi vòng đời triển khai ứng dụng:

1. Người vận hành định nghĩa chính sách tại Jaeger.
2. Jaeger phục vụ chính sách qua Remote Sampling API.
3. SDK lấy chính sách theo chu kỳ và lưu chính sách hiện hành trong bộ nhớ.
4. Khi một trace mới bắt đầu, sampler áp dụng chiến lược theo service hoặc operation.
5. Nếu trace được chọn, SDK ghi span và exporter gửi dữ liệu đến Jaeger qua OTLP hoặc receiver tương thích.

```mermaid
sequenceDiagram
    participant O as Operator
    participant J as Jaeger v2
    participant S as Java SDK
    participant A as Application
    participant Q as OTLP Receiver
    participant DB as Trace Storage
    O->>J: Cập nhật sampling strategies
    S->>J: Lấy policy định kỳ (gRPC/HTTP)
    J-->>S: Service / operation strategies
    A->>S: Bắt đầu request mới
    S->>S: Quyết định sampled / not sampled
    S->>A: Ghi span nếu được chọn
    A->>Q: Export OTLP spans
    Q->>DB: Ghi trace
```

Remote sampling là một hình thức head-based sampling. SDK quyết định trước khi toàn bộ trace hoàn tất, nên nó có thể giảm overhead ghi span và lượng dữ liệu gửi lên backend. Điều này khác với tail sampling, nơi collector phải nhận và giữ các span trước khi quyết định giữ hay bỏ toàn bộ trace.

### Lợi ích

- **Quản lý tập trung:** thay đổi tỷ lệ sampling mà không phải chỉnh từng ứng dụng.
- **Chính sách theo service:** service quan trọng có thể được lấy mẫu nhiều hơn service ít quan trọng.
- **Chính sách theo operation:** endpoint thanh toán có thể được lấy mẫu 100%, còn health check có thể đặt tỷ lệ 0%.
- **Điều chỉnh theo lưu lượng:** adaptive sampling có thể tính xác suất để hướng tới mục tiêu số trace mỗi giây.
- **Phù hợp hệ thống nhiều service:** các SDK có hỗ trợ cùng lấy chính sách từ một backend hoặc Collector.

### Giới hạn

- SDK phải hỗ trợ Jaeger Remote Sampling protocol hoặc có extension tương ứng.
- Chính sách chỉ được cập nhật khi SDK polling; thay đổi không nhất thiết có hiệu lực ngay tức thì.
- SDK cần kết nối đến sampling endpoint và biết đúng service name.
- Quyết định được đưa ra ở đầu trace; remote sampling không thể ưu tiên trace lỗi dựa trên kết quả chỉ xuất hiện khi request kết thúc.
- Sampling rate thấp có thể khiến một request cụ thể không được ghi dù backend vẫn hoạt động bình thường.

## 2. Remote sampling khác trace ingestion như thế nào?

Remote Sampling API và trace ingestion phục vụ hai luồng độc lập:

| Luồng | Endpoint mặc định Jaeger v2 | Mục đích |
|---|---|---|
| Remote sampling HTTP | TCP 5778, `/sampling` | SDK lấy sampling strategy theo service |
| Remote sampling gRPC | TCP 5779, `jaeger.api_v2.SamplingManager` | SDK lấy sampling strategy qua Protobuf |
| OTLP/gRPC ingestion | TCP 4317 | SDK gửi span đã ghi nhận |
| OTLP/HTTP ingestion | TCP 4318, `/v1/traces` | SDK gửi span qua HTTP |
| Jaeger UI / Query HTTP | TCP 16686 | Người dùng tìm và xem trace |
| Query gRPC | TCP 16685 | Client truy vấn trace qua API |

Một Java application có thể cần hai kết nối đến Jaeger:

- Kết nối đến `jaeger:5779` để lấy chính sách remote sampling.
- Kết nối đến `jaeger:4317` để export span qua OTLP/gRPC.

Nếu sampling endpoint hoạt động nhưng OTLP receiver lỗi, SDK vẫn có thể nhận policy và quyết định sampled, nhưng span không được lưu. Ngược lại, OTLP receiver có thể nhận trace từ ứng dụng dùng sampler cục bộ dù remote sampling endpoint không được bật.

Không cấu hình `JaegerRemoteSampler` trỏ đến cổng 4317 hoặc 4318. Hai cổng đó nhận trace, không phục vụ SamplingManager.

## 3. Remote Sampling API của Jaeger v2

Jaeger v2 cung cấp hai giao thức cho Remote Sampling API:

| Giao thức | Cổng | API | Định dạng |
|---|---:|---|---|
| HTTP | 5778 | `GET /sampling?service=<service-name>` | JSON theo Protobuf-to-JSON mapping |
| gRPC | 5779 | `jaeger.api_v2.SamplingManager` | Jaeger Protobuf |

API được định nghĩa trong `sampling.proto`. Đây là giao thức Jaeger riêng, không phải OTLP. Jaeger v2 đánh dấu Remote Sampling Configuration API là stable.

### HTTP API

Ví dụ truy vấn chính sách cho service `checkout`:

```bash
curl "http://localhost:5778/sampling?service=checkout"
```

Response là JSON theo ánh xạ Protobuf JSON. Một response probabilistic có thể có dạng:

```json
{
  "strategyType": "PROBABILISTIC",
  "probabilisticSampling": {
    "samplingRate": 0.2
  }
}
```

Response thực tế phụ thuộc chiến lược service và operation đã cấu hình. SDK tương thích Jaeger dùng response này để cập nhật sampler.

### gRPC API

Java OpenTelemetry JaegerRemoteSampler sử dụng Jaeger Remote Sampling protocol qua gRPC. Trong Jaeger v2, gRPC SamplingManager mặc định lắng nghe trên cổng 5779.

Tên service Protobuf:

```text
jaeger.api_v2.SamplingManager
```

Khi cấu hình Java SDK, endpoint phải trỏ đến gRPC sampling server, ví dụ `http://localhost:5779` trong môi trường local không dùng TLS. Trong Kubernetes, endpoint thường là DNS Service nội bộ, ví dụ `http://jaeger.observability.svc.cluster.local:5779`.

### Khác biệt với Jaeger v1

Các cổng Remote Sampling trong Jaeger v1 thường gặp là 14268 với HTTP `/api/sampling` và 14250 với gRPC. Jaeger v2 dùng mặc định 5778 với `/sampling` và 5779 với SamplingManager.

Không sao chép endpoint v1 vào cấu hình v2 mà không kiểm tra. Cổng 14268 trong Jaeger v1 cũng từng phục vụ trace ingestion qua `/api/traces`, nên cần phân biệt rõ API và phiên bản.

## 4. Bật remote_sampling extension trong Jaeger v2

Jaeger v2 dùng YAML theo mô hình OpenTelemetry Collector. Remote sampling endpoint được cung cấp bởi extension `remote_sampling`. Extension phải được khai báo và kích hoạt trong `service.extensions`.

Ví dụ cấu hình file-based sampling:

```yaml
service:
  extensions:
    - jaeger_storage
    - jaeger_query
    - remote_sampling
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      memory_store:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: memory_store
    http:
      endpoint: 0.0.0.0:16686

  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: memory_store
```

Trong ví dụ:

- `remote_sampling` bật Remote Sampling API.
- `file.path` chỉ đến file JSON chứa chiến lược theo service.
- `service.extensions` phải liệt kê `remote_sampling`.
- OTLP receiver vẫn dùng 4317/4318 để nhận span.
- Storage memory chỉ phục vụ local development; production cần backend bền vững.

Jaeger v2 có thể cấu hình HTTP/gRPC sampling endpoint qua extension. Nếu không chỉ định endpoint khác, các cổng mặc định là 5778 và 5779. Khi triển khai, cần xác nhận binary có component `remote_sampling` và kiểm tra log khởi động để biết endpoint đã được bind thành công.

### Hành vi khi không có file chiến lược

Nếu không cấu hình chiến lược remote sampling, Jaeger trả về chính sách probabilistic mặc định với xác suất 0.001, tương đương 0,1%, cho tất cả service. Không nên nhầm điều này với mặc định sampler của mọi OpenTelemetry SDK. Khi SDK đã được cấu hình dùng JaegerRemoteSampler, nó sẽ lấy chính sách từ backend và áp dụng fallback theo cấu hình sampler nếu không thể lấy policy.

Trong môi trường thử nghiệm, hãy cấu hình rõ `default_strategy` để tránh một tỷ lệ rất thấp làm người học tưởng rằng exporter bị lỗi.

## 5. Định nghĩa chiến lược file-based

File chiến lược mô tả chính sách sampling mặc định, chính sách theo service và ngoại lệ theo operation. Jaeger tự động reload file khi nội dung thay đổi, giúp cập nhật policy mà không cần sửa từng ứng dụng.

Ví dụ `sampling-strategies.json`:

```json
{
  "service_strategies": [
    {
      "service": "checkout",
      "type": "probabilistic",
      "param": 0.25,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 1.0
        },
        {
          "operation": "GET /health",
          "type": "probabilistic",
          "param": 0.0
        }
      ]
    },
    {
      "service": "payment",
      "type": "ratelimiting",
      "param": 5
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.05,
    "operation_strategies": [
      {
        "operation": "GET /health",
        "type": "probabilistic",
        "param": 0.0
      },
      {
        "operation": "GET /metrics",
        "type": "probabilistic",
        "param": 0.0
      }
    ]
  }
}
```

Giải thích:

- `service_strategies` chứa chính sách riêng cho từng service.
- `service` phải khớp với service name mà SDK gửi trong yêu cầu lấy sampling policy.
- `type` xác định sampler: `probabilistic` hoặc `ratelimiting`.
- `param` của probabilistic là xác suất trong khoảng 0 đến 1.
- `param` của ratelimiting là tốc độ trace tối đa theo giây.
- `operation_strategies` cho phép ghi đè theo tên operation/span.
- `default_strategy` áp dụng cho service không có mục riêng và có thể chứa operation strategy dùng chung.

Trong ví dụ:

- Service `checkout` lấy mẫu 25% tổng thể.
- Operation `POST /checkout` của checkout được lấy mẫu 100%.
- Operation `GET /health` của checkout bị tắt sampling.
- Service `payment` bị giới hạn khoảng 5 trace mỗi giây.
- Các service khác lấy mẫu 5%, trừ health và metrics endpoint có xác suất 0.

### Giới hạn của operation strategy

Jaeger remote sampling hỗ trợ hai loại strategy là probabilistic và ratelimiting ở cấp service. Tuy nhiên, `ratelimiting` không được hỗ trợ trong `operation_strategies`; strategy theo operation chỉ dùng probabilistic.

Operation name cần khớp với tên span mà SDK sử dụng. Nếu Java instrumentation đặt tên span là `POST /checkout` nhưng policy lại ghi `checkout.submit`, ngoại lệ có thể không được áp dụng. Hãy kiểm tra span name thực tế trong Jaeger trước khi cấu hình operation strategy.

### Cập nhật chính sách

Quy trình cập nhật file:

1. Lưu bản JSON mới vào file được extension tham chiếu.
2. Kiểm tra JSON hợp lệ và các service/operation có tên đúng.
3. Thay file theo cách atomic nếu hệ thống triển khai cho phép, tránh để Jaeger đọc file đang ghi dở.
4. Theo dõi log extension để xác nhận file được nạp lại.
5. Kiểm tra một SDK đã polling lại policy.
6. Gửi request kiểm thử và quan sát tỷ lệ trace trong khoảng thời gian đủ lớn.

Tỷ lệ xác suất là kỳ vọng thống kê, không bảo đảm chính xác từng nhóm nhỏ. Ví dụ xác suất 10% không có nghĩa cứ đúng 10 request thì một request được giữ; cần lượng request đủ lớn để quan sát xu hướng.

## 6. Probabilistic và rate-limiting sampler

### Probabilistic sampler

Probabilistic sampler quyết định ngẫu nhiên dựa trên xác suất cấu hình:

- `param: 1.0`: chọn gần như toàn bộ trace.
- `param: 0.5`: chọn trung bình khoảng một nửa.
- `param: 0.1`: chọn trung bình khoảng một phần mười.
- `param: 0.0`: không chọn trace mới theo operation đó.

Sampler này phù hợp khi muốn kiểm soát tỷ lệ dữ liệu theo service hoặc operation. Lưu ý xác suất được áp dụng cho trace mới tại điểm bắt đầu, không phải một tỷ lệ lọc span độc lập ở từng service.

### Rate-limiting sampler

Rate-limiting sampler dùng cơ chế leaky bucket để giới hạn tốc độ lấy mẫu. Ví dụ `param: 5` có nghĩa service được lấy mẫu khoảng 5 trace mỗi giây theo bộ giới hạn.

Sampler này hữu ích với service có lưu lượng lớn hoặc burst không đều, nơi một tỷ lệ cố định có thể tạo ra lượng trace biến động quá lớn. Tuy nhiên, rate limit không phải quota tuyệt đối cho từng phút hoặc từng giờ; cần hiểu cơ chế bucket và kiểm tra hành vi khi traffic tăng đột biến.

### Chọn loại sampler

| Nhu cầu | Chiến lược |
|---|---|
| Giữ tỷ lệ trace ổn định theo service | Probabilistic |
| Giới hạn số trace mỗi giây của service có lưu lượng cao | Rate limiting |
| Ưu tiên endpoint quan trọng | Operation-level probabilistic |
| Loại bỏ health check và metrics endpoint | Operation-level probabilistic với 0 |
| Điều chỉnh theo lưu lượng quan sát thực tế | Adaptive sampling |

Không dùng sampling để thay thế kiểm soát tải hoặc giới hạn tài nguyên. Nếu exporter hoặc storage đang quá tải, cần theo dõi throughput, queue, retry và năng lực backend cùng với sampling rate.

## 7. Adaptive sampling

File-based sampling yêu cầu người vận hành đặt tỷ lệ. Adaptive sampling tự quan sát lưu lượng và tính xác suất cho từng cặp service/endpoint để hướng tới mục tiêu số trace mỗi giây.

Ví dụ mục tiêu là thu thập khoảng 10 trace/giây cho mỗi endpoint. Khi service mới xuất hiện, Jaeger dùng `initial_sampling_probability` trong giai đoạn đầu. Sau khi thu thập đủ dữ liệu, adaptive sampling processor tính xác suất mới dựa trên traffic thực tế.

Adaptive sampling có hai phần:

- `adaptive_sampling` processor quan sát span và tính xác suất sampling.
- `remote_sampling` extension phục vụ chính sách đã tính cho SDK qua Remote Sampling API.

Adaptive sampling cần một `sampling_store` để lưu dữ liệu traffic và xác suất đã tính. Các backend được Jaeger v2.23 hỗ trợ gồm memory cho all-in-one, Cassandra, Badger, Elasticsearch và OpenSearch.

Ví dụ khung cấu hình extension:

```yaml
extensions:
  remote_sampling:
    adaptive:
      sampling_store: sampling_backend
      initial_sampling_probability: 0.1
```

Đây là phần cấu hình extension minh họa; cấu hình hoàn chỉnh cần khai báo sampling backend, adaptive sampling processor và pipeline tương ứng theo ví dụ của phiên bản Jaeger đang chạy.

Adaptive sampling không có nghĩa mọi trace lỗi sẽ được giữ. Nó điều chỉnh xác suất theo lưu lượng service/endpoint; nếu cần ưu tiên trace lỗi dựa trên kết quả hoàn chỉnh, hãy đánh giá tail sampling ở collector. Hai chiến lược giải quyết mục tiêu khác nhau.

## 8. OpenTelemetry Java JaegerRemoteSampler

OpenTelemetry Java cung cấp extension `JaegerRemoteSampler` để sử dụng Jaeger Remote Sampling protocol. Đây là lựa chọn cho Java SDK cần nhận chính sách tập trung từ Jaeger v2.

Artifact:

```xml
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-sdk-extension-jaeger-remote-sampler</artifactId>
</dependency>
```

Nên quản lý version qua OpenTelemetry BOM để extension và SDK cùng phiên bản tương thích.

### Cấu hình qua environment variables

Ví dụ Java application dùng gRPC remote sampling:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317

export OTEL_TRACES_SAMPLER=parentbased_jaeger_remote
export OTEL_TRACES_SAMPLER_ARG=endpoint=http://jaeger:5779,pollingIntervalMs=5000,initialSamplingRate=0.1

java -jar checkout.jar
```

Ý nghĩa:

- `OTEL_SERVICE_NAME` xác định service name dùng khi lấy chính sách.
- `OTEL_TRACES_EXPORTER=otlp` bật exporter trace.
- `OTEL_EXPORTER_OTLP_ENDPOINT` trỏ đến OTLP receiver của Jaeger.
- `OTEL_TRACES_SAMPLER=parentbased_jaeger_remote` chọn sampler có root là JaegerRemoteSampler và tôn trọng quyết định sampling của parent.
- `endpoint` trong sampler arg trỏ đến gRPC Remote Sampling API, không phải OTLP receiver.
- `pollingIntervalMs=5000` yêu cầu cập nhật chính sách mỗi 5 giây.
- `initialSamplingRate=0.1` là xác suất dự phòng khi sampler chưa lấy được policy thành công.

Nếu dùng sampler `jaeger_remote` trực tiếp, root sampling policy đến từ JaegerRemoteSampler. Trong hệ thống nhiều service, biến thể `parentbased_jaeger_remote` thường phù hợp hơn vì service downstream tiếp tục tôn trọng sampled decision đã truyền từ parent.

### Cấu hình bằng system properties

Các system properties tương ứng:

```bash
java \
  -Dotel.service.name=checkout \
  -Dotel.traces.exporter=otlp \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.exporter.otlp.endpoint=http://jaeger:4317 \
  -Dotel.traces.sampler=parentbased_jaeger_remote \
  -Dotel.traces.sampler.arg=endpoint=http://jaeger:5779,pollingIntervalMs=5000,initialSamplingRate=0.1 \
  -jar checkout.jar
```

Nếu Java application dùng SDK tự cấu hình bằng mã nguồn, cần đăng ký extension sampler trong quá trình tạo SDK. Nếu dùng Java agent, xác nhận agent distribution đã nạp extension Jaeger Remote Sampler tương thích; không mặc định mọi bản agent đều đóng gói sẵn module này.

### Endpoint và fallback

`endpoint` phải có scheme, hostname và port của gRPC sampling server. Trong môi trường plaintext nội bộ có thể dùng `http://`; khi Jaeger bật TLS, dùng scheme và trust configuration phù hợp với endpoint đó.

`initialSamplingRate` nằm trong khoảng 0 đến 1. Nó được dùng khi sampler không thể lấy policy từ backend trước lần lấy thành công đầu tiên. Sau khi nhận policy thành công, sampler áp dụng policy từ xa cho đến khi có cập nhật mới. Không nên đặt fallback bằng 0 nếu ứng dụng cần tiếp tục thu thập trace trong lúc sampling server tạm thời không khả dụng.

## 9. SDK nào hỗ trợ giao thức Jaeger?

Cần phân biệt ba khái niệm:

1. **Jaeger Remote Sampling protocol:** API lấy chính sách qua HTTP/gRPC.
2. **Jaeger trace ingestion protocol:** định dạng cũ như Thrift hoặc Jaeger Protobuf dùng để gửi span.
3. **OTLP:** giao thức chuẩn OpenTelemetry để gửi span đến Jaeger v2.

Một SDK có thể hỗ trợ remote sampling mà gửi trace bằng OTLP. Nó không cần gửi span bằng giao thức Jaeger cũ.

| SDK / client | Remote sampling Jaeger | Cách gửi trace khuyến nghị |
|---|---|---|
| OpenTelemetry Java SDK có JaegerRemoteSampler extension | Có, qua Jaeger Remote Sampling gRPC protocol | OTLP |
| OpenTelemetry Java SDK không có extension sampler | Không có JaegerRemoteSampler cho đến khi bổ sung module tương thích | OTLP với sampler được hỗ trợ |
| OpenTelemetry Java Agent | Phụ thuộc agent distribution và extension được nạp | OTLP |
| OpenTelemetry SDK các ngôn ngữ khác | Phụ thuộc ngôn ngữ, phiên bản và extension; không mặc định có | OTLP |
| Jaeger client SDK nguyên bản | Có trong các client cũ có remote sampler tương ứng; client đã retired | Lập kế hoạch chuyển sang OpenTelemetry SDK |

Tài liệu migration của Jaeger liệt kê Jaeger client libraries đã retired và khuyến nghị OpenTelemetry SDK cho ứng dụng mới. Tài liệu cũng ghi nhận hỗ trợ remote sampler khác nhau giữa các ngôn ngữ; không nên giả định Python, Node.js, Go hoặc .NET đều có cùng khả năng chỉ vì Java có extension.

### Java Remote Sampler và Jaeger protocol

OpenTelemetry Java JaegerRemoteSampler dùng Jaeger sampling protocol qua gRPC. Artifact extension cần có trong classpath của SDK. Cấu hình sampler có thể được cung cấp bằng environment variables hoặc system properties theo OpenTelemetry SDK configuration.

Điều này khác với việc dùng Java agent và chỉ đặt `OTEL_TRACES_SAMPLER=jaeger_remote`: nếu class sampler không được nạp, cấu hình sẽ báo lỗi hoặc không tạo được sampler như mong đợi. Hãy xác minh dependency/extension và đọc log khởi tạo SDK.

### Jaeger clients nguyên bản

Jaeger clients cũ từng cung cấp remote controlled sampler và các cơ chế propagation riêng. Các client này đã được retired từ năm 2022. Chúng vẫn có thể hoạt động trong hệ thống cũ nhưng không nên là lựa chọn cho service mới.

Với ứng dụng đang dùng OpenTracing, có thể chuyển dần sang OpenTelemetry SDK và OpenTracing shim/bridge phù hợp. Sau khi chuyển, ưu tiên W3C Trace Context để truyền context và OTLP để gửi span. Remote sampling có thể được giữ nếu SDK và phiên bản extension hỗ trợ Jaeger protocol.

## 10. OpenTelemetry Collector làm sampling proxy

OpenTelemetry Collector hỗ trợ Jaeger Remote Sampling protocol. Collector có thể:

- Phục vụ cấu hình sampling tĩnh từ file.
- Chuyển tiếp yêu cầu đến Jaeger backend.
- Đóng vai trò sampling endpoint gần ứng dụng để đơn giản hóa cấu hình mạng.
- Tập trung policy ở gateway hoặc proxy tùy kiến trúc.

Một kiến trúc sidecar/agent:

```mermaid
flowchart LR
    A["Java application"] --> B["Local OTel Collector"]
    B -->|Remote Sampling API| C["Jaeger v2"]
    A -->|OTLP spans| B
    B -->|OTLP| C
    C --> D["Storage"]
```

Khi dùng sidecar, ứng dụng có thể trỏ cả sampling endpoint và trace export endpoint đến localhost của collector. Collector nhận yêu cầu lấy sampling policy rồi phục vụ hoặc proxy đến Jaeger. Cách này giúp ứng dụng không cần biết địa chỉ Jaeger backend trong cluster.

Một gateway tập trung có thể phù hợp khi cần quản lý nhiều service hoặc tích hợp adaptive sampling. Tuy nhiên, cần cân nhắc tính sẵn sàng, độ trễ polling, cache policy và khả năng chịu tải của sampling service.

Không phải mọi OpenTelemetry Collector distribution đều chứa Jaeger Remote Sampling Extension. Kiểm tra danh sách component của distribution và phiên bản thực tế trước khi triển khai.

## 11. Triển khai remote sampling trên Kubernetes

Remote sampling endpoint cần được truy cập từ các application pod. Trong Kubernetes, có thể dùng một Service nội bộ mở cả hai cổng sampling:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger
  namespace: observability
spec:
  selector:
    app: jaeger
  ports:
    - name: sampling-http
      port: 5778
      targetPort: 5778
      protocol: TCP
    - name: sampling-grpc
      port: 5779
      targetPort: 5779
      protocol: TCP
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
  type: ClusterIP
```

Java service trong namespace ứng dụng có thể cấu hình:

```yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://jaeger.observability.svc.cluster.local:4317
  - name: OTEL_TRACES_SAMPLER
    value: parentbased_jaeger_remote
  - name: OTEL_TRACES_SAMPLER_ARG
    value: endpoint=http://jaeger.observability.svc.cluster.local:5779,pollingIntervalMs=5000,initialSamplingRate=0.1
```

Service name `jaeger`, namespace `observability` và label selector là ví dụ. Thay bằng tên Service/namespace thật của cluster. Cần bảo đảm:

- Jaeger bật `remote_sampling` extension.
- Service có EndpointSlice trỏ đến pod sẵn sàng.
- NetworkPolicy cho phép Java pod kết nối cổng 5779 hoặc 5778.
- Receiver OTLP được mở và có thể truy cập ở 4317/4318.
- TLS, mTLS hoặc service mesh được cấu hình nhất quán nếu kết nối cần bảo vệ.
- Sampling endpoint chỉ được mở trong phạm vi mạng cần thiết; không phơi bày không kiểm soát ra Internet.

Nếu Jaeger chạy nhiều replica, các replica cần phục vụ cùng một chính sách sampling nhất quán. Với file-based policy, mount cùng file/config version cho mọi replica hoặc triển khai cơ chế phân phối file đồng bộ. Nếu mỗi replica dùng policy khác nhau, các SDK có thể nhận tỷ lệ khác nhau tùy lần polling.

## 12. Bảo mật và vận hành sampling endpoint

Remote Sampling API thường chỉ đọc policy, nhưng vẫn là một endpoint nội bộ có thể tiết lộ tên service, operation và tỷ lệ sampling. Hãy giới hạn truy cập theo network và danh tính ứng dụng.

Các biện pháp nên có:

- Chỉ cho phép application/collector cần thiết truy cập cổng 5778/5779.
- Dùng TLS hoặc mTLS khi traffic đi qua mạng không tin cậy hoặc qua nhiều vùng bảo mật.
- Không mở sampling API công khai nếu không có yêu cầu rõ ràng.
- Quản lý file chiến lược trong Git với review và kiểm soát quyền.
- Không đưa dữ liệu nhạy cảm vào tên operation hoặc tên service.
- Theo dõi thay đổi policy và người phê duyệt.
- Có default/fallback sampling hợp lý khi backend tạm thời không truy cập được.
- Kiểm thử thay đổi policy trước khi áp dụng cho toàn bộ service.

Sampling policy ảnh hưởng trực tiếp đến khả năng quan sát sự cố. Tỷ lệ quá thấp có thể làm mất mẫu cần điều tra; tỷ lệ quá cao có thể làm tăng chi phí và tải storage. Chính sách nên dựa trên lưu lượng, mức độ quan trọng của service, SLO và nhu cầu điều tra.

## 13. Chẩn đoán remote sampling

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| SDK không lấy được policy | Sampling extension chưa bật hoặc endpoint sai | Kiểm tra `service.extensions`, cổng 5778/5779 và log Jaeger |
| HTTP trả 404 | Sai path hoặc dùng endpoint v1 | Dùng `/sampling?service=...` trên cổng 5778 của Jaeger v2 |
| gRPC UNAVAILABLE | DNS, port, TLS hoặc HTTP/2 lỗi | Kiểm tra SamplingManager ở 5779 và đường mạng từ pod Java |
| Policy luôn dùng fallback | SDK chưa lấy policy thành công | Kiểm tra endpoint sampler, service name, log SDK và quyền mạng |
| Tỷ lệ sampling thấp bất thường | File thiếu service strategy, default strategy thấp hoặc không có cấu hình | Kiểm tra `service_strategies`, `default_strategy` và giá trị param |
| Operation policy không áp dụng | Operation name không khớp span name | Mở trace/SDK log và so sánh tên operation thực tế |
| Service có policy nhưng không có trace | SDK sampler đã chọn nhưng exporter/OTLP lỗi | Kiểm tra riêng exporter endpoint 4317/4318 |
| Service downstream có quyết định khác | Không dùng parent-based sampler hoặc propagation bị đứt | Dùng `parentbased_jaeger_remote` và kiểm tra trace context |
| Thay file nhưng SDK không đổi policy | File chưa được reload hoặc SDK chưa polling lại | Kiểm tra log extension và polling interval |
| Java báo sampler không tồn tại | Thiếu Jaeger remote sampler extension hoặc version không tương thích | Kiểm tra dependency và log khởi tạo SDK |

### Quy trình điều tra

**Bước 1 — Xác nhận SDK có hỗ trợ sampler.** Với Java, kiểm tra artifact `opentelemetry-sdk-extension-jaeger-remote-sampler` và cấu hình sampler. Nếu dùng agent, xác nhận extension đã được nạp.

**Bước 2 — Xác nhận service name.** So sánh `OTEL_SERVICE_NAME` với trường `service` trong JSON. Sai tên khiến SDK nhận default policy thay vì service policy mong đợi.

**Bước 3 — Kiểm tra sampling endpoint.** Thử HTTP `GET /sampling?service=checkout` trên 5778 hoặc kiểm tra gRPC SamplingManager trên 5779. Thực hiện từ đúng network namespace của application.

**Bước 4 — Kiểm tra file strategy.** Xác nhận JSON hợp lệ, service strategy và default strategy đúng. Đối chiếu operation name với span name thực tế.

**Bước 5 — Kiểm tra polling và fallback.** Đọc `pollingIntervalMs`, `initialSamplingRate` và log sampler. Nếu endpoint chưa thể truy cập lần đầu, SDK có thể tiếp tục dùng fallback.

**Bước 6 — Kiểm tra parent-based behavior.** Xác nhận downstream service tôn trọng sampled decision của parent và trace context được truyền qua HTTP/gRPC/message broker.

**Bước 7 — Kiểm tra export riêng.** Nếu SDK quyết định sampled nhưng Jaeger không có trace, kiểm tra OTLP exporter, receiver, processor, storage và Query. Sampling endpoint không ghi span thay cho exporter.

## 14. Bài thực hành: điều khiển sampling cho service checkout

Mục tiêu: đặt chính sách 100% cho operation thanh toán thử nghiệm, 10% cho các operation còn lại và tắt sampling cho health check.

**Bước 1 — Tạo file chiến lược.**

```json
{
  "service_strategies": [
    {
      "service": "checkout",
      "type": "probabilistic",
      "param": 0.1,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 1.0
        },
        {
          "operation": "GET /health",
          "type": "probabilistic",
          "param": 0.0
        }
      ]
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.05
  }
}
```

**Bước 2 — Bật remote_sampling.** Tham chiếu file trong Jaeger v2 extension và đưa `remote_sampling` vào `service.extensions`.

**Bước 3 — Kiểm tra HTTP API.**

```bash
curl "http://localhost:5778/sampling?service=checkout"
```

Đảm bảo response trả về strategy cho service `checkout`.

**Bước 4 — Cấu hình Java SDK.**

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_TRACES_SAMPLER=parentbased_jaeger_remote
export OTEL_TRACES_SAMPLER_ARG=endpoint=http://localhost:5779,pollingIntervalMs=5000,initialSamplingRate=0.1
```

Khởi chạy ứng dụng Java đã có JaegerRemoteSampler extension.

**Bước 5 — Gửi request.** Gửi nhiều request đến `POST /checkout`, các endpoint thông thường và `GET /health`. Dùng khoảng thời gian đủ dài để quan sát xu hướng.

**Bước 6 — Đối chiếu kết quả.** Trong Jaeger UI, lọc service `checkout`, so sánh số trace theo operation. Operation checkout được chọn với xác suất 100%, operation thường khoảng 10%, health check 0% theo chính sách.

**Bước 7 — Thay policy.** Đổi service sampling rate từ 0.1 thành 0.2, lưu file và chờ Jaeger reload cùng SDK polling. Gửi thêm request để xác nhận policy mới.

Kết quả mong đợi: bạn phân biệt được nơi định nghĩa policy, nơi SDK lấy policy, nơi SDK quyết định sampling và nơi exporter gửi trace.

## 15. Checklist triển khai

- [ ] Jaeger v2 bật `remote_sampling` extension.
- [ ] Sampling HTTP/gRPC endpoint được bind và publish đúng cổng.
- [ ] SDK hỗ trợ Jaeger Remote Sampling protocol.
- [ ] Java SDK có JaegerRemoteSampler extension tương thích.
- [ ] Service name trong SDK khớp với strategy file.
- [ ] Operation strategy khớp span name thực tế.
- [ ] Probabilistic param nằm trong khoảng 0 đến 1.
- [ ] Rate-limiting chỉ dùng ở service strategy, không dùng trong operation strategy.
- [ ] Có default strategy rõ ràng; không vô tình dựa vào mặc định 0.1%.
- [ ] Polling interval và initial sampling rate phù hợp.
- [ ] Dùng parent-based sampler khi cần downstream tôn trọng quyết định của parent.
- [ ] Sampling API và OTLP trace ingestion được cấu hình tách biệt.
- [ ] Endpoint mạng và TLS được kiểm tra từ application pod.
- [ ] File policy được review, version hóa và phân phối nhất quán đến các replica.
- [ ] Có kiểm thử thay đổi policy và theo dõi tỷ lệ trace sau rollout.
- [ ] Có hướng xử lý khi sampling backend tạm thời không truy cập được.

## Kết luận

Remote sampling của Jaeger v2 là cơ chế head-based sampling có quản lý tập trung. Jaeger phục vụ chính sách qua HTTP 5778 hoặc gRPC 5779; SDK tương thích lấy policy định kỳ rồi quyết định trace nào được ghi. OpenTelemetry Java hỗ trợ JaegerRemoteSampler qua extension riêng và có thể gửi span độc lập đến Jaeger bằng OTLP 4317/4318. Cần phân biệt rõ hai endpoint, xác minh khả năng hỗ trợ của từng SDK, đặt service/operation strategy chính xác và theo dõi fallback khi sampling service không khả dụng.

## Tài liệu tham khảo

- [Jaeger v2.23 — Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2.23 — APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger — Migration to OpenTelemetry SDK](https://www.jaegertracing.io/sdk-migration/)
- [OpenTelemetry Java — Configure the SDK](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry — Trace SDK Specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/)
- [OpenTelemetry — SDK Environment Variable Specification](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)
