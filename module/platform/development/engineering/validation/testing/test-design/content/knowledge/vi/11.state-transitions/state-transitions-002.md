# Phân biệt trạng thái với giá trị dữ liệu đơn thuần

Trong một hệ thống, nhiều trường dữ liệu có thể nhận các giá trị hữu hạn như `draft`, `approved`, `high`, `VND` hoặc `card`. Tuy nhiên, không phải trường nào có nhiều giá trị cũng mô tả trạng thái của một quy trình. Trạng thái biểu diễn một chế độ tồn tại của đối tượng hoặc quy trình tại một thời điểm; nó quyết định sự kiện nào được chấp nhận, hành động nào được phép và điều kiện nào phải luôn đúng. Giá trị dữ liệu đơn thuần mô tả một thuộc tính của đối tượng, thường có thể thay đổi mà không làm thay đổi vòng đời của đối tượng.

Phân biệt hai khái niệm này rất quan trọng khi thiết kế test. Nếu coi mọi giá trị enum là trạng thái, nhóm có thể tạo mô hình chuyển trạng thái không cần thiết. Ngược lại, nếu chỉ xem trạng thái là một chuỗi được lưu trong cơ sở dữ liệu, nhóm dễ bỏ qua quy tắc chuyển đổi, sự kiện không hợp lệ và tác động phụ thuộc vào trạng thái. Trong **VALIDATION_TESTING_TEST_DESIGN**, người kiểm thử cần chuyển các quy tắc nghiệp vụ thành test case có tiền điều kiện, sự kiện, kết quả kỳ vọng và khả năng truy vết rõ ràng.

## 1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ trong hệ thống đơn hàng |
|---|---|---|
| Đối tượng (entity) | Thực thể có định danh và vòng đời cần quản lý | Đơn hàng `ORD-1001` |
| Trạng thái (state) | Chế độ của đối tượng tại một thời điểm, gắn với quy tắc và hành vi được phép | Nháp, chờ thanh toán, đã thanh toán, đã hủy |
| Giá trị dữ liệu (data value) | Giá trị của một thuộc tính mô tả đối tượng | Tổng tiền 500.000đ, tiền tệ VND, phương thức thẻ |
| Sự kiện (event) | Điều xảy ra và có thể kích hoạt việc xử lý hoặc chuyển trạng thái | Người dùng gửi đơn, cổng thanh toán xác nhận thành công |
| Chuyển trạng thái (transition) | Quy tắc biến đổi từ trạng thái hiện tại sang trạng thái tiếp theo khi có sự kiện và điều kiện phù hợp | Chờ thanh toán + xác nhận thành công → Đã thanh toán |
| Điều kiện bảo vệ (guard) | Điều kiện phải đúng để transition được thực hiện | Đơn đã gửi, số tiền hợp lệ, giao dịch thuộc đúng đơn |
| Hành động (action/effect) | Công việc hệ thống thực hiện khi transition xảy ra | Ghi nhận giao dịch, phát hành biên nhận, ghi nhật ký |
| Bất biến (invariant) | Quy tắc phải đúng trong một hoặc nhiều trạng thái | Đơn đã thanh toán phải có giao dịch thành công được liên kết |

Một trạng thái không chỉ là tên hoặc mã lưu trữ. Nó mang ý nghĩa nghiệp vụ và giới hạn hành vi. Ví dụ, khi đơn hàng ở trạng thái `Đã thanh toán`, hệ thống có thể không cho sửa tổng tiền hoặc gửi yêu cầu thanh toán lần nữa. Khi đơn ở trạng thái `Nháp`, người tạo có thể sửa địa chỉ và danh sách sản phẩm. Chính những quy tắc này làm cho trạng thái khác với một thuộc tính dữ liệu thông thường.

## 2. Trạng thái không đồng nghĩa với một giá trị enum

