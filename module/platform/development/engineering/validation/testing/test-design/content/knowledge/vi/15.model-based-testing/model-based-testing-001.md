# Model-based testing và cách sinh test từ mô hình

## Mục tiêu

Model-based testing (MBT, kiểm thử dựa trên mô hình) sử dụng một mô hình có cấu trúc để mô tả hành vi hoặc quy tắc của hệ thống, sau đó dùng mô hình đó để thiết kế, sinh, thực thi hoặc đánh giá test. Mô hình có thể mô tả trạng thái và chuyển trạng thái, luồng hoạt động, quyết định, giao thức, dữ liệu hoặc tương tác giữa các thành phần. Khi mô hình phản ánh đúng yêu cầu, nhóm có thể tạo ra các chuỗi kiểm thử nhất quán và đo được mức bao phủ hành vi.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, MBT giúp biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, hành động, kết quả mong đợi và khả năng truy vết rõ ràng. Kỹ thuật này đặc biệt hữu ích khi hành vi phụ thuộc vào trạng thái trước đó, khi nhiều sự kiện có thể xảy ra theo các thứ tự khác nhau hoặc khi cần kiểm tra các đường đi dài mà việc viết test thủ công dễ bỏ sót.

Bài học trình bày cách chọn loại mô hình, xác định trạng thái, sự kiện, điều kiện và hành động, kiểm tra mô hình trước khi sinh test, lựa chọn tiêu chí bao phủ, tạo chuỗi test có thể thực thi, sử dụng mô hình làm oracle và duy trì liên kết với yêu cầu. Ví dụ xuyên suốt dùng vòng đời đơn hàng để minh họa cách sinh test từ cả chuyển trạng thái hợp lệ và không hợp lệ.

## 1. Model-based testing là gì?

MBT là cách tiếp cận trong đó một mô hình hành vi hoặc cấu trúc được dùng làm cơ sở để thiết kế và kiểm thử hệ thống. Mô hình mô tả một phần hành vi cần xác minh ở mức trừu tượng, chẳng hạn:

- Hệ thống đang ở trạng thái nào.
- Sự kiện hoặc hành động nào có thể xảy ra.
- Điều kiện nào cho phép một chuyển tiếp.
- Hành động hoặc đầu ra nào được mong đợi.
- Những trạng thái hoặc đường đi nào bị cấm.
- Các bất biến nào phải luôn được giữ.

Từ mô hình, nhóm có thể tạo chuỗi sự kiện, test data, expected state và assertion. Việc thực thi có thể tự động qua adapter kết nối mô hình với API, giao diện hoặc thiết bị; cũng có thể dùng mô hình để lập test thủ công.

### 1.1. Mô hình kiểm thử và hệ thống được kiểm thử

Mô hình kiểm thử (test model) là biểu diễn có chọn lọc của yêu cầu. Hệ thống được kiểm thử (System Under Test, SUT) là phần mềm hoặc thành phần thực tế mà test tác động.

Hai thứ này có vai trò khác nhau:

- Mô hình nêu hành vi được kỳ vọng theo yêu cầu.
- SUT thực hiện hành vi thực tế.
- Bộ điều khiển test chuyển các hành động trừu tượng thành lời gọi cụ thể đến SUT.
- Oracle so sánh kết quả quan sát với kết quả mà mô hình dự đoán.

Không được xây mô hình bằng cách sao chép nguyên trạng hành vi hiện tại của SUT rồi dùng chính mô hình đó làm chuẩn. Nếu SUT đang có lỗi, mô hình sẽ ghi lại lỗi và test có thể báo pass sai. Nguồn mô hình phải là yêu cầu, quy tắc nghiệp vụ, hợp đồng hoặc quyết định đã được phê duyệt.

### 1.2. MBT khác gì với viết test case thủ công?

Với cách viết thủ công, người kiểm thử tự chọn kịch bản, dữ liệu và kết quả mong đợi. Với MBT, các yếu tố này được suy ra hoặc hỗ trợ từ mô hình. Người kiểm thử vẫn cần hiểu nghiệp vụ và xác nhận mô hình; tự động sinh test không tự tạo ra yêu cầu đúng.

| Khía cạnh | Thiết kế thủ công | Model-based testing |
|---|---|---|
| Nguồn thiết kế | Yêu cầu và kinh nghiệm người kiểm thử | Yêu cầu được biểu diễn thành mô hình |
| Tạo chuỗi hành động | Viết từng kịch bản | Tìm đường đi trong mô hình theo tiêu chí bao phủ |
| Kiểm tra tính nhất quán | Rà soát thủ công | Có thể kiểm tra cấu trúc và quy tắc của mô hình |
| Mở rộng chuỗi | Tốn công khi số trạng thái và sự kiện tăng | Có thể sinh tự động theo giới hạn và tiêu chí |
| Oracle | Viết expected result trong từng test | Có thể suy ra trạng thái và đầu ra từ mô hình |
| Rủi ro chính | Bỏ sót nhánh hoặc lặp test | Mô hình sai, quá đơn giản hoặc tiêu chí sinh không phù hợp |

MBT không loại bỏ thiết kế thủ công. Người kiểm thử vẫn phải xác định phạm vi, mô hình hóa ngoại lệ, chọn tiêu chí bao phủ và rà soát test sinh ra.

### 1.3. Khi nào nên dùng MBT?

MBT thường phù hợp khi:

- Hành vi thay đổi theo trạng thái hiện tại.
- Nhiều sự kiện có thể xảy ra theo thứ tự khác nhau.
- Có nhiều nhánh, điều kiện hoặc quy tắc giao thức.
- Cần kiểm tra cả chuỗi thao tác chứ không chỉ một đầu vào riêng lẻ.
- Mô hình nghiệp vụ có thể được mô tả rõ và duy trì cùng sản phẩm.
- Nhóm cần đo bao phủ trạng thái, chuyển tiếp hoặc chuỗi sự kiện.

MBT có thể không mang lại lợi ích tương xứng với chức năng rất nhỏ, ít trạng thái hoặc chỉ có một phép biến đổi đơn giản. Khi đó, test case trực tiếp, phân lớp tương đương hoặc bảng quyết định có thể dễ hiểu và ít tốn chi phí bảo trì hơn.

## 2. Các loại mô hình thường dùng

Chọn loại mô hình theo bản chất hành vi cần kiểm thử. Không nên ép mọi yêu cầu vào một state machine nếu vấn đề thực chất là quan hệ dữ liệu hoặc tổ hợp điều kiện.

### 2.1. Mô hình trạng thái (state machine)

State machine mô tả các trạng thái và sự kiện làm hệ thống chuyển từ trạng thái này sang trạng thái khác. Mô hình phù hợp với vòng đời đơn hàng, tài khoản, phiên đăng nhập, yêu cầu phê duyệt, thiết bị hoặc giao dịch.

Thành phần cơ bản:

- **State:** trạng thái hiện tại của đối tượng hoặc hệ thống.
- **Event:** sự kiện hoặc hành động kích hoạt xử lý.
- **Transition:** chuyển tiếp từ trạng thái nguồn sang trạng thái đích.
- **Guard:** điều kiện phải đúng để chuyển tiếp được phép.
- **Action:** hành động hoặc tác động được thực hiện khi chuyển tiếp xảy ra.
- **Output:** phản hồi quan sát được như mã kết quả, sự kiện hoặc dữ liệu trả về.
- **Initial state:** trạng thái bắt đầu của mô hình.
- **Final state:** trạng thái kết thúc nếu mô hình có khái niệm kết thúc.

