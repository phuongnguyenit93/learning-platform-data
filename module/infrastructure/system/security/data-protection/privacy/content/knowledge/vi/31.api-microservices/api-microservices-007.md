# Dữ liệu trong event và message

Khi chuyển từ một ứng dụng đơn khối sang **API và microservices**, dữ liệu cá nhân thường không còn nằm trong một cơ sở dữ liệu hoặc đi qua một API duy nhất. Một hành động như đặt hàng có thể tạo sự kiện để dịch vụ kho, vận chuyển, thanh toán, chăm sóc khách hàng và phân tích cùng xử lý. Nếu gửi nguyên hồ sơ khách hàng trong mỗi sự kiện, dữ liệu có thể bị nhân bản vào hàng đợi, hệ thống ghi log, vùng lưu tạm, dead-letter queue và các dịch vụ vốn không cần biết danh tính người mua.

Bài học **“Dữ liệu trong event và message”** thuộc module **SECURITY_DATA_PROTECTION_PRIVACY** tập trung vào cách thiết kế, truyền, lưu trữ và xóa dữ liệu trong giao tiếp bất đồng bộ. Mục tiêu là áp dụng **Privacy by Design** xuyên suốt vòng đời dữ liệu: xác định mục đích, tối thiểu hóa thông tin, kiểm soát người nhận, thông báo minh bạch, bảo vệ quyền của chủ thể dữ liệu, quản lý thời hạn lưu và đánh giá tác động khi có rủi ro đáng kể.

Sau bài học, người học có thể:

- Nhận diện dữ liệu cá nhân trong **payload, metadata, header, khóa định tuyến và log** của event/message.
- Thiết kế hợp đồng sự kiện cho phép dịch vụ tiêu thụ hoàn thành công việc với dữ liệu tối thiểu.
- Phân biệt việc **thông báo sự kiện**, **chuyển trạng thái dữ liệu** và **truy vấn thông tin theo quyền**.
- Kiểm soát rủi ro từ broker, phân quyền topic, retry, replay, dead-letter queue, backup và quan sát hệ thống.
- Thiết kế việc lưu giữ, xóa, sửa và đáp ứng yêu cầu của chủ thể trong kiến trúc có nhiều bản sao dữ liệu.
- Kiểm thử hợp đồng dữ liệu và thực thi quyền riêng tư khi thay đổi schema hoặc thêm consumer.

## 1. Event và message khác nhau như thế nào?

Trong hệ thống bất đồng bộ, **message** là đơn vị thông tin được đưa qua một kênh truyền hoặc broker. **Event** mô tả một việc đã xảy ra trong miền nghiệp vụ, chẳng hạn “đơn hàng được thanh toán”. Một message có thể mang event, command hoặc thông báo kỹ thuật. Phân biệt này giúp quyết định ai cần nhận dữ liệu và họ được phép làm gì.

| Khái niệm | Ví dụ | Câu hỏi quyền riêng tư |
| --- | --- | --- |
| **Domain event** | OrderPaid: đơn hàng đã được thanh toán | Consumer nào thật sự cần biết đơn hàng đã thanh toán? |
| **Command** | ReserveInventory: yêu cầu giữ hàng | Có thể gửi mã hàng và số lượng mà không gửi danh tính khách không? |
| **Integration event** | Thông báo trạng thái cho các dịch vụ khác | Những trường nào bắt buộc trong hợp đồng liên dịch vụ? |
| **Event notification** | OrderReadyForDispatch kèm mã tham chiếu | Consumer có thể lấy thêm dữ liệu theo quyền khi cần không? |
| **Event-carried state transfer** | Bản sao trạng thái đơn hàng đi cùng sự kiện | Có đang sao chép email, số điện thoại và địa chỉ sang quá nhiều nơi không? |
| **Event log / event sourcing** | Lưu chuỗi sự kiện để tái tạo trạng thái | Việc lưu lâu dài ảnh hưởng thế nào tới sửa/xóa dữ liệu và truy cập về sau? |

**Event-driven** không mặc định an toàn hoặc kém an toàn hơn API đồng bộ. Rủi ro tăng khi một sự kiện được phát theo kiểu *fan-out* cho nhiều consumer và tồn tại trong nhiều bản sao. Nhưng thiết kế đúng cũng có thể giảm sự phụ thuộc vào dữ liệu thô và giới hạn quyền đọc của từng dịch vụ.

### Ví dụ một luồng đặt hàng

~~~mermaid
flowchart LR
    A[Order Service] -->|OrderPaid| B[(Message Broker)]
    B --> C[Warehouse Service]
    B --> D[Shipping Service]
    B --> E[Analytics Service]
    D --> F[Shipping API có phân quyền]
    A --> G[(Kho đơn hàng gốc)]
    F --> G
~~~

Nếu OrderPaid chứa tên, email, địa chỉ đầy đủ và thông tin thanh toán, tất cả consumer trong hình có thể nhận dữ liệu không cần thiết. Thay vào đó, hệ thống có thể phát **tham chiếu đơn hàng và trạng thái tối thiểu**, cho dịch vụ giao hàng lấy địa chỉ qua API chuyên trách sau khi được xác thực và ủy quyền. Dịch vụ kho chỉ cần mã sản phẩm, số lượng; dịch vụ phân tích có thể nhận thông tin tổng hợp hoặc sự kiện đã giảm chi tiết theo mục đích đã đánh giá.

