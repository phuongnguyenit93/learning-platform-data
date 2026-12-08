# Giảm thuộc tính dư thừa, giá trị quá lớn và tên thao tác có độ đa dạng cao

Một trace hữu ích cần đủ ngữ cảnh để giải thích request đi qua những dịch vụ nào, span nào chậm và lỗi phát sinh ở đâu. Tuy nhiên, việc ghi mọi header, payload, định danh và nội dung truy vấn vào từng span làm tăng kích thước telemetry, tiêu thụ bộ nhớ, băng thông và dung lượng lưu trữ. Nếu tên thao tác còn chứa ID hoặc giá trị động, Jaeger có thể phải xử lý một tập hợp tên thao tác rất lớn, khiến việc tìm kiếm và phân tích khó khăn hơn.

Với Jaeger v2, cần kiểm soát dữ liệu ngay tại nơi tạo span, sau đó áp dụng processor trong OpenTelemetry Collector như lớp bảo vệ bổ sung trước khi ghi trace. Bài viết giải thích cách nhận diện thuộc tính dư thừa, giới hạn giá trị lớn, chuẩn hóa tên thao tác và đo hiệu quả sau khi thay đổi.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Phân biệt số lượng thuộc tính, kích thước giá trị và cardinality.
- Nhận diện các thuộc tính trùng lặp, nhạy cảm hoặc ít giá trị chẩn đoán.
- Chuẩn hóa span name theo route hoặc phương thức RPC ổn định.
- Giới hạn số lượng và độ dài thuộc tính từ SDK và Collector.
- Dùng attributes processor và transform processor để làm sạch trace trước khi lưu.
- Đo tác động của việc giảm dữ liệu đến băng thông, bộ nhớ, storage và khả năng truy vấn.

## 1. Ba vấn đề cần kiểm soát

Ba khái niệm thường bị gộp chung nhưng có nguyên nhân và cách xử lý khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ | Tác động |
|---|---|---|---|
| Số lượng thuộc tính | Số key-value được gắn vào một span | Một span có 120 thuộc tính, trong đó nhiều key lặp lại từ instrumentation tùy chỉnh | Tăng kích thước span và chi phí xử lý |
| Kích thước giá trị | Số byte hoặc độ dài của từng giá trị thuộc tính | Một thuộc tính chứa toàn bộ request body hoặc câu SQL dài | Tăng payload, bộ nhớ, băng thông và dung lượng lưu trữ |
| Cardinality | Số lượng giá trị khác nhau của một trường trong một tập dữ liệu | operation name chứa UUID hoặc URL có ID người dùng | Tăng số giá trị cần lưu/index hoặc số thao tác cần quản lý, tùy backend |

Ví dụ, một thuộc tính request.id có thể chỉ chiếm vài chục byte trong mỗi span nhưng có giá trị khác nhau ở hầu hết request. Đây là cardinality cao. Ngược lại, một thuộc tính request.body có thể luôn dùng cùng một key nhưng chứa nhiều kilobyte dữ liệu. Đây là vấn đề kích thước. Một span có nhiều bản sao của service.name, deployment.environment.name và các thuộc tính HTTP đã được instrumentation tự động thêm vào là vấn đề dư thừa.

Cần đánh giá cả ba chiều. Chỉ giảm số thuộc tính chưa chắc giảm cardinality; chỉ giới hạn độ dài không loại bỏ các giá trị động; chỉ đổi tên thao tác cũng không xử lý payload quá lớn.

## 2. Vì sao dữ liệu dư thừa làm giảm hiệu năng?

Mỗi span được serialize, gửi qua mạng, giải mã, xử lý qua pipeline, ghi vào storage và đọc lại khi truy vấn. Kích thước span trung bình càng lớn thì cùng một tốc độ request sẽ tạo ra nhiều byte telemetry hơn.

Ví dụ minh họa: nếu hệ thống nhận 10.000 span mỗi giây và kích thước trung bình là 2 KB, riêng payload span đã xấp xỉ 20 MB/s trước overhead giao thức, batch, retry và bản sao lưu. Nếu kích thước trung bình tăng lên 20 KB, lượng dữ liệu có thể tăng lên khoảng 200 MB/s. Đây là phép tính ước lượng để thấy ảnh hưởng của kích thước, không phải dự báo dung lượng thực tế của một backend cụ thể.

Dữ liệu lớn và nhiều giá trị duy nhất có thể gây ra các tác động sau:

- Ứng dụng tốn CPU và bộ nhớ để tạo, giữ, serialize và export span.
- OTLP cần nhiều băng thông hơn; queue và batch trong Collector giữ nhiều dữ liệu hơn.
- Collector dễ chạm giới hạn bộ nhớ, queue đầy hoặc phải loại bỏ telemetry khi storage chậm.
- Storage cần thêm dung lượng cho dữ liệu và cấu trúc index. Với backend lập index cho một số trường, nhiều giá trị duy nhất có thể làm tăng số term và chi phí truy vấn.
- Danh sách service/operation trong Jaeger trở nên khó sử dụng nếu tên thao tác bị chia nhỏ thành hàng nghìn biến thể.
- Người vận hành khó so sánh độ trễ theo một nhóm thao tác ổn định.

Tác động đến index phụ thuộc backend và cấu hình storage. Không phải mọi span attribute đều được lập index giống nhau ở mọi backend. Tuy vậy, payload lớn vẫn làm tăng chi phí truyền và lưu dữ liệu; trường có cardinality cao vẫn gây khó khăn cho phân tích, lọc và quản lý danh mục thao tác.

## 3. Xây dựng chính sách thuộc tính

Một thuộc tính chỉ nên được giữ nếu nó giúp trả lời câu hỏi vận hành, bảo mật hoặc nghiệp vụ cụ thể. Trước khi thêm thuộc tính mới, hãy xác định ai sẽ dùng nó, dùng để lọc hay chỉ để đọc, phạm vi giá trị có giới hạn hay không và có dữ liệu nhạy cảm hay không.

### 3.1. Giữ thuộc tính ổn định và có ý nghĩa

Các thuộc tính sau thường có ích khi được tạo đúng theo semantic conventions:

| Nhóm | Ví dụ | Lý do giữ |
|---|---|---|
| Danh tính dịch vụ | service.name, service.namespace, service.version | Phân biệt workload và phiên bản triển khai |
| Môi trường | deployment.environment.name | So sánh trace giữa dev, staging và production |
| HTTP | http.request.method, http.route, http.response.status_code | Phân tích request theo phương thức, route và kết quả |
| RPC | rpc.system, rpc.service, rpc.method, rpc.grpc.status_code | Nhận diện phương thức RPC và lỗi |
| Database | db.system.name, db.operation.name | Xác định loại hệ quản trị và thao tác |
| Messaging | messaging.system, messaging.operation.type, messaging.destination.name | Phân tích luồng gửi/nhận message |

Tên thuộc tính phải tuân theo semantic conventions của phiên bản instrumentation đang dùng. Không tự tạo key khác nghĩa cho cùng một khái niệm nếu đã có thuộc tính chuẩn tương ứng.

### 3.2. Loại bỏ bản sao và thuộc tính ít giá trị

Các trường như service.name, service.version, host.name hoặc thuộc tính Kubernetes thường đã được ghi ở resource level. Không cần sao chép chúng vào mọi span bằng custom instrumentation nếu không có yêu cầu cụ thể. Jaeger và Collector có thể sử dụng resource attributes để mô tả nguồn phát trace.

Kiểm tra các tình huống sau:

- Cùng một giá trị xuất hiện ở resource và span attribute mà không có lý do.
- Hai key khác tên nhưng mang cùng thông tin, ví dụ http.method và http.request.method.
- Thuộc tính debug tạm thời vẫn được gửi trong production.
- Giá trị mặc định hoặc rỗng được ghi lặp lại nhưng không hỗ trợ điều tra.
- Header hoặc metadata chứa dữ liệu đã có ở một trường chuẩn khác.

Không xóa máy móc mọi thuộc tính có vẻ trùng. Một số thông tin ở resource mô tả dịch vụ, trong khi thông tin ở span mô tả request hoặc thao tác cụ thể. Hãy so sánh ngữ nghĩa trước khi loại bỏ.

### 3.3. Loại bỏ hoặc bảo vệ dữ liệu nhạy cảm

Không đưa password, token, cookie, authorization header, private key hoặc dữ liệu cá nhân không cần thiết vào span. Một trace có thể được lưu lâu hơn log ứng dụng và có thể được nhiều nhóm truy cập qua Query API.

Nếu cần liên kết một request với hệ thống khác, ưu tiên mã tham chiếu không nhạy cảm và có quyền truy cập kiểm soát. Hash một định danh vẫn có thể cho phép liên kết các hoạt động hoặc dò ngược nếu miền giá trị nhỏ; không coi hash là biện pháp ẩn danh tuyệt đối.

