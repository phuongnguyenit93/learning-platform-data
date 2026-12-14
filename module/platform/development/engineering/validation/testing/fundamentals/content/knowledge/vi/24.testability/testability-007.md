# Thiết kế cho hành vi rõ ràng mà không mở lộ chi tiết nội bộ tùy tiện

> **Khả năng kiểm thử** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Một hệ thống dễ kiểm thử cần cho phép người kiểm thử tạo điều kiện cần thiết, kích hoạt hành vi, quan sát kết quả và xác định nguyên nhân sai khác. Điều đó không có nghĩa phải công khai mọi trường nội bộ, cấu trúc database, thuật toán hay cơ chế bảo mật. Thiết kế tốt làm rõ **hợp đồng hành vi ở ranh giới phù hợp**, cung cấp khả năng quan sát có chủ đích và tạo các điểm thay thế phụ thuộc để kiểm thử có thể thực hiện được trong khi vẫn giữ tính đóng gói của hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mối quan hệ giữa khả năng kiểm thử (testability), tính đóng gói (encapsulation) và hợp đồng hành vi.
2. Phân biệt thông tin cần quan sát để xác minh hành vi với chi tiết triển khai nội bộ không cần công khai.
3. Thiết kế API, giao diện và thông điệp có kết quả, lỗi và trạng thái rõ ràng.
4. Tạo các điểm quan sát có chủ đích qua response, event, log, metric, trace và audit.
5. Thiết kế test seam và dependency injection để thay thế phụ thuộc trong test.
6. Làm cho thời gian, dữ liệu ngẫu nhiên và tác vụ bất đồng bộ có thể kiểm soát, tái lập.
7. Cung cấp cơ chế chuẩn bị và khôi phục dữ liệu test có phạm vi, quyền và vòng đời rõ ràng.
8. Tránh mở endpoint, trường dữ liệu hoặc quyền nội bộ chỉ để phục vụ test.
9. Đánh giá rủi ro bảo mật, riêng tư và độ bền của các cơ chế hỗ trợ kiểm thử.
10. Đưa yêu cầu về testability vào đặc tả, thiết kế, review và tiêu chí chấp nhận.

## 1. Tình huống mở đầu: muốn kiểm thử không có nghĩa phải xem mọi thứ bên trong

Một dịch vụ thanh toán nhận yêu cầu tạo giao dịch. Khi giao dịch được chấp nhận, API trả về một mã tham chiếu và trạng thái PROCESSING. Một worker xử lý kết quả từ cổng thanh toán, sau đó cập nhật trạng thái giao dịch.

Tester muốn xác minh các hành vi:

- Yêu cầu hợp lệ được tiếp nhận.
- Số tiền và đơn vị tiền tệ được xử lý đúng.
- Giao dịch không bị tạo trùng khi client retry.
- Khi cổng thanh toán xác nhận thành công, trạng thái chuyển sang PAID.
- Khi cổng từ chối, giao dịch chuyển sang trạng thái phù hợp.
- Người dùng không thể xem giao dịch thuộc tài khoản khác.

Nếu hệ thống chỉ trả về một thông báo chung như “Đã nhận yêu cầu”, tester khó biết yêu cầu đã được lưu hay chưa, giao dịch nào được tạo và làm sao xác định kết quả cuối. Nếu hệ thống công khai toàn bộ bảng database, access token, khóa nội bộ, stack trace và mọi trạng thái trung gian, khả năng kiểm thử có thể tăng theo một cách nguy hiểm: người dùng bên ngoài có thêm thông tin và bề mặt tấn công không cần thiết.

Thiết kế cần giải quyết cả hai yêu cầu:

1. Người kiểm thử cần một hợp đồng đủ rõ để biết hành vi được hỗ trợ, trạng thái có thể quan sát và lỗi được biểu diễn thế nào.
2. Hệ thống cần giữ các chi tiết triển khai, dữ liệu nhạy cảm và cơ chế bảo mật trong đúng ranh giới quyền hạn.

Ví dụ, API có thể trả:

~~~text
HTTP 202 Accepted
{
  "transaction_id": "txn-test-4821",
  "status": "PROCESSING",
  "status_url": "/transactions/txn-test-4821"
}
~~~

Sau đó một API truy vấn trạng thái được phân quyền trả trạng thái hiện tại. Log và trace nội bộ dùng correlation ID để theo dõi worker và callback. Tester có thể xác minh luồng mà không cần đọc trực tiếp mọi bảng hoặc truy cập khóa bí mật.

Đó là ý nghĩa của **thiết kế cho hành vi rõ ràng mà không mở lộ chi tiết nội bộ tùy tiện**.

## 2. Testability, encapsulation và hợp đồng hành vi

### 2.1. Khả năng kiểm thử là gì?

**Testability (khả năng kiểm thử)** là mức độ một hệ thống, thành phần hoặc yêu cầu cho phép thiết lập điều kiện, thực hiện phép thử, quan sát kết quả và xác định sai khác một cách có hiệu quả.

Một hệ thống có testability tốt thường cho phép:

- Tạo hoặc chọn trạng thái ban đầu cần thiết.
- Cung cấp đầu vào và cấu hình có kiểm soát.
- Kích hoạt hành vi qua giao diện phù hợp.
- Quan sát kết quả và side effect quan trọng.
- Phân biệt các trạng thái thành công, thất bại và đang xử lý.
- Tái hiện test với dữ liệu và phiên bản xác định.
- Cô lập test khỏi phụ thuộc không liên quan.
- Thu thập bằng chứng để điều tra lỗi.
- Khôi phục trạng thái sau khi thực thi.

Testability không chỉ là việc code có dễ viết unit test hay không. Nó còn phụ thuộc đặc tả, kiến trúc, giao diện, dữ liệu, môi trường, quyền và khả năng vận hành.

### 2.2. Encapsulation là gì?

**Encapsulation (tính đóng gói)** là nguyên tắc giữ trạng thái và chi tiết triển khai bên trong một thành phần, chỉ cho bên ngoài truy cập qua giao diện được thiết kế rõ.

Ví dụ, một OrderService có thể lưu đơn trong nhiều bảng, dùng cache, phát event và gọi inventory service. Người gọi không cần biết tên từng bảng hoặc thứ tự câu lệnh database. Họ cần một hợp đồng nghiệp vụ rõ:

- Yêu cầu tạo đơn cần những dữ liệu nào.
- Điều kiện nào được chấp nhận.
- Khi nào đơn được coi là đã tạo.
- Mã đơn và trạng thái nào được trả về.
- Lỗi nghiệp vụ nào có thể xảy ra.
- Người gọi được phép xem hoặc thay đổi đơn nào.

