# Hệ lưu trữ và phân tích (backend) trong kiến trúc tổng thể

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của backend trong vòng đời telemetry và phân biệt backend với OpenTelemetry SDK, exporter và Collector.
- Mô tả cách traces, metrics và logs được tiếp nhận, lưu trữ, lập chỉ mục, truy vấn và hiển thị.
- Phân tích các lựa chọn kiến trúc triển khai backend tập trung, phân tán và kết hợp.
- Đánh giá các yếu tố ảnh hưởng đến khả năng mở rộng, độ trễ truy vấn, độ bền dữ liệu, bảo mật và chi phí.
- Thiết kế luồng dữ liệu từ ứng dụng Java/Spring Boot qua Collector đến các backend để hỗ trợ điều tra sự cố xuyên dịch vụ.

## 1. Backend đứng ở đâu trong kiến trúc OpenTelemetry?

Một ứng dụng tạo telemetry chưa đủ để người vận hành có thể tìm kiếm và phân tích dữ liệu. Telemetry cần được tiếp nhận, xử lý, lưu giữ và cung cấp qua giao diện truy vấn hoặc dashboard. Các hệ thống đảm nhiệm những công việc này thường được gọi chung là observability backend hoặc telemetry backend.

Backend có thể là một nền tảng thống nhất xử lý nhiều loại tín hiệu, hoặc là tập hợp các hệ thống chuyên biệt: một hệ thống lưu trace, một hệ thống lưu metric và một hệ thống quản lý log. Dù tổ chức theo cách nào, backend nằm ở phía nhận và phân tích dữ liệu trong kiến trúc tổng thể.

Các thành phần cần phân biệt:

- **Ứng dụng và instrumentation:** mã ứng dụng, thư viện instrument hoặc Java agent tạo ra spans, metrics và logs. Trong ứng dụng Java/Spring Boot, instrumentation có thể tự động theo dõi HTTP server, HTTP client và một số thư viện; mã nghiệp vụ có thể bổ sung span khi cần.
- **OpenTelemetry API và SDK:** API cung cấp giao diện tạo telemetry; SDK quản lý context, xử lý dữ liệu, sampling và exporter theo cấu hình.
- **Exporter:** chuyển tín hiệu từ SDK hoặc Collector đến một đích nhận. OTLP là giao thức phổ biến để vận chuyển telemetry.
- **OpenTelemetry Collector:** tiếp nhận, xử lý và định tuyến telemetry. Collector có thể chạy gần ứng dụng hoặc ở tầng gateway dùng chung.
- **Backend:** tiếp nhận dữ liệu đã xuất, lưu trữ, lập chỉ mục, thực hiện truy vấn và cung cấp kết quả cho công cụ phân tích.
- **Giao diện phân tích và cảnh báo:** dashboard, trình khám phá trace, log search, truy vấn metric và hệ thống cảnh báo giúp con người hoặc quy trình tự động sử dụng dữ liệu.

Collector không phải backend lưu trữ. Collector có thể nhận dữ liệu từ nhiều ứng dụng, áp dụng batch, filter, sampling hoặc chuyển đổi thuộc tính rồi xuất đi. Backend chịu trách nhiệm giữ dữ liệu đủ lâu và cung cấp cách truy vấn phù hợp. Tách hai vai trò này giúp thay đổi backend mà ít phải sửa từng ứng dụng, đồng thời cho phép một luồng telemetry được định tuyến đến nhiều đích khi có nhu cầu.

## 2. Luồng dữ liệu từ ứng dụng đến nơi phân tích

Một kiến trúc phổ biến cho hệ thống Java/Spring Boot có thể mô tả như sau:

~~~text
Java / Spring Boot services
  |  OpenTelemetry API, SDK, auto/manual instrumentation
  |  OTLP
  v
Collector agent (gần ứng dụng hoặc node)
  |  batch, memory limit, filter, sampling
  v
Collector gateway (tập trung, định tuyến)
  |-------------------- traces --------------------> Trace backend
  |-------------------- metrics -------------------> Metrics backend
  |-------------------- logs ----------------------> Logs backend
                                                       |
                                                       v
                                          Query / dashboards / alerts
~~~

Không phải hệ thống nào cũng cần cả agent lẫn gateway. Ở môi trường nhỏ, ứng dụng có thể gửi trực tiếp đến một Collector gateway. Ở môi trường lớn, Collector agent tại node giúp nhận telemetry gần nguồn; gateway có thể tập trung chính sách, xác thực, định tuyến và xuất dữ liệu. Cần chọn mô hình dựa trên lưu lượng, giới hạn mạng, yêu cầu cô lập và khả năng vận hành.