## 2. Dữ liệu nhạy cảm không chỉ nằm trong payload

Một event thường có **envelope**: loại sự kiện, ID, phiên bản schema, thời điểm, nguồn phát, correlation ID, routing key và phần dữ liệu nghiệp vụ. Thông tin cá nhân có thể xuất hiện ở bất kỳ phần nào.

| Vị trí | Ví dụ dễ bị bỏ qua | Hậu quả và cách giảm rủi ro |
| --- | --- | --- |
| Payload | Email, số điện thoại, địa chỉ giao hàng, ghi chú khách, dữ liệu sức khỏe | Consumer không liên quan nhận thông tin riêng tư; chỉ đưa trường cần thiết theo mục đích |
| Header / message attributes | Authorization header, customer email, token truy cập | Header thường được log và chuyển tiếp; không gắn bí mật xác thực hoặc PII không cần thiết |
| Topic / queue / routing key | customer.email, số giấy tờ, mã hồ sơ nhạy cảm | Tên và khóa có thể hiện trong dashboard, log, metrics; dùng tên nghiệp vụ và ID không tiết lộ nội dung |
| Partition key | User ID ổn định, định danh thiết bị | Hỗ trợ liên kết nhiều hoạt động; cân nhắc phạm vi ổn định và quyền truy cập |
| Correlation / trace ID | Mã có thể truy đến người hoặc nhiều giao dịch | Hữu ích vận hành nhưng có thể làm khóa liên kết; giới hạn chia sẻ và thời hạn lưu |
| Error và dead-letter queue | Bản sao toàn bộ message thất bại | Dữ liệu có thể tồn tại lâu hơn queue chính; đặt retention và quyền chặt chẽ |
| Logging, tracing, telemetry | Payload mẫu, object được serialize, stack trace, exception | Redact trước khi gửi sang hệ thống quan sát hoặc đối tác |
| Snapshot, replay, backup | Trạng thái cũ hoặc sự kiện lịch sử | Dữ liệu đã sửa/xóa có thể quay lại nếu phát lại không kiểm soát |

**Dữ liệu giả danh vẫn có thể là dữ liệu cá nhân.** Một customer_ref không có tên nhưng có thể tra về hồ sơ gốc hoặc liên kết toàn bộ lịch sử mua hàng vẫn cần kiểm soát mục đích, bảo mật và thời hạn. Mã băm email có tính ổn định cũng không mặc nhiên trở thành dữ liệu ẩn danh.

## 3. Thiết kế dữ liệu sự kiện theo mục đích của consumer

Trước khi định nghĩa schema, hãy trả lời: **ai tạo sự kiện, ai sẽ nhận, quyết định nào cần được thực hiện và trường dữ liệu nào thực sự phục vụ quyết định đó?** Một sơ đồ dữ liệu có thể hợp lý cho dịch vụ vận chuyển nhưng dư thừa đối với dịch vụ phân tích.

### 3.1. Ví dụ thiết kế chưa tốt

Sự kiện sau được gửi lên một topic mà nhiều dịch vụ cùng đăng ký:

~~~json
{
  "event_type": "OrderPaid",
  "order_id": "order-demo-2048",
  "customer": {
    "name": "KHACH_HANG_GIA_LAP",
    "email": "buyer@example.invalid",
    "phone": "000-555-0142",
    "shipping_address": "DIA_CHI_GIA_LAP"
  },
  "payment_card": "CARD_DATA_MOCK",
  "items": [{"sku": "SKU-01", "quantity": 2}],
  "total": 450000,
  "internal_note": "GHI_CHU_RIENG_TU_GIA_LAP"
}
~~~

Đây là **dữ liệu giả lập**, không sử dụng dữ liệu cá nhân thật. Dù có mã hóa trên đường truyền, sự kiện vẫn sao chép quá nhiều dữ liệu: dịch vụ kho chỉ cần SKU và số lượng, dịch vụ phân tích không cần địa chỉ hay thông tin liên hệ, còn thông tin thẻ thanh toán không thuộc nhiệm vụ của các consumer này.

### 3.2. Tách sự kiện và quyền lấy thông tin

Một thiết kế gọn hơn cho sự kiện phục vụ kho:

~~~json
{
  "event_id": "evt-4bd2",
  "event_type": "OrderPaid",
  "schema_version": 1,
  "occurred_at": "2026-11-30T03:00:00Z",
  "order_ref": "order-demo-2048",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ]
}
~~~

Tùy ranh giới nghiệp vụ, có thể dùng **topic riêng** như fulfillment.order-paid và cấp cho dịch vụ kho, thay vì một topic công khai cho mọi consumer. Nếu dịch vụ vận chuyển thực sự cần địa chỉ, nó có thể dùng một API nội bộ với quyền **đọc địa chỉ của đơn hàng đang xử lý**, kiểm soát mục đích, thời hạn, giới hạn trường và ghi nhận truy cập. Không gửi địa chỉ đầy đủ cho mọi consumer để “tiện về sau”.