Đóng gói giúp giảm phụ thuộc giữa các thành phần và cho phép thay đổi implementation mà không phá vỡ caller.

### 2.3. Hợp đồng hành vi (behavior contract)

Hợp đồng hành vi mô tả cách một thành phần tương tác với bên ngoài:

- Đầu vào hợp lệ và không hợp lệ.
- Tiền điều kiện và quyền cần có.
- Kết quả quan sát được.
- Trạng thái và chuyển trạng thái.
- Lỗi và mã lỗi.
- Side effect được cam kết.
- Tính nhất quán và thời điểm hoàn tất.
- Giới hạn, timeout và quy tắc retry.
- Những hành vi không được phép.

Hợp đồng có thể được thể hiện bằng API specification, acceptance criteria, interface, event schema, tài liệu nghiệp vụ hoặc test contract.

### 2.4. Testability không đồng nghĩa công khai nội bộ

| Cần làm rõ để kiểm thử | Thường không cần công khai cho caller |
| --- | --- |
| Trạng thái nghiệp vụ như PENDING, PAID, REJECTED | Tên bảng và cấu trúc index nội bộ |
| Mã lỗi ổn định theo hợp đồng | Stack trace và đường dẫn file source |
| ID tham chiếu của giao dịch | Khóa bí mật, token nội bộ và credential |
| Quy tắc quyền truy cập | Cách lưu hash hoặc cấu trúc secret |
| Event nghiệp vụ được cam kết | Tên class, method private và thứ tự helper nội bộ |
| Thời điểm hoặc điều kiện hoàn tất | Cấu hình hạ tầng nhạy cảm |
| Correlation ID có thể dùng để hỗ trợ | Nội dung log chứa dữ liệu cá nhân không cần thiết |

Điểm quan trọng là phân biệt **khả năng quan sát có chủ đích** với **phơi bày implementation**. Người kiểm thử cần đủ bằng chứng để xác minh hợp đồng, không cần mọi chi tiết bên trong.

## 3. Xác định ranh giới hành vi cần kiểm thử

### 3.1. Bắt đầu từ góc nhìn người gọi

Với mỗi thành phần, hãy xác định người gọi là ai:

- Người dùng cuối qua giao diện.
- Client qua API.
- Một service khác.
- Worker hoặc message consumer.
- Quản trị viên.
- Tester hoặc công cụ vận hành.

Mỗi nhóm có quyền và nhu cầu quan sát khác nhau. Không nên cung cấp cùng một mức chi tiết cho tất cả caller.

Ví dụ:
- Khách hàng có thể xem trạng thái đơn và mã đơn.
- Nhân viên hỗ trợ có thể xem thêm lịch sử xử lý theo quyền.
- Tester có thể dùng sandbox hoặc fixture trong môi trường được phép.
- Developer có thể xem trace nội bộ theo quyền kỹ thuật.
- Không ai ngoài cơ chế quản lý secret được đọc khóa thanh toán.

### 3.2. Xác định hành vi công khai

Mô tả hành vi bằng ngôn ngữ nghiệp vụ thay vì cấu trúc code.

Không rõ:
> Hàm A gọi B rồi cập nhật trường x trong bảng y.

Rõ hơn:
> Khi đơn hợp lệ được xác nhận, hệ thống tạo đơn ở trạng thái PENDING_PAYMENT và trả về mã đơn duy nhất. Nếu tồn kho không đủ, hệ thống từ chối tạo đơn và không giữ hàng.

Cách mô tả này cho phép implementation thay đổi trong khi test vẫn xác minh được hành vi.

### 3.3. Xác định ranh giới sở hữu trạng thái

Cần biết thành phần nào chịu trách nhiệm cho trạng thái:

- Order service sở hữu trạng thái đơn.
- Payment service sở hữu trạng thái giao dịch.
- Inventory service sở hữu số lượng và reservation.
- Identity service sở hữu tài khoản và credential.

Một test không nên suy ra trạng thái của toàn hệ thống từ một trường ở một dịch vụ. Khi trạng thái trải qua nhiều bounded context, cần hợp đồng truy vấn hoặc sự kiện để quan sát kết quả.

### 3.4. Xác định điều gì là chi tiết nội bộ

Những nội dung thường nên được giữ bên trong:
- Cách chia class và module.
- Tên hàm private.
- Cấu trúc bảng có thể thay đổi.
- Chiến lược cache cụ thể.
- Số lần gọi helper nội bộ.
- Thuật toán chọn worker.
- Chi tiết retry giữa các tầng nếu không thuộc hợp đồng.
- Cấu hình mạng hoặc credential.

Nếu test cần truy cập trực tiếp các chi tiết này để xác minh hành vi người dùng, có thể ranh giới quan sát đang được thiết kế chưa tốt.

## 4. Làm rõ đầu vào, đầu ra và trạng thái

### 4.1. Đầu vào có schema rõ

Một giao diện dễ kiểm thử cần xác định:
- Trường bắt buộc và tùy chọn.
- Kiểu dữ liệu.
- Đơn vị và định dạng.
- Miền giá trị.
- Quy tắc null/empty.
- Quy tắc mặc định.
- Quy tắc chuẩn hóa.
- Điều kiện quyền và tenant.

Ví dụ API tạo đơn:

~~~text
CreateOrderRequest:
    customer_id: identifier
    items:
        - product_id: identifier
          quantity: positive_integer
    currency: supported_currency
    idempotency_key: opaque_identifier
~~~

Schema rõ giúp tester tạo dữ liệu hợp lệ và không hợp lệ có chủ đích. Nếu API chấp nhận trường không rõ kiểu hoặc tự suy đoán giá trị mặc định, kết quả có thể khó dự đoán.

### 4.2. Đầu ra có ngữ nghĩa

Response nên phân biệt:
- Yêu cầu đã hoàn tất.
- Yêu cầu đã được tiếp nhận nhưng còn xử lý.
- Yêu cầu bị từ chối do quy tắc nghiệp vụ.
- Yêu cầu thất bại do lỗi kỹ thuật.
- Kết quả chưa xác định.

Ví dụ:

| Trạng thái | Ý nghĩa | Điều người gọi có thể làm |
| --- | --- | --- |
| CREATED | Đơn đã được tạo theo hợp đồng | Truy vấn đơn hoặc tiếp tục luồng |
| PROCESSING | Tác vụ đã tiếp nhận và đang xử lý | Theo dõi trạng thái |
| REJECTED | Không đáp ứng điều kiện nghiệp vụ | Sửa dữ liệu hoặc dừng |
| FAILED | Có lỗi được xác định trong xử lý | Xử lý lỗi theo hợp đồng |
| UNKNOWN | Chưa xác định được kết quả cuối | Đối soát trước khi retry |

