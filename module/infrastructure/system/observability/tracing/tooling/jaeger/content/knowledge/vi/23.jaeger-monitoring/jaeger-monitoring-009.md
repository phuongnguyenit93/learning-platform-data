# Tự truy vết query service và kiểm soát chi phí telemetry

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này hướng dẫn quan sát chính Jaeger Query service bằng metrics, logs và distributed traces, đồng thời giới hạn lượng telemetry phát sinh để chi phí không tăng ngoài dự kiến. Query service phục vụ các thao tác liệt kê service, tìm trace và đọc chi tiết trace. Khi UI chậm hoặc API truy vấn lỗi, chỉ nhìn trace của ứng dụng được lưu trong Jaeger thường chưa đủ: cần biết thời gian xử lý tại Query service, thời gian chờ storage, lỗi backend, tải tài nguyên và những lần retry.

Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP và vận hành pipeline dựa trên OpenTelemetry Collector. Tuy nhiên, cần phân biệt telemetry nội bộ của Collector, metrics/logs của Query service và các request trace được tạo khi Query API xử lý yêu cầu. Một bản phân phối có thể cung cấp metrics nội bộ nhưng không tự động tạo span cho mọi thao tác truy vấn. Khả năng tự instrument Query service, cách cấu hình exporter và tên component phụ thuộc release, distribution và extension. Bài học này đưa ra mô hình triển khai có thể kiểm chứng, không giả định mọi Jaeger v2 binary có cùng tính năng tự tracing.

## 1. Mục tiêu quan sát Query service

Query service là đường đọc của Jaeger. Một yêu cầu có thể đi qua ingress hoặc gateway, HTTP handler, bước xác thực, xử lý tham số, query planner, storage adapter, backend search và serialization trước khi trả response. Mỗi tầng có thể tạo độ trễ hoặc lỗi riêng.

Cần trả lời được các câu hỏi:

- API nào đang nhận nhiều request nhất?
- Tỷ lệ lỗi 4xx/5xx và timeout thay đổi ra sao?
- Độ trễ p50, p95 và p99 của từng route là bao nhiêu?
- Thời gian nằm ở Query handler hay ở storage backend?
- Có request nào truy vấn quá rộng hoặc trả quá nhiều trace/span không?
- Query service có bị giới hạn CPU, memory, connection pool hoặc goroutine/thread không?
- Một lần truy vấn có thể liên kết tới log và trace của chính request đó không?
- Telemetry nội bộ đang tạo bao nhiêu span, log và metric mỗi phút?

Mục tiêu không phải ghi lại mọi chi tiết của mọi request. Mục tiêu là có đủ tín hiệu để giải thích hành vi của Query service, xác định điểm nghẽn và hỗ trợ xử lý sự cố với chi phí có thể dự đoán.

## 2. Phân biệt metrics, logs và request traces

Ba loại telemetry bổ sung cho nhau:

| Loại | Cho biết | Ví dụ với Query service |
|---|---|---|
| Metrics | Xu hướng và mức độ của hệ thống theo thời gian | Request rate, error rate, latency histogram, active requests, storage errors |
| Logs | Sự kiện cụ thể và thông tin chẩn đoán | Query timeout, backend unavailable, invalid parameter, authentication failure |
| Traces | Đường đi và thời gian của một request qua nhiều thành phần | HTTP handler → query logic → storage adapter → backend |

Metrics giúp phát hiện bất thường và đo SLO. Logs giải thích một sự kiện cụ thể. Traces cho thấy thời gian được tiêu thụ ở đâu trong một request. Không nên dùng trace thay cho metrics: trace sampling có thể bỏ qua một phần request và không phù hợp để tính chính xác tổng request hoặc tỷ lệ lỗi.

Cũng cần phân biệt **internal metrics** do process hoặc Collector phát ra với **request traces** mô tả một lần gọi Query API. Một endpoint metrics phản hồi không chứng minh Query request đã được instrument thành span. Tương tự, log có Trace ID không chứng minh toàn bộ call chain đã được nối đúng parent-child.

## 3. Xác định nguồn telemetry có sẵn trong Jaeger v2

Trước khi thêm instrumentation, kiểm kê những gì deployment hiện tại đã phát:

1. Metrics của process và runtime.
2. Metrics của HTTP/gRPC server hoặc Query component.
3. Logs khởi động, lỗi truy vấn và lỗi storage.
4. Health/readiness signal.
5. Request traces nếu Query server hoặc lớp gateway đã được instrument.
6. Metrics và traces của storage adapter/backend.
7. Telemetry nội bộ của OpenTelemetry Collector nếu Jaeger v2 distribution sử dụng các component tương ứng.

Jaeger v2 dựa trên OpenTelemetry Collector, nên cấu hình internal telemetry của Collector và cấu hình telemetry của Query component có thể thuộc những lớp khác nhau. Đừng giả định một cấu hình Collector tự động instrument mọi handler của Query service. Kiểm tra tài liệu đúng release, component được đóng gói, metrics endpoint và telemetry thực tế đang xuất.

Trong Kubernetes, có thể bắt đầu bằng các lệnh quan sát workload:

~~~bash
kubectl -n <namespace> get pods -o wide
kubectl -n <namespace> get services
kubectl -n <namespace> describe pod <query-pod>
kubectl -n <namespace> logs <query-pod> --since=15m
~~~

Thay namespace và tên pod bằng giá trị thực tế. Xác định container/image, arguments, config mount, ports và Service selector. Không suy ra tên metrics endpoint hoặc port từ tên container; kiểm tra Service, pod spec và tài liệu của distribution đang chạy.

## 4. Metrics nền tảng cho Query service

Bắt đầu với mô hình RED:

- **Rate:** số request theo route và phương thức.
- **Errors:** số request lỗi, timeout hoặc bị từ chối.
- **Duration:** thời gian xử lý request, ưu tiên histogram để tính quantile.

Bổ sung các tín hiệu tài nguyên và dependency:

| Nhóm | Metrics cần theo dõi | Ý nghĩa |
|---|---|---|
| HTTP/gRPC server | Request count, active requests, duration, status code | Tải và chất lượng API |
| Process/runtime | CPU, memory, heap, GC, goroutines hoặc threads | Áp lực tài nguyên và dấu hiệu leak |
| Query execution | Query count, result count, timeout, rejected query | Độ phức tạp và khối lượng công việc |
| Storage client | Request duration, errors, retries, connection pool | Độ trễ phụ thuộc backend |
| Backend | CPU, heap, disk I/O, shard/partition health, queue | Khả năng đáp ứng truy vấn |
| Kubernetes | Restarts, throttling, OOMKilled, pod readiness | Ổn định của workload |

Tên metric cụ thể thay đổi theo Jaeger release, Collector distribution, thư viện instrumentation và backend. Hãy khám phá metric thực tế và ánh xạ về các nhóm trên; không tạo dashboard dựa trên tên metric giả định.

Dùng histogram cho latency thay vì chỉ lấy trung bình. Trung bình có thể che giấu một nhóm request rất chậm. Theo dõi p50, p95 và p99 cùng request rate và error rate để biết trải nghiệm người dùng có xấu đi hay không.

## 5. Tạo request trace cho chính Query service

Một request trace hữu ích nên bắt đầu tại ranh giới HTTP/gRPC mà người dùng hoặc UI gọi, sau đó đi qua các bước quan trọng của Query service. Nếu Query server đã có instrumentation, bật và cấu hình theo cách được release hỗ trợ. Nếu chưa có, có thể instrument tại ingress/gateway hoặc lớp proxy, hoặc bổ sung instrumentation ở service wrapper/plugin do tổ chức kiểm soát.

Một trace lý tưởng có cấu trúc khái quát:

~~~text
HTTP server span: GET /api/traces/{traceID}
  |
  +-- authenticate / authorize
  |
  +-- parse and validate query
  |
  +-- query planner
  |
  +-- storage client span
  |      |
  |      +-- backend search request
  |
  +-- transform / assemble trace
  |
  +-- serialize response
~~~

Đây là mô hình span minh họa. Tên span và khả năng nhìn thấy từng bước phụ thuộc instrumentation. Không tạo span thủ công cho mọi hàm nhỏ; chọn các ranh giới có ý nghĩa vận hành như handler, query execution, storage call và serialization.

Nên giữ tên span có cardinality thấp. Ví dụ dùng route template /api/traces/{traceID} thay vì ghi Trace ID thực vào tên span. Trace ID và Span ID vốn đã có trường định danh riêng, không cần nhúng chúng vào span name.

Nếu chỉ instrument tại ingress, trace cho biết tổng thời gian tới Query service nhưng không phân tách được storage latency. Nếu cần chẩn đoán sâu, phải có instrumentation tại storage client hoặc backend và propagation context qua các lời gọi tương ứng.

