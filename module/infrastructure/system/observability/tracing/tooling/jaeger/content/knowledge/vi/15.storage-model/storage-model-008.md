# Mở rộng backend qua gRPC Remote Storage API

## Mục tiêu

Jaeger v2 có các storage backend được tích hợp sẵn, nhưng một tổ chức có thể cần lưu trace vào hệ thống dữ liệu riêng: database nội bộ, nền tảng lưu trữ đã chuẩn hóa, dịch vụ dữ liệu dùng chung hoặc một backend chuyên biệt chưa được Jaeger hỗ trợ trực tiếp. **gRPC Remote Storage API v2** cung cấp hợp đồng để triển khai backend như một gRPC service độc lập và kết nối nó với Jaeger.

Remote Storage API tạo ranh giới rõ giữa Jaeger và hệ thống lưu trữ. Jaeger tiếp tục tiếp nhận span qua OpenTelemetry/OTLP, chạy traces pipeline và dùng storage exporter để ghi dữ liệu. Khi người dùng tìm trace hoặc xem dependency graph, Jaeger Query gọi các dịch vụ đọc của remote backend. Backend từ xa chịu trách nhiệm lưu trữ bền vững, lập chỉ mục, truy vấn và trả dữ liệu theo hợp đồng.

Sau bài học, bạn có thể:

- Giải thích lý do dùng Remote Storage API thay vì sửa trực tiếp Jaeger.
- Phân biệt đường ghi trace với đường đọc trace và dependency.
- Mô tả vai trò của `TraceService`, `TraceReader` và `DependencyReader`.
- Cấu hình Jaeger v2 dùng backend `grpc` với endpoint đọc và ghi.
- Thiết kế remote storage service có persistence, indexing, retention và bảo mật.
- Triển khai kết nối gRPC trong Docker/Kubernetes và chẩn đoán lỗi.
- Kiểm chứng khả năng tương thích bằng các bài kiểm tra storage integration.

## Khi nào cần Remote Storage API?

Remote Storage API phù hợp khi backend cần tích hợp không có sẵn trong Jaeger distribution, nhưng nhóm vận hành vẫn muốn dùng Jaeger làm hệ thống ingest, query và UI. Ví dụ:

- Tổ chức đã có một nền tảng dữ liệu nội bộ với yêu cầu quản trị và phân quyền riêng.
- Một hệ thống lưu trữ chuyên biệt cần adapter để tiếp nhận và truy vấn trace.
- Nhiều ứng dụng quan sát cần dùng chung một dịch vụ storage do nhóm nền tảng vận hành.
- Cần tách vòng đời triển khai Jaeger khỏi vòng đời database hoặc storage service.

Không nên triển khai remote backend chỉ để thêm một lớp mạng nếu storage backend tích hợp sẵn đã đáp ứng yêu cầu. Remote service làm tăng số thành phần cần vận hành, thêm một hop gRPC, thêm hợp đồng tương thích và thêm một điểm có thể lỗi. Hãy dùng nó khi lợi ích về tích hợp, quản trị hoặc khả năng mở rộng đủ lớn.

Jaeger v2 hỗ trợ các backend tích hợp sẵn như Cassandra, Elasticsearch và OpenSearch; một số backend khác có thể có trạng thái hỗ trợ hoặc maturity khác nhau theo phiên bản. Remote Storage API mở rộng hệ sinh thái cho backend tùy chỉnh. Đây là cơ chế tích hợp storage, không phải một định dạng ingest thay thế OTLP và cũng không phải API Query công khai cho ứng dụng.

## Kiến trúc tổng thể

Remote storage thường có hai luồng độc lập: ghi span và đọc dữ liệu. Jaeger dùng gRPC client để gọi remote service. Backend có thể triển khai reader và writer trên cùng tiến trình hoặc tách thành các endpoint khác nhau.

