# Tương quan sự kiện bằng định danh yêu cầu và ngữ cảnh truy vết

## 1. Vì sao cần tương quan sự kiện?

Một yêu cầu của người dùng thường đi qua nhiều thành phần: cổng API, dịch vụ xác thực, dịch vụ đơn hàng, cơ sở dữ liệu, hàng đợi thông điệp và dịch vụ thanh toán. Mỗi thành phần tạo log và số liệu riêng. Khi yêu cầu chậm hoặc thất bại, người vận hành cần xác định các sự kiện nào thuộc cùng một lần xử lý và thành phần nào tạo ra độ trễ hoặc lỗi.

Nếu chỉ tìm log theo thời gian, kết quả có thể lẫn với hoạt động của nhiều người dùng khác. Nếu chỉ nhìn log của một dịch vụ, ta có thể thấy lỗi ở điểm cuối nhưng không biết yêu cầu đã đi qua những dịch vụ nào trước đó. **Tương quan sự kiện (event correlation)** là việc liên kết log, span, sự kiện và các tín hiệu quan sát khác để tái dựng một hoạt động xuyên qua nhiều thành phần.

Hai công cụ quan trọng là:

- **Định danh yêu cầu (request ID / correlation ID):** mã giúp nhận diện một yêu cầu hoặc một luồng công việc ở cấp ứng dụng.
- **Ngữ cảnh truy vết (trace context):** thông tin được truyền giữa các thành phần để các hệ thống quan sát có thể ghép những span thuộc cùng một trace và xác định quan hệ cha-con hoặc liên kết giữa chúng.

Trong hệ thống nhỏ, một request ID có thể đủ để tìm log của một yêu cầu. Trong hệ thống phân tán, trace ID và span ID cung cấp cấu trúc chi tiết hơn: trace ID nhóm các thao tác thuộc cùng một hành trình; span ID định danh một thao tác cụ thể trong hành trình đó.

## 2. Log, metric và trace bổ sung cho nhau

Ba tín hiệu quan sát phổ biến trả lời những câu hỏi khác nhau:

| Tín hiệu | Mô tả | Câu hỏi thường trả lời |
|---|---|---|
| Log | Bản ghi sự kiện tại một thời điểm, thường kèm mức độ và trường ngữ cảnh | Điều gì đã xảy ra trong thành phần này? |
| Metric | Giá trị số được tổng hợp theo thời gian hoặc nhóm nhãn | Hệ thống đang hoạt động ở mức nào? Có xu hướng bất thường không? |
| Trace | Tập hợp các span mô tả đường đi và thời lượng của một thao tác | Yêu cầu đã đi qua đâu và chậm ở bước nào? |

Ví dụ, metric cho biết tỷ lệ lỗi của API tăng từ 0,2% lên 5%. Trace cho thấy nhiều yêu cầu chậm ở dịch vụ kho. Log của dịch vụ kho ghi lỗi timeout khi gọi cơ sở dữ liệu. Khi log có trace ID và span ID, người vận hành có thể mở đúng trace rồi đối chiếu sự kiện chi tiết.

Tương quan không làm các tín hiệu trở thành một loại dữ liệu. Metric vẫn phù hợp để theo dõi xu hướng và cảnh báo; log lưu sự kiện chi tiết; trace thể hiện cấu trúc quan hệ và thời gian giữa các thao tác.

## 3. Request ID, correlation ID, trace ID và span ID

Các tên gọi này đôi khi được dùng thay thế nhau trong codebase, nhưng nên định nghĩa vai trò rõ ràng để tránh nhầm lẫn.

### 3.1. Request ID

**Request ID** là định danh cho một yêu cầu ở cấp giao diện hoặc ứng dụng. Ví dụ, cổng API tạo một mã cho mỗi HTTP request và đưa mã đó vào log của gateway, dịch vụ đơn hàng và phản hồi lỗi.

Một request ID hữu ích khi:

- Bộ phận hỗ trợ cần tìm log từ mã hiển thị cho người dùng hoặc mã ghi trong response.
- Một yêu cầu được xử lý qua nhiều thành phần và cần cùng một mã tham chiếu.
- Muốn liên kết sự kiện tiếp nhận, xác thực, xử lý nghiệp vụ và trả kết quả.

Request ID không tự mô tả quan hệ cha-con, thời lượng từng bước hoặc nhánh song song. Nó chỉ là một khóa tương quan do ứng dụng và các thành phần thống nhất cách sử dụng.

### 3.2. Correlation ID

**Correlation ID** là định danh dùng để liên kết nhiều sự kiện thuộc cùng một nghiệp vụ hoặc luồng công việc. Trong một số hệ thống, correlation ID chính là request ID; trong hệ thống khác, nó có thể sống lâu hơn một HTTP request, chẳng hạn mã xử lý một đơn hàng xuyên qua nhiều tác vụ nền.

Cần xác định phạm vi vòng đời của correlation ID. Nếu một đơn hàng tạo ra nhiều yêu cầu độc lập trong nhiều phút hoặc nhiều ngày, mã đơn hàng có thể là business correlation key; mỗi lần gọi API vẫn có request ID riêng và trace ID riêng. Không nên dùng một định danh duy nhất cho mọi cấp độ.

### 3.3. Trace ID

**Trace ID** định danh một trace, tức tập hợp các span mô tả một hành trình xử lý được theo dõi. Các span trong cùng trace dùng chung trace ID. Ví dụ, một HTTP request đi từ gateway tới order service, inventory service và payment service có thể được biểu diễn bằng một trace gồm nhiều span.

Trace ID thường được tạo ngẫu nhiên với độ dài đủ lớn để giảm khả năng trùng. Trong chuẩn W3C Trace Context, trace ID có 16 byte, thường biểu diễn thành 32 ký tự hex.

Một trace không nhất thiết chỉ có một span hoặc một dịch vụ. Nó có thể có nhiều nhánh chạy song song, các lần gọi lại và các span liên quan tới công việc bất đồng bộ.

### 3.4. Span ID

**Span ID** định danh một thao tác cụ thể trong trace. Một span thường có:

- Tên thao tác, ví dụ `HTTP GET /orders/{id}` hoặc `SELECT inventory`.
- Thời điểm bắt đầu và thời lượng.
- Trace ID và Span ID của chính nó.
- Parent span ID nếu span có quan hệ cha-con.
- Thuộc tính (attributes), sự kiện (events) và trạng thái lỗi (status).

Các span trong cùng trace có trace ID giống nhau nhưng span ID khác nhau. Span con tham chiếu span cha để biểu diễn quan hệ gọi hoặc công việc được tạo ra từ thao tác trước.

### 3.5. Bảng phân biệt

| Định danh | Phạm vi thường gặp | Mục đích |
|---|---|---|
| Request ID | Một request ở cấp ứng dụng | Tìm log và trao đổi mã tham chiếu cho một yêu cầu |
| Correlation ID | Một nghiệp vụ hoặc luồng công việc | Liên kết các sự kiện có quan hệ nghiệp vụ |
| Trace ID | Một hành trình được tracing | Gom các span thành một trace |
| Span ID | Một thao tác trong trace | Xác định từng bước và quan hệ cha-con |

Một request có thể tương ứng với một trace, nhưng không nên giả định hai khái niệm luôn đồng nhất. Một nghiệp vụ dài có thể gồm nhiều trace; một trace cũng có thể chứa nhiều request nội bộ hoặc thao tác phụ thuộc vào cách instrument ứng dụng.

## 4. Ngữ cảnh truy vết được truyền như thế nào?

### 4.1. Context propagation