Ví dụ đơn giản:

```text
CREATED --payment_confirmed--> PAID
PAID --start_packing----------> PACKING
PACKING --handover_to_carrier-> SHIPPED
SHIPPED --delivery_confirmed--> DELIVERED
```

Mô hình đầy đủ cần cả chuyển tiếp bị từ chối, điều kiện và hành động phụ liên quan.

### 2.2. Mô hình hoạt động (activity/workflow model)

Activity model mô tả chuỗi bước, nhánh điều kiện, vòng lặp, xử lý song song và điểm đồng bộ. Nó phù hợp với quy trình nhiều bước như đăng ký, phê duyệt, thanh toán hoặc xử lý hồ sơ.

Ví dụ, một yêu cầu có thể đi qua xác thực, kiểm tra điều kiện, phê duyệt và thông báo. Một nhánh có thể yêu cầu bổ sung tài liệu rồi quay lại bước kiểm tra. Mô hình hoạt động giúp xác định các đường đi và nơi quy trình có thể bị dừng hoặc lặp.

### 2.3. Bảng quyết định (decision model)

Bảng quyết định biểu diễn tổ hợp điều kiện và hành động tương ứng. Nó phù hợp khi kết quả phụ thuộc nhiều điều kiện `AND`/`OR`, thứ tự ưu tiên hoặc giá trị của nhiều trường.

Ví dụ, một yêu cầu được chấp nhận khi người dùng có quyền, hồ sơ đầy đủ và còn trong thời hạn. Bảng quyết định giúp liệt kê các tổ hợp hợp lệ, không hợp lệ và kết quả từ chối. Từ bảng này, có thể sinh test cho từng rule hoặc các tổ hợp được chọn theo rủi ro.

### 2.4. Mô hình giao thức và tương tác

Protocol model mô tả thông điệp và thứ tự trao đổi giữa client, server hoặc các thành phần. Nó hữu ích khi hệ thống có handshake, xác thực, retry, callback, timeout hoặc phản hồi bất đồng bộ.

Ví dụ, client gửi yêu cầu, server trả `PENDING`, sau đó phát sự kiện hoàn tất. Mô hình có thể chỉ rõ callback nào được chấp nhận, callback trùng xử lý ra sao và thông điệp đến sai thứ tự có bị từ chối hay bỏ qua không.

### 2.5. Mô hình dữ liệu và quan hệ

Data model mô tả entity, thuộc tính, kiểu, quan hệ và bất biến. Nó có thể làm nguồn tạo dữ liệu kiểm thử, kiểm tra tính toàn vẹn hoặc xác minh chuyển đổi.

Ví dụ, một đơn có nhiều dòng hàng; mỗi dòng tham chiếu đến một SKU; tổng tiền phải bằng tổng các dòng cộng phí theo quy tắc. Mô hình dữ liệu giúp sinh dữ liệu có cấu trúc và xác minh quan hệ sau thao tác.

### 2.6. Kết hợp nhiều loại mô hình

Một chức năng thực tế thường cần nhiều góc nhìn. Vòng đời đơn hàng có state machine để mô tả trạng thái, decision table để quyết định có được hủy không, data model để xác minh tổng tiền và protocol model để kiểm tra tích hợp thanh toán.

Khi kết hợp, ghi rõ ranh giới và quan hệ giữa các mô hình. Trạng thái đầu ra của mô hình này có thể trở thành điều kiện đầu vào của mô hình khác. Tránh mô hình hóa trùng một quy tắc theo hai cách khác nhau mà không có nguồn ưu tiên.

## 3. Xây dựng state machine từ yêu cầu

### Bước 1: Xác định đối tượng có vòng đời

Chọn đối tượng mà trạng thái của nó làm thay đổi hành vi, ví dụ đơn hàng, giao dịch, tài khoản hoặc yêu cầu hỗ trợ. Xác định một state machine mô tả trạng thái của một đối tượng hay của cả quy trình.

Không gộp trạng thái của các đối tượng khác nhau vào một biến trạng thái duy nhất. Ví dụ, `paymentStatus` và `orderStatus` có liên hệ nhưng không nhất thiết thay đổi cùng lúc.

### Bước 2: Liệt kê trạng thái có ý nghĩa nghiệp vụ

Trạng thái nên thể hiện khác biệt có ảnh hưởng đến hành động, quyền, dữ liệu hoặc kết quả. Không tạo trạng thái riêng chỉ vì giao diện có một nhãn khác nếu hành vi không thay đổi.

Ví dụ vòng đời đơn hàng có thể gồm:

- `CREATED`: đơn đã được tạo nhưng chưa xác nhận thanh toán.
- `PAID`: thanh toán đã được xác nhận.
- `PACKING`: đơn đang được chuẩn bị.
- `SHIPPED`: đơn đã bàn giao cho đơn vị vận chuyển.
- `DELIVERED`: đơn đã được xác nhận giao thành công.
- `CANCELLED`: đơn đã bị hủy theo quy tắc.

Đây là tập trạng thái đơn hàng minh họa. Sản phẩm có thể có `PENDING_PAYMENT`, `PAYMENT_FAILED`, `RETURNED` hoặc các trạng thái khác. `REFUND_PENDING` và `REFUNDED` thuộc vòng đời hoàn tiền riêng trong ví dụ này. Cần dùng state model đã được nghiệp vụ phê duyệt.

### Bước 3: Liệt kê sự kiện và tác nhân phát sinh

Sự kiện có thể đến từ người dùng, hệ thống nội bộ, scheduler hoặc dependency. Ví dụ:

- `payment_confirmed`
- `payment_rejected`
- `start_packing`
- `handover_to_carrier`
- `delivery_confirmed`
- `cancel_requested`
- `refund_confirmed`
- `timeout_elapsed`

Ghi rõ nguồn phát sinh, điều kiện và thông tin cần có. Một sự kiện từ bên ngoài cần kiểm tra tính xác thực và liên kết với đúng đối tượng.

### Bước 4: Xác định chuyển tiếp và guard

Mỗi chuyển tiếp cần nêu trạng thái nguồn, sự kiện, guard và trạng thái đích. Guard có thể kiểm tra quyền, thời điểm, dữ liệu, kết quả dependency hoặc một bất biến.

Ví dụ: chỉ cho phép `cancel_requested` khi đơn ở `CREATED` hoặc `PAID` và chưa bàn giao vận chuyển, nếu chính sách hủy quy định như vậy. Nếu guard không đạt, mô hình cần mô tả kết quả từ chối hoặc chuyển sang quy trình khác.

### Bước 5: Xác định action và output

Action mô tả tác động khi chuyển tiếp xảy ra, ví dụ giải phóng giữ chỗ, ghi lịch sử, phát sự kiện hoặc yêu cầu hoàn tiền. Output là điều người kiểm thử có thể quan sát, chẳng hạn phản hồi API, trạng thái mới, mã sự kiện hoặc dữ liệu được lưu.