Luồng dữ liệu thường diễn ra theo các bước:

1. Ứng dụng instrument thao tác và tạo telemetry cùng resource, attributes và context phù hợp.
2. SDK áp dụng cấu hình như sampler, batch span processor hoặc metric reader, sau đó gửi dữ liệu qua exporter.
3. Collector nhận dữ liệu qua receiver, xử lý bằng các processor và chuyển đến exporter đã cấu hình.
4. Backend nhận dữ liệu, xác thực nguồn gửi, kiểm tra định dạng và ghi vào tầng lưu trữ tương ứng.
5. Hệ thống truy vấn đọc dữ liệu theo thời gian, dịch vụ, thuộc tính hoặc trace ID.
6. Dashboard và công cụ phân tích kết hợp kết quả để phát hiện bất thường, điều tra yêu cầu hoặc đánh giá mục tiêu dịch vụ.

OTLP quy định cách mã hóa và truyền telemetry; nó không quy định backend phải lưu dữ liệu theo cấu trúc vật lý nào, truy vấn bằng ngôn ngữ nào hoặc hiển thị ra sao. Một backend có thể nhận OTLP trực tiếp, hoặc nhận dữ liệu từ Collector thông qua exporter và giao thức riêng. Vì vậy, cần kiểm tra khả năng tương thích giữa phiên bản Collector, loại exporter và backend triển khai.

## 3. Backend cho từng loại tín hiệu

Traces, metrics và logs có đặc điểm dữ liệu khác nhau. Vì vậy, cách lưu trữ, lập chỉ mục và truy vấn cũng khác nhau, kể cả khi một nền tảng cung cấp giao diện thống nhất.

### 3.1. Trace backend

Trace backend lưu các span thuộc trace để dựng lại hành trình của một yêu cầu. Một span thường chứa:

- Trace ID và Span ID để nhận diện trace và span.
- Parent Span ID để biểu diễn quan hệ cha-con.
- Tên thao tác, thời điểm bắt đầu, thời lượng và trạng thái.
- Resource attributes để nhận diện dịch vụ, phiên bản, instance và môi trường.
- Span attributes, events và links để bổ sung ngữ cảnh.

Backend dùng các trường này để dựng cây span, sắp xếp theo thời gian và hiển thị quan hệ giữa các dịch vụ. Người vận hành thường tìm trace theo dịch vụ, tên thao tác, khoảng thời gian, trạng thái lỗi, thời lượng hoặc một thuộc tính đã được lập chỉ mục.

Một số điểm thiết kế quan trọng:

- **Lưu theo trace và thời gian:** span của cùng trace cần có thể được truy xuất để dựng lại hành trình. Backend có thể phân vùng theo thời gian hoặc khóa phân vùng khác nhằm cân bằng ghi và đọc.
- **Lập chỉ mục có chọn lọc:** lập chỉ mục mọi thuộc tính có thể làm tăng đáng kể dung lượng và chi phí. Những thuộc tính thường dùng để tìm kiếm, như service name, operation, status hoặc environment, thường có giá trị hơn các định danh riêng lẻ.
- **Truy xuất theo Trace ID:** khi người dùng lấy được trace ID từ log hoặc một sự kiện, backend cần hỗ trợ tìm toàn bộ trace theo ID với độ trễ phù hợp.
- **Sampling và dữ liệu thiếu:** backend chỉ có thể hiển thị những span đã được gửi và lưu thành công. Nếu head sampling loại trace từ đầu hoặc một phần span bị mất trên đường truyền, trace hiển thị có thể không đầy đủ.

Trace backend hỗ trợ trả lời câu hỏi “yêu cầu này đã đi qua đâu và bước nào bất thường?”. Nó không thay thế metric tổng hợp để theo dõi xu hướng trên toàn bộ lưu lượng.

### 3.2. Metrics backend

Metrics backend lưu các phép đo dạng số theo thời gian. Một chuỗi thời gian thường được xác định bởi tên metric và tập thuộc tính (labels hoặc dimensions), kèm các điểm dữ liệu có timestamp và giá trị.

Ví dụ về các phép đo:

- Số yêu cầu HTTP theo dịch vụ, route và mã trạng thái.
- Thời lượng xử lý yêu cầu dưới dạng histogram.
- Số kết nối đang mở tại mỗi instance.
- Dung lượng bộ nhớ hoặc độ sâu hàng đợi theo thời gian.