**Context propagation** là việc truyền thông tin truy vết từ thành phần này sang thành phần khác. Khi dịch vụ A gọi dịch vụ B, A gửi trace context trong metadata của giao thức. B đọc thông tin đó và tạo span mới trong cùng trace, đồng thời đặt span của A làm parent nếu quan hệ phù hợp.

Luồng khái quát:

    Client
      |
      | HTTP request + trace context
      v
    API Gateway
      |
      | tạo span gateway, truyền context
      v
    Order Service
      |
      +--------------------+
      |                    |
      | context            | context
      v                    v
    Inventory Service   Payment Service
      |                    |
      +----------+---------+
                 |
                 v
            Kết quả về client

Các thành phần cần dùng cùng quy ước truyền context. Nếu một dịch vụ không trích xuất hoặc không truyền tiếp context, trace có thể bị đứt thành nhiều phần riêng.

### 4.2. W3C Trace Context: traceparent

W3C Trace Context định nghĩa header HTTP `traceparent` để truyền định danh trace và span hiện tại. Với phiên bản 00, cấu trúc phổ biến là:

```text
traceparent: 00-<trace-id>-<parent-id>-<trace-flags>
```

Ví dụ:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Các phần có ý nghĩa:

- `00`: phiên bản định dạng.
- `4bf9...` (32 ký tự hex): trace ID gồm 16 byte.
- `00f0...` (16 ký tự hex): parent ID gồm 8 byte, thường là span ID của thao tác gửi hiện tại.
- `01`: trace flags; bit sampled được bật trong ví dụ này.

Giá trị thực tế cần tuân thủ quy tắc định dạng của chuẩn. Trace ID và parent ID toàn số 0 không hợp lệ trong định dạng này. Khi nhận header sai định dạng hoặc không được hỗ trợ, thư viện tracing phải xử lý theo quy tắc của chuẩn thay vì tin dữ liệu tùy ý.

### 4.3. tracestate và baggage

W3C Trace Context còn định nghĩa header `tracestate` để mang thông tin trạng thái dành riêng cho nhà cung cấp tracing, theo cú pháp và giới hạn của chuẩn. Nó có thể giúp các hệ thống tracing khác nhau giữ thông tin vendor khi trace đi qua nhiều nền tảng.

**Baggage** là tập hợp cặp key-value tùy chọn được truyền cùng context để mang thông tin nghiệp vụ hoặc định tuyến cần thiết. Ví dụ, baggage có thể chứa tên vùng triển khai hoặc mã phân loại không nhạy cảm. Baggage không phải nơi lưu mật khẩu, token truy cập, dữ liệu cá nhân hay payload lớn; nó có thể được truyền qua nhiều dịch vụ và làm lộ thông tin ngoài dự kiến.

Không nên tự tạo hoặc chỉnh sửa header chuẩn bằng chuỗi tùy tiện. Hãy dùng thư viện instrumentation và propagator tương thích để inject (ghi context vào thông điệp) và extract (đọc context từ thông điệp).

### 4.4. Truyền context qua nhiều giao thức

Context có thể được truyền qua:

- HTTP headers trong request/response.
- Metadata của gRPC.
- Header hoặc thuộc tính của message broker.
- Metadata trong job queue hoặc tác vụ nền.
- Context cục bộ giữa các luồng hoặc tác vụ bất đồng bộ trong cùng tiến trình.

Mỗi giao thức cần quy định chỗ đặt context và cách trích xuất. Nếu một thông điệp đi qua gateway, queue và worker, mỗi chặng cần duy trì thông tin truy vết phù hợp.

## 5. Tạo span và liên kết quan hệ giữa các thao tác

### 5.1. Span gốc và span con

Khi một request đi vào hệ thống mà chưa có trace context hợp lệ, dịch vụ đầu tiên có thể tạo trace mới và span gốc. Khi dịch vụ gọi một dịch vụ khác, nó tạo span con cho lời gọi ra ngoài, inject context vào request và gửi đi.