Không chỉ ghi trạng thái đích. Một chuyển tiếp có thể tạo đúng trạng thái nhưng thực hiện tác động phụ sai hoặc lặp.

### Bước 6: Xác định trạng thái đầu và trạng thái kết thúc

Ghi cách tạo đối tượng ở trạng thái ban đầu, các trạng thái cuối nếu có và khả năng tiếp tục sau trạng thái cuối. Một trạng thái `DELIVERED` có thể là kết thúc của quy trình giao hàng nhưng vẫn cho phép quy trình trả hàng hoặc hỗ trợ tiếp tục ở một mô hình khác.

### Bước 7: Xác định chuyển tiếp không hợp lệ

Liệt kê hành động không được phép ở từng trạng thái. Ví dụ, không được chuyển trực tiếp `CREATED` sang `DELIVERED` nếu thiếu các bước xác nhận cần thiết. Test âm tính cần xác minh hệ thống từ chối và giữ nguyên bất biến.

## 4. Ví dụ state machine cho vòng đời đơn hàng

Giả sử quy tắc minh họa:

1. Đơn được tạo ở trạng thái `CREATED`.
2. Khi thanh toán được xác nhận, đơn chuyển sang `PAID`.
3. Nhân viên bắt đầu chuẩn bị thì chuyển sang `PACKING`.
4. Khi bàn giao cho vận chuyển, đơn chuyển sang `SHIPPED`.
5. Khi có xác nhận giao thành công, đơn chuyển sang `DELIVERED`.
6. Đơn chỉ được hủy trước khi bàn giao vận chuyển, nếu các điều kiện hủy khác đều đạt.
7. Nếu hủy đơn đã thanh toán, đơn chuyển sang `CANCELLED` và tạo yêu cầu hoàn tiền theo quy trình.
8. Hoàn tiền được xác nhận thì trạng thái hoàn tiền chuyển từ `REFUND_PENDING` sang `REFUNDED`.

Quy tắc này tách trạng thái đơn và trạng thái hoàn tiền ở phần minh họa. Trong hệ thống thực tế, có thể cần hai state machine liên kết để tránh một trường trạng thái đơn gánh nhiều ý nghĩa.

### 4.1. Bảng chuyển tiếp

| Trạng thái nguồn | Sự kiện | Guard | Trạng thái đích | Action / output |
|---|---|---|---|---|
| `CREATED` | `payment_confirmed` | Giao dịch hợp lệ và khớp đơn | `PAID` | Ghi nhận thanh toán; trả kết quả xác nhận |
| `CREATED` | `payment_rejected` | Phản hồi hợp lệ và khớp yêu cầu | `CREATED` (trạng thái đơn không đổi) | Ghi nhận lần thanh toán bị từ chối; không đánh dấu đã thanh toán |
| `PAID` | `start_packing` | Đơn đủ điều kiện xử lý | `PACKING` | Ghi thời điểm bắt đầu chuẩn bị |
| `PACKING` | `handover_to_carrier` | Kiện hàng và vận đơn hợp lệ | `SHIPPED` | Lưu mã vận đơn; phát sự kiện bàn giao |
| `SHIPPED` | `delivery_confirmed` | Sự kiện xác thực và khớp vận đơn | `DELIVERED` | Ghi nhận thời điểm giao |
| `CREATED` | `cancel_requested` | Yêu cầu hợp lệ; không có thanh toán thành công cần hoàn tiền | `CANCELLED` | Hủy đơn; giải phóng tài nguyên liên quan |
| `PAID` | `cancel_requested` | Chính sách cho phép và chưa bàn giao | `CANCELLED` | Hủy đơn; tạo yêu cầu hoàn tiền |
| `CANCELLED` | `refund_confirmed` | Giao dịch hoàn tiền khớp yêu cầu | `CANCELLED` | Cập nhật trạng thái hoàn tiền thành `REFUNDED` |

Ở dòng cuối, trạng thái đơn vẫn là `CANCELLED`; trạng thái hoàn tiền thay đổi trong mô hình thanh toán. Khi hủy đơn đã thanh toán, action ở dòng trước tạo yêu cầu hoàn tiền và khởi tạo trạng thái `REFUND_PENDING` trong mô hình đó. Đây là ví dụ về việc tách hai vòng đời liên quan.

### 4.2. Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID: payment_confirmed
    CREATED --> CANCELLED: cancel_allowed
    PAID --> PACKING: start_packing
    PAID --> CANCELLED: cancel_allowed / request_refund
    PACKING --> SHIPPED: handover_to_carrier
    SHIPPED --> DELIVERED: delivery_confirmed
    CANCELLED --> [*]
    DELIVERED --> [*]