Metrics backend thường được tối ưu cho ghi dữ liệu liên tục và truy vấn tổng hợp theo khoảng thời gian. Các chức năng phổ biến gồm:

- Tính tốc độ tăng của counter và tổng hợp theo cửa sổ thời gian.
- Tổng hợp theo service, route, vùng triển khai hoặc status code.
- Tính percentile từ histogram hoặc dữ liệu phân phối tương ứng.
- Downsampling hoặc rollup để giữ xu hướng dài hạn với độ chi tiết thấp hơn.
- Đánh giá biểu thức cảnh báo và cung cấp dữ liệu cho dashboard.

Cardinality là yếu tố đặc biệt quan trọng. Mỗi tổ hợp giá trị thuộc tính có thể tạo thành một chuỗi thời gian riêng. Nếu metric HTTP gắn user ID, order ID hoặc URL chứa mã định danh, số chuỗi thời gian có thể tăng rất nhanh. Điều này làm tăng bộ nhớ, chỉ mục, dung lượng lưu trữ và thời gian truy vấn. Hãy dùng route đã chuẩn hóa và các chiều có tập giá trị được kiểm soát; dùng trace hoặc log khi cần tìm một yêu cầu hay thực thể cụ thể.

Với histogram, cần hiểu cách backend biểu diễn và tổng hợp dữ liệu phân phối. Không phải cách tính percentile nào cũng có thể gộp chính xác từ các percentile đã tính riêng. Nên giữ dữ liệu histogram hoặc cấu trúc phân phối phù hợp để truy vấn tổng hợp có ý nghĩa.

### 3.3. Logs backend

Logs backend lưu các bản ghi sự kiện, thường gồm timestamp, severity, body và attributes. Log có thể là văn bản tự do hoặc dữ liệu có cấu trúc như JSON. Log có cấu trúc giúp backend lập chỉ mục theo trường và lọc theo các điều kiện rõ ràng.

Một bản ghi log minh họa:

~~~json
{
  "timestamp": "2026-12-05T07:30:12.481Z",
  "severity": "ERROR",
  "service.name": "order-service",
  "service.version": "2.3.1",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "body": "Inventory reservation timed out",
  "attributes": {
    "dependency.name": "inventory-service",
    "error.type": "TimeoutException"
  }
}
~~~

Logs backend thường cần hỗ trợ:

- Tìm kiếm theo khoảng thời gian, severity, dịch vụ và trường có cấu trúc.
- Tìm kiếm nội dung khi cần tra cứu thông điệp hoặc stack trace.
- Lọc theo trace ID hoặc span ID để mở đúng trace liên quan.
- Quản lý chỉ mục, phân vùng, nén và thời hạn lưu giữ.

Không phải mọi log đều cần lập chỉ mục toàn văn. Lập chỉ mục quá rộng làm tăng chi phí ghi và lưu trữ. Một số hệ thống chỉ lập chỉ mục các trường quan trọng, sau đó lưu phần nội dung còn lại ở tầng lưu trữ rẻ hơn. Cần cân bằng tốc độ tìm kiếm, khả năng phân tích và chi phí.

Log có thể chứa thông tin nhạy cảm do ứng dụng vô tình ghi ra. Việc lọc dữ liệu nên được thực hiện càng gần nguồn càng tốt, đồng thời có lớp kiểm soát tại Collector hoặc backend để giảm nguy cơ lưu trữ thông tin không được phép.

### 3.4. Nền tảng hợp nhất và backend chuyên biệt

Một nền tảng observability hợp nhất có thể cung cấp giao diện chung để tìm trace, metric và log. Tuy vậy, dữ liệu bên dưới vẫn có thể được lưu trong các engine hoặc tầng lưu trữ khác nhau. Một tổ chức cũng có thể dùng backend chuyên biệt cho từng tín hiệu để tối ưu chi phí, hiệu năng hoặc yêu cầu vận hành.

| Tiêu chí | Nền tảng hợp nhất | Backend chuyên biệt |
|---|---|---|
| Trải nghiệm truy vấn | Có thể liên kết tín hiệu trong một giao diện | Có thể cần tích hợp giữa nhiều giao diện |
| Tối ưu lưu trữ | Tối ưu theo thiết kế của nền tảng | Chọn engine phù hợp từng loại dữ liệu |
| Vận hành | Ít hệ thống cần quản lý trực tiếp hơn | Cần quản lý nhiều thành phần và luồng dữ liệu |
| Khả năng thay thế | Có thể phụ thuộc API và mô hình dữ liệu của nền tảng | Dễ thay một thành phần nếu hợp đồng dữ liệu rõ |
| Chi phí | Phụ thuộc gói dịch vụ và lượng ingest | Có thể tối ưu riêng nhưng tăng chi phí vận hành |