**Lưu ý:** order_ref vẫn có thể liên kết với một người. Nó chỉ **giảm thông tin được phơi lộ**, không chứng minh rằng toàn bộ sự kiện đã ẩn danh. Nếu SKU hoặc thời điểm trong một bối cảnh đặc biệt có thể tiết lộ sở thích hoặc tình trạng nhạy cảm, vẫn cần đánh giá riêng.

### 3.3. Chọn mô hình chia sẻ

| Mô hình | Ưu điểm | Rủi ro / điều kiện áp dụng |
| --- | --- | --- |
| **Notification + reference**: thông báo sự kiện và tham chiếu | Payload nhỏ, hạn chế nhân bản PII, có thể kiểm tra quyền tại API | Consumer phụ thuộc API để lấy dữ liệu; cần quản lý availability, rate limit, độ mới của dữ liệu |
| **Event-carried state**: mang dữ liệu nghiệp vụ cần dùng | Consumer có thể xử lý độc lập, ít call đồng bộ | Phải giới hạn field, audience, retention; dữ liệu bị sao chép nhiều nơi |
| **Topic theo mục đích / audience** | Consumer chỉ đọc những sự kiện phù hợp | Cần phân quyền, quản lý thêm topic và tránh phát bản sao dư thừa |
| **Derived event**: sự kiện đã biến đổi/tổng hợp | Giảm độ nhạy cho phân tích, giảm phụ thuộc dữ liệu gốc | Phải đánh giá nguy cơ liên kết và suy luận, đặc biệt với nhóm nhỏ |

Không có một mô hình tối ưu cho mọi hệ thống. Hãy ưu tiên phương án **ít dữ liệu và ít bên nhận nhất** mà vẫn đáp ứng yêu cầu vận hành được chứng minh.

## 4. Hợp đồng dữ liệu: schema, phân loại và quyền sử dụng

Đối với mỗi event, hợp đồng nên thể hiện **cả cấu trúc và giới hạn sử dụng**:

1. **Tên, phiên bản, owner:** mô tả chính xác sự kiện biểu thị điều gì và đội chịu trách nhiệm.
2. **Mục đích và consumer được phép:** chức năng nào dùng event, không để quyền subscribe mở rộng tùy tiện.
3. **Danh mục trường:** tên, kiểu, bắt buộc/tùy chọn, phân loại nhạy cảm, cách tạo, giá trị ví dụ an toàn.
4. **Quy tắc tối thiểu hóa:** trường nào phải loại, tổng hợp, che hoặc token hóa trước khi publish.
5. **Thời hạn và nơi lưu:** retention trên broker, consumer store, log, DLQ, bản sao, backup.
6. **Thay đổi và thu hồi:** schema evolution, xử lý field mới, thông báo thay đổi và kiểm thử người nhận.
7. **Yêu cầu quyền riêng tư:** sửa/xóa dữ liệu nguồn, xác định bản sao tại downstream, xử lý yêu cầu của chủ thể.

Một schema dùng danh sách trường được phép có thể ngăn một thay đổi lập trình vô ý gửi nguyên object khách hàng. Ví dụ **JSON Schema (minh họa)**:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderPaidForFulfillmentV1",
  "type": "object",
  "required": [
    "event_id",
    "event_type",
    "schema_version",
    "occurred_at",
    "order_ref",
    "items"
  ],
  "additionalProperties": false,
  "properties": {
    "event_id": {"type": "string", "minLength": 1},
    "event_type": {"const": "OrderPaid"},
    "schema_version": {"const": 1},
    "occurred_at": {"type": "string", "format": "date-time"},
    "order_ref": {"type": "string", "minLength": 1},
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "quantity"],
        "additionalProperties": false,
        "properties": {
          "sku": {"type": "string"},
          "quantity": {"type": "integer", "minimum": 1}
        }
      }
    }
  }
}
~~~

Vì đặt additionalProperties thành false ở cả lớp ngoài và mỗi item, các trường ngoài hợp đồng như email hoặc address sẽ bị từ chối khi **trình xác thực schema thực sự được chạy**. Một số thư viện JSON Schema không tự kiểm tra định dạng date-time nếu chưa bật format validation; phải kiểm thử cấu hình công cụ đang dùng. Schema chỉ ngăn trường ngoài danh sách, **không tự ngăn việc nhét PII vào trường chuỗi đã được phép**, chẳng hạn gắn email vào order_ref. Cần bổ sung quy tắc nghiệp vụ và kiểm thử theo giá trị.

### Thay đổi schema an toàn

Một quy tắc chung là **không tự thêm field nhạy cảm vào một event đã được subscribe rộng**. Ngay cả khi về mặt kỹ thuật thay đổi tương thích ngược, consumer cũ có thể tự động ghi log hoặc lưu trường mới. Trước khi bổ sung, cần xác nhận mục đích, phân loại, audience, retention và kiểm thử hợp đồng với tất cả người nhận hiện tại.

