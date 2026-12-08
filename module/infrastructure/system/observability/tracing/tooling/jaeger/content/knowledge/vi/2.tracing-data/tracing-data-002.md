# Tên span, dịch vụ và thao tác trong tìm kiếm của Jaeger

Jaeger giúp lần theo một yêu cầu đi qua nhiều dịch vụ bằng cách hiển thị các trace và những span cấu thành chúng. Khi tìm kiếm, ba khái niệm cần phân biệt là **dịch vụ (service)**, **thao tác (operation)** và **span**. Dịch vụ cho biết thành phần nào thực hiện công việc; thao tác mô tả loại công việc; span là một lần thực thi cụ thể của thao tác đó trong một trace.

Jaeger v2 sử dụng nền tảng OpenTelemetry Collector. Ứng dụng thường gửi trace bằng OTLP; pipeline tiếp nhận, xử lý rồi ghi dữ liệu vào backend lưu trữ; thành phần truy vấn đọc cùng dữ liệu đó để phục vụ giao diện Jaeger. Vì vậy, kết quả tìm kiếm phụ thuộc đồng thời vào cách ứng dụng đặt tên và gắn thuộc tính cho span, cấu hình pipeline, sampling và khả năng truy vấn của backend.

## 1. Trace, span, service và operation

Một **trace** đại diện cho toàn bộ hành trình của một yêu cầu hoặc một công việc xuyên qua hệ thống. Trace được nhận diện bằng `trace_id`. Nó chứa một hoặc nhiều span có cùng `trace_id` và được liên kết bằng quan hệ cha–con hoặc liên kết span.

| Khái niệm | Ý nghĩa | Cách Jaeger sử dụng |
|---|---|---|
| Trace | Toàn bộ hành trình cần quan sát | Nhóm các span có cùng trace ID thành một kết quả để xem trên biểu đồ thời gian |
| Span | Một đơn vị công việc có thời điểm bắt đầu, kết thúc và ngữ cảnh | Hiển thị thành một thanh trong trace; có span ID, parent span ID, tên, trạng thái và thuộc tính |
| Service | Dịch vụ logic tạo ra span | Được xác định chủ yếu từ resource attribute `service.name`; xuất hiện trong danh sách Service |
| Operation | Loại công việc được thực hiện trong một service | Thường lấy từ tên span (`span.name`); xuất hiện trong danh sách Operation sau khi chọn service |
| Attribute/tag | Dữ liệu mô tả span hoặc resource | Dùng để cung cấp ngữ cảnh và lọc trace khi backend hỗ trợ truy vấn thuộc tính đó |

Ví dụ, một yêu cầu tạo đơn hàng có thể đi qua `api-gateway`, `checkout` và `payment`. Mỗi dịch vụ tạo các span riêng, nhưng những span được truyền đúng ngữ cảnh sẽ cùng thuộc một trace. Một span của `checkout` có thể mang operation `POST /orders`, còn span con khác mang operation `orders.validate`.

```text
Trace: 4bf92f... (một yêu cầu tạo đơn hàng)
|
+-- api-gateway : POST /orders
    |
    +-- checkout : POST /orders
    |   |
    |   +-- checkout : orders.validate
    |   +-- checkout : inventory.reserve
    |
    +-- payment : POST /charges
```

Sơ đồ trên minh họa quan hệ cha–con. Trong trace thực tế, span của các dịch vụ có thể chạy song song; độ dài thanh thể hiện khoảng thời gian thực thi, còn vị trí tương đối thể hiện thời điểm bắt đầu. Nếu ứng dụng không truyền trace context qua lời gọi liên dịch vụ, Jaeger có thể nhận các trace rời rạc thay vì một hành trình thống nhất.

### Service được lấy từ đâu?

