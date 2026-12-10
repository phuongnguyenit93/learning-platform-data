# Xác định trạng thái quan sát được và sự kiện kích hoạt

Một chức năng có thể trả về kết quả khác nhau tùy trạng thái hiện tại của đối tượng và sự kiện vừa xảy ra. Ví dụ, yêu cầu hoàn tiền chỉ được xử lý khi đơn hàng đã thanh toán; đăng ký khóa học chỉ được xác nhận sau khi nhận thanh toán hợp lệ; tài khoản bị khóa không thể đăng nhập dù người dùng nhập đúng mật khẩu. Muốn thiết kế kiểm thử cho những hành vi này, trước hết phải xác định **đối tượng đang ở trạng thái nào, trạng thái đó được quan sát ở đâu, sự kiện nào kích hoạt xử lý và điều kiện nào cho phép chuyển sang trạng thái tiếp theo**.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, mô hình chuyển trạng thái giúp biến quy tắc nghiệp vụ thành test case có tiền điều kiện, sự kiện, kết quả mong đợi và bằng chứng truy vết. Bài học này tập trung vào cách xác định trạng thái quan sát được và sự kiện kích hoạt, sau đó dùng chúng để suy ra chuyển đổi hợp lệ, chuyển đổi bị từ chối và các tình huống có rủi ro như sự kiện lặp, đến trễ hoặc xử lý bất đồng bộ.

## 1. Trạng thái là gì và vì sao cần quan sát được?

**Trạng thái (*state*)** mô tả tình trạng của một đối tượng tại một thời điểm, xét theo hành vi và quy tắc đang kiểm thử. Trạng thái quyết định hệ thống cho phép hành động nào, chờ sự kiện nào và phải phản hồi ra sao.

Ví dụ, một đơn hàng có thể ở các trạng thái:

- `DRAFT`: đơn hàng đang được soạn.
- `PENDING_PAYMENT`: đơn hàng chờ thanh toán.
- `PAID`: thanh toán đã được xác nhận.
- `SHIPPED`: hàng đã được bàn giao vận chuyển.
- `DELIVERED`: hàng đã được giao.
- `CANCELLED`: đơn hàng đã bị hủy.
- `REFUNDED`: khoản tiền đã được hoàn theo quy trình.

Trạng thái không chỉ là một nhãn hiển thị hoặc một giá trị trong cột `status`. Một trạng thái có ý nghĩa nghiệp vụ vì nó xác định tập hành động được phép và các bất biến phải đúng. Ví dụ, khi đơn hàng ở `CANCELLED`, hệ thống có thể không cho phép đóng gói hoặc giao hàng; nếu đã giữ hàng, tài nguyên cần được giải phóng theo chính sách.

Một trạng thái được thiết kế tốt cần có thể xác định bằng những dấu hiệu quan sát được. Tùy hệ thống, dấu hiệu đó có thể là:

- Trạng thái trả về qua API hoặc giao diện.
- Dữ liệu nghiệp vụ đã được lưu bền vững.
- Một sự kiện miền được phát ra hoặc ghi nhận.
- Một hành động được phép hoặc bị từ chối.
- Một tác động phụ như giữ chỗ, giải phóng hàng hoặc ghi nhận thanh toán.

Không nên kết luận trạng thái chỉ từ một nhãn nếu các dữ liệu liên quan mâu thuẫn. Giao diện có thể hiển thị `PAID` trong khi bản ghi thanh toán chưa được xác nhận, hoặc một thông báo thành công có thể xuất hiện trước khi giao dịch được lưu. Cần xác định nguồn dữ liệu có thẩm quyền và những điều kiện bổ sung để xác nhận trạng thái.

## 2. Phân biệt trạng thái, dữ liệu và hành động

Ba khái niệm này liên quan nhưng không đồng nhất:

- **Trạng thái:** tình trạng nghiệp vụ của đối tượng, ví dụ `PENDING_PAYMENT`.
- **Dữ liệu thuộc tính:** các giá trị mô tả đối tượng, ví dụ tổng tiền, địa chỉ giao hàng, thời điểm tạo hoặc số lần thử.
- **Hành động:** việc một tác nhân yêu cầu hệ thống thực hiện, ví dụ hủy đơn, thanh toán hoặc xác nhận giao hàng.

Một thuộc tính thay đổi không nhất thiết tạo ra chuyển trạng thái. Ví dụ, địa chỉ giao hàng được sửa khi đơn vẫn ở `DRAFT`; trạng thái vẫn giữ nguyên. Ngược lại, chuyển từ `PENDING_PAYMENT` sang `PAID` là một thay đổi trạng thái vì quyền và hành vi tiếp theo của đơn hàng thay đổi.

Trạng thái có thể được biểu diễn bằng một trường duy nhất, nhưng đôi khi nó là kết quả của nhiều thuộc tính. Ví dụ, quyền truy cập có thể phụ thuộc vào `account_status`, `verification_status` và `subscription_status`. Nếu các trường độc lập nhưng cùng ảnh hưởng hành vi, không nên gộp chúng thành một nhãn tổng hợp không rõ nguồn. Hãy xác định trạng thái nghiệp vụ cần kiểm tra và các thuộc tính cấu thành nó.

### Một trường `status` chưa chắc mô tả đủ trạng thái