Một trường trong cơ sở dữ liệu thường được dùng để lưu mã trạng thái, chẳng hạn `order.status = "PAID"`. Trường này là cách biểu diễn trạng thái. Ý nghĩa của trạng thái còn bao gồm những chuyển đổi được phép, điều kiện chuyển đổi, hành động đi kèm và các bất biến cần duy trì.

Ngược lại, một trường có tập giá trị giới hạn chưa chắc là trạng thái:

| Trường | Giá trị ví dụ | Có phải trạng thái? | Lý do |
|---|---|---|---|
| `orderStatus` | `DRAFT`, `SUBMITTED`, `PAID` | Thường là có | Mỗi giá trị tương ứng với một giai đoạn của vòng đời đơn hàng và quy định hành động được phép |
| `paymentMethod` | `CARD`, `WALLET`, `BANK_TRANSFER` | Không | Mô tả cách thanh toán; đổi phương thức không tự nó tạo ra một giai đoạn vòng đời mới |
| `priority` | `LOW`, `MEDIUM`, `HIGH` | Thường là không | Mô tả mức ưu tiên; có thể thay đổi trong khi đối tượng giữ nguyên giai đoạn xử lý |
| `currency` | `VND`, `USD`, `EUR` | Không | Mô tả đơn vị tiền tệ |
| `accountStatus` | `ACTIVE`, `SUSPENDED`, `CLOSED` | Có thể là có | Nếu mỗi giá trị quy định hành vi, quyền và các chuyển đổi vòng đời tài khoản |
| `temperatureUnit` | `C`, `F` | Không | Mô tả đơn vị đo, không biểu diễn giai đoạn xử lý |

Tên trường không quyết định bản chất của nó. `status` có thể được dùng sai để lưu một thuộc tính như `HIGH` hoặc `INTERNAL`; một trường mang tên `phase` hoặc `mode` vẫn có thể mô tả trạng thái nếu nó chi phối vòng đời và hành vi. Hãy xem quy tắc nghiệp vụ và các chuyển đổi thực tế thay vì kết luận dựa trên tên biến hoặc kiểu dữ liệu.

### 2.1. Một thay đổi dữ liệu có thể không phải chuyển trạng thái

Giả sử đơn hàng đang ở trạng thái `Nháp`. Người dùng đổi địa chỉ giao hàng, thêm ghi chú hoặc thay đổi phương thức thanh toán. Các thuộc tính của đơn hàng đã thay đổi, nhưng đơn hàng vẫn ở trạng thái `Nháp`. Nếu người dùng chọn “Gửi đơn”, hệ thống kiểm tra dữ liệu bắt buộc và chuyển đơn sang `Chờ xác nhận`. Đây mới là một chuyển trạng thái vì vòng đời và tập hành động được phép đã thay đổi.

Ví dụ khác: mức ưu tiên của một phiếu hỗ trợ thay đổi từ `Thấp` sang `Cao`. Nếu cả hai giá trị vẫn cho phép cùng các hành động như phân công, trao đổi và đóng phiếu, đây chỉ là thay đổi thuộc tính. Nếu chính sách quy định phiếu ưu tiên cao đi vào một quy trình xử lý riêng với SLA và quyền xử lý khác, hệ thống có thể mô hình hóa sự khác biệt đó thành trạng thái hoặc một chiều quy trình riêng. Quyết định phải dựa trên ý nghĩa nghiệp vụ, không chỉ dựa trên việc giá trị có thay đổi.

### 2.2. Một trạng thái có thể được suy ra từ nhiều trường

Không phải hệ thống nào cũng lưu trạng thái trong một cột duy nhất. Trạng thái có thể được suy ra từ nhiều dữ liệu, ví dụ:

- Hồ sơ đã được gửi (`submittedAt` có giá trị) và chưa được phê duyệt (`approvedAt` rỗng) → đang chờ duyệt.
- Hợp đồng đã đến ngày hiệu lực (`effectiveAt`) và chưa đến ngày kết thúc (`endAt`) → đang có hiệu lực.
- Tài khoản bị khóa (`locked = true`) hoặc đã đóng (`closedAt` có giá trị) → không thể đăng nhập, nhưng hai trường hợp có thể có quy tắc khôi phục khác nhau.