Trong OpenTelemetry, `service.name` là resource attribute mô tả tên dịch vụ logic tạo ra telemetry. Resource gắn với các span do cùng một thực thể tài nguyên phát ra. Jaeger dùng `service.name` để phân loại span theo service. Ví dụ:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production
```

Trong ví dụ này, service hiển thị trong Jaeger là `checkout`. Namespace và môi trường bổ sung ngữ cảnh cho resource; chúng không tự động trở thành một service riêng. Tên service nên ổn định giữa các lần triển khai. Nếu đưa tên pod, mã phiên bản, ID người dùng hoặc ID yêu cầu vào `service.name`, danh sách service sẽ bị phân mảnh và khó tìm kiếm.

Nếu không cấu hình tên dịch vụ rõ ràng, SDK có thể dùng giá trị mặc định như `unknown_service` hoặc một biến thể có tên tiến trình. Khi nhiều ứng dụng cùng dùng giá trị mặc định, kết quả tìm kiếm không thể phân biệt chính xác nguồn phát sinh span. Hãy cấu hình `service.name` ngay trong tài nguyên OpenTelemetry của từng dịch vụ.

### Operation là tên span

Operation thường được lấy từ tên span do thư viện instrumentation hoặc mã ứng dụng đặt. Tên này nên diễn tả hành động đang thực hiện, đủ ổn định để có thể chọn trong bộ lọc Operation.

Ví dụ tên phù hợp:

- `GET /orders/{orderId}` cho thao tác đọc một đơn hàng theo route mẫu.
- `POST /orders` cho thao tác tạo đơn hàng.
- `orders.validate` cho bước kiểm tra dữ liệu nghiệp vụ.
- `payment.authorize` cho bước ủy quyền thanh toán.

Tránh tạo tên span từ giá trị thay đổi theo từng yêu cầu như `GET /orders/938274`, `load-user-ana@example.com` hoặc câu SQL đã nội suy tham số. Các tên có cardinality cao làm danh sách operation khó sử dụng, tăng chi phí lưu trữ và có thể vô tình để lộ dữ liệu nhạy cảm. Với HTTP, ưu tiên route mẫu do framework hoặc instrumentation cung cấp thay vì URL đầy đủ có ID động.

Tên operation không nhất thiết là tên hàm trong mã nguồn, tên endpoint hay tên RPC. Nó là nhãn mà instrumentation gán cho span. Hai thư viện khác nhau có thể đặt tên khác nhau cho cùng một loại công việc; hãy kiểm tra span thực tế trong Jaeger trước khi dùng một operation làm bộ lọc.

## 2. Span và các thuộc tính có thể tìm kiếm

Một span thường có các thành phần sau:

- `trace_id`, `span_id` và `parent_span_id` xác định trace và quan hệ giữa các span.
- Tên span xác định operation.
- Thời điểm bắt đầu và thời lượng cho biết span chạy khi nào và trong bao lâu.
- Span kind mô tả vai trò của span, chẳng hạn server, client, producer hoặc consumer.
- Status cho biết span kết thúc bình thường hay có lỗi.
- Attributes mô tả ngữ cảnh của thao tác; events ghi lại sự kiện xảy ra tại một thời điểm trong span; links liên kết span với ngữ cảnh trace khác khi cần.

Một số attribute hữu ích cho truy vết dịch vụ:

| Nhóm | Ví dụ attribute | Mục đích |
|---|---|---|
| HTTP | `http.request.method`, `http.route`, `http.response.status_code` | Tìm request theo phương thức, route và mã phản hồi |
| RPC | `rpc.system`, `rpc.method`, `rpc.service` | Phân tích lời gọi RPC |
| Database | `db.system.name`, `db.operation.name` | Nhận biết loại hệ quản trị và thao tác cơ sở dữ liệu |
| Lỗi | `error.type`, span status | Khoanh vùng thao tác thất bại |
| Resource | `service.name`, `service.namespace`, `deployment.environment.name` | Xác định dịch vụ và môi trường phát sinh telemetry |

Tên attribute cụ thể phụ thuộc phiên bản semantic conventions và thư viện instrumentation. Khi nâng cấp instrumentation, hãy kiểm tra tên và kiểu dữ liệu thực tế trong span; không giả định một khóa cũ vẫn được phát ra với cùng tên. Attribute ở cấp resource mô tả nguồn phát telemetry, còn attribute ở cấp span mô tả một lần thực thi. Giao diện Jaeger có thể hiển thị cả hai dưới dạng tag hoặc process tag, nhưng khả năng lọc chúng phụ thuộc backend và cấu hình lập chỉ mục.

Không phải mọi attribute đều tự động được lập chỉ mục. Một backend có thể hỗ trợ lọc theo một số tag phổ biến nhưng không hỗ trợ tìm kiếm tùy ý trên mọi thuộc tính. Nếu tag nhìn thấy khi mở span nhưng không lọc được trong màn hình Search, hãy kiểm tra khả năng truy vấn và cấu hình index của backend đang dùng.

## 3. Dữ liệu đi qua Jaeger v2 như thế nào?

Jaeger v2 dựa trên kiến trúc OpenTelemetry Collector. Có thể hình dung luồng trace như sau:

```text
Ứng dụng và OpenTelemetry SDK
          |
          | OTLP/gRPC hoặc OTLP/HTTP
          v