```mermaid
flowchart LR
    A[Ứng dụng OpenTelemetry] -->|OTLP gRPC/HTTP| B[Jaeger v2 traces pipeline]
    B --> C[jaeger_storage_exporter]
    C -->|gRPC write| D[TraceService]
    D --> E[(Custom storage)]
    F[Jaeger Query] --> G[jaeger_storage extension]
    G -->|gRPC read| H[TraceReader]
    G -->|gRPC dependencies| I[DependencyReader]
    H --> E
    I --> E
    F --> J[Jaeger UI / Query API]
```

Đường ghi:

1. Ứng dụng instrument bằng OpenTelemetry và export span qua OTLP.
2. Jaeger OTLP receiver nhận span và chuyển vào traces pipeline.
3. Processor xử lý dữ liệu theo cấu hình.
4. `jaeger_storage_exporter` gửi dữ liệu tới remote writer qua gRPC.
5. `TraceService` của backend xác thực request, ghi dữ liệu và trả kết quả theo hợp đồng.

Đường đọc:

1. Người dùng tìm trace hoặc mở một Trace ID trong Jaeger UI.
2. Jaeger Query yêu cầu dữ liệu từ storage extension.
3. Storage extension gọi `TraceReader` để tìm và đọc trace.
4. Khi cần service dependency graph, Jaeger gọi `DependencyReader`.
5. Backend truy vấn index/storage và trả kết quả cho Jaeger Query.

Tách hai luồng giúp mở rộng reader và writer theo tải riêng. Tuy nhiên, chúng phải cùng nhìn thấy dữ liệu nhất quán: trace vừa được ghi cần xuất hiện trong truy vấn theo mức consistency mà hệ thống cam kết.

## Các dịch vụ trong gRPC Remote Storage API v2

Remote Storage API v2 định nghĩa các gRPC service mà Jaeger cần để sử dụng backend tùy chỉnh.

| Service | Vai trò | Thành phần Jaeger sử dụng |
|---|---|---|
| `TraceService` | Nhận trace data để ghi vào storage | `jaeger_storage_exporter` qua writer endpoint |
| `TraceReader` | Tìm kiếm và đọc trace đã lưu | Jaeger storage extension/Query |
| `DependencyReader` | Đọc quan hệ caller/callee giữa các service | Jaeger Query khi tạo dependency graph |

`TraceService` có thể chạy trên endpoint/port riêng. Cách tách endpoint đọc và ghi giúp đặt policy mạng, capacity và autoscaling riêng cho từng workload. Một triển khai đơn giản có thể phục vụ cả ba service trên cùng một gRPC server; một triển khai lớn hơn có thể tách writer và reader thành các deployment riêng.

### TraceService — đường ghi

TraceService nhận dữ liệu trace từ Jaeger. Backend cần chuyển dữ liệu sang schema nội bộ và lưu các thông tin cần thiết để truy vấn lại. Một triển khai tốt phải xử lý:

- Trace ID, Span ID và Parent Span ID.
- Thời điểm bắt đầu, thời điểm kết thúc và duration.
- Service/resource attributes và instrumentation scope.
- Span name, span kind, status, attributes và events.
- Span links và các metadata cần thiết cho điều tra.
- Dữ liệu cần cho tìm kiếm theo service, operation, thời gian và tags.

Không chỉ lưu payload thô rồi bỏ qua index nếu Query API cần lọc theo service hoặc thời gian. Backend phải thiết kế schema và index đáp ứng các truy vấn mà Jaeger yêu cầu. Nếu chuyển đổi hoặc chuẩn hóa dữ liệu, cần bảo toàn ngữ nghĩa span và tránh làm mất attributes quan trọng.

Ghi dữ liệu nên có tính idempotent phù hợp với retry. Khi client không nhận được response do network timeout, nó có thể không biết server đã commit hay chưa. Nếu retry tạo bản ghi trùng hoặc làm tăng count không đúng, kết quả truy vấn và dependency data có thể sai. Dùng định danh span ổn định (Trace ID + Span ID) và chiến lược upsert/dedup phù hợp với storage model.

### TraceReader — đường truy vấn

TraceReader cho phép Jaeger đọc dữ liệu đã lưu. Query cần tìm trace theo Trace ID và có thể tìm theo các điều kiện như service, operation, thời gian, duration hoặc tags tùy khả năng của API và backend.