Dịch vụ nhận extract context rồi tạo span server mới. Span này có cùng trace ID và thường có parent ID tương ứng với span client của bên gọi. Nhờ vậy, trace có thể thể hiện cả thời gian chờ mạng và thời gian xử lý ở phía nhận.

Một trace đơn giản:

    Trace ID: T
    |
    +-- Span A: API Gateway
         |
         +-- Span B: Order Service
              |
              +-- Span C: Inventory call
              |    +-- Span D: Inventory Service
              |
              +-- Span E: Payment call
                   +-- Span F: Payment Service

B và C có thể có quan hệ cha-con theo cách instrumentation. D thường là span server liên quan tới span client C. Tương tự với E và F. Các thư viện tracing thường tạo quan hệ này tự động khi instrument đúng.

### 5.2. Gọi song song

Nếu Order Service gọi Inventory và Payment song song, hai span gọi ra có thể cùng là con của span xử lý đơn hàng. Thời gian tổng thể không đơn giản bằng tổng thời lượng hai nhánh; nó thường bị chi phối bởi nhánh hoàn tất chậm hơn và logic chờ kết quả.

Trace giúp nhìn thấy nhánh nào chậm và các nhánh có thực sự chạy song song hay bị tuần tự hóa do code hoặc giới hạn connection pool.

### 5.3. Công việc bất đồng bộ và message queue

Với message queue, producer tạo thông điệp và gắn trace context vào metadata. Consumer extract context khi nhận thông điệp rồi tạo span xử lý. Nhờ đó, trace có thể nối từ request ban đầu tới tác vụ nền.

Tuy nhiên, quan hệ không phải lúc nào cũng là parent-child đơn giản. Một worker có thể nhận một lô gồm nhiều thông điệp từ nhiều trace khác nhau. Khi một thao tác phụ thuộc vào nhiều nguồn, span links (liên kết span) có thể phù hợp hơn việc chọn một parent duy nhất.

Nếu tác vụ được lên lịch chạy sau nhiều giờ hoặc nhiều ngày, việc giữ một trace mở trong toàn bộ thời gian có thể không phù hợp với hệ thống lưu trữ trace. Ứng dụng có thể tạo trace mới cho tác vụ nền rồi gắn link hoặc correlation ID nghiệp vụ về công việc ban đầu.

### 5.4. Retry và các span

Khi một lời gọi dịch vụ bị timeout rồi thử lại, mỗi lần gọi thực tế nên có span riêng để quan sát số lần thử, độ trễ và kết quả. Các lần retry thường vẫn thuộc trace của request gốc nếu chúng là một phần của cùng thao tác logic.

Request ID hoặc idempotency key có thể giữ nguyên qua các lần retry, trong khi span ID thay đổi vì mỗi lần thử là một thao tác riêng. Điều này giúp phân biệt “cùng một yêu cầu nghiệp vụ” với “nhiều lần truyền hoặc thực thi kỹ thuật”.

## 6. Ghi log có cấu trúc để truy vết

### 6.1. Log có cấu trúc

Log có cấu trúc (structured logging) lưu sự kiện dưới dạng trường dữ liệu rõ ràng, thường là JSON. Thay vì chỉ ghi một chuỗi văn bản khó phân tích, ứng dụng ghi các trường như timestamp, severity, service.name, request_id, trace_id, span_id, operation và error.

Ví dụ:

```json
{
  "timestamp": "2026-11-29T10:15:30.123Z",
  "severity": "ERROR",
  "service.name": "inventory-service",
  "message": "Không thể đọc tồn kho",
  "request_id": "req-7f82a1",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "error.type": "TimeoutError",
  "duration_ms": 1200
}
```

Các giá trị trong ví dụ chỉ minh họa. Trong hệ thống thực tế, trace ID và span ID nên lấy từ context hiện tại do thư viện tracing quản lý, không tự tạo lại mỗi lần ghi log.

### 6.2. Đưa định danh vào mọi log liên quan