Jaeger v2: OTLP receiver
          |
          v
Processors: kiểm soát bộ nhớ, batch, sampling...
          |
          v
Exporter lưu trữ của Jaeger
          |
          v
Backend lưu trace
          |
          v
Jaeger Query và giao diện tìm kiếm
```

OTLP/gRPC thường dùng cổng `4317`, còn OTLP/HTTP thường dùng cổng `4318`. Đây là cổng mặc định phổ biến của OTLP; trong Kubernetes, Service, Ingress hoặc cấu hình Collector có thể ánh xạ sang cổng khác. Hãy kiểm tra endpoint mà ứng dụng thực sự gửi đến.

Trong cấu hình Jaeger v2, receiver, processor và exporter được khai báo trong pipeline traces của Collector. Phần lưu trữ và phần truy vấn phải cùng trỏ đến backend phù hợp. Tên component và cách khai báo backend phụ thuộc bản phân phối cùng cấu hình triển khai; không nên sao chép nguyên cấu hình của Jaeger phiên bản cũ mà chưa đối chiếu với cấu hình v2 đang chạy.

Ba điểm ảnh hưởng trực tiếp đến kết quả tìm kiếm:

1. **Tiếp nhận:** receiver phải nhận đúng giao thức và endpoint; pipeline phải có receiver OTLP được bật.
2. **Xử lý và lưu trữ:** processor có thể thay đổi, lấy mẫu hoặc loại bỏ dữ liệu; exporter phải ghi span thành công vào backend.
3. **Truy vấn:** Jaeger Query phải đọc đúng backend mà pipeline ghi vào. Nếu hai phía dùng cấu hình lưu trữ khác nhau, trace có thể đã được tiếp nhận nhưng không xuất hiện trên giao diện đang mở.

Sampling cũng ảnh hưởng trực tiếp đến khả năng tìm kiếm. Trace không được SDK lấy mẫu hoặc bị processor loại bỏ sẽ không có mặt trong backend. Việc không tìm thấy trace vì thế chưa đủ để kết luận ứng dụng không tạo span; cần kiểm tra quyết định sampling và trạng thái xuất dữ liệu ở từng chặng.

## 4. Tìm kiếm theo service, operation và tag

Màn hình Search của Jaeger thường cho phép chọn khoảng thời gian (Lookback), Service, Operation, Tags và giới hạn thời lượng trace (Min Duration, Max Duration). Tên hoặc cách bố trí trường có thể thay đổi theo phiên bản giao diện và cấu hình.

### Quy trình tìm kiếm

1. Chọn Lookback đủ rộng để bao phủ thời điểm xảy ra sự cố. Dữ liệu cũ hơn thời hạn lưu trữ không thể được tìm thấy dù bộ lọc chính xác.
2. Chọn Service để giới hạn các trace có span phát ra từ dịch vụ đó.
3. Chọn Operation để giới hạn loại công việc trong service đã chọn. Danh sách operation thường phụ thuộc service và dữ liệu hiện có trong backend.
4. Thêm tag để tìm trace có thuộc tính phù hợp, ví dụ mã phản hồi HTTP hoặc loại lỗi, nếu backend hỗ trợ truy vấn khóa đó.
5. Dùng Min Duration hoặc Max Duration để thu hẹp theo thời lượng trace, sau đó mở kết quả và xem waterfall để xác định span cụ thể gây chậm hoặc lỗi.

Ví dụ, để điều tra yêu cầu tạo đơn hàng bị lỗi, có thể bắt đầu với Service `checkout`, Operation `POST /orders` và tag mã phản hồi `500`. Cú pháp nhập tag trên giao diện tùy phiên bản; hãy dùng đúng định dạng mà Jaeger UI đang hiển thị. Đừng giả định tên tag cũ như `http.status_code` tương đương với `http.response.status_code` nếu instrumentation đã chuyển sang semantic conventions mới.

### Truy vấn qua API

Jaeger Query cung cấp API tìm trace. Ví dụ sau minh họa truy vấn theo service, operation và tag; thay host, cổng, tên operation và thuộc tính cho khớp môi trường đang chạy:

```bash
curl -G 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'tags={"http.response.status_code":"500"}' \
  --data-urlencode 'limit=20'
