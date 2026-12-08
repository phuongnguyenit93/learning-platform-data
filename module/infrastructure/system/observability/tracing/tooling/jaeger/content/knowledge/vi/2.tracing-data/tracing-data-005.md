# Thuộc tính có kiểu dữ liệu và cách dùng để mô tả một thao tác

Trong Jaeger, một trace cho biết yêu cầu đã đi qua những dịch vụ nào, còn span mô tả từng thao tác cụ thể trong hành trình đó. Thuộc tính (attribute) bổ sung ngữ cảnh có cấu trúc cho span: thao tác dùng giao thức nào, gọi endpoint nào, xử lý bao nhiêu bản ghi, có cache hit hay không, hoặc kết quả trả về là gì. Khi thuộc tính có tên ổn định và kiểu dữ liệu nhất quán, người vận hành có thể đọc trace, lọc các trường hợp bất thường và so sánh hành vi giữa các dịch vụ.

Bài viết đặt thuộc tính trong bối cảnh Jaeger v2: ứng dụng phát trace theo OpenTelemetry Protocol (OTLP), Jaeger tiếp nhận dữ liệu qua pipeline dựa trên OpenTelemetry Collector, sau đó xử lý và chuyển trace tới backend lưu trữ để truy vấn trên Jaeger UI. Trọng tâm là cách chọn vị trí, tên và kiểu dữ liệu cho thuộc tính để mô tả một thao tác rõ ràng, có thể phân tích khi hệ thống chạy trên Kubernetes hoặc môi trường phân tán.

## 1. Thuộc tính nằm ở đâu trong dữ liệu truy vết?

Một trace thường gồm nhiều span có quan hệ cha-con hoặc liên kết. Mỗi span đại diện cho một thao tác có thời điểm bắt đầu, thời điểm kết thúc, tên, loại span, trạng thái và ngữ cảnh thực thi. Thuộc tính là các cặp khóa-giá trị gắn vào những thành phần của trace để bổ sung thông tin.

Trong mô hình dữ liệu OpenTelemetry, cần phân biệt các vị trí sau:

| Vị trí | Mục đích | Ví dụ |
|---|---|---|
| Resource attributes | Mô tả thực thể phát telemetry, thường là dịch vụ hoặc một instance; được dùng chung cho các span thuộc resource đó | `service.name=checkout`, `service.version=2.8.1`, `deployment.environment.name=production` |
| Instrumentation scope attributes | Mô tả thư viện hoặc phạm vi instrumentation tạo telemetry | Tên và phiên bản thư viện instrumentation |
| Span attributes | Mô tả thao tác trong toàn bộ khoảng thời gian của span | `http.request.method=POST`, `http.response.status_code=201`, `app.order.item_count=3` |
| Event attributes | Mô tả một sự kiện xảy ra tại một thời điểm bên trong span | `inventory.reserved` có thuộc tính `app.inventory.reserved_items=3` |
| Link attributes | Bổ sung thông tin cho quan hệ liên kết giữa span hiện tại và một span khác | Loại công việc hoặc nguồn phát sinh liên kết |

Chọn đúng vị trí giúp người đọc hiểu dữ liệu mà không phải suy luận. `service.name` thuộc về resource vì nó nhận diện dịch vụ tạo ra span. Phương thức HTTP hoặc số lượng mặt hàng thuộc về span vì chúng mô tả một request cụ thể. Một lần retry hoặc một lần giữ chỗ tồn kho xảy ra giữa thao tác phù hợp hơn với event. Link dùng để thể hiện quan hệ giữa các trace hoặc công việc độc lập, chẳng hạn một span xử lý batch liên kết tới nhiều tác vụ đầu vào.

Không nên dùng span attribute để thay thế các trường vốn đã có ý nghĩa riêng trong mô hình trace. Tên span nên diễn tả loại thao tác với độ biến thiên thấp, chẳng hạn `POST /orders` hoặc `SELECT orders`. Thời lượng được tính từ thời điểm bắt đầu và kết thúc; trạng thái thành công hay lỗi được thể hiện qua span status. Attribute bổ sung chi tiết để giải thích thao tác đó.

