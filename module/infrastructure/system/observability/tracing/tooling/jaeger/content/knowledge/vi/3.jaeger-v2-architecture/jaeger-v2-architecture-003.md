# Vai trò query trong cung cấp giao diện và API đọc dữ liệu

Jaeger có hai luồng hoạt động cần phân biệt: luồng tiếp nhận và lưu span, và luồng đọc trace để người vận hành hoặc hệ thống khác truy vấn. Trong Jaeger v2, ứng dụng thường gửi span qua OTLP vào pipeline dựa trên OpenTelemetry Collector. Phía đọc do thành phần query cung cấp: giao diện Jaeger và các client gọi HTTP API, query service đọc dữ liệu từ backend storage rồi trả kết quả.

Query là lớp phục vụ quan sát dữ liệu đã được lưu. Nó không tạo span thay ứng dụng và cũng không phải receiver OTLP. Vì vậy, khi UI không hiển thị trace, cần xác định lỗi nằm ở đường ghi dữ liệu, backend hay đường đọc và truy vấn. Hiểu đúng vai trò query giúp thiết kế triển khai Kubernetes, phân quyền truy cập và chẩn đoán sự cố rõ ràng hơn.

## 1. Query nằm ở đâu trong kiến trúc Jaeger v2?

Jaeger v2 được xây dựng trên nền OpenTelemetry Collector và ghép các thành phần bằng cấu hình. Một cấu hình triển khai có thể đưa receiver, processor, exporter lưu trữ và query extension vào cùng tiến trình; môi trường lớn hơn có thể tách ingest, query và storage thành các workload riêng tùy cấu hình và backend.

Hai luồng logic chính:

```text
LUỒNG GHI
Ứng dụng + OpenTelemetry SDK
        |
        | OTLP (gRPC hoặc HTTP)
        v
OTLP receiver -> processors -> storage exporter -> trace storage

LUỒNG ĐỌC
Người dùng / dashboard / công cụ tự động
        |
        | HTTP: Jaeger UI hoặc Query API
        v
Query service -> storage reader -> trace storage
        |
        v
Kết quả trace, danh sách service/operation hoặc metadata
```

Receiver tiếp nhận span. Processor có thể gom lô, lọc hoặc thực hiện xử lý được cấu hình. Exporter ghi trace vào backend. Query service dùng giao diện đọc tương ứng với backend đó để tìm trace và metadata. Cả hai luồng cùng làm việc với storage nhưng có trách nhiệm và giao thức khác nhau.

| Thành phần | Vai trò chính | Giao tiếp thường gặp |
|---|---|---|
| OpenTelemetry SDK | Tạo span và export từ ứng dụng | OTLP gRPC hoặc HTTP |
| OTLP receiver | Nhận trace từ SDK hoặc collector upstream | OTLP |
| Processor | Xử lý dữ liệu trong pipeline ingest | Nội bộ pipeline Collector |
| Storage exporter | Ghi span vào backend đã cấu hình | Giao tiếp theo backend |
| Trace storage | Lưu và lập chỉ mục dữ liệu truy vết | API hoặc giao thức backend |
| Query service | Tìm trace, service, operation và trả dữ liệu | Jaeger Query API qua HTTP; tùy cấu hình có thể có giao diện truy vấn khác |
| Jaeger UI | Giao diện tìm kiếm và xem timeline trace | Gọi Query API |

Điểm quan trọng là Query service không đọc trực tiếp từ hàng đợi OTLP và không tự hoàn tất một lần export chưa thành công. Nếu exporter chưa ghi span vào storage, query không thể trả về span đó.

## 2. Query service đảm nhiệm những việc gì?

### Cung cấp danh mục để tìm kiếm

Trước khi mở một trace, người dùng thường cần biết hệ thống có những service và operation nào. Query API cung cấp các danh mục này để UI điền bộ lọc tìm kiếm. Danh mục được hình thành từ dữ liệu mà storage có thể truy vấn; nó phản ánh dữ liệu đã ingest và còn được giữ, không phải danh sách đầy đủ mọi service đang chạy trong Kubernetes.