Backend phải trả kết quả đúng cấu trúc mà Jaeger mong đợi, giữ quan hệ parent-child và các trường span. Những điểm cần thiết kế:

- Index theo Trace ID để mở trực tiếp một trace.
- Index theo service và thời gian để tìm trace trong time range.
- Khả năng tìm operation và attributes/tags được hỗ trợ.
- Phân trang hoặc giới hạn kết quả để tránh truy vấn quá lớn.
- Timeout, cancellation và giới hạn tài nguyên cho truy vấn đắt.
- Sắp xếp kết quả và xử lý trace có nhiều span.

Nếu backend chỉ lưu span nhưng không cung cấp truy vấn đủ hiệu quả, Jaeger UI có thể tải trace chậm hoặc Search trả về không đầy đủ. Query performance là một phần của hợp đồng vận hành, không chỉ là vấn đề tối ưu database sau này.

### DependencyReader — quan hệ service

DependencyReader cung cấp dữ liệu để Jaeger hiển thị quan hệ caller/callee. Backend có thể tính toán dependency từ span client/server, lưu aggregate theo khoảng thời gian và trả dữ liệu theo query được yêu cầu.

Hãy thống nhất cách xác định caller, callee, service name và khoảng thời gian. Nếu backend dùng client span để suy ra dependency nhưng thiếu server span, hoặc ngược lại, graph có thể không đầy đủ. Nếu một trace bị sampling hoặc filter, dependency count phản ánh dữ liệu được quan sát chứ không nhất thiết là toàn bộ traffic thực.

Dependency data có thể được tính trước để query nhanh hoặc tính khi đọc tùy kiến trúc. Nếu tính trước, cần xử lý dữ liệu đến trễ, retry, duplicate span và retention đồng bộ với trace storage. Nếu tính khi đọc, cần đảm bảo query không gây tải quá lớn lên backend.

## Cấu hình Jaeger v2 kết nối remote storage

Jaeger cấu hình remote storage bằng storage type `grpc` và địa chỉ remote gRPC server. Phần storage extension khai báo backend; Query tham chiếu backend đó cho trace reads; storage exporter tham chiếu cùng backend cho trace writes.

Ví dụ cấu trúc:

```yaml
extensions:
  jaeger_storage:
    backends:
      custom_remote:
        grpc:
          endpoint: remote-storage:17271
          tls:
            insecure: true
          writer:
            endpoint: remote-storage:4316
            tls:
              insecure: true

  jaeger_query:
    storage:
      traces: custom_remote
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

exporters:
  jaeger_storage_exporter:
    trace_storage: custom_remote

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]
```

Các giá trị `remote-storage`, `17271` và `4316` là ví dụ. Endpoint chính trong `grpc` được dùng cho các thao tác đọc như TraceReader và DependencyReader. `writer.endpoint` chỉ định nơi Jaeger storage exporter gửi trace data tới TraceService; writer có thể chạy trên port khác. Nếu backend phục vụ cả read và write trên cùng port, cấu hình endpoint theo yêu cầu của remote storage service và phiên bản Jaeger đang dùng.

`insecure: true` chỉ phù hợp với môi trường local/test được bảo vệ. Trong production, cấu hình TLS và xác thực certificate theo chính sách nội bộ; không mở gRPC storage endpoint ra Internet. Đảm bảo Jaeger có thể phân giải DNS, kết nối đúng port và xác minh danh tính server.

### Ý nghĩa các phần cấu hình

- `jaeger_storage.backends.custom_remote.grpc.endpoint`: địa chỉ gRPC remote storage cho các thao tác đọc.
- `grpc.writer.endpoint`: địa chỉ gRPC của TraceService để ghi span; có thể tách port/host.
- `tls`: cấu hình bảo mật kết nối gRPC theo TLS settings của component.
- `jaeger_query.storage.traces`: tên backend Query dùng để đọc trace.
- `jaeger_storage_exporter.trace_storage`: tên backend exporter dùng để ghi trace.
- `service.extensions`: bật storage và query extensions.
- `service.pipelines.traces`: nối OTLP receiver với Jaeger storage exporter.

