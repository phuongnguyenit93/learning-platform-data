# Chọn dịch vụ và thao tác trong giao diện tìm kiếm

Khi điều tra một request trong Jaeger, bước đầu tiên thường là chọn đúng **service** và **operation** trong giao diện tìm kiếm. Service cho biết thành phần nào tạo ra span; operation cho biết thao tác cụ thể được ghi nhận trong service đó. Chọn đúng hai điều kiện này giúp thu hẹp danh sách trace trước khi bổ sung khoảng thời gian, tag hoặc bộ lọc duration.

Trong Jaeger v2, ứng dụng thường gửi span bằng OpenTelemetry/OTLP. Resource của span cung cấp định danh service, đặc biệt là `service.name`; tên operation thường được thể hiện qua tên span. Jaeger lưu trace trong backend đã cấu hình và Query Service cung cấp danh sách service, operation cùng kết quả tìm kiếm cho UI. Vì vậy, các lựa chọn trong giao diện phản ánh dữ liệu đã được ingest và còn khả dụng trong storage, không phải danh sách mọi workload đang chạy trong Kubernetes.

## 1. Service và operation khác nhau như thế nào?

### Service

Service là tên thành phần tạo span. Với OpenTelemetry, tên này thường đến từ resource attribute `service.name`. Ví dụ:

- `api-gateway`
- `order-service`
- `payment-service`
- `inventory-service`

Một service có thể tạo nhiều loại span cho HTTP server, HTTP client, database, messaging hoặc tác vụ nội bộ. Tất cả span có cùng resource `service.name` thường được nhóm dưới cùng service trong Jaeger.

Tên service nên ổn định và có quy ước thống nhất giữa các môi trường. Tránh đặt tên theo từng request hoặc gắn ID người dùng vào `service.name`, vì điều đó làm danh sách service phình to và khiến việc lọc khó khăn. Nên dùng các resource attributes riêng như `deployment.environment.name`, `service.namespace` và `service.version` để mô tả môi trường, nhóm logic và phiên bản.

### Operation

Operation là tên span mô tả một thao tác do service thực hiện. Ví dụ trong `order-service`, các operation có thể là:

- `GET /orders/{orderId}`
- `POST /orders`
- `load-order`
- `SELECT orders`
- `publish order-created`

Tên operation thường được lấy từ span name. Với instrumentation HTTP, tên có thể dựa trên method và route đã chuẩn hóa; với database hoặc messaging, tên phụ thuộc instrumentation và quy ước semantic conventions. Hai ứng dụng có thể đặt tên operation khác nhau cho thao tác tương tự, vì vậy cần kiểm tra dữ liệu thực tế thay vì giả định tên luôn theo một mẫu cố định.

| Trường | Mô tả | Ví dụ |
|---|---|---|
| Service | Thành phần tạo span | `order-service` |
| Operation | Tên thao tác của span | `POST /orders` |
| Span kind | Vai trò của span trong giao tiếp | `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER` |
| Resource attributes | Metadata của service/process/workload | `service.version=1.8.0` |
| Span attributes | Metadata của thao tác cụ thể | `http.request.method=POST` |

Service và operation là hai điều kiện tìm kiếm khác nhau. Chọn service trước giúp danh sách operation chỉ còn các thao tác liên quan đến thành phần đó. Chọn operation giúp tìm trace chứa thao tác cần điều tra.

## 2. Danh sách service trong giao diện được lấy từ đâu?

Khi mở trang Search của Jaeger UI, danh sách service được lấy từ Query Service. Query Service hỏi storage backend về các service có dữ liệu trace mà nó có thể truy vấn. Tùy backend, index, retention và cách triển khai, danh sách có thể phản ánh dữ liệu trong một khoảng lưu trữ nhất định.

Điều này dẫn đến một số điểm cần lưu ý:

- Một service vừa được deploy nhưng chưa gửi span thành công có thể chưa xuất hiện.
- Service đã gửi trace trước đây có thể còn trong danh sách dù workload hiện tại đã dừng, miễn dữ liệu vẫn còn trong storage/index.
- Service ở môi trường khác có thể xuất hiện nếu nhiều môi trường ghi vào cùng backend mà không có quy ước lọc môi trường.
- Service có thể biến mất khỏi kết quả sau khi dữ liệu hết retention hoặc index được cập nhật theo chính sách backend.
- Nếu `service.name` thiếu hoặc bị đặt thành giá trị mặc định, service có thể xuất hiện dưới tên như `unknown_service` tùy SDK và dữ liệu đã ghi.