## 2. Các kiểu dữ liệu của thuộc tính

Thuộc tính không phải lúc nào cũng là chuỗi. OpenTelemetry định nghĩa kiểu dữ liệu để hệ thống nhận biết giá trị là văn bản, số nguyên, số thực hay logic. Khi instrumentation gửi dữ liệu bằng OTLP, kiểu được biểu diễn trong cấu trúc dữ liệu truyền tải thay vì phải suy đoán từ nội dung chuỗi.

| Kiểu | Dạng giá trị | Khi nên dùng | Ví dụ |
|---|---|---|---|
| String | Chuỗi ký tự | Tên phương thức, route, hệ quản trị cơ sở dữ liệu, môi trường, mã đơn vị | `http.request.method="POST"` |
| Boolean | Đúng hoặc sai | Cờ trạng thái có hai khả năng rõ ràng | `app.cache.hit=true` |
| Integer | Số nguyên | Mã trạng thái HTTP, số lần retry, số bản ghi, số lượng phần tử | `http.response.status_code=201` |
| Double | Số thực dấu phẩy động | Đại lượng đo có phần thập phân, ví dụ tỷ lệ hoặc thời gian do ứng dụng tự đo | `app.queue.wait_ratio=0.75` |
| Array | Danh sách các giá trị cùng kiểu | Danh sách nhãn hoặc cờ tính năng có số phần tử nhỏ và giới hạn | `app.feature.flags=["new-checkout","fraud-check"]` |

Ở tầng OTLP, kiểu `AnyValue` còn có biểu diễn cho byte, mảng và danh sách cặp khóa-giá trị. Tuy nhiên, API thuộc tính thông dụng của OpenTelemetry SDK hướng tới các giá trị vô hướng và mảng đồng nhất như chuỗi, boolean, số nguyên hoặc số thực. Vì vậy, khi viết instrumentation cho ứng dụng, hãy ưu tiên các kiểu đơn giản được SDK hỗ trợ nhất quán. Không nên dựa vào cấu trúc lồng nhau hoặc kiểu đặc biệt nếu chưa xác minh SDK, Collector và backend lưu trữ đều giữ và hiển thị chúng theo cách mong muốn.

Kiểu dữ liệu cần ổn định giữa các span và giữa các phiên bản dịch vụ. Ví dụ, nếu `http.response.status_code` là số nguyên ở một dịch vụ nhưng lại được gửi thành chuỗi `"201"` ở dịch vụ khác, truy vấn, chuyển đổi và phân tích dữ liệu có thể trở nên khó đoán. Hãy thống nhất kiểu ngay tại nơi instrumentation tạo thuộc tính.

Với số đo có đơn vị, tên khóa nên làm rõ ý nghĩa và đơn vị. Với tiền tệ, số nguyên theo đơn vị nhỏ nhất thường tránh được sai số dấu phẩy động: có thể ghi `app.payment.amount_minor=125000` cùng `app.payment.currency="VND"` thay vì dùng số thực cho số tiền. Nếu dùng số thực, hãy xác định rõ đơn vị và độ chính xác cần thiết.

## 3. Đặt tên và chọn giá trị theo Semantic Conventions

OpenTelemetry Semantic Conventions cung cấp tên thuộc tính chuẩn cho những miền phổ biến như HTTP, RPC, cơ sở dữ liệu, messaging, runtime và tài nguyên dịch vụ. Dùng tên chuẩn giúp Jaeger hiển thị trace nhất quán và giúp các công cụ phân tích hiểu cùng một ý nghĩa giữa nhiều ngôn ngữ hoặc framework.

Một số ví dụ thường gặp:

| Khóa thuộc tính | Kiểu thường dùng | Vị trí | Ý nghĩa |
|---|---|---|---|
| `service.name` | String | Resource | Tên dịch vụ phát span |
| `service.namespace` | String | Resource | Nhóm hoặc namespace logic của dịch vụ |
| `service.version` | String | Resource | Phiên bản đang chạy |
| `deployment.environment.name` | String | Resource | Môi trường triển khai |
| `http.request.method` | String | Span | Phương thức HTTP |
| `http.route` | String | Span | Mẫu route đã chuẩn hóa, ví dụ `/orders/{orderId}` |
| `http.response.status_code` | Integer | Span | Mã trạng thái HTTP |
| `db.system.name` | String | Span | Hệ quản trị cơ sở dữ liệu |
| `db.operation.name` | String | Span | Tên thao tác cơ sở dữ liệu |

Tên thuộc tính tùy chỉnh nên có namespace riêng của ứng dụng hoặc tổ chức, ví dụ `app.order.item_count`, `app.payment.authorized` hoặc `checkout.validation.result`. Cách đặt tên này giảm nguy cơ trùng với thuộc tính chuẩn và làm rõ nguồn gốc dữ liệu. Trước khi tự tạo một khóa mới, hãy kiểm tra Semantic Conventions để tránh định nghĩa lại một trường đã có chuẩn.

Giá trị cũng cần được chuẩn hóa. Với HTTP, nên dùng `http.route` chứa mẫu route như `/orders/{orderId}` thay vì đường dẫn thực tế có ID của từng người dùng. Nếu mỗi request tạo một giá trị route khác nhau, dữ liệu sẽ khó nhóm và có thể làm tăng cardinality. Với trạng thái HTTP, gửi số nguyên `201` thay vì chuỗi `"201"`. Với boolean, gửi `true` hoặc `false` thay vì các biến thể văn bản như `"yes"`, `"no"`, `"1"` và `"0"`.

Một khóa nên biểu diễn một khái niệm. Không mã hóa giá trị vào tên khóa, chẳng hạn tạo `http.status.201` và `http.status.500`; hãy dùng một khóa `http.response.status_code` với giá trị số tương ứng. Cách này giữ schema gọn và giúp nhóm dữ liệu theo cùng một trường.

## 4. Ví dụ: mô tả thao tác tạo đơn hàng

Giả sử dịch vụ `checkout` nhận request tạo đơn hàng. Resource mô tả danh tính dịch vụ và môi trường triển khai:

```yaml
resource:
  service.name: checkout
  service.namespace: commerce
  service.version: "2.8.1"
  deployment.environment.name: production
```

Đây là minh họa các giá trị resource được gắn vào telemetry, không phải một tệp cấu hình Jaeger. Mỗi span được tạo từ resource này có thể được quy về dịch vụ `checkout` và phiên bản đang chạy.

Span xử lý request có thể mang các thuộc tính sau:

| Khóa | Giá trị | Kiểu | Vì sao hữu ích |
|---|---:|---|---|
| `http.request.method` | `POST` | String | Nhận biết phương thức request |
| `http.route` | `/orders` | String | Nhóm request theo route ổn định |
| `http.response.status_code` | `201` | Integer | Phân biệt request tạo đơn thành công với lỗi |
| `app.order.item_count` | `3` | Integer | Biết kích thước đơn hàng |
| `app.payment.authorized` | `true` | Boolean | Biết bước xác thực thanh toán có thành công |
| `app.payment.amount_minor` | `125000` | Integer | Ghi số tiền theo đơn vị nhỏ nhất |
| `app.payment.currency` | `VND` | String | Xác định đơn vị tiền tệ |

Ví dụ dưới đây dùng Go OpenTelemetry API. Giả sử tracer provider đã được khởi tạo và export OTLP tới Jaeger v2; phần cấu hình provider được lược bỏ để tập trung vào cách tạo thuộc tính:

```go
ctx, span := tracer.Start(
    ctx,
    "POST /orders",
    trace.WithSpanKind(trace.SpanKindServer),
    trace.WithAttributes(
        attribute.String("http.request.method", "POST"),
        attribute.String("http.route", "/orders"),
        attribute.Int("app.order.item_count", 3),
        attribute.Bool("app.payment.authorized", true),
        attribute.Int64("app.payment.amount_minor", 125000),
        attribute.String("app.payment.currency", "VND"),
    ),
)
defer span.End()

// Sau khi xử lý request và đã biết kết quả:
statusCode := 201
span.SetAttributes(
    attribute.Int("http.response.status_code", statusCode),
)

// Event ghi nhận một mốc cụ thể bên trong thao tác.
span.AddEvent(
    "inventory.reserved",
    trace.WithAttributes(
        attribute.Int("app.inventory.reserved_items", 3),
    ),
)
```