Giả sử hệ thống trả `status = ACTIVE`. Giá trị đó có thể chưa đủ để kết luận người dùng được phép thao tác nếu tài khoản còn bị giới hạn do xác minh chưa hoàn tất hoặc gói dịch vụ đã hết hạn. Test case cần nêu rõ phạm vi trạng thái:

- Trạng thái tài khoản có đang hoạt động không?
- Danh tính đã được xác minh chưa?
- Quyền hoặc gói dịch vụ có hiệu lực không?
- Hành động cụ thể đang được kiểm tra có được cho phép không?

Đừng gọi một tập thuộc tính là “trạng thái” nếu chưa xác định cách chúng kết hợp để quyết định hành vi. Khi có nhiều chiều độc lập, có thể dùng bảng quyết định kết hợp với mô hình trạng thái của từng chiều.

## 3. Xác định trạng thái quan sát được

Trạng thái quan sát được (*observable state*) là trạng thái mà người kiểm thử có thể xác minh thông qua giao diện, API, dữ liệu lưu trữ hoặc một hợp đồng quan sát được khác. Việc chọn đúng điểm quan sát rất quan trọng vì mỗi lớp có thể phản ánh một phần khác nhau của hành vi.

| Điểm quan sát | Có thể xác nhận điều gì? | Cần lưu ý |
|---|---|---|
| Giao diện người dùng | Nhãn trạng thái, nút được bật/tắt, thông báo và hành động người dùng có thể thực hiện | Có thể chậm cập nhật hoặc hiển thị dữ liệu cache |
| API đọc đối tượng | Trạng thái và thuộc tính theo hợp đồng dịch vụ | Cần xác định API nào là nguồn có thẩm quyền và thời điểm dữ liệu nhất quán |
| Cơ sở dữ liệu | Trạng thái được lưu, lịch sử chuyển đổi, quan hệ dữ liệu | Truy vấn trực tiếp cần phù hợp lớp kiểm thử và không thay thế hoàn toàn hợp đồng công khai |
| Sự kiện hoặc audit log | Sự kiện đã phát, thời điểm, đối tượng và nguồn gây ra thay đổi | Sự kiện được phát chưa chắc đồng nghĩa mọi bên nhận đã xử lý xong |
| Hành vi tiếp theo | Hệ thống cho phép hoặc từ chối hành động phụ thuộc trạng thái | Cần chọn hành động thực sự phân biệt được các trạng thái |
| Tác động nghiệp vụ | Chỗ được giữ, hàng được giải phóng, giao dịch được ghi nhận | Cần kiểm tra số lượng, tính duy nhất và tác động lặp |

Một trạng thái có thể cần nhiều điểm quan sát. Ví dụ, để xác nhận đơn hàng đã được hủy, có thể cần kiểm tra API trả `CANCELLED`, không có tác vụ giao hàng mới được tạo và hàng đã giữ được giải phóng đúng một lần.

### Chọn nguồn sự thật (*source of truth*)

Nguồn sự thật là nơi có thẩm quyền xác định trạng thái nghiệp vụ. Tùy kiến trúc, đó có thể là dịch vụ đơn hàng, dịch vụ tài khoản hoặc hệ thống quản lý thanh toán. Một màn hình tổng hợp hoặc bản sao đọc có thể cập nhật chậm.

Trước khi viết kỳ vọng, hãy ghi rõ:

- Đối tượng và định danh nào được kiểm tra.
- Thành phần nào sở hữu trạng thái nghiệp vụ.
- API, bảng dữ liệu hoặc sự kiện nào là nguồn xác nhận.
- Trạng thái được cập nhật đồng bộ hay bất đồng bộ.
- Thời gian tối đa được phép để trạng thái mới xuất hiện ở điểm quan sát.

Nếu hai nguồn có thể lệch nhau trong một khoảng thời gian, test case phải phân biệt trạng thái chính đã cập nhật với bản sao đọc đang hội tụ. Không nên coi một bản sao cập nhật chậm là lỗi nếu hợp đồng cho phép độ trễ; cũng không nên chấp nhận chờ vô hạn khi không có giới hạn hội tụ.

### Trạng thái nội bộ và trạng thái nghiệp vụ

Một thành phần có thể có trạng thái nội bộ như `RETRYING`, `LOCK_HELD` hoặc `MESSAGE_BUFFERED`. Những trạng thái này hữu ích cho kiểm thử kỹ thuật, nhưng không phải lúc nào cũng là trạng thái nghiệp vụ mà người dùng cần biết.

Chỉ đưa trạng thái nội bộ vào test case khi nó thuộc hợp đồng kỹ thuật hoặc là bằng chứng cần thiết cho mục tiêu kiểm thử. Với kiểm thử hành vi nghiệp vụ, ưu tiên xác nhận kết quả quan sát được qua giao diện, API hoặc tác động nghiệp vụ. Điều này giúp test bền vững khi cách triển khai nội bộ thay đổi.

## 4. Sự kiện kích hoạt là gì?

**Sự kiện (*event*)** là điều đã xảy ra và có thể kích hoạt hệ thống đánh giá hoặc thay đổi trạng thái. Sự kiện có thể xuất phát từ người dùng, hệ thống ngoài, thời gian hoặc một tiến trình nội bộ.