Do đó, danh sách service là danh mục dựa trên telemetry đã lưu, không phải service discovery của Kubernetes. Nếu không thấy service cần tìm, hãy kiểm tra `service.name` ở ứng dụng, đường export OTLP, pipeline ingest, storage và môi trường Query Service đang đọc.

## 3. Chọn service trong Jaeger UI

Quy trình cơ bản trong giao diện Search:

1. Mở Jaeger UI của đúng môi trường hoặc cluster.
2. Chuyển đến trang hoặc khu vực Search.
3. Mở danh sách **Service**.
4. Chọn service tạo span cần điều tra, ví dụ `order-service`.
5. Chờ giao diện nạp danh sách operation tương ứng nếu UI triển khai cơ chế phụ thuộc service.
6. Chọn operation hoặc để trống nếu muốn tìm rộng trong service.
7. Chọn khoảng thời gian và thêm bộ lọc cần thiết.
8. Thực hiện Search để xem các trace phù hợp.

Tên nút, bố cục và vị trí điều khiển có thể khác giữa các phiên bản Jaeger UI hoặc bản phân phối Jaeger v2. Hãy tìm các trường Service, Operation và Search theo giao diện đang chạy; nguyên tắc truy vấn vẫn là chọn service trước rồi thu hẹp bằng operation và các điều kiện khác.

### Chọn đúng service khi có nhiều tên gần giống

Trong môi trường nhiều nhóm, có thể thấy các tên như `order`, `order-service`, `orders-api` hoặc `order-service-v2`. Trước khi chọn, đối chiếu với resource `service.name` trong span và quy ước đặt tên của nhóm ứng dụng.

Nếu cùng một logical service có nhiều phiên bản, nên giữ một `service.name` ổn định và phân biệt bằng `service.version`. Nếu mỗi phiên bản được đặt thành một service name riêng, danh sách operation và truy vấn sẽ bị chia nhỏ, làm khó phân tích xu hướng qua các lần deploy.

### Service không xuất hiện trong dropdown

Kiểm tra theo thứ tự:

- Ứng dụng có tạo span không?
- Resource có `service.name` đúng và không rỗng không?
- OTLP exporter có gửi đến đúng Jaeger v2 receiver không?
- Receiver, processor và storage exporter có hoạt động không?
- Query Service có trỏ đến cùng storage mà ingest đang ghi không?
- Dữ liệu có còn trong retention và index đã sẵn sàng chưa?

Nếu cần, gửi một request kiểm thử và kiểm tra resource của trace bằng Query API hoặc log exporter. Không đổi tên service tùy tiện chỉ để làm nó xuất hiện trong dropdown; trước tiên phải xác định dữ liệu được ghi với `service.name` nào.

## 4. Chọn operation sau khi chọn service

Danh sách operation thường được truy vấn dựa trên service đã chọn. Jaeger Query API có endpoint phổ biến `GET /api/operations?service=...` để liệt kê operation của service. UI sử dụng kết quả này để hỗ trợ chọn thao tác.

Ví dụ, khi chọn `order-service`, danh sách có thể gồm:

| Operation | Ý nghĩa có thể có |
|---|---|
| `GET /orders/{orderId}` | Xử lý HTTP request đọc đơn hàng |
| `POST /orders` | Tạo đơn hàng |
| `load-order` | Thao tác nội bộ tải đơn hàng |
| `SELECT orders` | Truy vấn database được instrumentation ghi nhận |
| `publish order-created` | Gửi sự kiện hoặc message |

Danh sách thực tế phụ thuộc tên span do instrumentation tạo và các span đã lưu. Nó không nhất thiết chỉ chứa endpoint HTTP. Một service có thể có operation cho database, messaging và tác vụ nền.

### Khi nào chọn operation cụ thể?

Chọn operation khi đã biết thao tác gây lỗi hoặc chậm, ví dụ `POST /orders`. Việc này giảm số trace trả về và giúp tập trung vào một đường xử lý.

Để tìm vấn đề chưa rõ vị trí, có thể để operation ở trạng thái tất cả/không chọn nếu giao diện hỗ trợ. Tìm rộng trong service trước, xem các operation xuất hiện trong trace, sau đó thu hẹp. Không chọn operation quá sớm nếu chưa biết span lỗi nằm ở service nào.

### Operation không xuất hiện như mong đợi

Nguyên nhân thường gặp:

- Instrumentation đặt tên span khác với tên người vận hành dự đoán.
- Service đã đổi route hoặc framework nhưng tên operation cũ không còn được tạo.
- Span không được export hoặc bị sampling/filter loại.
- Operation chỉ xuất hiện ở môi trường hoặc khoảng thời gian khác.
- Query Service đang đọc storage khác với backend mà ứng dụng gửi dữ liệu vào.