```

Tham số `tags` của API nhận một đối tượng JSON dạng khóa–giá trị được URL encode. Ví dụ dùng giá trị chuỗi `"500"`; hãy đối chiếu kiểu dữ liệu được lưu nếu bộ lọc không khớp. API, cổng HTTP và các tham số được hỗ trợ cần được kiểm tra theo phiên bản Jaeger Query triển khai.

### Kết quả tìm kiếm là trace

Search trả về các trace phù hợp với điều kiện truy vấn. Một trace có thể chứa nhiều span từ nhiều service và operation. Khi một span đáp ứng bộ lọc, kết quả vẫn hiển thị toàn bộ trace để người vận hành xem được ngữ cảnh trước và sau span đó. Vì vậy, sau khi mở trace, hãy kiểm tra tên service và operation trên từng hàng trong waterfall để tìm đúng span khớp điều kiện.

Ví dụ: lọc Service `payment` có thể trả về một trace bắt đầu ở `api-gateway`, đi qua `checkout` rồi mới gọi `payment`. Đây là hành vi mong đợi: trace mô tả cả hành trình, trong khi bộ lọc giúp tìm hành trình có chứa công việc từ service được chọn.

## 5. Đọc waterfall để xác định span cần điều tra

Sau khi mở một trace, đọc waterfall từ span gốc xuống các span con:

- Xác định span gốc và operation của request đầu vào.
- Tìm span có thời lượng bất thường so với các span cùng loại hoặc cùng luồng xử lý.
- Kiểm tra service và operation của span chậm để xác định thành phần sở hữu công việc.
- Mở chi tiết span, xem status, attributes, events và process/resource tags.
- Đối chiếu thời gian bắt đầu, thời lượng và quan hệ cha–con để phân biệt thời gian xử lý nội bộ với thời gian chờ dịch vụ phụ thuộc.

Một span cha dài hơn span con là bình thường vì span cha có thể bao gồm thời gian chuẩn bị, xử lý và chờ nhiều lời gọi con. Nếu các span con chạy song song, tổng thời lượng của chúng có thể lớn hơn thời lượng span cha. Hãy dùng quan hệ và khoảng thời gian trên waterfall thay vì cộng đơn giản thời lượng của mọi span.

Tên service và operation giúp định vị thành phần, nhưng không tự giải thích nguyên nhân. Ví dụ, span `payment.authorize` kéo dài có thể do truy vấn cơ sở dữ liệu, lời gọi mạng, khóa nội bộ hoặc retry. Cần xem các span con, attributes và events để tìm bằng chứng cụ thể.

## 6. Chẩn đoán khi không tìm thấy service, operation hoặc trace

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy service trong danh sách | OTLP chưa tới receiver; pipeline chưa bật; `service.name` thiếu hoặc không nhất quán; trace chưa được lưu | Kiểm tra endpoint/giao thức OTLP, log receiver và exporter, resource của span, trạng thái backend |
| Có service nhưng không có operation mong muốn | Instrumentation chưa tạo span; tên span khác dự kiến; operation chỉ xuất hiện ngoài khoảng thời gian đang chọn | Mở một trace của service, xem tên span thực tế, mở rộng Lookback và kiểm tra mã instrumentation |
| Có span nhưng lọc tag không ra kết quả | Dùng sai tên hoặc kiểu attribute; tag nằm ở resource thay vì span; backend chưa lập chỉ mục khóa đó | Mở chi tiết span để xem dữ liệu thực tế, kiểm tra semantic conventions và khả năng truy vấn của storage |
| Trace chỉ có một phần dịch vụ | Mất trace context; một dịch vụ không export span; sampling hoặc processor loại bỏ span; các collector xử lý không nhất quán | Kiểm tra propagation, sampling, log export và cấu hình pipeline trên các dịch vụ liên quan |
| Không thấy trace trong khoảng thời gian dự kiến | Lookback sai; retention đã xóa dữ liệu; đồng hồ giữa các máy lệch; trace chưa được ghi | Mở rộng khoảng thời gian, kiểm tra retention, đồng bộ thời gian và log ghi storage |
| Service/operation xuất hiện thành nhiều mục gần giống nhau | Tên thay đổi theo pod, phiên bản, ID hoặc URL động | Chuẩn hóa `service.name` và span name; chuyển giá trị biến thiên thành attribute có chọn lọc |

Khi truy vấn không có kết quả, hãy kiểm tra từ ngoài vào trong: thời gian và bộ lọc; tên service và operation thực tế; span có đến receiver hay không; pipeline có loại bỏ span hay không; exporter có ghi thành công hay không; Query có đọc đúng backend và index hay không. Cách kiểm tra theo từng chặng giúp phân biệt lỗi đặt tên, lỗi thu thập, lỗi lưu trữ và giới hạn truy vấn.

Không đưa token, mật khẩu, dữ liệu cá nhân hoặc nội dung nhạy cảm vào span name hay attributes. Trace thường được nhiều nhóm vận hành truy cập và có thể được lưu lâu hơn log ứng dụng. Chỉ ghi những thuộc tính cần thiết cho điều tra, đồng thời tuân thủ chính sách che lọc dữ liệu của hệ thống.

## 7. Bài thực hành: tìm yêu cầu tạo đơn hàng chậm

Giả sử người dùng báo rằng thao tác tạo đơn hàng đôi khi mất nhiều thời gian. Thực hiện các bước sau trong Jaeger:

1. Chọn Lookback bao phủ thời điểm người dùng gặp lỗi, chẳng hạn một giờ gần nhất.
2. Chọn Service `checkout` và Operation `POST /orders` sau khi xác nhận các tên này có trong dữ liệu.
3. Đặt Min Duration để tập trung vào các trace chậm hơn ngưỡng điều tra của nhóm. Nếu đang tìm request lỗi, thêm tag mã phản hồi phù hợp với attribute thực tế.
4. Mở một trace kết quả, xác định span `checkout` có thời lượng lớn và xem các span con.
5. Nếu thời gian tập trung ở lời gọi `payment`, chuyển sang kiểm tra span của service `payment`; nếu tập trung ở `inventory`, kiểm tra lời gọi tương ứng.
6. Ghi lại trace ID, service, operation, span ID, thời lượng và các attribute liên quan để đối chiếu với log hoặc metric.

Trong quá trình thực hành, thử bỏ bộ lọc Operation rồi tìm lại theo Service. Nếu trace xuất hiện, nguyên nhân có thể là tên operation đã khác với giả định ban đầu. Tiếp theo, mở span và so sánh tên attribute thực tế với khóa tag đang dùng. Bài tập này giúp xác nhận đồng thời quy ước đặt tên, dữ liệu instrumentation và khả năng tìm kiếm của backend.

## 8. Danh sách kiểm tra trước khi dựa vào kết quả Search

- Mỗi dịch vụ có `service.name` ổn định và phân biệt được với các dịch vụ khác.
- Span name mô tả loại công việc, không chứa ID hoặc dữ liệu thay đổi theo từng request.
- Trace context được truyền qua các lời gọi liên dịch vụ.
- OTLP receiver nhận đúng giao thức và endpoint; pipeline traces đã nối receiver, processor và exporter.
- Sampling phù hợp với mục tiêu điều tra; nhóm vận hành hiểu những trace nào có thể bị loại bỏ.
- Jaeger Query đọc đúng backend; retention và index đáp ứng nhu cầu truy vấn.
- Tag dùng trong bộ lọc tồn tại trong span/resource với đúng tên và kiểu dữ liệu.
- Khoảng thời gian tìm kiếm bao phủ thời điểm sự cố và đồng hồ các thành phần được đồng bộ.

Khi các điều kiện này được đáp ứng, Service giúp khoanh vùng thành phần, Operation giúp chọn loại công việc, còn span và attributes cung cấp bằng chứng ở cấp lần thực thi. Kết hợp bộ lọc Search với waterfall sẽ giúp lần theo nguyên nhân chậm, lỗi hoặc đứt đoạn trong trace của hệ thống phân tán.