## 4. Giảm giá trị quá lớn

Những giá trị thường làm span phình to gồm:

- Request/response body hoặc nội dung message.
- Toàn bộ URL có query string dài.
- HTTP headers, cookie hoặc metadata RPC.
- Câu SQL hoàn chỉnh có literal, danh sách tham số lớn hoặc dữ liệu nhúng.
- Exception message và stack trace quá dài.
- GraphQL query, tài liệu JSON hoặc nội dung file.
- Danh sách ID, batch item hoặc thuộc tính chứa mảng lớn.

Thay vì lưu nguyên payload, hãy lưu phần tóm tắt đủ để chẩn đoán:

| Dữ liệu ban đầu | Thông tin thay thế phù hợp |
|---|---|
| Request body nhiều KB | Content type, kích thước, loại thao tác và mã kết quả |
| URL có query chứa token hoặc bộ lọc dài | URL route hoặc route template; loại bỏ query không cần thiết |
| SQL có literal và tham số | Loại thao tác, tên bảng nếu chính sách cho phép, mã truy vấn hoặc summary đã chuẩn hóa |
| Exception message chứa payload | Exception type, mã lỗi và thông báo đã làm sạch |
| Message body lớn | Message type, kích thước, destination và correlation ID không nhạy cảm |
| Danh sách hàng nghìn phần tử | Tổng số phần tử, một số thống kê và mã tham chiếu đến hệ thống lưu payload |

Nếu cần giữ nội dung chi tiết để điều tra, hãy cân nhắc lưu ở hệ thống log hoặc kho dữ liệu có kiểm soát truy cập và retention phù hợp. Trace chỉ nên giữ ID liên kết hoặc dấu vết cần thiết, không sao chép toàn bộ payload vào mọi span.

### 4.1. Giới hạn độ dài và số lượng ở SDK

Giới hạn càng sớm càng tốt vì dữ liệu bị loại bỏ tại SDK sẽ không phải serialize hoặc gửi qua mạng. Các OpenTelemetry SDK thường cung cấp giới hạn số thuộc tính, độ dài giá trị, số event và số link. Có thể cấu hình qua API của SDK hoặc các biến môi trường chuẩn mà SDK đó hỗ trợ, chẳng hạn:

    OTEL_ATTRIBUTE_COUNT_LIMIT=64
    OTEL_ATTRIBUTE_VALUE_LENGTH_LIMIT=1024
    OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=64
    OTEL_SPAN_EVENT_COUNT_LIMIT=32
    OTEL_SPAN_LINK_COUNT_LIMIT=32

Các con số trên chỉ là ví dụ khởi đầu, không phải giá trị tối ưu cho mọi ứng dụng. Kiểm tra phiên bản SDK và ngôn ngữ để xác nhận biến nào được hỗ trợ và thứ tự ưu tiên giữa giới hạn chung với giới hạn riêng của span. Một số SDK có thể bỏ thuộc tính khi vượt giới hạn; hãy kiểm tra hành vi cụ thể thay vì giả định tất cả giá trị đều bị cắt ngắn.

Giới hạn số lượng không thay thế chính sách chọn thuộc tính. Nếu SDK giữ 64 trường đầu tiên nhưng những trường đó đều là payload lớn hoặc chứa dữ liệu nhạy cảm, span vẫn không đạt yêu cầu.

### 4.2. Cắt ngắn hoặc loại bỏ tại Collector

OpenTelemetry Collector có thể làm sạch trace ở gateway trước khi export sang Jaeger storage. Ví dụ sau xóa query string và một số header nhạy cảm, sau đó cắt ngắn giá trị thuộc tính string quá dài:

    processors:
      attributes/minimize:
        actions:
          - key: url.query
            action: delete
          - key: http.request.header.authorization
            action: delete
          - key: http.request.header.cookie
            action: delete
      transform/bound-values:
        error_mode: ignore
        trace_statements:
          - context: span
            statements:
              - truncate_all(attributes, 1024)
      batch: {}

    service:
      pipelines:
        traces:
          receivers: [otlp]
          processors: [attributes/minimize, transform/bound-values, batch]
          exporters: [jaeger_storage_exporter]

Đây là đoạn cấu hình processor để minh họa, cần ghép vào cấu hình Jaeger v2 hiện có. Image Jaeger v2 phải chứa attributes và transform processor tương ứng; kiểm tra danh sách component của đúng phiên bản image trước khi khai báo. Nếu component không có trong binary, Collector sẽ báo lỗi khởi tạo cấu hình.

