# Phân biệt API ghi, API đọc, remote sampling và remote storage

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này phân biệt bốn bề mặt API có vai trò khác nhau trong Jaeger v2: API ghi trace, API đọc trace, API remote sampling và API remote storage. Các API này có thể cùng xuất hiện trong một triển khai nhưng phục vụ những luồng dữ liệu và nhóm thành phần khác nhau. Nhầm chúng với nhau dễ dẫn tới cấu hình sai endpoint, mở nhầm cổng mạng, kiểm tra sai bằng chứng hoặc cho rằng trace đã được lưu chỉ vì một API khác trả về thành công.

Jaeger v2 tiếp nhận telemetry theo mô hình OpenTelemetry Collector. Ứng dụng gửi span qua OTLP; pipeline xử lý và chuyển dữ liệu đến storage; Query service cung cấp API để tìm kiếm và đọc trace. Remote sampling cung cấp cấu hình sampling cho SDK hoặc sampler từ xa. Remote storage là hợp đồng tích hợp để Jaeger sử dụng một dịch vụ lưu trữ ở xa, tùy plugin và phiên bản. Hãy xem bốn API này như các ranh giới riêng: ingest dữ liệu, truy vấn dữ liệu, phân phối chính sách sampling và ủy quyền thao tác storage.

## 1. Bốn API trả lời bốn câu hỏi khác nhau

| Bề mặt API | Câu hỏi chính | Bên gọi thường gặp | Dữ liệu đi qua |
|---|---|---|---|
| API ghi (ingestion/write) | Làm thế nào gửi span vào Jaeger? | OpenTelemetry SDK, Collector hoặc gateway | Span/trace telemetry |
| API đọc (query/read) | Làm thế nào tìm và lấy trace đã lưu? | Jaeger UI, người vận hành, công cụ tích hợp | Kết quả tìm kiếm và chi tiết trace |
| Remote sampling | SDK nên lấy mẫu trace theo chính sách nào? | Remote sampler trong ứng dụng | Sampling strategy/configuration |
| Remote storage | Jaeger gọi dịch vụ storage ở xa bằng hợp đồng nào? | Jaeger storage/query components | Lệnh ghi, đọc, tìm kiếm hoặc metadata storage |

API ghi và API đọc nằm ở đường dữ liệu chính. Remote sampling là đường điều khiển chính sách ở phía instrumentation. Remote storage là ranh giới tích hợp giữa Jaeger và backend storage. Chúng không thay thế nhau:

- Gửi OTLP thành công không có nghĩa Query API đã tìm thấy trace.
- Query API đọc được trace không có nghĩa SDK đang nhận sampling strategy mới.
- Remote sampling trả cấu hình thành công không ghi span vào storage.
- Remote storage kết nối thành công không chứng minh endpoint OTLP hoặc Query API đã được cấu hình đúng.

Khi chẩn đoán, trước tiên hãy xác định thành phần nào đang gọi API nào và mục tiêu của request là gì.

## 2. API ghi trace: OTLP là đường ingest chính

Trong Jaeger v2, cách tích hợp tiêu chuẩn là gửi OpenTelemetry trace qua OTLP. OTLP có hai kiểu transport phổ biến:

- **OTLP/gRPC:** thường dùng cổng 4317 trong cấu hình mặc định của Collector.
- **OTLP/HTTP:** thường dùng cổng 4318; trace được gửi tới đường dẫn **/v1/traces**.

Cổng có thể thay đổi theo cấu hình deployment, Service, ingress hoặc gateway. Hãy xác minh listener thực tế thay vì giả định mọi cluster đều dùng mặc định.

Với OTLP/gRPC, client gọi phương thức Export của trace service trong OTLP protocol. Với OTLP/HTTP, client gửi POST tới /v1/traces trên endpoint OTLP HTTP. Payload có thể dùng protobuf hoặc JSON mapping của OTLP theo cấu hình client và receiver.

Ví dụ kiểm tra endpoint HTTP:

~~~bash
curl -i -X POST "http://jaeger-collector:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace-otlp.json
~~~

