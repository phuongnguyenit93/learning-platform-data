# Tra cứu dịch vụ, thao tác và thông tin phụ thuộc qua giao diện hỗ trợ

Khi điều tra một request trong Jaeger, bước đầu tiên thường là xác định service nào phát sinh trace và operation nào cần tìm. Jaeger UI cung cấp trang Search để lọc trace theo service, operation, khoảng thời gian, duration và tags. Từ kết quả tìm kiếm, người vận hành mở trace để xem span và quan hệ gọi giữa các thành phần. Một số phiên bản hoặc cấu hình giao diện còn cung cấp trang Dependencies/Service Graph để xem quan hệ phụ thuộc đã được tổng hợp giữa các service.

Các danh sách service và operation trong Jaeger được hình thành từ dữ liệu trace đã ingest và còn nằm trong storage. Chúng không nhất thiết là danh mục service đầy đủ của toàn bộ hệ thống. Một service chưa gửi trace, bị sampling loại, đã hết retention hoặc không có span phù hợp có thể không xuất hiện trong danh sách.

Bài này hướng dẫn cách tra cứu qua giao diện, giải thích các bộ lọc quan trọng, chỉ ra API mà giao diện sử dụng và cách đọc thông tin phụ thuộc. Mục tiêu là đi từ một service hoặc operation có dấu hiệu bất thường đến trace cụ thể, sau đó xác minh dependency liên quan.

## Service, operation và dependency trong Jaeger

Ba khái niệm này trả lời các câu hỏi khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Service | Thành phần phát span, thường được nhận diện bằng resource attribute `service.name` | `checkout-api`, `payment-service` |
| Operation | Tên thao tác được ghi trong span, thường là HTTP route, RPC method hoặc tác vụ nội bộ | `POST /checkout`, `AuthorizePayment` |
| Dependency | Quan hệ giữa các service khi một service gọi hoặc phụ thuộc vào service khác | `checkout-api` gọi `payment-service` |

Service name thường đến từ OpenTelemetry Resource. Cần đặt `service.name` ổn định và duy nhất trong phạm vi môi trường phù hợp. Nếu nhiều ứng dụng cùng dùng một tên, kết quả tìm kiếm có thể gộp dữ liệu của chúng. Nếu tên thay đổi theo Pod, host hoặc phiên bản triển khai, một service logic có thể bị chia thành nhiều mục.

Operation name là tên span. Một service có thể có nhiều operation và một operation name có thể xuất hiện ở nhiều loại span. Khi cần phân biệt lời gọi đến và lời gọi đi, hãy xem Span Kind như SERVER, CLIENT, PRODUCER hoặc CONSUMER nếu UI/API của phiên bản đang dùng hỗ trợ bộ lọc này.

Dependency mô tả quan hệ giữa service trong dữ liệu tracing. Nó có thể được suy ra từ quan hệ span cha-con, service name và các span thể hiện lời gọi qua ranh giới dịch vụ. Dependency graph là góc nhìn tổng hợp; trace riêng lẻ vẫn là nơi xác minh một request thực sự đi qua những span nào.

## Bắt đầu từ trang Search trong Jaeger UI

Mở Jaeger UI và chọn trang Search. Giao diện thường cho phép chọn:

- **Service**: service cần tìm.
- **Operation**: thao tác thuộc service đã chọn.
- **Lookback/time range**: khoảng thời gian cần khảo sát.
- **Tags**: điều kiện dựa trên span attributes/tags.
- **Min duration / Max duration**: giới hạn thời lượng span hoặc trace theo cách UI hỗ trợ.
- **Limit**: số trace tối đa trả về.

Tên trường và cách bố trí có thể thay đổi theo phiên bản Jaeger UI. Hãy đọc nhãn trên UI đang triển khai và dùng API tương ứng với phiên bản Query Service đó.

### Chọn service

Mở danh sách Service và chọn tên service cần điều tra, ví dụ `checkout-api`. Danh sách thường được Query Service lấy từ trace storage trong dữ liệu hiện có.

Nếu không thấy service:

1. Kiểm tra ứng dụng có gửi span đến đúng Jaeger endpoint không.
2. Kiểm tra resource attribute `service.name` có được đặt không.
3. Mở rộng time range để bao phủ thời điểm phát sinh request.
4. Kiểm tra sampling, filter và retention có loại dữ liệu trước khi truy vấn không.
5. Xác nhận Jaeger Query đang đọc đúng backend và namespace/index.

Service list không phải service discovery của Kubernetes. Việc một service tồn tại trong cluster không có nghĩa nó sẽ xuất hiện trong Jaeger; service cần phát trace được ingest và lưu trong backend.

### Chọn operation

Sau khi chọn service, mở danh sách Operation. Jaeger trả về các operation được quan sát cho service đó trong storage. Chọn operation cụ thể để thu hẹp trace, ví dụ `POST /checkout`.

Operation name nên ổn định và có cardinality hợp lý. Với HTTP server, dùng route template như `/orders/{orderId}` thay vì path có ID thực tế. Nếu mỗi request tạo operation name khác nhau, danh sách sẽ khó sử dụng và việc tổng hợp hiệu năng sẽ bị phân mảnh.

Nếu operation không xuất hiện:

- Xác nhận đã chọn đúng service.
- Kiểm tra span name thực tế trong một trace bất kỳ.
- Kiểm tra span kind nếu operation được lọc theo CLIENT/SERVER.
- Xác nhận instrumentation có tạo span cho route hoặc method đó.
- Mở rộng time range nếu operation chỉ xuất hiện trong một giai đoạn ngắn.

### Chọn khoảng thời gian

Time range quyết định dữ liệu nào được đưa vào tìm kiếm. Hãy bắt đầu bằng khoảng thời gian bao phủ cảnh báo hoặc thời điểm request lỗi, sau đó thu hẹp khi đã xác định được service và operation.

Các lưu ý:

- Dùng cùng múi giờ khi đối chiếu với log và dashboard khác.
- Tính đến độ trễ ingest và refresh của backend.
- Span đến muộn có thể xuất hiện sau khi truy vấn lần đầu.
- Retention có thể khiến trace cũ không còn trong storage.
- Khoảng thời gian quá rộng có thể làm truy vấn chậm hoặc trả về nhiều kết quả khó đọc.

Nếu UI có preset như Last 1 hour hoặc Last 24 hours, hãy xác nhận preset đó phù hợp với thời điểm sự cố. Với điều tra hồi cứu, chọn khoảng thời gian tùy chỉnh thay vì chỉ dựa vào preset mặc định.

## Lọc trace bằng tags và duration

### Tags/attributes

Tags trong Jaeger là các thuộc tính được ghi trên span. Với OpenTelemetry, nhiều thuộc tính dùng semantic conventions, chẳng hạn HTTP method, response status, RPC method hoặc database operation.

Ví dụ điều kiện có thể dùng khi UI hỗ trợ:

| Mục tiêu | Attribute/tag ví dụ | Cách dùng |
| --- | --- | --- |
| Tìm request HTTP lỗi | `http.response.status_code` | Lọc theo mã lỗi phù hợp với instrumentation |
| Tìm route | `http.route` | Thu hẹp vào endpoint cụ thể |
| Tìm RPC method | `rpc.method` | Tìm thao tác RPC |
| Tìm loại lỗi | `error.type` | Nhóm span theo loại exception/lỗi |
| Tìm database operation | `db.operation.name` | Tập trung vào thao tác database |

Tên attribute thực tế phụ thuộc phiên bản semantic conventions và thư viện instrumentation. Một số UI hoặc storage backend chỉ index một tập tag nhất định; attribute có trong span detail chưa chắc dùng được trong ô tìm kiếm. Nếu filter không trả kết quả, mở một trace mẫu và xác minh key/value trước.

Không đưa trace ID, request ID, user ID hoặc URL có giá trị duy nhất vào điều kiện tổng hợp thường xuyên nếu backend không được thiết kế cho cardinality đó. Với điều tra một request đã biết, tìm trực tiếp theo trace ID thường phù hợp hơn.

### Min duration và Max duration

Duration filter giúp tìm trace nhanh/chậm theo mục tiêu:

- Dùng min duration để tập trung vào request chậm hơn ngưỡng.
- Dùng max duration để loại các trace quá dài khi muốn xem nhóm request bình thường.
- Kết hợp duration với service, operation và time range để tránh kết quả quá rộng.

Hãy nhớ duration trong kết quả tìm kiếm có thể là thời lượng trace/root span theo semantics của Query Service, trong khi duration của một span con là một giá trị khác. Khi mở trace, đọc timeline để xác định span nào thực sự chi phối thời gian hoàn tất.

### Giới hạn số kết quả

Limit giảm số trace trả về và giúp UI dễ xử lý. Khi điều tra, bắt đầu với một số lượng vừa phải rồi điều chỉnh time range hoặc tags nếu kết quả không đại diện. Limit thấp không chứng minh chỉ có từng đó request; nó chỉ giới hạn kết quả hiển thị/trả về.

## Đọc kết quả và mở trace

Sau khi chạy tìm kiếm, danh sách kết quả thường thể hiện service, operation, thời điểm, duration và trạng thái/tag nổi bật tùy phiên bản UI.

Khi chọn một trace:

1. Xác nhận root span thuộc service và operation mong muốn.
2. Xem tổng duration và trạng thái lỗi.
3. Mở timeline để quan sát thời điểm bắt đầu, thời lượng và quan hệ lồng nhau.
4. Mở span detail để đọc attributes, events và status.
5. Xác định span CLIENT hoặc SERVER thể hiện dependency đang điều tra.
6. So sánh với trace thành công hoặc trace cùng operation ở thời điểm bình thường.

Nếu trace có nhiều nhánh song song, không cộng duration của mọi span để tính latency tổng. Hãy xác định nhánh nằm trên critical path và kiểm tra service nào khiến root span phải chờ.

### Tìm theo trace ID

Nếu log ứng dụng có ghi trace ID, đây thường là cách nhanh nhất để mở đúng trace. Dùng chức năng tìm theo trace ID của UI hoặc endpoint trace detail mà Query Service cung cấp. Trace ID phải được giữ nguyên qua context propagation; nếu downstream tạo trace mới, trace có thể bị tách thành hai phần và không xuất hiện dưới cùng một ID.

Không nhầm trace ID với span ID. Trace ID nhận diện toàn bộ trace; span ID nhận diện một thao tác trong trace.

## Tra cứu bằng Query API mà UI sử dụng

Jaeger Query Service cung cấp API để lấy danh sách service, operation, trace và dependency. UI thường gọi các endpoint này thay cho việc truy cập trực tiếp Elasticsearch/OpenSearch. Dùng Query API giúp script hoặc công cụ nội bộ thực hiện các thao tác tương tự UI, đồng thời giữ storage abstraction của Jaeger.

Các endpoint phổ biến:

| Endpoint | Mục đích |
| --- | --- |
| `GET /api/services` | Liệt kê service có trong dữ liệu trace |
| `GET /api/operations?service=...` | Liệt kê operation của service |
| `GET /api/traces` | Tìm trace theo service, operation, time range, tags và giới hạn |
| `GET /api/traces/{traceID}` | Lấy trace theo ID |
| `GET /api/dependencies` | Lấy quan hệ phụ thuộc đã được tổng hợp trong khoảng thời gian |

Các đường dẫn trên là Query API phổ biến của Jaeger. Kiểm tra API reference của đúng phiên bản Jaeger v2 đang chạy vì tham số, response schema và tính năng có thể thay đổi.

### Liệt kê service

~~~bash
curl --fail --silent \
  "http://jaeger-query:16686/api/services"
~~~

Response thường chứa danh sách service name trong trường dữ liệu trả về. Danh sách phản ánh trace còn được backend cung cấp cho Query Service, không phải toàn bộ service đã đăng ký trong hạ tầng.

### Liệt kê operation của một service

~~~bash
curl --get --fail --silent \
  --data-urlencode "service=checkout-api" \
  "http://jaeger-query:16686/api/operations"
~~~

Nếu Query API phiên bản đang dùng hỗ trợ `spanKind`, có thể thêm điều kiện để phân biệt operation theo loại span:

~~~bash
curl --get --fail --silent \
  --data-urlencode "service=checkout-api" \
  --data-urlencode "spanKind=server" \
  "http://jaeger-query:16686/api/operations"
~~~

Hãy xác nhận giá trị enum mà phiên bản API chấp nhận. Không tự giả định mọi phiên bản dùng cùng cách viết hoặc cùng tập span kind.

### Tìm trace theo service và operation

~~~bash
curl --get --fail --silent \
  --data-urlencode "service=checkout-api" \
  --data-urlencode "operation=POST /checkout" \
  --data-urlencode "lookback=1h" \
  --data-urlencode "limit=20" \
  "http://jaeger-query:16686/api/traces"
~~~

Ví dụ trên minh họa cách truyền query parameters bằng `--data-urlencode` để tránh lỗi khi operation chứa dấu cách hoặc ký tự đặc biệt. Các tham số thời gian có thể khác theo API version; với truy vấn cần khoảng thời gian tuyệt đối, sử dụng đúng `start` và `end` cùng đơn vị được tài liệu Query API phiên bản đó quy định.

### Tìm trace theo tags

Một số phiên bản Query API nhận `tags` dưới dạng JSON được URL-encode. Ví dụ minh họa:

~~~bash
curl --get --fail --silent \
  --data-urlencode "service=checkout-api" \
  --data-urlencode "tags={\"http.response.status_code\":\"500\"}" \
  "http://jaeger-query:16686/api/traces"
~~~

Giá trị tag và kiểu dữ liệu phải khớp span đã ghi và khả năng tìm kiếm của backend. Không phải mọi attribute đều được index hoặc hỗ trợ query giống nhau. Nếu UI không tìm thấy kết quả, kiểm tra span detail và API reference của phiên bản đang triển khai.

### Lấy trace theo ID

~~~bash
curl --fail --silent \
  "http://jaeger-query:16686/api/traces/<trace-id>"
~~~

Thay `<trace-id>` bằng trace ID thực tế. Endpoint này hữu ích khi trace ID đã được ghi trong log hoặc được chuyển từ hệ thống hỗ trợ sự cố. Nếu không tìm thấy, kiểm tra trace ID, backend, retention, sampling và thời điểm dữ liệu được ghi.

## Tra cứu thông tin phụ thuộc giữa các service

Dependency graph giúp trả lời câu hỏi service nào gọi service nào trong dữ liệu trace đã tổng hợp. Ví dụ:

~~~mermaid
flowchart LR
    A["web-gateway"] --> B["checkout-api"]
    B --> C["order-service"]
    C --> D["inventory-service"]
    C --> E["payment-service"]
    E --> F["payment-provider"]
~~~

Trong sơ đồ này, cạnh biểu diễn quan hệ gọi giữa các service. Hướng cạnh thường đi từ service gọi đến service được gọi. Tên service và số lượng call phụ thuộc dữ liệu trace, cách instrumentation và bộ tổng hợp dependency.

### Dependencies view có điều kiện

Không phải mọi Jaeger deployment đều có dependency graph sẵn sàng. Giao diện chỉ có thể hiển thị khi:

- Phiên bản Jaeger UI có trang Dependencies/Service Graph hoặc mục tương ứng.
- Menu liên quan được bật trong UI config nếu phiên bản yêu cầu.
- Backend có dependency data cho khoảng thời gian được chọn.
- Pipeline/job tạo dependency data đang chạy và ghi vào storage tương thích.
- Query Service đọc đúng backend và dữ liệu dependency chưa hết retention.

Ở các triển khai Jaeger truyền thống, dependency data thường được tính từ trace bằng một job riêng, chẳng hạn Spark dependency job, rồi ghi vào dependency storage. Với Jaeger v2, hãy xác minh cơ chế được hỗ trợ trong phiên bản và backend đang dùng; đừng giả định chỉ bật UI là tự tạo ra đồ thị.

### API lấy dependency

Query API phổ biến cung cấp endpoint:

~~~text
GET /api/dependencies?endTs=<timestamp>&lookback=<duration>
~~~