```

Sơ đồ trên lược bỏ một số chi tiết để dễ đọc. Trạng thái hoàn tiền nên được mô hình hóa riêng nếu có các bước xử lý, thất bại hoặc thử lại độc lập.

### 4.3. Bất biến cần giữ

Ngoài các chuyển tiếp, mô hình cần nêu bất biến. Ví dụ:

- Đơn đã hủy không được chuyển lại sang `PACKING` theo luồng thông thường.
- Đơn `DELIVERED` phải có mã vận đơn hoặc bằng chứng giao theo hợp đồng.
- Một giao dịch thanh toán chỉ được ghi nhận thành công một lần cho cùng yêu cầu idempotency.
- Không được giữ tồn kho vượt số lượng khả dụng.
- Khi yêu cầu chuyển trạng thái bị từ chối, trạng thái đơn và tác động nghiệp vụ không liên quan phải giữ nguyên.
- Một sự kiện giao hàng phải gắn với đúng đơn và đúng vận đơn.

Bất biến có thể được kiểm tra sau mỗi bước của chuỗi test, không chỉ ở cuối hành trình.

## 5. Chuyển mô hình thành test sequence

Test sequence là chuỗi sự kiện hoặc hành động được áp dụng theo thứ tự để đi qua một hoặc nhiều chuyển tiếp. Mỗi chuỗi cần có trạng thái đầu, dữ liệu, các bước thực hiện và trạng thái mong đợi sau từng bước.

### 5.1. Chuỗi thành công cơ bản

Ví dụ:

```text
Initial: CREATED
1. payment_confirmed  -> PAID
2. start_packing      -> PACKING
3. handover_to_carrier-> SHIPPED
4. delivery_confirmed-> DELIVERED
```

Expected state cần kiểm tra sau từng sự kiện. Nếu chỉ xác minh `DELIVERED` cuối cùng, lỗi chuyển sai trạng thái trung gian có thể bị che giấu.

### 5.2. Chuỗi hủy trước khi bàn giao

```text
Initial: CREATED
1. payment_confirmed -> PAID
2. cancel_requested  -> order: CANCELLED; refund: REFUND_PENDING
3. refund_confirmed  -> order: CANCELLED; refund: REFUNDED
```

Chuỗi này kiểm tra cả trạng thái đơn và quy trình hoàn tiền. Cần assertion rằng đơn không quay lại `PACKING` sau khi đã hủy và không tạo yêu cầu hoàn tiền lặp khi sự kiện xác nhận bị gửi lại.

### 5.3. Chuỗi có sự kiện không hợp lệ

```text
Initial: CREATED
1. handover_to_carrier -> rejected; state remains CREATED
2. payment_confirmed  -> PAID
3. start_packing      -> PACKING
```

Test này xác minh guard chặn sự kiện bàn giao khi đơn chưa ở trạng thái cho phép. Sau khi bị từ chối, đối tượng vẫn có thể tiếp tục theo một chuỗi hợp lệ.

### 5.4. Tách chuỗi test và test case

Một sequence có thể tạo thành một test case nếu các bước cùng kiểm tra một mục tiêu và lỗi ở bước trước khiến các bước sau không còn ý nghĩa. Nếu chuỗi dài bao gồm nhiều mục tiêu độc lập, hãy chia thành các test case nhỏ hơn hoặc dùng fixture để bắt đầu ở trạng thái cần kiểm tra.

Không tách máy móc mỗi transition thành một test riêng nếu việc tạo trạng thái đầu tốn kém hoặc làm mất tương tác quan trọng. Hãy chọn ranh giới theo mục tiêu, khả năng chẩn đoán và mức độ tái lập.

## 6. Tiêu chí bao phủ mô hình

Coverage criterion xác định generator phải đi qua những phần nào của mô hình. Không có một tiêu chí duy nhất phù hợp cho mọi rủi ro.

### 6.1. State coverage

State coverage yêu cầu test chạm đến từng trạng thái cần kiểm tra ít nhất một lần.

\[
State\ Coverage = \frac{\text{Số trạng thái đã thăm}}{\text{Tổng trạng thái khả thi}} \times 100\%
\]

Tiêu chí này giúp phát hiện trạng thái chưa từng được tạo hoặc quan sát. Tuy nhiên, nó không đảm bảo mọi cách đi vào trạng thái đều đúng. Ví dụ, `CANCELLED` có thể đạt được từ `CREATED` và `PAID`, nhưng hai đường đi có tác động khác nhau.

### 6.2. Transition coverage

Transition coverage yêu cầu thực thi từng chuyển tiếp hợp lệ trong mô hình ít nhất một lần.

\[
Transition\ Coverage = \frac{\text{Số chuyển tiếp đã thực thi}}{\text{Tổng chuyển tiếp khả thi}} \times 100\%
\]

Tiêu chí này mạnh hơn state coverage vì kiểm tra cả sự kiện và đường chuyển giữa hai trạng thái. Cần xác định rõ chuyển tiếp bị guard chặn có được tính là một rule riêng cần test âm tính hay không.

### 6.3. Transition-pair coverage

Transition-pair coverage yêu cầu kiểm tra các cặp chuyển tiếp liên tiếp có thể xảy ra. Nó phát hiện lỗi phụ thuộc vào lịch sử gần nhất, ví dụ một bước chỉ hợp lệ sau một bước cụ thể.

Ví dụ, `PAID → PACKING → SHIPPED` là một cặp chuyển tiếp hợp lệ. Cần xác minh cả thứ tự và trạng thái sau mỗi bước.

### 6.4. Path coverage có giới hạn

Path coverage cố gắng bao phủ các đường đi qua mô hình. Với vòng lặp, số đường đi có thể vô hạn. Vì vậy, cần giới hạn độ dài, số lần lặp hoặc chọn đường đi theo rủi ro.

Một tiêu chí thực tế có thể là bao phủ mọi đường đi không lặp đến độ dài N, mọi đường đi qua chuyển tiếp quan trọng hoặc mọi chuỗi chứa một cặp chuyển tiếp cần xác minh. Ghi rõ giới hạn để báo cáo không gây hiểu nhầm.

### 6.5. Guard, action và requirement coverage

Ngoài trạng thái và chuyển tiếp, có thể đo:

- Mỗi guard được kiểm tra với cả kết quả đúng và sai khi phù hợp.
- Mỗi action quan trọng được thực thi.
- Mỗi rule hoặc requirement có ít nhất một test case liên kết.
- Mỗi output hoặc loại phản hồi quan trọng được quan sát.
- Mỗi bất biến được kiểm tra trong các điểm liên quan.

Ví dụ, transition coverage có thể đạt 100% nhưng guard `user_is_owner` chỉ được kiểm tra ở giá trị đúng. Khi đó, nhánh từ chối truy cập vẫn chưa được bao phủ.

### 6.6. So sánh các tiêu chí

| Tiêu chí | Kiểm tra được | Giới hạn |
|---|---|---|
| State | Mọi trạng thái cần thiết đã được thăm | Không chứng minh mọi cách vào trạng thái |
| Transition | Mọi chuyển tiếp đã được thực thi | Không bao phủ mọi thứ tự của nhiều chuyển tiếp |
| Transition pair | Các cặp chuyển tiếp liên tiếp | Không bao phủ chuỗi dài hơn hoặc tương tác xa |
| Path có giới hạn | Các đường đi theo độ dài hoặc ràng buộc | Không thể bao phủ vô hạn khi có vòng lặp |
| Guard | Điều kiện được kiểm tra đúng và sai | Cần xác định dữ liệu đại diện cho guard |
| Requirement | Quy tắc nguồn có test liên kết | Không tự chứng minh mô hình đầy đủ hoặc test thực thi đúng |

Chọn tiêu chí dựa trên rủi ro, cấu trúc mô hình và nguồn lực. Với luồng giao dịch, có thể cần transition coverage cộng guard coverage cho quyền, tiền và điều kiện trạng thái.

## 7. Sinh test từ mô hình

### 7.1. Tạo đồ thị mô hình

Với state machine, có thể xem trạng thái là node và chuyển tiếp là edge. Generator tìm các đường đi thỏa tiêu chí bao phủ, bắt đầu từ initial state và đi qua các edge cần kiểm tra.

Mỗi edge cần gắn sự kiện, guard, action, expected output và requirement ID. Khi tìm được đường đi, generator chuyển các sự kiện trừu tượng thành bước test cụ thể.

### 7.2. Chọn thuật toán tìm đường đi

Một số cách thường dùng:

- Duyệt theo chiều rộng để tìm đường ngắn đến một trạng thái hoặc chuyển tiếp.
- Duyệt theo chiều sâu để khám phá các nhánh và đường đi.
- Tìm đường ngắn nhất qua các edge chưa được bao phủ.
- Tạo đường đi ngẫu nhiên có ràng buộc, sau đó đo coverage.
- Kết hợp heuristic ưu tiên edge có rủi ro hoặc chưa được đi qua.

Không cần một thuật toán tối ưu duy nhất. Quan trọng là generator có thể giải thích vì sao tạo ra chuỗi đó, tiêu chí nào được đáp ứng và nhánh nào không thể đạt.

### 7.3. Pseudocode sinh chuỗi chuyển tiếp

```text
input: model, coverage_goal, max_steps
suite = []
covered = empty_set

while not coverage_goal.satisfied(covered):
    path = find_path(
        start = model.initial_state,
        target = next_uncovered_transition(model, covered),
        constraints = model.guards,
        max_steps = max_steps
    )

    if path does not exist:
        mark target as unreachable with reason
        continue

    test = materialize(path)
    suite.append(test)
    covered.add(transitions(path))