Các thao tác đọc phổ biến gồm:

- Liệt kê service đã xuất hiện trong dữ liệu.
- Liệt kê operation theo service.
- Tìm trace theo service, operation, tag, khoảng thời gian và duration.
- Lấy chi tiết một trace theo trace ID.
- Lấy dữ liệu quan hệ phụ thuộc dịch vụ nếu backend và cấu hình cung cấp khả năng này.

Nếu một service mới triển khai nhưng chưa gửi span thành công, service đó có thể chưa xuất hiện trong danh sách. Nếu dữ liệu cũ đã hết retention, tên service hoặc trace tương ứng cũng có thể không còn trong kết quả.

### Tìm kiếm và dựng trace

Khi nhận yêu cầu tìm kiếm, query service diễn giải các điều kiện, gọi storage reader và chuyển kết quả về dạng API. Kết quả thường chứa trace ID, các span, thông tin process/resource và quan hệ giữa span. UI sử dụng những dữ liệu này để dựng cây span và timeline.

Query service có thể phải đọc chỉ mục để tìm các trace phù hợp rồi tải dữ liệu span chi tiết. Do đó, truy vấn có thể tốn thời gian hơn khi cửa sổ thời gian rộng, bộ lọc ít chọn lọc, số lượng trace lớn hoặc backend đang chịu tải. Giới hạn kết quả và chọn bộ lọc phù hợp giúp giảm chi phí đọc.

### Phục vụ cả người và máy

Jaeger UI là một client của query service. Dashboard, script điều tra, cổng nội bộ hoặc công cụ tự động cũng có thể gọi Query API nếu tuân thủ hợp đồng API và quyền truy cập của môi trường. Nhờ vậy, cùng một lớp đọc dữ liệu phục vụ cả thao tác thủ công lẫn quy trình vận hành.

UI không phải nơi lưu trace. Làm mới trang hoặc mở trace trong trình duyệt sẽ tạo yêu cầu đọc mới đến query service. Nếu API trả dữ liệu rỗng, UI không thể tự khôi phục span bị mất ở upstream.

## 3. Giao diện Jaeger và Query API

### Giao diện web

Jaeger UI thường được cung cấp cùng HTTP endpoint của query service. Cổng HTTP mặc định phổ biến là `16686`, nhưng triển khai có thể đổi endpoint hoặc cổng trong cấu hình và Service Kubernetes. Người dùng mở UI, chọn service, operation, khoảng thời gian, duration hoặc tag, rồi xem danh sách trace phù hợp.

Khi mở một trace, UI gọi API để lấy chi tiết trace và trình bày:

- Các span theo quan hệ cha-con.
- Thời điểm bắt đầu và duration của từng span.
- Thuộc tính, event và status được lưu cùng span.
- Service hoặc process tạo span.
- Timeline để quan sát các thao tác tuần tự và song song.

Các nhãn và chi tiết hiển thị phụ thuộc dữ liệu ứng dụng đã instrument. Query service không tự tạo thuộc tính nghiệp vụ nếu SDK không gửi chúng.

### Những endpoint HTTP thường dùng

Jaeger Query API cung cấp các endpoint đọc phổ biến sau. Đường dẫn và chi tiết tham số cần được đối chiếu với phiên bản Jaeger v2 đang triển khai, đặc biệt khi tích hợp client tự viết.

| Endpoint | Mục đích |
|---|---|
| `GET /api/services` | Lấy danh sách service có dữ liệu |
| `GET /api/operations?service=...` | Lấy operation của một service |
| `GET /api/traces` | Tìm trace theo điều kiện truy vấn |
| `GET /api/traces/{traceID}` | Đọc một trace theo trace ID |
| `GET /api/dependencies` | Đọc dữ liệu quan hệ phụ thuộc dịch vụ khi tính năng và backend hỗ trợ |

Ví dụ gọi API trong môi trường đã expose query service ở `localhost:16686`:

```bash
# Liệt kê service
curl -sS http://localhost:16686/api/services

# Liệt kê operation của một service
curl -sS --get http://localhost:16686/api/operations \
  --data-urlencode 'service=order-service'

# Đọc trace theo trace ID
curl -sS \
  http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736
```

