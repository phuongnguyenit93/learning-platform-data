# Đặt tên use case theo mục tiêu nghiệp vụ và kết quả mà tác nhân cần đạt

Trong Clean Architecture, **use case** (ca sử dụng) diễn đạt một hành vi ứng dụng phục vụ **mục tiêu có ý nghĩa đối với một tác nhân**: khách hàng yêu cầu hoàn tiền, nhân viên phê duyệt hồ sơ, kế toán khóa kỳ đối soát, hay hệ thống tự động chốt đơn quá hạn. Khi thiết kế use case, đặt tên không chỉ để code “dễ đọc”; tên là một cam kết về **ý định nghiệp vụ, ranh giới trách nhiệm và kết quả mong đợi**.

Hãy so sánh hai tên: `UpdateRefundStatus` và `ApproveRefundRequest`. Tên đầu chỉ báo có thay đổi dữ liệu, nhưng không cho biết *ai muốn làm gì, tại sao, khi nào được phép làm và thành công có nghĩa gì*. Tên sau biểu đạt hành động phê duyệt một yêu cầu hoàn tiền; nhóm phát triển có thể trao đổi với chuyên gia nghiệp vụ, viết điều kiện chấp nhận và kiểm thử chính sách dựa trên chính cụm từ đó.

Bài học thuộc chương **Use case** hướng dẫn cách đi từ **tác nhân → mục tiêu → kết quả quan sát được** đến tên use case, input/output boundary, entity, port và kiểm thử. Đây là một phần quan trọng của Clean Architecture: **Dependency Rule** giúp chính sách không phụ thuộc giao diện, database và framework; còn **ngôn ngữ đặt tên** giúp biết chính sách nào cần nằm trong lõi và tránh tái cấu trúc nhầm ý nghĩa.

## 1. Một use case thực sự biểu đạt điều gì?

Một use case mô tả **hành vi mà hệ thống cung cấp để đạt một mục tiêu nghiệp vụ cụ thể**, kể cả tiền điều kiện, luồng chính, ngoại lệ và kết quả. Trong mã nguồn Clean Architecture, thường có một **application use-case interactor** điều phối entity và các output port để thực hiện hành vi đó.

| Góc nhìn | Câu hỏi tương ứng | Ví dụ |
| --- | --- | --- |
| **Tác nhân (actor)** | Ai/cái gì khởi xướng hoặc hưởng lợi từ hành vi? | Khách hàng |
| **Mục tiêu (goal)** | Tác nhân muốn đạt được kết quả nghiệp vụ nào? | Gửi yêu cầu hoàn tiền cho đơn hàng |
| **Kích hoạt (trigger)** | Điều gì khiến use case bắt đầu? | Khách hàng bấm xác nhận gửi yêu cầu |
| **Điều kiện (preconditions)** | Phải đúng những gì để yêu cầu hợp lệ? | Đơn giao thành công, còn trong thời hạn, đúng chủ sở hữu |
| **Thành công (postconditions)** | Trạng thái nghiệp vụ nào được xác lập? | Yêu cầu hoàn tiền được ghi nhận ở trạng thái đang chờ |
| **Thất bại có ý nghĩa** | Những kết quả nào cần phân biệt? | Không đủ điều kiện, trùng yêu cầu đang hoạt động |
| **Phụ thuộc ngoài** | Hệ thống cần khả năng nào để thực hiện? | Đọc đơn hàng, lưu yêu cầu, lấy thời gian và cấp ID |

Ở ví dụ này, **“gửi yêu cầu hoàn tiền thành công” khác hoàn toàn “tiền đã về tài khoản khách hàng”**. Đặt use case tên `RefundOrder` cho hành động chỉ tiếp nhận yêu cầu sẽ gây hiểu nhầm vì tên gợi ý tiền đã được hoàn. Tên `RequestRefund` hoặc `SubmitRefundRequest` phù hợp hơn với kết quả thực tế.

### Use case không phải mọi phương thức có thể gọi

- `Order.calculateTotal()` có thể là **hành vi của entity**, không phải use case độc lập; nó chưa biểu đạt mục tiêu sử dụng hệ thống.
- `SqlOrderRepository.updateStatus()` là **cơ chế lưu trữ**, không phải mục tiêu nghiệp vụ.
- `POST /refund-requests` là **endpoint của input adapter**, không đồng nghĩa với định nghĩa use case (cùng use case có thể được gọi từ web, CLI hoặc message consumer).
- `RefundRequestApproved` là **sự kiện đã xảy ra**, không phải hành động người dùng đang yêu cầu.
- `RequestRefund.execute()` có thể là điểm vào application use case nếu nó phối hợp kiểm tra quy tắc, tạo entity và persist thông qua port.

**Tên use case nên nói về kết quả nghiệp vụ mong đợi, không phải loại file, framework, động từ HTTP hay câu SQL được sử dụng.**

## 2. Công thức tác nhân – mục tiêu – kết quả

Một cách khám phá tên hiệu quả là viết một phát biểu không có thuật ngữ kỹ thuật:

> “Khi **[tác nhân]** muốn **[mục tiêu]**, hệ thống cho phép **[hành động]** để đạt **[kết quả xác định]**, miễn là **[điều kiện]**.”

Ví dụ:

> “Khi **khách hàng** muốn được xem xét hoàn tiền cho đơn đã giao, hệ thống cho phép **gửi yêu cầu hoàn tiền** để tạo một **yêu cầu đang chờ xét duyệt**, nếu đơn thuộc khách hàng, còn trong thời hạn và chưa có yêu cầu đang hoạt động.”

Từ phát biểu đó có thể đề xuất:

- **Tên nghiệp vụ tiếng Việt:** *Gửi yêu cầu hoàn tiền*.
- **Tên use case trong code:** `RequestRefund` (hoặc `SubmitRefundRequest` nếu quy ước nhóm chọn động từ *submit*).
- **Đầu vào có nghĩa:** `orderId`, `requestedAmountCents`, `actorCustomerId` từ ngữ cảnh đã xác thực.
- **Thành công:** `REFUND_REQUEST_ACCEPTED` cùng `refundRequestId`; chưa nói khoản tiền đã được chuyển.
- **Từ chối:** `ORDER_NOT_ELIGIBLE`, `ACTIVE_REQUEST_EXISTS`, v.v., theo hợp đồng được chốt.

Ngôn ngữ nghiệp vụ có thể là tiếng Việt, trong khi tên code bằng tiếng Anh. Cần thống nhất **từng cặp thuật ngữ và kết quả**, không dịch ngẫu hứng mỗi nơi một kiểu.

### 2.1. Ai là tác nhân?

**Tác nhân chính** là bên có mục tiêu được hệ thống đáp ứng; không nhất thiết luôn là người đang mở trình duyệt. Ví dụ:

| Tác nhân | Mục tiêu | Tên use case gợi ý |
| --- | --- | --- |
| Khách hàng | Gửi yêu cầu hoàn tiền | `RequestRefund` |
| Nhân viên hỗ trợ | Xét duyệt yêu cầu hoàn tiền hợp lệ | `ApproveRefundRequest` |
| Người quản lý kho | Xác nhận hàng trả đã được nhận | `ConfirmReturnedItemReceipt` |
| Kế toán | Khóa kỳ đối soát đã hoàn tất | `CloseReconciliationPeriod` |
| Tác vụ định kỳ của hệ thống | Đóng các yêu cầu đã quá hạn | `ExpirePendingRefundRequests` |
| Hệ thống thanh toán ngoài | Cung cấp kết quả xử lý yêu cầu hoàn tiền | `RecordRefundSettlement` (qua input adapter) |

Tác nhân không tự động là class hoặc một tham số bắt buộc có tên `actor`. Chẳng hạn lịch chạy định kỳ là **trigger**; mục tiêu “đánh dấu yêu cầu quá hạn” thuộc chính sách, còn cron scheduler là cơ chế. Một cổng thanh toán có thể là **tác nhân phụ** cung cấp dữ liệu mà use case cần xử lý, không có quyền định nghĩa lại chính sách hoàn tiền.

### 2.2. Kết quả phải kiểm chứng được

Một tên tốt cần cho phép trả lời: “Sau khi use case thành công, hệ thống có gì khác đi?”.

| Tên đề xuất | Kết quả nghiệp vụ có thể kiểm chứng |
| --- | --- |
| `RequestRefund` | Một yêu cầu hoàn tiền hợp lệ được tiếp nhận ở trạng thái đang chờ |
| `ApproveRefundRequest` | Yêu cầu đã được phê duyệt theo điều kiện và quyền hạn |
| `RejectRefundRequest` | Yêu cầu bị từ chối cùng lý do thuộc danh mục cho phép |
| `InitiateRefundPayout` | Lệnh hoàn tiền đã được khởi tạo/gửi theo hợp đồng; **chưa chắc hoàn tất** |
| `RecordRefundSettlement` | Kết quả trả về từ nhà cung cấp được ghi nhận, đối soát và phản ánh đúng trạng thái |
| `GetRefundRequestStatus` | Người dùng nhận được trạng thái hiện tại; không làm thay đổi chính sách |

Không nên dùng `CompleteRefund` nếu hệ thống chỉ phát message “đề nghị hoàn tiền” rồi chờ xử lý. Một cái tên **hứa kết quả mạnh hơn hậu điều kiện thực tế** sẽ làm tài liệu, API và test lệch nhau.

## 3. Quy trình đặt tên từ phỏng vấn nghiệp vụ đến mã nguồn

### Bước 1 — Thu thập nguyên văn lời người dùng

Ghi lại câu như “Tôi muốn đổi ngày giao hàng”, “Tôi cần biết khi nào được hoàn tiền”, “Tôi có quyền duyệt yêu cầu này không?”. Chú ý **động từ và đối tượng** người nghiệp vụ sử dụng; hỏi thêm về kết quả thực tế, không vội chấp nhận tên màn hình.

Một tên chức năng có sẵn như “Trang quản lý đơn” thường chứa nhiều mục tiêu khác nhau. Không nên lấy `ManageOrders` làm một use case khổng lồ chỉ vì menu UI đặt như vậy.

### Bước 2 — Tách mục tiêu khỏi các bước thao tác

Ví dụ khách hàng muốn **yêu cầu hoàn tiền**. Họ có thể mở danh sách đơn, chọn đơn, nhập số tiền, chọn lý do và nhấn xác nhận. Các thao tác màn hình đó **không nhất thiết** tương ứng năm use case khác nhau. Chúng có thể là các bước của **một mục tiêu nghiệp vụ**.

Ngược lại, “gửi yêu cầu”, “phê duyệt” và “tiền đã hoàn” là những cột mốc nghiệp vụ có điều kiện, tác nhân và kết quả khác nhau; thường là **các use case tách biệt** hoặc ít nhất là các hành vi application tách biệt trong một workflow rõ ràng.

### Bước 3 — Xác nhận điều kiện thành công và thất bại

Hỏi chuyên gia nghiệp vụ:

1. Ai được phép thực hiện?
2. Hệ thống thay đổi trạng thái nào, trên đối tượng nào?
3. Tại thời điểm nào có thể nói hành động đã thành công?
4. Trường hợp nào phải từ chối và trạng thái khi từ chối ra sao?
5. Có tác dụng phụ nào không được phép xảy ra hai lần?
6. Nếu dịch vụ bên ngoài phản hồi chậm hoặc thất bại, trạng thái nghiệp vụ phải là gì?

Nếu hai người dùng không thống nhất được hậu điều kiện, **chưa nên chốt tên lớp**. Cần làm rõ khái niệm trước khi chọn động từ.

### Bước 4 — Chọn động từ nghiệp vụ và danh từ miền

Một quy ước thường dễ hiểu trong tiếng Anh là **Verb + Business Object**, chẳng hạn:

- `PlaceOrder` — đặt đơn hàng;
- `CancelOrder` — hủy đơn hàng;
- `ReserveInventory` — giữ tồn kho;
- `ConfirmEnrollment` — xác nhận đăng ký lớp;
- `ApproveRefundRequest` — phê duyệt yêu cầu hoàn tiền;
- `IssueInvoice` — phát hành hóa đơn.

Không phải mọi tên đều phải là một động từ đơn. `CalculateShippingQuote` hoặc `GetEligibleRefundAmount` cũng phù hợp nếu thể hiện đúng kết quả. Tránh các tiền tố chung chung như `Do...`, `Handle...`, `Process...` khi có thể thay bằng động từ miền chính xác.

### Bước 5 — Kiểm tra tên không phụ thuộc kênh và công nghệ

Hãy thử thay giao diện web bằng CLI, database SQL bằng kho tài liệu hoặc framework hiện tại bằng framework khác. Nếu mục tiêu người dùng và quy tắc không thay đổi thì **tên use case cũng nên giữ nguyên**.

Ví dụ `InsertRefundRequestIntoPostgres` không đạt tiêu chí vì bị khóa vào persistence; `RequestRefund` đạt tiêu chí vì biểu đạt hành vi miền không phụ thuộc driver.

### Bước 6 — Dùng tên nhất quán ở boundary và test

Tên use case trong code, mô tả API, tiêu đề scenario và test nên cùng nói về **một hành vi**. Điều đó không buộc chúng phải viết y hệt nhau; quan trọng là không đánh tráo nghĩa giữa “tiếp nhận yêu cầu”, “phê duyệt”, “chuyển tiền” và “hoàn tất”.

## 4. So sánh tên thiên kỹ thuật với tên theo mục tiêu nghiệp vụ

