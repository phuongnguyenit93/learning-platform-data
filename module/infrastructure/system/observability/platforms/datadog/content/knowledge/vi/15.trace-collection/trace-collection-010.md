# Kiểm tra dữ liệu nhạy cảm trong headers, tags và payload

Một trace cần đủ ngữ cảnh để giải thích lỗi hoặc độ trễ, nhưng không cần mang toàn bộ request của người dùng. Authorization header, cookie, query string, nội dung body hoặc exception message có thể chứa dữ liệu ngoài mục đích quan sát. Khi custom instrumentation thêm chúng thành tags hay events, thông tin có thể đi qua nhiều lớp trước khi người vận hành nhận ra.

Kiểm tra dữ liệu tracing cần bắt đầu từ nguồn tạo spans, tiếp tục qua tracer/Agent/collector và kết thúc ở dữ liệu thực sự có thể sử dụng trong Datadog. Một cấu hình có tên “obfuscation” hoặc một trường không xuất hiện trên màn hình đầu tiên chưa đủ chứng minh toàn tuyến đã xử lý đúng.

Bài học xây dựng quy trình kiểm tra với fixture tổng hợp, không cần bí mật hoặc dữ liệu khách hàng thật. Khả năng capture, obfuscation, scrubbing, lọc và hiển thị phụ thuộc ngôn ngữ, phiên bản tracer, Agent cùng đường thu thực tế; cần kiểm chứng từng cơ chế đang dùng.

## 1. Phân biệt payload ứng dụng và payload telemetry

| Khái niệm | Ví dụ | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Payload ứng dụng | HTTP body, message queue, tham số nghiệp vụ | Instrumentation có đọc/copy phần nào vào trace không? |
| Ngữ cảnh giao tiếp | Headers, cookie, URL, baggage | Giá trị nào được truyền hoặc ghi lại? |
| Payload telemetry | Spans, attributes/tags, events và error details được gửi | Dữ liệu cuối cùng nào rời từng chặng? |

Ứng dụng xử lý một body chứa dữ liệu không có nghĩa tracer nhất thiết thu toàn bộ body. Ngược lại, không bật capture body không có nghĩa dữ liệu trong body không thể xuất hiện ở exception hoặc custom tag.

Phải kiểm tra cấu hình và hành vi thực tế, tránh cả hai giả định “tracer lấy mọi thứ” hoặc “tracer mặc định không thể có thông tin nhạy cảm”.

## 2. Những đường đưa thông tin vào span

```mermaid
flowchart TD
    R[Request, message và dữ liệu xử lý] --> A[Instrumentation tự động]
    R --> C[Custom spans, tags và events]
    R --> E[Exception và stack trace]
    R --> L[Logs có tương quan]
    A --> T[Tracer/SDK và đường xuất]
    C --> T
    E --> T
    T --> G[Agent/collector theo tuyến]
    G --> D[Datadog]
    L --> D
```

Mỗi mũi tên có thể tạo thêm một vị trí dữ liệu. Một rule xử lý tag HTTP không tự bao phủ custom event, exception message hoặc logs cùng request.

### 2.1. Header capture

Một cấu hình có thể lấy một số headers làm span attributes/tags. Những giá trị như authorization, cookies hoặc khóa dịch vụ không cần cho phần lớn phân tích hiệu năng.

Tên header được chọn ít chưa đủ: một header tùy chỉnh được phép thu cũng có thể chứa giá trị tự do do máy khách gửi. Cần kiểm tra cả key và miền giá trị.

### 2.2. URL và query string

URL đầy đủ có thể chứa mã riêng, email hoặc token. Route chuẩn hóa như `POST /orders/{order_id}` thường phù hợp hơn để nhóm endpoint.

Resource/operation ổn định không bảo đảm mọi thuộc tính URL khác đã bỏ tham số. Kiểm tra cả resource, HTTP attributes và error details có liên quan.

### 2.3. Tags và events do ứng dụng tự thêm

Một lệnh gắn toàn bộ request object lên span có thể đưa nhiều field vào telemetry. Một event `request.received` có thể kèm một bản sao body dù span tags chính đã sạch.

Chọn thuộc tính có mục đích, kiểu và tập giá trị rõ thay vì serialize object tùy ý.

### 2.4. Exception và dữ liệu từ phụ thuộc

Message lỗi có thể chứa URL, câu truy vấn, tham số hoặc nội dung response. Stack trace cũng có thể mang thông tin nguồn hoặc đường dẫn cần được quản lý.