Thứ tự pipeline có ý nghĩa: xóa trường không cần thiết trước, giới hạn giá trị còn lại, sau đó batch và export. Không dùng truncate để thay thế việc xóa token hoặc thông tin bí mật; giá trị bị cắt vẫn có thể chứa phần đầu nhạy cảm. Với trường cần xóa hoàn toàn, dùng action delete.

Processor chỉ xử lý dữ liệu sau khi Collector đã nhận payload. Nếu dữ liệu lớn gây áp lực ngay ở ứng dụng hoặc trên đường truyền, cần giảm tại SDK hoặc instrumentation trước khi export.

## 5. Chuẩn hóa tên thao tác và tránh cardinality cao

Trong Jaeger, operation name giúp người vận hành nhóm và tìm span theo hoạt động của một service. Tên thao tác nên mô tả loại hành động và có tập giá trị hữu hạn, ổn định theo thời gian.

Tên có cardinality cao thường được tạo khi đưa dữ liệu động vào span name:

| Tên không nên dùng | Vấn đề | Tên ổn định hơn |
|---|---|---|
| GET /users/58291 | ID thay đổi theo request | GET /users/{userId} |
| GET /orders/7f2a... | UUID tạo tên riêng cho từng order | GET /orders/{orderId} |
| SELECT * FROM orders WHERE id=58291 | Literal làm tên thay đổi theo dữ liệu | SELECT orders by id |
| process-message-<messageId> | Mỗi message tạo một operation mới | process-message |
| /search?q=keyword | Query string tạo nhiều biến thể | GET /search |
| handle-customer-alice@example.com | Tên chứa định danh cá nhân | handle-customer |

Với HTTP server span, ưu tiên tên dựa trên phương thức và route template, ví dụ GET /users/{userId}. Instrumentation của framework thường biết route template sau khi router khớp request. Hãy dùng thông tin route này thay vì tự ghép tên từ URL path thô.

Với RPC, dùng tên service và method ổn định, ví dụ inventory.v1.InventoryService/GetItem. Với consumer, dùng tên thao tác theo loại message hoặc handler, ví dụ process-order-event, không nối message ID hay customer ID vào span name.

Không gộp tất cả span thành một tên chung. Tên thao tác vẫn cần phân biệt các hành động có ý nghĩa khác nhau như GET /orders/{orderId}, POST /orders và DELETE /orders/{orderId}. Mục tiêu là bỏ phần động, không làm mất ngữ nghĩa.

### 5.1. Chuẩn hóa tại instrumentation

Đây là nơi tốt nhất để đặt span name vì ứng dụng hiểu route, RPC method và loại công việc. Ví dụ giả định một HTTP framework cung cấp route template:

    span = current_span()
    span.update_name("GET /users/{userId}")
    span.set_attribute("http.request.method", "GET")
    span.set_attribute("http.route", "/users/{userId}")

API cụ thể khác nhau giữa ngôn ngữ và framework. Trong thực tế, hãy bật instrumentation tự động phù hợp và xác nhận span name được tạo từ route template. Nếu framework đã đặt tên đúng, không cần tạo thêm custom span chỉ để đổi tên.

Đối với client span, tránh dùng URL đầy đủ có query string làm tên thao tác. Có thể dùng phương thức HTTP cùng route template nếu client biết route ổn định; nếu không, giữ tên theo phương thức và loại client operation, đồng thời để các thuộc tính chuẩn mô tả đích đến ở mức cần thiết.

### 5.2. Không đưa ID vào thuộc tính thay thế

Chuẩn hóa operation name nhưng vẫn ghi ID vào nhiều span attributes có thể giữ nguyên chi phí cardinality và nguy cơ lộ dữ liệu. Hãy hỏi liệu người vận hành có thực sự cần lọc theo ID trên Jaeger hay chỉ cần tìm một trace cụ thể.

Nếu cần liên kết với request hoặc entity, dùng trace ID, span ID hoặc correlation ID ở hệ thống phù hợp. ID duy nhất thường đã có cơ chế liên kết riêng; không cần lặp lại trên mọi span. Nếu vẫn phải lưu một mã tham chiếu, kiểm soát quyền truy cập, retention và khả năng truy vấn của backend.

## 6. Kết hợp chính sách ở SDK và Jaeger v2 Collector

Một chính sách tốt có nhiều lớp:

1. **Instrumentation:** đặt tên thao tác ổn định, không thêm payload hoặc định danh nhạy cảm, dùng semantic conventions.
2. **SDK:** giới hạn số thuộc tính, độ dài giá trị, event và link; giảm dữ liệu trước serialize.
3. **Collector gateway:** xóa key không được phép, cắt giá trị quá dài và áp dụng quy tắc chuẩn hóa bổ sung.
4. **Jaeger storage:** cấu hình retention và indexing theo backend; tránh lưu trường không cần cho điều tra.
5. **Query và quan sát:** theo dõi kích thước span, số operation, tốc độ ingest và lỗi export sau mỗi thay đổi.

Không phải mọi chính sách đều nên thực hiện ở Collector. Collector không thể biết đầy đủ ngữ nghĩa của route hoặc payload như ứng dụng. Tên thao tác nên được chuẩn hóa ở nguồn; Collector là lớp bảo vệ cho những trường dữ liệu có quy tắc chung.

Khi triển khai Jaeger v2 bằng OpenTelemetry Operator, processor nằm trong cấu hình OpenTelemetry Collector của Jaeger. Hãy sửa custom resource OpenTelemetryCollector làm nguồn cấu hình, sau đó để Operator reconcile workload. Tránh chỉnh trực tiếp Deployment do Operator tạo vì lần reconcile sau có thể ghi đè.

## 7. Đo hiệu quả trước và sau khi tối ưu

Đừng chỉ đánh giá bằng cảm giác giao diện Jaeger tải nhanh hơn. Thu thập số liệu trước thay đổi, áp dụng một nhóm chính sách nhỏ, rồi so sánh trong cùng điều kiện lưu lượng và thời gian.

| Chỉ số | Điều cần quan sát | Ý nghĩa |
|---|---|---|
| Kích thước span trung bình và percentile cao | Byte/span ở phía exporter hoặc telemetry pipeline | Đo hiệu quả giảm payload |
| Số span trên giây | Ingest rate | Xác nhận tải đầu vào tương đương khi so sánh |
| Băng thông OTLP | Byte gửi/nhận theo thời gian | Đánh giá chi phí truyền |
| Bộ nhớ và CPU Collector | Mức dùng và xu hướng theo tải | Nhận biết giảm áp lực xử lý |
| Queue và số span bị drop | Queue utilization, send failures, dropped spans | Đảm bảo tối ưu không làm mất dữ liệu |
| Storage write throughput | Tốc độ ghi, độ trễ và lỗi backend | Đánh giá tác động tới storage |
| Số operation trên mỗi service | Danh sách operation và tốc độ tăng số tên mới | Nhận diện tên thao tác động |
| Độ trễ truy vấn | Thời gian tìm trace và lấy danh sách operation | Đánh giá trải nghiệm điều tra |

Kích thước span có thể không được xuất thành một metric mặc định trong mọi bản Collector hoặc Jaeger. Nếu cần, đo ở SDK/exporter hoặc dùng telemetry nội bộ của pipeline. Không tự tạo metric có label là request ID, user ID hoặc operation name động vì như vậy có thể chuyển vấn đề cardinality sang chính hệ thống metrics.

Một phép đo đơn giản để đánh giá hiệu quả giảm payload:

    reduction_percent = (before_bytes - after_bytes) / before_bytes * 100

Ví dụ, nếu payload trung bình giảm từ 8 KB xuống 3 KB thì mức giảm là 62,5%. Cần giữ cùng cách đo, cùng loại traffic và cùng số lượng span để phép so sánh có ý nghĩa.

## 8. Quy trình tối ưu trong môi trường thực tế

Thực hiện theo từng bước để biết chính sách nào tạo ra thay đổi:

1. Chọn một service có lưu lượng lớn hoặc đang tạo nhiều operation name.
2. Thu thập một mẫu trace đại diện, thống kê số thuộc tính, các giá trị dài và tên thao tác.
3. Phân loại trường thành bắt buộc, hữu ích, dư thừa, nhạy cảm và không được phép.
4. Chuẩn hóa span name từ route template hoặc RPC method.
5. Loại bỏ custom attributes trùng với resource hoặc semantic conventions.
6. Giới hạn độ dài và số lượng thuộc tính tại SDK.
7. Bổ sung processor ở Collector để xử lý các trường còn sót.
8. Triển khai thử nghiệm với một service hoặc một nhóm workload.
9. Kiểm tra trace vẫn đủ thông tin để phân tích latency, lỗi, quan hệ dịch vụ và dependency.
10. So sánh payload, CPU, memory, queue, storage và query latency trước/sau.
11. Mở rộng chính sách sang các service khác và đưa quy tắc vào hướng dẫn instrumentation.