Không có mô hình phù hợp cho mọi tổ chức. Quyết định cần dựa trên lưu lượng, kỹ năng đội ngũ, yêu cầu truy vấn, chính sách dữ liệu, khả năng tích hợp và tổng chi phí sở hữu.

## 4. Liên kết traces, metrics và logs trong backend

Giá trị lớn của kiến trúc observability xuất hiện khi người vận hành chuyển được từ một tín hiệu sang tín hiệu khác mà vẫn giữ đúng ngữ cảnh.

### 4.1. Liên kết log với trace

Khi ứng dụng ghi log trong quá trình xử lý một span hiện tại, log có thể mang trace ID và span ID. Backend log cho phép mở trace tương ứng từ bản ghi; trace backend cũng có thể hiển thị log liên quan nếu hai hệ thống được cấu hình tích hợp.

Để liên kết đáng tin cậy:

- Trace ID và Span ID phải được lấy từ context hiện hành, không tự sinh một ID không liên quan cho mỗi dòng log.
- Các trường định danh cần dùng định dạng nhất quán giữa ứng dụng, Collector và backend.
- Timestamp phải đủ chính xác để đối chiếu log với khoảng thời gian của span.
- Quyền truy cập và thời hạn lưu giữ giữa các backend cần được cân nhắc để liên kết không dẫn đến việc lộ dữ liệu ngoài phạm vi cho phép.

### 4.2. Liên kết metric với trace

Metric tổng hợp có thể phát hiện một khoảng thời gian hoặc một route có độ trễ tăng. Để đi từ điểm bất thường đến ví dụ cụ thể, hệ thống có thể dùng exemplar. Exemplar là thông tin tham chiếu gắn với một phép đo, thường có trace ID, để người vận hành mở một trace đại diện từ biểu đồ metric.

Exemplar không thay thế trace sampling và cũng không bảo đảm mọi điểm đo đều có trace tương ứng. Nó tạo một liên kết hữu ích giữa phép đo tổng hợp và một ví dụ chi tiết đã được thu thập.

### 4.3. Dùng chung ngữ cảnh resource

Resource attributes như service.name, service.version và deployment.environment.name giúp nhóm dữ liệu của nhiều tín hiệu theo cùng một dịch vụ, phiên bản và môi trường. Nếu mỗi tín hiệu sử dụng tên dịch vụ hoặc cách viết môi trường khác nhau, việc chuyển từ dashboard sang trace hoặc log sẽ dễ bị sai lệch.

Do đó, cần xác định quy ước resource từ sớm, kiểm tra giá trị do Java agent và instrumentation thủ công tạo ra, đồng thời chuẩn hóa ở Collector khi có lý do rõ ràng. Không nên đổi tên thuộc tính tùy tiện ở nhiều tầng vì sẽ làm khó truy vết nguồn gốc dữ liệu.

## 5. Tổ chức lưu trữ, lập chỉ mục và thời hạn lưu giữ

Backend cần xử lý hai nhu cầu khác nhau: tiếp nhận dữ liệu liên tục với tốc độ cao và phục vụ truy vấn tương tác. Thiết kế lưu trữ tốt phải cân bằng cả đường ghi lẫn đường đọc.

### 5.1. Các tầng lưu trữ

Một kiến trúc có thể chia dữ liệu thành các tầng:

- **Hot storage:** dữ liệu mới, được truy vấn thường xuyên, ưu tiên tốc độ ghi và đọc.
- **Warm storage:** dữ liệu cũ hơn, vẫn cần điều tra nhưng có thể chấp nhận truy vấn chậm hơn hoặc ít chỉ mục hơn.
- **Cold storage:** dữ liệu lưu dài hạn phục vụ kiểm toán, phân tích lịch sử hoặc yêu cầu tuân thủ; chi phí thấp hơn nhưng truy xuất chậm hơn.

Không nhất thiết phải có đủ ba tầng. Chính sách lưu giữ nên khác nhau theo loại tín hiệu và mục tiêu sử dụng. Trace chi tiết có thể chỉ cần lưu trong thời gian ngắn; metric đã tổng hợp có thể hữu ích trong thời gian dài; log có thể phải tuân theo chính sách nghiệp vụ hoặc pháp lý riêng.