Không coi mọi thông tin exception tự động là không nhạy cảm chỉ vì nó do thư viện tạo.

## 3. Viết chính sách thu theo trường và mục đích

Một bảng khái niệm:

| Dữ liệu | Nhu cầu quan sát | Quyết định minh họa |
| --- | --- | --- |
| HTTP method và route chuẩn hóa | Phân nhóm loại thao tác | Giữ theo schema |
| Service/env/version | Tương quan và phân tích triển khai | Giữ đúng danh tính nguồn |
| Nhóm kết quả | Phân biệt success/declined/technical error | Giữ danh mục hữu hạn |
| Authorization/cookie | Thường không cần để đo lỗi hoặc độ trễ | Không capture giá trị |
| Body đầy đủ | Rộng hơn phần lớn câu hỏi tracing | Không copy mặc định; chọn trường cụ thể khi có mục đích |
| Nhóm phương thức thanh toán | Có thể giải thích hành vi | Chỉ giữ giá trị phân loại đã được phép |
| Token thanh toán hoặc khóa truy cập | Không cần cho phân tích thông thường | Không đưa vào span |
| Request/order ID | Có thể cần cho tìm một tình huống | Đánh giá mục đích, phạm vi và nơi lưu phù hợp |

Đây là chính sách ví dụ cho bài học. Tổ chức cần quyết định theo loại dữ liệu và nhu cầu thực tế, tránh một danh sách chung không có chủ sở hữu.

### Định danh và bí mật có vai trò khác nhau

Trace ID hỗ trợ liên hệ telemetry; token xác thực có thể trao khả năng truy cập. Không dùng một loại thay cho loại kia.

Một ID nghiệp vụ không phải bí mật hoạt động nhưng vẫn có thể cho phép liên kết thông tin. Không tự gọi mọi ID là vô danh hoặc không nhạy cảm.

## 4. Ưu tiên kiểm soát tại nguồn

Các lớp xử lý có vai trò khác nhau:

| Vị trí | Lợi ích | Giới hạn |
| --- | --- | --- |
| Logic logging/tracing trong ứng dụng | Không tạo bản sao không cần thiết | Cần kiểm soát mọi điểm instrumentation liên quan |
| Tùy chọn capture/scrub của tracer | Điều chỉnh thu thập theo khả năng thư viện | Không phải mọi loại field đều dùng chung một cơ chế |
| Agent/collector trước destination | Xử lý dữ liệu từ chặng đó trở đi | Bản gốc trước chặng có thể đã tồn tại |
| Xử lý phía nền tảng | Chuẩn hóa/che theo khả năng tương ứng | Dữ liệu có thể đã qua intake trước đó |
| Quyền và hiển thị | Hạn chế ai sử dụng dữ liệu theo cơ chế hỗ trợ | Không tự ngăn việc thu hoặc gửi ban đầu |

Không dùng filter hiển thị làm bằng chứng dữ liệu chưa rời ứng dụng. Không dùng một điều kiện indexing của logs như giả định nó cũng tác động mọi APM span.

### Tương thích của rule rất quan trọng

Rule Agent logs, processor Observability Pipelines và cơ chế APM obfuscation không cùng schema hoặc phạm vi mặc định. Một regex đang chạy đúng trên file logs chưa chứng minh nó đọc hoặc sửa payload tracing.

Chọn cơ chế được đường thu hỗ trợ và kiểm tra loại dữ liệu mà nó thực sự nhìn thấy.

## 5. Chuẩn bị fixture tổng hợp có thể nhận diện

Một request thử khái niệm:

```json
{
  "route": "/demo/checkout",
  "headers": {
    "authorization": "Bearer DEMO_ONLY_AUTH_TOKEN_NOT_VALID",
    "cookie": "session=DEMO_ONLY_SESSION_NOT_VALID",
    "x-lab-flow": "standard"
  },
  "query": {
    "contact": "demo-user@example.invalid"
  },
  "body": {
    "customer_ref": "demo_customer_001",
    "payment_token": "DEMO_ONLY_PAYMENT_TOKEN_NOT_VALID",
    "checkout_flow": "standard"
  }
}
```

Đây là mô tả dữ liệu fixture, không phải payload để gửi nguyên vào một endpoint Datadog. Ứng dụng lab phải được phép nhận request thử và có cách phản ánh các nhánh cần kiểm tra.

Các chuỗi `DEMO_ONLY_...` được tạo để không phải bí mật thật. Email dùng miền dành cho ví dụ không hợp lệ. Không cần số thẻ, token có thể sử dụng hay dữ liệu khách hàng để thử cơ chế.