Khi một request được xử lý, các log trong cùng ngữ cảnh nên mang request ID và trace ID. Log phát sinh trong span cụ thể nên có span ID để biết sự kiện thuộc bước nào.

Ví dụ, một lần xử lý đơn hàng có thể tạo các log:

| Thời điểm | Service | Sự kiện | Request ID | Trace ID | Span ID |
|---|---|---|---|---|---|
| 10:15:30.000 | gateway | request accepted | R1 | T1 | S1 |
| 10:15:30.020 | order | order validation started | R1 | T1 | S2 |
| 10:15:30.050 | inventory | inventory lookup started | R1 | T1 | S4 |
| 10:15:31.250 | inventory | database timeout | R1 | T1 | S4 |
| 10:15:31.260 | order | request failed | R1 | T1 | S2 |

Người vận hành có thể lọc log theo R1 để tìm sự kiện nghiệp vụ, theo T1 để xem toàn bộ trace, hoặc theo S4 để tập trung vào thao tác inventory cụ thể.

### 6.3. Context trong code bất đồng bộ

Trong ứng dụng có thread pool, coroutine hoặc event loop, context có thể bị mất nếu chỉ lưu định danh trong biến toàn cục hoặc truyền thủ công không nhất quán. Cần dùng cơ chế context propagation của runtime hoặc thư viện instrumentation.

Ví dụ giả mã:

```text
handle_http_request(request):
    context = extract_trace_context(request.headers)
    with start_server_span("GET /orders", context) as span:
        request_id = get_or_create_request_id(request)
        log_info("request accepted",
                 request_id=request_id,
                 trace_id=span.trace_id,
                 span_id=span.span_id)

        result = await order_service.load_order()
        return result
```

Khi `await` hoặc chuyển công việc sang worker, runtime cần duy trì context đúng với tác vụ. Nếu context bị gắn nhầm giữa các request đồng thời, log có thể mang trace ID của người dùng khác và làm hỏng khả năng điều tra.

### 6.4. Không chỉ ghi định danh

Request ID và trace ID giúp liên kết sự kiện nhưng không giải thích nguyên nhân nếu log thiếu thông tin. Log nên ghi các dữ kiện cần thiết như thao tác, trạng thái, mã lỗi, thời lượng, số lần retry và các thuộc tính an toàn để chẩn đoán.

Tránh ghi toàn bộ payload, token hoặc dữ liệu nhạy cảm chỉ để tiện truy vết. Có thể ghi mã tham chiếu, loại thao tác, kích thước dữ liệu hoặc kết quả đã được khử nhạy cảm.

## 7. Tương quan log và trace trong điều tra sự cố

### 7.1. Từ metric tới trace

Một quy trình điều tra có thể bắt đầu từ metric:

1. Dashboard cho thấy p99 của endpoint `POST /orders` tăng.
2. Bộ lọc trace tìm các trace có thời lượng cao và service liên quan.
3. Trace cho thấy span gọi Inventory chiếm phần lớn thời gian.
4. Người vận hành mở log theo trace ID hoặc span ID để xem lỗi chi tiết.
5. Log cho biết truy vấn tồn kho timeout do connection pool cạn.
6. Metric của Inventory xác nhận số connection đang sử dụng gần giới hạn.

Các tín hiệu bổ sung nhau: metric giúp nhận ra vấn đề diện rộng, trace xác định đường đi chậm, log cung cấp chi tiết tại thời điểm xảy ra.

### 7.2. Ví dụ truy vấn log

Với hệ thống log hỗ trợ lọc JSON, truy vấn có thể tương đương:

```text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
AND severity >= "WARN"
```

Hoặc tìm tất cả sự kiện của một yêu cầu:

```text
request_id = "req-7f82a1"
```

Cú pháp thực tế phụ thuộc nền tảng log. Điều quan trọng là các trường định danh phải được ghi nhất quán và có thể lập chỉ mục hoặc tìm kiếm.

