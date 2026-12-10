# Thiết kế test cho sự kiện không hợp lệ tại từng trạng thái

Một sự kiện có thể hợp lệ trong trạng thái này nhưng không hợp lệ trong trạng thái khác. Ví dụ, `ShipOrder` chỉ nên được chấp nhận khi đơn đã sẵn sàng bàn giao; cùng sự kiện đó phải bị từ chối nếu đơn còn chờ thanh toán, đã giao hoặc đã hủy. Nếu chỉ kiểm tra một vài luồng thành công, nhóm có thể bỏ sót lỗi hệ thống cho phép hành động sai trạng thái, làm thay đổi dữ liệu hoặc phát tác động phụ ngoài ý muốn.

Thiết kế kiểm thử cho sự kiện không hợp lệ cần xem xét **từng cặp trạng thái hiện tại và sự kiện**, sau đó xác định vì sao sự kiện không hợp lệ, hệ thống phải phản hồi thế nào và những điều gì tuyệt đối không được xảy ra. Cách làm này giúp kiểm tra quy tắc chuyển trạng thái, bảo vệ dữ liệu và khả năng xử lý an toàn khi thông điệp đến lặp, đến trễ hoặc sai thứ tự.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kỳ vọng và khả năng truy vết rõ ràng. Bài học này trình bày phương pháp xây dựng ma trận trạng thái-sự kiện, chọn các trường hợp âm có ý nghĩa, xác định kết quả mong đợi và thu thập bằng chứng.

## 1. Sự kiện không hợp lệ trong một trạng thái là gì?

Một sự kiện không hợp lệ tại một trạng thái là sự kiện mà hệ thống không được phép xử lý theo cách làm thay đổi đối tượng sang trạng thái hoặc tạo tác động nghiệp vụ trái với quy tắc hiện hành.

Ví dụ, một đơn hàng có thể có vòng đời giản lược:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: SubmitOrder
    PENDING_PAYMENT --> PAID: PaymentSucceeded
    PENDING_PAYMENT --> CANCELLED: PaymentFailed / Expired
    PAID --> PACKING: StartPacking
    PACKING --> SHIPPED: ShipOrder
    SHIPPED --> DELIVERED: DeliveryConfirmed
    PAID --> REFUNDED: RefundApproved
    CANCELLED --> [*]
    DELIVERED --> [*]
    REFUNDED --> [*]