Tệp trace-otlp.json là payload OTLP JSON hợp lệ do client tạo. Ví dụ này minh họa đường gọi; nó không phải một API nhận document JSON tùy ý. Jaeger cần payload theo schema OTLP, bao gồm resource spans, scope spans và các trường span cần thiết.

Với gRPC, có thể kiểm tra kết nối và phương thức bằng công cụ tương thích gRPC khi có proto descriptors phù hợp. Reflection có thể bị tắt trong production, vì vậy không nên phụ thuộc reflection để xác định schema.

### API ghi không phải API lưu trữ trực tiếp

Receiver nhận span và chuyển chúng vào pipeline. Sau đó processors, batch, queue, exporter và storage writer có thể tiếp tục xử lý. Tùy cấu hình, receiver có thể trả response khi dữ liệu đã được chấp nhận ở một ranh giới pipeline, trước khi backend hoàn tất ghi.

Vì vậy, khi OTLP trả success, cần kiểm tra thêm:

- Có partial success hoặc span bị từ chối không?
- Receiver có chuyển dữ liệu vào đúng traces pipeline không?
- Processor có lọc hoặc loại span không?
- Exporter có gửi thành công tới storage không?
- Backend có trả lỗi ở cấp từng item không?
- Trace đã xuất hiện qua Query API chưa?

Không dùng OTLP response làm bằng chứng duy nhất cho durability hoặc query visibility.

## 3. API đọc trace: Jaeger Query API

Query API phục vụ Jaeger UI và các công cụ cần tìm kiếm hoặc lấy chi tiết trace đã được lưu. Với cấu hình HTTP API quen thuộc, các route thường gặp gồm:

| Route | Mục đích |
|---|---|
| GET /api/services | Liệt kê service có dữ liệu |
| GET /api/operations?service=... | Liệt kê operation của một service |
| GET /api/traces?service=... | Tìm trace theo service và các bộ lọc hỗ trợ |
| GET /api/traces/{traceID} | Lấy chi tiết trace theo Trace ID |
| GET /api/dependencies | Lấy dữ liệu quan hệ phụ thuộc service nếu backend và cấu hình hỗ trợ |

Các tham số tìm kiếm có thể gồm operation, khoảng thời gian, duration, tags và giới hạn kết quả. Tên tham số, định dạng tag, giới hạn truy vấn và route được hỗ trợ phải được xác minh theo phiên bản Jaeger Query đang chạy.

Ví dụ gọi API:

~~~bash
# Liệt kê service
curl "http://jaeger-query:16686/api/services"

# Liệt kê operation của checkout-api
curl "http://jaeger-query:16686/api/operations?service=checkout-api"

# Lấy trace theo Trace ID
curl "http://jaeger-query:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Địa chỉ và cổng trong ví dụ là minh họa. Query service có thể nằm sau ingress hoặc reverse proxy và dùng host, port, TLS, authentication hoặc URL prefix khác.

### Tìm kiếm và đọc chi tiết là hai thao tác khác nhau

GET /api/traces thường trả danh sách trace phù hợp với bộ lọc, trong khi GET /api/traces/{traceID} lấy nội dung chi tiết của một trace. Một kết quả tìm kiếm có thể chỉ chứa thông tin đủ để liệt kê và điều hướng; UI sau đó gọi API chi tiết để hiển thị cây span.

Nếu tìm kiếm không thấy trace, hãy kiểm tra time range, service, operation, tags, sampling, retention, index visibility và backend mà Query service đang sử dụng. Nếu đã có Trace ID nhưng API chi tiết trả not found, kiểm tra Trace ID, tenant/namespace, storage mapping và việc dữ liệu có thực sự được ghi hay chưa.

## 4. Remote sampling API: phân phối chính sách lấy mẫu

Sampling quyết định trace nào được giữ và gửi tiếp. Với head sampling, SDK hoặc sampler trong ứng dụng ra quyết định sớm khi trace bắt đầu. Remote sampling cho phép ứng dụng lấy chính sách từ một endpoint quản lý thay vì phải đóng cứng xác suất hoặc quy tắc trong từng binary.

Một remote sampler thường thực hiện các bước:

1. Gửi tên service hoặc định danh cần cấu hình tới endpoint sampling.
2. Nhận sampling strategy tương ứng.
3. Cập nhật hoặc cache strategy trong ứng dụng.
4. Áp dụng strategy cho các trace mới theo hành vi của sampler.
5. Làm mới cấu hình theo chu kỳ hoặc cơ chế refresh được hỗ trợ.

Trong hệ sinh thái Jaeger, endpoint remote sampling tương thích thường cung cấp strategy theo service; một số triển khai dùng route dạng **/sampling?service=service-name**. Route, port, response schema và cơ chế xác thực phải được xác minh theo remote-sampling extension và phiên bản Jaeger đang triển khai.

Strategy có thể mô tả xác suất lấy mẫu mặc định, rate limit hoặc quy tắc theo operation tùy loại sampler và phiên bản. Không giả định mọi sampler hỗ trợ mọi loại strategy. Một ứng dụng dùng OpenTelemetry SDK thuần cũng không tự động hiểu API sampling riêng của Jaeger; cần sampler hoặc bridge tương thích.

### Remote sampling không gửi span

Remote sampling API chỉ trả chính sách. Khi sampler quyết định giữ trace, SDK mới tiếp tục export span theo cấu hình OTLP. Nếu endpoint sampling lỗi, hành vi fallback phụ thuộc sampler: có thể tiếp tục dùng strategy cache, dùng giá trị mặc định hoặc áp dụng lỗi theo cấu hình. Hãy kiểm tra chính sách fallback để tránh sampling đột ngột về 0% hoặc 100%.

Không dùng response sampling làm bằng chứng rằng trace đã tới Jaeger. Sau khi policy được cập nhật, cần kiểm tra riêng OTLP export và storage.

## 5. Remote storage API: hợp đồng với backend ở xa

Remote storage là một kiểu tích hợp khác. Thay vì Jaeger truy cập trực tiếp database hoặc storage engine trong cùng process, Jaeger có thể gọi một storage service ở xa thông qua adapter/plugin thực hiện hợp đồng storage tương ứng.

Hợp đồng này có thể bao gồm các nhóm thao tác như:

- Ghi span hoặc trace.
- Tìm trace theo Trace ID.
- Tìm trace theo service, operation, thời gian, duration hoặc tags.
- Liệt kê service và operation.
- Lấy dữ liệu dependency nếu backend hỗ trợ.
- Lấy hoặc lưu metadata liên quan tới storage tùy khả năng plugin.

Trong các tích hợp remote storage của Jaeger, giao tiếp thường dựa trên một protocol dịch vụ riêng, phổ biến là gRPC với schema/version tương ứng của plugin. Không được suy ra route HTTP hay method cụ thể chỉ từ tên remote storage; hãy kiểm tra proto, package, version và tài liệu của plugin thực tế.

Remote storage API là ranh giới giữa Jaeger và storage adapter/service. Nó không phải endpoint OTLP để ứng dụng gửi trace, cũng không phải Query API mà trình duyệt UI gọi trực tiếp. Ở phía ứng dụng, vẫn có thể dùng OTLP; ở phía UI, vẫn có thể dùng Query API. Remote storage nằm giữa Jaeger và backend để thực hiện các thao tác storage.

### Những gì cần xác minh

- Jaeger v2 distribution có component hoặc adapter remote storage cần dùng không?
- Protocol và phiên bản schema nào được hỗ trợ?
- Storage service có triển khai đầy đủ các capability mà Jaeger Query cần không?
- Ghi thành công có trả kết quả item-level hay chỉ kết quả tổng thể?
- Có hỗ trợ tìm kiếm theo tags, service, operation và time range không?
- Authentication, TLS, timeout, retry và connection pooling được cấu hình ở đâu?
- Phiên bản client và server có tương thích không?

Một remote storage server có thể ghi được span nhưng không hỗ trợ một số kiểu tìm kiếm. Khi đó ingestion có thể thành công trong khi một số chức năng Query API không hoạt động hoặc trả kết quả không đầy đủ.

## 6. So sánh đường dữ liệu và đường điều khiển

Có thể nhóm bốn API thành hai loại luồng:

- **Data plane:** API ghi, API đọc và remote storage tham gia vận chuyển hoặc truy cập dữ liệu trace.
- **Control/configuration plane:** remote sampling phân phối chính sách quyết định dữ liệu nào được tạo và giữ.

Sơ đồ logic:

~~~text
                   CONTROL / CONFIGURATION
Ứng dụng sampler <------ Remote sampling API
       |
       | trace được sampler giữ
       v
                    DATA PLANE
Ứng dụng -- OTLP write --> Jaeger v2 pipeline
                                |
                                v
                         Storage adapter
                                |
                     +----------+----------+
                     |                     |
              Local backend        Remote storage API
                     |                     |
                     +----------+----------+
                                |
                                v
                         Jaeger Query API
                                |
                                v
                            Jaeger UI
~~~

Sơ đồ chỉ mô tả vai trò. Một deployment có thể dùng local backend, remote storage hoặc backend extension khác; không nhất thiết có cả hai nhánh. Query API có thể truy cập storage qua adapter trong cùng process hoặc qua remote service.

Remote sampling ảnh hưởng số trace được giữ ở phía SDK, từ đó ảnh hưởng lượng dữ liệu tới API ghi. Remote storage ảnh hưởng cách Jaeger ghi và đọc dữ liệu ở phía backend. Hai chức năng này nằm ở hai ranh giới khác nhau.

## 7. Endpoint, cổng và bảo mật

Không nên mở tất cả API ra cùng một mạng hoặc dùng chung quyền truy cập. Mỗi bề mặt có nhóm caller và mức độ nhạy cảm khác nhau.

| API | Caller cần truy cập | Kiểm soát cần xem |
|---|---|---|
| OTLP write | Ứng dụng, agent, gateway, Collector | TLS/mTLS, xác thực, giới hạn payload, network policy, rate limit |
| Query API | UI, người vận hành, công cụ truy vấn | Authentication, authorization, tenant isolation, query limits |
| Remote sampling | SDK/sampler được phép nhận policy | Chỉ cho service được cấp quyền, TLS, xác thực và cache/fallback |
| Remote storage | Jaeger storage/query components | Service identity, mTLS, quyền tối thiểu, timeout và retry |

Cổng mặc định thường gặp của OTLP là 4317/gRPC và 4318/HTTP; Query service thường được triển khai với HTTP endpoint riêng, ví dụ cổng 16686 trong cấu hình quen thuộc. Những giá trị này có thể thay đổi trong Jaeger v2 distribution và deployment. Remote sampling và remote storage cũng có endpoint riêng theo extension/plugin; hãy lấy từ cấu hình đang chạy.

Các nguyên tắc bảo mật:

- Không để Query API công khai nếu chưa có authentication và authorization phù hợp.
- Không cho mọi workload ghi OTLP vào endpoint nội bộ nếu không có network policy.
- Bảo vệ remote sampling để workload ngoài phạm vi không thể thay đổi hoặc đọc policy.
- Dùng TLS/mTLS cho remote storage và xác thực danh tính giữa các service.
- Không đặt credential trong URL query string hoặc log.
- Giới hạn payload, request rate, thời gian truy vấn và concurrency.
- Tách quyền ingest, query, sampling administration và storage administration khi kiến trúc hỗ trợ.

## 8. Phân biệt lỗi theo từng API

| Triệu chứng | API cần kiểm tra trước | Kiểm tra tiếp theo |
|---|---|---|
| Ứng dụng không gửi được span | OTLP write | DNS, listener, TLS, auth, payload, receiver logs |
| OTLP trả success nhưng không tìm thấy trace | Write pipeline và Query API | Partial success, processor/filter, queue, exporter, storage, refresh |
| Jaeger UI không liệt kê service | Query API | Storage reader, service index/metadata, time range và backend |
| Có service nhưng không có operation | Query API | Operation metadata, span kind, filters và compatibility |
| SDK không lấy được policy | Remote sampling | Endpoint, service name, response schema, auth, fallback |
| Sampling rate không như mong đợi | Remote sampling và SDK sampler | Cache/refresh, strategy type, sampler support và local override |
| Jaeger ghi được nhưng query thiếu tính năng | Remote storage | Capability implementation, query methods, schema version |
| Storage service timeout | Remote storage | Network, TLS, server health, connection pool, retry |
| Trace có ít span hơn dự kiến | API ghi và sampling | Sampling decision, context propagation, partial rejection và exporter drops |