Khi trạng thái được suy ra, cần xác định biểu thức hoặc thứ tự ưu tiên của các điều kiện. Nếu hai trường tạo ra kết quả mâu thuẫn, ví dụ `closedAt` đã có giá trị nhưng `active = true`, hệ thống phải có quy tắc nhất quán. Test nên kiểm tra cả trạng thái suy ra và những tổ hợp dữ liệu không nhất quán.

## 3. Mô hình trạng thái và chuyển đổi

Mô hình chuyển trạng thái mô tả tập trạng thái, sự kiện, điều kiện và hành động làm thay đổi trạng thái. Một mô hình đơn giản có thể biểu diễn bằng máy trạng thái hữu hạn (finite state machine). Mô hình giúp trả lời bốn câu hỏi:

1. Đối tượng có thể ở những trạng thái nào?
2. Sự kiện nào có thể xảy ra trong từng trạng thái?
3. Điều kiện nào phải đúng để chấp nhận sự kiện?
4. Sau khi chuyển trạng thái, hệ thống phải cập nhật dữ liệu và thực hiện hành động nào?

Ví dụ, vòng đời đơn hàng tối giản:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingPayment: Submit [valid order]
    PendingPayment --> Paid: PaymentSucceeded [verified]
    PendingPayment --> PaymentFailed: PaymentFailed
    PaymentFailed --> PendingPayment: Retry [retry allowed]
    Draft --> Cancelled: Cancel
    PendingPayment --> Cancelled: Cancel [not captured]
    Paid --> Refunded: RefundApproved [refundable]
    Paid --> Completed: FulfilmentCompleted
    Refunded --> [*]
    Completed --> [*]
    Cancelled --> [*]