Nếu phải thay đổi đáng kể, cân nhắc một loại event hoặc topic riêng, có quyền và thời hạn phù hợp. Việc đổi phiên bản không làm mất trách nhiệm với những bản sao phiên bản cũ còn nằm trong broker hoặc kho consumer.

## 5. Quyền truy cập và bảo mật từ producer đến consumer

**Mã hóa khi truyền và khi lưu là cần thiết theo mô hình rủi ro, nhưng không thay thế kiểm soát người nhận.** Một consumer hợp lệ có quyền giải mã vẫn có thể xử lý dữ liệu vượt quá nhu cầu nếu được subscribe quá rộng.

Các lớp kiểm soát cần phối hợp:

| Lớp | Biện pháp | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Producer | Chỉ publish event đã được kiểm tra schema và field | Serialize nguyên domain object hoặc gắn PII vào header |
| Kết nối broker | TLS, xác thực workload, quản lý chứng chỉ/credential | Kết nối hoặc client không được bảo vệ đúng cấu hình |
| Broker/topic/queue | ACL theo producer và consumer, tách topic theo mục đích, quyền tối thiểu | Dịch vụ analytics đọc được dữ liệu giao hàng hoặc thanh toán |
| Message storage | Mã hóa khi lưu, quản lý khóa và sao lưu | Bản sao/snapshot hoặc tài khoản vận hành có quyền rộng |
| Consumer | Kiểm tra quyền cho dữ liệu tham chiếu, chỉ lưu field cần, phân quyền kho riêng | Consumer ghi full payload vào cơ sở dữ liệu hoặc log |
| Kết nối bên thứ ba | Hợp đồng chia sẻ, đánh giá nhà cung cấp, giới hạn trường | Dữ liệu được chuyển tiếp đến nhiều nơi ngoài phạm vi đã thông báo |
| Quan sát hệ thống | Redaction và giới hạn dữ liệu log, trace, metric | Hệ thống monitor trở thành bản sao PII truy cập rộng |

Với thông tin đặc biệt nhạy cảm, có thể cần **mã hóa cấp ứng dụng/cấp trường** và cấp quyền giải mã cho consumer cụ thể. Điều này làm tăng độ phức tạp quản lý khóa, vòng đời khóa, sửa lỗi và khôi phục. Không nên chia sẻ khóa giải mã cho tất cả dịch vụ rồi coi đó là phân quyền.

### Vì sao một topic chung dễ gây rò rỉ?

Giả sử topic customer.events ban đầu chỉ chứa cập nhật trạng thái đăng ký. Sau một tháng, đội sản phẩm thêm email và ghi chú chăm sóc khách hàng vào payload. Mọi dịch vụ đã có quyền subscribe đều có thể nhận trường mới mà không cần thay quyền. Kiểu **mở rộng dữ liệu ngoài ý định** này cần được ngăn bằng việc phân loại trường và review consumer, không chỉ bằng review schema về mặt cú pháp.

## 6. Vòng đời bất đồng bộ: retry, replay, DLQ và backup

Hệ thống message thường ưu tiên giao hàng đáng tin cậy, có thể cho phép **at-least-once delivery**, lưu lịch sử hoặc phát lại. Những cơ chế hữu ích về vận hành lại tạo thách thức cho bảo vệ dữ liệu.

### 6.1. Retry và bản sao

Một message có thể được gửi nhiều lần do timeout hoặc lỗi xác nhận. Consumer nên xử lý **idempotent** theo event_id hoặc khóa nghiệp vụ phù hợp để tránh tạo nhiều bản sao hồ sơ. Nhưng idempotency key cũng có thể trở thành định danh liên kết, vì vậy cần giới hạn người đọc và thời hạn lưu.

Không đưa toàn bộ payload cá nhân vào log để kiểm tra retry. Có thể ghi event_id, event_type, trạng thái, mã lỗi đã được làm sạch và số lần thử; dùng công cụ xem payload đặc quyền khi thật sự cần.

### 6.2. Dead-letter queue (DLQ)

DLQ thường chứa **bản sao nguyên message thất bại**, đôi khi kèm exception, header và thông tin định tuyến. Vì vậy:

- Đặt quyền truy cập DLQ hẹp hơn hoặc tối thiểu tương đương topic chính; giới hạn người vận hành được đọc nội dung.
- Định nghĩa thời hạn lưu cụ thể, chính sách xóa và đường chuyển tiếp an toàn.
- Redact dữ liệu nhạy cảm khỏi metadata bổ sung; tránh ghi raw stack trace có nguyên payload.
- Khi replay DLQ, kiểm tra lại quyền, mục đích, schema và hiệu lực của dữ liệu; không mặc định dữ liệu cũ vẫn được phép xử lý.

### 6.3. Replay và event sourcing

Replay giúp phục hồi trạng thái sau sự cố, nhưng cũng có thể **khôi phục dữ liệu đã được chỉnh sửa hoặc xóa** nếu không quản lý các sự kiện thay đổi/quyền riêng tư về sau. Event sourcing lưu lịch sử lâu dài có yêu cầu kiến trúc đặc biệt: cân nhắc không đưa PII trực tiếp vào event store bất biến, tách dữ liệu có thể xóa khỏi event tham chiếu, hoặc sử dụng biện pháp quản lý vòng đời và khóa phù hợp.