Tên backend phải khớp chính xác giữa phần khai báo, Query và exporter. Nếu Query trỏ tới một backend khác với exporter, trace có thể được ghi ở một nơi nhưng tìm ở nơi khác.

## Triển khai remote storage service

Một remote storage service cần được triển khai như một dịch vụ nền tảng có vòng đời độc lập. Trước khi nối với Jaeger, xác định rõ:

1. **API contract:** dùng Remote Storage API v2 IDL/protobuf đúng phiên bản; implement các service cần thiết.
2. **Storage schema:** lưu span, trace metadata, index và dependency data.
3. **Read/write endpoint:** quyết định cùng port hay tách endpoint, định nghĩa network policy.
4. **Consistency:** xác định khi nào một write được xem là thành công và khi nào dữ liệu đọc được.
5. **Retention:** xác định TTL cho trace, index và dependency aggregates.
6. **Capacity:** ước lượng ingest rate, query concurrency, storage growth và compaction.
7. **Security:** TLS/mTLS, authentication, authorization, secret management và audit.
8. **Operations:** health/readiness, metrics, logs, backup, restore và upgrade strategy.

### Tổ chức dữ liệu

Một trace gồm nhiều span có cùng Trace ID. Backend có thể lưu span thành bản ghi riêng và index Trace ID để truy xuất cả trace. Các truy vấn Search thường cần index theo service, operation, thời gian và tags. Cần cân bằng giữa tốc độ ingest, tốc độ query và chi phí index.

Một thiết kế tham khảo có thể tách:

- Bảng/collection span chính chứa payload chuẩn hóa.
- Index Trace ID và Span ID phục vụ truy xuất trace.
- Index service + start time + operation phục vụ Search.
- Index một tập tag/attribute được chọn để hỗ trợ filter.
- Bảng/collection dependency aggregate theo caller, callee và time bucket.

Đây là gợi ý về logical model, không phải schema bắt buộc của API. Chọn kiểu dữ liệu phù hợp với backend. Không index mọi attribute một cách vô điều kiện; dynamic attributes có thể làm index phình lớn và tăng write amplification.

### Idempotency và duplicate writes

Exporter hoặc mạng có thể retry khi không nhận được phản hồi. Backend nên dùng khóa ổn định cho mỗi span và đảm bảo ghi lặp không tạo nhiều bản sao logic. Nếu storage hỗ trợ upsert theo `(trace_id, span_id)`, có thể dùng nó để cập nhật hoặc bỏ qua duplicate theo chính sách. Nếu cùng một span có payload khác nhau trong lần retry, cần quy định cách xử lý và quan sát bất thường.

### Consistency giữa ghi và đọc

Sau khi TraceService trả thành công, Query có thể được gọi ngay để đọc trace. Nếu backend dùng eventual consistency, trace có thể chưa xuất hiện trong một khoảng thời gian. Điều này cần được ghi rõ trong SLA và kiểm thử. Với luồng điều tra near-real-time, độ trễ từ write acknowledgement tới query visibility cần được đo.

## Bảo mật và mạng

Remote storage thường chứa dữ liệu nhạy cảm về kiến trúc, tên service, route, database operation và attributes nghiệp vụ. Bảo vệ kết nối và dữ liệu ở cả hai chiều:

- Chỉ cho phép Jaeger kết nối tới gRPC reader/writer endpoint.
- Dùng TLS; cân nhắc mTLS để xác thực cả client và server.
- Quản lý certificate và secret bằng hệ thống secret manager hoặc Kubernetes Secret có kiểm soát.
- Dùng network policy giới hạn traffic giữa Jaeger và remote storage.
- Không log payload span đầy đủ hoặc thông tin nhạy cảm ở mức debug trong production.
- Mã hóa dữ liệu at rest và bảo vệ backup.
- Phân quyền truy cập storage service theo workload identity nếu nền tảng hỗ trợ.
- Có audit cho thao tác đọc/xóa hoặc truy cập dữ liệu trace có giới hạn.