| Tên chưa tốt | Vấn đề | Tên có mục tiêu rõ hơn |
| --- | --- | --- |
| `CreateRefundRow` | Mô tả SQL insert, không mô tả hệ quả nghiệp vụ | `RequestRefund` |
| `UpdateOrderStatus` | Một status có thể bị đổi vì nhiều lý do | `CancelOrder`, `MarkOrderAsShipped` |
| `DeleteUser` | Có thể xóa tài khoản, vô hiệu hóa hay chấm dứt hợp đồng — khác nhau | `DeactivateUserAccount` khi mục tiêu là khóa quyền truy cập |
| `ManageRefund` | Quá rộng, bao gồm duyệt, từ chối, chuyển tiền | `ApproveRefundRequest`, `RejectRefundRequest` |
| `PaymentService.process()` | Không thấy kết quả và phạm vi | `InitiateRefundPayout` hoặc `CapturePayment` theo thực tế |
| `RefundControllerHandler` | Gắn tên với framework và adapter | `RequestRefund` trong application |
| `ClickConfirmButton` | Gắn với một thao tác UI, không phải mục tiêu | `ConfirmEnrollment` |
| `ValidateData` | Không biết dữ liệu hay quy tắc gì | `CheckRefundEligibility` nếu là khả năng nghiệp vụ độc lập |
| `SaveCustomer` | Có thể tạo mới hoặc thay đổi hồ sơ với luật khác nhau | `RegisterCustomer` hoặc `UpdateCustomerProfile` |
| `SendEmail` | Cơ chế, không diễn đạt kết quả chính | `NotifyCustomerOfRefundDecision` nếu thực sự là nghiệp vụ |
| `BatchJob` | Cách chạy, không phải tác vụ nghiệp vụ | `ExpirePendingRefundRequests` |
| `GetInformation` | Không chỉ rõ thông tin nhận được | `GetRefundRequestStatus` |

Đây là **gợi ý**, không phải quy tắc máy móc. Trong một ứng dụng CRUD thuần túy, `UpdateCustomerProfile` có thể đủ cụ thể; không cần đặt tên cầu kỳ nếu nghiệp vụ không có hành vi khác biệt. Nhưng khi các trường hợp **có điều kiện, quyền và hậu quả khác nhau**, tên CRUD chung sẽ che khuất sự khác biệt.

### Những động từ tưởng đồng nghĩa nhưng không giống nhau

- **Request / Submit:** đưa một đề nghị vào hệ thống; có thể chờ xét duyệt.
- **Approve / Authorize:** ra quyết định cho phép; chưa chắc công việc bên ngoài đã thực hiện.
- **Initiate / Schedule:** bắt đầu hoặc lên lịch một quá trình; có thể đang xử lý.
- **Confirm:** xác nhận một trạng thái hoặc sự thật theo tiêu chuẩn đã thống nhất.
- **Complete / Settle:** mô tả kết quả đã hoàn tất; phải có bằng chứng/hậu điều kiện tương ứng.
- **Cancel / Revoke / Delete:** kết thúc một quyền hoặc yêu cầu, thu hồi hiệu lực hoặc xóa dữ liệu; không nên hoán đổi tùy ý.

Sự khác biệt phải được định nghĩa trong **ngôn ngữ miền**. Chỉ dùng tiền tố `Approve` vì “nghe chuyên nghiệp hơn” sẽ không giúp hệ thống chính xác hơn nếu không có quy tắc phê duyệt.

## 5. Xác định độ lớn của một use case

Use case không có quy tắc “một thao tác SQL = một use case” và cũng không có quy tắc “một màn hình = một use case”. Ranh giới tốt thường theo **một kết quả nghiệp vụ có thể xác nhận** và phạm vi điều phối đủ gọn để kiểm thử.

### Trường hợp nên tách

Một quy trình hoàn tiền có thể gồm:

```mermaid
flowchart LR
    A["RequestRefund: Tiếp nhận yêu cầu"] --> P["PENDING"]
    P --> B["ApproveRefundRequest: Phê duyệt"]
    B --> C["APPROVED"]
    C --> D["InitiateRefundPayout: Bắt đầu chuyển tiền"]
    D --> E["PROCESSING"]
    E --> F["RecordRefundSettlement: Ghi nhận kết quả"]
    F --> G["COMPLETED / FAILED"]
```

Các nhánh từ chối, hủy hoặc retry được lược để tập trung vào tên và kết quả; không phải mọi yêu cầu đều đi qua từng bước trên. Dòng chảy này là **giả định minh họa**, không phải quy trình bắt buộc của mọi doanh nghiệp.

Tách sẽ có ích khi:

- **Tác nhân hoặc quyền thực hiện khác nhau:** khách yêu cầu, nhân viên phê duyệt.
- **Mốc nghiệp vụ khác nhau:** tiếp nhận, phê duyệt và hoàn tất chuyển tiền có hậu điều kiện không trùng nhau.
- **Tính nhất quán khác nhau:** ghi yêu cầu trong DB có thể nguyên tử, chuyển tiền qua cổng ngoài thường phải xử lý bất đồng bộ.
- **Tác dụng phụ và idempotency khác nhau:** tránh hai lệnh chuyển tiền nhưng cho phép truy vấn trạng thái nhiều lần.
- **Yêu cầu phát triển hoặc kiểm thử thay đổi độc lập:** chính sách đủ điều kiện hoàn tiền không nhất thiết đổi cùng API nhà cung cấp.

### Trường hợp không nên chia nhỏ

Để thực hiện `RequestRefund`, use case có thể đọc đơn, kiểm tra điều kiện, tạo `RefundRequest`, lưu và trả kết quả. Đây là **các bước nội bộ của một mục tiêu**. Không cần tạo `ReadOrderUseCase`, `ValidateOrderUseCase`, `GenerateRefundIdUseCase` rồi xâu chuỗi chúng chỉ vì muốn “mỗi bước một class”.

Use case nên gọi **entity, domain policy và output port** khi thích hợp. Một use case khác cũng cần cùng một quy tắc có thể dùng lại **domain policy hoặc domain service**, thay vì phụ thuộc vào toàn bộ interactor của use case khác và trộn kết quả/transaction.

### Khi nào truy vấn cũng là use case?

Một truy vấn như `GetRefundRequestStatus` vẫn có thể là **một mục tiêu quan sát được**: khách hàng cần biết yêu cầu đã được xử lý đến đâu. Use case truy vấn thường chỉ đọc dữ liệu và trả kết quả; không cần khởi tạo entity giàu hành vi nếu read model/port đơn giản đáp ứng được. **Clean Architecture không yêu cầu tất cả query đều phải đi qua entity mutable hoặc generic repository.**

## 6. Ví dụ xuyên suốt: “Gửi yêu cầu hoàn tiền” không có nghĩa “đã hoàn tiền”

Chọn các giả định nghiệp vụ minh họa:

- **R1:** Khách hàng chỉ được gửi yêu cầu cho **đơn hàng thuộc chính mình**; thông tin danh tính lấy từ ngữ cảnh xác thực đáng tin cậy.
- **R2:** Đơn hàng phải ở trạng thái **DELIVERED**.
- **R3:** Yêu cầu phải được gửi trong **14 × 24 giờ** tính từ thời điểm giao hàng; thời gian này là giả định của bài, không phải quy định phổ quát.
- **R4:** Số tiền đề nghị phải là số nguyên dương theo đơn vị nhỏ nhất và không vượt mức còn có thể yêu cầu hoàn được cung cấp từ nguồn dữ liệu đáng tin cậy.
- **R5:** Mỗi đơn hàng chỉ có **một yêu cầu hoàn tiền đang hoạt động** tại một thời điểm trong hệ thống minh họa.
- **R6:** Khi tiếp nhận thành công, hệ thống tạo `RefundRequest` ở trạng thái **PENDING**; **không gọi cổng thanh toán để chuyển tiền ngay**.

Từ đây xác định:

| Thuộc tính | Quyết định thiết kế |
| --- | --- |
| Tác nhân | Khách hàng sở hữu đơn hàng |
| Tên use case | `RequestRefund` |
| Trigger | Yêu cầu gửi hoàn tiền từ HTTP/CLI/app |
| Kết quả thành công | Một `RefundRequest` mới ở trạng thái `PENDING` |
| Kết quả thất bại | Không tìm thấy đơn được phép xem, chưa giao, quá hạn, số tiền không hợp lệ, đã có yêu cầu đang hoạt động |
| Đầu vào miền | `orderId`, `customerId`, `amountCents` |
| Phụ thuộc | Đọc thông tin đơn, lưu yêu cầu, đồng hồ, bộ cấp ID |
| Không thuộc use case này | Phê duyệt, gọi thanh toán, xác nhận tiền đã về tài khoản |

### Kịch bản chấp nhận

**Kịch bản thành công:**

> **Giả sử** khách hàng sở hữu đơn đã giao cách đây ba ngày, số tiền còn đủ điều kiện là 500.000 đồng, chưa có yêu cầu đang hoạt động. **Khi** khách hàng gửi yêu cầu hoàn 100.000 đồng, **thì** hệ thống tiếp nhận một yêu cầu ở trạng thái `PENDING`, trả mã yêu cầu và **không ghi nhận rằng khoản tiền đã được chuyển**.

**Kịch bản từ chối do trùng:**

> **Giả sử** cùng đơn hàng đã có một yêu cầu đang hoạt động. **Khi** khách hàng gửi thêm yêu cầu, **thì** hệ thống trả kết quả `ACTIVE_REQUEST_EXISTS` và không tạo bản ghi thứ hai.

**Kịch bản thất bại ngoài hệ thống:**

> **Giả sử** adapter lưu trữ gặp lỗi mạng. **Khi** `RequestRefund` lưu dữ liệu, **thì** không được trả kết quả thành công nếu chưa xác định việc tiếp nhận đã được ghi nhận. Việc retry cần có hợp đồng idempotency hoặc cơ chế đối soát phù hợp.

Ba kịch bản này đã cho biết nên **đặt tên test thế nào**, khác với kiểm thử “gọi query INSERT một lần”.

## 7. Dùng tên mục tiêu trong entity, use case và port

Clean Architecture có thể phân tách các thành phần:

```mermaid
flowchart TB
    Actor["Khách hàng"] --> Http["HTTP input adapter"]
    Http --> UC["RequestRefund use case"]
    UC --> Policy["RefundEligibilityPolicy (domain)"]
    UC --> Entity["RefundRequest (domain)"]
    UC --> Reader["RefundOrderReader (output port)"]
    UC --> Store["RefundRequestStore (output port)"]
    UC --> Clock["Clock / IdGenerator ports"]
    SqlRead["SQL order adapter"] --> Reader
    SqlWrite["SQL refund adapter"] --> Store
    Time["SystemClock / UUID generator"] --> Clock
    Root["Composition root"] --> UC
    Root --> SqlRead
    Root --> SqlWrite
    Root --> Time
```

Các mũi tên **giữa thành phần mã nguồn** biểu thị hướng phụ thuộc; mũi tên từ khách hàng đến HTTP chỉ sự tương tác, không phải import. Use case gọi được adapter qua port ở runtime nhưng mã nguồn vẫn **không import SQL, ORM, HTTP hay framework**.

### 7.1. Domain định nghĩa kết quả và quy tắc có ý nghĩa

Vì chỉ minh họa việc tiếp nhận yêu cầu, entity không giả vờ đã hoàn tiền:

```typescript
// domain/refunds/RefundRequest.ts
export type RefundStatus = "PENDING" | "APPROVED" | "REJECTED" | "COMPLETED";

export class RefundRequest {
  private constructor(
    public readonly id: string,
    public readonly orderId: string,
    public readonly customerId: string,
    public readonly amountCents: number,
    public readonly status: RefundStatus,
    public readonly requestedAt: Date
  ) {}

  static submit(input: {
    id: string;
    orderId: string;
    customerId: string;
    amountCents: number;
    requestedAt: Date;
  }): RefundRequest {
    if (!input.id.trim() || !input.orderId.trim() ||
        !input.customerId.trim()) {
      throw new Error("REFUND_IDENTIFIERS_REQUIRED");
    }
    if (!Number.isSafeInteger(input.amountCents) ||
        input.amountCents <= 0) {
      throw new Error("INVALID_REFUND_AMOUNT");
    }
    if (!Number.isFinite(input.requestedAt.getTime())) {
      throw new Error("INVALID_REQUEST_TIME");
    }
    return new RefundRequest(
      input.id,
      input.orderId,
      input.customerId,
      input.amountCents,
      "PENDING",
      new Date(input.requestedAt.getTime())
    );
  }
}
```

`submit()` diễn đạt ý nghĩa của yêu cầu mới. Trong ứng dụng thực, các giá trị ngày tháng có thể được đóng gói thành value object hoặc được sao chép phòng vệ khi expose để bảo vệ bất biến sâu; ví dụ này chỉ tập trung **tên hành vi và trạng thái**. Không nên coi public `Date` mutable là mẫu entity bất biến hoàn chỉnh.

Chính sách kiểm tra đủ điều kiện đặt tại domain, với **ngữ nghĩa đã được xác nhận** và không import repository:

```typescript
// domain/refunds/RefundEligibilityPolicy.ts
export type RefundOrderContext = Readonly<{
  id: string;
  customerId: string;
  status: "DELIVERED" | "OTHER";
  deliveredAt: Date | null;
  refundableCents: number;
}>;

export type EligibilityResult =
  | "ELIGIBLE"
  | "ORDER_NOT_DELIVERED"
  | "WINDOW_EXPIRED"
  | "INVALID_AMOUNT";

const REFUND_WINDOW_MS = 14 * 24 * 60 * 60 * 1000;

export function checkRefundEligibility(
  order: RefundOrderContext,
  amountCents: number,
  at: Date
): EligibilityResult {
  if (!Number.isSafeInteger(amountCents) || amountCents <= 0 ||
      amountCents > order.refundableCents) {
    return "INVALID_AMOUNT";
  }

  if (order.status !== "DELIVERED" || !order.deliveredAt) {
    return "ORDER_NOT_DELIVERED";
  }

  const elapsed = at.getTime() - order.deliveredAt.getTime();
  if (!Number.isFinite(elapsed) || elapsed < 0 ||
      elapsed > REFUND_WINDOW_MS) {
    return "WINDOW_EXPIRED";
  }

  return "ELIGIBLE";
}
```