**Tombstone/compaction không phải phép xóa tức thì mọi bản sao.** Một marker xóa có thể làm dữ liệu biến mất khỏi trạng thái logic hoặc khỏi bản compact sau này, nhưng bản ghi vẫn có thể tồn tại trong log cũ, replica, backup, consumer store hay file xuất. Phải xác nhận cơ chế của broker và thực tế dữ liệu ở từng tầng.

### 6.4. Retention và sao lưu

Retention của topic, DLQ, ứng dụng tiêu thụ, cache, log và backup có thể khác nhau. Việc đổi thời hạn lưu trên topic hôm nay không tự động xóa các bản sao từng được xuất hoặc sao lưu. Cần có **bảng kiểm kê vị trí và vòng đời dữ liệu** với chủ sở hữu rõ ràng.

| Vị trí dữ liệu | Quyết định cần thiết |
| --- | --- |
| Topic/queue chính | Giữ message bao lâu là đủ cho nhu cầu giao nhận và replay? |
| DLQ/retry queue | Thời hạn điều tra lỗi, quyền truy cập và xóa sau xử lý? |
| Kho consumer | Có thật sự cần lưu riêng payload không, hay chỉ lưu kết quả tối thiểu? |
| Event store | Giới hạn trường và cách xử lý dữ liệu cần sửa/xóa trong lịch sử? |
| Trace/log | Có vô tình ghi raw payload, header, exception hoặc định danh lâu dài? |
| Backup và snapshot | Thời hạn hết hạn, quyền khôi phục, cách kiểm soát dữ liệu sau restore? |
| Báo cáo/export | Có thể xóa/cập nhật bản sao, thu hồi quyền và thông báo cho bên nhận không? |

**Hủy khóa mã hóa (crypto-erasure)** có thể làm một phần dữ liệu mã hóa không còn giải mã được nếu được thiết kế đúng với khóa riêng biệt và bản sao/khóa đều được kiểm soát; không được mặc định việc xóa một khóa chung tương đương xóa dữ liệu cá nhân ở mọi nơi.

## 7. Quyền của chủ thể dữ liệu trong hệ thống nhiều consumer

Khi một người yêu cầu truy cập, chỉnh sửa hoặc xóa dữ liệu theo quyền được áp dụng, producer không thể chỉ xử lý cơ sở dữ liệu của mình rồi coi yêu cầu đã hoàn thành. Phải biết **những dịch vụ nào đã nhận, giữ hoặc phát sinh dữ liệu liên quan**.

Quy trình gợi ý:

1. **Lập bản đồ:** từ hồ sơ nguồn xác định event và consumer đã/đang nhận dữ liệu cá nhân; bao gồm đường xuất bên thứ ba.
2. **Xác minh yêu cầu và phạm vi quyền:** kiểm tra tư cách chủ thể, phạm vi xử lý, nghĩa vụ giữ dữ liệu và trường hợp ngoại lệ theo quy định áp dụng.
3. **Phát lệnh xử lý có kiểm soát:** cập nhật/xóa ở nguồn và gửi yêu cầu tới consumer được phép; bảo vệ định danh tham chiếu trong message.
4. **Xác nhận kết quả:** mỗi consumer có trách nhiệm xử lý và báo trạng thái; retries, idempotency và giám sát các bước lỗi.
5. **Xử lý bản sao và lưu trữ:** xác định log, cache, export, DLQ, backup, cùng giới hạn kỹ thuật và lịch xóa theo chính sách áp dụng.
6. **Ghi nhận bằng chứng tối thiểu:** lưu mã yêu cầu, tác vụ, thời điểm, kết quả mà không nhân bản thêm dữ liệu nhạy cảm.

~~~mermaid
sequenceDiagram
    participant R as Quy trình quyền riêng tư
    participant O as Order Service
    participant B as Broker
    participant S as Shipping Service
    participant A as Analytics Service
    R->>O: Yêu cầu xử lý theo định danh đã xác minh
    O->>O: Kiểm tra phạm vi và cập nhật dữ liệu nguồn
    O->>B: PrivacyActionRequested (tham chiếu tối thiểu)
    B-->>S: Sự kiện tác vụ theo quyền
    B-->>A: Sự kiện tác vụ theo quyền
    S-->>R: Kết quả xử lý
    A-->>R: Kết quả xử lý
    R->>R: Đối soát và lưu dấu vết tối thiểu
~~~

Trong triển khai thực tế, **một message yêu cầu xóa không chứng minh consumer đã xóa**. Cần theo dõi xác nhận, lỗi, quá hạn và cơ chế khắc phục. Việc xóa dữ liệu gốc khỏi một bảng cũng không loại trừ việc hệ thống phân tích có thể nhận dạng người từ lịch sử sự kiện lưu ở nơi khác.