### 5.1. Mỗi vị trí dùng một marker

Marker khác nhau giúp biết dữ liệu lọt vào từ header, cookie, body hay query. Nếu dùng cùng một chuỗi ở mọi nơi, khó tìm nguồn sao chép.

### 5.2. Giữ một dấu tương quan được phép

Một thuộc tính lab như `test_case=header_capture` hoặc dấu nhận diện trong log thử có thể giúp tìm trace. Tập giá trị nên hữu hạn và không cần gắn một marker mới vào mọi metric tạo downstream.

Cũng có thể ghi thời gian/service/env và giữ trace ID do tracer cung cấp khi đường kiểm chứng hỗ trợ.

## 6. Kiểm tra headers theo cả tên và giá trị

### 6.1. Xem cấu hình capture thực tế

Kiểm tra tracer đang nhận danh sách header nào, từ cấu hình nào và theo phiên bản nào. Biến trong repository không tự chứng minh tiến trình đang dùng nó.

Có thể có cấu hình cấp ứng dụng, startup, auto-injection hoặc cơ chế quản lý khác. Xác định nguồn chuẩn và giá trị hiệu lực.

### 6.2. Chọn allowlist có nghĩa

Giữ một số headers phân loại ổn định có thể hữu ích, nhưng tên được phép thu không làm giá trị tự an toàn.

Ví dụ ý định chuẩn hóa trong ứng dụng:

```text
Nếu x-lab-flow là standard hoặc expedited:
    gắn checkout.flow bằng giá trị đó
Nếu không:
    gắn checkout.flow = unknown theo chính sách
Không gắn raw x-lab-flow vào field khác
```

Đây là mã giả. Cần thực hiện bằng API/processor hỗ trợ và kiểm tra không có một cấu hình capture tự động khác vẫn giữ raw header.

### 6.3. Phân biệt request và response headers

Một phía có thể chứa cookie/token khác phía còn lại. Kiểm tra những đường capture cần thiết ở cả hai hướng, theo khả năng tracer và những headers ứng dụng thực sự tạo.

### 6.4. Header propagation không phải dữ liệu nghiệp vụ tùy ý

Tracing context và baggage có mục đích khác nhau. Baggage hoặc metadata tùy chỉnh có thể được truyền qua nhiều service, nên không dùng làm nơi chứa payload hoặc bí mật.

Việc một header được truyền để nối trace không tự có nghĩa nó cần được chép nguyên vào mọi span tag hoặc log.

## 7. Kiểm tra tags, resource và operation

Mở spans ở nhiều vị trí của trace, không chỉ span request đầu:

- HTTP server span.
- HTTP client/dependency span.
- Custom business span.
- Database hoặc messaging span khi có.

Một dependency span có thể chứa URL hoặc lỗi khác với span cha. Kiểm tra danh tính operation/resource cùng những attributes được thu.

### 7.1. Không dùng message tự do làm tên

Operation như `checkout.submit` có thể ổn định. Operation hoặc resource chứa token/query đầy đủ vừa mang nội dung không cần thiết vừa tạo cardinality cao.

### 7.2. Không sao chép mọi input thành tags

Dùng một schema nhỏ theo câu hỏi: loại flow, nhóm outcome, số lượng item hoặc nhóm lỗi khi phù hợp. Kiểu và miền giá trị phải được xác định.

### 7.3. Kiểm tra tên trường thực tế

Tracer có thể chuẩn hóa tên, prefix hoặc mapping thuộc tính theo schema. Không chỉ tìm một field tên `authorization` rồi kết luận đã sạch nếu giá trị đã được chép sang tên khác.

Dùng marker tổng hợp và xem toàn bộ phần metadata có thể truy cập của spans đại diện, cùng những giới hạn về hiển thị/xuất dữ liệu.

## 8. Kiểm tra body, message và lỗi

### 8.1. Capture body không phải nguồn duy nhất

Ngay cả khi không có body field, giá trị có thể xuất hiện trong:

```text
error.message
exception event attributes
custom event chứa request object
URL của lời gọi downstream
SQL/message được ghép từ input
raw payload do custom instrumentation giữ lại
```

Tên field cụ thể phụ thuộc implementation. Bảng là nơi cần tìm theo ý nghĩa, không phải danh sách khóa đủ cho mọi runtime.

### 8.2. Thử nhánh thành công và nhánh thất bại