Không dùng một response “success” chung cho cả tiếp nhận request và hoàn tất nghiệp vụ nếu caller cần phân biệt hai thời điểm.

### 4.3. Trạng thái phải có quy tắc chuyển đổi

Mô hình trạng thái rõ giúp test xác định:
- Trạng thái nào có thể bắt đầu.
- Sự kiện nào được phép chuyển trạng thái.
- Chuyển đổi nào bị từ chối.
- Trạng thái cuối nào có thể quan sát.
- Những side effect nào đi kèm.

Ví dụ:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING: Tiếp nhận xử lý
    PROCESSING --> PAID: Xác nhận thành công
    PROCESSING --> REJECTED: Gateway từ chối
    PROCESSING --> UNKNOWN: Mất kết quả xác nhận
    UNKNOWN --> PAID: Đối soát thành công
    UNKNOWN --> REJECTED: Đối soát từ chối
~~~

Các trạng thái và chuyển đổi là ví dụ. Hệ thống thật cần định nghĩa rõ trạng thái nào công khai, ai được truy vấn và điều kiện chuyển đổi nào được phép.

### 4.4. Lỗi có thể phân loại và xử lý

Một lỗi dễ kiểm thử nên có:
- Mã lỗi ổn định.
- Phân loại lỗi nghiệp vụ hay kỹ thuật.
- Trường hoặc tài nguyên liên quan nếu an toàn.
- Hướng xử lý hoặc khả năng retry nếu phù hợp.
- Correlation/reference ID để hỗ trợ điều tra.

Ví dụ:

~~~text
{
  "error": {
    "code": "INSUFFICIENT_INVENTORY",
    "message": "Không đủ số lượng sản phẩm",
    "reference_id": "req-8f21"
  }
}
~~~

Không trả stack trace, câu truy vấn, đường dẫn nội bộ, token hoặc dữ liệu cá nhân trong response cho caller thông thường.

## 5. Quan sát có chủ đích: đủ bằng chứng ở đúng ranh giới

Testability cần observability. Hệ thống phải cho phép xác định điều gì đã xảy ra, khi nào và với đối tượng nào.

### 5.1. Response hoặc kết quả trực tiếp

Đối với thao tác đồng bộ, response thường là kênh quan sát đầu tiên:
- Mã trạng thái.
- Mã tài nguyên.
- Trạng thái nghiệp vụ.
- Dữ liệu kết quả.
- Mã lỗi.
- Reference ID.

Response nên chỉ chứa dữ liệu caller được phép biết. Nếu cần thêm thông tin chẩn đoán, dùng kênh nội bộ có phân quyền.

### 5.2. API truy vấn trạng thái

Với tác vụ bất đồng bộ, cung cấp một cách truy vấn trạng thái theo ID hoặc reference được phân quyền.

Ví dụ:

~~~text
GET /transactions/{transaction_id}

Response:
{
  "transaction_id": "txn-test-4821",
  "status": "PAID",
  "updated_at": "2026-12-14T10:15:30Z"
}
~~~

API truy vấn trạng thái giúp test tránh phải đọc database trực tiếp. Nó cũng tạo một hợp đồng có thể dùng cho client và hệ thống tích hợp.

Cần bảo đảm:
- Caller chỉ đọc được tài nguyên thuộc phạm vi quyền.
- Trạng thái có ngữ nghĩa rõ.
- Cập nhật cuối cùng có giới hạn thời gian hoặc SLA nếu yêu cầu.
- Không trả các trường nội bộ không cần thiết.

### 5.3. Domain event

Event nghiệp vụ có thể biểu diễn sự kiện có ý nghĩa:
- OrderCreated.
- PaymentAuthorized.
- PaymentRejected.
- ShipmentDispatched.
- AccountLocked.

Event schema nên định nghĩa:
- Event type và version.
- Entity ID.
- Occurred time.
- Correlation/causation ID nếu cần.
- Payload thuộc hợp đồng.
- Quy tắc duplicate và ordering.
- Quyền và phạm vi dữ liệu.

Không đưa secret hoặc dữ liệu cá nhân không cần thiết vào event. Event cũng không nên phơi bày tên bảng hoặc cấu trúc private của service.

### 5.4. Log có cấu trúc

Log hữu ích khi được tổ chức theo trường có thể lọc:
- Timestamp.
- Service và version.
- Severity.
- Request/correlation ID.
- Operation.
- Outcome.
- Error code.
- Duration.
- Resource reference đã được kiểm soát.

Log không nên chứa:
- Password.
- Access token.
- Secret.
- Toàn bộ thông tin thẻ.
- Nội dung cá nhân không cần thiết.
- Payload nhạy cảm không được phép lưu.

Log nội bộ có thể giàu thông tin hơn response công khai, nhưng vẫn cần phân quyền, masking, retention và audit.

### 5.5. Metric và trace

**Metric** giúp quan sát xu hướng và số liệu tổng hợp:
- Số request.
- Tỷ lệ lỗi.
- Độ trễ.
- Số job đang chờ.
- Tỷ lệ retry.
- Số giao dịch ở trạng thái bất thường.

**Distributed trace** giúp theo dõi một request qua nhiều service. Correlation ID hoặc trace ID giúp liên kết các bước mà không cần công khai toàn bộ implementation cho caller.

Metric không nên dùng ID cá nhân làm label có cardinality cao. Trace và log cần xử lý dữ liệu nhạy cảm trước khi lưu hoặc chia sẻ.

### 5.6. Audit trail

Audit trail ghi nhận những thay đổi cần truy vết:
- Ai thực hiện.
- Hành động gì.
- Đối tượng nào.
- Thời điểm nào.
- Kết quả ra sao.
- Nguồn yêu cầu hoặc reference liên quan.

Audit phù hợp với hành vi nhạy cảm như thay đổi quyền, phê duyệt, hoàn tiền và quản trị. Audit không nhất thiết là API công khai; người xem phải có quyền phù hợp.

## 6. Thiết kế test seam mà không phá vỡ encapsulation

**Test seam** là ranh giới cho phép test thay thế, điều khiển hoặc quan sát một phụ thuộc mà không cần sửa trực tiếp logic nội bộ của thành phần.

### 6.1. Interface và dependency inversion