Các hàm `attribute.String`, `attribute.Bool`, `attribute.Int` và `attribute.Int64` thể hiện kiểu ngay tại điểm instrumentation. `SetAttributes` phù hợp khi chỉ biết giá trị sau khi thao tác đã diễn ra, ví dụ mã trạng thái response. `AddEvent` ghi nhận một sự kiện có thời điểm riêng; thuộc tính của event mô tả sự kiện đó thay vì làm lẫn với dữ liệu tổng quát của span.

Trong ứng dụng thực tế, cần bảo đảm `span.End()` vẫn được gọi khi có lỗi, thường bằng `defer` như ví dụ. Nếu thao tác thất bại, hãy đặt span status phù hợp và ghi nhận thông tin lỗi theo quy ước OpenTelemetry đang dùng. Không nên chỉ thêm một thuộc tính tùy chỉnh `error=true` rồi bỏ qua span status, vì các công cụ xử lý trace có thể dựa vào status để phân loại lỗi.

## 5. Thuộc tính đi qua pipeline Jaeger v2 như thế nào?

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Một pipeline trace thường có receiver tiếp nhận OTLP, các processor xử lý dữ liệu và exporter chuyển trace tới backend lưu trữ. Jaeger UI và query service đọc dữ liệu từ backend đó. Các thành phần cụ thể được bật phụ thuộc bản phân phối và cấu hình Jaeger v2 đang triển khai.

```mermaid
flowchart LR
    A["Ứng dụng<br/>OpenTelemetry SDK"] -->|"OTLP gRPC / HTTP"| B["OTLP receiver"]
    B --> C["Processors<br/>batch, filter, transform,<br/>sampling nếu được cấu hình"]
    C --> D["Storage exporter"]
    D --> E["Trace storage"]
    E --> F["Jaeger Query / UI"]
```

Ở giai đoạn instrumentation, SDK tạo thuộc tính và đóng gói chúng trong OTLP. Receiver tiếp nhận các span cùng resource, scope, event và link tương ứng. Processor có thể bổ sung, sửa, xóa hoặc lọc thuộc tính; một số pipeline còn dùng thuộc tính để quyết định giữ hay loại trace. Exporter chuyển dữ liệu còn lại tới storage backend.

Điều này có ba hệ quả vận hành:

1. Nếu thuộc tính được tạo sai kiểu từ SDK, các bước sau phải xử lý một schema không nhất quán. Nên sửa tại nguồn thay vì buộc từng processor chuyển đổi dữ liệu.
2. Nếu processor đổi tên, xóa hoặc lọc thuộc tính, trường đó có thể không còn xuất hiện trong dữ liệu được lưu. Khi điều tra, cần kiểm tra thứ tự và cấu hình processor trong pipeline.
3. Nếu dùng tail sampling dựa trên thuộc tính, processor sampling chỉ có thể xét những thuộc tính đã có tại thời điểm nó chạy. Đặt bước bổ sung hoặc chuẩn hóa thuộc tính sau tail sampling sẽ không giúp chính sách sampling sử dụng giá trị đó.

Với tail sampling, các span của cùng một trace cần được định tuyến nhất quán tới cùng nơi thực hiện quyết định; Collector phải giữ dữ liệu trong thời gian chờ quyết định và có đủ tài nguyên cho lượng trace đồng thời. Nếu ứng dụng dùng head sampling tại SDK, trace đã bị loại ở nguồn sẽ không tới Jaeger để có thể được tail sampling giữ lại sau đó. Hãy chọn chính sách dựa trên yêu cầu quan sát, tải hệ thống và khả năng lưu trữ.