Nếu dữ liệu từng được cung cấp cho đối tác, việc thông báo hoặc phối hợp xử lý tùy thuộc vai trò của các bên, cơ sở pháp lý, hợp đồng và yêu cầu áp dụng. Tránh khẳng định quyền xóa luôn tuyệt đối hoặc một nút lệnh có thể xóa ngay mọi backup.

## 8. Gắn Privacy by Design vào luồng publish

Thiết kế API và event là cơ hội thực thi **data minimization** từ đầu, thay vì đợi một công cụ DLP tìm dữ liệu thừa sau khi đã lan sang nhiều hệ thống.

### 8.1. Không serialize nguyên domain object

Thói quen nguy hiểm là chuyển nguyên đối tượng database hoặc request thành JSON. Khi thêm cột mới vào cơ sở dữ liệu, event có thể vô tình chứa trường nhạy cảm mà không ai duyệt.

Ví dụ **Python minh họa** tạo sự kiện từ danh sách trường cho phép:

~~~python
from datetime import datetime, timezone
from uuid import uuid4


def build_order_paid_for_warehouse(order: dict) -> dict:
    """Chỉ tạo dữ liệu được hợp đồng event cho phép."""
    items = [
        {
            "sku": item["sku"],
            "quantity": int(item["quantity"])
        }
        for item in order["items"]
    ]
    if not items or any(item["quantity"] < 1 for item in items):
        raise ValueError("Invalid order item quantity")

    return {
        "event_id": str(uuid4()),
        "event_type": "OrderPaid",
        "schema_version": 1,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "order_ref": order["id"],
        "items": items,
    }


def test_order_paid_does_not_include_contact_details():
    order = {
        "id": "order-demo-2048",
        "items": [{"sku": "SKU-01", "quantity": 2}],
        "customer_email": "privacy-canary@example.invalid",
        "phone": "000-555-0142",
        "shipping_address": "PRIVATE_CANARY_ADDRESS"
    }

    event = build_order_paid_for_warehouse(order)

    assert set(event) == {
        "event_id", "event_type", "schema_version",
        "occurred_at", "order_ref", "items"
    }
    assert "customer_email" not in event
    assert "phone" not in event
    assert "shipping_address" not in event
~~~

Ví dụ này cho thấy phép ánh xạ field có kiểm soát. Trong sản phẩm thực tế, cần kết hợp **xác thực JSON Schema**, loại bỏ dữ liệu không hợp lệ, ràng buộc nghiệp vụ và quyền publish. Nếu bản thân order["id"] chứa email hoặc định danh nhạy cảm, mã trên vẫn có thể gửi dữ liệu ngoài ý muốn. Không thể dựa duy nhất vào tên trường.

### 8.2. Hạn chế xuất dữ liệu trong logging

Nên ghi loại sự kiện, event ID, dịch vụ, kết quả xử lý và số lần retry khi phù hợp, thay vì ghi toàn bộ message. Với lỗi, không in raw payload vào exception hoặc trace. Nếu cần xem nội dung để điều tra, áp dụng kiểm soát truy cập đặc quyền, audit và thời hạn rất hạn chế.

**Không đưa bí mật vào header, URL, routing key hay metric labels** vì các trường này thường được nhân bản rộng trong hệ thống quan sát. Correlation ID cũng cần được tạo và quản lý sao cho không trở thành định danh cá nhân không giới hạn thời gian.

### 8.3. Giảm lượng dữ liệu do analytics nhận

Analytics có thể cần số đơn hàng theo ngày, vùng và loại sản phẩm thay vì nhận mỗi đơn hàng gắn với một người. Có thể xử lý thống kê trong miền dữ liệu được cấp quyền, sau đó xuất **chỉ số tổng hợp** với độ hạt phù hợp. Phải xem xét nhóm nhỏ, bảng chồng lấn và nguy cơ suy diễn trước khi chia sẻ rộng; dữ liệu tổng hợp không tự động đồng nghĩa ẩn danh.

### 8.4. Bảo đảm phát sự kiện nhất quán

Với nghiệp vụ quan trọng, một **transactional outbox** có thể giúp ghi trạng thái thay đổi và bản ghi event cùng một giao dịch cơ sở dữ liệu, rồi chuyển phát bằng worker sau đó. Pattern này hỗ trợ tính nhất quán khi có lỗi mạng, nhưng **không tự bảo đảm quyền riêng tư**: bảng outbox cũng phải có dữ liệu tối thiểu, quyền truy cập, mã hóa và retention. Consumer vẫn cần idempotency vì có thể nhận sự kiện lặp.

## 9. Mô hình rủi ro: ai có thể đọc dữ liệu và bằng cách nào?

Khi đánh giá tác động quyền riêng tư, hãy xem cả người truy cập gián tiếp:

- **Nhà phát triển/vận hành:** có quyền vào console broker, topic, tracing, backup hoặc replay hay không? Có thể nhìn payload thật không?
- **Consumer mới:** có được subscribe các event cũ rộng hơn mục đích ban đầu không? Có cơ chế xét duyệt và audit?
- **Nhà cung cấp dịch vụ:** broker cloud, hệ thống quan sát, nền tảng phân tích có nhận nội dung hay metadata có thể liên kết không?
- **Người không được phép:** có thể đoán topic, chiếm credential hoặc dùng tài khoản nội bộ quyền quá rộng để truy cập không?
- **Người xem báo cáo:** có thể nối event ID hoặc các thuộc tính hiếm để nhận dạng chủ thể không?