Một ứng dụng có thể không log body khi thành công nhưng đưa body vào exception khi validation lỗi. Vì vậy, một trace success sạch chưa kiểm chứng đường error.

Tạo lỗi tổng hợp có kiểm soát, biết trước nơi marker có thể bị nội suy, rồi kiểm tra đầu ra.

### 8.3. Giá trị có thể đổi biểu diễn

URL encoding, JSON escaping hoặc cách exception format có thể làm marker không còn nguyên chuỗi như lúc vào. Regex chỉ khớp một biểu diễn có thể bỏ qua bản sao khác.

Dùng fixture biến thể và schema thực tế. Không biến kiểm tra thành việc thu toàn bộ payload thật ở nhiều chặng để tìm một trường cần che.

### 8.4. Chỉ che phần cần che

Một rule quá rộng có thể làm mất error type hoặc loại thao tác cần điều tra. Giữ thông tin phân loại hữu ích, thay bỏ giá trị chi tiết không cần thiết theo hợp đồng.

Không che bằng cách đổi số duration hoặc gán outcome success; đó là sửa nghĩa dữ liệu chứ không bảo vệ nội dung.

## 9. Ma trận kiểm chứng nên bao gồm gì?

| Ca thử | Marker/biến thể | Kỳ vọng |
| --- | --- | --- |
| Request header auth | Token giả riêng | Không xuất hiện ở telemetry ngoài chính sách |
| Cookie | Session giả riêng | Không được copy giá trị vào span/event/log ngoài ý định |
| Query string | Email tổng hợp | URL/resource được xử lý theo hợp đồng |
| Body success | Payment token giả | Không được custom tag/event giữ lại |
| Body validation error | Marker xuất hiện trong input lỗi | Nhánh exception cũng được kiểm tra |
| Response header | Giá trị tổng hợp phù hợp lab | Không vô tình thu dữ liệu chiều ngược |
| Header được phép nhưng giá trị lạ | Chuỗi tự do thay flow hợp lệ | Chuẩn hóa hoặc không capture theo chính sách |
| Payload lồng/escaped | Marker ở một lớp khác | Phát hiện giới hạn parser/rule |
| Custom span/event | Field do code tự thêm | Tuân cùng hợp đồng dữ liệu |
| Dependency call | Marker bị đưa vào đích gọi thử | Kiểm tra client span và lỗi phía gọi |

Không phải mọi ứng dụng cần tất cả ca trên, nhưng bỏ ca nào cần có lý do gắn với nguồn và cơ chế capture thật.

## 10. Kiểm chứng theo các ranh giới

```text
Input fixture của ứng dụng
  → các điểm tạo span/tag/event/error
  → tracer/export theo đường hỗ trợ
  → Agent/collector nếu có
  → dữ liệu span khả dụng trong Datadog
  → logs hoặc bản xuất liên quan theo phạm vi kiểm tra
```

### Bước 1: kiểm kê đường và phiên bản

Ghi runtime, tracer, Agent/collector, cấu hình capture và nơi quản lý. Một thay đổi phiên bản có thể đổi tên thuộc tính hoặc hành vi xử lý.

### Bước 2: đặt kỳ vọng trước khi gửi

Với mỗi marker, ghi nó được phép nằm ở đâu và không được nằm ở đâu. Nếu chính sách là không capture, đầu ra không nên giữ raw value ở một field khác.

### Bước 3: tạo lượt thử nhỏ

Ghi service/env/version và thời gian. Dùng một số request hữu hạn, bao gồm nhánh lỗi có mục đích.

### Bước 4: xác nhận trace tương ứng thực sự được quan sát

Nếu trace không được giữ hoặc query sai, không thể dùng sự vắng mặt marker để kết luận cơ chế che đã hoạt động. Cần chứng minh span của lượt thử hiện có bằng những thuộc tính được phép.

Sampling, quyền và retention có thể làm thiếu kết quả. Không gửi vô hạn để hy vọng thấy một trace; kiểm tra đường dữ liệu và chính sách thử phù hợp.

### Bước 5: kiểm tra toàn ngữ cảnh của trace đại diện

Xem span cha/con, tags, resource, events, lỗi và những phần output được công cụ hỗ trợ. Nếu một góc nhìn rút gọn không hiển thị field, kiểm tra khả năng xem chi tiết được phép.

Không tự xuất dữ liệu thật vượt phạm vi chỉ để kiểm chứng. Fixture tổng hợp đủ cho bước này.

### Bước 6: kiểm tra tín hiệu liên quan