### 5.2. Retention và lifecycle

Retention là thời gian dữ liệu được giữ trong hệ thống trước khi hết hạn hoặc chuyển tầng. Khi thiết kế retention, hãy xác định:

- Đội vận hành cần điều tra sự cố trong khoảng thời gian bao lâu?
- Có yêu cầu kiểm toán hoặc tuân thủ nào quy định thời hạn lưu?
- Dữ liệu nào có thể tổng hợp hoặc nén sau một khoảng thời gian?
- Dữ liệu nào cần xóa sớm vì chứa thông tin nhạy cảm hoặc không còn mục đích sử dụng?
- Chi phí lưu trữ và truy vấn tăng như thế nào theo thời hạn?

Xóa dữ liệu cần được thực hiện theo lifecycle có kiểm soát, bao gồm bản sao, chỉ mục và dữ liệu lưu trữ phụ. Chỉ đặt retention ở giao diện truy vấn mà không áp dụng vào tầng lưu thực tế có thể khiến dữ liệu vẫn tồn tại lâu hơn dự kiến.

### 5.3. Phân vùng và chỉ mục

Phân vùng (partitioning) chia dữ liệu thành các phần để mở rộng ghi, đọc và xóa theo thời gian hoặc khóa phân vùng. Chỉ mục giúp tìm nhanh theo trường quan trọng nhưng tiêu tốn tài nguyên khi ghi và lưu.

Một số nguyên tắc:

- Chọn khóa phân vùng phù hợp với mẫu truy vấn thường gặp và phân bố dữ liệu.
- Tránh một phân vùng trở thành điểm nóng do lưu lượng tập trung.
- Chỉ lập chỉ mục các trường có giá trị tìm kiếm thực tế.
- Theo dõi kích thước chỉ mục, độ trễ truy vấn và tỷ lệ truy vấn không hiệu quả.
- Kiểm tra ảnh hưởng của thuộc tính cardinality cao trước khi bật lập chỉ mục rộng.

Với trace, truy vấn theo Trace ID và các trường dịch vụ/thời gian thường rất quan trọng. Với metric, truy vấn theo tên metric, thuộc tính và cửa sổ thời gian là chủ đạo. Với log, truy vấn theo thời gian, severity, dịch vụ và trường cấu trúc thường xuyên được sử dụng.

## 6. Khả năng mở rộng và độ tin cậy của backend

Khi số dịch vụ và lưu lượng tăng, backend phải xử lý đồng thời tốc độ ingest, dung lượng lưu, truy vấn và số người dùng. Một kiến trúc chỉ tối ưu đường ghi có thể khiến dashboard chậm; kiến trúc chỉ tối ưu truy vấn có thể làm ingest nghẽn.

### 6.1. Ingest và backpressure

Backend có thể chậm hoặc tạm thời không nhận dữ liệu vì quá tải, bảo trì hay lỗi mạng. Khi đó, Collector và SDK cần có chính sách retry, timeout, queue và giới hạn bộ nhớ phù hợp.

Các cơ chế thường dùng:

- Batch để giảm số lần gửi và tăng hiệu quả truyền dữ liệu.
- Retry với backoff để xử lý lỗi tạm thời mà không tạo vòng lặp gửi dồn dập.
- Queue trong Collector để hấp thụ dao động ngắn giữa tốc độ gửi và tốc độ nhận.
- Persistent queue nếu cần giữ dữ liệu qua một số tình huống Collector khởi động lại và cấu hình lưu trữ cho phép.
- Giới hạn bộ nhớ và hàng đợi để bảo vệ tiến trình khi backend không phục hồi kịp.

Queue không phải dung lượng vô hạn. Nếu tốc độ ingest luôn lớn hơn tốc độ backend xử lý, hàng đợi sẽ đầy và dữ liệu có thể bị loại bỏ. Cần theo dõi độ sâu queue, số lần retry, lỗi export, thời gian chờ và mức sử dụng tài nguyên.

### 6.2. Mở rộng ngang

Backend thường mở rộng bằng cách bổ sung node cho các thành phần tiếp nhận, lưu trữ hoặc truy vấn. Tuy nhiên, tăng số node không tự động làm hệ thống nhanh hơn. Cần hiểu điểm nghẽn nằm ở mạng, CPU, I/O, chỉ mục, phân vùng hay truy vấn.