Trong ví dụ, 14 ngày được hiểu là **336 giờ**; nhiều doanh nghiệp dùng “14 ngày lịch” hoặc có múi giờ/ngày nghỉ riêng. Nếu quy tắc khác, nhóm cần đổi cách diễn đạt và phép tính, không chỉ sửa một hằng số kỹ thuật.

### 7.2. Application sở hữu hợp đồng cho những khả năng cần thiết

```typescript
// application/refunds/ports.ts
import type {
  RefundOrderContext
} from "../../domain/refunds/RefundEligibilityPolicy";
import type {
  RefundRequest
} from "../../domain/refunds/RefundRequest";

export interface RefundOrderReader {
  findRefundContext(orderId: string): Promise<RefundOrderContext | null>;
}

export interface RefundRequestStore {
  // Bảo đảm chỉ có một yêu cầu đang hoạt động cho một đơn.
  createPendingOnce(
    request: RefundRequest
  ): Promise<"CREATED" | "ACTIVE_REQUEST_EXISTS">;
}

export interface Clock {
  now(): Date;
}

export interface RefundRequestIdGenerator {
  nextId(): string;
}
```

Các tên `findRefundContext` và `createPendingOnce` diễn đạt **khả năng mà use case cần**, không để lộ phương thức driver. Đặc biệt, `createPendingOnce()` đòi hỏi adapter bảo đảm điều kiện R5 **nguyên tử**, không chỉ làm `SELECT` rồi `INSERT` không khóa.

### 7.3. Interactor mang tên mục tiêu nghiệp vụ

```typescript
// application/refunds/RequestRefund.ts
import { RefundRequest } from "../../domain/refunds/RefundRequest";
import {
  checkRefundEligibility,
  type EligibilityResult
} from "../../domain/refunds/RefundEligibilityPolicy";
import type {
  RefundOrderReader,
  RefundRequestStore,
  Clock,
  RefundRequestIdGenerator
} from "./ports";

export type RequestRefundResult =
  | { kind: "REFUND_REQUEST_ACCEPTED"; refundRequestId: string }
  | { kind: "ORDER_NOT_FOUND" }
  | { kind: "ACTIVE_REQUEST_EXISTS" }
  | { kind: Exclude<EligibilityResult, "ELIGIBLE"> };

export class RequestRefund {
  constructor(
    private readonly orders: RefundOrderReader,
    private readonly requests: RefundRequestStore,
    private readonly clock: Clock,
    private readonly ids: RefundRequestIdGenerator
  ) {}

  async execute(command: {
    orderId: string;
    customerId: string; // lấy từ principal đã xác thực
    amountCents: number;
  }): Promise<RequestRefundResult> {
    const order = await this.orders.findRefundContext(command.orderId);

    // Không lộ tình trạng tồn tại của đơn mà người dùng không sở hữu.
    if (!order || order.customerId !== command.customerId) {
      return { kind: "ORDER_NOT_FOUND" };
    }

    const now = this.clock.now();
    const eligibility = checkRefundEligibility(
      order,
      command.amountCents,
      now
    );
    if (eligibility !== "ELIGIBLE") {
      return { kind: eligibility };
    }

    const request = RefundRequest.submit({
      id: this.ids.nextId(),
      orderId: order.id,
      customerId: command.customerId,
      amountCents: command.amountCents,
      requestedAt: now
    });

    const result = await this.requests.createPendingOnce(request);
    if (result === "ACTIVE_REQUEST_EXISTS") {
      return { kind: result };
    }

    return {
      kind: "REFUND_REQUEST_ACCEPTED",
      refundRequestId: request.id
    };
  }
}
```

Từ tên cho đến kết quả, use case này **chỉ tiếp nhận một yêu cầu**, chưa phê duyệt và chưa thực hiện chuyển tiền. Những thay đổi công nghệ lưu trữ hoặc HTTP framework không làm đổi tên mục tiêu `RequestRefund`.

**Giới hạn cố ý của mã minh họa:** để đáp ứng giao dịch thực tế, adapter cần đồng bộ điều kiện R5, kiểm soát thay đổi dữ liệu đơn hàng trong lúc xử lý, tránh double-spend của số tiền đủ điều kiện và xử lý idempotency của request. Việc đọc `refundableCents` trước khi ghi có thể bị lỗi *race condition* nếu các yêu cầu thay đổi ở giữa. Đừng dùng đoạn mã này nguyên trạng làm hệ thống hoàn tiền tiền thật.

### 7.4. Composition root và input adapter không chiếm quyền định nghĩa mục tiêu

```typescript
// bootstrap/buildRequestRefund.ts (minh họa wiring)
import { RequestRefund } from "../application/refunds/RequestRefund";
import type {
  RefundOrderReader,
  RefundRequestStore,
  Clock,
  RefundRequestIdGenerator
} from "../application/refunds/ports";

export function buildRequestRefund(deps: {
  orders: RefundOrderReader;
  requests: RefundRequestStore;
  clock: Clock;
  ids: RefundRequestIdGenerator;
}): RequestRefund {
  return new RequestRefund(
    deps.orders,
    deps.requests,
    deps.clock,
    deps.ids
  );
}
```

Composition root thực tế sẽ tạo `SqlRefundOrderReader`, `SqlRefundRequestStore`, `SystemClock` và bộ cấp ID rồi nối vào factory. Input adapter chuyển request thành command của use case, xác định `customerId` qua hệ thống xác thực đáng tin cậy, sau đó ánh xạ `RequestRefundResult` thành HTTP status/JSON hoặc UI tương ứng.

Đừng cho use case nhận thẳng `Express.Request`, `EntityManager` hay đối tượng của nhà cung cấp thanh toán. Sự độc lập này giúp **cùng một tên use case** phục vụ nhiều kênh đầu vào.

## 8. Tên use case phải đi cùng hợp đồng đầu vào/đầu ra

Một interactor tên `RequestRefund` nhưng đầu vào chứa `paymentProviderTransactionId`, `bankTransferCode` và trả `paymentSettledAt` cho mọi trường hợp có thể đang gánh thêm nhiều trách nhiệm. Không phải loại trường nào cũng sai; vấn đề là **có thực sự cần chúng để đạt mục tiêu đang được đặt tên không?**

Một hợp đồng tốt có thể là:

```typescript
// Ví dụ kiểu dữ liệu tại application boundary
type RequestRefundCommand = {
  orderId: string;
  customerId: string;   // do adapter xác thực cung cấp
  amountCents: number;
};

type RequestRefundOutput =
  | { kind: "REFUND_REQUEST_ACCEPTED"; refundRequestId: string }
  | { kind: "ORDER_NOT_FOUND" }
  | { kind: "ORDER_NOT_DELIVERED" }
  | { kind: "WINDOW_EXPIRED" }
  | { kind: "INVALID_AMOUNT" }
  | { kind: "ACTIVE_REQUEST_EXISTS" };
```

Ở ranh giới này, `refundRequestId` cho biết **yêu cầu nào đã được tiếp nhận**, không bảo đảm “tiền đã về tài khoản”. Adapter có thể diễn giải kết quả thành mã HTTP phù hợp; use case không cần biết `201 Created`, `409 Conflict` hay route.

### “Sớm thành công” và “cuối cùng thành công”

Với một workflow bất đồng bộ, cần phân biệt:

- **Request accepted:** một yêu cầu đã được tiếp nhận để xử lý.
- **Processing started:** đã khởi tạo việc xử lý ngoài hệ thống; chưa có bằng chứng hoàn tất.
- **Completed/settled:** có bằng chứng hệ thống nguồn đáng tin cậy xác nhận hậu điều kiện hoàn tất.
- **Failed/rejected:** một nhánh kết quả thất bại được xác định với ý nghĩa cụ thể.

Không nên trả `kind: "REFUNDED"` ngay sau khi gửi một message vào broker nếu tiền chưa được chuyển. Tên use case, tên result và **thời điểm ghi nhận sự kiện nghiệp vụ** phải cùng một ngữ nghĩa.

## 9. Phân biệt tên use case, domain method, command, event và port

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Use case / interactor** | `ApproveRefundRequest` | Ứng dụng thực hiện mục tiêu phê duyệt của tác nhân theo quy trình |
| **Command** | `ApproveRefundRequestCommand` | Dữ liệu yêu cầu thực hiện hành động; chưa xác nhận kết quả |
| **Entity method** | `refundRequest.approve(decision)` | Bảo vệ chuyển trạng thái và invariant nội bộ |
| **Domain event** | `RefundRequestApproved` | Sự thật nghiệp vụ đã được xác lập sau khi thao tác thành công |
| **Output port** | `RefundRequestStore` | Khả năng lưu/tra cứu mà application cần |
| **Infrastructure adapter** | `PostgresRefundRequestStore` | Hiện thực port bằng công nghệ lưu trữ cụ thể |
| **Input adapter** | `ApproveRefundHttpController` | Dịch HTTP request sang lệnh của use case |
| **Query use case** | `GetRefundRequestStatus` | Đáp ứng mục tiêu tìm hiểu trạng thái hiện tại |

Ví dụ `refundRequest.approve()` có thể được gọi bởi `ApproveRefundRequest.execute()` sau khi use case xác định người duyệt và các điều kiện liên quan. Entity không cần biết HTTP request, database session hay role token; use case không cần trực tiếp viết SQL.

**Sự kiện luôn nói về điều đã xảy ra**, không phải mục tiêu chưa đạt. Đặt tên `RefundIssued` khi mới gửi lệnh hoàn tiền làm cho các consumer hiểu sai trạng thái. Hãy dùng `RefundPayoutInitiated`, `RefundSettlementRecorded`... nếu chính xác với bằng chứng mà ứng dụng có.

## 10. Kiểm thử bằng kết quả nghiệp vụ thay vì chi tiết thực thi

Tên tốt cho phép viết kiểm thử ở cấp câu nói nghiệp vụ. Unit test dưới đây dùng fake port để xác nhận **yêu cầu được tiếp nhận**, không dùng database thật.

```typescript
// tests/RequestRefund.test.ts (minh họa Vitest)
import { expect, it } from "vitest";
import { RequestRefund } from "../application/refunds/RequestRefund";
import type {
  RefundOrderReader,
  RefundRequestStore,
  Clock,
  RefundRequestIdGenerator
} from "../application/refunds/ports";
import type {
  RefundOrderContext
} from "../domain/refunds/RefundEligibilityPolicy";
import type { RefundRequest }
  from "../domain/refunds/RefundRequest";

class FakeOrders implements RefundOrderReader {
  constructor(private readonly order: RefundOrderContext | null) {}
  async findRefundContext(): Promise<RefundOrderContext | null> {
    return this.order;
  }
}

class FakeRequests implements RefundRequestStore {
  readonly saved: RefundRequest[] = [];

  async createPendingOnce(
    request: RefundRequest
  ): Promise<"CREATED" | "ACTIVE_REQUEST_EXISTS"> {
    if (this.saved.some(x => x.orderId === request.orderId &&
                            x.status === "PENDING")) {
      return "ACTIVE_REQUEST_EXISTS";
    }
    this.saved.push(request);
    return "CREATED";
  }
}

class FixedClock implements Clock {
  now(): Date {
    return new Date("2026-12-10T00:00:00.000Z");
  }
}

class FixedRefundIds implements RefundRequestIdGenerator {
  nextId(): string { return "RF-001"; }
}

it("tiếp nhận yêu cầu hợp lệ nhưng chưa hoàn tiền", async () => {
  const store = new FakeRequests();
  const order: RefundOrderContext = {
    id: "O-01",
    customerId: "C-01",
    status: "DELIVERED",
    deliveredAt: new Date("2026-12-08T00:00:00.000Z"),
    refundableCents: 50000
  };

  const useCase = new RequestRefund(
    new FakeOrders(order),
    store,
    new FixedClock(),
    new FixedRefundIds()
  );

  const result = await useCase.execute({
    orderId: "O-01", customerId: "C-01", amountCents: 10000
  });

  expect(result).toEqual({
    kind: "REFUND_REQUEST_ACCEPTED",
    refundRequestId: "RF-001"
  });
  expect(store.saved).toHaveLength(1);
  expect(store.saved[0].status).toBe("PENDING");
});

it("không tiếp nhận yêu cầu cho đơn của khách khác", async () => {
  const store = new FakeRequests();
  const useCase = new RequestRefund(
    new FakeOrders({
      id: "O-01",
      customerId: "C-OTHER",
      status: "DELIVERED",
      deliveredAt: new Date("2026-12-08T00:00:00.000Z"),
      refundableCents: 50000
    }),
    store,
    new FixedClock(),
    new FixedRefundIds()
  );

  expect(await useCase.execute({
    orderId: "O-01", customerId: "C-01", amountCents: 10000
  })).toEqual({ kind: "ORDER_NOT_FOUND" });
  expect(store.saved).toHaveLength(0);
});
```