Một log có trace ID có thể vẫn chứa raw header dù trace đã được xử lý. Phân biệt chính sách logs và tracing; cùng tương quan không có nghĩa dùng chung mọi rule.

### Bước 7: ghi kết quả có giới hạn

Nêu rõ ca thử, phiên bản, đường dữ liệu, vị trí đã xem và phần chưa có bằng chứng. Tránh ghi “không thể rò rỉ” từ một lượt success đơn giản.

## 11. Không thấy marker chưa đủ là PASS

Các tình huống có thể làm tìm kiếm rỗng:

- Trace không được tiếp nhận hoặc không được giữ.
- Đang xem sai organization/env/version/thời gian.
- Người xem không có quyền dữ liệu cần thiết.
- Thuộc tính có mặt nhưng không có khả năng tìm theo query đang dùng.
- Giá trị đổi tên, encoding hoặc bị rút gọn ở giao diện.
- Đã mở một trace khác với lượt thử.

Bằng chứng tốt hơn là tìm đúng trace của lượt thử và thấy ngữ cảnh mong muốn, trong khi raw marker không còn ở các vị trí thuộc phạm vi kiểm tra hoặc đã được thay đúng.

Nếu mục tiêu là chứng minh dữ liệu không đi qua một ranh giới trước intake, chỉ nhìn kết quả sau intake chưa đủ để xác nhận vị trí xử lý. Dùng khả năng kiểm tra được phép tại đúng chặng với fixture tổng hợp.

## 12. Xử lý khi phát hiện dữ liệu ngoài ý định

### Phân loại nguồn

Xác định raw value được tạo bởi automatic capture, custom code, exception, propagation hay một processor sao chép. Tìm bước sớm nhất đã tạo bản sao không cần thiết.

### Sửa đúng ranh giới

Ưu tiên không tạo/capture phần không cần. Nếu cần xử lý ở tracer/Agent/collector, chọn cơ chế tương thích và áp dụng cho mọi vị trí/nhánh liên quan.

Không chỉ đổi filter hiển thị để marker biến mất khỏi một query. Điều đó không sửa dữ liệu đã thu.

### Kiểm tra lại bằng cùng fixture

Chạy cả trường hợp đã phát hiện lỗi cùng những trường hợp quan trọng khác. Đảm bảo message/error classification vẫn đủ dùng và không làm field numeric sai nghĩa.

### Quản lý dữ liệu đã có

Thay cấu hình ảnh hưởng dữ liệu mới theo phạm vi hỗ trợ. Nó không tự viết lại hoặc xóa mọi bản đã gửi, archive, log liên quan hay bản xuất trước đó.

Nếu một bí mật thật bị phát hiện, xử lý theo quy trình sự cố của tổ chức, bao gồm phạm vi truy cập và quản lý bí mật liên quan. Không sao chép giá trị đó vào báo cáo để mô tả vấn đề; ghi loại/vị trí cùng bằng chứng đã được kiểm soát.

## 13. Quyền, retention và dữ liệu được suy ra

Hạn chế quyền và thời gian giữ là các lớp quản lý bổ sung. Chúng không thay mục tiêu chỉ thu dữ liệu cần thiết.

Một attribute dùng làm tag cho metric từ spans có thể xuất hiện trong một dạng dữ liệu khác. Không thêm dữ liệu chi tiết hoặc nhạy cảm vào chiều metric để tìm kiếm dễ hơn.

Retention của traces, logs và các bản lưu có thể khác nhau. Ghi đúng phạm vi khi quản lý dữ liệu đã thu, không coi một trace hết khả dụng là mọi bản sao liên quan đã biến mất.

Hashing hoặc encoding không tự bảo đảm mọi định danh mất tính nhạy cảm. Nếu không cần quan hệ với dữ liệu thật cho mục tiêu học hoặc quan sát, không thu field đó thường dễ kiểm soát hơn.

## 14. Giữ việc điều tra hữu ích sau khi giảm dữ liệu

Có thể giữ những bối cảnh có giá trị mà không giữ raw request:

| Câu hỏi | Thông tin thay thế có thể phù hợp |
| --- | --- |
| Lỗi thuộc loại nào? | Error type/reason class hữu hạn |
| Flow nào bị chậm? | Nhóm flow đã chuẩn hóa |
| Phiên bản nào bị ảnh hưởng? | Service/env/version đúng triển khai |
| Endpoint nào? | Method và route chuẩn hóa |
| Payload lớn có liên quan không? | Kích thước hoặc nhóm kích thước theo chính sách |
| Liên hệ cùng request? | Ngữ cảnh tracing và định danh được phép |