Chẩn đoán theo API giúp tránh xử lý sai tầng. Ví dụ, thay đổi sampling policy không khắc phục được Query API trỏ sai backend. Tăng retry OTLP không sửa được remote storage reader thiếu capability. Tăng thời gian query không làm SDK bắt đầu export trace đã bị sampler loại.

## 9. Ví dụ luồng hoàn chỉnh: từ sampling tới đọc trace

Giả sử service checkout-api dùng remote sampler và gửi trace tới Jaeger v2:

1. SDK khởi tạo sampler có hỗ trợ remote strategy.
2. Sampler yêu cầu policy cho checkout-api từ remote sampling endpoint.
3. Sampler nhận strategy và cache theo chu kỳ cấu hình.
4. Một request checkout bắt đầu; sampler quyết định giữ trace.
5. SDK kết thúc span và gửi OTLP tới receiver của Jaeger v2.
6. Jaeger pipeline xử lý batch và chuyển span tới storage adapter.
7. Storage adapter ghi dữ liệu vào backend cục bộ hoặc gọi remote storage service.
8. Backend xác nhận ghi; sau đó dữ liệu trở nên query-visible theo cơ chế index/refresh của backend.
9. Jaeger UI gọi Query API để tìm trace theo service/operation/time range.
10. Khi người dùng mở trace, UI gọi Query API theo Trace ID để lấy span chi tiết.

Ở đây có ít nhất bốn ranh giới có thể lỗi độc lập: remote sampling, OTLP write, storage write/remote storage và Query API. Việc một bước thành công không chứng minh tất cả bước sau đã thành công.

Nếu SDK lấy được strategy nhưng không export OTLP, trace vẫn không xuất hiện. Nếu OTLP nhận span nhưng storage write lỗi, Query API không có dữ liệu mới. Nếu storage đã ghi nhưng Query API kết nối nhầm backend, UI vẫn không tìm thấy trace. Nếu trace bị sampler loại, không có request OTLP cho trace đó để tìm trong storage.

## 10. Ví dụ kiểm tra từng bề mặt API

Có thể dùng một bộ kiểm tra độc lập theo từng vai trò. Thay host, port, path và credential bằng cấu hình của deployment:

~~~bash
# 1. Kiểm tra Query API có phản hồi
curl -i "http://jaeger-query:16686/api/services"

# 2. Kiểm tra OTLP/HTTP receiver có listener
curl -i "http://jaeger-collector:4318/"

# 3. Kiểm tra remote sampling endpoint theo cấu hình thực tế
curl -i "http://jaeger-sampling:5778/sampling?service=checkout-api"

# 4. Kiểm tra remote storage service
# Dùng grpcurl hoặc client tương thích với proto/version của plugin.
~~~

Lưu ý:

- Query API trả 200 cho /api/services chỉ chứng minh route query phản hồi; danh sách rỗng vẫn có thể là kết quả hợp lệ khi storage chưa có dữ liệu.
- Gọi GET vào root OTLP/HTTP không phải bài kiểm tra ghi span. Để xác minh write path, phải gửi payload OTLP hợp lệ tới /v1/traces.
- Remote sampling endpoint cần đúng service name và response schema mà sampler hiểu.
- Remote storage cần client/proto đúng phiên bản; không thể xác minh chỉ bằng một HTTP GET tùy ý.
- Kiểm tra health endpoint của process không thay thế kiểm tra chức năng từng API.

Đối với remote storage, hãy dùng một trace thử nghiệm đã biết và kiểm tra cả ghi lẫn đọc qua đường tích hợp Jaeger. Đối với remote sampling, kiểm tra strategy trả về và xác nhận SDK thực sự áp dụng strategy mới thay vì chỉ xác nhận endpoint có phản hồi.

## 11. Tương thích phiên bản và thay đổi API