Khi mở rộng, cần xem xét:

- Cân bằng tải giữa các Collector gateway và endpoint ingest.
- Khả năng định tuyến các span của cùng trace đến nơi xử lý phù hợp, đặc biệt khi dùng tail sampling.
- Phân vùng dữ liệu và phân phối shard hoặc partition.
- Khả năng mở rộng riêng tầng query để dashboard không cạnh tranh tài nguyên với ingest.
- Phục hồi khi node hoặc vùng triển khai gặp sự cố.

Tail sampling cần các span của cùng trace được gom về cùng một sampler trong khoảng thời gian cần thiết. Nếu các span bị phân tán không nhất quán, sampler có thể đưa ra quyết định trên một trace không đầy đủ. Vì vậy, cấu hình load balancing cho pipeline có tail sampling phải tính đến trace ID.

### 6.3. Độ bền và tính sẵn sàng

Backend cần có cơ chế sao chép dữ liệu, phục hồi sau lỗi và giám sát sức khỏe của chính nó. Cần phân biệt:

- **Durability:** dữ liệu đã xác nhận nhận có còn sau khi tiến trình hoặc node gặp lỗi hay không.
- **Availability:** người dùng có thể truy vấn và gửi dữ liệu trong lúc một thành phần gặp sự cố hay không.
- **Consistency:** các bản sao hoặc truy vấn có thể nhìn thấy dữ liệu mới ở mức độ nào.
- **Recovery:** thời gian và mức dữ liệu có thể mất khi phục hồi.

Không hệ thống nào bảo đảm mọi dữ liệu đều được lưu trong mọi tình huống. Cần hiểu cam kết của backend, giới hạn queue của Collector, thời gian retry và các tình huống có thể gây mất telemetry. Đối với điều tra sự cố, việc ghi nhận rõ khoảng thời gian mất dữ liệu cũng quan trọng để tránh kết luận sai.

## 7. Bảo mật, phân quyền và quản trị dữ liệu

Telemetry có thể tiết lộ cấu trúc hệ thống, tên dịch vụ, đường dẫn nội bộ, lỗi và thông tin người dùng. Backend vì vậy cần được bảo vệ như một hệ thống dữ liệu quan trọng.

Các lớp kiểm soát nên được xem xét:

- **Mã hóa đường truyền:** dùng TLS giữa ứng dụng, Collector và backend khi dữ liệu đi qua mạng cần bảo vệ.
- **Xác thực nguồn gửi:** cấp credential hoặc danh tính dịch vụ cho thành phần được phép gửi telemetry; quản lý vòng đời và xoay vòng credential.
- **Phân quyền truy vấn:** giới hạn người dùng theo tổ chức, môi trường, nhóm dịch vụ hoặc tenant.
- **Cách ly tenant:** bảo đảm dữ liệu của một nhóm không bị truy vấn bởi nhóm khác nếu chính sách yêu cầu cách ly.
- **Lọc và che dữ liệu:** loại bỏ token, mật khẩu, dữ liệu thanh toán và thông tin cá nhân không cần thiết trước khi lưu.
- **Audit:** ghi nhận hoạt động truy cập hoặc thay đổi chính sách quan trọng khi yêu cầu quản trị cần theo dõi.
- **Retention và xóa:** thực thi thời hạn lưu giữ, quy trình xóa và yêu cầu về vị trí lưu trữ.

Không nên dựa hoàn toàn vào việc ẩn trường trên dashboard để bảo vệ dữ liệu. Nếu dữ liệu nhạy cảm đã được gửi và lưu trong backend, người có quyền truy cập thấp hơn vẫn có thể tìm thấy nó qua API hoặc truy vấn khác. Hãy giảm dữ liệu nhạy cảm ngay tại nguồn và kiểm tra lại ở các tầng tiếp nhận.

## 8. Truy vấn, dashboard và phân tích sự cố

Backend cung cấp dữ liệu; công cụ truy vấn biến dữ liệu thành câu trả lời. Mỗi tín hiệu có mẫu truy vấn riêng:

- **Metrics:** chọn metric, khoảng thời gian, bộ lọc thuộc tính và phép tổng hợp. Ví dụ, theo dõi tỷ lệ lỗi hoặc p95 của route tạo đơn hàng theo từng service version.
- **Traces:** lọc trace theo service, operation, trạng thái, thời lượng hoặc thuộc tính; mở trace để xem span nào chiếm thời gian.
- **Logs:** lọc theo thời gian, severity, service và nội dung; sau đó tìm trace ID để chuyển sang trace liên quan.