Không tự coi mọi thông tin thay thế đều an toàn trong mọi hệ thống. Chọn theo mục đích và dữ liệu thực tế, kiểm chứng giá trị chứ không chỉ tên field.

Một trace đã được giảm dữ liệu nhưng mất mọi ngữ cảnh lỗi cũng có thể không đạt mục tiêu. Thiết kế theo câu hỏi cần trả lời rồi chọn tập tối thiểu đủ bằng chứng.

## 15. Quản lý thay đổi và kiểm tra lặp lại

Chạy lại fixture khi:

- Nâng tracer/Agent hoặc đổi SDK/exporter.
- Đổi framework HTTP, thư viện logging hoặc error handler.
- Thêm custom spans/events.
- Thay cấu hình header/body capture.
- Đổi proxy/gateway hoặc metadata propagation.
- Thêm collector/processor hoặc destination mới.

Giữ một hồ sơ:

```text
Chủ sở hữu và nguồn cấu hình
Runtime/tracer/Agent hoặc collector version
Field được phép và mục đích
Field không capture hoặc phải xử lý
Các ranh giới cùng rule áp dụng
Fixture tổng hợp và kỳ vọng
Bằng chứng trace mới, vị trí đã kiểm tra
Giới hạn chưa xác nhận và bước tiếp theo
```

Không ghi khóa thật vào hồ sơ. Cần có cách khôi phục cấu hình đã được kiểm chứng mà vẫn giữ chính sách dữ liệu, tránh bỏ xử lý bắt buộc chỉ để một lỗi tạm biến mất.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ kiểm tra authorization header | Body, URL, events hoặc error vẫn chứa bản sao | Ma trận theo mọi điểm tạo dữ liệu |
| Header allowlist được coi là đủ | Giá trị tự do vẫn có thể mang nội dung ngoài ý định | Kiểm tra miền giá trị và chuẩn hóa |
| Không bật body capture được coi là không có input trong trace | Exception/custom code có thể copy input | Thử cả nhánh lỗi |
| Một rule logs được coi là xử lý APM | Dữ liệu tracing không được tác động | Đúng cơ chế, tín hiệu và phiên bản |
| Giao diện không hiện field được coi là chưa thu | Field có thể nằm ở phần khác hoặc bị hạn chế hiển thị | Xác nhận đúng trace và chi tiết được phép |
| Không có trace nên marker không thấy được đánh PASS | Chưa có bằng chứng đầu ra | Chứng minh lượt thử đã đi qua |
| Che field chính nhưng giữ raw copy | Nội dung vẫn gửi trong payload | Kiểm tra toàn record, events và nhánh |
| Dùng dữ liệu thật để thử scrub | Tạo thêm bản sao không cần thiết | Fixture vô hiệu, có dấu nhận diện |
| Đổi rule rồi kỳ vọng lịch sử tự được sửa | Dữ liệu cũ còn theo vòng đời riêng | Phân biệt sửa nguồn tương lai và quản lý dữ liệu đã có |

## 17. Bài thực hành kiểm tra dữ liệu tracing

Trong môi trường lab được phép:

1. Vẽ đường ứng dụng→tracer→Agent/collector→Datadog.
2. Kiểm kê nơi headers, URL, body, tags, events và lỗi có thể được capture.
3. Viết chính sách field theo mục đích, không chỉ danh sách từ khóa.
4. Chuẩn bị marker tổng hợp riêng cho từng vị trí.
5. Tạo một lượt success và một lượt lỗi theo kịch bản biết trước.
6. Chứng minh đúng trace của lượt thử được quan sát.
7. Kiểm tra spans liên quan và tín hiệu logs trong phạm vi cần thiết.
8. Ghi vị trí raw value còn xuất hiện và sửa ở ranh giới phù hợp nếu có.
9. Chạy lại fixture, đối chiếu dữ liệu hữu ích vẫn còn.
10. Ghi phiên bản, bằng chứng, giới hạn và các thay đổi buộc phải kiểm tra lại.

Bài học hoàn tất khi người học chứng minh được dữ liệu nào được đưa vào trace, được xử lý ở đâu và còn sử dụng dưới dạng nào. Kiểm tra headers, tags và payload theo đường đi thực tế giúp Datadog giữ đủ bằng chứng điều tra mà không biến tracing thành nơi sao chép request ngoài mục đích.