Trong Kubernetes, endpoint có thể dùng DNS của Service, ví dụ `remote-storage.observability.svc.cluster.local:17271`. Nếu writer tách riêng, dùng DNS/port riêng cho `writer.endpoint`. Đảm bảo readiness của backend trước khi Jaeger nhận traffic ingest lớn.

## Hiệu năng và khả năng mở rộng

Tải của remote storage gồm hai loại chính:

- **Write path:** ingest span, batch/stream write, index update, dependency aggregation và retention cleanup.
- **Read path:** search trace, fetch theo Trace ID, tải span lớn và dependency query.

Đo riêng throughput, latency, error rate và queue của từng đường. Một backend có thể ghi nhanh nhưng query chậm do thiếu index; hoặc query nhanh nhưng write bị nghẽn vì index quá nhiều.

Các yếu tố cần đánh giá:

- Số span/giây và kích thước payload trung bình, p95.
- Số trace đồng thời và số span trung bình mỗi trace.
- Tỷ lệ Search theo service/time range so với lookup theo Trace ID.
- Tỷ lệ query cần tags/attributes.
- Query concurrency và giới hạn kết quả.
- Batch size, gRPC message limits và streaming behavior nếu API/component hỗ trợ.
- Queue exporter, retry, timeout và backpressure.
- Storage compaction, index maintenance và TTL cleanup.

Không tăng queue vô hạn để che một backend chậm. Queue chỉ hấp thụ burst; nếu tốc độ ghi trung bình thấp hơn ingest lâu dài, queue sẽ đầy. Cần giới hạn memory, quan sát exporter failures và xác định chính sách backpressure rõ ràng.

## Lỗi và delivery guarantees

Remote storage là một network dependency. Những lỗi phổ biến gồm DNS không phân giải, connection refused, TLS handshake failure, deadline exceeded, gRPC status error, backend overload và lỗi commit dữ liệu.

Hãy phân biệt:

- **Lỗi kết nối:** Jaeger không thiết lập được gRPC connection.
- **Lỗi request:** server nhận request nhưng từ chối do dữ liệu không hợp lệ hoặc policy.
- **Lỗi storage:** server nhận request nhưng database/index không ghi được.
- **Timeout không rõ kết quả:** client không biết server đã commit trước khi connection bị ngắt hay chưa.
- **Read-after-write delay:** write thành công nhưng query chưa thấy dữ liệu do consistency model.

Exporter queue và retry có thể giúp chịu lỗi tạm thời, nhưng không thay thế durability của backend. Remote service chỉ nên trả thành công theo semantics mà hệ thống thực sự bảo đảm. Nếu response thành công trước khi dữ liệu được lưu bền vững, Jaeger có thể coi span đã được ghi trong khi backend vẫn có nguy cơ mất dữ liệu khi crash.

Xác định rõ:

- Khi nào TraceService trả gRPC success?
- Có đảm bảo commit bền vững hay chỉ đưa vào memory queue?
- Retry có idempotent không?
- Jaeger exporter có queue và wait-for-result policy nào?
- Khi backend ngừng hoạt động, Jaeger sẽ retry, block, drop hay trả lỗi?
- Khi khôi phục, dữ liệu tồn đọng được replay như thế nào?

Các lựa chọn queue/batch cụ thể của `jaeger_storage_exporter` phụ thuộc phiên bản và yêu cầu delivery guarantees. Tuân thủ tài liệu Jaeger v2 cho đúng storage mode; không sao chép cấu hình batch của một backend khác mà không kiểm tra semantics xác nhận ghi.

## Kiểm thử tương thích

Jaeger cung cấp storage integration tests cho gRPC remote storage. Một triển khai backend nên được kiểm tra bằng test suite tương ứng để xác nhận đường ghi, đọc và dependency hoạt động theo hợp đồng.

Quy trình tổng quát:

1. Triển khai remote storage server với TraceService, TraceReader và DependencyReader.
2. Cung cấp endpoint reader và writer cho integration test.
3. Cung cấp cơ chế purge/reset test data để các test chạy độc lập.
4. Chạy bộ storage integration tests của Jaeger với storage type `grpc` và cấu hình remote endpoint.
5. Kiểm tra write span, read trace theo ID, search trace và dependency retrieval.
6. Chạy lại với dữ liệu lớn hơn để đo throughput, query latency và memory.
7. Thử timeout, server restart và retry để kiểm tra idempotency/durability.