Dashboard nên tập trung vào câu hỏi vận hành và chỉ số có hành động đi kèm. Một dashboard có quá nhiều biểu đồ nhưng không chỉ ra ngưỡng bất thường hoặc bước điều tra tiếp theo sẽ khó sử dụng trong sự cố.

### 8.1. Kết hợp backend trong một tình huống

Giả sử p95 của endpoint POST /orders tăng đột ngột sau khi triển khai phiên bản mới.

1. Dashboard metric cho thấy độ trễ tăng chủ yếu ở order-service và tỷ lệ lỗi timeout tăng trong môi trường production.
2. Người vận hành lọc trace theo route, trạng thái lỗi và khoảng thời gian bị ảnh hưởng. Một số trace cho thấy span gọi inventory-service.reserve chiếm phần lớn thời lượng.
3. Từ span đó, người vận hành mở log có cùng trace ID và thấy thông điệp timeout khi gọi dịch vụ tồn kho.
4. Resource attributes cho thấy các trace lỗi tập trung ở phiên bản order-service mới.
5. Metrics của inventory service được đối chiếu để xác định dịch vụ đích có tăng độ trễ hoặc quá tải hay không.
6. Nhóm vận hành kiểm tra thay đổi triển khai và cấu hình timeout, sau đó theo dõi lại metric, trace và log để xác nhận kết quả.

Mỗi bước sử dụng backend phù hợp với loại câu hỏi. Metric phát hiện phạm vi và xu hướng; trace xác định đường đi và thời gian của thao tác; log bổ sung thông tin sự kiện. Resource và trace context giúp chuyển giữa các tín hiệu mà không mất ngữ cảnh.

## 9. Cấu hình Collector xuất telemetry đến backend

Ví dụ sau minh họa một Collector nhận OTLP và xuất ba loại tín hiệu đến một endpoint OTLP chung. Endpoint và thông tin TLS cần được thay bằng cấu hình thực tế của backend:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp:
    endpoint: observability-backend.example.internal:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

Đây là cấu hình minh họa cấu trúc receiver, processor, exporter và pipeline. Endpoint, chứng thư, xác thực, tên thành phần và các trường cấu hình phụ thuộc phiên bản Collector cũng như backend. Với backend yêu cầu token hoặc mTLS, cần bổ sung cấu hình xác thực và quản lý secret bằng cơ chế phù hợp của môi trường triển khai. Không đặt credential thật trực tiếp trong file cấu hình được commit vào repository.

Trong production, cần cấu hình thêm retry, sending queue, giới hạn tài nguyên, giám sát Collector và chính sách lọc dữ liệu. Nếu backend nhận riêng từng tín hiệu ở các endpoint khác nhau, có thể cấu hình exporter và pipeline tương ứng. Cần kiểm tra bằng dữ liệu mẫu rằng backend thực sự nhận được trace, metric và log, thay vì chỉ xác nhận Collector khởi động thành công.

## 10. Đánh giá và lựa chọn backend

Khi lựa chọn hoặc thiết kế backend, hãy đánh giá theo mẫu sử dụng thực tế thay vì chỉ so sánh danh sách tính năng.

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Tương thích OpenTelemetry | Có nhận OTLP trực tiếp hoặc thông qua exporter phù hợp không? Có hỗ trợ resource, attributes và các tín hiệu cần dùng không? |
| Ingest | Hệ thống chịu được lưu lượng trung bình, đỉnh và tăng trưởng dự kiến không? Có giới hạn kích thước hoặc tốc độ gửi không? |
| Truy vấn | Có đáp ứng các truy vấn thường dùng theo service, time range, trace ID, labels và nội dung log không? |
| Tương quan tín hiệu | Có liên kết trace, metric và log bằng trace ID, exemplar hoặc resource không? |
| Lưu trữ | Có retention, phân tầng, nén, sao chép và xóa dữ liệu theo yêu cầu không? |
| Bảo mật | Có TLS, xác thực, phân quyền, tenant isolation và audit phù hợp không? |
| Vận hành | Có thể giám sát ingest, queue, lỗi truy vấn, dung lượng và tình trạng node không? |
| Chi phí | Chi phí ingest, lưu trữ, truy vấn, chỉ mục và vận hành thay đổi ra sao theo tải? |
| Khả năng di chuyển | Có thể xuất dữ liệu hoặc chuyển backend mà không phụ thuộc quá sâu vào định dạng riêng không? |