Ví dụ tìm trace theo service và khoảng thời gian:

```bash
curl -sS --get http://localhost:16686/api/traces \
  --data-urlencode 'service=order-service' \
  --data-urlencode 'start=1796724000000000' \
  --data-urlencode 'end=1796727600000000' \
  --data-urlencode 'limit=20'
```

Trong Jaeger Query API, `start` và `end` thường được biểu diễn bằng Unix microsecond. Giá trị trong ví dụ chỉ minh họa cách truyền tham số; hãy tính mốc thời gian đúng cho thời điểm cần tìm và kiểm tra đơn vị theo phiên bản API đang chạy. Không truyền Unix nanosecond từ OTLP trực tiếp vào tham số đang chờ microsecond.

Các tham số tìm kiếm có thể gồm service, operation, tags, start, end, minDuration, maxDuration và limit. Tên, cách mã hóa tag, giới hạn mặc định và hỗ trợ tham số có thể thay đổi theo phiên bản. Khi tích hợp hệ thống, hãy đọc OpenAPI/API reference tương ứng với bản Jaeger đã triển khai thay vì dựa vào hành vi quan sát từ một bản khác.

### API đọc khác với OTLP

| Đặc điểm | OTLP ingest | Jaeger Query API |
|---|---|---|
| Mục đích | Gửi span vào hệ thống | Đọc trace và metadata đã lưu |
| Hướng dữ liệu | Ứng dụng/collector đến Jaeger | Client đến query service |
| Giao thức | OTLP gRPC hoặc HTTP | HTTP API của Jaeger |
| Thao tác | Export span | Liệt kê, tìm kiếm và lấy trace |
| Khi backend chưa có dữ liệu | Có thể đang chờ nhận hoặc ghi | Có thể trả kết quả rỗng |

Một request gửi OTLP thành công ở tầng transport chưa luôn có nghĩa trace đã có thể truy vấn ngay. Processor, exporter, backend và index có thể tạo độ trễ trước khi query nhìn thấy dữ liệu.

## 4. Cách query kết hợp với storage

Query service cần biết backend nào chứa trace và dùng storage reader tương ứng. Trong Jaeger v2, cấu hình storage được khai báo cho các thành phần Jaeger storage/query; trace pipeline dùng storage exporter để ghi vào backend, còn query extension tham chiếu backend cần đọc. Tên component và trường cấu hình phải khớp với bản phân phối và phiên bản đang sử dụng.

Ví dụ rút gọn theo cấu trúc cấu hình Jaeger v2, sử dụng memory backend cho môi trường thử nghiệm:

```yaml
extensions:
  jaeger_storage:
    backends:
      demo_store:
        memory:
          max_traces: 10000

  jaeger_query:
    storage:
      traces: demo_store

exporters:
  jaeger_storage_exporter:
    trace_storage: demo_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Trong cấu hình minh họa, exporter ghi trace vào `demo_store`, còn query extension đọc trace từ cùng backend. Nếu ghi vào một storage nhưng query trỏ sang backend khác, OTLP có thể được nhận và exporter vẫn hoạt động nhưng UI không tìm thấy trace. Backend memory phù hợp để thử nghiệm ngắn hạn; dữ liệu trong bộ nhớ không phải lựa chọn lưu trữ bền vững cho môi trường production.

Với backend production, cần cấu hình endpoint, xác thực, TLS, index/mapping hoặc schema, dung lượng và retention theo yêu cầu của storage tương ứng. Query service cần quyền đọc phù hợp; thành phần ingest cần quyền ghi. Khi dùng chung backend, phải bảo đảm phiên bản schema và cấu hình tương thích giữa writer và reader.

Không nên cho ứng dụng truy cập trực tiếp storage để đọc trace trong quy trình thông thường. Query API che giấu chi tiết backend, chuẩn hóa cách tìm kiếm và trả kết quả theo mô hình Jaeger. Truy cập trực tiếp backend chỉ nên dành cho công việc quản trị được kiểm soát như backup, phục hồi hoặc điều tra storage chuyên sâu.

## 5. Triển khai query trong Kubernetes

### Một tiến trình hay tách workload?

Trong môi trường phát triển hoặc tải nhỏ, một tiến trình Jaeger v2 có thể chạy các thành phần ingest, storage và query cùng nhau nếu cấu hình bật các thành phần tương ứng. Cách này đơn giản để kiểm thử luồng từ OTLP đến UI.

Khi tải tăng, có thể tách các vai trò thành workload hoặc deployment phù hợp với cách đóng gói Jaeger v2: collector/ingest nhận OTLP, query service phục vụ HTTP API và UI, còn storage chạy như backend riêng hoặc dịch vụ được quản lý. Cách phân tách cụ thể phụ thuộc cấu hình component, chart hoặc manifest đang sử dụng. Không giả định mọi image hay chart đều tự động tách query thành một deployment riêng.

Lợi ích khi tách vai trò là có thể mở rộng ingest theo lưu lượng span và mở rộng query theo số người dùng, tần suất dashboard hoặc tải điều tra. Nhóm vận hành cũng có thể đặt giới hạn CPU/bộ nhớ, lịch triển khai và chính sách mạng riêng cho từng workload.

### Service và đường truy cập

Trong Kubernetes, query service thường được expose qua một Service nội bộ trỏ đến Pod đang chạy query HTTP endpoint. UI và API có thể cùng dùng endpoint HTTP đó. Ingress hoặc gateway có thể cung cấp URL ổn định cho người dùng được phép truy cập.

Một mô hình triển khai khái quát:

```text
Applications
    |
    | OTLP
    v
Collector / Jaeger ingest Service
    |
    v
Shared trace storage
    ^
    |
Jaeger query Pods <- ClusterIP Service <- Ingress / internal gateway
    ^
    |