Thay vì để business logic khởi tạo trực tiếp client cụ thể, có thể phụ thuộc vào một interface mô tả hành vi cần thiết.

~~~text
PaymentService
      |
      v
PaymentGatewayPort
      |
      +---- RealGatewayAdapter
      |
      +---- SandboxGatewayAdapter
      |
      +---- FakeGatewayForTest
~~~

Trong production, ứng dụng dùng adapter thật. Trong test, có thể inject fake hoặc mock. Business logic không cần biết thư viện HTTP hoặc SDK cụ thể.

Lợi ích:
- Cô lập phụ thuộc.
- Test lỗi và timeout có kiểm soát.
- Không cần gọi hệ thống ngoài trong unit test.
- Có thể thay nhà cung cấp mà ít ảnh hưởng logic nghiệp vụ.

Không nên tạo interface cho mọi class chỉ để tăng số lượng abstraction. Interface nên đại diện cho ranh giới hoặc khả năng có lý do thay thế, kiểm soát hay quản lý riêng.

### 6.2. Dependency injection

Dependency injection đưa phụ thuộc từ bên ngoài vào thành phần thay vì thành phần tự tạo phụ thuộc ẩn.

Ví dụ:

~~~text
OrderService(
    repository,
    inventory_port,
    clock,
    event_publisher
)
~~~

Test có thể inject:
- Fake repository.
- Inventory stub.
- Fixed clock.
- In-memory event publisher.

Cách này giúp kiểm soát đầu vào và side effect. Trong production, composition root chịu trách nhiệm cung cấp implementation thật.

Không nên để API công khai cho người dùng cuối tùy ý truyền implementation hoặc cấu hình nội bộ. Injection là cơ chế ở ranh giới xây dựng ứng dụng, cần được bảo vệ bởi kiến trúc và quyền triển khai.

### 6.3. Adapter cho dịch vụ ngoài

Đặt logic tích hợp trong adapter giúp:
- Chuẩn hóa response nhà cung cấp.
- Ánh xạ lỗi ngoài thành lỗi nội bộ ổn định.
- Thay sandbox hoặc fake trong test.
- Giữ business logic không phụ thuộc SDK cụ thể.
- Quan sát request/response đã được làm sạch.

Test adapter cần xác minh mapping với contract hoặc sandbox; unit test business service có thể dùng fake port.

### 6.4. Pure function và logic xác định

Logic thuần (pure function) nhận đầu vào và trả kết quả mà không phụ thuộc trạng thái toàn cục hoặc side effect.

Ví dụ:

~~~text
calculate_discount(subtotal, rate, maximum_discount)
    -> discount_amount
~~~

Hàm thuần dễ kiểm thử vì:
- Đầu vào rõ.
- Kết quả xác định.
- Không cần database hoặc network.
- Có thể tham số hóa nhiều giá trị.
- Dễ kiểm tra giá trị biên.

Đặt logic tính toán thuần ở nơi phù hợp giúp tách quy tắc khỏi I/O. Tuy nhiên, không phải mọi nghiệp vụ đều có thể hoặc cần chuyển thành pure function.

## 7. Làm cho thời gian, ngẫu nhiên và ID có thể kiểm soát

### 7.1. Clock abstraction

Code gọi trực tiếp đồng hồ hệ thống có thể làm test hết hạn, lịch hoặc retry khó tái lập.

Có thể cung cấp một Clock interface:
- Production clock đọc thời gian hệ thống.
- Test clock trả một thời điểm cố định hoặc cho phép tiến thời gian có kiểm soát.

Ví dụ:

~~~text
service = SubscriptionService(clock = fixed_clock("2026-12-14T10:00:00Z"))

result = service.is_expired(subscription_with_expiry_at_10_00)

assert result == true
~~~

Test không phải chờ thời gian thực. Đồng thời, expected result có thể được kiểm tra tại đúng mốc biên.

### 7.2. Randomness và seed

Nếu hệ thống dùng random để tạo mã hoặc chọn biến thể:
- Cho phép inject random source ở lớp phù hợp.
- Ghi seed khi test generator tạo dữ liệu.
- Dùng deterministic source trong test.
- Không hard-code random behavior vào production chỉ để test.
- Không làm giảm entropy hoặc tính an toàn của token thật.

Random seed trong test giúp tái hiện kết quả; nó không được dùng thay cơ chế sinh token bảo mật trong production.

### 7.3. ID và correlation

ID ngẫu nhiên có thể khiến report khó đọc và khó truy vết. Có thể:
- Inject ID generator trong unit test.
- Dùng prefix theo test run.
- Ghi ID thực tế vào test report.
- Dùng correlation ID để liên kết request, event và log.

Không nên công khai thuật toán tạo ID hoặc thông tin có thể giúp đoán ID nhạy cảm. ID công khai cần có chính sách chống enumeration và authorization phù hợp.

## 8. Thiết kế khả năng chuẩn bị và khôi phục trạng thái

### 8.1. Test cần tạo trạng thái như thế nào?

Có thể hỗ trợ bằng:
- API nghiệp vụ.
- Factory hoặc fixture.
- Seed data.
- Sandbox.
- Snapshot môi trường test.
- Công cụ setup nội bộ có quyền giới hạn.

Nên ưu tiên con đường nghiệp vụ khi mục tiêu là kiểm tra cả quy trình tạo trạng thái. Nếu trạng thái chỉ là tiền điều kiện, fixture được kiểm soát có thể tiết kiệm thời gian.

### 8.2. Cơ chế setup không phải backdoor

Một endpoint chỉ để test tạo user ADMIN hoặc chuyển đơn trực tiếp sang PAID có thể bỏ qua quy tắc nghiệp vụ và tạo lỗ hổng nếu bị triển khai nhầm.

Nếu cần công cụ hỗ trợ test:
- Chỉ bật trong môi trường được phép.
- Xác thực và phân quyền riêng.
- Giới hạn tenant và tài nguyên.
- Ghi audit.
- Không cho phép gọi từ public network nếu không cần.
- Có allowlist thao tác.
- Không truy cập production.
- Có version và owner.
- Có cơ chế vô hiệu hóa rõ ràng.

Công cụ test nên giúp tạo dữ liệu hợp lệ hoặc mô phỏng dependency, không biến thành con đường vượt qua kiểm soát sản phẩm.

### 8.3. Reset và cleanup có phạm vi

Testability tăng khi test có thể khôi phục dữ liệu. Nhưng reset toàn bộ môi trường dùng chung có thể phá dữ liệu của nhóm khác.