return suite, coverage_report(covered, model)
```

Đây là pseudocode khái quát. Generator thực tế cần xử lý dữ liệu, trạng thái fixture, sự kiện bất đồng bộ, reset SUT và các đường đi không xác định.

### 7.4. Materialize: chuyển hành động trừu tượng thành bước thực thi

Mô hình có thể nêu `payment_confirmed`, nhưng adapter cần biết cách tạo phản hồi thanh toán hợp lệ: gọi sandbox, phát callback giả lập hoặc cập nhật fixture theo môi trường test. Mỗi sự kiện trừu tượng cần một ánh xạ cụ thể.

Ví dụ:

| Hành động mô hình | Cách thực thi có thể dùng | Kết quả cần quan sát |
|---|---|---|
| `payment_confirmed` | Gửi callback đã ký hoặc dùng sandbox | Giao dịch được xác nhận; đơn chuyển `PAID` |
| `start_packing` | Gọi API nội bộ hoặc thao tác người dùng có quyền | Đơn chuyển `PACKING` |
| `handover_to_carrier` | Gửi sự kiện bàn giao hợp lệ | Đơn chuyển `SHIPPED`; mã vận đơn được lưu |
| `delivery_confirmed` | Gửi sự kiện giao hàng từ nguồn được tin cậy | Đơn chuyển `DELIVERED` |
| `cancel_requested` | Gọi API hủy với vai trò khách hàng | Chấp nhận hoặc từ chối theo guard |

Nếu adapter bỏ qua xác thực, quyền hoặc dữ liệu thực tế, test có thể không kiểm tra được hành vi SUT mà chỉ thay đổi trạng thái giả lập.

### 7.5. Sinh dữ liệu theo guard

Generator cần tạo dữ liệu làm guard đúng hoặc sai. Ví dụ guard `is_owner` cần hai fixture: chủ sở hữu và người không phải chủ sở hữu. Guard `before_handover` cần trạng thái trước và sau thời điểm bàn giao.

Với điều kiện số, dùng phân lớp tương đương và giá trị biên. Với nhiều điều kiện, dùng bảng quyết định. Với dữ liệu có quan hệ, dùng data model để tạo fixture nhất quán.

### 7.6. Rút gọn và khử trùng lặp test

Nhiều đường đi có thể cùng bao phủ một chuyển tiếp. Có thể chọn đường ngắn hơn hoặc ghép các chuyển tiếp vào một sequence nếu việc ghép không làm test khó chẩn đoán.

Khi rút gọn, không xóa các chuỗi quan trọng để kiểm tra lịch sử, retry, thứ tự hoặc tác động phụ. Một bộ test nhỏ hơn nhưng không còn kiểm tra rủi ro trọng yếu không phải là tối ưu.

## 8. Dùng mô hình làm oracle

Oracle trong MBT dự đoán trạng thái và kết quả mong đợi sau mỗi hành động. Sau khi SUT thực thi, test so sánh trạng thái quan sát với trạng thái mô hình.

### 8.1. So sánh sau mỗi bước

Với sequence `CREATED → PAID → PACKING`, nên kiểm tra sau từng event:

- Sau `payment_confirmed`, SUT phải ở `PAID`.
- Sau `start_packing`, SUT phải ở `PACKING`.
- Mỗi bước phải tạo action hoặc output theo quy tắc.

So sánh sau từng bước giúp xác định chính xác transition gây sai lệch. Chỉ so sánh trạng thái cuối có thể che lỗi nếu một bước sau vô tình đưa SUT về trạng thái mong đợi.

### 8.2. Kiểm tra chuyển tiếp bị từ chối

Nếu mô hình không có transition hợp lệ cho một sự kiện ở trạng thái hiện tại, SUT cần phản hồi theo hợp đồng và giữ bất biến. Ví dụ, `handover_to_carrier` từ `CREATED` bị từ chối; trạng thái vẫn `CREATED`, không phát sự kiện bàn giao và không tạo mã vận đơn.

Mô hình cần nêu rõ hành vi khi không có transition: từ chối, bỏ qua, trả kết quả idempotent hay chuyển sang xử lý lỗi. Không giả định tất cả hệ thống đều dùng cùng một phản hồi.

### 8.3. Kiểm tra action và side effect

Một transition có thể đưa trạng thái đúng nhưng action sai. Ví dụ, đơn chuyển sang `CANCELLED` nhưng hệ thống không giải phóng giữ chỗ hoặc tạo yêu cầu hoàn tiền. Vì vậy, oracle cần kiểm tra cả:

- Trạng thái hiện tại.
- Dữ liệu đối tượng.
- Sự kiện đã phát hoặc chưa phát.
- Giao dịch và tác động phụ.
- Mã kết quả và phản hồi quan sát được.

### 8.4. Mô hình không xác định (nondeterministic)

Một sự kiện có thể dẫn đến nhiều kết quả hợp lệ tùy phản hồi dependency hoặc thời điểm. Ví dụ, `payment_requested` có thể dẫn đến `PAID`, `PAYMENT_FAILED` hoặc `PAYMENT_PENDING`.

Khi đó, mô hình cần biểu diễn các nhánh và điều kiện xác định kết quả. Nếu kết quả chưa xác định, oracle có thể chấp nhận một tập trạng thái hợp lệ thay vì một trạng thái duy nhất. Tuy nhiên, tập kết quả phải được giới hạn bởi hợp đồng, không được mở quá rộng đến mức chấp nhận mọi hành vi.

## 9. Test chuyển tiếp không hợp lệ và bất biến

Test hợp lệ kiểm tra hệ thống đi được đường được phép. Test không hợp lệ kiểm tra hệ thống không đi được đường bị cấm và không làm hỏng trạng thái.

### 9.1. Sinh test cho sự kiện không được phép

Với từng trạng thái, liệt kê sự kiện không có transition hợp lệ. Chọn các trường hợp có ý nghĩa nghiệp vụ và rủi ro cao. Ví dụ:

| Trạng thái hiện tại | Sự kiện | Kết quả mong đợi |
|---|---|---|
| `CREATED` | `handover_to_carrier` | Từ chối; không tạo vận đơn |
| `CREATED` | `delivery_confirmed` | Từ chối sự kiện đến quá sớm |
| `SHIPPED` | `start_packing` | Từ chối chuyển lùi |
| `DELIVERED` | `payment_confirmed` lặp | Không ghi nhận thanh toán lần hai |
| `CANCELLED` | `start_packing` | Từ chối; giữ nguyên trạng thái hủy |

Đây là các ví dụ dựa trên state model minh họa. Nếu sản phẩm hỗ trợ sửa đơn, giao lại hoặc quy trình hoàn tất khác, cần cập nhật mô hình.

### 9.2. Kiểm tra bất biến sau mọi bước

Có thể kiểm tra bất biến sau mỗi transition, kể cả khi transition bị từ chối:

- Không có trạng thái nằm ngoài tập trạng thái đã định nghĩa.
- Không tạo giao dịch hoặc sự kiện trùng ngoài chính sách.
- Không có đơn vừa `CANCELLED` vừa tiếp tục luồng giao hàng thông thường.
- Tổng số lượng đã giữ không vượt tồn khả dụng.
- Mọi trạng thái `SHIPPED` có dữ liệu vận chuyển bắt buộc.
- Quan hệ giữa đơn và thanh toán vẫn nhất quán.

### 9.3. Negative transition coverage

Có thể theo dõi riêng số cặp `(state, event)` không hợp lệ đã được kiểm tra. Không nhất thiết phải thử mọi sự kiện không hợp lệ nếu số lượng quá lớn; ưu tiên theo rủi ro, bảo mật, tính toàn vẹn và khả năng gây side effect.

Ghi rõ tập sự kiện được xem xét, số trường hợp đã test và lý do loại trừ. Đừng gộp tỷ lệ này vào transition coverage của các chuyển tiếp hợp lệ mà không giải thích.

## 10. Quản lý trạng thái và dữ liệu kiểm thử

MBT cần SUT bắt đầu ở trạng thái xác định. Nếu không kiểm soát được trạng thái ban đầu, chuỗi sinh ra có thể cho kết quả khác nhau giữa các lần chạy.

### 10.1. Cách tạo trạng thái đầu

Các cách thường dùng:

- Tạo đối tượng mới qua API hoặc giao diện.
- Dùng fixture hoặc seed dữ liệu được kiểm soát.
- Gọi chuỗi hành động hợp lệ để đạt trạng thái cần thiết.
- Dùng sandbox hoặc simulator cho dependency.
- Khôi phục snapshot nếu môi trường cho phép.

Chọn cách tạo trạng thái gần với đường đi thực tế khi cần kiểm tra tích hợp. Dùng fixture trực tiếp có thể phù hợp với test thành phần nhưng có thể bỏ qua lỗi trong các bước tạo trạng thái.

### 10.2. Reset và tính độc lập

Sau mỗi test sequence, xác định cách reset SUT và dependency. Reset có thể là xóa fixture, tạo đối tượng mới, hoàn tác dữ liệu hoặc khôi phục môi trường.

Nếu không thể reset hoàn toàn, dùng dữ liệu có ID duy nhất và thiết kế test để không phụ thuộc thứ tự chạy. Tránh dùng một đối tượng chung khiến test trước thay đổi trạng thái test sau.

### 10.3. Trạng thái bất đồng bộ

Một sự kiện có thể được xử lý sau một khoảng thời gian. Test cần xác định điều kiện chờ có ý nghĩa, ví dụ chờ trạng thái đạt giá trị mong đợi hoặc nhận được correlation ID, với timeout được quy định cho môi trường test.

Không dùng sleep cố định làm bằng chứng rằng xử lý đã hoàn tất. Nếu có thể, chờ sự kiện hoặc điều kiện trạng thái cụ thể và ghi lại timeout khi không đạt.

### 10.4. Dữ liệu theo mô hình

Mô hình trạng thái có thể yêu cầu dữ liệu phù hợp với từng transition. Ví dụ, `payment_confirmed` cần mã giao dịch và số tiền khớp đơn; `delivery_confirmed` cần mã vận đơn và nguồn sự kiện được tin cậy.

Ghi rõ fixture tối thiểu cho từng action. Nếu test chỉ thay đổi trường `status` trực tiếp mà không tạo dữ liệu và tác động đi kèm, nó có thể không kiểm tra được logic thực tế.

## 11. Ví dụ test suite được sinh từ mô hình đơn hàng

Giả sử model ở mục 4 là nguồn kỳ vọng. Có thể xây dựng một suite nhỏ với các mục tiêu khác nhau.

### 11.1. Test sequence bao phủ luồng thành công

**TC-MBT-ORDER-01 — Đi qua vòng đời đơn hàng thành công**

- **Mục tiêu:** Bao phủ các transition chính từ tạo đơn đến giao thành công.
- **Trạng thái đầu:** `CREATED`.
- **Chuỗi sự kiện:** `payment_confirmed` → `start_packing` → `handover_to_carrier` → `delivery_confirmed`.
- **Kết quả sau từng bước:** `PAID` → `PACKING` → `SHIPPED` → `DELIVERED`.
- **Assertion:** Mỗi trạng thái quan sát khớp mô hình; mã vận đơn được lưu khi bàn giao; thời điểm giao được ghi khi xác nhận; không có transition hoặc giao dịch ngoài chuỗi.
- **Bằng chứng:** ID đơn, lịch sử trạng thái, mã vận đơn và sự kiện giao hàng.

### 11.2. Test guard và chuyển tiếp từ chối

**TC-MBT-ORDER-02 — Không bàn giao đơn chưa được chuẩn bị**

- **Mục tiêu:** Xác minh guard ngăn chuyển tiếp sai thứ tự.
- **Trạng thái đầu:** `CREATED`.
- **Hành động:** Gửi `handover_to_carrier`.
- **Kết quả mong đợi:** Hệ thống từ chối theo hợp đồng; trạng thái vẫn `CREATED`.
- **Assertion:** Không có mã vận đơn; không phát sự kiện bàn giao; dữ liệu đơn không thay đổi ngoài log từ chối được phép.
- **Bằng chứng:** Phản hồi, trạng thái trước/sau và danh sách sự kiện.

### 11.3. Test guard đúng và sai

**TC-MBT-ORDER-03 — Chỉ chủ sở hữu được yêu cầu hủy đơn**

- **Mục tiêu:** Bao phủ cả hai kết quả của guard `is_order_owner`.
- **Dữ liệu:** Tài khoản A là chủ đơn; tài khoản B không phải chủ đơn.
- **Trường hợp 1:** A gửi `cancel_requested`; tiếp tục kiểm tra các guard hủy còn lại.
- **Trường hợp 2:** B gửi cùng sự kiện; hệ thống từ chối và giữ nguyên trạng thái.
- **Assertion:** Chủ đơn được xử lý theo quy tắc; người khác không thể làm thay đổi trạng thái hoặc tạo tác động phụ.
- **Bằng chứng:** Danh tính đã xác thực, ID đơn, phản hồi và trạng thái trước/sau.

### 11.4. Test sự kiện trùng

**TC-MBT-ORDER-04 — Không xử lý lặp sự kiện xác nhận thanh toán**

- **Mục tiêu:** Xác minh một sự kiện thanh toán được giao lại không tạo tác động trùng.
- **Trạng thái đầu:** `CREATED`.
- **Hành động:** Gửi `payment_confirmed` với cùng mã giao dịch hai lần.
- **Kết quả mong đợi:** Đơn chỉ chuyển sang `PAID` một lần; kết quả lần gửi lại theo chính sách idempotency.
- **Assertion:** Chỉ có một giao dịch thanh toán được ghi nhận; không phát sự kiện xác nhận trùng ngoài hợp đồng; tổng tiền không bị cộng hai lần.
- **Bằng chứng:** Mã giao dịch, lịch sử trạng thái và số lượng sự kiện.

### 11.5. Ma trận bao phủ minh họa

| Test case | State coverage | Transition coverage | Guard / negative coverage |
|---|---|---|---|
| TC-MBT-ORDER-01 | `CREATED`, `PAID`, `PACKING`, `SHIPPED`, `DELIVERED` | Các transition luồng thành công | Guard thành công của các bước chính |
| TC-MBT-ORDER-02 | `CREATED` | Không thêm transition hợp lệ | Một chuyển tiếp không hợp lệ bị chặn |
| TC-MBT-ORDER-03 | Trạng thái đơn trước và sau hủy theo dữ liệu | Chuyển tiếp hủy nếu được phép | Guard quyền đúng và sai |
| TC-MBT-ORDER-04 | `CREATED`, `PAID` | `payment_confirmed` một lần | Sự kiện lặp và idempotency |

Ma trận chỉ minh họa cách ghi nhận. Cần có danh sách đầy đủ các trạng thái và chuyển tiếp trong model để tính tỷ lệ coverage thực tế.

## 12. Truy vết mô hình và test

Mỗi thành phần mô hình nên có liên kết với nguồn yêu cầu. Điều này giúp người rà soát biết vì sao một trạng thái hoặc transition tồn tại và test nào xác minh nó.

### 12.1. Ma trận truy vết mẫu

| Requirement ID | Thành phần mô hình | Test case | Bằng chứng |
|---|---|---|---|
| BR-ORDER-01 | `CREATED → PAID` | TC-MBT-ORDER-01 | Lịch sử trạng thái và giao dịch |
| BR-ORDER-02 | `PAID → PACKING` | TC-MBT-ORDER-01 | Trạng thái và thời điểm bắt đầu |
| BR-ORDER-03 | `PACKING → SHIPPED` | TC-MBT-ORDER-01 | Mã vận đơn và sự kiện bàn giao |
| BR-ORDER-04 | `SHIPPED → DELIVERED` | TC-MBT-ORDER-01 | Bằng chứng giao hàng |
| BR-ORDER-05 | Guard hủy đơn | TC-MBT-ORDER-03 | Quyền, phản hồi và trạng thái |
| BR-ORDER-06 | Idempotency thanh toán | TC-MBT-ORDER-04 | Mã giao dịch và số lần ghi nhận |
| BR-ORDER-07 | Cấm bàn giao từ `CREATED` | TC-MBT-ORDER-02 | Phản hồi từ chối và không có vận đơn |

Các mã là ví dụ. Khi áp dụng, dùng ID và phiên bản requirement chính thức.

### 12.2. Truy vết hai chiều

- Từ yêu cầu đến mô hình: mỗi quy tắc hoặc trạng thái quan trọng đã có biểu diễn chưa?
- Từ mô hình đến yêu cầu: mỗi state, guard, action và transition có nguồn giải thích không?
- Từ mô hình đến test: mỗi transition hoặc guard thuộc tiêu chí bao phủ đã có test chưa?
- Từ test đến bằng chứng: kết quả quan sát nào chứng minh test đã đi qua transition?

Thành phần mô hình không có nguồn có thể là giả định. Yêu cầu không có thành phần mô hình có thể là khoảng trống. Transition không có test có thể là khoảng trống coverage hoặc được loại trừ có căn cứ.

### 12.3. Quản lý thay đổi mô hình

Khi yêu cầu thêm trạng thái hoặc thay đổi guard, rà soát các test sequence phụ thuộc. Thay đổi có thể làm test cũ không còn hợp lệ hoặc tạo thêm đường đi mới. Lưu phiên bản mô hình, phiên bản yêu cầu và phiên bản test suite để biết kết quả được tạo từ nguồn nào.

Không sửa mô hình chỉ để làm test hiện tại pass. Trước tiên xác minh yêu cầu thay đổi hay SUT đang sai; sau đó cập nhật model và test theo quyết định có thẩm quyền.

## 13. Kiểm tra chất lượng của mô hình

Mô hình là nền tảng cho test, vì vậy cần kiểm tra nó trước khi tin vào kết quả sinh ra.

### 13.1. Trạng thái không thể đạt tới

Một trạng thái không thể đạt từ initial state có thể là:

- Trạng thái thừa do mô hình sai.
- Trạng thái chỉ đạt qua một điều kiện hoặc dữ liệu chưa được mô tả.
- Trạng thái chỉ được tạo từ hệ thống bên ngoài chưa có trong model.

Phân tích reachability để tìm trạng thái không thể tới. Xác nhận với chủ sở hữu yêu cầu trước khi xóa hoặc thêm đường đi.

### 13.2. Transition không có ý nghĩa hoặc mâu thuẫn

Kiểm tra:

- Transition có trạng thái nguồn hoặc đích không tồn tại.
- Cùng một trạng thái và sự kiện có nhiều kết quả nhưng thiếu guard phân biệt.
- Guard chồng lấn hoặc không bao phủ các trường hợp có thể xảy ra.
- Action mâu thuẫn với trạng thái đích.
- Có đường đi đưa đối tượng vào trạng thái vi phạm bất biến.

### 13.3. Dead end và trạng thái kết thúc

Một trạng thái không có transition ra có thể là final state hợp lệ hoặc là dead end ngoài ý muốn. Xác định rõ trạng thái nào kết thúc vòng đời và trạng thái nào cần có khả năng tiếp tục, hủy hoặc phục hồi.

### 13.4. Mô hình quá đơn giản

Nếu mô hình chỉ có `SUCCESS` và `FAILED`, nó có thể bỏ qua `PENDING`, `UNKNOWN`, `RETRYING` hoặc thất bại một phần. Mô hình quá đơn giản khiến test không thể phát hiện các lỗi về thứ tự, timeout và phục hồi.

### 13.5. Mô hình quá chi tiết

Ngược lại, mô hình hóa từng nhãn giao diện, từng giá trị kỹ thuật hoặc mọi biến thể dữ liệu thành trạng thái riêng có thể làm mô hình phình lớn và khó bảo trì. Chỉ tách trạng thái khi sự khác biệt ảnh hưởng đến hành vi hoặc mục tiêu kiểm thử.

### 13.6. Rà soát với chuyên gia nghiệp vụ

Mô hình cần được người hiểu quy tắc xác nhận. Dùng bảng transition, sơ đồ và chuỗi ví dụ để hỏi:

- Có trạng thái nào bị thiếu?
- Có sự kiện nào đến sai thứ tự nhưng vẫn có thể xảy ra?
- Có guard hoặc thứ tự ưu tiên nào chưa rõ?
- Khi lỗi xảy ra, dữ liệu và tác động phụ nào phải giữ?
- Có trạng thái tạm thời hoặc không xác định nào cần mô tả?

## 14. Rủi ro và giới hạn của model-based testing

| Rủi ro | Hệ quả | Cách giảm thiểu |
|---|---|---|
| Mô hình sai yêu cầu | Test sinh ra có thể báo pass sai | Truy vết và review mô hình với chủ sở hữu nghiệp vụ |
| Mô hình thiếu nhánh | Generator không thể tạo test cho nhánh bị bỏ sót | Rà soát nguồn, ngoại lệ, rủi ro và sự kiện bên ngoài |
| Mô hình quá trừu tượng | Không kiểm tra được dữ liệu hoặc side effect quan trọng | Bổ sung guard, action, output và bất biến cần thiết |
| Mô hình quá chi tiết | Khó hiểu, nhiều đường đi và chi phí bảo trì cao | Chỉ mô hình hóa khác biệt có ý nghĩa hành vi |
| Coverage criterion quá yếu | Có tỷ lệ cao nhưng vẫn bỏ sót tương tác | Kết hợp state, transition, guard và risk coverage |
| Test sequence quá dài | Khó chẩn đoán, reset tốn kém | Giới hạn độ dài, chia mục tiêu và chọn đường đi ngắn có ý nghĩa |
| Adapter không phản ánh hành động thật | Test kiểm tra mô phỏng thay vì SUT | Rà soát ánh xạ action và bằng chứng từ SUT |
| Oracle lấy từ SUT | Lỗi hiện tại bị coi là chuẩn | Dùng yêu cầu hoặc hợp đồng độc lập làm nguồn model |
| Trạng thái đầu không ổn định | Kết quả chạy không tái lập | Kiểm soát fixture, reset và dữ liệu duy nhất |
| Bỏ qua bất đồng bộ | Test quan sát quá sớm hoặc sai thứ tự | Chờ điều kiện/sự kiện và kiểm tra eventual state theo hợp đồng |
| Mô hình lỗi thời | Test không còn phản ánh sản phẩm | Phiên bản hóa và cập nhật theo thay đổi yêu cầu |

## 15. Khi nào kết hợp MBT với kỹ thuật khác?

MBT thường phát huy hiệu quả nhất khi kết hợp với các kỹ thuật thiết kế test khác.

| Nhu cầu | Kỹ thuật bổ sung | Vai trò |
|---|---|---|
| Guard phụ thuộc ngưỡng số hoặc khoảng | Equivalence Partitioning và Boundary Value Analysis | Chọn dữ liệu làm guard đúng/sai và kiểm tra điểm biên |
| Nhiều điều kiện quyết định một transition | Decision Table Testing | Liệt kê tổ hợp và expected action |
| Trạng thái phụ thuộc nhiều thuộc tính | Data model và invariant testing | Kiểm tra quan hệ và tính toàn vẹn dữ liệu |
| Rất nhiều tham số độc lập | Pairwise testing có kiểm soát | Giảm số tổ hợp dữ liệu |
| Nhánh có tác động nghiêm trọng | Risk-based testing | Ưu tiên đường đi và guard quan trọng |
| Dependency bất đồng bộ | Integration, contract và concurrency testing | Kiểm tra thứ tự, timeout, callback và sự kiện trùng |
| Dữ liệu đầu vào phức tạp | Property-based hoặc fuzz testing | Tạo nhiều dữ liệu và kiểm tra bất biến |

Ví dụ, state machine cho phép hủy đơn khi chưa bàn giao. BVA có thể kiểm tra thời điểm ngay trước và sau bàn giao; decision table kiểm tra vai trò, trạng thái thanh toán và điều kiện hủy; risk-based testing ưu tiên nhánh đã thanh toán vì có tác động hoàn tiền.

## 16. Quy trình triển khai MBT trong dự án

Một quy trình thực tế có thể gồm các bước sau:

1. **Chọn phạm vi:** xác định use case hoặc đối tượng có hành vi đủ phức tạp để hưởng lợi từ mô hình.
2. **Thu thập nguồn:** yêu cầu, acceptance criteria, business rule, state definition và hợp đồng tích hợp.
3. **Chọn loại mô hình:** state machine, activity, decision, protocol hoặc data model.
4. **Mô hình hóa:** trạng thái, sự kiện, guard, action, output, bất biến và trạng thái đầu.
5. **Review mô hình:** kiểm tra tính đầy đủ, reachability, dead end, guard và mâu thuẫn.
6. **Chọn coverage criterion:** state, transition, transition pair, guard, requirement hoặc đường đi có giới hạn.
7. **Sinh test:** tạo sequence và dữ liệu theo guard, giới hạn độ dài và rủi ro.
8. **Ánh xạ hành động:** kết nối event trừu tượng với API, UI, simulator hoặc fixture.
9. **Thực thi và so sánh:** kiểm tra trạng thái, output, action và invariant sau từng bước.
10. **Phân tích coverage:** báo cáo phần đã chạy, chưa chạy, không thể đạt và lý do.
11. **Bảo trì:** cập nhật mô hình, adapter, test và truy vết khi yêu cầu thay đổi.

### 16.1. Thông tin cần có trong một test case được sinh

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã duy nhất |
| Model ID / Version | Mô hình và phiên bản đã sinh test |
| Requirement ID | Nguồn yêu cầu hoặc quy tắc |
| Coverage goal | Tiêu chí bao phủ mà test đóng góp |
| Initial state | Trạng thái đầu và cách tạo fixture |
| Event sequence | Chuỗi hành động hoặc sự kiện |
| Guard data | Dữ liệu làm điều kiện đúng/sai |
| Expected state | Trạng thái mong đợi sau từng bước |
| Expected action/output | Side effect và phản hồi cần quan sát |
| Invariants | Bất biến phải giữ |
| Reset strategy | Cách đưa SUT về trạng thái có thể tái lập |
| Evidence | Log, response, event, database state hoặc correlation ID |

### 16.2. Báo cáo coverage có ý nghĩa

Một báo cáo nên nêu:

- Tổng số state, transition và guard khả thi theo phiên bản model.
- Số lượng và tỷ lệ đã được test thực thi.
- Transition hoặc guard chưa được bao phủ.
- Trạng thái không thể đạt và lý do.
- Chuỗi bị giới hạn do độ dài, dữ liệu hoặc môi trường.
- Test được sinh, test đã chạy, test pass/fail và test bị blocked.
- Các rủi ro còn lại và người chấp nhận.

Không báo “MBT coverage 100%” nếu chỉ đạt state coverage. Hãy ghi rõ loại coverage và mẫu số.

## 17. Checklist trước khi chốt mô hình và test suite

- [ ] Mục tiêu nghiệp vụ và ranh giới mô hình được xác định.
- [ ] Loại mô hình phù hợp với hành vi cần kiểm thử.
- [ ] Mọi state có ý nghĩa đều có định nghĩa và nguồn.
- [ ] Event có nguồn phát sinh và dữ liệu cần thiết.
- [ ] Transition có trạng thái nguồn/đích, guard, action và output.
- [ ] Initial state, final state và trạng thái tạm thời được xác định.
- [ ] Chuyển tiếp không hợp lệ và hành vi từ chối được mô tả.
- [ ] Bất biến được xác định và có assertion.
- [ ] Mô hình không có state unreachable hoặc dead end ngoài ý muốn.
- [ ] Guard không chồng lấn hoặc bỏ sót trường hợp chưa được giải thích.
- [ ] Coverage criterion được chọn theo rủi ro và ghi rõ giới hạn.
- [ ] Test sequence có thể tái lập và có dữ liệu tạo trạng thái đầu.
- [ ] Adapter thực thi đúng hành động trừu tượng trên SUT.
- [ ] Oracle kiểm tra trạng thái, action, output và side effect sau mỗi bước.
- [ ] Retry, sự kiện trùng, timeout và xử lý bất đồng bộ được xem xét khi phù hợp.
- [ ] Mỗi state, transition và guard quan trọng truy vết đến yêu cầu và test.
- [ ] Báo cáo phân biệt test đã sinh, đã chạy, pass, fail và blocked.
- [ ] Mô hình và test suite được phiên bản hóa để bảo trì theo thay đổi.

Model-based testing giúp biến hành vi được mô tả trong yêu cầu thành mô hình có thể phân tích và sinh test. Giá trị của nó đến từ mô hình đúng, tiêu chí bao phủ phù hợp và oracle kiểm tra được hành vi thật của SUT. Khi mô hình hóa rõ trạng thái, sự kiện, guard, action và bất biến, nhóm có thể tạo chuỗi test có hệ thống, phát hiện chuyển tiếp bị bỏ sót và giải thích chính xác phần hành vi nào đã được kiểm tra.