Mở một trace gần đây của service, xem span name và resource `service.name`, rồi dùng đúng giá trị đó để tìm. Với HTTP, ưu tiên route chuẩn hóa như `/orders/{orderId}` thay vì URL chứa ID cụ thể nếu instrumentation hỗ trợ; tên span có cardinality thấp sẽ dễ tìm và tổng hợp hơn.

## 5. Kết hợp service và operation với các bộ lọc tìm kiếm

Service và operation thường chỉ là hai điều kiện đầu. Để tìm đúng trace, có thể kết hợp với time range, tags và duration.

| Bộ lọc | Mục đích | Ví dụ |
|---|---|---|
| Service | Chọn thành phần tạo span | `order-service` |
| Operation | Chọn thao tác trong service | `POST /orders` |
| Lookback/time range | Giới hạn thời điểm trace bắt đầu theo truy vấn | 1 giờ gần đây hoặc khoảng thời gian tùy chỉnh |
| Tags | Lọc theo span/resource attribute được backend hỗ trợ | `http.response.status_code=500` |
| Min duration | Chỉ lấy trace dài hơn ngưỡng | `500ms` |
| Max duration | Chỉ lấy trace ngắn hơn ngưỡng | `5s` |
| Limit | Giới hạn số trace trả về | `20` |

Tên bộ lọc, đơn vị và cách nhập tag có thể khác theo phiên bản UI. Hãy đọc nhãn trợ giúp của giao diện đang dùng và API reference tương ứng. Một tag chỉ tìm được nếu instrumentation đã gửi attribute và storage/query hỗ trợ điều kiện đó.

### Time range và lookback

Lookback là khoảng thời gian nhìn ngược từ thời điểm tìm kiếm hiện tại trong các giao diện hỗ trợ preset. Ví dụ chọn một giờ gần đây sẽ giới hạn tập trace theo khoảng đó. Một số phiên bản cho phép nhập thời gian bắt đầu/kết thúc tùy chỉnh.

Nếu request bắt đầu trước cửa sổ đang chọn nhưng kết thúc bên trong cửa sổ, trace có thể không được trả về khi truy vấn lọc theo start time. Khi điều tra trace dài hoặc request sát ranh giới, hãy mở rộng cửa sổ về trước.

### Duration filter

Duration filter không thay thế time range. Time range giới hạn khi trace bắt đầu; min/max duration giới hạn độ dài trace. Ví dụ trace bắt đầu trong giờ vừa qua nhưng kéo dài 800 ms sẽ bị loại nếu `min duration` đặt là 1 s.

Không cộng duration của các span để tính duration tổng thể. Các span song song có thể chồng lấp; thời lượng trace được xác định theo khoảng bao phủ từ mốc bắt đầu sớm nhất đến mốc kết thúc muộn nhất trong dữ liệu trace.

### Tags và thuộc tính

Tags giúp tìm trace theo điều kiện như status, HTTP status code, loại database hoặc thuộc tính nghiệp vụ đã được instrument. Tên key phụ thuộc semantic conventions và phiên bản instrumentation. Ví dụ `http.response.status_code` có thể được dùng trong dữ liệu theo convention mới; hệ thống cũ có thể dùng key khác. Hãy mở span để kiểm tra tên attribute thực tế trước khi lọc.

Tránh dùng tag có cardinality cao hoặc dữ liệu nhạy cảm làm bộ lọc phổ biến. Các ID riêng của từng request phù hợp cho việc đối chiếu một trace đã biết, nhưng không phải lúc nào cũng phù hợp làm điều kiện tìm kiếm tổng quát.

## 6. Ví dụ tìm trace cho một lỗi tạo đơn hàng

Giả sử người dùng báo thao tác tạo đơn hàng thất bại trong khoảng 10 phút vừa qua. Một cách tìm có kiểm soát:

1. Chọn Service `order-service`.
2. Chọn Operation `POST /orders` nếu operation này tồn tại trong danh sách.
3. Đặt lookback khoảng 10 phút hoặc time range bao phủ thời điểm lỗi.
4. Nếu biết lỗi trả HTTP 500 và attribute tương ứng đã được ghi, thêm tag lọc status code.
5. Nếu chỉ quan tâm request chậm, đặt min duration theo ngưỡng cần điều tra.
6. Chọn limit vừa phải để tránh trả quá nhiều trace.
7. Chạy Search và mở trace phù hợp để kiểm tra span, status và service downstream.