Nên:
- Gắn owner/test run ID.
- Dùng namespace riêng.
- Dọn đúng tài nguyên thuộc test.
- Có cleanup idempotent.
- Kiểm tra trạng thái sau cleanup.
- Chặn reset trên production bằng policy kỹ thuật.

### 8.4. Fixture và trạng thái bất biến

Dữ liệu nền dùng chung nên ổn định hoặc chỉ đọc. Dữ liệu thay đổi nên được tạo riêng cho test hoặc worker.

Một fixture tốt ghi rõ:
- Phiên bản.
- Trạng thái và quan hệ.
- Chủ sở hữu.
- Cách reset.
- Những trường được phép thay đổi.

## 9. Thiết kế cho hệ thống bất đồng bộ và phân tán

### 9.1. Trạng thái trung gian có thể quan sát

Một request có thể được tiếp nhận trước khi hoàn tất. Hệ thống cần phân biệt:
- Accepted.
- Queued.
- Processing.
- Completed.
- Rejected.
- Failed.
- Unknown hoặc cần đối soát.

Nếu API luôn trả 200 với nội dung “thành công” dù worker chưa xử lý, test khó xác minh trạng thái cuối.

### 9.2. Correlation và causation ID

Correlation ID liên kết các log/trace thuộc cùng một luồng. Causation ID có thể chỉ ra sự kiện hoặc request đã gây ra sự kiện tiếp theo.

Các ID này giúp:
- Theo dõi request qua nhiều service.
- Xác định worker đã nhận message nào.
- Liên kết callback với giao dịch.
- Điều tra duplicate và retry.
- Thu thập bằng chứng mà không cần mở cấu trúc nội bộ.

ID cần được xử lý như metadata, không thay thế authorization. Biết transaction ID không có nghĩa người gọi được quyền xem transaction.

### 9.3. Idempotency và retry có thể kiểm chứng

Với thao tác có side effect, hợp đồng nên định nghĩa:
- Key nhận diện thao tác logic.
- Phạm vi duy nhất của key.
- Thời hạn lưu key.
- Hành vi khi gửi lại cùng key.
- Hành vi khi payload khác nhưng key giống.
- Cách truy vấn kết quả nếu response bị mất.

Test có thể xác minh một thao tác logic không tạo side effect trùng bằng trạng thái và reference có thể quan sát.

### 9.4. Event schema ổn định

Consumer và producer cần hiểu:
- Event type.
- Schema version.
- Payload fields.
- Ordering/duplicate semantics.
- Error handling.
- Retention và replay policy.

Không cần công khai tên class hoặc bảng nội bộ. Event nên mô tả sự kiện nghiệp vụ có ý nghĩa, đủ ổn định để tích hợp và kiểm thử.

### 9.5. Đồng bộ hóa test thay vì sleep

Không nên buộc test chờ một khoảng thời gian cố định rồi đoán worker đã hoàn tất. Hãy dùng:
- Poll trạng thái với timeout rõ.
- Await completion token.
- Test harness có synchronization point.
- Event notification.
- Condition-based wait.

Cách này giảm flaky và làm rõ điều kiện hoàn tất.

## 10. Lỗi và chẩn đoán có thể sử dụng

### 10.1. Mã lỗi ổn định

Mã lỗi nên đại diện cho ý nghĩa hợp đồng, không phải exception nội bộ.

Ví dụ:
- INVALID_REQUEST.
- INSUFFICIENT_INVENTORY.
- PAYMENT_DECLINED.
- RESOURCE_NOT_FOUND.
- ACCESS_DENIED.
- RATE_LIMITED.

Implementation có thể đổi từ thư viện này sang thư viện khác nhưng mã lỗi công khai vẫn giữ ngữ nghĩa nếu contract không đổi.

### 10.2. Phân biệt lỗi nghiệp vụ và lỗi kỹ thuật

Lỗi nghiệp vụ:
- Không đủ tồn kho.
- Không đủ hạn mức.
- Tài khoản không đủ quyền.
- Trạng thái không cho phép thao tác.

Lỗi kỹ thuật:
- Timeout.
- Kết nối bị từ chối.
- Dependency không sẵn sàng.
- Lỗi lưu trữ.
- Worker không xử lý được.

Phân loại rõ giúp tester xác định expected result, retry và trạng thái cần quan sát.

### 10.3. Reference ID cho điều tra

Khi response trả lỗi, có thể cung cấp reference ID để nhóm hỗ trợ tìm log hoặc trace.

Reference ID không nên cho phép truy cập dữ liệu trực tiếp. Người có quyền vẫn phải qua quy trình xác thực và phân quyền.

### 10.4. Diagnostic detail theo vai trò

Có thể cung cấp mức chi tiết khác nhau:
- Người dùng: thông báo dễ hiểu và reference ID.
- Hỗ trợ: trạng thái nghiệp vụ và lịch sử theo quyền.
- Developer: trace và log nội bộ đã phân quyền.
- Tester: test report, correlation và sandbox reference.
- Security/audit: dấu vết quản trị theo quy trình.

Không đưa stack trace và secret vào response chỉ vì tester cần điều tra.

## 11. Kiểm thử khả năng kiểm thử của thiết kế

Testability không chỉ là thuộc tính cảm nhận. Có thể đánh giá thiết kế bằng các câu hỏi và phép thử.

### 11.1. Có thể tạo trạng thái cần kiểm tra không?

- Có thể tạo tài khoản ở trạng thái ACTIVE và LOCKED không?
- Có thể tạo đơn ở trạng thái PENDING và DELIVERED không?
- Có thể mô phỏng gateway timeout trước/sau side effect không?
- Có thể tạo dữ liệu biên mà không sửa trực tiếp production data không?

Nếu mọi trạng thái đều phải tạo bằng thao tác thủ công dài, test có thể chậm và khó tái lập.

### 11.2. Có thể kích hoạt hành vi qua ranh giới ổn định không?

- Có API hoặc UI được hỗ trợ?
- Có contract rõ?
- Có thể gọi chức năng mà không phụ thuộc helper private?
- Có thể thay dependency ở test boundary?

### 11.3. Có thể quan sát kết quả không?

- Có trạng thái nghiệp vụ?
- Có reference ID?
- Có mã lỗi?
- Có event hoặc audit khi cần?
- Có log/trace theo correlation?
- Có thể phân biệt xử lý trung gian và hoàn tất?

### 11.4. Có thể cô lập và khôi phục không?

- Test có dữ liệu riêng?
- Có cách cleanup?
- Có reset sandbox?
- Có thể chạy song song?
- Có thể tái lập với cùng baseline?
- Cleanup có an toàn và có kiểm chứng?