Jaeger v2 dựa trên OpenTelemetry Collector và các extension. Cấu hình component, endpoint, storage adapter, remote sampling và API có thể thay đổi theo release hoặc distribution. Không sao chép một cấu hình Jaeger v1 sang v2 rồi mặc định mọi route và protocol vẫn giữ nguyên.

Trước khi tích hợp:

1. Ghi lại phiên bản Jaeger v2, image digest và distribution.
2. Xác minh OTLP receiver được bật và listener thực tế.
3. Đọc tài liệu Query API của đúng phiên bản.
4. Xác định remote sampling extension/API có được đóng gói và sampler phía client có tương thích không.
5. Xác định remote storage plugin/API, proto version và capability được hỗ trợ.
6. Kiểm tra authentication, TLS, timeout và network route.
7. Kiểm tra API contract trong môi trường staging trước khi nâng cấp production.

Đặc biệt, phân biệt tài liệu API ổn định với API nội bộ hoặc plugin-specific. Nếu integration sử dụng gRPC proto riêng, cần quản lý version của proto và client/server cùng nhau. Nếu Query API đứng sau reverse proxy có URL prefix, cấu hình UI và công cụ truy vấn phải dùng đúng prefix.

## 12. Quy trình thiết kế và xác minh API

1. Liệt kê caller của bốn bề mặt: SDK/Collector, UI/operator, sampler và storage adapter.
2. Ghi endpoint, protocol, port, TLS và authentication cho từng bề mặt.
3. Kiểm tra OTLP write bằng một trace thử nghiệm và xác nhận receiver/partial success.
4. Kiểm tra storage writer/backend để xác minh span đã được ghi.
5. Dùng Query API liệt kê service, operation, tìm trace và đọc trace theo ID.
6. Kiểm tra remote sampling response cho đúng service; xác nhận sampler áp dụng policy.
7. Kiểm tra remote storage bằng client/proto tương thích; thử cả write, read và capability tìm kiếm.
8. Đối chiếu lỗi với đúng tầng API, không thay đổi sampling để sửa lỗi storage hoặc query.
9. Kiểm tra quyền truy cập và giới hạn mạng theo caller.
10. Ghi lại version, contract, endpoint và kết quả kiểm thử để hỗ trợ nâng cấp.

## 13. Checklist phân biệt bốn bề mặt API

- [ ] API ghi được xác định là OTLP/gRPC hoặc OTLP/HTTP và đúng listener.
- [ ] OTLP/HTTP dùng /v1/traces với payload theo schema OTLP.
- [ ] OTLP response được kiểm tra cả partial success và số span bị từ chối.
- [ ] API đọc được xác định theo Query service và route của đúng phiên bản.
- [ ] Đã phân biệt tìm kiếm trace với lấy chi tiết trace theo Trace ID.
- [ ] Remote sampling endpoint trả strategy mà sampler phía ứng dụng hiểu.
- [ ] Đã kiểm tra chu kỳ refresh, cache và fallback của remote sampler.
- [ ] Remote sampling không bị nhầm với API ghi trace.
- [ ] Remote storage được xác định theo adapter/plugin và protocol/schema version.
- [ ] Đã kiểm tra cả write capability và read/search capability của remote storage.
- [ ] Đã phân biệt remote storage với Query API công khai cho UI.
- [ ] Mỗi API có caller, TLS/authentication và network policy phù hợp.
- [ ] Cổng và route được lấy từ cấu hình deployment thực tế, không giả định mặc định.
- [ ] Đã kiểm thử từng API độc lập rồi kiểm thử luồng end-to-end.
- [ ] Kết quả được ghi theo phiên bản Jaeger v2 và distribution đang chạy.

API ghi đưa span vào pipeline; API đọc tìm và trả trace đã lưu; remote sampling phân phối chính sách quyết định trace nào được giữ; remote storage cho Jaeger một hợp đồng để ghi và truy vấn dữ liệu qua backend ở xa. Khi xác định đúng caller, protocol, endpoint và ranh giới xác nhận của từng API, người vận hành có thể kiểm tra từng lớp độc lập rồi nối chúng thành một luồng end-to-end có thể quan sát và chẩn đoán.