Ví dụ:

- Người mua xác nhận đặt hàng.
- Cổng thanh toán gửi thông báo thanh toán thành công.
- Người vận chuyển xác nhận đã giao hàng.
- Bộ lập lịch phát tín hiệu hết hạn giữ chỗ.
- Quản trị viên phê duyệt yêu cầu.
- Hệ thống phát hiện số lần đăng nhập sai đã đạt ngưỡng.

Sự kiện cần được mô tả đủ cụ thể để xác định lúc nào nó xảy ra, tác động lên đối tượng nào và dữ liệu nào đi kèm. “Thanh toán thành công” có thể cần mã giao dịch, số tiền, loại tiền, mã đơn hàng và định danh thông điệp để hệ thống xác minh.

### Phân biệt lệnh (*command*) và sự kiện (*event*)

Trong thiết kế hướng sự kiện, hai khái niệm thường được phân biệt:

- **Command:** yêu cầu một thành phần thực hiện điều gì đó, ví dụ `CancelOrder` hoặc `SubmitPayment`.
- **Event:** thông tin rằng một việc đã xảy ra, ví dụ `OrderCancelled` hoặc `PaymentSucceeded`.

Command có thể bị từ chối vì trạng thái hiện tại hoặc điều kiện không đạt. Event mô tả một sự kiện đã xảy ra ở một nơi nào đó; thành phần nhận event vẫn phải xác minh nó có hợp lệ và phù hợp với trạng thái hiện tại hay không.

Ví dụ, người mua gửi lệnh `CancelOrder`. Nếu đơn đã được giao và chính sách không cho phép hủy ở trạng thái đó, hệ thống từ chối command và không phát sự kiện `OrderCancelled`. Khi việc hủy đã được chấp nhận và ghi nhận, dịch vụ có thể phát `OrderCancelled` để các thành phần khác xử lý.

Không phải hệ thống nào cũng dùng đúng thuật ngữ hoặc kiến trúc này. Khi thiết kế test, hãy mô tả hành động thực tế theo hợp đồng của hệ thống và phân biệt rõ yêu cầu được gửi với sự kiện đã được xác nhận.

## 5. Phân loại nguồn kích hoạt

Sự kiện kích hoạt có thể đến từ nhiều nguồn. Nguồn phát sinh quyết định cách chuẩn bị test và loại bằng chứng cần thu thập.

| Nguồn kích hoạt | Ví dụ | Điều cần xác minh |
|---|---|---|
| Người dùng | Nhấn xác nhận, gửi biểu mẫu, hủy đơn | Quyền, dữ liệu đầu vào, phản hồi và trạng thái sau thao tác |
| Dịch vụ ngoài | Thanh toán thành công, xác nhận vận chuyển | Chữ ký/xác thực, định danh, dữ liệu sự kiện và xử lý sự kiện không hợp lệ |
| Bộ lập lịch hoặc thời gian | Hết hạn, đến ngày gia hạn, đến giờ gửi nhắc | Mốc thời gian, múi giờ, độ trễ và xử lý chạy lặp |
| Tiến trình nội bộ | Đạt ngưỡng, hoàn tất xử lý, phát hiện điều kiện | Điều kiện kích hoạt và khả năng lặp hoặc cạnh tranh |
| Quản trị viên hoặc hệ thống vận hành | Khóa tài khoản, mở lại dịch vụ, phê duyệt thủ công | Phân quyền, audit trail và tác động tới các phiên đang hoạt động |
| Thông điệp từ hàng đợi | `PaymentSucceeded`, `InventoryReleased` | Giao nhận ít nhất một lần, trùng lặp, thứ tự và khả năng thử lại |

Một test case nên xác định nguồn kích hoạt ở mức đủ để tái hiện. Nếu sự kiện đến từ cổng thanh toán giả lập, ghi rõ payload, mã giao dịch và cách xác thực. Nếu sự kiện là hết hạn, dùng đồng hồ kiểm soát được thay vì chờ thời gian thật.

## 6. Mô tả chuyển trạng thái bằng trạng thái, sự kiện và điều kiện

Một chuyển trạng thái (*state transition*) mô tả việc đối tượng đi từ trạng thái hiện tại sang trạng thái kế tiếp khi có sự kiện và các điều kiện cần thiết được thỏa mãn.

Có thể biểu diễn một chuyển đổi bằng:

\[
(S_{current}, E, G) \rightarrow (S_{next}, A)
\]

Trong đó:

- (S_{current}): trạng thái trước khi xử lý.
- (E): sự kiện hoặc hành động kích hoạt.
- (G): điều kiện bảo vệ (*guard*) phải đúng.
- (S_{next}): trạng thái sau xử lý.
- (A): hành động hoặc tác động đi kèm, nếu có.

Ví dụ:

```text
Trạng thái hiện tại: PENDING_PAYMENT
Sự kiện: PaymentSucceeded
Guard:
  - Mã đơn hàng khớp.
  - Giao dịch đã được xác thực.
  - Số tiền và loại tiền khớp với đơn hàng.
Kết quả:
  - Trạng thái tiếp theo: PAID
  - Ghi nhận giao dịch đã thanh toán.
  - Phát sự kiện OrderPaid.
```