Các kịch bản cần xem xét:

| Kịch bản | Nguyên nhân | Hướng giảm thiểu |
| --- | --- | --- |
| Consumer phân tích nhận địa chỉ giao hàng | Topic chia sẻ quá rộng, producer gửi nguyên order | Topic theo mục đích, schema allowlist, phân quyền subscribe |
| Email xuất hiện trong trace khi message lỗi | Exception ghi raw payload | Redact tại nguồn, kiểm thử log/tracing và hạn chế quyền |
| Đơn hàng đã xóa vẫn xuất hiện khi replay | Lịch sử giữ bản ghi PII và consumer không áp dụng trạng thái xóa mới nhất | Thiết kế lifecycle, điều phối sửa/xóa, kiểm tra đường replay |
| DLQ lưu thông tin quá hạn | Không đặt retention hoặc quyền đọc mặc định quá rộng | TTL chính sách, ACL riêng, giám sát dữ liệu tồn |
| Event field mới lộ thông tin sức khỏe | Schema change chỉ qua kiểm tra kỹ thuật | Phân loại field, review privacy, kiểm thử contract và người nhận |
| Phân tích tạo hồ sơ cá nhân không dự kiến | ID ổn định nối nhiều nguồn sự kiện | Giới hạn mục đích, quyền truy cập, giảm độ chi tiết và thời hạn liên kết |

Một event có thể an toàn khi chỉ chia sẻ trong hai dịch vụ được phân quyền nhưng rủi ro cao nếu xuất ra data lake hoặc mở subscribe cho tất cả đội. Đánh giá phải gắn với **phạm vi người nhận và dữ liệu phụ trợ họ có thể truy cập**.

## 10. Kiểm thử dữ liệu trong event và message

Kiểm thử theo **trạng thái hệ thống thực sự**, không chỉ theo kiểu dữ liệu. Các ca kiểm tra nên có dữ liệu **giả lập/canary**, không đưa thông tin thật vào môi trường kiểm thử không được phê duyệt.

| Mã test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| EVT-01 | Producer publish OrderPaid từ hồ sơ thử có email/địa chỉ | Chỉ xuất field trong hợp đồng, không lộ canary riêng tư |
| EVT-02 | Thêm trường contact_phone vào model nguồn | Event cũ không tự xuất trường mới; schema/contract test phát hiện thay đổi không phê duyệt |
| EVT-03 | Consumer không có quyền subscribe topic | Broker từ chối; quyền không mở rộng do cấu hình mặc định |
| EVT-04 | Gửi event thất bại để kích hoạt retry | Log và trace không chứa raw payload/secret; idempotency ngăn xử lý lặp sai |
| EVT-05 | Đẩy message lỗi vào DLQ | ACL, TTL, metadata và chức năng replay được kiểm soát |
| EVT-06 | Consumer vận chuyển dùng order_ref lấy địa chỉ | API kiểm tra quyền và mục đích, chỉ trả trường cần thiết |
| EVT-07 | Nhận yêu cầu xóa/chỉnh sửa dữ liệu | Consumer theo dõi kết quả; không hồi sinh dữ liệu qua replay thông thường |
| EVT-08 | Tạo bản export phân tích | Không có dữ liệu cá nhân ở mức bản ghi khi không cần thiết; đánh giá nhóm nhỏ |
| EVT-09 | Thay đổi schema và thêm consumer | Có review mục đích, dữ liệu, quyền và retention; hợp đồng không phát tán PII vô ý |
| EVT-10 | Khôi phục bản backup rồi chạy consumer | Chính sách xóa/quyền hiện hành được áp dụng; phát hiện bản sao ngoài thời hạn |
| EVT-11 | Gửi event tới dịch vụ giám sát | Không truyền nội dung nhạy cảm qua tag, header, attribute, URL |
| EVT-12 | Vô hiệu hóa credential consumer cũ | Dịch vụ cũ không tiếp tục đọc event hoặc lấy PII qua API |

### Quy trình kiểm thử một đường sự kiện

1. **Tạo dữ liệu giả:** dùng email thuộc miền .invalid, chuỗi riêng tư có dấu CANARY và order ID không trùng người thật.
2. **Quan sát producer:** xác nhận field theo allowlist và metadata của message không chứa canary.
3. **Xác nhận broker:** phân quyền, kết nối và retention đúng chính sách; kiểm tra quyền với vai trò trái phép.
4. **Quan sát consumer:** dữ liệu chỉ đi đến những dịch vụ được phép; phần dữ liệu được lưu phù hợp mục đích.
5. **Kích hoạt lỗi có kiểm soát:** kiểm tra retry, DLQ, log, trace và khả năng replay.
6. **Thử vòng đời:** cập nhật hoặc xóa dữ liệu giả trong luồng được phê duyệt; xác nhận nguồn, consumer và bản sao theo lịch xử lý.
7. **Ghi bằng chứng tối thiểu:** mã sự kiện, môi trường, service, loại thông tin bị lộ, nơi xuất hiện, expected/actual và quyền đọc bằng chứng.