### 11.5. Có thể chẩn đoán sai khác không?

- Có đủ actual result?
- Có timestamp và build ID?
- Có thể liên kết request với log?
- Có phân biệt lỗi môi trường và lỗi sản phẩm?
- Có thể tái hiện mà không cần quyền truy cập nội bộ rộng?

## 12. Ví dụ xuyên suốt: thiết kế API đặt hàng dễ kiểm thử

### 12.1. Thiết kế chưa thuận lợi

Một API nhận request nhưng:
- Luôn trả một thông báo chung.
- Không trả order reference.
- Không có cách truy vấn trạng thái.
- Trạng thái chỉ được lưu trong database nội bộ.
- Lỗi trả stack trace khi debug nhưng không có error code ổn định.
- Worker không có correlation ID.
- Không có sandbox cho payment.
- Test phải truy cập database trực tiếp và chỉnh trường status.

Thiết kế này làm test phụ thuộc implementation, khó xác định trạng thái cuối và dễ vô tình bỏ qua quy tắc nghiệp vụ.

### 12.2. Thiết kế theo hợp đồng hành vi

API tạo đơn:

~~~text
POST /orders
Request:
{
  "items": [
    { "product_id": "P-TEST-01", "quantity": 2 }
  ],
  "idempotency_key": "ORDER-RUN-014"
}

Response:
HTTP 202
{
  "order_id": "ORD-4821",
  "status": "PENDING_PAYMENT",
  "status_url": "/orders/ORD-4821"
}
~~~

API truy vấn đơn:

~~~text
GET /orders/ORD-4821

Response:
{
  "order_id": "ORD-4821",
  "status": "PAID",
  "updated_at": "2026-12-14T10:15:30Z"
}
~~~

Các response chỉ là ví dụ minh họa. Contract thực tế cần định nghĩa quyền, schema, trạng thái, timeout và consistency.

### 12.3. Quan sát nội bộ có phân quyền

Trong khi caller chỉ thấy order ID và status:
- Log ghi correlation ID.
- Trace liên kết order service, payment adapter và worker.
- Metric ghi số đơn ở trạng thái bất thường.
- Audit ghi thay đổi trạng thái nhạy cảm.
- Test sandbox cung cấp payment reference.
- Test report liên kết build, environment và test run.

Tester có thể điều tra một luồng bằng reference ID và quyền phù hợp mà không cần công khai database schema.

### 12.4. Test cases có thể thiết kế

- Request hợp lệ tạo một order reference.
- Request lặp cùng idempotency key không tạo đơn logic trùng.
- Sản phẩm không đủ tồn kho bị từ chối theo contract.
- Payment sandbox thành công làm trạng thái đơn hội tụ về PAID.
- Payment timeout tạo trạng thái cần đối soát, không khẳng định thành công sớm.
- Caller không có quyền không đọc được đơn thuộc tenant khác.
- Correlation ID giúp liên kết request, event và worker log.
- Test cleanup dọn đúng tài nguyên thuộc run.

### 12.5. Điều gì vẫn được đóng gói?

Caller không cần biết:
- Có bao nhiêu bảng lưu đơn.
- Order service dùng ORM nào.
- Worker dùng thư viện queue nào.
- Tên private method.
- Cách cache order summary.
- Cách triển khai retry nội bộ.

Test xác minh hợp đồng; test ở cấp thấp hơn có thể kiểm tra implementation phù hợp mà không biến chi tiết private thành API công khai.

## 13. Ranh giới quan sát và bảo vệ thông tin

### 13.1. Phân loại dữ liệu trước khi công khai

Có thể chia:
- Public: dữ liệu người dùng được phép thấy.
- Internal: dữ liệu chỉ dùng trong hệ thống hoặc nhóm có quyền.
- Confidential: dữ liệu kinh doanh hoặc vận hành nhạy cảm.
- Secret: credential, key, token hoặc dữ liệu xác thực.

Mức phân loại và tên gọi tùy chính sách tổ chức. Điều quan trọng là biết dữ liệu nào được đưa vào response, event, log, metric, trace và test artifact.

### 13.2. Không dùng testability làm lý do mở quyền quá rộng

Các ví dụ không nên làm:
- Tạo endpoint production cho phép đổi trạng thái đơn tùy ý.
- Cho phép tester đọc mọi bảng bằng tài khoản admin.
- Trả token hoặc secret trong response.
- Trả stack trace cho mọi caller.
- Ghi toàn bộ payload nhạy cảm vào log.
- Tắt authorization để test dễ hơn.
- Dùng dữ liệu khách hàng thật trong fixture công khai.

Các cách này có thể giúp một test chạy nhanh nhưng làm tăng rủi ro hệ thống.

### 13.3. Test support phải có ranh giới

Nếu cần endpoint hoặc tool hỗ trợ test:
- Chỉ triển khai trong môi trường được phê duyệt.
- Tách quyền test support khỏi quyền người dùng.
- Xác thực caller.
- Giới hạn thao tác và tài nguyên.
- Ghi audit.
- Không cung cấp bypass bảo mật.
- Có kiểm tra cấu hình để không bật trong production.
- Có owner và vòng đời bảo trì.

### 13.4. Masking và dữ liệu giả lập

Log/test report nên:
- Mask email, số điện thoại hoặc định danh nếu không cần hiển thị đầy đủ.
- Không lưu password, token hoặc khóa bí mật.
- Dùng synthetic data.
- Giới hạn retention.
- Giới hạn người truy cập artifact.
- Xóa dữ liệu test theo quy trình.

Khả năng tái hiện lỗi không đòi hỏi lưu mọi dữ liệu nhạy cảm. Hãy giữ những trường đủ để xác định điều kiện và tương quan, đồng thời bảo vệ phần còn lại.

## 14. Đưa testability vào yêu cầu và tiêu chí chấp nhận

### 14.1. Yêu cầu có thể kiểm chứng

Yêu cầu mơ hồ:
> Hệ thống xử lý thanh toán nhanh và ổn định.

Yêu cầu có thể kiểm chứng hơn:
> Khi nhận yêu cầu thanh toán hợp lệ, API trả về transaction reference và trạng thái tiếp nhận. Caller có quyền có thể truy vấn trạng thái theo reference. Nếu kết quả chưa xác định do timeout, hệ thống không khẳng định giao dịch thành công trước khi có xác nhận hoặc đối soát.

Yêu cầu rõ giúp:
- Xác định test input.
- Xác định expected result.
- Xác định điểm quan sát.
- Xác định điều kiện hoàn tất.
- Xác định cách retry.