`endTs` xác định thời điểm kết thúc của khoảng khảo sát; `lookback` xác định độ dài khoảng thời gian lùi về trước. Đơn vị và kiểu timestamp cần kiểm tra theo API reference của phiên bản triển khai.

Ví dụ minh họa:

~~~bash
curl --get --fail --silent \
  --data-urlencode "endTs=<end-timestamp>" \
  --data-urlencode "lookback=<lookback-value>" \
  "http://jaeger-query:16686/api/dependencies"
~~~

Response thường chứa các cặp service cha/con cùng số lượng call trong khoảng thời gian. Dùng kết quả để xem service nào có nhiều dependency, nhưng mở trace cụ thể để xác nhận quan hệ và đường đi của request.

### Đọc dependency graph đúng cách

Khi xem graph:

1. Chọn time range tương ứng với giai đoạn cần điều tra.
2. Tìm service đầu vào hoặc service có lỗi/latency tăng.
3. Theo hướng cạnh để xác định dependency downstream.
4. Chọn một cạnh đáng chú ý và mở trace đại diện nếu UI hỗ trợ liên kết.
5. So sánh call count và trace với metrics request rate của service.
6. Xác nhận service name, client/server spans và context propagation.

Graph tổng hợp không chứng minh mọi request đều đi qua cùng một dependency. Các nhánh tùy chọn, retry, fan-out và xử lý bất đồng bộ có thể làm quan hệ phức tạp hơn sơ đồ tổng quan.

## Giới hạn của danh sách và dependency data

Service/operation list và dependency graph đều bị ảnh hưởng bởi dữ liệu tracing:

- **Sampling**: nếu chỉ giữ một phần trace, danh sách và số lượng dependency phản ánh phần mẫu đó.
- **Retention**: dữ liệu cũ bị xóa khỏi storage sẽ không còn đóng góp vào truy vấn.
- **Instrumentation**: thiếu span client/server hoặc `service.name` không nhất quán làm quan hệ bị thiếu hoặc sai.
- **Context propagation**: trace bị tách ID làm mất quan hệ cha-con xuyên service.
- **Late arrival**: span đến sau thời điểm dependency job đã chạy có thể chưa xuất hiện trong kết quả tổng hợp.
- **Cardinality**: operation name hoặc service name thay đổi liên tục làm danh sách phân mảnh.
- **Async messaging**: producer/consumer có thể liên kết bằng span link thay vì quan hệ cha-con trực tiếp; graph có thể biểu diễn khác tùy cách tổng hợp.

Không dùng dependency graph làm danh mục kiến trúc chính thức hoặc số liệu traffic tuyệt đối nếu dữ liệu đầu vào đã sampling. Với traffic và SLO, đối chiếu metrics; với đường đi một request, dùng trace; với cấu trúc triển khai, dùng service catalog hoặc nền tảng hạ tầng.

## Chẩn đoán khi không tìm thấy service, operation hoặc dependency

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Service không có trong dropdown | Chưa có trace, `service.name` thiếu/sai, sampling hoặc retention | Kiểm tra OTLP ingest, resource attributes, time range và storage |
| Operation list trống | Chọn sai service, chưa có span hoặc span name khác | Mở trace mẫu và kiểm tra span name |
| Operation bị trùng hoặc phân mảnh | Tên route chứa ID động hoặc instrumentation không thống nhất | Chuẩn hóa operation name theo route template |
| Search trả ít trace | Time range hẹp, limit thấp, sampling hoặc filter quá chặt | Nới time range, kiểm tra tags và sampling |
| Tìm theo tag không có kết quả | Key/value sai, kiểu dữ liệu không khớp hoặc tag không được index | Mở span detail và kiểm tra query support của backend |
| Trace mở được nhưng thiếu span | Downstream chưa export, context propagation đứt hoặc sampling | Đối chiếu trace ID, SDK export và client/server spans |
| Không thấy Dependencies tab | UI version không có hoặc menu chưa bật | Kiểm tra phiên bản và UI configuration |
| Dependencies tab trống | Chưa tạo dependency data hoặc time range không có dữ liệu | Kiểm tra job/connector tổng hợp và dependency storage |
| Graph thiếu một service | Service không có span phù hợp hoặc dữ liệu đã hết retention | Kiểm tra resource attributes, sampling và storage |
| Graph có cạnh bất thường | Service name không nhất quán hoặc instrumentation đặt sai kind | Mở trace đại diện và kiểm tra span relationships |