```

Sơ đồ chỉ là ví dụ. Mỗi sản phẩm cần xác định rõ trạng thái cuối, điều kiện hoàn tiền, khả năng hủy và các chuyển đổi đặc thù. Không nên thêm trạng thái chỉ để phản ánh mọi giá trị của một trường dữ liệu.

### 3.1. Đặc tả một chuyển trạng thái

Một transition nên được mô tả đủ rõ để có thể kiểm thử:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Trạng thái nguồn | Đối tượng phải đang ở trạng thái nào? | `PendingPayment` |
| Sự kiện | Điều gì kích hoạt xử lý? | `PaymentSucceeded` |
| Actor / nguồn sự kiện | Ai hoặc hệ thống nào phát sinh sự kiện? | Cổng thanh toán đã xác thực |
| Guard | Điều kiện nào phải đúng? | Mã giao dịch hợp lệ, đúng đơn và đúng số tiền |
| Trạng thái đích | Nếu được chấp nhận, đối tượng chuyển sang đâu? | `Paid` |
| Action / effect | Hệ thống cần làm gì? | Lưu giao dịch, ghi nhật ký, gửi biên nhận |
| Invariant | Quy tắc nào phải đúng sau chuyển đổi? | Không ghi nhận thanh toán hai lần |

Một mô tả transition có thể viết ngắn gọn như sau: “Khi đơn ở `Chờ thanh toán` nhận sự kiện `PaymentSucceeded`, nếu chữ ký callback hợp lệ, mã đơn và số tiền khớp giao dịch đang chờ, hệ thống chuyển đơn sang `Đã thanh toán`, ghi nhận mã giao dịch và chỉ phát sinh một lần hiệu ứng thanh toán.” Mô tả này cung cấp nguồn để viết tiền điều kiện, dữ liệu đầu vào, bước thực hiện và kết quả kỳ vọng.

### 3.2. Trạng thái đầu, trạng thái cuối và trạng thái trung gian

Trạng thái đầu là điểm bắt đầu vòng đời của đối tượng. Trạng thái trung gian cho phép các hoạt động tiếp tục, ví dụ `Chờ duyệt` hoặc `Đang xử lý`. Trạng thái cuối biểu thị một nhánh vòng đời đã kết thúc, ví dụ `Đã hủy`, `Đã hoàn tất` hoặc `Đã đóng`.

Không phải mọi trạng thái cuối đều giống nhau. `Đã hủy` có thể kết thúc trước khi thanh toán; `Đã hoàn tiền` có thể kết thúc sau một giao dịch đã thanh toán; `Đã hoàn tất` có thể không cho sửa nội dung nhưng vẫn cho phép xem hoặc tải hóa đơn. Cần mô tả hành động còn được phép sau trạng thái cuối và xác định trạng thái nào có thể mở lại nếu nghiệp vụ cho phép.

## 4. Quy tắc giúp xác định một giá trị có thực sự là trạng thái

Khi chưa rõ một trường có nên được mô hình hóa thành trạng thái, hãy kiểm tra các dấu hiệu sau:

- Giá trị biểu diễn một giai đoạn hoặc chế độ tồn tại của đối tượng, thay vì chỉ mô tả một đặc điểm.
- Các hành động được phép hoặc bị cấm thay đổi theo giá trị đó.
- Có tập sự kiện hoặc điều kiện chuyển từ giá trị này sang giá trị khác.
- Chuyển đổi có ý nghĩa nghiệp vụ, cần lưu dấu vết hoặc kiểm soát quyền.
- Có bất biến cần được duy trì khi đối tượng ở giá trị đó.
- Một số giá trị có thể là trạng thái đầu, trạng thái cuối hoặc trạng thái tạm thời.

Không nhất thiết mọi dấu hiệu đều phải xuất hiện. Nhưng nếu một giá trị không làm thay đổi hành vi, không có quy tắc chuyển đổi và chỉ mô tả thuộc tính, nó thường không cần được xem là trạng thái của một máy trạng thái.

Một câu hỏi thực tế hữu ích là: “Nếu giá trị này thay đổi, những hành động nào trở nên được phép hoặc bị cấm, và quy tắc nào quyết định việc thay đổi đó?” Nếu không có câu trả lời nghiệp vụ cụ thể, có thể trường đó chỉ là dữ liệu mô tả.

## 5. Thiết kế test cho trạng thái và chuyển đổi

Kiểm thử trạng thái không dừng ở việc xác nhận một giá trị đã được lưu. Cần kiểm tra trạng thái nguồn, sự kiện, guard, trạng thái đích, action và invariant. Các tiêu chí bao phủ thường dùng gồm:

| Tiêu chí | Nội dung bao phủ | Câu hỏi kiểm thử |
|---|---|---|
| State coverage | Mỗi trạng thái được đi tới ít nhất một lần | Có thể tạo và quan sát từng trạng thái không? |
| Transition coverage | Mỗi chuyển đổi được phép được thực hiện ít nhất một lần | Mọi đường chuyển hợp lệ đã được kiểm tra chưa? |
| Transition-pair coverage | Mỗi cặp chuyển đổi liên tiếp được kiểm tra | Kết quả của chuyển trước có ảnh hưởng đúng đến chuyển sau không? |
| Guard coverage | Điều kiện bảo vệ đúng và sai đều được kiểm tra | Hệ thống có từ chối khi thiếu điều kiện không? |
| Invalid-transition coverage | Các sự kiện không được phép ở trạng thái hiện tại được thử | Sự kiện sai có bị từ chối mà không làm hỏng dữ liệu không? |
| Path / sequence coverage | Các chuỗi sự kiện quan trọng được kiểm tra | Thứ tự, lặp lại, hủy hoặc thử lại có đúng không? |

Bao phủ mọi trạng thái không đồng nghĩa với bao phủ mọi chuyển đổi. Ví dụ, test có thể tạo được `Nháp`, `Chờ thanh toán` và `Đã thanh toán`, nhưng chưa kiểm tra nhánh `Thanh toán thất bại` hoặc `Hủy`. Tương tự, bao phủ mọi transition đơn lẻ không bảo đảm mọi chuỗi hai hoặc ba transition đều đúng. Chọn mức bao phủ theo độ phức tạp và rủi ro của quy trình.

### 5.1. Kiểm tra chuyển đổi hợp lệ

Với mỗi transition được đặc tả, tạo ít nhất một test có trạng thái nguồn đúng, actor và sự kiện phù hợp, guard thỏa mãn và dữ liệu đầu vào hợp lệ. Kiểm tra trạng thái đích, các trường dữ liệu thay đổi, bản ghi lịch sử, thông báo và hiệu ứng tích hợp.

### 5.2. Kiểm tra chuyển đổi không hợp lệ

Thử gửi sự kiện không được phép ở trạng thái hiện tại, ví dụ yêu cầu hoàn tiền khi đơn còn là bản nháp hoặc gửi thanh toán lần đầu cho đơn đã hủy. Kết quả kỳ vọng thường gồm:

- Yêu cầu bị từ chối theo hợp đồng API hoặc giao diện.
- Trạng thái và dữ liệu nghiệp vụ không bị thay đổi ngoài ý muốn.
- Không phát sinh tác động phụ như trừ tiền, gửi thông báo hoặc tạo bản ghi trùng.
- Lỗi được ghi nhận đủ để điều tra nhưng không làm lộ dữ liệu nhạy cảm.

### 5.3. Kiểm tra guard và ranh giới điều kiện

Một transition có thể chỉ được phép khi thỏa điều kiện, chẳng hạn đơn phải có tổng tiền dương, người duyệt không phải người tạo hoặc giao dịch phải khớp số tiền. Kiểm tra cả trường hợp guard đúng và guard sai. Nếu guard dựa trên giá trị số, kết hợp phân tích giá trị biên; nếu dựa trên quyền, kết hợp kiểm thử phân quyền; nếu dựa trên thời hạn, kiểm tra trước, đúng tại và sau thời điểm hết hạn.

### 5.4. Kiểm tra sự kiện lặp, sai thứ tự và đồng thời

Trong hệ thống bất đồng bộ, callback hoặc thông điệp có thể đến trễ, lặp hoặc không theo thứ tự dự kiến. Ví dụ, callback thanh toán thành công có thể đến hai lần, hoặc callback thất bại đến sau callback thành công. Hệ thống cần quy định cách xử lý dựa trên mã giao dịch, phiên bản trạng thái hoặc khóa idempotency.

Test nên kiểm tra sự kiện lặp không tạo hiệu ứng hai lần, sự kiện cũ không ghi đè trạng thái mới và hai yêu cầu đồng thời không làm đối tượng rơi vào trạng thái mâu thuẫn. Với thao tác có thể chạy lại, cần xác minh tính idempotent theo hợp đồng. Không giả định mọi sự kiện đến sau đều mới hơn; hãy dùng thứ tự nghiệp vụ hoặc dấu thời gian/phiên bản đã được định nghĩa.

## 6. Ví dụ test cho vòng đời đơn hàng

Giả sử hệ thống có các quy tắc minh họa:

- Đơn mới tạo ở trạng thái `Nháp`; người tạo có thể sửa dữ liệu.
- Đơn chỉ được gửi khi có ít nhất một sản phẩm và địa chỉ giao hàng hợp lệ.
- Đơn đã gửi chuyển sang `Chờ thanh toán`.
- Callback thanh toán hợp lệ và khớp số tiền sẽ chuyển đơn sang `Đã thanh toán`.
- Đơn ở `Nháp` hoặc `Chờ thanh toán` có thể bị hủy theo điều kiện; đơn đã thanh toán phải đi qua quy trình hoàn tiền.
- Một giao dịch thành công chỉ được ghi nhận một lần.

Các quy tắc trên là giả định minh họa. Khi áp dụng vào sản phẩm thật, phải thay bằng yêu cầu đã được chủ sở hữu nghiệp vụ xác nhận.

| Test ID | Trạng thái ban đầu | Sự kiện / điều kiện | Kết quả kỳ vọng |
|---|---|---|---|
| ST-01 | Chưa có đơn | Tạo đơn với dữ liệu hợp lệ | Tạo đối tượng ở trạng thái `Nháp` |
| ST-02 | Nháp | Sửa địa chỉ giao hàng hợp lệ | Địa chỉ được cập nhật; trạng thái vẫn là `Nháp` |
| ST-03 | Nháp | Gửi đơn có sản phẩm và địa chỉ hợp lệ | Chuyển sang `Chờ thanh toán`; ghi thời điểm gửi |
| ST-04 | Nháp | Gửi đơn không có sản phẩm | Bị từ chối; trạng thái vẫn là `Nháp`; không tạo yêu cầu thanh toán |
| ST-05 | Chờ thanh toán | Callback thành công hợp lệ, đúng đơn và số tiền | Chuyển sang `Đã thanh toán`; lưu giao dịch và ghi lịch sử |
| ST-06 | Chờ thanh toán | Callback sai chữ ký hoặc sai số tiền | Bị từ chối/đưa vào xử lý lỗi theo hợp đồng; không chuyển sang `Đã thanh toán` |
| ST-07 | Đã thanh toán | Gửi lại cùng callback thành công | Không ghi nhận giao dịch hoặc phát sinh hiệu ứng lần thứ hai |
| ST-08 | Đã thanh toán | Yêu cầu hủy trực tiếp | Bị từ chối hoặc chuyển sang quy trình hoàn tiền theo chính sách; không âm thầm chuyển sang `Đã hủy` |
| ST-09 | Đã hủy | Callback thanh toán thành công đến muộn | Không tự chuyển đơn sang `Đã thanh toán`; xử lý giao dịch theo quy tắc sự kiện đến muộn |
| ST-10 | Nháp | Gửi sự kiện `PaymentSucceeded` trước khi đơn được gửi | Không chấp nhận chuyển trạng thái; không ghi nhận thanh toán |

ST-02 là ví dụ quan trọng để phân biệt thay đổi dữ liệu với chuyển trạng thái: địa chỉ thay đổi nhưng vòng đời vẫn ở `Nháp`. ST-03 mới là chuyển trạng thái vì hành động gửi đơn làm thay đổi giai đoạn và các hành động được phép tiếp theo. ST-07 đến ST-10 kiểm tra tính an toàn khi sự kiện lặp, đến muộn hoặc sai thứ tự.

## 7. Những lỗi thiết kế mô hình thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi mọi enum là trạng thái | Mô hình phình to, khó hiểu và test nhiều trường hợp không có ý nghĩa vòng đời | Xác định giá trị nào thực sự làm thay đổi hành vi và quy tắc chuyển đổi |
| Chỉ lưu tên trạng thái mà không đặc tả transition | Không biết sự kiện nào được phép hoặc điều kiện nào cần kiểm tra | Viết bảng chuyển đổi gồm nguồn, sự kiện, guard, đích và action |
| Cho phép cập nhật trạng thái tùy ý | Đối tượng có thể nhảy qua bước nghiệp vụ hoặc vào trạng thái không hợp lệ | Chỉ cho phép chuyển đổi qua các sự kiện và quy tắc đã định nghĩa |
| Bỏ qua trạng thái cuối | Đối tượng đã kết thúc vẫn bị sửa hoặc xử lý lại | Xác định rõ hành động được phép và quy tắc mở lại |
| Không kiểm tra sự kiện lặp | Có thể thanh toán, gửi thông báo hoặc tạo hồ sơ hai lần | Thiết kế kiểm thử idempotency và khóa giao dịch |
| Chỉ kiểm tra trạng thái đích | Bỏ sót tác động phụ, lịch sử và bất biến | Xác minh cả dữ liệu, action, event log và hiệu ứng tích hợp |
| Gộp nhiều trạng thái có quy tắc khác nhau | Quyền và hành vi bị áp dụng sai | Tách trạng thái khi hành động, transition hoặc invariant khác nhau |
| Nhầm thuộc tính với trạng thái | Thay đổi dữ liệu thông thường bị hiểu thành bước quy trình | Phân tích ý nghĩa nghiệp vụ và tập hành động được phép |

## 8. Quy trình phân tích và thiết kế test chuyển trạng thái

1. **Chọn đối tượng có vòng đời:** xác định entity hoặc quy trình cần kiểm thử và điểm bắt đầu/kết thúc.
2. **Liệt kê trạng thái có ý nghĩa nghiệp vụ:** mô tả điều kiện để đối tượng thuộc từng trạng thái và hành động được phép.
3. **Phân loại các trường dữ liệu:** xác định trường nào chỉ mô tả thuộc tính, trường nào biểu diễn hoặc tham gia suy ra trạng thái.
4. **Liệt kê sự kiện và actor:** ghi nguồn sự kiện, điều kiện phát sinh và quyền của người hoặc hệ thống gửi sự kiện.
5. **Lập bảng transition:** với từng trạng thái nguồn và sự kiện, xác định guard, trạng thái đích, action và invariant.
6. **Xác định chuyển đổi bị cấm:** ghi rõ sự kiện không hợp lệ và phản hồi mong đợi, kể cả việc dữ liệu có được giữ nguyên hay không.
7. **Chọn tiêu chí bao phủ:** cân nhắc state, transition, transition-pair, guard và các chuỗi có rủi ro cao.
8. **Viết test và chuẩn bị dữ liệu:** mỗi test có trạng thái ban đầu, actor, sự kiện, dữ liệu, bước thực hiện, kết quả và bằng chứng.
9. **Kiểm tra tình huống bất đồng bộ:** xem xét sự kiện lặp, đến muộn, sai thứ tự, retry và yêu cầu đồng thời.
10. **Truy vết và duy trì:** liên kết test với yêu cầu và transition; cập nhật mô hình khi quy trình hoặc chính sách thay đổi.

Trước khi hoàn tất, hãy tự kiểm tra:

- Mỗi trạng thái có định nghĩa rõ và phân biệt được với các trạng thái khác không?
- Các giá trị enum nào chỉ là thuộc tính dữ liệu đã được tách khỏi mô hình trạng thái chưa?
- Mỗi transition có trạng thái nguồn, sự kiện, guard và trạng thái đích cụ thể không?
- Có kiểm tra cả chuyển đổi hợp lệ và không hợp lệ không?
- Các hành động phụ và bất biến sau transition có được xác minh không?
- Trạng thái cuối, sự kiện lặp, sự kiện đến muộn và retry đã được xem xét chưa?
- Tiêu chí bao phủ đã được ghi rõ và truy vết đến yêu cầu chưa?

## 9. Kết luận

Trạng thái mô tả chế độ tồn tại của một đối tượng và chi phối những sự kiện, hành động cùng quy tắc được phép tại thời điểm đó. Giá trị dữ liệu đơn thuần mô tả thuộc tính; nó có thể thay đổi mà không làm đối tượng chuyển sang một giai đoạn vòng đời khác. Một trường `status` có thể lưu mã trạng thái, nhưng ý nghĩa trạng thái nằm trong mô hình transition, điều kiện, hành động và bất biến đi kèm.

Khi phân tích yêu cầu, hãy xác định rõ đâu là trạng thái, đâu là thuộc tính, sự kiện nào làm thay đổi trạng thái và điều kiện nào phải đúng. Khi thiết kế test, kiểm tra trạng thái nguồn, chuyển đổi hợp lệ và bị cấm, guard, hiệu ứng phụ, sự kiện lặp và thứ tự xử lý. Cách làm này giúp phát hiện lỗi quy trình mà việc kiểm tra riêng từng giá trị dữ liệu không thể phát hiện.