### 14.2. Testability acceptance criteria

Một tính năng có thể có tiêu chí:
- Mỗi request được gắn correlation/reference ID.
- Các trạng thái công khai được định nghĩa.
- Lỗi nghiệp vụ có mã ổn định.
- Tác vụ bất đồng bộ có cách truy vấn kết quả.
- Có sandbox cho side effect ngoài.
- Test có thể tạo dữ liệu riêng và cleanup.
- Log không chứa secret.
- Quyền truy vấn trạng thái được kiểm soát.

Không phải mọi tính năng cần tất cả tiêu chí. Chọn theo kiến trúc, rủi ro và mục tiêu kiểm thử.

### 14.3. Đưa vào Definition of Done

Trước khi hoàn thành một thay đổi, nhóm có thể kiểm tra:
- Hợp đồng đầu vào/đầu ra được cập nhật.
- Lỗi và trạng thái được định nghĩa.
- Test seam được cung cấp ở ranh giới cần thiết.
- Observability đủ để hỗ trợ vận hành và kiểm thử.
- Test data có thể tạo và dọn.
- Không lộ dữ liệu nội bộ không cần thiết.
- Có test phù hợp ở các cấp độ.

### 14.4. Review testability trong thiết kế

Reviewer có thể hỏi:
1. Tester có thể kích hoạt hành vi qua giao diện nào?
2. Expected result dựa trên contract nào?
3. Có cách quan sát trạng thái cuối không?
4. Tác vụ bất đồng bộ được xác định hoàn tất thế nào?
5. Có thể mô phỏng dependency failure không?
6. Có thể kiểm soát thời gian và random không?
7. Dữ liệu có thể reset và cô lập không?
8. Cơ chế hỗ trợ test có mở quyền quá rộng không?
9. Chi tiết nội bộ nào đang bị biến thành phụ thuộc của test?
10. Nếu implementation thay đổi, test nào cần đổi và vì sao?

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Công khai database schema để test dễ hơn | Test gắn chặt implementation, khó refactor | Cung cấp API/contract quan sát trạng thái |
| Trả toàn bộ object nội bộ trong response | Lộ dữ liệu và tạo contract không cần thiết | Chọn trường theo nhu cầu caller |
| Dùng stack trace làm error contract | Rò rỉ nội bộ, test không ổn định | Dùng error code ổn định và reference ID |
| Không có cách truy vấn tác vụ async | Test phải sleep hoặc đọc database | Cung cấp status resource hoặc completion signal |
| Hard-code clock và random | Test khó tái lập | Inject clock/random source ở đúng ranh giới |
| Tạo endpoint test bypass quyền | Tạo lỗ hổng nếu triển khai sai | Sandbox/tool có auth, scope và audit |
| Dùng admin account cho mọi test | Không kiểm tra đúng authorization | Tạo danh tính theo vai trò và tenant |
| Mock toàn bộ hệ thống | Không xác minh hợp đồng tích hợp thật | Kết hợp unit, contract và integration test |
| Quan sát mọi helper private | Test brittle khi refactor | Quan sát hành vi ở boundary có ý nghĩa |
| Không có correlation ID | Khó theo dõi request qua nhiều service | Gắn ID tương quan và giữ trace có phân quyền |
| Log toàn bộ payload | Lộ secret và dữ liệu cá nhân | Structured logging, masking và data minimization |
| Cleanup toàn môi trường dùng chung | Ảnh hưởng nhóm khác | Namespace và cleanup theo owner/test run |
| Không định nghĩa lỗi và trạng thái | Expected result mơ hồ | Chuẩn hóa contract và state model |
| Testability chỉ được xem xét cuối dự án | Phải thêm hook tạm và sửa kiến trúc tốn kém | Đưa tiêu chí vào requirement/design review |

## 16. Bài thực hành: thiết kế một API có thể kiểm thử nhưng vẫn giữ kín nội bộ

### Bối cảnh

Một dịch vụ quản lý hồ sơ cho phép người dùng gửi hồ sơ, theo dõi trạng thái và nhận quyết định phê duyệt. Quy trình có các thành phần:

- API tiếp nhận hồ sơ.
- Database lưu hồ sơ.
- Worker kiểm tra dữ liệu.
- Dịch vụ xác minh danh tính bên ngoài.
- Người duyệt ra quyết định.
- Notification service gửi thông báo.

Quy tắc giả định:
- Hồ sơ hợp lệ được tiếp nhận với reference ID.
- Trạng thái ban đầu là SUBMITTED.
- Worker có thể chuyển sang UNDER_REVIEW.
- Kết quả cuối có thể là APPROVED hoặc REJECTED.
- Người dùng chỉ xem hồ sơ thuộc tài khoản của mình.
- Dữ liệu xác minh danh tính là nhạy cảm.

### Nhiệm vụ

1. Xác định hợp đồng API cần có để test gửi hồ sơ.
2. Đề xuất trạng thái và cách truy vấn trạng thái bất đồng bộ.
3. Chọn thông tin cần có trong response công khai.
4. Đề xuất log, trace, event hoặc audit để điều tra luồng.
5. Thiết kế test seam để thay dịch vụ xác minh danh tính.
6. Xác định cách kiểm soát thời gian hoặc worker khi test.
7. Nêu cơ chế setup/cleanup cho hồ sơ test.
8. Chỉ ra thông tin nội bộ hoặc nhạy cảm không nên công khai.
9. Thiết kế test quyền truy cập giữa hai người dùng.
10. Viết một bộ testability acceptance criteria ngắn.

### Gợi ý phân tích

**1. Hợp đồng tiếp nhận**

- Request schema và trường bắt buộc.
- Response reference ID.
- Trạng thái SUBMITTED.
- Mã lỗi validation ổn định.
- Quyền sở hữu hồ sơ.

**2. Trạng thái bất đồng bộ**

Cung cấp API truy vấn theo reference có authorization. Trạng thái công khai có thể gồm SUBMITTED, UNDER_REVIEW, APPROVED và REJECTED; định nghĩa rõ chuyển đổi và thời điểm cập nhật.

**3. Response công khai**

Chỉ trả reference, status, thời điểm và thông tin người dùng được phép xem. Không trả nội dung xác minh nội bộ, score chống gian lận hoặc credential của nhà cung cấp.

**4. Quan sát**

- Correlation ID xuyên API và worker.
- Trace giữa service.
- Audit cho quyết định phê duyệt.
- Event có schema version.
- Log đã mask dữ liệu nhạy cảm.