## 6. Context propagation và liên kết với request bên ngoài

Nếu UI, gateway hoặc portal đã có trace context, Query service nên tiếp nhận và truyền tiếp context qua các lời gọi nội bộ khi có thể. W3C Trace Context thường dùng header **traceparent** và **tracestate**. Với gRPC, context được truyền qua metadata theo instrumentation và propagator tương ứng.

Cần kiểm tra:

- Gateway có tạo hoặc tiếp tục trace context không?
- Query service có extract context từ inbound request không?
- Storage client có inject context vào outbound call không?
- Backend có được instrument để tạo child span không?
- Sampling decision có được giữ nhất quán qua ranh giới service không?
- Header không hợp lệ có được xử lý an toàn và không làm request thất bại không?

Không tin tưởng mọi trace context do client bên ngoài gửi. Với API công khai, có thể cần tạo trace mới ở ranh giới tin cậy hoặc áp dụng chính sách kiểm tra context để tránh một client tùy ý làm giả quan hệ trace. Hành vi cụ thể phụ thuộc trust boundary và cấu hình propagator.

Nếu Query service tạo trace độc lập, vẫn có thể dùng Trace ID của request đó để liên kết logs. Tuy nhiên, sẽ khó nối với trace của thao tác từ trình duyệt/gateway nếu context không được truyền hoặc không được giữ.

## 7. Instrument storage calls và phân rã latency

Độ trễ Query thường chịu ảnh hưởng đáng kể từ storage. Một request tìm kiếm có thể gọi nhiều backend operation: tìm service, tìm trace theo bộ lọc, đọc các span theo Trace ID hoặc lấy dependency data. Hãy tạo span cho lời gọi storage ở mức đủ phân biệt thao tác.

Các thuộc tính có thể hữu ích:

| Thuộc tính | Ví dụ | Lưu ý |
|---|---|---|
| db.system | Tên loại backend | Dùng giá trị chuẩn hóa |
| db.namespace | Database/index namespace | Tránh ghi tenant nhạy cảm nếu không cần |
| server.address | Host hoặc service đích | Không đưa credential vào thuộc tính |
| rpc.system, rpc.method | Protocol và operation | Giúp phân loại call |
| http.request.method | GET/POST | Hữu ích nếu storage adapter dùng HTTP |
| error.type | Nhóm lỗi | Chuẩn hóa, tránh chứa raw message |
| server.port | Cổng backend | Không dùng thay định danh service |

Tên semantic convention có thể thay đổi theo phiên bản OpenTelemetry; hãy dùng schema phù hợp với instrumentation đang triển khai. Không ghi raw query, raw SQL, toàn bộ filter có dữ liệu người dùng hoặc payload response vào span mặc định.

Để phân rã latency, so sánh thời gian của server span với các child span. Nếu server span mất 2 giây nhưng storage span chỉ chiếm 100 ms, cần kiểm tra query planning, serialization, lock contention, CPU throttling hoặc các bước chưa được instrument. Nếu storage span chiếm 1,8 giây, chuyển điều tra sang backend, network, index/shard và query shape.

## 8. Phân biệt trace của Query service với trace mà Query service trả về

Jaeger Query service đọc trace của các ứng dụng được quan sát. Khi bật self-tracing, nó cũng có thể phát trace mô tả chính các request tới Query API. Đây là hai tập dữ liệu khác nhau:

- **Application traces:** trace nghiệp vụ mà người dùng tìm kiếm trong Jaeger.
- **Query service traces:** trace vận hành mô tả UI/API gọi Query service và Query service truy cập storage.

Nếu lưu cả hai vào cùng backend, cần có cách phân biệt service name, environment và telemetry scope. Ví dụ đặt service name riêng như jaeger-query hoặc tên nhất quán theo môi trường; không dùng cùng service name với ứng dụng nghiệp vụ.

Self-tracing có thể giúp phát hiện truy vấn chậm, nhưng không tự chứng minh dữ liệu application trace đang được ingest đúng. Nếu Query service gặp lỗi storage, trace vận hành của chính Query service có thể vẫn được gửi qua một pipeline khác; nếu cả hai dùng chung backend đang lỗi, telemetry chẩn đoán cũng có thể bị ảnh hưởng.