Nếu không có kết quả, bỏ tag và duration trước, sau đó mở rộng time range. Tiếp theo, kiểm tra service và operation thực tế trong dữ liệu. Một bộ lọc quá chặt có thể loại trace hợp lệ dù trace đã được lưu.

## 7. Dùng Query API để kiểm tra danh sách service và operation

Ngoài giao diện, có thể gọi Query API để xác minh danh mục mà UI đang dùng. Các endpoint phổ biến:

| Endpoint | Mục đích |
|---|---|
| `GET /api/services` | Liệt kê service có dữ liệu truy vấn được |
| `GET /api/operations?service=...` | Liệt kê operation của service |
| `GET /api/traces` | Tìm trace theo service và các điều kiện |
| `GET /api/traces/{traceID}` | Lấy trace theo ID |

Ví dụ kiểm tra service:

```bash
curl -sS http://localhost:16686/api/services
```

Ví dụ lấy operation của `order-service`:

```bash
curl -sS --get http://localhost:16686/api/operations \
  --data-urlencode 'service=order-service'
```

Ví dụ tìm trace theo service và operation:

```bash
curl -sS --get http://localhost:16686/api/traces \
  --data-urlencode 'service=order-service' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'limit=20'
```

Query API thường hỗ trợ thêm `start`, `end`, `minDuration`, `maxDuration` và `tags`. Trong Jaeger Query API, `start` và `end` thường dùng Unix microsecond; không truyền Unix nanosecond từ OTLP trực tiếp vào các tham số này. `tags` thường được biểu diễn bằng JSON object được URL-encode. Ví dụ minh họa:

```bash
curl -sS --get http://localhost:16686/api/traces \
  --data-urlencode 'service=order-service' \
  --data-urlencode 'tags={"http.response.status_code":"500"}' \
  --data-urlencode 'limit=20'
```

Các ví dụ giả định Query Service được truy cập tại `localhost:16686` và không yêu cầu xác thực bổ sung. Trong Kubernetes, có thể dùng port-forward đến Service query; trong môi trường có gateway, TLS hoặc authentication, điều chỉnh URL và header phù hợp. Tên endpoint, tham số và response schema cần được đối chiếu với Jaeger v2 version đang triển khai.

## 8. Service và operation trong trace đa dịch vụ

Một trace có thể chứa span từ nhiều service. Ví dụ:

```text
api-gateway
  └── order-service
        ├── inventory-service
        │     └── inventory-db
        └── payment-service
              └── payment-db
```

Khi tìm theo `order-service`, kết quả là các trace phù hợp với điều kiện service/operation theo cách Query Service lập chỉ mục. Sau khi mở trace, có thể thấy span từ các service downstream. Nếu cần điều tra lỗi tại `payment-service`, chọn service đó và operation tương ứng để tìm các trace có chứa thao tác cần xem.

Không nhất thiết service tạo request ban đầu là service gây lỗi. Một trace có thể cho thấy root span ở `api-gateway` nhưng span chậm hoặc lỗi nằm ở `payment-service` hoặc database. Hãy xem toàn bộ trace và quan hệ cha-con trước khi kết luận.

### Khi service downstream không xuất hiện trong kết quả

Kiểm tra context propagation. Nếu `traceparent` bị mất giữa hai service, downstream có thể tạo trace ID mới. Khi đó, tìm theo service gốc không nhất thiết trả trace của downstream trong cùng trace tree. Ngoài ra, downstream có thể bị sampling, chưa được instrument hoặc export thất bại.

## 9. Quy tắc đặt tên giúp tìm kiếm dễ hơn

Chất lượng danh sách service/operation phụ thuộc cách instrumentation đặt tên:

- Dùng `service.name` ổn định, dễ nhận biết và nhất quán giữa các instance.
- Dùng `service.namespace` để phân nhóm service theo miền logic nếu cần.
- Dùng `deployment.environment.name` để phân biệt production, staging và development thay vì nhân bản tên service theo môi trường.
- Đặt span name có ý nghĩa và ít biến thiên; với HTTP nên ưu tiên route template thay vì URL chứa ID cụ thể.
- Không đưa user ID, order ID, trace ID hoặc timestamp vào span name.
- Giữ operation name nhất quán qua các lần deploy để so sánh trace theo thời gian.
- Dùng span attributes để lưu thông tin request cụ thể thay vì tạo operation riêng cho từng giá trị.

Ví dụ, `GET /orders/{orderId}` là tên operation ổn định hơn `GET /orders/987654`, vì tên thứ hai tạo một operation khác nhau cho từng đơn hàng. Tên ổn định giúp dropdown operation ngắn gọn và dữ liệu dễ tổng hợp.