### 7.3. Đồng hồ và thứ tự sự kiện

Timestamp trong log và span hữu ích để xem thời gian, nhưng đồng hồ của nhiều máy có thể lệch nhau. Không nên kết luận thứ tự nhân quả chỉ dựa trên hai timestamp gần nhau nếu chưa xét sai số đồng hồ.

Trace context và quan hệ parent-child cung cấp thông tin cấu trúc bổ sung. Việc gửi thông điệp xảy ra trước khi nhận thông điệp đó theo quan hệ nhân quả, ngay cả khi timestamp hai máy bị lệch. Khi phân tích trace xuyên máy, cần xem cả thời lượng span, quan hệ cha-con, thời gian chờ và khả năng lệch đồng hồ.

## 8. Sampling và tính đầy đủ của trace

### 8.1. Vì sao cần sampling?

Một hệ thống có thể tạo hàng triệu trace mỗi phút. Lưu mọi span sẽ tiêu tốn dung lượng, băng thông và chi phí xử lý. **Sampling** chọn một phần trace để lưu hoặc xuất đi.

Một số chiến lược:

- **Head sampling:** quyết định lấy mẫu ở đầu trace, thường dựa trên tỷ lệ hoặc quy tắc ban đầu. Quyết định được truyền qua trace flags để các dịch vụ giữ tính nhất quán của lựa chọn.
- **Tail sampling:** quyết định sau khi collector nhận đủ hoặc một phần span, có thể ưu tiên trace có lỗi hoặc thời lượng cao. Cách này cần giữ tạm dữ liệu và có chi phí bộ nhớ, độ trễ xử lý.
- **Rule-based sampling:** chọn theo dịch vụ, endpoint, môi trường hoặc thuộc tính phù hợp.

Nếu trace không được lấy mẫu, ứng dụng vẫn có thể ghi log và metric. Tuy nhiên, trace có thể không xuất hiện trong hệ thống quan sát, nên không tìm thấy trace không chứng minh request chưa xảy ra.

### 8.2. Giữ context ngay cả khi không lưu trace

Trong một số cấu hình, SDK vẫn truyền trace context qua các dịch vụ dù trace không được lấy mẫu, để giữ cấu trúc nhất quán hoặc phục vụ quyết định lấy mẫu phía sau. Việc ghi span và xuất dữ liệu phụ thuộc sampler và SDK.

Request ID có thể vẫn được ghi trong log ngay cả khi trace bị bỏ mẫu. Vì vậy, định danh nghiệp vụ và định danh truy vết nên được quản lý riêng, không giả định có trace ID là chắc chắn có bản trace đầy đủ trong backend.

## 9. Bảo mật và chất lượng dữ liệu tương quan

### 9.1. Không coi ID là thông tin xác thực

Request ID, trace ID và span ID là định danh phục vụ quan sát. Chúng không chứng minh người gửi có quyền truy cập. Kẻ tấn công có thể tự gửi một header như `X-Request-ID` hoặc `traceparent` với giá trị do họ chọn.

Tại ranh giới tin cậy, hệ thống nên xác thực định dạng, giới hạn độ dài và quy định rõ có chấp nhận context từ bên ngoài hay tạo context mới. Không dùng ID truy vết để cấp quyền hoặc bỏ qua xác thực.

### 9.2. Không để lộ dữ liệu nhạy cảm trong baggage và log

Trace context có thể đi qua nhiều dịch vụ, nhà cung cấp và hệ thống quan sát. Baggage và span attributes cần được giới hạn. Tránh đưa mật khẩu, access token, session cookie, dữ liệu thanh toán hoặc thông tin cá nhân vào header truy vết.

Log cũng cần chính sách che hoặc loại bỏ dữ liệu nhạy cảm. Định danh có thể được dùng để nối tới hồ sơ nghiệp vụ trong hệ thống được kiểm soát; bản thân trace không nên chứa dữ liệu thô không cần thiết.