**5. Test seam**

Định nghĩa identity verification port; inject adapter thật trong production và fake/mock trong unit/component test. Có contract test cho adapter với sandbox.

**6. Kiểm soát worker**

Dùng test queue hoặc synchronization point; cho phép chờ trạng thái bằng polling có timeout. Không sleep cố định hoặc truy cập private queue internals từ mọi test.

**7. Setup/cleanup**

Tạo user và hồ sơ riêng theo test run ID; seed dữ liệu giả lập; cleanup hồ sơ, message và file theo owner. Không xóa dữ liệu người dùng khác.

**8. Thông tin cần giữ kín**

- Token, secret và credential.
- Tài liệu định danh thật.
- Kết quả kiểm tra rủi ro nội bộ.
- Stack trace.
- Cấu trúc database.
- Chi tiết private algorithm.

**9. Kiểm tra quyền**

User A tạo hồ sơ A; User B tạo hồ sơ B. User A truy vấn hồ sơ B phải nhận từ chối theo contract, và test xác minh không lộ nội dung hồ sơ.

**10. Acceptance criteria**

- API trả reference và trạng thái theo schema.
- Trạng thái bất đồng bộ truy vấn được bởi chủ sở hữu hợp lệ.
- Lỗi validation có mã ổn định.
- Có correlation ID để hỗ trợ điều tra.
- Dependency có thể được thay thế trong test.
- Dữ liệu test có thể tạo, cô lập và cleanup.
- Không có secret hoặc dữ liệu nhạy cảm không cần thiết trong response/log.
- Có test chứng minh quyền truy cập theo chủ sở hữu.

## 17. Tự kiểm tra kiến thức

**Câu 1.** Testability có yêu cầu công khai toàn bộ chi tiết nội bộ không?

**Đáp án:** Không. Testability cần hành vi và kết quả có thể kiểm chứng ở ranh giới phù hợp. Chi tiết implementation, secret và dữ liệu nhạy cảm vẫn cần được đóng gói và bảo vệ.

**Câu 2.** Behavior contract giúp kiểm thử như thế nào?

**Đáp án:** Nó định nghĩa đầu vào, kết quả, trạng thái, lỗi, quyền và side effect để tester có thể thiết kế expected result ổn định mà không phụ thuộc tên class hoặc bảng nội bộ.

**Câu 3.** Vì sao API truy vấn trạng thái hữu ích với tác vụ bất đồng bộ?

**Đáp án:** Vì response tiếp nhận không đồng nghĩa tác vụ đã hoàn tất. API trạng thái cung cấp một điểm quan sát có hợp đồng để xác định tiến trình và kết quả cuối.

**Câu 4.** Test seam là gì?

**Đáp án:** Là ranh giới cho phép test thay thế, điều khiển hoặc quan sát phụ thuộc mà không phải sửa trực tiếp logic nội bộ của thành phần.

**Câu 5.** Dependency injection hỗ trợ testability thế nào?

**Đáp án:** Nó đưa phụ thuộc từ bên ngoài vào thành phần, giúp test inject fake, mock hoặc clock kiểm soát được thay cho dependency thật.

**Câu 6.** Có nên trả stack trace trong API response để tester dễ debug không?

**Đáp án:** Không. Response nên dùng mã lỗi ổn định và reference ID. Chi tiết chẩn đoán cần nằm trong kênh nội bộ có phân quyền.

**Câu 7.** Vì sao không nên dùng endpoint test để chuyển đơn production sang PAID tùy ý?

**Đáp án:** Nó có thể bỏ qua quy tắc nghiệp vụ và tạo đường vượt quyền. Công cụ hỗ trợ test phải giới hạn môi trường, quyền, phạm vi và có audit.

**Câu 8.** Correlation ID có thay thế authorization không?

**Đáp án:** Không. Correlation ID chỉ hỗ trợ liên kết request/log/trace; biết ID không đồng nghĩa được quyền xem tài nguyên.

**Câu 9.** Vì sao không nên kiểm tra mọi private method từ test bên ngoài?

**Đáp án:** Vì test sẽ gắn chặt vào implementation và dễ fail khi refactor dù hành vi công khai không đổi. Nên kiểm tra hợp đồng ở ranh giới phù hợp.

**Câu 10.** Một thiết kế có thể được xem là dễ kiểm thử khi nào?

**Đáp án:** Khi có thể thiết lập trạng thái, kích hoạt hành vi, quan sát kết quả, cô lập dependency, tái lập test và chẩn đoán sai khác bằng cơ chế có quyền và phạm vi rõ.

## 18. Tổng kết

Thiết kế cho hành vi rõ ràng mà không mở lộ chi tiết nội bộ tùy tiện là cân bằng giữa testability và encapsulation:

- Hợp đồng hành vi phải mô tả đầu vào, đầu ra, trạng thái, lỗi, quyền và side effect theo ngôn ngữ nghiệp vụ.
- Caller cần quan sát những gì được cam kết; không cần biết tên bảng, private method, cấu trúc cache hoặc secret.
- Response, status resource, domain event, log, metric, trace và audit là các kênh quan sát khác nhau; mỗi kênh cần đúng người xem và đúng dữ liệu.
- Test seam, interface, adapter và dependency injection giúp thay thế dependency mà không làm business logic phụ thuộc hệ thống ngoài.
- Clock, random source và ID generator có thể được kiểm soát ở ranh giới phù hợp để test tái lập.
- API truy vấn trạng thái, correlation ID, idempotency và synchronization point giúp kiểm thử hệ thống bất đồng bộ.
- Setup, fixture, sandbox và cleanup cần có phạm vi, quyền, owner và vòng đời rõ ràng.
- Test support không được trở thành backdoor; không mở quyền admin, endpoint tùy ý hoặc dữ liệu nhạy cảm chỉ để test thuận tiện.
- Testability cần được xem xét từ yêu cầu và thiết kế, không đợi đến khi automation gặp khó khăn.
- Test xác minh hành vi công khai; test ở tầng thấp có thể kiểm tra implementation mà vẫn tránh biến chi tiết private thành hợp đồng bên ngoài.

**Nguyên tắc thực hành:** hãy công khai đúng điều người gọi cần biết để sử dụng và xác minh hành vi; cung cấp cho tester các điểm quan sát và thay thế dependency có kiểm soát; giữ trạng thái, dữ liệu nhạy cảm và chi tiết triển khai trong ranh giới được bảo vệ. Một thiết kế tốt làm cho hành vi dễ kiểm chứng mà không buộc hệ thống phải phơi bày cách nó được xây dựng.