Operators, UI users, dashboards
```

Các điểm cấu hình cần kiểm tra:

- Service query trỏ đúng Pod và `targetPort` khớp với HTTP endpoint thực tế.
- Ingress/gateway chuyển tiếp đúng path, header và giao thức; không làm hỏng các đường dẫn `/api/...`.
- Query Pod kết nối được storage và có cấu hình backend giống với writer.
- NetworkPolicy cho phép client hợp lệ gọi query và query Pod kết nối storage.
- Readiness probe chỉ báo sẵn sàng khi query có thể phục vụ yêu cầu theo tiêu chí triển khai; liveness probe không nên phụ thuộc một backend chập chờn theo cách gây restart dây chuyền.
- Resource requests/limits đủ cho truy vấn lớn, nhưng vẫn có giới hạn để một truy vấn không làm cạn tài nguyên của node.

Đối với triển khai chỉ dùng nội bộ, `ClusterIP` thường là lựa chọn phù hợp cho Service query. Nếu cần truy cập từ ngoài cluster, dùng ingress hoặc gateway có kiểm soát. Tránh expose trực tiếp cổng query ra Internet khi chưa có lớp xác thực và kiểm soát truy cập phù hợp.

### Bảo vệ API và dữ liệu truy vết

Trace có thể chứa URL, tên người dùng, thông tin lỗi, thuộc tính nghiệp vụ và dữ liệu nhạy cảm do instrumentation gửi lên. Query API vì vậy cần được bảo vệ tương đương một giao diện vận hành có thể đọc dữ liệu nội bộ.

- Dùng TLS trên đường truy cập qua mạng không tin cậy.
- Đặt authentication và authorization ở ingress, API gateway hoặc lớp bảo vệ phù hợp với môi trường.
- Giới hạn nguồn truy cập bằng NetworkPolicy, firewall hoặc cơ chế mạng tương ứng.
- Chỉ cấp quyền đọc cho nhóm và workload cần dùng; tránh mở query API công khai mặc định.
- Không ghi toàn bộ response trace vào log truy cập nếu response có thể chứa dữ liệu nhạy cảm.
- Lọc hoặc giảm dữ liệu nhạy cảm ngay tại instrumentation và pipeline theo chính sách tổ chức.

Không nên coi việc URL khó đoán là biện pháp xác thực. Nếu query service không tự cung cấp cơ chế auth trong cấu hình triển khai, cần đặt lớp kiểm soát truy cập ở phía trước nó.

## 6. Tối ưu hiệu năng truy vấn

Hiệu năng query phụ thuộc cả query service lẫn storage. Tăng số query Pod không thể giải quyết mọi vấn đề nếu backend là nút thắt hoặc truy vấn yêu cầu quét quá nhiều dữ liệu.

### Chọn bộ lọc có ích

- Chọn đúng service và operation trước khi mở rộng các điều kiện khác.
- Thu hẹp time range theo thời điểm request phát sinh.
- Dùng min/max duration và tag khi biết chúng có trong span.
- Giới hạn số trace trả về khi thực hiện tìm kiếm tự động.
- Tránh polling API quá dày hoặc yêu cầu cùng một truy vấn lớn liên tục từ nhiều dashboard.

Tag chỉ có tác dụng nếu ứng dụng đã gửi attribute tương ứng và storage/query hỗ trợ tìm kiếm trường đó. Truy vấn theo tên tag không tồn tại có thể cho kết quả rỗng dù trace đã được lưu.

### Tách tải query khỏi ingest

Ingest ưu tiên tiếp nhận dữ liệu ổn định và ghi vào storage. Query tạo tải đọc, có thể tăng đột biến khi nhiều người mở trace lớn hoặc dashboard làm mới đồng thời. Nếu cả hai dùng chung một tiến trình hoặc tài nguyên, truy vấn nặng có thể ảnh hưởng đến khả năng nhận span. Khi tải yêu cầu, tách workload và đặt resource budget riêng giúp giới hạn ảnh hưởng chéo.

### Theo dõi các chỉ số vận hành

Theo dõi các tín hiệu sau cùng với metric của storage và Kubernetes:

| Tín hiệu | Điều cần nhận biết |
|---|---|
| Tỷ lệ request query thành công và lỗi | API có trả lỗi hoặc timeout hay không |
| Latency theo percentile | Truy vấn chậm ảnh hưởng đến người dùng ở mức nào |
| Số request đồng thời | Query service có bị dồn tải hay không |
| CPU và memory của query Pod | Truy vấn lớn có gây áp lực tài nguyên không |
| Kết nối, latency và lỗi storage | Backend có phải nút thắt không |
| Kích thước kết quả và số span đọc | Truy vấn có trả lượng dữ liệu quá lớn không |
| Ingest lag hoặc độ trễ index | Trace mới được ghi nhưng chưa tìm thấy ngay hay không |

Tên metric cụ thể phụ thuộc Jaeger v2, Collector distribution, exporter và backend. Hãy xác nhận metric đang được phát ra trong triển khai thay vì sao chép tên từ một phiên bản khác.

## 7. Chẩn đoán lỗi UI hoặc Query API

Khi người dùng báo “không tìm thấy trace”, trước hết xác định UI có gọi được query service hay không. Sau đó tách lỗi truy vấn khỏi lỗi ingest.

| Triệu chứng | Khu vực cần kiểm tra |
|---|---|
| UI không mở được | Ingress, DNS, TLS, Service, Pod và HTTP endpoint |
| UI mở được nhưng API trả 404 | Path rewrite, route API, base path hoặc phiên bản endpoint |
| API trả 401/403 | Authentication, authorization hoặc policy tại gateway |
| API trả 5xx hoặc timeout | Query Pod, storage reader, backend và giới hạn tài nguyên |
| API trả 200 nhưng danh sách rỗng | Service/operation, time range, tag, sampling, ingest, storage và retention |
| Trace ID có thật nhưng API không trả trace | Sai backend/cluster, sai trace ID, retention hoặc writer chưa ghi vào storage query đang đọc |
| Trace mới xuất hiện chậm | Batch, exporter, backend indexing và độ trễ ingest |

Quy trình kiểm tra đề xuất:

1. Gọi `/api/services` trực tiếp từ mạng có thể truy cập query service. Nếu không kết nối được, kiểm tra DNS, Service, endpoint và Pod trước.
2. Gọi `/api/operations?service=...` với một service đã biết. Nếu danh mục rỗng, xác nhận query service đang đọc đúng storage và storage có dữ liệu.
3. Dùng một trace ID đã biết để gọi `/api/traces/{traceID}`. Nếu lấy được trace, query path hoạt động; vấn đề có thể nằm ở bộ lọc tìm kiếm.
4. Tìm theo service với time range rộng hơn và bỏ tạm tag hoặc duration filter.
5. Kiểm tra log và metric của query service, storage backend và ingest exporter trong cùng khoảng thời gian.
6. Xác nhận writer và query reader trỏ cùng backend, cùng môi trường và cấu hình schema tương thích.

Nếu UI lỗi nhưng gọi API trực tiếp thành công, tập trung vào đường phục vụ UI, proxy, base path hoặc trình duyệt. Nếu cả UI và API cùng lỗi, kiểm tra query service và storage. Nếu API hoạt động nhưng không có dữ liệu mới, quay lại luồng ingest OTLP.

## 8. Ví dụ thực hành: kiểm tra toàn bộ đường đọc

Giả sử ứng dụng `order-service` gửi trace qua OTLP và người vận hành cần xem trace của một request.

1. Tạo request thử nghiệm và lấy trace ID từ log ứng dụng nếu log đã tích hợp trace context.
2. Xác nhận collector nhận span và storage exporter ghi dữ liệu thành công.
3. Truy cập query endpoint từ mạng nội bộ hoặc dùng `kubectl port-forward` theo tên Service thực tế của triển khai:

   ```bash
   kubectl -n observability port-forward svc/jaeger-query 16686:16686
   ```

4. Mở `http://localhost:16686` để dùng UI hoặc gọi API:

   ```bash
   curl -sS http://localhost:16686/api/services
   curl -sS --get http://localhost:16686/api/operations \
     --data-urlencode 'service=order-service'
   curl -sS \
     http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736
   ```

   Tên Service `jaeger-query` là ví dụ; thay bằng tên Service thực tế trong cluster.