Với hệ thống quan trọng, cân nhắc đường xuất telemetry vận hành có tính độc lập hoặc có buffer phù hợp để vẫn quan sát được khi storage trace chính gặp sự cố. Mức độ tách biệt cần cân bằng với chi phí và độ phức tạp vận hành.

## 9. Sampling cho self-tracing

Nếu mỗi request Query API đều tạo nhiều span, ghi 100% có thể làm telemetry volume tăng nhanh, đặc biệt khi UI polling hoặc dashboard tự động refresh liên tục. Sampling cần dựa trên mục tiêu quan sát và khả năng backend.

Các chiến lược thường cân nhắc:

- **Head sampling theo tỷ lệ:** giữ một tỷ lệ request cố định hoặc theo service.
- **Parent-based sampling:** tôn trọng sampling decision của trace cha khi context đáng tin cậy.
- **Tail sampling:** quyết định sau khi thấy kết quả trace, ví dụ giữ trace lỗi hoặc chậm.
- **Rule-based filtering:** loại health check, readiness hoặc endpoint có giá trị chẩn đoán thấp nếu phù hợp.

Head sampling nhẹ và dễ dự đoán chi phí, nhưng không bảo đảm giữ lại mọi request lỗi hoặc chậm. Tail sampling có thể ưu tiên trace lỗi/chậm, nhưng cần buffer, memory và đủ thời gian gom các span của trace; triển khai phân tán cần bảo đảm các span cùng trace được xử lý theo chiến lược nhất quán.

Một chính sách minh họa:

| Loại request | Chính sách gợi ý để thử nghiệm |
|---|---|
| Health/readiness probe | Không ghi request trace hoặc chỉ giữ tỷ lệ rất thấp |
| Truy vấn thông thường | Sampling theo tỷ lệ đã đo |
| Request lỗi 5xx | Ưu tiên giữ nếu dùng tail sampling |
| Request vượt ngưỡng latency | Ưu tiên giữ nếu tail sampler hỗ trợ |
| Truy vấn quản trị hiếm | Có thể giữ tỷ lệ cao hơn để chẩn đoán |

Đây là chính sách thiết kế, không phải cấu hình mặc định của Jaeger. Hãy kiểm tra sampler, processor và khả năng tail sampling trong pipeline đang dùng. Không tuyên bố head sampler có thể giữ có chọn lọc request lỗi nếu quyết định đã được đưa ra trước khi request hoàn tất.

## 10. Kiểm soát cardinality và kích thước span

Chi phí không chỉ phụ thuộc số span. Kích thước attributes, events, links và resource metadata ảnh hưởng dung lượng truyền, lưu trữ và indexing. Một thuộc tính có cardinality cao cũng có thể làm metrics hoặc index tốn kém.

Nên ưu tiên:

- http.route đã chuẩn hóa thay cho URL đầy đủ.
- Tên operation hoặc query type thay cho raw query.
- Nhóm status/error type thay cho message tùy biến.
- Service name, environment và backend type có tập giá trị kiểm soát.
- Số lượng span và events phù hợp với mục tiêu điều tra.

Tránh mặc định thu thập:

- Trace ID hoặc Span ID như metric label.
- User ID, email, session ID hoặc token.
- Query string đầy đủ, raw SQL hoặc request/response body.
- Header chứa cookie, authorization hoặc thông tin cá nhân.
- Tên index hoặc tenant động có cardinality không kiểm soát.

Trace ID và Span ID vẫn cần để tương quan ở dạng trace context/log field, nhưng không nên biến chúng thành nhãn của mọi time series. Dùng exemplar hoặc cơ chế correlation chuyên biệt khi metrics backend hỗ trợ.

Giới hạn kích thước span và số event theo chính sách đã kiểm tra. Nếu processor loại thuộc tính hoặc event, hãy ghi nhận rõ để người vận hành hiểu vì sao trace không chứa dữ liệu mong đợi.

## 11. Ước tính và đặt ngân sách telemetry

Có thể ước tính sơ bộ lượng span phát sinh theo công thức:

~~~text
Spans mỗi ngày = request mỗi giây x span mỗi request x 86.400 x sampling ratio
Dung lượng thô mỗi ngày = spans mỗi ngày x kích thước trung bình của một span
~~~

Trong đó sampling ratio nằm trong khoảng từ 0 đến 1. Dung lượng thực tế còn phụ thuộc compression, index overhead, replication, retention, WAL và cấu trúc backend. Công thức chỉ dùng để lập kế hoạch ban đầu; cần đo bằng dữ liệu thực.