## 10. Chẩn đoán khi dropdown hoặc kết quả tìm kiếm không đúng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có service trong dropdown | Chưa ingest trace, sai storage, retention hoặc query backend lỗi | Gọi `/api/services`, kiểm tra ingest và storage |
| Có service nhưng không có operation | Span name không được ghi, query endpoint lỗi hoặc service không có span phù hợp | Gọi `/api/operations?service=...`, mở trace mẫu |
| Service xuất hiện nhiều lần với tên gần giống | `service.name` không thống nhất hoặc môi trường được gắn vào tên | Kiểm tra resource attributes và chuẩn hóa tên |
| Operation có ID riêng cho từng request | Span name dùng URL động hoặc dữ liệu biến đổi | Dùng route template/tên operation ổn định |
| Search trả rỗng | Time range, operation, tag hoặc duration quá chặt | Bỏ dần bộ lọc và mở rộng khoảng thời gian |
| Trace chỉ có một phần service | Sampling hoặc context propagation bị đứt | Kiểm tra trace ID, `traceparent` và export từng service |
| Service cũ vẫn còn trong danh sách | Trace lịch sử vẫn còn trong storage/index | Kiểm tra retention và time range |
| UI không tải danh sách | Query Service, gateway, API path hoặc authentication lỗi | Gọi trực tiếp endpoint API và xem log query |

Quy trình kiểm tra:

1. Gọi `/api/services` để xác nhận Query Service trả danh sách.
2. Chọn một service đã biết và gọi `/api/operations?service=...`.
3. Nếu danh sách đúng nhưng UI không hiển thị, kiểm tra browser request, gateway path và lỗi API.
4. Nếu service thiếu, kiểm tra `service.name` ở trace mới và luồng ingest/storage.
5. Nếu operation thiếu, mở một trace của service và đọc span name thực tế.
6. Nếu tìm kiếm rỗng, bỏ tags/duration, mở rộng time range rồi thêm lại từng điều kiện.

## 11. Thực hành: tìm service và operation trong một môi trường local

Giả sử Jaeger v2 query endpoint được publish trên host tại `127.0.0.1:16686` và ứng dụng đã gửi trace qua OTLP.

1. Mở `http://127.0.0.1:16686`.
2. Chọn Search.
3. Mở Service và chọn `order-service`.
4. Quan sát danh sách Operation được nạp cho service.
5. Chọn `POST /orders` nếu đó là operation thực tế của ứng dụng.
6. Chọn lookback đủ rộng để bao phủ request thử.
7. Thực hiện Search và mở một trace.
8. Xác nhận trace ID, root span, operation, resource `service.name` và các span downstream.
9. Nếu operation không có trong dropdown, mở trace qua Query API hoặc tìm rộng trong service để xem span name thật.
10. Thử bỏ operation để so sánh số kết quả và xác nhận bộ lọc đang tác động đúng.

Nếu giao diện được expose sau Ingress hoặc reverse proxy, URL có thể có base path khác. Hãy dùng URL do triển khai cung cấp và bảo đảm các request `/api/...` được chuyển tiếp đúng đến Query Service.

## 12. Nguyên tắc cần nhớ

- Service thường lấy từ resource attribute `service.name`; operation thường lấy từ span name.
- Danh sách service và operation phản ánh telemetry đã được lưu và có thể truy vấn, không phải danh sách workload đang chạy.
- Chọn service trước để giới hạn danh sách operation; chọn operation khi đã biết thao tác cần điều tra.
- Có thể để operation không chọn để tìm rộng trong service nếu UI hỗ trợ.
- Kết hợp service/operation với time range, tags, min/max duration và limit để thu hẹp kết quả.
- Nếu dropdown trống, kiểm tra Query API, storage, retention và resource/span name trước khi thay đổi cấu hình.
- Dùng tên service và operation ổn định; đặt environment/version ở resource attributes riêng.
- Trong trace đa dịch vụ, service được chọn có thể chỉ là một mắt xích; mở trace để xem toàn bộ đường đi và xác định nơi phát sinh lỗi.
- Đối chiếu hành vi UI và tham số API với phiên bản Jaeger v2 đang chạy.

Chọn đúng service và operation là nền tảng để tìm trace hiệu quả trong Jaeger. Hãy dùng `service.name` để xác định thành phần tạo span, dùng span name để chọn thao tác, rồi kết hợp time range và các bộ lọc khác. Khi tên service/operation được chuẩn hóa và Query Service đọc đúng storage, giao diện tìm kiếm sẽ giúp thu hẹp dữ liệu nhanh hơn và dẫn đến trace phù hợp để phân tích.