## Quy trình điều tra mẫu

Giả sử dashboard metrics báo P95 của `checkout-api` tăng và error rate của `payment-service` cao hơn bình thường.

1. Mở Jaeger Search và chọn `checkout-api`.
2. Chọn operation `POST /checkout`.
3. Đặt time range trùng với thời gian dashboard ghi nhận bất thường.
4. Thêm tag phù hợp nếu cần, ví dụ HTTP status hoặc error type.
5. Mở một trace chậm và xác định span CLIENT gọi `payment-service`.
6. Kiểm tra span CLIENT duration, status và events.
7. Nếu có server span tương ứng ở `payment-service`, so sánh thời gian hai phía.
8. Mở Dependencies view nếu deployment có dữ liệu; kiểm tra cạnh `checkout-api` → `payment-service`.
9. So sánh với trace thành công và metrics của payment provider/database.
10. Ghi lại trace ID, service, operation, khoảng thời gian và span gây chậm để chuyển cho nhóm phụ trách.

Quy trình này đi từ service/operation đến trace và dependency, đồng thời tránh kết luận dựa riêng vào đồ thị tổng hợp.

## Bảo mật và quyền truy cập Query UI/API

Query API có thể tiết lộ tên service, operation, attributes, trace ID và dữ liệu nghiệp vụ đã được ghi trong span. Khi công khai Jaeger UI/API:

- Đặt Query Service sau authentication và authorization phù hợp.
- Giới hạn mạng truy cập UI/API, tránh expose trực tiếp ra Internet.
- Dùng TLS giữa người dùng, gateway và Query Service.
- Kiểm soát quyền xem trace theo môi trường/tenant nếu backend và gateway hỗ trợ.
- Không ghi token, mật khẩu hoặc payload nhạy cảm vào span attributes.
- Audit truy cập nếu dữ liệu tracing chứa thông tin nhạy cảm.
- Giới hạn query range và kết quả để tránh truy vấn quá rộng làm ảnh hưởng backend.

Ẩn menu UI không phải biện pháp bảo vệ API. Nếu người dùng không có quyền truy vấn một loại dữ liệu, cần enforce quyền ở gateway/backend chứ không chỉ ẩn nút trong giao diện.

## Thực hành tốt

- Chuẩn hóa `service.name` và operation name ở tất cả service.
- Dùng Search theo thứ tự service → operation → time range → tags/duration.
- Ghi trace ID trong log để mở đúng trace khi điều tra.
- Dùng semantic conventions và kiểm tra tag key/value thực tế trong span detail.
- Dùng limit để kiểm soát kết quả, không xem limit là tổng số request.
- Đọc timeline và span detail trước khi kết luận từ dependency graph.
- Chỉ kỳ vọng Dependencies view hoạt động khi phiên bản UI và dependency storage/job đã được cấu hình.
- Đối chiếu dependency graph với trace và metrics; sampling có thể làm số lượng không đại diện traffic thật.
- Chuẩn hóa service name để tránh một service logic bị chia thành nhiều node.
- Kiểm tra time unit của Query API theo phiên bản; không dùng lẫn timestamp giữa endpoint.
- Gọi Query API thay vì truy cập trực tiếp index backend cho các tác vụ tra cứu thông thường.
- Bảo vệ UI/API bằng authentication, authorization, TLS và giới hạn truy vấn.

## Tài liệu tham khảo

- [Jaeger v2 – UI](https://www.jaegertracing.io/docs/2.23/frontend/)
- [Jaeger v2 – APIs](https://www.jaegertracing.io/docs/2.23/apis/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger – Query Service API](https://www.jaegertracing.io/docs/2.23/apis/#query-service-api)
- [OpenTelemetry – Resource](https://opentelemetry.io/docs/concepts/resources/)
- [OpenTelemetry – Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