Ví dụ biến môi trường được dùng trong quy trình integration test của Jaeger có dạng:

```bash
STORAGE=grpc \
CUSTOM_STORAGE=true \
REMOTE_STORAGE_ENDPOINT=storage-reader:17271 \
REMOTE_STORAGE_WRITER_ENDPOINT=storage-writer:4316 \
PURGER_ENDPOINT=http://storage-admin:8080/purge \
make jaeger-v2-storage-integration-test
```

Tên endpoint và lệnh cần được đối chiếu với script/test harness của phiên bản Jaeger được kiểm tra. `PURGER_ENDPOINT` là tiện ích cho test reset dữ liệu, không phải một service bắt buộc của Remote Storage API trong production. Bài viết này mô tả quy trình; worker không chạy build hoặc integration test trong STEP viết nội dung.

## Triển khai trong Kubernetes

Một cách triển khai là tạo remote storage server thành Deployment và Service riêng. Nếu reader và writer dùng hai cổng:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: remote-storage
  namespace: observability
spec:
  selector:
    app: remote-storage
  ports:
    - name: grpc-reader
      port: 17271
      targetPort: 17271
    - name: grpc-writer
      port: 4316
      targetPort: 4316
```

Jaeger có thể cấu hình endpoint bằng DNS service trong cùng namespace hoặc FQDN. Nếu dùng hai service riêng, đặt `grpc.endpoint` và `grpc.writer.endpoint` tương ứng. Cấu hình TLS/certificate phải khớp với server listener và hostname/SAN của certificate.

Khi vận hành:

- Dùng readiness probe để chỉ nhận traffic khi backend sẵn sàng phục vụ API.
- Dùng liveness probe để phát hiện tiến trình bị treo, không dùng liveness thay cho kiểm tra database dependency quá nhạy.
- Đặt resource requests/limits dựa trên ingest/query workload.
- Autoscale writer và reader theo metric phù hợp nếu backend hỗ trợ scale ngang.
- Kiểm soát connection count và load balancing gRPC.
- Dùng PodDisruptionBudget và rollout strategy để hạn chế gián đoạn.
- Đặt network policy chỉ cho Jaeger và workload quản trị truy cập endpoint.
- Theo dõi storage saturation, index lag, queue depth và query latency.

Nếu backend dùng stateful database, Deployment/Service của adapter không thay thế yêu cầu HA, backup và recovery của database đó.

## Chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Jaeger không khởi động storage extension | Sai storage type, endpoint hoặc cấu trúc YAML | Kiểm tra config được nạp và log khởi động |
| OTLP receiver nhận span nhưng trace không xuất hiện | Writer endpoint sai hoặc TraceService lỗi | Kiểm tra `grpc.writer.endpoint`, gRPC status và backend logs |
| Trace được ghi nhưng Query không tìm thấy | Reader endpoint sai, index chưa cập nhật hoặc Query trỏ nhầm backend | So sánh `trace_storage` với `jaeger_query.storage.traces` |
| Mở Trace ID trực tiếp thất bại | TraceReader không hỗ trợ lookup đúng hoặc ID mapping sai | Kiểm tra Trace ID/Span ID encoding và TraceReader response |
| Search theo service/time range chậm hoặc rỗng | Thiếu index hoặc truy vấn chưa được implement đúng | Kiểm tra index service, operation và start time |
| Dependency graph trống | DependencyReader chưa triển khai hoặc dữ liệu aggregate chưa có | Kiểm tra service, caller/callee mapping và time window |
| `Unavailable` hoặc `connection refused` | DNS, port, listener hoặc network policy sai | Kiểm tra Service endpoints, DNS và gRPC port |
| `DeadlineExceeded` | Backend chậm, query/write quá lớn hoặc timeout thấp | Đo latency backend, index và payload size |
| TLS handshake failure | CA, SAN, certificate hoặc TLS policy không khớp | Kiểm tra certificate chain, hostname và trust store |
| Trace bị trùng sau retry | Write không idempotent hoặc timeout xảy ra sau commit | Dùng khóa Trace ID + Span ID và kiểm thử retry |
| Jaeger báo write thành công nhưng mất dữ liệu sau restart | Backend trả success trước durable commit | Xác minh commit semantics và durability contract |
| Writer khỏe nhưng reader lỗi | Endpoint hoặc deployment tách biệt gặp sự cố | Kiểm tra reader service riêng và readiness |

Quy trình khoanh vùng:

1. Kiểm tra Jaeger đã nạp đúng `jaeger_storage` backend và Query extension.
2. Kiểm tra kết nối tới reader endpoint và writer endpoint riêng biệt.
3. Gửi một trace thử nghiệm và xác nhận TraceService nhận/commit.
4. Đọc lại theo Trace ID qua TraceReader.
5. Tìm trace theo service/time range để kiểm tra index.
6. Truy vấn dependency để kiểm tra DependencyReader.
7. Đối chiếu gRPC status, latency, server logs và storage metrics.
8. Thử timeout/retry/restart để xác nhận dữ liệu không bị mất hoặc nhân đôi.

## Checklist thiết kế và vận hành

- [ ] Đã xác nhận Remote Storage API v2 là lựa chọn phù hợp với yêu cầu backend.
- [ ] Dùng đúng protobuf/IDL và contract v2 của Jaeger.
- [ ] Triển khai `TraceService` cho đường ghi.
- [ ] Triển khai `TraceReader` cho truy vấn trace.
- [ ] Triển khai `DependencyReader` nếu cần dependency graph.
- [ ] Reader endpoint và writer endpoint được cấu hình đúng.
- [ ] Query và storage exporter cùng tham chiếu đúng backend name.
- [ ] Backend bảo toàn Trace ID, Span ID, Parent Span ID, timestamps, attributes, events, status và links.
- [ ] Có index cho lookup theo Trace ID và Search theo service/time range.
- [ ] Write idempotent phù hợp với retry và timeout không rõ kết quả.
- [ ] Quy định rõ write acknowledgement và durability semantics.
- [ ] Có retention, backup, restore và capacity plan.
- [ ] gRPC được bảo vệ bằng TLS/mTLS và network policy.
- [ ] Có health/readiness, metrics, logs và cảnh báo cho reader/writer.
- [ ] Đã chạy storage integration tests và kiểm thử lỗi mạng/restart trước production.

## Nguyên tắc ghi nhớ

gRPC Remote Storage API v2 cho phép Jaeger dùng backend tùy chỉnh thông qua một remote gRPC service. `TraceService` nhận dữ liệu ghi, `TraceReader` phục vụ truy vấn trace và `DependencyReader` cung cấp quan hệ service. Jaeger v2 vẫn nhận OTLP qua traces pipeline; storage exporter gửi span tới writer, còn Query dùng reader. Hãy bảo toàn data model, thiết kế index, idempotency, consistency và durability rõ ràng, đồng thời bảo vệ cả hai endpoint bằng TLS và network policy.

## Tài liệu tham khảo

- [Jaeger Storage Backends — Remote Storage](https://www.jaegertracing.io/docs/2.23/storage/) — Remote Storage API v2 và cấu hình backend `grpc`.
- [Jaeger Remote Storage API](https://pkg.go.dev/github.com/jaegertracing/jaeger/internal/storage/v2/grpc) — các gRPC service `TraceReader`, `DependencyReader` và `TraceService`.
- [Jaeger Remote Storage Example Configuration](https://github.com/jaegertracing/jaeger/blob/main/cmd/jaeger/config-remote-storage.yaml) — cấu hình endpoint đọc, writer endpoint và storage exporter.
- [Jaeger APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/) — các API ingest/query và trạng thái tương thích.
- [Jaeger Storage Integration Tests](https://pkg.go.dev/github.com/jaegertracing/jaeger/internal/storage/v2/grpc) — cách kiểm tra triển khai remote storage tương thích.
