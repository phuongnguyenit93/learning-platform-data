# API QueryService v3 qua gRPC và mô hình dữ liệu dựa trên OTLP

Jaeger v2 tiếp nhận trace qua OpenTelemetry Protocol (OTLP), lưu các span trong trace storage và cung cấp API truy vấn để tìm lại dữ liệu phục vụ điều tra. QueryService v3 qua gRPC là giao diện đọc dữ liệu theo contract protobuf; mô hình span dựa trên OpenTelemetry giúp dữ liệu trả về giữ được cấu trúc Resource, Instrumentation Scope và Span thay vì phải diễn giải theo một mô hình span riêng biệt.

Cần phân biệt hai việc thường bị nhầm lẫn: OTLP TraceService là API ingest để ứng dụng hoặc Collector gửi trace vào hệ thống; QueryService là API đọc để truy vấn trace đã được lưu. Cả hai có thể dùng gRPC và protobuf, đồng thời cùng dựa trên mô hình dữ liệu OpenTelemetry, nhưng chúng có mục đích, RPC contract và vòng đời khác nhau. Một request export thành công không phải là một query; một query trả về trace cũng không có nghĩa dữ liệu đó vừa được ingest.

## 1. QueryService v3 nằm ở đâu trong kiến trúc Jaeger v2?

Jaeger v2 được xây dựng trên kiến trúc OpenTelemetry Collector. Receiver tiếp nhận OTLP, processors xử lý span, storage exporter ghi dữ liệu vào backend và Query service đọc dữ liệu để phục vụ giao diện hoặc client bên ngoài.

Luồng ghi và đọc có thể hình dung như sau:

~~~text
Ứng dụng / OpenTelemetry SDK
          |
          | OTLP TraceService (ingest)
          v
Jaeger v2 receiver
          |
       processors
          |
     storage exporter
          |
          v
     Trace storage
          ^
          |
      Query layer
          |
          | QueryService v3 (gRPC)
          v
   Client / Jaeger UI / tool
~~~

QueryService không đọc trực tiếp từ SDK hay từ OTLP receiver. Nó truy vấn dữ liệu đã được storage backend ghi nhận. Do đó, khả năng truy vấn phụ thuộc storage đã ghi thành công, index đã sẵn sàng và backend query hỗ trợ các điều kiện lọc cần dùng.

Trong một deployment, Query service có thể được expose qua một gRPC listener riêng hoặc được tích hợp cùng tiến trình Jaeger tùy cách đóng gói. Địa chỉ, port, TLS và các RPC được expose phải lấy từ cấu hình của Jaeger v2 distribution đang chạy; không nên suy ra endpoint chỉ từ tên service.

## 2. QueryService v3 và OTLP TraceService khác nhau

Cả hai giao diện đều có thể dùng gRPC, nhưng chúng giải quyết hai chiều dữ liệu khác nhau:

| Đặc điểm | OTLP TraceService | QueryService v3 |
|---|---|---|
| Mục đích | Gửi trace vào hệ thống | Đọc và tìm trace đã lưu |
| Vai trò | Ingest/write path | Query/read path |
| Caller điển hình | OpenTelemetry SDK, agent, Collector | Jaeger UI, CLI, ứng dụng điều tra, service tích hợp |
| Dữ liệu chính | Export request chứa trace data | Query request và response chứa kết quả truy vấn |
| Lỗi thường gặp | Receiver từ chối, queue đầy, exporter lỗi | Query sai điều kiện, timeout, storage lỗi hoặc không có kết quả |
| Hiệu năng cần quan sát | Throughput ingest, queue, export latency | Query latency, search cost, storage read và result size |

Không nên gửi trace bằng QueryService hoặc dùng OTLP Export API để tìm trace theo service và time range. Việc cùng sử dụng protobuf không làm hai contract trở thành tương thích thay thế cho nhau.

QueryService v3 dùng mô hình dữ liệu dựa trên OTLP cho trace payload. Điều đó có nghĩa các khái niệm ResourceSpans, ScopeSpans và Span của OpenTelemetry là nền tảng để biểu diễn dữ liệu trả về. Nó không có nghĩa QueryService chính là RPC Export của OTLP.

## 3. Mô hình dữ liệu OTLP: từ TracesData đến Span

Mô hình trace OTLP tổ chức dữ liệu theo nhiều lớp:

~~~text
TracesData
  └── ResourceSpans
        ├── Resource
        │     └── attributes
        └── ScopeSpans
              ├── InstrumentationScope
              └── Span[]
                    ├── trace_id
                    ├── span_id
                    ├── parent_span_id
                    ├── name / kind
                    ├── start_time / end_time
                    ├── attributes
                    ├── events
                    ├── links
                    └── status
~~~

Mỗi lớp mang một loại ngữ cảnh:

- TracesData là container cấp cao nhất cho dữ liệu trace.
- ResourceSpans nhóm span theo Resource, thường mô tả service, process, container hoặc môi trường phát sinh telemetry.
- Resource chứa các thuộc tính như service.name, service.version, deployment.environment.name hoặc Kubernetes metadata.
- ScopeSpans nhóm span theo Instrumentation Scope, tức thư viện hoặc scope đã tạo telemetry.
- InstrumentationScope có thể chứa tên, phiên bản và attributes của instrumentation library.
- Span mô tả một thao tác cụ thể, thời gian thực hiện, quan hệ với span khác và metadata.

Một trace có thể chứa nhiều ResourceSpans vì request đi qua nhiều service. Một ResourceSpans có thể chứa nhiều ScopeSpans nếu nhiều instrumentation library cùng tạo span cho một resource. Không nên giả định một trace luôn tương ứng với đúng một resource hoặc một scope.

## 4. Các trường quan trọng của OTLP Span

Span là đơn vị trung tâm khi phân tích trace. Một span OTLP có các trường quan trọng:

| Trường | Kiểu/ý nghĩa | Cách dùng |
|---|---|---|
| trace_id | Byte array 16 byte | Nhóm các span cùng một trace |
| span_id | Byte array 8 byte | Định danh span |
| parent_span_id | Byte array 8 byte, có thể rỗng | Xác định span cha |
| trace_state | Chuỗi trạng thái trace theo W3C Trace Context | Truyền vendor-specific trace state |
| name | Tên operation | Hiển thị thao tác |
| kind | Enum SpanKind | Phân biệt SERVER, CLIENT, INTERNAL, PRODUCER, CONSUMER |
| start_time_unix_nano | Timestamp nanosecond | Thời điểm bắt đầu |
| end_time_unix_nano | Timestamp nanosecond | Thời điểm kết thúc |
| attributes | Danh sách KeyValue | HTTP, database, messaging và metadata nghiệp vụ |
| events | Sự kiện có timestamp trong span | Exception, retry hoặc mốc nội bộ |
| links | Liên kết đến span khác | Kết nối công việc bất đồng bộ hoặc quan hệ không phải parent-child |
| status | Status code và message | OK, ERROR hoặc UNSET |
| flags | Cờ trace/span | Thông tin như sampling flags theo semantics OTLP |

Trace ID và span ID được truyền dưới dạng bytes trong protobuf. Khi hiển thị trong URL hoặc giao diện, chúng thường được biểu diễn bằng chuỗi hexadecimal. Client cần chuyển đổi đúng định dạng theo proto contract; không gửi chuỗi hex vào field bytes mà chưa encode thành byte array.

Timestamp OTLP dùng nanosecond từ Unix epoch. Nếu chuyển sang milliseconds hoặc floating point quá sớm, có thể mất độ chính xác khi so sánh các span rất ngắn hoặc các sự kiện gần nhau. Nên giữ giá trị timestamp gốc cho đến tầng hiển thị hoặc tính toán cần thiết.

## 5. Resource và Instrumentation Scope ảnh hưởng đến truy vấn

Resource mô tả thực thể tạo telemetry. Với Jaeger, service.name là thuộc tính quan trọng để nhóm span theo service. Các thuộc tính khác như service.version, deployment.environment.name, service.namespace và Kubernetes metadata giúp phân biệt môi trường hoặc phiên bản triển khai.

Instrumentation Scope mô tả thư viện tạo span, ví dụ HTTP instrumentation, database instrumentation hoặc thư viện tracing riêng của ứng dụng. Scope name/version có ích khi điều tra thay đổi do nâng cấp agent hoặc instrumentation library.

Ví dụ cấu trúc dữ liệu khái niệm:

~~~yaml
resource:
  attributes:
    service.name: checkout-api
    service.version: 2.4.1
    deployment.environment.name: production
scope:
  name: io.opentelemetry.http
  version: 1.x
span:
  name: POST /orders
  kind: SERVER
  status: OK
~~~

Đây là cách biểu diễn minh họa để giải thích các lớp dữ liệu, không phải schema YAML của QueryService. Trong protobuf, Resource, InstrumentationScope và Span là message riêng với kiểu dữ liệu được định nghĩa trong OTLP proto.