### 9.3. Cardinality và chi phí lưu trữ

Trace ID và request ID có độ đa dạng rất cao. Chúng phù hợp làm trường trong log và trace, nhưng thường không phù hợp làm nhãn metric vì mỗi giá trị mới tạo một time series riêng. Điều này làm cardinality tăng mạnh và gây áp lực lên hệ thống metric.

Metric nên dùng nhãn có tập giá trị giới hạn, chẳng hạn service, route template, status class hoặc region. Tránh dùng user ID, request ID, trace ID hay URL chứa ID động làm nhãn metric.

### 9.4. Tin cậy context từ bên ngoài

Nếu hệ thống nhận trace context từ client công khai, người gửi có thể cố tình tạo nhiều trace ID, giả mạo parent hoặc làm nhiễu hệ thống quan sát. Gateway có thể chọn tạo trace mới tại ranh giới tin cậy, lưu mã tham chiếu ngoài nếu cần, rồi truyền context nội bộ đã được chuẩn hóa.

Trong mạng nội bộ có nhiều tổ chức hoặc tenant, cần xác định rõ chính sách tiếp nhận context, giới hạn baggage và cách tránh việc dữ liệu của một tenant xuất hiện trong trace của tenant khác.

## 10. Ví dụ tổng hợp: theo dõi yêu cầu tạo đơn hàng

Giả sử khách hàng gửi yêu cầu tạo đơn qua API Gateway. Gateway tạo request ID R-123 và trace T-456. Trace gồm các span:

1. Gateway nhận HTTP request và tạo span gốc.
2. Order Service nhận context, tạo span xử lý đơn.
3. Order Service gọi Inventory Service, tạo span client.
4. Inventory Service tạo span server và truy vấn cơ sở dữ liệu.
5. Order Service gọi Payment Service với một span khác.
6. Payment Service xử lý thanh toán rồi trả kết quả.
7. Order Service ghi trạng thái đơn và trả response qua gateway.

Các log liên quan ghi request ID, trace ID và span ID. Nếu Payment Service timeout, trace cho thấy thời gian chờ ở span gọi thanh toán; log của Payment Service cho biết lỗi cụ thể; metric cho biết lỗi có ảnh hưởng nhiều request hay chỉ một nhóm.

Nếu yêu cầu thanh toán được thử lại, mỗi lần gọi có span riêng nhưng vẫn có thể thuộc trace T-456. Idempotency key nghiệp vụ giữ nguyên để tránh tạo thanh toán lặp. Nếu xử lý thanh toán chuyển sang queue, producer inject trace context vào message metadata; consumer extract context và tạo span xử lý hoặc link với trace ban đầu theo mô hình phù hợp.

Nếu tác vụ đối soát chạy vào ngày hôm sau, nó có thể tạo trace mới và lưu correlation ID của đơn hàng để liên kết nghiệp vụ. Không cần giữ một trace duy nhất mở trong suốt vòng đời nhiều ngày.

## 11. Quy trình triển khai tương quan sự kiện

Một quy trình triển khai có thể gồm:

1. **Định nghĩa phạm vi ID:** request ID đại diện cho request nào; correlation ID đại diện cho nghiệp vụ nào; trace ID và span ID do tracing SDK quản lý.
2. **Tạo ID tại ranh giới phù hợp:** gateway hoặc dịch vụ đầu tiên tạo request ID nếu chưa có ID nội bộ đáng tin cậy.
3. **Truyền trace context:** dùng chuẩn và thư viện thống nhất để inject/extract qua HTTP, RPC và message broker.
4. **Instrument các điểm quan trọng:** tạo span cho server request, outbound call, truy vấn dữ liệu, queue publish/consume và các thao tác đáng kể.
5. **Gắn context vào log:** log có cấu trúc chứa request ID, trace ID và span ID khi có.
6. **Thiết kế sampling:** chọn chính sách phù hợp tải và yêu cầu điều tra; hiểu rằng một số trace có thể không được lưu.
7. **Giới hạn dữ liệu:** không đưa bí mật hoặc ID có cardinality cao vào nhãn metric; kiểm soát baggage và thuộc tính.
8. **Kiểm thử luồng lỗi:** xác minh context còn nguyên qua retry, timeout, queue, worker, fan-out và fan-in.
9. **Xây dựng truy vấn vận hành:** từ metric tìm trace; từ trace mở log; từ request ID tìm toàn bộ sự kiện liên quan.