5. Nếu trace ID đọc được nhưng tìm kiếm không thấy, kiểm tra time range, đơn vị thời gian, service, operation và các tag filter.
6. Nếu API không tìm thấy trace ID, xác minh query reader và ingest exporter có trỏ cùng backend, sau đó kiểm tra sampling, lỗi export và retention.

Thực hành này kiểm tra đường đọc từ client đến storage. Nó cũng giúp phân biệt query API không hoạt động với trường hợp query API hoạt động nhưng dữ liệu chưa được ghi hoặc không còn tồn tại.

## 9. Nguyên tắc thiết kế và vận hành

- Xem ingest và query là hai luồng logic riêng, dù chúng có thể chạy trong cùng tiến trình.
- Cấu hình storage writer và query reader trỏ đến cùng backend cần dùng.
- Dùng Jaeger UI cho thao tác khám phá trace và Query API cho tích hợp tự động; giữ client tương thích với API của phiên bản đang chạy.
- Đặt giới hạn time range, số kết quả và tần suất gọi API để tránh truy vấn quá lớn.
- Tách tài nguyên query khỏi ingest khi tải đọc có thể ảnh hưởng đến tiếp nhận span.
- Bảo vệ HTTP endpoint bằng TLS, xác thực, phân quyền và chính sách mạng phù hợp.
- Theo dõi latency, lỗi API, tải query Pod, độ trễ storage và ingest lag.
- Khi kết quả rỗng, kiểm tra filter và backend trước khi kết luận ứng dụng không phát trace.

Query service làm cho dữ liệu truy vết đã lưu trở nên hữu ích với người vận hành và hệ thống tích hợp. Nó cung cấp API đọc nhất quán, phục vụ UI, tìm kiếm trace và xem chi tiết span. Khi hiểu query là lớp đọc độc lập về mặt logic với OTLP ingest, người vận hành có thể triển khai đúng endpoint, kiểm soát truy cập và lần theo lỗi từ giao diện đến storage mà không nhầm lẫn với lỗi tạo hoặc gửi span.