Một thử nghiệm có ý nghĩa nên dùng telemetry gần với production: số dịch vụ và instance đại diện, trace có nhiều span, metric với cardinality thực tế, log có cấu trúc và truy vấn của người vận hành. Đo cả tốc độ ingest, độ trễ truy vấn, dung lượng lưu, mức tiêu thụ tài nguyên và khả năng phục hồi khi backend tạm thời không nhận dữ liệu.

## 11. Quan sát chính backend

Backend cũng là một hệ thống phân tán cần được giám sát. Nếu backend quá tải hoặc mất dữ liệu, các đội vận hành có thể mất khả năng quan sát đúng lúc cần nhất. Đây là lý do cần meta-observability: dùng telemetry để theo dõi chính pipeline và nền tảng observability.

Các chỉ số vận hành nên theo dõi gồm:

- Tốc độ ingest theo tín hiệu và theo tenant.
- Số lượng dữ liệu bị từ chối, loại bỏ hoặc lỗi khi ghi.
- Độ sâu queue, tuổi dữ liệu trong queue và số lần retry của Collector.
- Độ trễ từ lúc phát sinh đến lúc truy vấn được (ingest-to-query latency).
- Dung lượng lưu trữ, tốc độ tăng chỉ mục và thời gian còn lại trước khi đầy.
- Độ trễ truy vấn, tỷ lệ timeout và mức sử dụng CPU, bộ nhớ, mạng, I/O.
- Trạng thái sao chép, phân vùng mất khả năng phục vụ và kết quả backup/restore.

Các chỉ số này giúp phân biệt một ứng dụng không tạo telemetry với tình huống telemetry đã được tạo nhưng bị mất ở Collector, bị backend từ chối hoặc chưa thể truy vấn vì độ trễ ingest. Cần có một kênh giám sát độc lập hoặc cơ chế cảnh báo ngoài backend chính để phát hiện khi chính nền tảng quan sát gặp sự cố.

## 12. Những lỗi kiến trúc backend thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Coi Collector là nơi lưu trữ dài hạn | Dữ liệu có thể mất khi Collector khởi động lại hoặc queue đầy | Dùng backend có lưu trữ bền vững và cấu hình queue phù hợp cho Collector |
| Gửi mọi tín hiệu trực tiếp từ từng ứng dụng đến nhiều backend | Cấu hình phân tán, khó thay đổi và khó quản trị credential | Dùng Collector làm tầng tiếp nhận và định tuyến khi phù hợp |
| Lập chỉ mục tất cả attributes | Tăng chi phí, dung lượng và độ trễ ingest | Chọn trường truy vấn thường dùng; kiểm soát cardinality |
| Dùng metric cho mọi định danh riêng lẻ | Tạo quá nhiều chuỗi thời gian | Dùng metric cho xu hướng; dùng trace và log cho chi tiết từng yêu cầu |
| Không đặt retention theo từng tín hiệu | Chi phí tăng hoặc dữ liệu cần thiết bị xóa quá sớm | Xây dựng lifecycle theo nhu cầu điều tra và tuân thủ |
| Không theo dõi Collector và backend | Không biết telemetry bị trễ, loại bỏ hoặc mất | Bổ sung meta-observability cho toàn pipeline |
| Cấu hình tail sampling sau khi phân phối span tùy ý | Trace bị chia giữa nhiều sampler, quyết định sampling thiếu dữ liệu | Định tuyến span theo trace ID đến cùng sampler |
| Không lọc dữ liệu nhạy cảm trước khi lưu | Rủi ro lộ thông tin qua truy vấn hoặc export | Lọc gần nguồn, kiểm tra tại Collector và phân quyền backend |

## Kết luận

Backend là tầng tiếp nhận, lưu trữ và phân tích telemetry trong kiến trúc OpenTelemetry. Trace backend lưu hành trình span; metrics backend tối ưu cho chuỗi thời gian và phép tổng hợp; logs backend hỗ trợ tìm kiếm sự kiện và nội dung có cấu trúc. Các backend có thể hợp nhất trong một nền tảng hoặc được triển khai chuyên biệt, nhưng cần liên kết bằng resource, trace ID và exemplar để người vận hành chuyển giữa các tín hiệu. Kiến trúc tốt phải bảo đảm ingest ổn định, truy vấn hữu ích, retention hợp lý, bảo mật dữ liệu và khả năng giám sát chính pipeline.