Trên Kubernetes, cần bảo đảm endpoint OTLP mà ứng dụng cấu hình trỏ tới đúng Service hoặc Collector, giao thức và cổng khớp với receiver đang bật. Resource attributes như `service.name`, namespace, phiên bản và môi trường giúp phân biệt workload, pod hoặc phiên bản khi nhiều bản sao của dịch vụ cùng gửi trace. Nếu triển khai nhiều Collector, cấu hình định tuyến và sampling phải phù hợp với cách các span của một trace được phân phối.

## 6. Đọc và truy vấn thuộc tính trong Jaeger

Khi mở một trace trên Jaeger UI, hãy bắt đầu từ danh sách span và chọn span đại diện cho thao tác cần phân tích. Kiểm tra tên span, thời lượng, trạng thái, resource và các thuộc tính của span. Sau đó mở các span con để xem thao tác downstream như gọi RPC, truy vấn cơ sở dữ liệu hoặc gửi message.

Ví dụ, khi điều tra request tạo đơn hàng chậm:

- Xác nhận resource có `service.name=checkout` và đúng `service.version`.
- Tìm span server có `http.route=/orders`, rồi xem thời lượng và `http.response.status_code`.
- Mở span gọi thanh toán hoặc cơ sở dữ liệu để xác định thời gian nằm ở bước nào.
- So sánh `app.order.item_count`, trạng thái cache và các event để xem request có đi qua nhánh xử lý đặc biệt hay không.

Jaeger UI có thể hiển thị thuộc tính dưới dạng tag hoặc trường dữ liệu gắn với span. Khả năng tìm kiếm, lập chỉ mục và biểu diễn giá trị phụ thuộc storage backend cùng cấu hình triển khai. Không nên giả định mọi thuộc tính đều được lập chỉ mục hoặc mọi backend đều có cách truy vấn giống nhau. Nếu một thuộc tính hiển thị trong chi tiết span nhưng không dùng được trong tìm kiếm, hãy kiểm tra khả năng truy vấn và cấu hình index của backend trước khi kết luận Collector đã làm mất dữ liệu.

Khi so sánh hoặc lọc dữ liệu, hãy dùng đúng kiểu và giá trị chuẩn. Nếu `http.response.status_code` được gửi thành integer, truy vấn cần tuân theo cách backend xử lý trường số; không tự đổi sang chuỗi chỉ vì giao diện hiển thị giá trị giống văn bản. Tên khóa cũng phải chính xác, bao gồm chữ hoa, chữ thường và dấu chấm.

## 7. Giới hạn cardinality, dữ liệu nhạy cảm và chi phí

Thuộc tính càng chi tiết không có nghĩa trace càng hữu ích. Một số khóa tạo ra rất nhiều giá trị khác nhau, làm tăng dung lượng lưu trữ, áp lực lập chỉ mục và độ khó khi truy vấn. Đây là vấn đề cardinality.

Các giá trị như request ID, user ID, email, session ID, địa chỉ IP hoặc URL chứa mã định danh có thể thay đổi ở gần như mọi request. Chỉ thêm chúng khi có nhu cầu điều tra rõ ràng, backend có khả năng đáp ứng và chính sách lưu trữ cho phép. Không đưa mật khẩu, access token, cookie, khóa API, thông tin thanh toán nhạy cảm hoặc nội dung request/response riêng tư vào trace. Việc hash một giá trị không tự động khiến nó trở nên vô hại; giá trị băm vẫn có thể liên kết các hoạt động hoặc cho phép suy đoán dữ liệu gốc.

Ưu tiên các thuộc tính có miền giá trị giới hạn và có ý nghĩa vận hành: phương thức HTTP, route template, loại thao tác, mã trạng thái, tên hệ quản trị cơ sở dữ liệu, phiên bản dịch vụ, kết quả cache hoặc số lượng bản ghi theo phạm vi hợp lý. Với dữ liệu định danh cần thiết cho một cuộc điều tra cụ thể, hãy cân nhắc cơ chế lấy mẫu, quyền truy cập, thời gian lưu giữ và khả năng truy vấn của backend.