```

Theo mô hình minh họa, `DeliveryConfirmed` có ý nghĩa khi đơn ở `SHIPPED`. Nếu nhận sự kiện này khi đơn còn `PENDING_PAYMENT`, hệ thống phải xử lý theo chính sách sự kiện không hợp lệ. Tương tự, `PaymentSucceeded` đến sau khi đơn đã `CANCELLED` cần được kiểm tra riêng vì giao dịch có thể đã thực sự xảy ra ở cổng thanh toán nhưng thông điệp được gửi về muộn.

Không phải mọi sự kiện không phù hợp trạng thái đều giống nhau. Có sự kiện cần bị từ chối ngay; có sự kiện trùng cần được xác nhận là đã xử lý mà không tạo tác động lần hai; có sự kiện đến sai thứ tự cần được giữ để xử lý sau; có sự kiện tài chính đến muộn cần đưa vào đối soát. Kỳ vọng phải dựa trên hợp đồng nghiệp vụ và tích hợp, không suy ra chỉ từ tên sự kiện.

## 2. Phân biệt sự kiện không hợp lệ với chuyển đổi không được định nghĩa

Trong mô hình trạng thái, một chuyển đổi thường được mô tả bằng trạng thái hiện tại, sự kiện, guard và trạng thái kế tiếp. Nếu không có chuyển đổi được định nghĩa cho một cặp trạng thái-sự kiện, không thể tự động kết luận rằng hệ thống phải bỏ qua, trả lỗi hay đưa thông điệp vào hàng đợi xử lý lại.

Nhóm cần xác định chính sách cho từng loại:

- **Không được phép ở trạng thái hiện tại:** sự kiện không thuộc các chuyển đổi hợp lệ của trạng thái đó, ví dụ `ShipOrder` khi đơn đang `PENDING_PAYMENT`.
- **Sự kiện đúng loại nhưng guard không đạt:** ví dụ `PaymentSucceeded` đến với số tiền hoặc loại tiền không khớp.
- **Sự kiện sai định dạng hoặc thiếu dữ liệu:** payload thiếu mã đơn, event ID hoặc trường bắt buộc.
- **Sự kiện không xác thực:** chữ ký sai, nguồn gửi không đáng tin cậy hoặc tác nhân không có quyền.
- **Sự kiện trùng:** cùng event ID hoặc idempotency key đã được xử lý.
- **Sự kiện cũ hoặc đến sai thứ tự:** phiên bản, sequence number hoặc thời điểm không phù hợp với trạng thái hiện tại.
- **Sự kiện tham chiếu sai đối tượng:** mã đơn, tài khoản hoặc giao dịch không khớp đối tượng đang xử lý.
- **Sự kiện cạnh tranh:** hai sự kiện hợp lệ riêng lẻ nhưng đến đồng thời và chỉ một thứ tự xử lý được phép.

Việc phân loại giúp tránh gộp mọi trường hợp vào một test case “gửi event sai”. Mỗi loại có thể có mã phản hồi, chính sách retry, audit và tác động mong đợi khác nhau.

## 3. Xây dựng ma trận trạng thái-sự kiện

Ma trận trạng thái-sự kiện (*state-event matrix*) liệt kê trạng thái ở hàng và loại sự kiện ở cột. Mỗi ô thể hiện sự kiện đó được phép, không được phép, có điều kiện hay không áp dụng trong trạng thái tương ứng.

Ký hiệu gợi ý:

- `A`: được phép khi guard tương ứng đạt.
- `C`: có điều kiện; cần xác minh guard hoặc chính sách bổ sung.
- `I`: không hợp lệ trong trạng thái này theo quy tắc đã xác nhận.
- `D`: trùng lặp; xử lý idempotent theo hợp đồng.
- `N/A`: không áp dụng hoặc không thể xảy ra trong miền mô hình.

Ví dụ cho vòng đời đơn hàng:

| Trạng thái | SubmitOrder | PaymentSucceeded | PaymentFailed | StartPacking | ShipOrder | DeliveryConfirmed | CancelOrder | RefundApproved |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| `DRAFT` | A | I | I | I | I | I | C | I |
| `PENDING_PAYMENT` | I | A | A | I | I | I | C | I |
| `PAID` | I | D | I | A | I | I | C | A |
| `PACKING` | I | D | I | D | A | I | C | C |
| `SHIPPED` | I | D | I | I | D | A | I | C |
| `DELIVERED` | I | D | I | I | I | D | I | C |
| `CANCELLED` | I | C | C | I | I | I | D | C |
| `REFUNDED` | I | D | I | I | I | I | I | D |

Đây là ma trận minh họa, không phải chính sách chung cho mọi hệ thống. Chẳng hạn, một số sản phẩm cho phép hủy ở trạng thái `PACKING`, một số sản phẩm không cho phép hoàn tiền sau giao hàng, và một số cổng thanh toán gửi thông báo xác nhận lặp. Các ô `C` cần được chủ sở hữu nghiệp vụ xác nhận rõ; không nên tự biến chúng thành `A` hoặc `I`.

### Cách đọc một ô trong ma trận

Với mỗi ô, hãy trả lời:

1. Sự kiện này có thể xảy ra trong trạng thái hiện tại không?
2. Nếu được phép, guard nào phải đạt?
3. Nếu không được phép, hệ thống từ chối, bỏ qua, lưu để đối soát hay chờ xử lý sau?
4. Trạng thái sau xử lý phải là gì?
5. Dữ liệu, tài nguyên và sự kiện đầu ra nào phải giữ nguyên hoặc được cập nhật?
6. Có cần ghi audit, retry, quarantine hoặc cảnh báo không?

Một ô `I` cần được chuyển thành ít nhất một test condition có trạng thái trước và sự kiện xác định. Nếu nhiều loại dữ liệu sai có cách xử lý khác nhau, tạo các test case riêng cho từng loại.

### Phân biệt `I`, `D` và `C`

Không nên coi sự kiện trùng (`D`) giống một sự kiện bất hợp lệ thông thường (`I`). Với sự kiện trùng, hệ thống thường cần nhận diện lần xử lý trước và tránh lặp tác động. Phản hồi có thể là thành công idempotent hoặc xác nhận đã xử lý.

Ô `C` có nghĩa quyết định phụ thuộc điều kiện bổ sung. Ví dụ, `RefundApproved` có thể chỉ hợp lệ khi giao dịch đã thanh toán, yêu cầu hoàn tiền đã được phê duyệt và số tiền hoàn chưa vượt số tiền còn có thể hoàn. Cần mô hình hóa guard, sau đó kiểm tra cả trường hợp guard đạt và không đạt.

## 4. Xác định chính sách khi nhận sự kiện không hợp lệ

Trước khi viết expected result, hãy xác định hệ thống cần làm gì với sự kiện. Các chính sách thường gặp gồm:

| Chính sách | Ý nghĩa | Bằng chứng cần kiểm tra |
|---|---|---|
| Từ chối đồng bộ | Trả lỗi ngay cho bên gửi | Mã/trạng thái phản hồi, trạng thái đối tượng không đổi |
| Bỏ qua có kiểm soát | Không áp dụng sự kiện và có thể ghi nhận lý do | Không có chuyển đổi/tác động phụ; log hoặc metric theo hợp đồng |
| Xác nhận idempotent | Xác nhận sự kiện đã được xử lý trước đó | Không tạo tác động trùng; phản hồi phù hợp hợp đồng |
| Đưa vào hàng đợi retry | Tạm thời chưa xử lý vì điều kiện hoặc phụ thuộc chưa sẵn sàng | Retry policy, số lần thử, trạng thái thông điệp và giới hạn thời gian |
| Cách ly (*quarantine*) hoặc dead-letter | Không tiếp tục thử tự động với thông điệp không thể xử lý | Thông điệp được lưu, lý do và khả năng truy vết |
| Đưa vào đối soát | Sự kiện có thể phản ánh giao dịch thật nhưng mâu thuẫn trạng thái nội bộ | Hồ sơ đối soát, cảnh báo, không tự áp dụng chuyển đổi bị cấm |

Không có một chính sách duy nhất phù hợp mọi loại event. Một payload sai định dạng có thể bị từ chối ngay; một thông điệp thanh toán đến sau khi đơn đã hủy có thể cần đối soát; một thông điệp trùng có thể được xác nhận mà không xử lý lần hai.

### Kết quả mong đợi khi sự kiện bị từ chối

Nếu chính sách quy định từ chối và không thay đổi nghiệp vụ, test case thường phải xác minh đồng thời:

- Trạng thái đối tượng sau xử lý bằng trạng thái trước.
- Các thuộc tính nghiệp vụ không bị cập nhật ngoài ý muốn.
- Không tạo bản ghi hoặc giao dịch mới trái phép.
- Không giữ, giải phóng hoặc tiêu thụ tài nguyên sai.
- Không phát sự kiện đầu ra biểu thị một chuyển đổi thành công.
- Phản hồi hoặc trạng thái thông điệp đúng hợp đồng.
- Audit/log ghi nhận đủ thông tin nếu chính sách yêu cầu.

Không nên mặc định “không có thay đổi nào” cho mọi trường hợp. Một sự kiện bị từ chối vẫn có thể tạo audit record, tăng bộ đếm bảo mật hoặc được đưa vào hàng đợi đối soát. Hãy phân biệt dữ liệu nghiệp vụ của đối tượng với dấu vết vận hành được phép tạo.

## 5. Thiết kế kiểm thử theo từng trạng thái

Thay vì chỉ lập danh sách sự kiện không hợp lệ toàn cục, hãy đi lần lượt từng trạng thái có thể đạt tới và hỏi sự kiện nào không được phép tại đó. Cách này phát hiện các lỗ hổng như một hành động bị cấm ở hầu hết trạng thái nhưng vô tình được chấp nhận ở một trạng thái hiếm.

### Trạng thái `DRAFT`

Đơn đang được soạn và chưa gửi thanh toán. Theo mô hình minh họa, các sự kiện như `PaymentSucceeded`, `StartPacking`, `ShipOrder` và `DeliveryConfirmed` đều không hợp lệ.

Các test case nên xác minh:

- Sự kiện giao hàng không thể đưa đơn chưa thanh toán sang `DELIVERED`.
- Thông điệp thanh toán không gắn với một phiên thanh toán hợp lệ không thể xác nhận đơn.
- Không phát sự kiện `OrderPaid`, `ShipmentCreated` hoặc tác động tương ứng.
- Dữ liệu bản nháp vẫn nguyên vẹn, trừ audit hoặc dấu vết được quy định.

### Trạng thái `PENDING_PAYMENT`

Đơn đang chờ thanh toán. Các sự kiện như `StartPacking`, `ShipOrder` và `DeliveryConfirmed` không hợp lệ. `PaymentSucceeded` và `PaymentFailed` chỉ hợp lệ khi dữ liệu giao dịch được xác thực và đúng đơn.

Các test case nên kiểm tra:

- Gửi `ShipOrder` khi chưa thanh toán: từ chối, không tạo vận đơn.
- Gửi `DeliveryConfirmed`: từ chối, không đánh dấu đã giao.
- Gửi `PaymentSucceeded` với số tiền hoặc tiền tệ sai: guard không đạt, không chuyển sang `PAID`.
- Gửi sự kiện thanh toán có chữ ký không hợp lệ: không ghi nhận thanh toán.

### Trạng thái `PAID`

Đơn đã thanh toán và chờ xử lý tiếp. Sự kiện `PaymentSucceeded` lặp phải được xử lý idempotent. `ShipOrder` có thể chưa hợp lệ nếu đơn chưa qua bước đóng gói.

Các test case nên kiểm tra:

- Sự kiện thanh toán lặp không tăng số giao dịch logic hoặc số tiền đã thu.
- `DeliveryConfirmed` trước khi giao hàng bị từ chối.
- `ShipOrder` trước `StartPacking` bị từ chối nếu mô hình yêu cầu đóng gói trước.
- Sự kiện hoàn tiền chỉ được chấp nhận khi guard hoàn tiền đạt.

### Trạng thái `PACKING`

Đơn đang được chuẩn bị. Theo mô hình ví dụ, `StartPacking` lặp có thể là sự kiện trùng hoặc hành động không hợp lệ tùy hợp đồng; `DeliveryConfirmed` không được chấp nhận vì chưa bàn giao.

Các test case nên xác minh:

- Không tạo hai phiên đóng gói hoặc hai lệnh lấy hàng khi nhận cùng lệnh lặp.
- Không xác nhận giao hàng khi chưa có thông tin bàn giao.
- Không giải phóng hàng đã giữ chỉ vì nhận sự kiện thanh toán lặp.
- Nếu hủy được cho phép trong lúc đóng gói, kiểm tra guard và quy trình dừng đóng gói riêng.

### Trạng thái `SHIPPED`

Đơn đã bàn giao cho đơn vị vận chuyển. `StartPacking` hoặc `ShipOrder` lặp cần được xử lý theo chính sách idempotency; sự kiện xác nhận thanh toán không được làm thay đổi trạng thái giao hàng.

Các test case nên xác minh:

- Không tạo vận đơn thứ hai do sự kiện bàn giao lặp.
- Không quay lại `PACKING` do một sự kiện cũ đến trễ.
- Chỉ `DeliveryConfirmed` có dữ liệu giao nhận hợp lệ mới đưa đơn sang `DELIVERED`.
- Sự kiện hủy không được chấp nhận nếu hợp đồng cấm hủy sau khi bàn giao; nếu có quy trình chặn giao hoặc trả hàng, kiểm tra theo quy trình đó.

### Trạng thái `DELIVERED`

Đơn đã giao. Các sự kiện `ShipOrder`, `StartPacking` hoặc `DeliveryConfirmed` lặp không được tạo tác động giao hàng lần nữa. Yêu cầu hoàn tiền hoặc trả hàng có thể là quy trình riêng.

Các test case nên xác minh:

- Không tạo lần giao thứ hai.
- Không thay đổi thời điểm giao đã xác nhận khi nhận sự kiện cũ.
- Không cho phép hủy theo luồng thông thường nếu chính sách không cho phép.
- Yêu cầu hoàn tiền chỉ đi qua guard và quy trình được phê duyệt.

### Trạng thái `CANCELLED`

Đơn đã hủy. Các sự kiện đóng gói, giao hàng hoặc thanh toán thành công đến muộn cần được xử lý theo chính sách đã xác nhận. Đặc biệt, không được tự động hồi sinh đơn nếu không có quy tắc cho phép.

Các test case nên xác minh:

- `ShipOrder` không tạo vận đơn cho đơn đã hủy.
- `PaymentSucceeded` đến muộn không tự đưa đơn về `PAID`; nếu giao dịch thật đã thành công, tạo mục đối soát hoặc quy trình hoàn tiền theo hợp đồng.
- `PaymentFailed` lặp không giải phóng hàng hoặc cập nhật số dư thêm lần nữa.
- `CancelOrder` lặp không lặp tác động giải phóng tài nguyên.

### Trạng thái `REFUNDED`

Đơn đã hoàn tiền theo quy trình. Sự kiện hoàn tiền lặp phải được xử lý idempotent; các sự kiện giao hàng hoặc thu tiền cũ không được tạo tác động trái với trạng thái cuối.

Các test case nên xác minh:

- Không hoàn cùng một giao dịch hai lần.
- Không ghi nhận thanh toán mới từ thông điệp cũ nếu không có giao dịch mới hợp lệ.
- Không phát lệnh giao hàng sau hoàn tiền nếu chính sách không cho phép.
- Audit và số tiền hoàn phản ánh đúng một lần xử lý.

## 6. Tạo test case cụ thể từ ô không hợp lệ

Mỗi test case âm nên cô lập cặp trạng thái-sự kiện cần kiểm tra. Tiền điều kiện phải chứng minh đối tượng đang ở đúng trạng thái trước khi gửi sự kiện. Nếu đồng thời làm sai nhiều điều kiện, kết quả có thể không cho biết hệ thống đã bảo vệ đúng quy tắc nào.

Ví dụ:

| ID | Trạng thái trước | Sự kiện không hợp lệ | Kết quả mong đợi chính | Tác động cần xác minh |
|---|---|---|---|---|
| INV-ST-01 | `DRAFT` | `ShipOrder` | Từ chối theo hợp đồng | Không tạo vận đơn; trạng thái vẫn `DRAFT` |
| INV-ST-02 | `PENDING_PAYMENT` | `DeliveryConfirmed` | Từ chối | Không ghi thời điểm giao; trạng thái không đổi |
| INV-ST-03 | `PAID` | `DeliveryConfirmed` trước khi đóng gói/bàn giao | Từ chối | Không phát sự kiện giao thành công |
| INV-ST-04 | `PACKING` | `DeliveryConfirmed` | Từ chối | Không đánh dấu `DELIVERED`; không tạo biên nhận giao |
| INV-ST-05 | `SHIPPED` | `StartPacking` cũ | Từ chối hoặc xác nhận trùng theo hợp đồng | Không mở phiên đóng gói mới |
| INV-ST-06 | `DELIVERED` | `ShipOrder` | Từ chối hoặc xác nhận idempotent nếu là bản tin trùng đã xử lý | Không tạo vận đơn mới |
| INV-ST-07 | `CANCELLED` | `ShipOrder` | Từ chối | Không bàn giao hàng; không tạo vận đơn |
| INV-ST-08 | `REFUNDED` | `RefundApproved` lặp cùng giao dịch | Xác nhận đã xử lý hoặc từ chối trùng theo hợp đồng | Tổng tiền hoàn không tăng; không tạo giao dịch hoàn thứ hai |

Các kỳ vọng chi tiết như mã lỗi, trạng thái thông điệp, loại audit hoặc quy trình đối soát phải lấy từ hợp đồng của sản phẩm. Bảng trên chỉ minh họa cấu trúc và cách cô lập mục tiêu.

### Mẫu Given–When–Then cho sự kiện sai trạng thái

```gherkin
Scenario: Không bàn giao đơn hàng khi đơn vẫn chờ thanh toán
  Given đơn hàng order-204 đang ở trạng thái PENDING_PAYMENT
  And đơn chưa có vận đơn
  When hệ thống nhận sự kiện ShipOrder cho order-204
  Then sự kiện bị từ chối theo hợp đồng
  And trạng thái đơn hàng vẫn là PENDING_PAYMENT
  And không có vận đơn mới được tạo