Đặt tên `shouldCallInsertOnce` sẽ khiến bài test bám vào adapter. Tên `shouldAcceptEligibleRefundRequestWithoutPayingOut` hoặc mô tả tiếng Việt “tiếp nhận yêu cầu hợp lệ nhưng chưa hoàn tiền” khẳng định đúng **hậu điều kiện của tác nhân**.

### Còn phải kiểm tra những gì?

- **Domain policy tests:** đơn chưa giao, quá hạn, số tiền âm/không nguyên, số tiền vượt mức; các ranh giới thời gian đúng theo 336 giờ của ví dụ.
- **Use-case tests:** không ghi khi bị từ chối; không lộ đơn của khách khác; đúng kết quả khi port báo yêu cầu đang hoạt động.
- **Integration tests:** `createPendingOnce` đảm bảo một yêu cầu hoạt động mỗi đơn dưới cạnh tranh; mapping SQL, uniqueness constraint, transaction và lỗi kết nối.
- **E2E/contract tests:** HTTP adapter chuyển danh tính từ authentication đúng; kết quả phù hợp mô tả API; event gửi ra không dùng `RefundCompleted` trước khi thực sự hoàn tất.
- **Architecture checks:** `domain` và `application` không import implementation hạ tầng; chỉ adapter/composition root tham chiếu SQL/ORM và framework.

**Fake port không chứng minh tính nguyên tử**. Vì vậy không nên kết luận R5 được bảo đảm chỉ từ test unit ở trên.

## 11. Từ tên use case đến chuyển đổi một hệ thống CRUD

Giả sử hệ thống hiện có một lớp `RefundService` với các phương thức:

```typescript
class RefundService {
  async create(data: unknown) { /* ... */ }
  async update(id: string, data: unknown) { /* ... */ }
  async delete(id: string) { /* ... */ }
  async process(id: string) { /* ... */ }
}
```

Ở bước phân tích, chưa nên đổi tên máy móc `create` thành `CreateRefund`, `update` thành `UpdateRefund`. Thay vào đó:

1. **Quan sát mục tiêu:** `create` là tạo bản nháp, hay tiếp nhận yêu cầu hợp lệ từ khách?
2. **Phân biệt người thực hiện:** `update` có thể là nhân viên phê duyệt, người dùng sửa lý do hay hệ thống ghi nhận kết quả thanh toán.
3. **Xác định hậu điều kiện:** thao tác nào chỉ đổi dữ liệu, thao tác nào cam kết một chuyển trạng thái có ý nghĩa?
4. **Tách các hành vi khác nghĩa:** `RequestRefund`, `ApproveRefundRequest`, `RejectRefundRequest`, `RecordRefundSettlement`.
5. **Đặt invariant tại entity/domain policy:** không cho phê duyệt yêu cầu đã bị từ chối; không dùng setter tùy ý để nhảy trạng thái.
6. **Định nghĩa output port:** đọc/lưu trạng thái nghiệp vụ qua hợp đồng độc lập database.
7. **Giữ adapter cũ trong giai đoạn chuyển đổi:** ánh xạ tên bảng/field cũ sang model miền, không bắt buộc đổi schema ngay.
8. **Chuyển controller sang gọi use case:** mỗi route có thể gọi một interactor; vẫn có thể dùng nhiều route hoặc kênh khác nhau cho một mục tiêu.
9. **Viết test hành vi và ràng buộc phụ thuộc:** đảm bảo tên mới phản ánh đúng quy tắc, không chỉ tái bố trí file.

Một hệ thống nhỏ, thuần CRUD và ít quy tắc có thể giữ `UpdateCustomerProfile`; không cần phát minh nhiều lớp chỉ để đạt “số lượng use case lớn”. **Mục tiêu là rõ nghĩa và dễ thay đổi, không phải cực đại hóa số interactor.**

### Đo ranh giới tốt bằng tác động thay đổi

Hai thay đổi giả định:

- Đổi từ PostgreSQL sang một kho dữ liệu khác: nếu phải sửa tên `RequestRefund` hoặc entity nghiệp vụ thì ranh giới đã có thể bị nhiễm chi tiết kỹ thuật.
- Doanh nghiệp đổi từ “gửi yêu cầu chờ duyệt” thành “hoàn tiền ngay với đơn đủ điều kiện”: đây là **đổi ý nghĩa và hậu điều kiện nghiệp vụ**; có thể phải sửa mô hình và tách/đổi use case, không thể che giấu bằng một tên cũ cho tiện tương thích.

Tên dùng đúng ngữ nghĩa giúp **nhận diện thay đổi nghiệp vụ thực sự** thay vì nhầm chúng với refactor hạ tầng.

## 12. Những trường hợp đặt tên cần thận trọng

### 12.1. Use case cấp cao và workflow nhiều bước

“Hoàn tất quy trình hoàn tiền” có thể là **mục tiêu cấp cao** kéo dài qua nhiều use case, bộ phận và hệ thống. Nếu cần một orchestrator dài hạn, hãy mô tả rõ nó theo ngôn ngữ workflow như `OrchestrateRefundProcess` hoặc `AdvanceRefundWorkflow` và để các bước như `ApproveRefundRequest` vẫn có trách nhiệm riêng.

Không nên vừa gọi một orchestration bất đồng bộ là `RefundOrder`, vừa gọi từng bước có cùng tên. Phân biệt **hành vi bắt đầu workflow**, **bước nghiệp vụ** và **trạng thái cuối**.

### 12.2. Tên mang hiệu ứng phụ và tên mang mục tiêu

`SendRefundEmail` có thể là **hành vi kỹ thuật của notification adapter**. Khi một yêu cầu được phê duyệt, `ApproveRefundRequest` có thể phát `RefundRequestApproved`; một listener hoặc output port đảm nhiệm thông báo. Đừng đặt tên use case chính theo tác vụ gửi email nếu **mục tiêu người dùng** là được duyệt yêu cầu.

Tuy nhiên, nếu tác nhân chủ động chọn “Gửi lại thông báo kết quả cho khách hàng”, `ResendRefundDecisionNotification` có thể là một use case hợp lệ vì **việc gửi thông báo chính là mục tiêu**. Phân biệt theo bối cảnh, không loại trừ một loại hành động bằng mệnh lệnh cứng nhắc.

### 12.3. Quyền hạn và tên vai trò

Tên `AdminApproveRefund` có thể phù hợp nếu “admin phê duyệt” thực sự là một **quy trình khác** với quyền, hậu điều kiện và luật khác. Nhưng nếu chỉ là use case chung có kiểm tra permission, thường có thể giữ `ApproveRefundRequest` và đặt kiểm tra ủy quyền trong policy/use case hoặc input boundary phù hợp.

Role kỹ thuật như `ROLE_ADMIN` không cần trở thành một phần tên miền nếu nó không phải khái niệm nghiệp vụ ổn định.

### 12.4. Idempotency và retry