Ví dụ: Query service nhận trung bình 20 request/giây, mỗi request tạo 4 span, sampling 10%. Số span dự kiến mỗi ngày là 20 × 4 × 86.400 × 0,1 = 691.200 span. Nếu kích thước trung bình sau serialization là 1,5 KiB, dữ liệu thô khoảng 1 GiB/ngày trước overhead và replication.

Ngân sách nên gồm:

- Span/day và bytes/day.
- Chi phí ingest và storage theo retention.
- Số replica và hệ số replication.
- Metrics series/cardinality.
- Log volume và thời gian lưu.
- Chi phí query khi điều tra và dashboard polling.
- Headroom cho sự cố, burst và sampling tăng tạm thời.

Không đặt sampling chỉ dựa trên tỷ lệ phần trăm. Hãy tính số span thực tế và dung lượng sau khi áp dụng số replica, attributes và retention.

## 12. Retention và tách telemetry vận hành

Telemetry của Query service có thể có giá trị cao trong điều tra lỗi nhưng không nhất thiết cần giữ lâu như trace nghiệp vụ. Có thể đặt retention riêng cho service vận hành nếu storage và kiến trúc hỗ trợ phân vùng theo index, tenant hoặc policy.

Một cách phân lớp:

| Dữ liệu | Mục tiêu lưu giữ | Gợi ý |
|---|---|---|
| Query service error traces | Hỗ trợ điều tra lỗi và regression | Giữ lâu hơn trace thành công nếu chi phí cho phép |
| Query service success traces | Phân tích latency và hành vi bình thường | Sampling thấp hơn hoặc retention ngắn hơn |
| Metrics | SLO, capacity và trend | Downsample hoặc retention theo tầng |
| Logs vận hành | Chẩn đoán startup, auth, timeout và storage | Loại bỏ secret; retention theo policy |
| Application traces | Phân tích nghiệp vụ | Theo chính sách dữ liệu và yêu cầu sản phẩm |

Không tạo retention policy riêng nếu backend không hỗ trợ tách dữ liệu an toàn. Trước khi đổi retention, xác định cách phân biệt service vận hành với service nghiệp vụ và kiểm tra query UI có còn tìm được dữ liệu cần thiết.

## 13. Dashboard và cảnh báo cho Query service

Dashboard nên kết hợp RED, tài nguyên và storage dependency. Các panel hữu ích:

1. Request rate theo route/method.
2. Error rate theo status class và error type.
3. p50/p95/p99 latency theo route.
4. Active requests và request concurrency.
5. CPU, memory, throttling, restarts và OOM.
6. Storage request latency, timeout, retry và error.
7. Kích thước response và số trace/span trả về.
8. Span rate, sampled rate, dropped spans và exporter queue.
9. Telemetry bytes/day và ước tính retention cost.

Đặt alert theo SLO thay vì cảnh báo mọi dao động. Ví dụ: p95 Query latency vượt ngưỡng liên tục trong cửa sổ đủ dài; tỷ lệ 5xx tăng; storage timeout tăng; queue backlog tăng; hoặc telemetry volume vượt ngân sách.

Không đặt alert chỉ trên số lượng trace. Một ngày nhiều request hơn có thể là tăng trưởng bình thường; cần đối chiếu với error rate, latency, traffic baseline và chi phí trên mỗi request.

## 14. Quy trình bật self-observability theo từng bước

1. Ghi lại Jaeger v2 version, image digest, distribution và topology Query/storage.
2. Xác định metrics/logs hiện có và endpoint health thực tế.
3. Kiểm tra Query server có request tracing instrumentation hay cần instrument ở gateway/service wrapper.
4. Đặt service name riêng, ví dụ jaeger-query, cùng environment và version nhất quán.
5. Bảo đảm context propagation qua ingress, Query handler và storage client.
6. Chọn span boundaries có ý nghĩa: inbound request, query execution, storage call và response assembly.
7. Cấu hình exporter tới Collector/backend quan sát phù hợp; tránh vòng phụ thuộc làm mất telemetry khi storage chính lỗi.
8. Bắt đầu sampling thấp, đo span rate và tăng dần nếu cần.
9. Chuẩn hóa attributes, loại secret và giới hạn payload/cardinality.
10. Thiết lập retention, dashboard, alert và ngân sách bytes/day.
11. Gửi request thử nghiệm, lấy Trace ID và kiểm tra trace self-observability có thể truy vấn.
12. So sánh thời gian trong server span với storage child spans để xác nhận phân rã latency có ý nghĩa.