```

Kịch bản nêu rõ trạng thái trước, sự kiện kích hoạt và ba kỳ vọng độc lập: phản hồi, trạng thái và tác động phụ. Nếu hệ thống xử lý bất đồng bộ, cần bổ sung điều kiện chờ và thời hạn quan sát theo hợp đồng.

## 7. Kiểm tra guard không đạt tại một trạng thái vốn cho phép sự kiện

Không phải mọi sự kiện bị từ chối đều sai trạng thái. Một sự kiện có thể hợp lệ về loại nhưng không đạt guard. Ví dụ, `PaymentSucceeded` là loại sự kiện được phép ở `PENDING_PAYMENT`, nhưng payload có thể sai số tiền, tiền tệ, mã đơn hoặc chữ ký.

Hãy tách hai mục tiêu:

- **Kiểm tra tương thích trạng thái:** sự kiện có được phép ở trạng thái hiện tại không?
- **Kiểm tra guard:** khi sự kiện được phép về loại, các điều kiện đi kèm có đạt không?

Ví dụ với `PENDING_PAYMENT`:

| ID | Trạng thái trước | Sự kiện | Guard cố ý không đạt | Kỳ vọng |
|---|---|---|---|---|
| GUARD-01 | `PENDING_PAYMENT` | `PaymentSucceeded` | Mã đơn không khớp | Không xác nhận đơn; ghi nhận/từ chối theo hợp đồng |
| GUARD-02 | `PENDING_PAYMENT` | `PaymentSucceeded` | Số tiền thấp hơn số phải thu | Không chuyển sang `PAID` |
| GUARD-03 | `PENDING_PAYMENT` | `PaymentSucceeded` | Tiền tệ không khớp | Không ghi nhận thanh toán hợp lệ |
| GUARD-04 | `PENDING_PAYMENT` | `PaymentSucceeded` | Chữ ký hoặc nguồn gửi không hợp lệ | Không cập nhật trạng thái; xử lý theo chính sách bảo mật |
| GUARD-05 | `PENDING_PAYMENT` | `PaymentSucceeded` | Giao dịch đã bị hủy hoặc không còn hợp lệ | Không xác nhận đơn; có thể đưa vào đối soát |

Khi kiểm tra một guard, giữ các điều kiện khác hợp lệ để cô lập nguyên nhân. Ví dụ, khi kiểm tra sai tiền tệ, mã đơn, chữ ký và số tiền cần hợp lệ theo cách hệ thống định nghĩa để test không thất bại trước ở một guard khác.

## 8. Sự kiện trùng, cũ và sai thứ tự

### Sự kiện trùng

Một thông điệp được gửi lại có thể mang cùng event ID, transaction ID hoặc idempotency key. Cần xác định hệ thống dùng khóa nào để nhận diện trùng. Test nên gửi cùng thông điệp nhiều lần và kiểm tra:

- Trạng thái không bị chuyển đổi lặp.
- Giao dịch logic chỉ được ghi nhận một lần.
- Tài nguyên không bị giữ hoặc giải phóng nhiều lần.
- Không phát thông báo hoặc event đầu ra trùng ngoài hợp đồng.
- Phản hồi cho lần gửi lại đúng chính sách.

Hai payload giống nhau nhưng có event ID khác nhau không nhất thiết được xem là trùng. Ngược lại, cùng event ID nhưng payload bị sửa có thể phải bị từ chối hoặc cảnh báo. Cần ghi rõ khóa idempotency và cách xử lý xung đột.

### Sự kiện cũ hoặc đến sai thứ tự

Sự kiện có thể mang `occurred_at`, sequence number hoặc version của đối tượng. Nếu một sự kiện cũ đến sau sự kiện mới, hệ thống cần tránh làm trạng thái quay lui ngoài ý muốn.

Ví dụ, sau khi đơn đã `SHIPPED`, một thông điệp `PackingStarted` cũ được giao lại. Test cần xác minh nó không đưa đơn trở lại `PACKING`. Nếu hệ thống lưu sự kiện để audit, bản ghi đó không đồng nghĩa với việc chuyển trạng thái được chấp nhận.

### Sự kiện đến muộn nhưng phản ánh việc thật đã xảy ra

Đây là trường hợp cần thận trọng. Ví dụ, đơn đã `CANCELLED` do hết thời gian chờ nhưng cổng thanh toán thực tế đã thu tiền trước đó; thông báo thành công chỉ đến sau. Sự kiện không phù hợp trạng thái nội bộ, nhưng giao dịch ngoài có thể là thật.

Kỳ vọng không nên đơn giản là xóa hoặc bỏ qua thông điệp. Hợp đồng có thể yêu cầu tạo mục đối soát, hoàn tiền, cảnh báo vận hành hoặc trạng thái ngoại lệ. Test phải xác minh hệ thống không tự khôi phục luồng giao hàng trong khi vẫn bảo toàn khả năng xử lý nghĩa vụ tài chính.

## 9. Kiểm tra sự kiện đồng thời và tranh chấp chuyển trạng thái

Hai sự kiện có thể được xử lý gần như cùng lúc. Ví dụ, `CancelOrder` và `PaymentSucceeded` cùng đến khi đơn đang `PENDING_PAYMENT`. Mỗi sự kiện riêng lẻ có thể hợp lệ theo một điều kiện, nhưng kết quả cuối phụ thuộc thứ tự xử lý hoặc quy tắc phân xử.

Trước khi viết test, cần xác định:

- Hệ thống xử lý tuần tự theo từng đơn hay cho phép nhiều worker cùng xử lý?
- Cơ chế nào bảo vệ cập nhật trạng thái: transaction, optimistic locking, version hoặc khóa phân tán?
- Nếu hai sự kiện cạnh tranh, sự kiện nào thắng hoặc quy trình nào xử lý mâu thuẫn?
- Có thể tạo trạng thái cuối không nhất quán giữa đơn hàng, thanh toán và tồn kho không?

Test đồng thời cần kiểm tra các bất biến, ví dụ:

- Một đơn không thể vừa bị hủy vừa được xác nhận đã thanh toán theo hai luồng xung đột mà không có quy trình đối soát.
- Một chỗ hàng chỉ được giải phóng hoặc tiêu thụ theo đúng một kết quả cuối.
- Không có hai bản ghi giao dịch logic cho cùng một thanh toán.
- Trạng thái cuối cùng phù hợp quy tắc phân xử và dữ liệu liên quan nhất quán.

Không nên yêu cầu một thứ tự thắng cụ thể nếu hợp đồng không quy định thứ tự. Trong trường hợp đó, xác minh tập kết quả được phép và các bất biến phải luôn đúng.

## 10. Xác minh trạng thái không đổi và không có tác động phụ

Một test âm thường thất bại nếu chỉ kiểm tra phản hồi từ chối. Hệ thống có thể trả lỗi nhưng vẫn cập nhật một phần dữ liệu trước khi phát hiện sự kiện không hợp lệ. Vì vậy, cần chụp trạng thái trước và sau, rồi so sánh các thuộc tính thuộc phạm vi.

### Những gì cần so sánh

| Nhóm | Trước sự kiện | Kỳ vọng sau sự kiện bị từ chối |
|---|---|---|
| Trạng thái chính | `PENDING_PAYMENT` | Vẫn `PENDING_PAYMENT` |
| Thuộc tính nghiệp vụ | Tổng tiền, thời điểm thanh toán, địa chỉ | Không thay đổi ngoài quy tắc được phép |
| Bản ghi liên quan | Giao dịch, vận đơn, lịch sử chuyển trạng thái | Không tạo bản ghi trái phép hoặc bản ghi trùng |
| Tài nguyên | Số chỗ, tồn kho, hạn mức, số dư | Không giữ/giải phóng/tiêu thụ sai |
| Event đầu ra | Sự kiện đã phát trước đó | Không phát event biểu thị chuyển đổi bị cấm |
| Dấu vết vận hành | Audit/log trước đó | Có thể thêm audit/log từ chối nếu hợp đồng yêu cầu |

Không nên so sánh toàn bộ bản ghi byte-for-byte nếu hệ thống có các trường vận hành như `updated_at`, retry counter hoặc audit timestamp được phép thay đổi. Hãy xác định rõ thuộc tính nghiệp vụ phải giữ nguyên và thuộc tính vận hành được phép cập nhật.

### Kiểm tra tính nguyên tử

Nếu xử lý sự kiện gồm nhiều bước, một lỗi ở bước cuối có thể để lại thay đổi một phần. Test nên xác minh transaction rollback hoặc cơ chế bù (*compensation*) hoạt động theo thiết kế. Ví dụ, nếu hệ thống đã giữ chỗ nhưng sau đó từ chối thanh toán, chỗ cần được giải phóng đúng một lần nếu quy tắc yêu cầu.

Đối với event handler bất đồng bộ, kiểm tra cả trạng thái thông điệp: được ACK, retry hay chuyển dead-letter. Một event bị từ chối nghiệp vụ không nên bị retry vô hạn nếu lỗi không thể tự khắc phục; một lỗi tạm thời của dịch vụ phụ thuộc có thể cần retry. Hai tình huống cần được phân biệt.

## 11. Xác định điểm quan sát và bằng chứng

Để kết luận sự kiện đã bị xử lý đúng, cần xác định nơi quan sát có thẩm quyền và lưu đủ dấu vết để tái hiện.

| Mục tiêu | Bằng chứng phù hợp |
|---|---|
| Trạng thái trước/sau | API nguồn sự thật hoặc bản ghi trạng thái được phê duyệt |
| Phản hồi từ chối | HTTP/status code, mã lỗi nghiệp vụ và response body theo hợp đồng |
| Không tạo giao dịch hoặc vận đơn | Truy vấn theo aggregate ID và transaction/event ID |
| Không phát event đầu ra | Event probe, test broker hoặc event log có correlation ID |
| Xử lý trùng | Event ID, idempotency key và số lượng tác động logic |
| Retry/quarantine | Trạng thái message, số lần thử, dead-letter record và lý do |
| Đối soát | Case ID, giao dịch ngoài, đơn hàng và trạng thái xử lý |
| Kiểm toán | Actor, nguồn, thời điểm, loại sự kiện và kết quả xử lý |

Nên lưu tối thiểu aggregate ID, event ID, correlation ID, payload đã loại bỏ bí mật, thời điểm nhận và thời điểm xử lý. Không ghi token, mật khẩu, khóa bí mật hoặc dữ liệu nhạy cảm không cần thiết vào báo cáo kiểm thử.

## 12. Chọn mức bao phủ cho sự kiện không hợp lệ

Một mô hình có thể có nhiều trạng thái và nhiều loại sự kiện; kiểm tra mọi tổ hợp có thể tốn kém. Cần chọn mức bao phủ dựa trên rủi ro và quy tắc.

- **Bao phủ trạng thái-sự kiện:** mỗi cặp quan trọng trong ma trận đã được kiểm tra theo phân loại hợp lệ/không hợp lệ.
- **Bao phủ chuyển đổi âm:** mỗi loại chuyển đổi bị cấm quan trọng đã có test chứng minh bị từ chối.
- **Bao phủ guard:** từng điều kiện bảo vệ quan trọng được kiểm tra cả khi đạt và không đạt.
- **Bao phủ sự kiện lặp và thứ tự:** các sự kiện trùng, cũ, đến muộn và sai thứ tự được kiểm tra tại trạng thái có rủi ro.
- **Bao phủ tác động phụ:** các bất biến về tiền, tài nguyên, dữ liệu và thông báo được xác minh.
- **Bao phủ đồng thời:** các cặp sự kiện cạnh tranh quan trọng được kiểm tra khi hệ thống hỗ trợ xử lý song song.

Không cần tạo test cho mọi ô `I` nếu nhiều ô tương đương về cơ chế xử lý và rủi ro thấp, nhưng quyết định rút gọn cần có lý do. Với hành động ảnh hưởng tiền, quyền truy cập, dữ liệu không thể khôi phục hoặc tài nguyên hữu hạn, nên kiểm tra sâu hơn và không dựa vào một test đại diện duy nhất nếu các trạng thái có tác động khác nhau.

## 13. Quy trình thiết kế test âm theo ma trận

1. **Chốt mô hình trạng thái.** Xác định trạng thái có thể đạt tới, trạng thái kết thúc và điều kiện vào từng trạng thái.
2. **Lập danh mục sự kiện.** Liệt kê command, event ngoài, event nội bộ và sự kiện thời gian có thể tác động đối tượng.
3. **Tạo ma trận trạng thái-sự kiện.** Đánh dấu được phép, có điều kiện, không hợp lệ, trùng hoặc không áp dụng.
4. **Xác nhận chính sách cho từng loại ô.** Làm rõ từ chối, bỏ qua, retry, quarantine, idempotent hay đối soát.
5. **Chọn ô âm có ý nghĩa.** Ưu tiên cặp trạng thái-sự kiện có tác động lớn, có khả năng xảy ra hoặc từng gây lỗi.
6. **Cô lập nguyên nhân.** Giữ trạng thái và các điều kiện khác hợp lệ; chỉ thay đổi một yếu tố khi kiểm tra một guard cụ thể.
7. **Viết test case cụ thể.** Ghi trạng thái trước, event/payload, tác nhân, guard, kết quả và tác động phụ.
8. **Xác minh không thay đổi trái phép.** So sánh trạng thái và dữ liệu trước/sau; kiểm tra event đầu ra, tài nguyên và audit.
9. **Kiểm tra retry và bất đồng bộ.** Đặt timeout, điều kiện chờ và chính sách message rõ ràng.
10. **Bổ sung trường hợp lặp, cũ, sai thứ tự và đồng thời.** Chọn theo cơ chế tích hợp và rủi ro.
11. **Thiết lập truy vết.** Liên kết test case với quy tắc, ô ma trận và bằng chứng.
12. **Rà soát khi mô hình thay đổi.** Cập nhật các cặp trạng thái-sự kiện bị ảnh hưởng và chạy lại kiểm thử liên quan.

### Mẫu test case cho sự kiện không hợp lệ

| Trường | Nội dung cần ghi |
|---|---|
| ID | Mã test case duy nhất |
| Yêu cầu / quy tắc | Liên kết tới quy tắc chuyển trạng thái hoặc chính sách event |
| Trạng thái trước | Trạng thái quan sát được trước khi gửi sự kiện |
| Nguồn xác nhận trạng thái | API, bản ghi hoặc điểm quan sát có thẩm quyền |
| Sự kiện | Tên, event ID, aggregate ID và payload liên quan |
| Tác nhân / nguồn | Người dùng, dịch vụ ngoài, scheduler hoặc message broker |
| Loại không hợp lệ | Sai trạng thái, guard sai, payload sai, trùng, cũ, sai thứ tự hoặc không xác thực |
| Thao tác | Cách phát hoặc gửi sự kiện |
| Chính sách xử lý | Từ chối, bỏ qua, idempotent, retry, quarantine hoặc đối soát |
| Kết quả mong đợi | Phản hồi, trạng thái sau, dữ liệu và tác động phụ |
| Thời hạn quan sát | Đồng bộ hay bất đồng bộ; timeout hoặc thời hạn retry |
| Bằng chứng | Request/event/correlation ID, log, trạng thái và bản ghi liên quan |

### Mẫu ma trận rà soát

| Trạng thái | Sự kiện | Phân loại | Chính sách xử lý | Test case ID | Bằng chứng chính |
|---|---|---|---|---|---|
| `STATE_A` | `EVENT_X` | Không hợp lệ | Từ chối, trạng thái không đổi | `INV-001` | Response và snapshot trước/sau |
| `STATE_B` | `EVENT_Y` | Trùng | Idempotent | `INV-002` | Event ID và số tác động |
| `STATE_C` | `EVENT_Z` | Đến muộn | Đối soát | `INV-003` | Case ID và trạng thái đối soát |

## 14. Sai lầm thường gặp

- **Chỉ kiểm tra sự kiện hợp lệ:** bỏ sót các ô bị cấm trong từng trạng thái.
- **Dùng một test “event sai” cho mọi trạng thái:** không chứng minh từng cặp trạng thái-sự kiện được bảo vệ.
- **Coi mọi ô không có chuyển đổi là cùng một loại lỗi:** sự kiện trùng, đến muộn và payload sai có thể cần chính sách khác nhau.
- **Không xác minh trạng thái trước:** test có thể thất bại vì đối tượng không ở trạng thái dự kiến.
- **Chỉ kiểm tra mã lỗi:** bỏ sót cập nhật dữ liệu một phần hoặc tác động phụ.
- **Giả định mọi sự kiện bị từ chối đều không tạo dấu vết:** audit, retry hoặc đối soát có thể là hành vi bắt buộc.
- **Không cô lập guard:** nhiều điều kiện cùng sai khiến không biết quy tắc nào đã được kiểm tra.
- **Nhầm event được tiếp nhận với event được áp dụng:** ACK không nhất thiết có nghĩa chuyển trạng thái thành công.
- **Bỏ qua event ID và idempotency key:** không phát hiện tác động lặp.
- **Không kiểm tra thứ tự và cạnh tranh:** hai sự kiện có thể tạo trạng thái không nhất quán khi xử lý song song.
- **Retry vô hạn cho lỗi nghiệp vụ không thể khắc phục:** làm nghẽn hàng đợi và che khuất lỗi dữ liệu.
- **Không cập nhật ma trận khi thêm trạng thái hoặc sự kiện:** xuất hiện ô chưa được phân loại và chưa có test.

## 15. Tự rà soát trước khi bàn giao

Trước khi chuyển test case sang chuẩn bị và thực thi, hãy xác nhận:

- Danh sách trạng thái và sự kiện phản ánh mô hình đã được xác nhận.
- Ma trận có phân biệt được phép, có điều kiện, không hợp lệ, trùng và không áp dụng.
- Mỗi ô có điều kiện chưa rõ đã được làm rõ hoặc ghi nhận để chủ sở hữu quyết định.
- Test âm xác nhận trạng thái trước đúng như tiền điều kiện.
- Sự kiện được mô tả đủ nguồn, đối tượng, event ID và payload cần thiết.
- Expected result nêu rõ chính sách từ chối, idempotent, retry, quarantine hoặc đối soát.
- Trạng thái và dữ liệu nghiệp vụ không thay đổi trái phép.
- Tác động phụ, event đầu ra, tài nguyên và audit được kiểm tra theo hợp đồng.
- Có test cho guard không đạt, sự kiện trùng, đến muộn, sai thứ tự và đồng thời khi phù hợp.
- Kiểm thử bất đồng bộ có timeout và điều kiện hoàn tất rõ ràng.
- Test case có liên kết truy vết tới quy tắc và ô ma trận.

Thiết kế test cho sự kiện không hợp lệ theo từng trạng thái giúp chứng minh hệ thống bảo vệ đúng các ranh giới của vòng đời nghiệp vụ. Khi ma trận trạng thái-sự kiện, chính sách xử lý và bằng chứng được xác định rõ, nhóm có thể phát hiện hành động sai trạng thái, ngăn cập nhật trái phép và xử lý an toàn các thông điệp bất thường mà vẫn giữ khả năng truy vết tới yêu cầu nguồn.