Nếu sự kiện đến khi đơn hàng đang `CANCELLED`, chuyển đổi có thể bị từ chối hoặc được xử lý theo quy trình đối soát riêng. Không nên tự suy đoán rằng mọi thông báo thanh toán thành công đều được phép chuyển đơn sang `PAID`.

### Guard khác với sự kiện

Sự kiện trả lời “điều gì vừa xảy ra?”. Guard trả lời “điều kiện nào phải đúng để cho phép chuyển trạng thái?”.

Ví dụ, `PaymentSucceeded` là sự kiện. “Số tiền thanh toán bằng số tiền phải thu” là guard. Một thông điệp có thể mang tên sự kiện thành công nhưng vẫn không đủ điều kiện để xác nhận đơn nếu số tiền sai hoặc giao dịch không hợp lệ.

### Tác động đi kèm chuyển đổi

Một chuyển đổi có thể tạo ra nhiều tác động:

- Cập nhật trạng thái và thời điểm chuyển đổi.
- Tạo hoặc cập nhật bản ghi liên quan.
- Giữ hoặc giải phóng tài nguyên.
- Phát sự kiện cho thành phần khác.
- Ghi audit log hoặc gửi thông báo.

Test case cần nêu rõ tác động nào thuộc hợp đồng. Chỉ kiểm tra `status = PAID` có thể bỏ sót lỗi ghi nhận thanh toán hai lần hoặc phát thông báo sai. Ngược lại, không nên kiểm tra chi tiết nội bộ không liên quan đến yêu cầu đang xác minh.

## 7. Xây dựng mô hình trạng thái quan sát được

Một mô hình trạng thái thường gồm tập trạng thái, sự kiện, điều kiện, chuyển đổi và trạng thái ban đầu. Ví dụ đơn giản cho đơn hàng:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: SubmitOrder [đơn hợp lệ]
    PENDING_PAYMENT --> PAID: PaymentSucceeded [giao dịch hợp lệ]
    PENDING_PAYMENT --> CANCELLED: PaymentFailed hoặc Expired
    PAID --> PACKING: StartFulfillment
    PACKING --> SHIPPED: HandoverToCarrier
    SHIPPED --> DELIVERED: DeliveryConfirmed
    PAID --> REFUNDED: RefundApproved
    CANCELLED --> [*]
    DELIVERED --> [*]
    REFUNDED --> [*]