Nếu service.name không ổn định hoặc bị thiếu, kết quả truy vấn theo service có thể phân mảnh hoặc không đầy đủ. Cần chuẩn hóa resource attributes tại nguồn instrumentation hoặc Collector trước khi ghi storage.

## 6. Các nhóm thao tác truy vấn thường gặp

Một QueryService thường cần hỗ trợ nhiều nhóm thao tác. Tên RPC, request/response message và khả năng cụ thể phải lấy từ proto descriptor của phiên bản Jaeger v2 đang triển khai; không nên tự đặt tên method dựa trên API của phiên bản khác.

Các nhóm thao tác thường gặp gồm:

- **Lấy trace theo ID:** trả về trace cụ thể cùng các span đã lưu.
- **Tìm trace:** lọc theo service, operation, time range, duration hoặc tags/attributes được backend hỗ trợ.
- **Liệt kê service:** trả về các service xuất hiện trong phạm vi dữ liệu mà query backend có thể quan sát.
- **Liệt kê operation:** trả về các operation tương ứng với service được chọn.
- **Dependency information:** cung cấp dữ liệu quan hệ service nếu deployment có thành phần và dữ liệu dependency tương ứng.
- **Các truy vấn bổ sung:** tùy phiên bản có thể có thống kê hoặc chức năng truy vấn chuyên biệt.

Không phải mọi deployment đều expose toàn bộ nhóm chức năng. Một số API có thể bị giới hạn bởi storage backend, query extension hoặc feature flags. Cần đọc proto/API reference của đúng release và xác minh service được đăng ký trên gRPC server.

## 7. Truy vấn trace theo ID

Truy vấn theo trace ID là đường điều tra trực tiếp nhất khi đã có ID từ log, metrics exemplar, ticket hoặc request context. Client cần:

1. Chuẩn hóa trace ID về đúng độ dài và encoding.
2. Gửi request đến đúng QueryService endpoint.
3. Xử lý trường hợp trace không tồn tại hoặc đã hết retention.
4. Kiểm tra response có đủ ResourceSpans và Span cần thiết.
5. Dựng lại quan hệ parent-child bằng span_id và parent_span_id.
6. Kiểm tra status, attributes, events, links và timestamps.

Không nên giả định một trace ID hợp lệ luôn trả về trace. Dữ liệu có thể chưa được ghi, bị sampling loại, bị filter, đã hết retention hoặc query đang trỏ sang storage khác. Một response rỗng cần được phân biệt với lỗi truy vấn và lỗi backend.

Khi nhận response có nhiều ResourceSpans, client cần gom các span theo trace_id và không giả định thứ tự phần tử trong protobuf chính là thứ tự timeline. Hãy sắp xếp theo start_time_unix_nano khi hiển thị và dùng parent_span_id để dựng cây.

## 8. Tìm trace theo điều kiện

Truy vấn tìm kiếm thường kết hợp một số điều kiện:

- Service name.
- Operation name.
- Khoảng thời gian bắt đầu hoặc khoảng thời gian trace được quan sát.
- Duration tối thiểu/tối đa.
- Tags hoặc attributes đã được index.
- Status hoặc điều kiện liên quan đến lỗi nếu API/backend hỗ trợ.

Một truy vấn cần có phạm vi thời gian đủ hẹp để giảm chi phí storage. Nếu tìm trace lỗi trong production, nên bắt đầu bằng service, operation và time range; sau đó mở rộng điều kiện khi chưa tìm thấy dữ liệu.

Không phải mọi attribute trong OTLP đều có thể dùng làm điều kiện search. Backend có thể chỉ index một tập trường, hoặc yêu cầu kiểu dữ liệu nhất định. Có sự khác nhau giữa attribute được lưu trong span và attribute được hỗ trợ tìm kiếm. QueryService cần trả lỗi hoặc không có kết quả theo contract khi điều kiện không được hỗ trợ; client không nên giả định tất cả tags đều searchable.

## 9. Phân trang, giới hạn kết quả và timeout

Search có thể trả về rất nhiều trace. Client nên dùng pagination hoặc giới hạn kết quả nếu API contract cung cấp. Không nên tải toàn bộ kết quả lớn vào memory khi mục tiêu chỉ là tìm một vài trace đại diện.

Các nguyên tắc:

- Chọn time range nhỏ trước rồi mở rộng dần.
- Giới hạn số trace trả về theo nhu cầu.
- Dùng pagination token/continuation token đúng contract nếu có.
- Giữ nguyên các filter giữa các trang.
- Đặt deadline phù hợp với độ phức tạp truy vấn.
- Hủy request khi người dùng rời màn hình hoặc không còn cần kết quả.
- Xử lý kết quả một phần nếu API có semantics partial response.
- Không tự tạo page token hoặc suy luận offset nếu API không hỗ trợ.

gRPC deadline là giới hạn thời gian cho một RPC. Deadline quá ngắn làm query storage chậm bị hủy; deadline quá dài có thể giữ connection và tài nguyên trong lúc backend đang quá tải. Nên phân biệt deadline của client với timeout ở query service và storage backend.

## 10. gRPC contract và protobuf compatibility

gRPC định nghĩa service, RPC methods và message types bằng Protocol Buffers. Client được sinh từ proto tương ứng hoặc dùng dynamic descriptor nếu server hỗ trợ reflection. Để tránh lỗi tương thích:

- Dùng proto/API version khớp với Jaeger v2 release.
- Không tự đổi field number trong proto.
- Không tái sử dụng field number đã bị xóa; dùng reserved theo quy tắc protobuf.
- Thêm field mới theo hướng tương thích ngược.
- Không giả định enum mới sẽ được client cũ hiểu đầy đủ.
- Kiểm tra optional/presence semantics thay vì coi giá trị mặc định là field đã được gửi.
- Kiểm tra package name và service name trong descriptor.
- Pin phiên bản generated client và ghi lại phiên bản server.

Protobuf thường cho phép client cũ bỏ qua field mới mà nó không biết, nhưng điều đó không đảm bảo semantics của ứng dụng vẫn đúng. Ví dụ client cũ có thể bỏ qua một trạng thái mới hoặc một loại span mới. Cần có kiểm thử contract giữa client và server trước khi nâng cấp.

## 11. Kết nối và khám phá gRPC service

Nếu gRPC reflection được bật, công cụ như grpcurl có thể liệt kê service và mô tả method:

~~~bash
grpcurl -plaintext query.example:PORT list
grpcurl -plaintext query.example:PORT describe
~~~

Các lệnh trên chỉ minh họa cách khám phá trong môi trường thử nghiệm. Thay query.example:PORT bằng endpoint thực tế; không dùng plaintext cho kết nối production. Reflection có thể bị tắt vì lý do bảo mật, khi đó cần dùng proto descriptor hoặc generated client đúng release.

Với TLS, client cần cấu hình CA và hostname verification. Nếu dùng mTLS, cần certificate và private key phù hợp. Không bỏ qua xác minh chứng chỉ chỉ để làm lệnh thử chạy được. Nếu QueryService nằm sau load balancer hoặc service mesh, cần kiểm tra HTTP/2, idle timeout, connection draining và routing gRPC.

## 12. Error handling trong gRPC client

Client nên xử lý status code theo semantics thay vì chỉ bắt mọi lỗi thành một nhóm:

| gRPC status | Ý nghĩa thường gặp | Hành động phía client |
|---|---|---|
| INVALID_ARGUMENT | Request sai định dạng hoặc tham số | Kiểm tra trace ID, time range, filter và proto fields |
| NOT_FOUND | Không có tài nguyên/trace được yêu cầu | Kiểm tra ID, retention và storage scope |
| UNAUTHENTICATED | Thiếu hoặc sai thông tin xác thực | Kiểm tra token, certificate và credential |
| PERMISSION_DENIED | Đã xác thực nhưng không đủ quyền | Kiểm tra authorization policy |
| DEADLINE_EXCEEDED | RPC vượt quá deadline | Thu hẹp query, xem storage latency hoặc điều chỉnh deadline |
| UNAVAILABLE | Service hoặc dependency tạm thời không khả dụng | Retry có backoff nếu thao tác đọc an toàn |
| RESOURCE_EXHAUSTED | Hết quota hoặc giới hạn tài nguyên | Giảm concurrency/page size hoặc kiểm tra rate limit |
| INTERNAL | Lỗi nội bộ service | Ghi correlation context và kiểm tra server logs |

Retry query read thường an toàn hơn retry write, nhưng vẫn cần giới hạn retry và jitter. Không retry liên tục một truy vấn nặng khi storage đang quá tải; điều đó có thể làm sự cố nghiêm trọng hơn.

## 13. Mô hình OTLP giúp giữ ngữ nghĩa span

Dựa trên OTLP data model giúp QueryService biểu diễn những phần của trace vượt quá cặp tên-operation và thời gian đơn giản:

- Resource attributes giữ service identity và môi trường.
- Instrumentation Scope giữ thông tin thư viện tạo span.
- Span kind phân biệt thao tác nhận request, gọi ra ngoài và xử lý nội bộ.
- Events ghi mốc quan trọng trong vòng đời span.
- Links biểu diễn quan hệ giữa các span không theo parent-child.
- Status phân biệt kết quả chưa xác định, thành công và lỗi.
- Trace state và flags giữ thông tin context propagation theo semantics OpenTelemetry.

Khi chuyển dữ liệu qua QueryService, client nên giữ nguyên các trường này nếu cần phân tích sâu. Chỉ hiển thị name và duration có thể làm mất ngữ cảnh về service, instrumentation, exception, messaging hoặc quan hệ bất đồng bộ.

## 14. Xử lý dữ liệu không đầy đủ và sampling

QueryService chỉ có thể trả về dữ liệu mà Jaeger đã nhận và storage đã giữ. Một trace có thể thiếu span vì:

- Head sampling loại trace trước khi export.
- Tail sampling hoặc filter loại trace/span trong Collector.
- Exporter queue đầy hoặc retry hết hạn.
- Một service không instrument hoặc context propagation bị đứt.
- Consumer/receiver không nhận đủ batch.
- Retention đã xóa trace cũ.
- Query backend chỉ trả về phần dữ liệu phù hợp với phạm vi tìm kiếm hoặc giới hạn kết quả.

Không nên coi response có ít span là bằng chứng chắc chắn ứng dụng chỉ tạo ít span. Kiểm tra sampling decision, Collector metrics, exporter failures và span count dự kiến. Nếu trace được lấy mẫu có chủ đích, QueryService trả về trace đã lưu chứ không thể tái tạo phần đã bị loại.

## 15. Bảo mật QueryService

Query API có thể trả về thông tin nhạy cảm nằm trong attributes, events hoặc resource metadata. Cần bảo vệ cả đường kết nối và dữ liệu trả về:

- Dùng TLS cho gRPC endpoint.
- Bật authentication và authorization theo cơ chế deployment hỗ trợ.
- Phân quyền truy vấn theo môi trường, tenant hoặc nhóm service nếu hệ thống có yêu cầu.
- Không expose QueryService trực tiếp ra Internet nếu không có lớp bảo vệ phù hợp.
- Giới hạn request size, concurrency, query range và result size.
- Audit các truy vấn hoặc thao tác truy cập dữ liệu nhạy cảm nếu cần.
- Redact dữ liệu nhạy cảm tại instrumentation/Collector trước khi lưu.
- Không ghi access token hoặc payload nhạy cảm vào client logs.

TLS bảo vệ dữ liệu trên đường truyền nhưng không thay thế authorization. Một client được phép kết nối vẫn cần giới hạn những trace mà nó được phép đọc.

## 16. Quan sát chính QueryService

QueryService cũng cần được giám sát như một thành phần production. Các tín hiệu nên theo dõi:

| Nhóm | Chỉ số hoặc log | Ý nghĩa |
|---|---|---|
| Traffic | RPC requests/s theo method | Biết mức sử dụng API |
| Latency | p50, p95, p99 theo method | Phát hiện query chậm |
| Errors | Status code, error rate | Phân biệt lỗi client, backend và service |
| Concurrency | RPC đang chạy, active connections | Nhận biết quá tải |
| Storage | Query latency, timeout, rejected requests | Xác định bottleneck phía backend |
| Results | Số trace/span trả về, response bytes | Phát hiện query quá rộng |
| Runtime | CPU, memory, goroutines, restarts | Theo dõi sức khỏe tiến trình |

Tên metric phụ thuộc Jaeger v2 distribution và telemetry configuration. Dùng metric endpoint/log thực tế của môi trường để xác định tên và đơn vị. Nếu query service bị quá tải, hãy xem cả số request, độ rộng time range, page size và storage backend thay vì chỉ tăng CPU.

## 17. Ví dụ quy trình điều tra bằng QueryService

Giả sử dashboard metrics cho thấy p95 của checkout-api tăng và error rate tăng trong một khoảng thời gian. Một workflow truy vấn có thể là:

1. Xác định service, operation và time range từ dashboard.
2. Dùng QueryService search để tìm một nhóm trace đại diện theo điều kiện được API hỗ trợ.
3. Lấy trace ID của trace lỗi hoặc chậm.
4. Gọi thao tác lấy trace theo ID.
5. Đọc ResourceSpans để xác định service/version/environment.
6. Duyệt ScopeSpans và Span để dựng cây, timeline, status và links.
7. Tìm span có duration cao hoặc status ERROR.
8. Đối chiếu trace ID với logs và metrics.
9. Nếu response thiếu span, kiểm tra sampling và Collector pipeline.
10. Ghi lại query filter, thời điểm, trace ID và kết luận điều tra.

Quy trình này tách phát hiện tổng quan bằng metrics khỏi truy vấn chi tiết bằng trace. QueryService là giao diện đọc trace; nó không thay thế metrics backend hoặc hệ thống log.

## 18. Lỗi thường gặp khi tích hợp QueryService v3

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Client gọi được gRPC nhưng không tìm thấy QueryService | Sai package/service name hoặc endpoint không expose service | Kiểm tra proto descriptor và gRPC listener của đúng release |
| QueryService trả trace rỗng | Trace chưa ingest, bị sampling/filter hoặc đã hết retention | Kiểm tra trace ID, Collector và storage |
| Client cũ parse thiếu dữ liệu | Proto version không khớp hoặc bỏ qua field/enum mới | Đồng bộ generated client với server release |
| Service filter trả thiếu kết quả | Resource service.name không chuẩn hóa hoặc backend index khác | Kiểm tra resource attributes và query capabilities |
| Tag filter không hoạt động | Attribute không được index hoặc kiểu dữ liệu không hỗ trợ | Xác minh storage mapping và điều kiện search |
| Query timeout | Time range rộng, storage chậm hoặc concurrency cao | Thu hẹp filter, phân trang và xem backend latency |
| Trace hiển thị sai thứ tự | Client dựa vào thứ tự protobuf thay vì timestamp | Sắp xếp theo start_time_unix_nano |
| Parent-child bị đứt | Span thiếu hoặc client dựng cây sai | Kiểm tra trace_id, span_id, parent_span_id và links |
| gRPC reflection không hoạt động | Reflection bị tắt | Dùng proto descriptor/generated client |
| TLS handshake thất bại | CA, hostname hoặc mTLS credential sai | Kiểm tra trust chain và endpoint identity |

## 19. Thực hành tốt

- Phân biệt OTLP TraceService ingest với QueryService v3 read/query.
- Dùng proto/API contract đúng Jaeger v2 release; không suy ra RPC name từ phiên bản khác.
- Giữ nguyên OTLP ResourceSpans, ScopeSpans và Span khi client cần phân tích đầy đủ.
- Chuẩn hóa service.name và resource attributes ở nguồn instrumentation.
- Xử lý trace_id/span_id đúng encoding bytes và giữ timestamp nanosecond.
- Dựng quan hệ bằng parent_span_id và links; không dựa vào thứ tự phần tử response.
- Thu hẹp time range, dùng giới hạn kết quả và pagination nếu contract hỗ trợ.
- Đặt gRPC deadline hợp lý và retry read có backoff.
- Kiểm tra attribute có được index trước khi dùng làm search filter.
- Dùng TLS, authentication, authorization và giới hạn query resource.
- Theo dõi latency/error rate theo RPC method và storage backend.
- Khi trace thiếu span, kiểm tra sampling, exporter, retention và context propagation.
- Xác minh gRPC endpoint, package, service và feature theo Jaeger v2 distribution đang triển khai.

## 20. Tóm tắt

QueryService v3 qua gRPC là giao diện đọc trace của Jaeger; OTLP TraceService là giao diện ingest. Hai giao diện có thể dùng gRPC/protobuf và cùng dựa trên mô hình OpenTelemetry, nhưng có contract và mục tiêu khác nhau. Mô hình OTLP tổ chức dữ liệu thành TracesData, ResourceSpans, ScopeSpans và Span; mỗi span giữ trace ID, span ID, quan hệ cha, timestamps, kind, attributes, events, links và status.

Khi tích hợp client, hãy dùng proto đúng phiên bản, xử lý ID bytes và timestamp nanosecond chính xác, giới hạn truy vấn và phân trang theo contract, đồng thời bảo vệ gRPC bằng TLS và authorization. QueryService chỉ trả dữ liệu đã được ingest và lưu; sampling, filter, exporter failures và retention có thể làm trace thiếu hoặc không còn tồn tại. Hiểu mô hình OTLP và ranh giới read/write giúp xây dựng client truy vấn đúng, điều tra đáng tin cậy và tránh nhầm lẫn giữa dữ liệu đã nhận với dữ liệu có thể truy vấn.