Sau khi bật, kiểm tra overhead bằng cách so sánh CPU, memory, latency và storage load trước/sau instrumentation. Nếu self-tracing làm Query service chậm hơn đáng kể, giảm sampling, số span hoặc kích thước attributes trước khi tăng tài nguyên một cách mù quáng.

## 15. Chẩn đoán khi không thấy trace của Query service

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Metrics có nhưng không có request trace | Chỉ internal metrics được bật; Query handler chưa instrument | Kiểm tra instrumentation và exporter traces |
| Trace có server span nhưng không có storage child span | Context không được truyền hoặc storage client chưa instrument | Kiểm tra propagator và client instrumentation |
| Trace bị đứt giữa gateway và Query | Header context bị xóa hoặc không extract | Kiểm tra traceparent/tracestate và proxy |
| Trace có nhưng thiếu lỗi/slow request | Head sampling loại trước khi biết kết quả | Dùng tail sampling nếu pipeline hỗ trợ hoặc điều chỉnh tỷ lệ |
| Span volume tăng đột biến | Polling, health checks, retry hoặc sampling thay đổi | Phân tích route, service và sampled rate |
| Metrics backend tăng cardinality | Dùng ID/URL động làm label | Chuẩn hóa route và bỏ label không giới hạn |
| Telemetry exporter lỗi cùng lúc storage lỗi | Dùng chung failure domain | Xem xét đường export/buffer độc lập |
| Query latency tăng sau instrumentation | Quá nhiều span/attributes hoặc exporter blocking | Đo overhead, sampling và queue behavior |
| Logs không liên kết được trace | Trace ID không được ghi hoặc field mapping sai | Kiểm tra structured logging và context injection |

Khi metrics vẫn có nhưng request traces không có, đừng mặc định Jaeger mất trace nghiệp vụ. Có thể chỉ là Query service chưa được instrument. Ngược lại, có request trace của Query service không chứng minh trace ứng dụng đang được ingest đầy đủ; hai luồng cần dashboard và SLO riêng.

## 16. Checklist tự truy vết Query service và kiểm soát chi phí

- [ ] Đã xác định rõ metrics nội bộ, logs và request traces là các tín hiệu riêng.
- [ ] Đã kiểm tra instrumentation thực tế của Query service theo đúng Jaeger v2 release/distribution.
- [ ] Metrics có request rate, error rate và latency histogram.
- [ ] Có metrics process, Kubernetes và storage dependency.
- [ ] Request trace bắt đầu tại ranh giới HTTP/gRPC phù hợp.
- [ ] Có span cho query execution và storage calls nếu instrumentation hỗ trợ.
- [ ] Context propagation được xác minh qua gateway và storage client.
- [ ] Service name của telemetry vận hành tách biệt với service nghiệp vụ.
- [ ] Health/readiness và polling được lọc hoặc sampling phù hợp.
- [ ] Sampling phân biệt giới hạn của head sampling và khả năng tail sampling.
- [ ] Attributes được chuẩn hóa; không đưa secret hoặc dữ liệu nhạy cảm vào span.
- [ ] Trace ID/Span ID không được dùng làm metric label cardinality cao.
- [ ] Đã ước tính span/day, bytes/day, replication và retention cost.
- [ ] Có dashboard RED, tài nguyên, storage latency, span rate và dropped spans.
- [ ] Alert dựa trên SLO và ngân sách telemetry.
- [ ] Đã kiểm tra đường export telemetry khi storage trace chính gặp sự cố.
- [ ] Đã đo overhead trước/sau khi bật self-tracing.
- [ ] Có runbook phân biệt lỗi instrumentation, exporter, context propagation và storage.

Tự truy vết Query service giúp giải thích độ trễ và lỗi của chính lớp đọc trace, trong khi metrics và logs cung cấp bức tranh tổng thể về tải và sự kiện. Để kiểm soát chi phí, hãy instrument các ranh giới có ý nghĩa, chọn sampling theo mục tiêu, giới hạn cardinality và kích thước span, rồi đo bytes/day cùng retention thực tế. Luôn xác minh khả năng self-instrumentation theo Jaeger v2 distribution đang chạy; không coi metrics nội bộ là bằng chứng rằng mọi Query request đã có distributed trace.