```

Đây là mô hình minh họa; hệ thống thực tế có thể cho phép hủy ở nhiều trạng thái, có trạng thái giao hàng thất bại hoặc có quy trình trả hàng riêng. Các trạng thái và chuyển đổi phải lấy từ quy tắc nghiệp vụ đã xác nhận.

Khi xây dựng mô hình, hãy ghi rõ:

1. Trạng thái ban đầu và cách tạo đối tượng ở trạng thái đó.
2. Danh sách trạng thái có ý nghĩa nghiệp vụ.
3. Sự kiện hoặc hành động có thể kích hoạt từng chuyển đổi.
4. Guard và điều kiện từ chối.
5. Trạng thái kế tiếp được phép.
6. Tác động phụ và dữ liệu cần thay đổi.
7. Nguồn quan sát và thời gian tối đa để trạng thái mới xuất hiện.
8. Trạng thái kết thúc hoặc trạng thái không còn cho phép thao tác tiếp.

### Trạng thái kết thúc và khả năng quay lại

Một trạng thái kết thúc (*terminal state*) thường không cho phép quay lại luồng thông thường, ví dụ `CANCELLED` hoặc `COMPLETED`. Tuy nhiên, có hệ thống cho phép mở lại yêu cầu hoặc tạo một đối tượng thay thế. Cần phân biệt “không thể quay lại cùng đối tượng” với “nghiệp vụ không thể được thực hiện lại bằng đối tượng mới”.

Nếu trạng thái được xem là cuối cùng, test case cần thử các sự kiện đến sau đó và xác nhận hành vi: từ chối, ghi nhận để đối soát, hoặc chuyển sang một quy trình điều chỉnh được quy định. Không nên mặc định mọi sự kiện đến trạng thái cuối đều bị bỏ qua.

## 8. Suy ra test case từ trạng thái và sự kiện

Mỗi chuyển đổi quan trọng nên tạo ra một hoặc nhiều test condition. Một bộ kiểm thử cơ bản cần xem xét:

- Trạng thái hiện tại đúng và sự kiện hợp lệ.
- Trạng thái hiện tại đúng nhưng guard không đạt.
- Sự kiện không được phép ở trạng thái hiện tại.
- Sự kiện hợp lệ được gửi lặp.
- Sự kiện đến trễ hoặc sai thứ tự.
- Đối tượng không tồn tại hoặc sự kiện tham chiếu sai đối tượng.
- Tác động phụ có được thực hiện đúng và đúng một lần không.

### Ví dụ: thanh toán đơn hàng

Giả sử quy tắc được xác nhận:

- Đơn ở `PENDING_PAYMENT` có thể chuyển sang `PAID` khi nhận sự kiện thanh toán đã xác thực, đúng đơn và đúng số tiền.
- Khi thanh toán thất bại hoặc hết hạn, đơn chuyển sang `CANCELLED` và giải phóng hàng đã giữ.
- Đơn ở `CANCELLED` không tự chuyển sang `PAID` khi nhận sự kiện thành công đến muộn; giao dịch cần được đưa vào quy trình đối soát.
- Sự kiện thanh toán lặp không tạo giao dịch logic hoặc tác động nghiệp vụ trùng.

| ID | Trạng thái trước | Sự kiện / dữ liệu | Kết quả mong đợi |
|---|---|---|---|
| ORD-ST-01 | `PENDING_PAYMENT` | `PaymentSucceeded`, đúng đơn, giao dịch xác thực, đúng tiền tệ và số tiền | Chuyển sang `PAID`; ghi nhận một giao dịch thanh toán; phát sự kiện xác nhận theo hợp đồng |
| ORD-ST-02 | `PENDING_PAYMENT` | `PaymentSucceeded` nhưng số tiền thấp hơn số phải thu | Không chuyển sang `PAID`; xử lý từ chối hoặc đối soát theo hợp đồng; không ghi nhận đã thanh toán đủ |
| ORD-ST-03 | `PENDING_PAYMENT` | `PaymentFailed` hợp lệ | Chuyển sang `CANCELLED` nếu chính sách quy định; giải phóng hàng đã giữ đúng một lần |
| ORD-ST-04 | `CANCELLED` | `PaymentSucceeded` đến muộn | Giữ trạng thái theo chính sách; tạo mục đối soát hoặc cảnh báo nếu được quy định; không tự xác nhận đơn |
| ORD-ST-05 | `PAID` | Gửi lại cùng `PaymentSucceeded` với cùng mã giao dịch | Trạng thái vẫn `PAID`; không tạo giao dịch hoặc tác động phụ trùng |
| ORD-ST-06 | `SHIPPED` | Nhận `PaymentSucceeded` cho giao dịch đã xử lý | Không thay đổi trạng thái giao hàng; xử lý thông điệp lặp theo hợp đồng |

Mỗi kết quả cụ thể như mã lỗi, trạng thái đối soát hoặc loại thông báo phải lấy từ hợp đồng thực tế. Bảng trên minh họa cách tách mục tiêu kiểm thử, không thay thế quyết định nghiệp vụ.

### Kiểm tra hành động được phép theo trạng thái

Ngoài việc kiểm tra chuyển đổi, có thể xác định một bảng hành động được phép:

| Trạng thái | Hành động được phép (ví dụ) | Hành động cần từ chối (ví dụ) |
|---|---|---|
| `DRAFT` | Sửa nội dung, gửi đơn | Giao hàng |
| `PENDING_PAYMENT` | Thanh toán, hủy theo chính sách | Xác nhận giao hàng |
| `PAID` | Bắt đầu xử lý hàng, yêu cầu hoàn tiền theo chính sách | Thanh toán lần hai cho cùng nghĩa vụ |
| `SHIPPED` | Theo dõi giao hàng, xác nhận giao | Sửa địa chỉ nếu đã bàn giao và chính sách không cho phép |
| `DELIVERED` | Đánh giá, yêu cầu trả hàng theo chính sách | Đóng gói hoặc bàn giao vận chuyển lại |
| `CANCELLED` | Xem lịch sử, đối soát nếu có | Tiếp tục luồng giao hàng thông thường |

Bảng này có thể kết hợp với bảng quyết định nếu hành động còn phụ thuộc quyền người dùng, thời gian hoặc điều kiện khác. Trạng thái không phải điều kiện duy nhất trong mọi quyết định.

## 9. Xác minh trạng thái trước, trong và sau thao tác

Để test chuyển trạng thái có ý nghĩa, cần xác minh ít nhất ba thời điểm logic:

1. **Trước thao tác:** đối tượng thật sự ở trạng thái tiền điều kiện.
2. **Sau khi gửi sự kiện:** hệ thống đã nhận và xử lý sự kiện theo cơ chế đồng bộ hoặc đã ghi nhận việc tiếp nhận.
3. **Sau khi xử lý hoàn tất:** trạng thái và tác động phụ đạt kỳ vọng trong thời gian được hợp đồng cho phép.

Ví dụ, một API trả `202 Accepted` có thể chỉ xác nhận thông điệp đã được tiếp nhận, chưa có nghĩa đơn hàng đã chuyển sang `PAID`. Test case cần chờ điều kiện hoàn tất theo hợp đồng hoặc kiểm tra trạng thái xử lý trung gian nếu đó là hành vi được công bố.

Không nên chỉ kiểm tra trạng thái cuối mà bỏ qua trạng thái trước. Nếu dữ liệu tiền điều kiện sai, test có thể đạt hoặc thất bại vì một lý do khác với mục tiêu. Cũng không nên chỉ kiểm tra phản hồi của lệnh nếu chuyển đổi được xử lý bất đồng bộ.

### Chọn điểm quan sát cho từng kỳ vọng

| Kỳ vọng | Điểm quan sát phù hợp |
|---|---|
| Đối tượng đã chuyển trạng thái | API đọc nguồn sự thật hoặc bản ghi trạng thái được phê duyệt |
| Không có chuyển đổi khi guard sai | Trạng thái trước/sau và phản hồi theo hợp đồng |
| Sự kiện được phát | Event log, message broker test probe hoặc hợp đồng tích hợp |
| Không phát trùng sự kiện | Đếm sự kiện theo aggregate và event ID/correlation ID |
| Tài nguyên được giải phóng | Số lượng tồn kho, chỗ giữ hoặc bản ghi reservation |
| Có audit trail | Bản ghi audit với actor, thời điểm, hành động và đối tượng |

Một sự kiện được phát ra có thể được tiêu thụ sau đó. Nếu kiểm tra tác động ở nhiều dịch vụ, cần xác định điều kiện hội tụ và thời hạn chờ. Đừng giả định mọi thành phần cập nhật đồng thời.

## 10. Xử lý bất đồng bộ và trạng thái trung gian

Trong hệ thống dùng hàng đợi hoặc nhiều dịch vụ, sự kiện có thể được tiếp nhận trước khi xử lý xong. Đối tượng có thể đi qua trạng thái trung gian như `PAYMENT_RECEIVED`, `PROCESSING` hoặc `RECONCILIATION_REQUIRED` trước khi tới trạng thái cuối.

Test case cần phân biệt:

- Thông điệp đã được nhận.
- Thông điệp đã được xác thực.
- Quy tắc chuyển đổi đã được đánh giá.
- Trạng thái đã được lưu.
- Tác động phụ đã hoàn tất.
- Thành phần đọc hoặc giao diện đã nhìn thấy trạng thái mới.

Các mốc này có thể xảy ra ở những thời điểm khác nhau. Kết quả mong đợi nên xác định trạng thái trung gian được phép và thời gian tối đa để đạt trạng thái cuối.

### Chờ theo điều kiện, không chờ một khoảng tùy ý

Với xử lý bất đồng bộ, nên dùng cơ chế chờ có giới hạn và kiểm tra một điều kiện cụ thể, ví dụ trạng thái trở thành `PAID` trong tối đa 5 giây theo SLA kiểm thử. Nếu hết thời hạn mà điều kiện chưa đạt, test thất bại và lưu trạng thái cuối cùng, event ID và log liên quan.

Tránh dùng `sleep(5)` rồi giả định xử lý đã xong. Máy có thể nhanh hơn hoặc chậm hơn, khiến test chập chờn hoặc che giấu lỗi. Một bộ chờ có polling theo khoảng phù hợp và timeout rõ ràng thường đáng tin cậy hơn.

### Thử lại và giao nhận ít nhất một lần

Một số message broker có thể giao cùng một thông điệp nhiều lần. Hệ thống cần xác định cách xử lý lặp, thường bằng event ID, transaction ID hoặc idempotency key. Test case cần xác minh cùng một sự kiện không tạo ra nhiều chuyển đổi hoặc tác động nghiệp vụ.

Nếu hai sự kiện khác nhau đến gần như đồng thời, cần xác định thứ tự xử lý hoặc cơ chế khóa/cập nhật nguyên tử. Ví dụ, `PaymentSucceeded` và `Expired` có thể cạnh tranh khi đơn gần hết hạn. Quy tắc phải nêu sự kiện nào có thẩm quyền hoặc cách đối soát khi cả hai cùng đến.

## 11. Các tình huống chuyển trạng thái đặc biệt

### Sự kiện lặp

Gửi cùng một sự kiện hai lần để kiểm tra tính idempotent. Kỳ vọng thường gồm trạng thái không bị thay đổi sai, số giao dịch logic không tăng, tài nguyên không bị giữ hoặc giải phóng hai lần và không phát tác động phụ trùng.

### Sự kiện đến sai thứ tự

Ví dụ, hệ thống nhận `DeliveryConfirmed` trước `ShipmentCreated`, hoặc nhận `PaymentFailed` sau `PaymentSucceeded`. Cần xác định sự kiện có bị từ chối, đưa vào hàng đợi chờ, ghi nhận để đối soát hay xử lý theo timestamp/sequence number.

### Sự kiện đến trễ

Một sự kiện có thể hợp lệ tại thời điểm phát nhưng không còn hợp lệ khi được xử lý. Ví dụ, thông báo thanh toán thành công đến sau khi đơn đã hết hạn và bị hủy. Test cần xác minh chính sách xử lý sự kiện muộn, bao gồm đối soát và hoàn tiền nếu có.

### Sự kiện không xác thực hoặc sai đối tượng

Thông điệp có chữ ký sai, mã đơn không tồn tại, giao dịch thuộc đơn khác hoặc số tiền không khớp cần bị xử lý theo hợp đồng bảo mật và nghiệp vụ. Không được cập nhật trạng thái chỉ vì payload mang tên `PaymentSucceeded`.

### Chuyển đổi không hợp lệ

Thử gửi hành động không được phép ở trạng thái hiện tại, ví dụ `ShipOrder` khi đơn còn `PENDING_PAYMENT`. Xác minh phản hồi từ chối, trạng thái không đổi và không phát tác động phụ.

### Cập nhật đồng thời

Hai tác nhân có thể gửi hai sự kiện cạnh tranh trên cùng đối tượng, ví dụ hủy đơn và xác nhận thanh toán. Test cần kiểm tra tính nhất quán, không có trạng thái lai hoặc tác động kép, và kết quả tuân theo quy tắc phân xử đã xác định.

## 12. Bao phủ trạng thái và chuyển đổi

Đếm số trạng thái đã đi qua chưa đủ để kết luận mô hình được kiểm tra đầy đủ. Có nhiều mức bao phủ:

- **Bao phủ trạng thái (*state coverage*):** mỗi trạng thái quan trọng đã được đạt tới ít nhất một lần.
- **Bao phủ chuyển đổi (*transition coverage*):** mỗi chuyển đổi được yêu cầu đã được thực hiện ít nhất một lần.
- **Bao phủ chuyển đổi hợp lệ và không hợp lệ:** kiểm tra cả đường được phép và các trường hợp bị từ chối quan trọng.
- **Bao phủ cặp chuyển đổi (*transition-pair coverage*):** kiểm tra các cặp chuyển đổi liên tiếp để phát hiện lỗi phụ thuộc lịch sử.
- **Bao phủ chuỗi (*transition-sequence coverage*):** kiểm tra chuỗi sự kiện dài hơn hoặc các đường đi có rủi ro.

Ví dụ, một test suite có thể đi qua `PENDING_PAYMENT`, `PAID` và `CANCELLED`, nhưng chưa kiểm tra `PaymentSucceeded` đến sau khi đơn đã `CANCELLED`. Bao phủ trạng thái không chứng minh đã kiểm tra chuyển đổi và thứ tự sự kiện.

Với mô hình lớn, không nhất thiết kiểm tra mọi chuỗi có thể có vì số đường đi có thể tăng rất nhanh. Hãy xác định mức bao phủ theo rủi ro: các trạng thái tiền, quyền, dữ liệu không thể khôi phục hoặc tích hợp quan trọng cần kiểm tra sâu hơn.

## 13. Viết test case chuyển trạng thái có thể tái hiện

Một test case nên ghi đủ:

| Trường | Nội dung |
|---|---|
| ID và yêu cầu nguồn | Mã test case, yêu cầu hoặc quy tắc nghiệp vụ |
| Đối tượng | Loại thực thể và định danh kiểm thử |
| Trạng thái trước | Trạng thái quan sát được trước thao tác |
| Nguồn trạng thái | API, dữ liệu lưu, sự kiện hoặc điểm quan sát có thẩm quyền |
| Sự kiện kích hoạt | Tên hành động/sự kiện, tác nhân và payload cần thiết |
| Guard | Điều kiện phải đúng hoặc cố ý làm sai |
| Thao tác | Cách gửi command, phát event hoặc kích hoạt thời gian |
| Trạng thái mong đợi | Trạng thái mới hoặc xác nhận không đổi |
| Tác động phụ | Dữ liệu, tài nguyên, audit, thông báo hoặc event cần kiểm tra |
| Thời hạn quan sát | Đồng bộ hay bất đồng bộ; timeout và điều kiện hội tụ |
| Bằng chứng | Request/event ID, correlation ID, phản hồi, log và dữ liệu sau xử lý |

### Mẫu test case

```text
ID: ORDER-ST-014
Yêu cầu: ORDER-RULE-07
Đối tượng: order-test-014
Trạng thái trước: PENDING_PAYMENT
Nguồn xác nhận trạng thái: Order API
Sự kiện: PaymentSucceeded
Tác nhân: Payment provider simulator
Guard:
  - payment.order_id = order-test-014
  - payment.amount = order.amount
  - payment.currency = order.currency
  - payment signature is valid