Kiểm thử cần bao gồm trường hợp context thiếu hoặc sai định dạng, nhiều request chạy đồng thời, retry, tác vụ bất đồng bộ và dịch vụ trung gian không hỗ trợ propagation. Nếu chỉ kiểm thử đường đi thành công đơn giản, các điểm đứt trace trong môi trường thực tế dễ bị bỏ sót.

## 12. Những nhầm lẫn thường gặp

**“Request ID và trace ID luôn là một.”** Chúng có thể trùng trong thiết kế đơn giản nhưng phục vụ phạm vi khác nhau. Request ID nhận diện yêu cầu ở cấp ứng dụng; trace ID nhóm các span của hành trình tracing.

**“Các span trong cùng trace phải chạy tuần tự.”** Không. Một trace có thể có nhiều nhánh song song và các span chồng lấp thời gian.

**“Có trace ID là chắc chắn có trace đầy đủ.”** Không. Sampling, lỗi export hoặc context propagation bị đứt có thể làm trace thiếu span hoặc không được lưu.

**“Trace ID xác thực người gửi.”** Không. Trace ID là dữ liệu tương quan, không phải credential hay bằng chứng danh tính.

**“Chỉ cần truyền X-Request-ID là đủ để tạo distributed trace.”** Request ID giúp lọc log nhưng không mang quan hệ span, thời lượng hoặc parent-child. Cần trace context và instrumentation để xây dựng trace.

**“Timestamp luôn cho biết thứ tự sự kiện giữa các máy.”** Đồng hồ có thể lệch. Quan hệ truyền/nhận và parent-child cung cấp thông tin nhân quả đáng tin cậy hơn việc chỉ so timestamp.

**“Có thể đưa trace ID vào nhãn metric để lọc từng request.”** Điều này thường tạo cardinality rất cao. Hãy giữ ID trong log/trace và dùng metric có nhãn giới hạn.

## 13. Kết nối với nền tảng hệ thống máy tính

Tương quan sự kiện kết nối các chủ đề về hệ điều hành, mạng và hệ phân tán:

- **Tiến trình và luồng:** context cần được giữ đúng khi công việc chuyển giữa thread, coroutine hoặc worker.
- **Lập trình mạng:** HTTP headers, gRPC metadata và message broker headers là phương tiện truyền trace context.
- **Hệ phân tán:** request đi qua nhiều nút độc lập; trace giúp tái dựng quan hệ và thời lượng giữa các thao tác.
- **Hệ điều hành và lưu trữ:** log được ghi vào tệp hoặc hệ thống thu thập; buffer, I/O và chính sách flush ảnh hưởng khả năng quan sát khi sự cố.
- **Mật mã và bảo mật:** context cần được kiểm soát tại ranh giới tin cậy; ID không thay thế xác thực và baggage không được mang bí mật.
- **Hiệu năng:** metric cho biết xu hướng, trace tìm đoạn chậm và log giải thích lỗi tại một điểm cụ thể.

Khi một yêu cầu đi qua nhiều dịch vụ, định danh yêu cầu giúp tìm đúng nhóm sự kiện, còn trace context cho biết các thao tác liên kết với nhau ra sao. Kết hợp hai loại thông tin với log có cấu trúc và metric phù hợp giúp điều tra sự cố có hệ thống, đồng thời giữ chi phí quan sát và rủi ro lộ dữ liệu trong giới hạn kiểm soát được.