Với một phép thử không phát hiện canary, kết luận đúng là **“chưa tìm thấy rò rỉ trong các điểm và đường xử lý đã kiểm tra”**. Không thể suy ra toàn bộ dữ liệu trong hệ thống được ẩn danh hoặc không thể bị lộ.

## 11. Ví dụ xử lý tình huống thực tế

**Bối cảnh:** dịch vụ đặt lịch khám phát sự kiện AppointmentBooked lên một topic chung cho dịch vụ thông báo, analytics và vận hành. Payload có mã bệnh nhân, ngày giờ hẹn, loại chuyên khoa, số điện thoại và ghi chú lý do khám. Dịch vụ analytics dùng sự kiện để đếm lịch hẹn mỗi ngày theo cơ sở. Producer đề xuất thêm email vào event vì “một consumer tương lai có thể cần”.

**Phân tích:**

1. Thông báo và analytics có **mục đích khác nhau**. Dịch vụ analytics chỉ cần số lịch hẹn theo ngày/cơ sở; không cần bệnh nhân, số điện thoại hay lý do khám.
2. Ghi chú lý do khám và loại chuyên khoa có thể đặc biệt nhạy cảm; fan-out dữ liệu sang nhiều consumer làm tăng số bản sao và nguy cơ tái nhận dạng.
3. Nhu cầu giả định của “consumer tương lai” chưa đủ để mở rộng mục đích thu thập hoặc phạm vi phát tán.
4. Dịch vụ thông báo có thể nhận tham chiếu cuộc hẹn, rồi lấy kênh liên hệ phù hợp qua API được phân quyền và kiểm soát theo nhu cầu hiện hành.
5. Dịch vụ analytics nên xử lý chỉ số tổng hợp, được đánh giá khả năng nhận diện từ nhóm nhỏ và các lát cắt khác.
6. Topic chứa dữ liệu nhạy cảm đã tồn tại cần được rà soát retention, consumer hiện tại, DLQ, log và quyền truy cập; chỉ sửa payload mới là chưa đủ.

**Hướng thiết kế:** tách các luồng theo mục đích, áp dụng schema allowlist và ACL, định nghĩa retention, kiểm thử canary, bổ sung quy trình sửa/xóa tại downstream. Nếu có hoạt động xử lý thuộc nhóm rủi ro cao, cần đánh giá tác động quyền riêng tư và yêu cầu pháp lý tương ứng trước khi mở rộng.

## 12. Danh sách kiểm tra trước khi phát hành

- [ ] Mỗi loại event/message có **mục đích, owner, danh sách consumer và schema** rõ ràng.
- [ ] Producer chỉ phát trường tối thiểu; không serialize nguyên request, domain object hoặc hồ sơ cá nhân.
- [ ] Payload, headers, attributes, routing/partition key và correlation ID đều được rà soát nguy cơ nhận dạng/liên kết.
- [ ] Consumer và topic được phân quyền tối thiểu; có xác thực workload, kênh truyền bảo vệ và quản lý khóa phù hợp.
- [ ] Dữ liệu nhạy cảm không được ghi vô ý vào log, trace, metrics, exception, DLQ và các kênh giám sát.
- [ ] Có thời hạn lưu và người chịu trách nhiệm đối với topic, retry, DLQ, outbox, consumer store, backup và export.
- [ ] Replay, idempotency, compaction và khôi phục được kiểm tra để không tạo bản sao trái mục đích hoặc hồi sinh dữ liệu đã xóa.
- [ ] Quy trình đáp ứng quyền của chủ thể dữ liệu có đường đến consumer và xác minh kết quả, theo quy định áp dụng.
- [ ] Thay đổi schema hoặc thêm consumer có review về mục đích, phân loại dữ liệu, chia sẻ và kiểm thử hợp đồng.
- [ ] Sử dụng canary trong phép thử end-to-end, có minh chứng đầu ra thực tế và không đưa dữ liệu thật vào báo cáo lỗi.
- [ ] Báo cáo analytics và luồng chia sẻ đối tác đã được đánh giá khả năng suy luận, phân quyền và thời hạn sử dụng.
- [ ] Có quy trình đánh giá lại khi event, dữ liệu, thời hạn lưu, nhà cung cấp hoặc phạm vi consumer thay đổi.

**Ghi nhớ:** trong kiến trúc microservices, việc bảo vệ dữ liệu cá nhân phụ thuộc vào **toàn bộ đường đi của message**, không chỉ endpoint đầu tiên hoặc khả năng mã hóa của broker. Khi event chứa đúng phần dữ liệu cần cho từng consumer, phạm vi người nhận được kiểm soát, và các bản sao có vòng đời rõ ràng, hệ thống vừa giữ được lợi ích của xử lý bất đồng bộ vừa giảm rủi ro xâm phạm quyền riêng tư.