Thao tác:
  1. Xác nhận đơn đang PENDING_PAYMENT.
  2. Gửi sự kiện PaymentSucceeded với payload hợp lệ.
  3. Chờ Order API phản ánh trạng thái mới trong thời hạn quy định.
Kết quả mong đợi:
  - order.status = PAID
  - Chỉ có một giao dịch thanh toán logic được ghi nhận.
  - Có sự kiện OrderPaid theo hợp đồng.
Bằng chứng:
  - order_id, event_id, correlation_id
  - Payload đã gửi và phản hồi tiếp nhận
  - Trạng thái trước/sau và bản ghi giao dịch
```

Đây là mẫu cấu trúc. Mã trạng thái, tên sự kiện, trường payload, SLA và nguồn dữ liệu phải khớp hợp đồng của hệ thống được kiểm thử.

## 14. Sai lầm thường gặp

- **Coi trường `status` là toàn bộ trạng thái:** bỏ qua thuộc tính khác hoặc guard có ảnh hưởng đến hành vi.
- **Không xác định nguồn quan sát có thẩm quyền:** kết luận từ giao diện cache hoặc bản sao đọc chưa cập nhật.
- **Nhầm command với event:** yêu cầu được gửi không có nghĩa nghiệp vụ đã xảy ra hoặc chuyển đổi đã hoàn tất.
- **Chỉ kiểm tra trạng thái cuối:** bỏ qua trạng thái trước, guard, tác động phụ hoặc trạng thái trung gian.
- **Không mô tả guard:** test có thể chuyển trạng thái dù dữ liệu thanh toán, quyền hoặc điều kiện chưa hợp lệ.
- **Bỏ qua chuyển đổi không hợp lệ:** không phát hiện hành động bị thực hiện sai trạng thái.
- **Bỏ qua sự kiện lặp và đến trễ:** có thể ghi nhận giao dịch hai lần hoặc khôi phục một đối tượng đã kết thúc.
- **Dùng thời gian thực và `sleep` tùy ý:** test khó tái hiện và phụ thuộc tải môi trường.
- **Chờ vô hạn với xử lý bất đồng bộ:** test không có tiêu chí kết thúc rõ ràng.
- **Không kiểm tra tác động phụ:** trạng thái đúng nhưng tồn kho, số dư, thông báo hoặc audit sai.
- **Đưa chi tiết nội bộ không ổn định vào test nghiệp vụ:** test dễ hỏng khi triển khai thay đổi dù hành vi không đổi.
- **Không truy vết sự kiện:** thiếu event ID hoặc correlation ID khiến khó tìm nguyên nhân trong log phân tán.

## 15. Quy trình xác định trạng thái và sự kiện kích hoạt

1. **Chọn đối tượng và phạm vi nghiệp vụ.** Xác định thực thể nào có vòng đời hoặc hành vi phụ thuộc trạng thái.
2. **Liệt kê trạng thái có ý nghĩa.** Mô tả điều kiện để đối tượng được xem là ở từng trạng thái và hành động được phép.
3. **Chọn nguồn quan sát.** Xác định API, dữ liệu, sự kiện hoặc hành vi nào là nguồn có thẩm quyền; ghi độ trễ được phép.
4. **Liệt kê sự kiện kích hoạt.** Xác định tác nhân, nguồn, payload, thời điểm và cách tái hiện từng sự kiện.
5. **Xác định guard và quy tắc.** Ghi điều kiện cần đúng để chuyển đổi, cùng cách xử lý khi điều kiện không đạt.
6. **Mô tả chuyển đổi và tác động.** Nêu trạng thái trước, sự kiện, trạng thái sau, dữ liệu và tác động phụ.
7. **Xác định chuyển đổi bị cấm.** Chọn các hành động không hợp lệ, sự kiện sai đối tượng, sai thứ tự hoặc trạng thái kết thúc.
8. **Thiết kế test case.** Chuẩn bị trạng thái ban đầu, kích hoạt sự kiện và ghi kết quả mong đợi cụ thể.
9. **Bổ sung rủi ro bất đồng bộ.** Kiểm tra sự kiện lặp, đến trễ, chạy đồng thời, timeout và phục hồi khi phù hợp.
10. **Xác định mức bao phủ.** Chọn state, transition, transition-pair hoặc chuỗi theo mức rủi ro.
11. **Thiết lập bằng chứng và truy vết.** Lưu ID đối tượng, event/correlation ID, thời điểm, nguồn quan sát và liên kết tới yêu cầu.
12. **Cập nhật khi quy tắc thay đổi.** Rà soát lại mô hình, test case và bằng chứng cần thu thập.

### Mẫu bảng mô hình trạng thái

| Trạng thái hiện tại | Sự kiện / hành động | Guard | Trạng thái tiếp theo | Tác động | Điểm quan sát |
|---|---|---|---|---|---|
| `STATE_A` | `EVENT_X` | Điều kiện đã xác nhận | `STATE_B` | Dữ liệu hoặc tác động nghiệp vụ | API / event / dữ liệu |
| `STATE_A` | `EVENT_Y` | Guard không đạt | Không đổi hoặc trạng thái lỗi theo hợp đồng | Không có tác động cấm | Phản hồi và trạng thái sau |

### Mẫu ma trận trạng thái và hành động

| Trạng thái | Hành động được phép | Hành động bị từ chối | Kỳ vọng quan sát |
|---|---|---|---|
| `STATE_A` | Danh sách hành động hợp lệ | Danh sách hành động không hợp lệ | Trạng thái, phản hồi và tác động |

## 16. Tự rà soát trước khi bàn giao test case

Trước khi chuyển sang chuẩn bị và thực thi, hãy xác nhận:

- Đối tượng và phạm vi trạng thái được xác định rõ.
- Mỗi trạng thái có ý nghĩa nghiệp vụ và dấu hiệu quan sát được.
- Nguồn sự thật, điểm quan sát và độ trễ cập nhật đã được xác định.
- Sự kiện kích hoạt nêu rõ nguồn, tác nhân, payload và thời điểm.
- Command và event được phân biệt khi hợp đồng cần phân biệt.
- Mỗi chuyển đổi có trạng thái trước, guard, trạng thái sau và tác động phụ.
- Có test cho chuyển đổi hợp lệ và các trường hợp bị từ chối quan trọng.
- Sự kiện lặp, đến trễ, sai thứ tự hoặc đồng thời được xem xét theo rủi ro.
- Test bất đồng bộ có timeout và điều kiện hoàn tất rõ ràng.
- Kết quả mong đợi có thể quan sát, có oracle và bằng chứng truy vết.
- Mức bao phủ trạng thái/chuyển đổi phù hợp với tác động của lỗi.

Khi trạng thái và sự kiện được định nghĩa rõ, người kiểm thử có thể xác định chính xác tiền điều kiện, kích hoạt đúng hành vi và quan sát kết quả ở nguồn đáng tin cậy. Điều đó giúp phát hiện lỗi chuyển trạng thái, sự kiện không hợp lệ và tác động phụ sai, đồng thời giữ test case gắn với quy tắc nghiệp vụ trong suốt vòng đời thay đổi của hệ thống.