Khi một lệnh bị gửi lặp do mạng, cùng mục tiêu có thể cần **idempotency**. Tên `RequestRefund` không tự bảo đảm idempotency; hợp đồng cần nói rõ cùng yêu cầu được nhận diện thế nào và có thể lặp kết quả ra sao. Hạ tầng triển khai deduplication/unique constraint hoặc idempotency key theo ngữ nghĩa application.

Tên `RetryRequestRefund` thường biểu thị một **cơ chế gọi lại**, không phải mục tiêu mới của khách. Chỉ tạo use case retry riêng nếu có hành động nghiệp vụ xác định, chẳng hạn khách chủ động gửi lại một yêu cầu đã bị từ chối với điều kiện khác.

## 13. Checklist đánh giá tên trước khi triển khai

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Có mô tả được tác nhân và mục tiêu bằng một câu thông thường không? | “Khách gửi yêu cầu hoàn tiền để được xem xét” |
| Tên bắt đầu bằng động từ có ý nghĩa nghiệp vụ? | `Request`, `Approve`, `Close`, `Record` thay vì `Handle` vô nghĩa |
| Danh từ có thuộc ngôn ngữ miền đã thống nhất? | `RefundRequest` khác `RefundPayout` |
| Hậu điều kiện có kiểm chứng được? | Trả `PENDING`, không nhận nhầm là đã chuyển tiền |
| Tên có bị ràng buộc vào UI/HTTP/SQL/ORM? | Không nhắc endpoint, click, insert hay framework |
| Tên có gộp nhiều quyền hoặc trạng thái khác nhau? | Ranh giới nhiệm vụ được phân biệt rõ |
| Các nhánh thất bại có tên/kết quả rõ nghĩa? | `WINDOW_EXPIRED`, `ACTIVE_REQUEST_EXISTS` |
| Command và event có dùng thì đúng? | `ApproveRefundRequest` vs `RefundRequestApproved` |
| Input có mang thông tin đúng vai trò và nguồn đáng tin? | Customer ID từ principal, không tùy tiện từ client |
| Use case và entity có đúng Dependency Rule? | Application chỉ phụ thuộc domain/port bên trong |
| Tên trong test xác nhận hành vi? | Đọc test biết quy tắc, không chỉ biết số lời gọi SQL |
| Khi đổi hạ tầng tên có giữ nguyên được? | Không phải đổi tên use case vì thay database |
| Khi thay hậu điều kiện, nhóm có nhận ra cần xem lại tên? | Không cố giữ `Complete` cho hành động chỉ `Initiate` |

Một phép thử mạnh là đưa **chỉ tên use case + hậu điều kiện** cho một chuyên gia nghiệp vụ không đọc code. Nếu họ diễn giải một kết quả khác với hệ thống thực sự làm, cần đổi tên hoặc làm rõ hợp đồng.

## 14. Bài tập áp dụng

**Bài tập A — Từ màn hình đến mục tiêu:** Màn hình “Quản lý đơn hàng” cho phép khách hủy đơn, nhân viên xác nhận đã gửi hàng và kế toán xuất hóa đơn. Hãy đề xuất ba tên use case với tác nhân, preconditions và hậu điều kiện riêng. Giải thích vì sao `ManageOrders` không đủ.

**Bài tập B — Sửa tên hứa hẹn quá mức:** API hiện dùng `RefundCustomer`, nhưng khi chạy chỉ tạo một yêu cầu `PENDING`. Hãy đặt lại tên use case, command/result và sự kiện nghiệp vụ. Nếu cần giữ endpoint cũ vì tương thích, adapter sẽ xử lý cách đặt tên như thế nào?

**Bài tập C — Command hay event:** Phân loại `ApproveRefundRequest`, `RefundRequestApproved`, `InitiateRefundPayout`, `RefundPayoutCompleted`, `GetRefundRequestStatus`. Nêu trường hợp không được phát một sự kiện “đã hoàn tất”.

**Bài tập D — Quy tắc và concurrency:** Với một đơn chỉ được có một yêu cầu hoàn tiền đang hoạt động, hai lệnh `RequestRefund` gửi gần như cùng lúc. Tên port nào diễn đạt yêu cầu nguyên tử? Adapter SQL cần kiểm thử tình huống nào? Vì sao hai bước SELECT/INSERT không có bảo vệ đồng thời là chưa đủ?

**Bài tập E — Độc lập công nghệ:** Cho tên `ProcessStripeRefund` và use case trực tiếp import SDK thanh toán. Hãy tách mục tiêu nghiệp vụ, output port, adapter và composition root; quyết định tên nào thuộc application, tên nào thuộc infrastructure.

**Bài tập F — Ranh giới:** Một phương thức `updateStatus()` vừa phê duyệt hồ sơ, gọi API thanh toán, gửi email, lập báo cáo và ghi log. Xác định những kết quả nào là mục tiêu nghiệp vụ riêng, những bước nào là cơ chế, những điều kiện nào cần transaction/idempotency và nơi đặt các trách nhiệm đó.

### Câu hỏi tự kiểm tra

1. Khi nào `CreateOrder` đủ chính xác, khi nào `PlaceOrder` có nghĩa nghiệp vụ tốt hơn?
2. Vì sao `ApproveRefundRequest` và `RefundRequestApproved` không thể thay thế nhau?
3. Một use case có nhất thiết phải tương ứng một màn hình hoặc một HTTP endpoint không?
4. Tại sao tên `CompletePayout` sai nếu adapter mới chỉ gửi lệnh sang một payment provider?
5. Khi nào một scheduler được xem là tác nhân kích hoạt use case? Vì sao cron job không nên nằm trong domain?
6. Vì sao use case tên đúng vẫn có thể vi phạm Dependency Rule?
7. Tên và các hậu điều kiện giúp viết unit test, integration test và contract test khác nhau ra sao?

## 15. Kết luận

**Đặt tên use case theo mục tiêu nghiệp vụ và kết quả mà tác nhân cần đạt** là cách biến hiểu biết nghiệp vụ thành một hợp đồng có thể thiết kế, kiểm thử và bảo trì. Hãy xuất phát từ **tác nhân → mục tiêu → điều kiện → hậu điều kiện**, rồi chọn **động từ nghiệp vụ + đối tượng miền**. Một tên tốt nói rõ hệ thống *cam kết điều gì*; một tên sai có thể gộp những hành động khác nhau hoặc hứa một kết quả chưa thực sự xảy ra.

Trong Clean Architecture, các tên như `RequestRefund`, `ApproveRefundRequest` hay `RecordRefundSettlement` thuộc **chính sách ứng dụng**, trong khi HTTP controller, SQL adapter, notification và payment SDK chỉ là các cách thực thi/tiếp cận hành vi đó. Kết hợp **ngôn ngữ miền rõ ràng, output port đúng nhu cầu, composition root và Dependency Rule** giúp use case không bị ràng buộc vào giao diện hoặc cơ sở dữ liệu, đồng thời làm rõ lúc nào cần tách, đổi tên hay mở rộng hành vi khi nghiệp vụ thay đổi.