Khi thay đổi, giữ lại một số trường chẩn đoán quan trọng như status code, error type, route, service version và database operation. Nếu loại bỏ quá nhiều, trace sẽ nhỏ hơn nhưng không còn giúp tìm nguyên nhân sự cố.

## 9. Chẩn đoán vấn đề thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Collector dùng nhiều bộ nhớ dù số span không tăng | Giá trị thuộc tính hoặc event lớn, queue giữ nhiều payload | Kiểm tra kích thước span, event count, queue và batch |
| OTLP băng thông tăng đột ngột | Instrumentation thêm request body, headers hoặc custom payload | So sánh các key mới, kích thước value và thay đổi phiên bản SDK |
| Jaeger hiển thị quá nhiều operation | Span name chứa ID, URL path động hoặc query string | Lấy mẫu operation name và kiểm tra route template |
| Tìm theo operation không ổn định | Cùng thao tác được đặt tên theo nhiều định dạng | Chuẩn hóa tên ở instrumentation và kiểm tra các framework |
| Processor không loại bỏ thuộc tính | Sai key, sai context hoặc component không có trong image | Kiểm tra cấu hình, component availability và log Collector |
| Trace mất một số thuộc tính sau khi tối ưu | Giới hạn SDK/Collector quá thấp hoặc processor xóa nhầm key | So sánh trace trước/sau và rà soát allowlist |
| Trace vẫn chứa token sau khi truncate | Processor chỉ cắt ngắn thay vì xóa trường nhạy cảm | Dùng action delete tại nguồn hoặc Collector, xoay vòng credential nếu đã lộ |
| Storage vẫn tăng nhanh dù payload giảm | Ingest rate hoặc retention tăng, nhiều replica ghi dữ liệu, index backend tốn kém | So sánh số span, retention, storage write và index theo cùng thời gian |
| Danh sách operation vẫn có tên cũ | Storage còn dữ liệu từ trước thay đổi | Xác nhận trace mới đã dùng tên chuẩn; dữ liệu cũ biến mất theo retention |

Khi processor không hoạt động, kiểm tra log cấu hình và pipeline trước khi điều chỉnh storage. Một custom resource có thể được Operator chấp nhận nhưng tiến trình Jaeger vẫn lỗi nếu image thiếu processor hoặc cấu hình OTTL không đúng phiên bản.

## 10. Checklist kiểm soát kích thước và cardinality

- [ ] Span name được tạo từ route template, RPC method hoặc tên thao tác ổn định.
- [ ] Không có ID, UUID, email, query string hoặc dữ liệu người dùng trong operation name.
- [ ] Resource attributes không bị sao chép không cần thiết vào mọi span.
- [ ] Thuộc tính tuân theo OpenTelemetry semantic conventions.
- [ ] Không ghi request/response body, token, cookie hoặc SQL literal không cần thiết.
- [ ] Có giới hạn số lượng thuộc tính, độ dài giá trị, event và link ở SDK.
- [ ] Collector xóa các key dư thừa và cắt giá trị quá dài theo chính sách.
- [ ] Các processor được khai báo có trong Jaeger v2 image đã chọn.
- [ ] Chính sách giữ đủ status, error type, route và thông tin cần cho điều tra.
- [ ] Đã so sánh payload, CPU, memory, queue, storage và query latency.
- [ ] Không tạo metric mới với label có cardinality cao để thay thế span attribute.
- [ ] Có quy trình rà soát instrumentation khi thêm service hoặc phiên bản SDK mới.

## Tài liệu tham khảo

- [OpenTelemetry - General SDK Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/general/) — giới hạn số lượng và độ dài thuộc tính ở SDK.
- [OpenTelemetry - Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/) — tên và ý nghĩa chuẩn của resource, span và thuộc tính.
- [OpenTelemetry - Collector Transform Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor) — xử lý thuộc tính bằng OTTL và truncate_all.
- [OpenTelemetry - Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor) — insert, update, hash và delete span attributes.
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình Jaeger v2 theo mô hình OpenTelemetry Collector.
- [Jaeger - Storage](https://www.jaegertracing.io/docs/2.23/deployment/storage/) — backend lưu trữ trace và các yếu tố cần cân nhắc khi vận hành.