Một số SDK có giới hạn số lượng hoặc kích thước thuộc tính trên span, event và link. Processor hoặc backend cũng có thể áp dụng giới hạn riêng. Khi thêm nhiều trường, hãy xem xét chi phí payload OTLP, bộ nhớ Collector, dung lượng storage và hiệu năng truy vấn. Chỉ ghi những dữ liệu giúp trả lời câu hỏi vận hành.

## 8. Chẩn đoán khi thuộc tính hoặc trace không xuất hiện

Khi không tìm thấy thuộc tính mong đợi, hãy lần theo đường đi của dữ liệu theo thứ tự:

1. **Kiểm tra instrumentation:** xác nhận code đã gắn thuộc tính vào đúng resource, span hay event; kiểm tra nhánh code có thực sự chạy và giá trị có được thiết lập trước khi span kết thúc không.
2. **Kiểm tra tên và kiểu:** so sánh chính xác khóa, kiểu dữ liệu và giá trị giữa các phiên bản dịch vụ. Đặc biệt chú ý trường số bị gửi thành chuỗi hoặc boolean bị gửi thành văn bản.
3. **Kiểm tra giới hạn SDK:** xác minh cấu hình giới hạn thuộc tính và kích thước telemetry; trường vượt giới hạn có thể bị loại bỏ.
4. **Kiểm tra OTLP receiver:** xác nhận ứng dụng dùng đúng endpoint, giao thức, cổng và cấu hình TLS hoặc xác thực nếu có. Xem log và metric của Collector để phát hiện lỗi tiếp nhận.
5. **Kiểm tra processor:** rà soát thứ tự processor, điều kiện filter, thao tác xóa hoặc đổi tên, transform và chính sách sampling. Thuộc tính có thể đã bị thay đổi hoặc span bị loại trước khi tới exporter.
6. **Kiểm tra exporter và storage:** xác nhận exporter hoạt động, backend sẵn sàng và dữ liệu được ghi thành công. Lỗi xuất dữ liệu có thể khiến trace không xuất hiện trong truy vấn.
7. **Kiểm tra cách truy vấn:** tìm trace bằng các trường cơ bản trước, sau đó kiểm tra thuộc tính trên span. Xem tài liệu storage backend để xác nhận trường đó có được lập chỉ mục và hỗ trợ kiểu truy vấn mong muốn không.

Nếu toàn bộ trace biến mất, hãy kiểm tra sampling, filter, lỗi receiver/exporter và khả năng định tuyến giữa các Collector. Nếu trace vẫn có nhưng một thuộc tính vắng mặt, ưu tiên kiểm tra vị trí gắn thuộc tính, giới hạn SDK và processor. Phân biệt hai tình huống này giúp khoanh vùng sự cố nhanh hơn.

## 9. Quy tắc thực hành

Trước khi đưa một thuộc tính mới vào instrumentation, hãy trả lời các câu hỏi sau:

- Thuộc tính mô tả resource, toàn bộ span, một event hay một link?
- Có Semantic Convention phù hợp chưa?
- Kiểu dữ liệu có phản ánh đúng ý nghĩa và ổn định giữa các dịch vụ không?
- Tên và giá trị có được chuẩn hóa để dễ nhóm, so sánh và truy vấn không?
- Giá trị có cardinality cao hoặc chứa dữ liệu nhạy cảm không?
- SDK, Collector pipeline và storage backend có giữ, xử lý và truy vấn trường này theo yêu cầu không?
- Thuộc tính có giúp trả lời một câu hỏi cụ thể khi phân tích trace không?

Khi các câu hỏi này được giải quyết ngay lúc thiết kế instrumentation, trace trên Jaeger v2 sẽ mô tả thao tác rõ ràng hơn, hỗ trợ đối chiếu giữa các dịch vụ và giúp phát hiện vị trí phát sinh độ trễ hoặc lỗi. Thuộc tính có kiểu dữ liệu nhất quán cũng giúp pipeline OTLP xử lý, sampling và lưu trữ telemetry đáng tin cậy hơn.
