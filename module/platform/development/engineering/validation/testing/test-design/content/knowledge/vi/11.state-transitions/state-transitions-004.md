# Biểu diễn bằng sơ đồ hoặc bảng chuyển trạng thái

## Mục tiêu và phạm vi

Nhiều chức năng không chỉ nhận một đầu vào rồi trả về kết quả. Chúng duy trì trạng thái, nhận sự kiện theo thời gian và chỉ cho phép một số hành động nhất định tại mỗi thời điểm. Một đơn hàng đang chờ thanh toán có thể được xác nhận, thất bại, hết hạn hoặc bị hủy. Một tài khoản có thể hoạt động, bị khóa tạm thời, được mở khóa hoặc bị vô hiệu hóa. Nếu chỉ kiểm tra từng thao tác riêng lẻ mà không xem trạng thái trước đó, nhóm dễ bỏ sót lỗi như cho phép thanh toán sau khi đơn đã hủy, mở khóa tài khoản đã vô hiệu hóa hoặc xử lý một thông báo lặp hai lần.

Mô hình chuyển trạng thái giúp biểu diễn cách một đối tượng thay đổi trạng thái khi nhận sự kiện. Có thể mô tả mô hình bằng **sơ đồ trạng thái** để nhìn thấy luồng và nhánh, hoặc bằng **bảng chuyển trạng thái** để liệt kê điều kiện, hành động và kết quả một cách có hệ thống. Hai cách biểu diễn bổ sung cho nhau và tạo nền tảng để thiết kế test case theo trạng thái, chuyển tiếp, chuỗi sự kiện và các chuyển tiếp không hợp lệ.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào việc biến quy tắc nghiệp vụ thành test case có tiền điều kiện, sự kiện đầu vào, trạng thái mong đợi, kết quả quan sát và liên kết truy vết. Người học sẽ thực hành mô hình hóa một vòng đời, xác định chuyển tiếp hợp lệ và không hợp lệ, đọc sơ đồ, xây bảng chuyển tiếp, rồi suy ra tập kiểm thử có độ bao phủ phù hợp với rủi ro.

Sau bài học, người học có thể:

- Phân biệt trạng thái, sự kiện, chuyển tiếp, điều kiện bảo vệ và hành động.
- Xác định phạm vi của đối tượng được mô hình hóa và trạng thái khởi đầu, trạng thái kết thúc.
- Biểu diễn vòng đời bằng sơ đồ trạng thái và bảng chuyển trạng thái.
- Chọn sơ đồ hay bảng theo mục đích trao đổi và kiểm tra tính đầy đủ.
- Mô tả chuyển tiếp có điều kiện, chuyển tiếp tự quay về trạng thái hiện tại và sự kiện không hợp lệ.
- Phân biệt trạng thái không thể đạt tới với chuyển tiếp không được phép.
- Thiết kế test case từ trạng thái ban đầu, sự kiện, điều kiện và kết quả mong đợi.
- Áp dụng bao phủ trạng thái, bao phủ chuyển tiếp và bao phủ chuỗi chuyển tiếp.
- Kiểm tra sự kiện lặp, sự kiện đến sai thứ tự, timeout và xử lý bất đồng bộ.
- Duy trì bất biến, truy vết yêu cầu và ưu tiên kiểm thử theo rủi ro.

## 1. Mô hình chuyển trạng thái là gì?

Mô hình chuyển trạng thái (State Transition Model) mô tả các trạng thái mà một đối tượng có thể ở trong suốt vòng đời và các sự kiện làm đối tượng chuyển từ trạng thái này sang trạng thái khác.

Một chuyển tiếp thường có cấu trúc:

\[
\text{Trạng thái hiện tại} + \text{Sự kiện} + \text{Điều kiện}
\rightarrow
\text{Hành động} + \text{Trạng thái kế tiếp}
\]

Trong đó:

- **Trạng thái (State):** tình trạng hiện tại có ý nghĩa nghiệp vụ của đối tượng.
- **Sự kiện (Event):** điều xảy ra và có thể kích hoạt xử lý, ví dụ người dùng gửi yêu cầu, hệ thống nhận webhook hoặc bộ hẹn giờ hết hạn.
- **Điều kiện bảo vệ (Guard):** biểu thức phải đúng để chuyển tiếp được phép, ví dụ số tiền thanh toán khớp số tiền phải trả.
- **Hành động (Action):** việc hệ thống thực hiện khi chuyển tiếp, ví dụ ghi nhận thanh toán, phát sự kiện hoặc giải phóng tồn kho.
- **Trạng thái kế tiếp (Next State):** trạng thái sau khi xử lý sự kiện thành công.

Ví dụ, một đơn hàng đang ở trạng thái PENDING_PAYMENT. Khi hệ thống nhận thông báo thanh toán thành công, đã xác thực chữ ký và xác nhận số tiền khớp đơn hàng, đơn chuyển sang PAID. Nếu thông báo có chữ ký sai, điều kiện không đạt và đơn không được chuyển sang PAID.

### 1.1. Trạng thái không phải là hành động

Các tên như PENDING_PAYMENT, PAID, CANCELLED biểu diễn tình trạng của đơn hàng. Các tên như submit_order, payment_success, cancel_order biểu diễn sự kiện hoặc hành động.

Không nên đặt trạng thái là PAYMENT_SUCCESS_EVENT hoặc đặt sự kiện là IS_PAID nếu điều đó làm mờ khác biệt giữa tình trạng kéo dài và sự kiện xảy ra tại một thời điểm.

Một trạng thái thường tồn tại sau khi sự kiện kết thúc. Một sự kiện có thể chỉ xảy ra tức thời nhưng làm thay đổi trạng thái.

### 1.2. Một đối tượng có thể có nhiều trạng thái nhưng chỉ ở một trạng thái tại một thời điểm

Trong mô hình trạng thái đơn giản, một đơn hàng ở đúng một trạng thái tại một thời điểm. Ví dụ, đơn không thể đồng thời là PAID và CANCELLED nếu mô hình quy định đây là các trạng thái loại trừ nhau.

Nếu nghiệp vụ có nhiều chiều độc lập, chẳng hạn trạng thái đơn hàng, trạng thái thanh toán và trạng thái giao hàng, không nên gộp mọi tổ hợp thành một danh sách trạng thái khổng lồ. Có thể mô hình hóa thành các máy trạng thái riêng và xác định quy tắc phối hợp giữa chúng.

Ví dụ:

- Đơn hàng: CREATED, CONFIRMED, CANCELLED, COMPLETED.
- Thanh toán: NOT_STARTED, PENDING, SUCCEEDED, FAILED, REFUNDED.
- Giao hàng: NOT_FULFILLED, PACKING, SHIPPED, DELIVERED.

Một đơn có thể ở trạng thái CONFIRMED trong khi thanh toán SUCCEEDED và giao hàng PACKING. Đây là các trạng thái của ba đối tượng hoặc ba chiều khác nhau. Nếu gộp thành một trạng thái như CONFIRMED_PAID_PACKING, số tổ hợp tăng nhanh và mô hình khó bảo trì.

### 1.3. Trạng thái khởi đầu và trạng thái kết thúc

- **Trạng thái khởi đầu (Initial State):** trạng thái khi đối tượng bắt đầu vòng đời được mô hình hóa.
- **Trạng thái kết thúc (Final / Terminal State):** trạng thái mà theo quy tắc, đối tượng không tiếp tục các chuyển tiếp thông thường trong vòng đời đó.

Ví dụ, CANCELLED, EXPIRED hoặc REFUNDED có thể là trạng thái kết thúc của một quy trình cụ thể. Tuy nhiên, có hệ thống cho phép khôi phục đơn đã hủy bằng một quy trình đặc biệt. Khi đó, cần mô hình hóa sự kiện khôi phục và điều kiện tương ứng, không tự coi trạng thái là kết thúc tuyệt đối.

Trạng thái kết thúc phải được xác định theo phạm vi mô hình, không chỉ theo tên trạng thái.

## 2. Các thành phần cần xác định trước khi vẽ

Trước khi tạo sơ đồ hoặc bảng, hãy xác định các thành phần của mô hình.

### 2.1. Đối tượng được mô hình hóa

Nêu rõ trạng thái thuộc về đối tượng nào:

- Một đơn hàng.
- Một giao dịch thanh toán.
- Một tài khoản người dùng.
- Một yêu cầu hỗ trợ.
- Một phiên đăng nhập.
- Một hồ sơ phê duyệt.

Tránh dùng một mô hình cho nhiều đối tượng có vòng đời khác nhau. Ví dụ, trạng thái thanh toán không nhất thiết giống trạng thái đơn hàng. Một giao dịch có thể FAILED trong khi đơn vẫn PENDING_PAYMENT để chờ người dùng thử lại.

### 2.2. Danh sách trạng thái

Mỗi trạng thái cần có:

- Tên duy nhất, dễ hiểu.
- Định nghĩa nghiệp vụ.
- Điều kiện để đi vào trạng thái.
- Những hành động được phép khi đang ở trạng thái đó.
- Những sự kiện có thể làm rời trạng thái.
- Có phải trạng thái khởi đầu hoặc kết thúc không.

Ví dụ:

| State | Ý nghĩa | Có thể tiếp tục? |
|---|---|---|
| CART | Đơn đã được tạo nhưng chưa gửi thanh toán | Có |
| PENDING_PAYMENT | Đang chờ kết quả thanh toán | Có |
| PAID | Đã xác nhận thanh toán hợp lệ | Có, có thể đi vào quy trình hoàn tiền |
| PAYMENT_FAILED | Lần thanh toán gần nhất thất bại | Có, có thể thử lại hoặc hủy |
| CANCELLED | Đơn đã bị hủy theo quy tắc | Không trong luồng thông thường |
| EXPIRED | Đã hết thời hạn thanh toán | Không trong luồng thông thường |
| REFUNDED | Khoản thanh toán đã được hoàn theo quy trình | Kết thúc quy trình hoàn tiền |

Định nghĩa trạng thái phải đủ rõ để người kiểm thử phân biệt chúng qua dữ liệu hoặc hành vi quan sát được.

### 2.3. Danh sách sự kiện

Sự kiện là nguyên nhân kích hoạt chuyển tiếp. Ví dụ:

- submit_order: gửi đơn.
- payment_success: nhận kết quả thanh toán thành công.
- payment_failure: nhận kết quả thanh toán thất bại.
- retry_payment: yêu cầu thử thanh toán lại.
- cancel_order: yêu cầu hủy.
- payment_timeout: hết thời gian chờ.
- refund_approved: hoàn tiền được chấp thuận.
- duplicate_callback: nhận lại thông báo đã xử lý.

Sự kiện có thể đến từ người dùng, hệ thống nội bộ, dịch vụ ngoài hoặc bộ hẹn giờ. Cần xác định nguồn, dữ liệu đi kèm và cách xác thực sự kiện.

### 2.4. Điều kiện bảo vệ (Guard)

Một sự kiện không phải lúc nào cũng hợp lệ. Chẳng hạn, payment_success chỉ có thể xác nhận đơn nếu:

- Chữ ký thông báo hợp lệ.
- Mã giao dịch khớp giao dịch đang chờ.
- Số tiền và đơn vị tiền tệ khớp đơn hàng.
- Giao dịch chưa được xử lý trước đó.
- Đơn vẫn ở trạng thái cho phép nhận thanh toán.

Guard phải được ghi rõ khi nó ảnh hưởng đến việc chuyển trạng thái. Nếu guard không đạt, cần xác định hệ thống từ chối, bỏ qua, giữ trạng thái hay đưa sự kiện vào hàng chờ xử lý.

### 2.5. Hành động và tác động phụ

Một chuyển tiếp có thể cập nhật trạng thái và thực hiện hành động khác:

- Ghi nhận thời điểm thanh toán.
- Tạo bản ghi sổ cái.
- Gửi thông báo.
- Giữ hoặc giải phóng tồn kho.
- Ghi audit log.
- Phát sự kiện cho dịch vụ giao hàng.

Test case cần xác minh các tác động có ý nghĩa, không chỉ giá trị status. Ví dụ, trạng thái PAID đúng nhưng tạo hai bản ghi thu tiền vẫn là lỗi nghiêm trọng.

## 3. Biểu diễn bằng sơ đồ trạng thái

Sơ đồ trạng thái (State Diagram) thể hiện các trạng thái dưới dạng nút và chuyển tiếp dưới dạng mũi tên. Nhãn trên mũi tên thường gồm sự kiện, điều kiện và hành động.

### 3.1. Ví dụ sơ đồ vòng đời thanh toán đơn hàng

Giả sử quy tắc minh họa:

- Đơn ở CART có thể được gửi để bắt đầu thanh toán.
- Thanh toán thành công hợp lệ đưa đơn sang PAID.
- Thanh toán thất bại đưa đơn sang PAYMENT_FAILED.
- Từ PAYMENT_FAILED, người dùng có thể thử lại nếu còn lượt.
- Đơn chờ thanh toán có thể bị hủy nếu chính sách cho phép.
- Đơn chờ thanh toán hết thời hạn sẽ sang EXPIRED.
- Đơn đã thanh toán có thể sang REFUNDED khi yêu cầu hoàn tiền được chấp thuận.
- Thông báo thành công trùng sau khi đã thanh toán là thao tác idempotent: không tạo tác động trùng và trạng thái vẫn là PAID.

~~~mermaid
stateDiagram-v2
    [*] --> CART
    CART --> PENDING_PAYMENT: submit_order [valid]
    CART --> CANCELLED: cancel_order
    PENDING_PAYMENT --> PAID: payment_success [verified and amount matches]
    PENDING_PAYMENT --> PAYMENT_FAILED: payment_failure [verified]
    PENDING_PAYMENT --> CANCELLED: cancel_order [cancellation allowed]
    PENDING_PAYMENT --> EXPIRED: payment_timeout
    PAYMENT_FAILED --> PENDING_PAYMENT: retry_payment [attempts < max]
    PAYMENT_FAILED --> CANCELLED: cancel_order
    PAID --> REFUNDED: refund_approved
    PAID --> PAID: duplicate_success [idempotent no-op]
    CANCELLED --> [*]
    EXPIRED --> [*]
    REFUNDED --> [*]
~~~

Sơ đồ cho thấy các trạng thái và đường đi được phép. Các nhãn trong ngoặc vuông biểu diễn điều kiện bảo vệ; phần sau dấu hai chấm mô tả sự kiện hoặc hành động theo quy ước của sơ đồ.

Đây là mô hình minh họa. Trước khi dùng làm test oracle, cần xác nhận chính sách thực tế về hủy đơn, thử lại, hết hạn, hoàn tiền và xử lý thông báo trùng.

### 3.2. Cách đọc sơ đồ

Khi đọc sơ đồ, hãy lần theo:

1. Trạng thái khởi đầu.
2. Các sự kiện có thể xuất hiện.
3. Guard cần đạt.
4. Trạng thái đích.
5. Các hành động hoặc side effect được kích hoạt.
6. Những trạng thái kết thúc và đường đi không còn được phép.

Một mũi tên PENDING_PAYMENT sang PAID có nghĩa là có một chuyển tiếp được mô hình cho phép từ trạng thái chờ thanh toán sang đã thanh toán. Nó không có nghĩa mọi sự kiện nhận được trong PENDING_PAYMENT đều đưa đơn sang PAID.

### 3.3. Ưu điểm của sơ đồ

Sơ đồ hữu ích khi:

- Cần trao đổi nhanh về vòng đời với BA, developer, tester và người dùng nghiệp vụ.
- Có nhiều nhánh và trạng thái.
- Cần nhìn thấy đường đi, điểm kết thúc và trạng thái không có lối ra.
- Muốn phát hiện trạng thái không thể đạt tới hoặc chuyển tiếp bị thiếu.
- Cần giải thích một test sequence hoặc một lỗi liên quan đến thứ tự sự kiện.

### 3.4. Giới hạn của sơ đồ

Sơ đồ có thể trở nên rối khi:

- Có nhiều guard phức tạp.
- Một chuyển tiếp có nhiều hành động.
- Có nhiều biến dữ liệu như số lần thử, số tiền, thời hạn hoặc vai trò.
- Có nhiều sự kiện không hợp lệ cần mô tả.
- Có nhiều trạng thái kết hợp từ các máy trạng thái độc lập.

Trong trường hợp đó, dùng sơ đồ để thể hiện cấu trúc chính và dùng bảng để mô tả chi tiết điều kiện, hành động và kết quả.

## 4. Biểu diễn bằng bảng chuyển trạng thái

Bảng chuyển trạng thái (State Transition Table) liệt kê trạng thái hiện tại, sự kiện, điều kiện, hành động và trạng thái tiếp theo. Bảng giúp rà soát có hệ thống rằng mỗi trạng thái và sự kiện quan trọng đã có quy tắc xử lý.

Có hai dạng bảng thường dùng:

- **Bảng chuyển tiếp dạng bản ghi:** mỗi dòng là một chuyển tiếp cụ thể. Phù hợp khi có guard và hành động chi tiết.
- **Ma trận trạng thái–sự kiện:** hàng là trạng thái hiện tại, cột là sự kiện; ô thể hiện trạng thái đích hoặc hành vi. Phù hợp khi số trạng thái và sự kiện vừa phải, muốn phát hiện ô chưa được định nghĩa.

### 4.1. Bảng chuyển tiếp dạng bản ghi

Với mô hình đơn hàng ở trên:

| ID | Trạng thái hiện tại | Sự kiện | Điều kiện bảo vệ | Hành động | Trạng thái kế tiếp |
|---|---|---|---|---|---|
| TR-01 | CART | submit_order | Đơn hợp lệ và có thể thanh toán | Tạo giao dịch, đặt hạn thanh toán | PENDING_PAYMENT |
| TR-02 | CART | cancel_order | Đơn chưa được gửi thanh toán | Đánh dấu hủy | CANCELLED |
| TR-03 | PENDING_PAYMENT | payment_success | Chữ ký hợp lệ, mã giao dịch và số tiền khớp | Ghi nhận thanh toán đúng một lần | PAID |
| TR-04 | PENDING_PAYMENT | payment_failure | Kết quả thất bại được xác thực | Ghi nhận lần thất bại | PAYMENT_FAILED |
| TR-05 | PENDING_PAYMENT | cancel_order | Chính sách cho phép hủy trước khi thanh toán | Hủy giao dịch chờ và giải phóng giữ chỗ | CANCELLED |
| TR-06 | PENDING_PAYMENT | payment_timeout | Đã qua hạn thanh toán và chưa có kết quả hợp lệ | Đóng phiên chờ, giải phóng giữ chỗ theo chính sách | EXPIRED |
| TR-07 | PAYMENT_FAILED | retry_payment | Số lần thử nhỏ hơn giới hạn và đơn chưa hết hạn | Tạo lần thanh toán mới, tăng số lần thử | PENDING_PAYMENT |
| TR-08 | PAYMENT_FAILED | cancel_order | Đơn chưa bị đóng | Đánh dấu hủy | CANCELLED |
| TR-09 | PAID | refund_approved | Yêu cầu hoàn tiền được xác thực và chấp thuận | Tạo giao dịch hoàn tiền | REFUNDED |
| TR-10 | PAID | duplicate_success | Thông báo trùng có cùng mã sự kiện/giao dịch đã xử lý | Trả kết quả đã xử lý, không ghi nhận lần nữa | PAID |

Bảng này làm rõ các chi tiết mà sơ đồ khó thể hiện. Ví dụ TR-03 yêu cầu chữ ký hợp lệ, mã giao dịch và số tiền khớp. TR-10 là chuyển tiếp tự quay về trạng thái hiện tại, nhưng vẫn có kết quả nghiệp vụ cần kiểm tra: không phát sinh khoản thu hoặc sự kiện trùng.

### 4.2. Ma trận trạng thái–sự kiện

Có thể rút gọn thành ma trận để rà soát trạng thái và sự kiện:

| Trạng thái hiện tại | submit_order | payment_success | duplicate_success | payment_failure | retry_payment | cancel_order | payment_timeout | refund_approved |
|---|---|---|---|---|---|---|---|---|
| CART | PENDING_PAYMENT | Không cho phép | Không cho phép | Không cho phép | Không cho phép | CANCELLED | Không áp dụng | Không cho phép |
| PENDING_PAYMENT | Không cho phép | PAID nếu hợp lệ | Không cho phép theo luồng này | PAYMENT_FAILED nếu xác thực | Không cho phép | CANCELLED nếu được phép | EXPIRED nếu hết hạn | Không cho phép |
| PAYMENT_FAILED | Không cho phép | Không cho phép theo luồng thông thường | Không cho phép | Không cho phép | PENDING_PAYMENT nếu còn lượt | CANCELLED | Không áp dụng | Không cho phép |
| PAID | Không cho phép | Không cho phép theo luồng này | Giữ PAID nếu mã sự kiện đã xử lý | Không cho phép | Không cho phép | Không cho phép theo luồng này | Không áp dụng | REFUNDED nếu được duyệt |
| CANCELLED | Không cho phép | Không cho phép; xử lý ngoại lệ nếu tiền đã thực sự được thu | Không cho phép theo luồng này | Không cho phép | Không cho phép | Giữ nguyên hoặc trả kết quả đã hủy | Không áp dụng | Theo quy trình riêng nếu có |
| EXPIRED | Không cho phép | Không cho phép; xử lý ngoại lệ nếu thanh toán đến muộn | Không cho phép theo luồng này | Không cho phép | Không cho phép | Không cho phép | Giữ nguyên | Không cho phép |
| REFUNDED | Không cho phép | Không cho phép | Không cho phép theo luồng này | Không cho phép | Không cho phép | Không cho phép | Không áp dụng | Không cho phép hoặc idempotent theo mã hoàn tiền |

Trong ma trận, “Không cho phép” là hành vi cần được đặc tả, không phải một ô có thể bỏ qua. Hệ thống có thể từ chối với lỗi rõ ràng, bỏ qua sự kiện, giữ nguyên trạng thái hoặc đưa vào quy trình đối soát. Những cách xử lý này khác nhau và cần được yêu cầu xác định.

### 4.3. Vì sao bảng giúp phát hiện thiếu sót?

Ma trận cho thấy ngay:

- Một sự kiện có được xử lý ở trạng thái nào.
- Trạng thái nào không được nhận sự kiện đó.
- Có ô nào chưa có quy tắc.
- Có chuyển tiếp nào không xuất hiện trong sơ đồ.
- Có trạng thái nào không có cách rời khỏi dù không được coi là kết thúc.
- Có sự kiện nào vô tình được phép ở trạng thái kết thúc.

Nếu một ô để trống, chưa thể kết luận đó là chuyển tiếp không hợp lệ. Ô trống có thể là thiếu đặc tả. Cần phân biệt rõ Not allowed, Not applicable, No-op, Ignore và Pending clarification.

### 4.4. Chọn dạng bảng phù hợp

Dùng bảng chuyển tiếp dạng bản ghi khi cần chi tiết guard, action, dữ liệu sự kiện và expected result. Dùng ma trận trạng thái–sự kiện khi muốn rà soát độ đầy đủ của các kết hợp trạng thái và sự kiện.

Trong thực tế, có thể dùng cả hai: ma trận cho tổng quan, bảng bản ghi cho các chuyển tiếp hợp lệ và không hợp lệ có ý nghĩa.

## 5. Phân biệt chuyển tiếp hợp lệ và không hợp lệ

Một mô hình tốt mô tả cả những gì hệ thống được phép làm và những gì hệ thống phải ngăn chặn.

### 5.1. Chuyển tiếp hợp lệ

Chuyển tiếp hợp lệ là sự kiện được chấp nhận trong trạng thái hiện tại khi mọi guard cần thiết đều đạt.

Ví dụ:

- PENDING_PAYMENT + payment_success có chữ ký và số tiền hợp lệ → PAID.
- PAYMENT_FAILED + retry_payment khi còn lượt → PENDING_PAYMENT.
- PAID + refund_approved hợp lệ → REFUNDED.

### 5.2. Chuyển tiếp không hợp lệ

Chuyển tiếp không hợp lệ là sự kiện không được phép trong trạng thái hiện tại hoặc guard không đạt.

Ví dụ:

- CANCELLED + submit_order.
- PAID + retry_payment.
- PENDING_PAYMENT + payment_success với chữ ký sai.
- PAYMENT_FAILED + retry_payment khi đã đạt số lần thử tối đa.

Cần phân biệt hai nguyên nhân:

1. **Sai trạng thái:** sự kiện không được phép ở trạng thái hiện tại.
2. **Guard không đạt:** sự kiện đúng loại nhưng điều kiện kèm theo không hợp lệ.

Hai trường hợp có thể cần mã lỗi, log hoặc xử lý khác nhau.

### 5.3. Bảng ví dụ chuyển tiếp không hợp lệ

| ID | Trạng thái hiện tại | Sự kiện / dữ liệu | Nguyên nhân | Kết quả mong đợi |
|---|---|---|---|---|
| INV-01 | CANCELLED | submit_order | Đơn đã kết thúc | Từ chối; giữ CANCELLED |
| INV-02 | PAID | retry_payment | Đã thanh toán | Từ chối; không tạo giao dịch mới |
| INV-03 | PENDING_PAYMENT | payment_success với chữ ký sai | Guard xác thực không đạt | Từ chối; giữ trạng thái; không ghi nhận tiền |
| INV-04 | PENDING_PAYMENT | payment_success với số tiền sai | Guard đối chiếu không đạt | Không chuyển PAID; ghi nhận sai lệch theo quy tắc |
| INV-05 | PAYMENT_FAILED | retry_payment khi attempts = max | Guard số lần thử không đạt | Từ chối; giữ trạng thái |
| INV-06 | EXPIRED | retry_payment | Đã hết thời hạn | Từ chối; giữ EXPIRED |

Nếu hệ thống có quy trình xử lý tiền đến muộn sau khi đơn bị hủy hoặc hết hạn, hãy mô hình hóa rõ một trạng thái hoặc quy trình đối soát riêng. Không nên đơn giản bỏ qua sự kiện thanh toán thực tế đã thu tiền vì điều đó có thể gây sai lệch tài chính.

### 5.4. Trạng thái không đổi vẫn có thể là một chuyển tiếp

Một sự kiện có thể được chấp nhận nhưng không làm đổi trạng thái, ví dụ thông báo thành công trùng trên đơn đã PAID. Đây là chuyển tiếp tự quay về trạng thái (self-transition) hoặc xử lý idempotent.

Cần phân biệt:

- **Self-transition hợp lệ:** sự kiện được nhận và xử lý theo hợp đồng; trạng thái giữ nguyên nhưng có thể trả phản hồi hoặc ghi log.
- **Sự kiện bị bỏ qua:** không thực hiện thay đổi hoặc side effect.
- **Sự kiện bị từ chối:** trả lỗi hoặc ghi nhận vi phạm.
- **Sự kiện cần đối soát:** không thực hiện chuyển trạng thái thông thường, nhưng tạo tác vụ xử lý ngoại lệ.

Nếu chỉ so sánh trạng thái trước và sau, test có thể kết luận sai rằng hệ thống không xử lý sự kiện. Hãy kiểm tra cả phản hồi, số bản ghi, thông báo và side effect.

## 6. Từ sơ đồ và bảng đến test case

Sau khi mô hình được xác nhận, mỗi test case cần chỉ ra trạng thái ban đầu, sự kiện, điều kiện, hành động và trạng thái mong đợi.

### 6.1. Cấu trúc test case chuyển trạng thái

| Thành phần | Nội dung |
|---|---|
| Test Case ID | Mã định danh duy nhất |
| Requirement / Rule ID | Quy tắc nguồn của chuyển tiếp |
| Transition ID | Mã chuyển tiếp trong mô hình |
| Initial state | Trạng thái trước khi gửi sự kiện |
| Preconditions | Dữ liệu, quyền, thời hạn và trạng thái phụ thuộc |
| Event | Sự kiện hoặc hành động kích hoạt |
| Guard / Event data | Điều kiện và dữ liệu cần thiết |
| Expected next state | Trạng thái mong đợi |
| Expected action | Side effect phải xảy ra hoặc không được xảy ra |
| Expected response | Kết quả quan sát được qua API/UI/event |
| Oracle | Sơ đồ, bảng, quy tắc hoặc hợp đồng được phê duyệt |
| Evidence | Trạng thái trước/sau, log, event, bản ghi và phản hồi |

Không nên chỉ ghi “thực hiện thanh toán thành công”. Cần xác định trạng thái ban đầu là PENDING_PAYMENT, số tiền và chữ ký hợp lệ, sự kiện nhận được, trạng thái đích là PAID, và chỉ một giao dịch được ghi nhận.

### 6.2. Test case cho chuyển tiếp hợp lệ

| Test ID | Initial state | Event | Điều kiện | Expected state | Kiểm tra bổ sung |
|---|---|---|---|---|---|
| TC-ST-001 | CART | submit_order | Đơn hợp lệ | PENDING_PAYMENT | Tạo đúng một giao dịch chờ |
| TC-ST-002 | PENDING_PAYMENT | payment_success | Chữ ký và số tiền khớp | PAID | Ghi nhận thanh toán đúng một lần |
| TC-ST-003 | PENDING_PAYMENT | payment_failure | Kết quả thất bại hợp lệ | PAYMENT_FAILED | Lưu mã thất bại |
| TC-ST-004 | PAYMENT_FAILED | retry_payment | Còn lượt thử | PENDING_PAYMENT | Tăng số lần thử, tạo giao dịch mới |
| TC-ST-005 | PENDING_PAYMENT | payment_timeout | Đã quá hạn | EXPIRED | Giải phóng giữ chỗ theo chính sách |
| TC-ST-006 | PAID | refund_approved | Hoàn tiền được duyệt | REFUNDED | Tạo đúng một giao dịch hoàn |
| TC-ST-007 | PAID | duplicate_success | Mã sự kiện đã xử lý | PAID | Không ghi nhận thu tiền lần hai |
| TC-ST-008 | CART | cancel_order | Đơn chưa gửi thanh toán | CANCELLED | Không tạo giao dịch thanh toán |
| TC-ST-009 | PAYMENT_FAILED | cancel_order | Đơn chưa bị đóng | CANCELLED | Không cho retry sau khi hủy |
| TC-ST-010 | PENDING_PAYMENT | cancel_order | Chính sách cho phép hủy trước khi thanh toán | CANCELLED | Hủy giao dịch chờ và giải phóng giữ chỗ |

### 6.3. Test case cho chuyển tiếp không hợp lệ

| Test ID | Initial state | Event | Lý do không hợp lệ | Expected result |
|---|---|---|---|---|
| TC-ST-101 | CANCELLED | submit_order | Trạng thái kết thúc | Từ chối; giữ CANCELLED |
| TC-ST-102 | PAID | retry_payment | Đã thanh toán | Không tạo giao dịch mới |
| TC-ST-103 | PENDING_PAYMENT | payment_success sai chữ ký | Guard không đạt | Không chuyển PAID; không ghi nhận thanh toán |
| TC-ST-104 | PAYMENT_FAILED | retry_payment khi hết lượt | Vượt giới hạn | Từ chối; giữ trạng thái |
| TC-ST-105 | EXPIRED | retry_payment | Đã hết hạn | Giữ EXPIRED; không tạo giao dịch |

Test case chuyển tiếp không hợp lệ thường có giá trị cao vì chúng xác minh hệ thống ngăn hành động sai ở đúng trạng thái.

## 7. Các mức bao phủ trong kiểm thử chuyển trạng thái

Không phải lúc nào cũng cần kiểm tra mọi chuỗi sự kiện. Có thể chọn tiêu chí bao phủ theo độ phức tạp và rủi ro.

### 7.1. Bao phủ trạng thái (State Coverage)

Mục tiêu: đi qua mọi trạng thái cần kiểm tra ít nhất một lần.

Ví dụ cần đạt:

- CART
- PENDING_PAYMENT
- PAYMENT_FAILED
- PAID
- CANCELLED
- EXPIRED
- REFUNDED

State coverage giúp phát hiện trạng thái không thể đạt tới hoặc chưa có test. Tuy nhiên, chỉ đi qua từng trạng thái không chứng minh mọi chuyển tiếp đều đúng.

### 7.2. Bao phủ chuyển tiếp (Transition Coverage)

Mục tiêu: thực thi mọi chuyển tiếp hợp lệ trong mô hình ít nhất một lần.

Ví dụ cần bao phủ:

- CART → PENDING_PAYMENT
- CART → CANCELLED
- PENDING_PAYMENT → PAID
- PENDING_PAYMENT → PAYMENT_FAILED
- PENDING_PAYMENT → CANCELLED
- PENDING_PAYMENT → EXPIRED
- PAYMENT_FAILED → PENDING_PAYMENT
- PAYMENT_FAILED → CANCELLED
- PAID → REFUNDED
- PAID → PAID cho thông báo trùng

Transition coverage mạnh hơn state coverage vì một trạng thái có thể được đạt tới qua nhiều đường khác nhau và mỗi chuyển tiếp có thể có guard, action riêng.

### 7.3. Bao phủ cặp chuyển tiếp (Transition Pair Coverage)

Mục tiêu: kiểm tra các cặp gồm hai chuyển tiếp liên tiếp có thể xảy ra.

Ví dụ:

- CART → PENDING_PAYMENT → PAID
- CART → PENDING_PAYMENT → PAYMENT_FAILED
- CART → PENDING_PAYMENT → PAYMENT_FAILED → PENDING_PAYMENT
- CART → PENDING_PAYMENT → CANCELLED
- CART → PENDING_PAYMENT → EXPIRED
- CART → PENDING_PAYMENT → PAID → REFUNDED

Cặp chuyển tiếp có thể phát hiện lỗi chỉ xuất hiện sau một chuỗi, ví dụ retry sau thất bại không tăng số lần thử đúng hoặc hoàn tiền không hoạt động sau thanh toán thành công.

### 7.4. Bao phủ đường đi (Path Coverage)

Mục tiêu: kiểm tra các chuỗi trạng thái dài hơn. Với hệ thống có vòng lặp như thử thanh toán lại, số đường đi có thể tăng không giới hạn. Không nhất thiết phải bao phủ mọi đường đi.

Có thể giới hạn theo:

- Độ dài chuỗi tối đa.
- Số lần retry.
- Các đường đi quan trọng về nghiệp vụ.
- Đường đi có rủi ro cao hoặc lịch sử lỗi.
- Đường đi dẫn tới trạng thái kết thúc.

Ghi rõ giới hạn đã chọn. Không tuyên bố full path coverage nếu mô hình có vòng lặp và chưa kiểm tra mọi đường.

### 7.5. Bao phủ chuyển tiếp không hợp lệ

Ngoài chuyển tiếp hợp lệ, cần xác minh các sự kiện không được phép ở những trạng thái quan trọng. Không nhất thiết thử mọi sự kiện trên mọi trạng thái nếu số tổ hợp quá lớn; hãy chọn theo rủi ro.

Ưu tiên kiểm tra:

- Sự kiện thanh toán trên trạng thái đã hủy hoặc hết hạn.
- Sự kiện retry trên trạng thái đã thanh toán.
- Hủy đơn sau khi đã thanh toán.
- Sự kiện lặp sau khi trạng thái đã thay đổi.
- Sự kiện đến sai thứ tự.
- Guard không đạt như sai chữ ký, sai số tiền hoặc hết lượt thử.

### 7.6. Bảng so sánh mức bao phủ

| Tiêu chí | Đơn vị được kiểm tra | Phát hiện tốt | Giới hạn |
|---|---|---|---|
| State coverage | Từng trạng thái | Trạng thái không đạt tới | Không chứng minh mọi chuyển tiếp |
| Transition coverage | Từng chuyển tiếp | Chuyển tiếp bị thiếu hoặc xử lý sai | Có thể bỏ sót lỗi phụ thuộc chuỗi |
| Transition pair coverage | Cặp chuyển tiếp liên tiếp | Lỗi do thứ tự hai bước | Chưa bao phủ mọi chuỗi dài |
| Path coverage | Đường đi | Lỗi phụ thuộc chuỗi dài | Bùng nổ hoặc vô hạn khi có vòng lặp |
| Invalid transition coverage | Sự kiện bị cấm / guard sai | Hệ thống chấp nhận hành động sai | Cần chọn tập theo rủi ro |

### 7.7. Tính tỷ lệ bao phủ

Nếu cần báo cáo phần trăm, xác định rõ tập chuyển tiếp nằm trong mẫu số:

\[
StateCoverage = \frac{\text{Số trạng thái đã đi qua}}{\text{Số trạng thái cần kiểm tra}} \times 100\%
\]

\[
TransitionCoverage = \frac{\text{Số chuyển tiếp hợp lệ đã thực thi}}{\text{Tổng chuyển tiếp hợp lệ trong phạm vi}} \times 100\%
\]

Có thể báo cáo riêng tỷ lệ chuyển tiếp không hợp lệ đã kiểm tra. Không đưa các ô Not applicable hoặc chưa đặc tả vào mẫu số như thể chúng là chuyển tiếp hợp lệ. Khi mô hình thay đổi, cần cập nhật mẫu số và phiên bản mô hình để so sánh báo cáo chính xác.

## 8. Xây dựng bộ test từ mô hình

Có thể làm theo quy trình sau:

1. Xác định đối tượng và phạm vi vòng đời.
2. Liệt kê trạng thái, định nghĩa và trạng thái kết thúc.
3. Liệt kê sự kiện cùng nguồn phát sinh.
4. Xác định guard và dữ liệu sự kiện.
5. Ghi hành động và side effect của mỗi chuyển tiếp.
6. Vẽ sơ đồ để thể hiện đường đi chính.
7. Tạo bảng chuyển tiếp để mô tả chi tiết.
8. Rà soát mọi ô trạng thái–sự kiện: hợp lệ, không hợp lệ, không áp dụng hay chưa rõ.
9. Xác định mức bao phủ cần đạt.
10. Chọn chuỗi sự kiện bao phủ các trạng thái, chuyển tiếp và cặp chuyển tiếp quan trọng.
11. Bổ sung test chuyển tiếp không hợp lệ và guard không đạt.
12. Xác định trạng thái đầu vào, dữ liệu, oracle và expected result.
13. Gắn test case với requirement ID, transition ID và rủi ro.
14. Thực thi, thu thập bằng chứng và cập nhật mô hình khi phát hiện quy tắc chưa được mô tả.

### 8.1. Ma trận truy vết chuyển tiếp–test

| Transition ID | Quy tắc | Test case | Coverage |
|---|---|---|---|
| TR-01 | Gửi đơn hợp lệ để bắt đầu thanh toán | TC-ST-001 | Covered |
| TR-02 | Hủy đơn chưa gửi thanh toán | TC-ST-008 | Covered |
| TR-03 | Thanh toán thành công hợp lệ | TC-ST-002 | Covered |
| TR-04 | Thanh toán thất bại | TC-ST-003 | Covered |
| TR-05 | Hủy đơn khi đang chờ | TC-ST-010 | Covered |
| TR-06 | Hết hạn thanh toán | TC-ST-005 | Covered |
| TR-07 | Thử lại khi còn lượt | TC-ST-004 | Covered |
| TR-08 | Hủy sau lần thanh toán thất bại | TC-ST-009 | Covered |
| TR-09 | Hoàn tiền được duyệt | TC-ST-006 | Covered |
| TR-10 | Thông báo thành công trùng | TC-ST-007 | Covered |

Ma trận minh họa cách liên kết transition với test case. TC-ST-010 chỉ hợp lệ khi chính sách cho phép hủy đơn đang chờ thanh toán đã được xác nhận. Nếu chính sách chưa rõ, ghi nhận là điểm cần làm rõ thay vì tự gán kết quả.

### 8.2. Chọn chuỗi test để bao phủ nhiều chuyển tiếp

Một chuỗi có thể bao phủ nhiều chuyển tiếp:

~~~text
Tạo đơn
  -> CART
Gửi đơn
  -> PENDING_PAYMENT
Thanh toán thất bại
  -> PAYMENT_FAILED
Thử lại
  -> PENDING_PAYMENT
Thanh toán thành công
  -> PAID
Duyệt hoàn tiền
  -> REFUNDED
~~~

Chuỗi trên bao phủ nhiều trạng thái và chuyển tiếp, nhưng nếu một bước thất bại thì các bước sau có thể không chạy được. Trong automation, cần cân nhắc tách test theo mục tiêu hoặc chuẩn bị trạng thái ban đầu độc lập để chẩn đoán lỗi tốt hơn.

Một test sequence dài có thể tiết kiệm thời gian chuẩn bị nhưng tạo phụ thuộc. Chọn độ dài chuỗi theo mục tiêu coverage và khả năng cô lập lỗi.

## 9. Kiểm thử guard và dữ liệu sự kiện

Một chuyển tiếp có thể có nhiều guard. Chỉ kiểm tra một trường hợp guard đạt chưa đủ để xác minh quy tắc.

Ví dụ chuyển PENDING_PAYMENT sang PAID yêu cầu:

- Chữ ký hợp lệ.
- Mã giao dịch khớp.
- Số tiền khớp.
- Tiền tệ khớp.
- Giao dịch chưa được ghi nhận.
- Đơn còn ở trạng thái chấp nhận thanh toán.

Có thể thiết kế:

| Test ID | Chữ ký | Mã giao dịch | Số tiền | Tiền tệ | Đã xử lý? | Kết quả |
|---|---|---|---:|---|---|---|
| TC-GUARD-01 | Hợp lệ | Khớp | Khớp | Khớp | Chưa | Chuyển PAID |
| TC-GUARD-02 | Sai | Khớp | Khớp | Khớp | Chưa | Từ chối |
| TC-GUARD-03 | Hợp lệ | Không khớp | Khớp | Khớp | Chưa | Từ chối / đối soát |
| TC-GUARD-04 | Hợp lệ | Khớp | Sai | Khớp | Chưa | Không chuyển PAID |
| TC-GUARD-05 | Hợp lệ | Khớp | Khớp | Sai | Chưa | Từ chối |
| TC-GUARD-06 | Hợp lệ | Khớp | Khớp | Khớp | Đã | Idempotent, không ghi nhận trùng |

Khi nhiều guard cùng lúc không đạt, cần xác định hệ thống trả một lỗi ưu tiên hay danh sách lỗi. Không suy đoán thứ tự kiểm tra nếu hợp đồng chưa quy định.

Nếu muốn kiểm tra từng guard độc lập, giữ các điều kiện còn lại hợp lệ và chỉ thay đổi một điều kiện. Đây là cách giúp xác định chính xác nguyên nhân khi test thất bại.

## 10. Trạng thái có điều kiện và biến dữ liệu mở rộng

Mô hình cơ bản có thể cần thêm biến dữ liệu để quyết định chuyển tiếp. Ví dụ số lần thử thanh toán, thời hạn, số tiền, vai trò người dùng hoặc loại phương thức thanh toán.

Một **extended state machine** bổ sung biến dữ liệu và guard vào mô hình trạng thái. Không nhất thiết tạo một trạng thái riêng cho mỗi giá trị biến.

Ví dụ thay vì tạo PAYMENT_FAILED_1, PAYMENT_FAILED_2, PAYMENT_FAILED_3, có thể giữ trạng thái PAYMENT_FAILED và biến attempts:

- retry_payment được phép nếu attempts < maxAttempts.
- Khi retry, tăng attempts.
- Khi đạt giới hạn, không cho retry hoặc chuyển sang trạng thái RETRY_EXHAUSTED nếu nghiệp vụ yêu cầu.

Bảng:

| Trạng thái | Sự kiện | Guard | Hành động | Trạng thái kế tiếp |
|---|---|---|---|---|
| PAYMENT_FAILED | retry_payment | attempts < maxAttempts | attempts = attempts + 1; tạo giao dịch mới | PENDING_PAYMENT |
| PAYMENT_FAILED | retry_payment | attempts >= maxAttempts | Không tạo giao dịch; ghi lý do từ chối | PAYMENT_FAILED hoặc RETRY_EXHAUSTED theo hợp đồng |

Test cần bao phủ:

- attempts = maxAttempts - 1: retry được phép.
- attempts = maxAttempts: retry bị chặn.
- attempts > maxAttempts: dữ liệu trạng thái bất thường được xử lý theo quy tắc.
- Giá trị attempts âm hoặc null nếu dữ liệu có thể bị lỗi.
- Thay đổi cấu hình maxAttempts trong khi đơn đang chờ, nếu hệ thống hỗ trợ cấu hình động.

Không tạo trạng thái mới chỉ để biểu diễn mọi giá trị số. Dùng biến mở rộng khi các giá trị chỉ ảnh hưởng guard hoặc hành động mà không làm thay đổi ý nghĩa trạng thái.

## 11. Sự kiện lặp, sai thứ tự và xử lý bất đồng bộ

Trong hệ thống phân tán, sự kiện có thể bị gửi lại, đến trễ hoặc đến không theo thứ tự dự kiến. Đây là nhóm rủi ro quan trọng của mô hình chuyển trạng thái.

### 11.1. Sự kiện lặp (Duplicate Event)

Ví dụ cổng thanh toán gửi cùng webhook thành công nhiều lần. Hệ thống cần bảo đảm cùng một sự kiện không tạo tác động nghiệp vụ lặp.

Kiểm tra:

- Trạng thái vẫn là PAID.
- Chỉ có một giao dịch thu tiền được ghi nhận.
- Chỉ có một lần cập nhật sổ cái.
- Không phát thông báo xác nhận trùng nếu hợp đồng không cho phép.
- Phản hồi cho webhook lặp phù hợp hợp đồng tích hợp.
- Khóa idempotency hoặc mã sự kiện được lưu và đối chiếu đúng.

### 11.2. Sự kiện đến sai thứ tự

Ví dụ:

1. Nhận payment_success.
2. Nhận payment_failure cũ đến muộn.

Nếu đơn đã PAID, thông báo thất bại cũ không được đưa đơn trở lại PAYMENT_FAILED. Hệ thống cần đối chiếu mã giao dịch, phiên bản sự kiện hoặc thời điểm theo hợp đồng.

Test cần xác minh:

- Trạng thái cuối không bị lùi về trạng thái cũ.
- Sự kiện cũ được bỏ qua hoặc ghi nhận theo quy tắc.
- Không phát sinh side effect mâu thuẫn.
- Log có đủ thông tin để điều tra nếu cần.

### 11.3. Timeout và sự kiện đồng thời

Có thể xảy ra trường hợp payment_success và payment_timeout đến gần như cùng lúc. Kết quả cần được xác định bằng quy tắc ưu tiên, thời điểm chốt hoặc cơ chế đồng bộ.

Không nên giả định sự kiện nào đến trước chỉ dựa trên thời gian gửi. Cần xác định nguồn thời gian có thẩm quyền, thứ tự xử lý và tính nguyên tử của chuyển trạng thái.

Các test có thể gồm:

- Thành công được xử lý trước timeout.
- Timeout được xử lý trước thông báo thành công.
- Hai sự kiện đến đồng thời hoặc cạnh tranh cập nhật.
- Retry sau timeout.
- Callback đến sau khi đơn đã hết hạn.

Expected result cần lấy từ chính sách đã phê duyệt. Nếu nghiệp vụ chưa quyết định cách xử lý thanh toán đến muộn, ghi nhận là điểm cần làm rõ thay vì tự tạo oracle.

### 11.4. Tính nguyên tử của chuyển tiếp

Một chuyển tiếp có thể cần cập nhật nhiều dữ liệu: trạng thái đơn, giao dịch, sổ cái và tồn kho. Nếu một phần thành công nhưng phần khác thất bại, hệ thống có thể rơi vào trạng thái không nhất quán.

Cần xác định:

- Các cập nhật có nằm trong một transaction không?
- Nếu một bước thất bại, có rollback không?
- Có dùng outbox, retry hoặc cơ chế bù trừ không?
- Sự kiện có thể được phát lại an toàn không?
- Trạng thái trung gian có được công khai không?

Test chuyển trạng thái nên kiểm tra bất biến và side effect sau lỗi, không chỉ kiểm tra trạng thái đích khi mọi thứ thành công.

## 12. Bất biến của trạng thái

Bất biến (Invariant) là điều kiện phải luôn đúng trong mọi trạng thái hoặc tại các điểm nhất định của vòng đời.

Ví dụ:

- Đơn PAID phải có giao dịch thanh toán hợp lệ.
- Một mã giao dịch chỉ được ghi nhận thu tiền một lần.
- Đơn CANCELLED không được tiếp tục xử lý giao hàng trong luồng thông thường.
- Đơn REFUNDED phải có giao dịch hoàn tiền tương ứng.
- Số lần thử thanh toán không được âm.
- Đơn EXPIRED không được tạo phiên thanh toán mới nếu chính sách không cho phép.

Bất biến giúp kiểm thử vượt ra ngoài từng mũi tên. Một chuyển tiếp có thể đưa đơn đến đúng trạng thái nhưng làm sai dữ liệu liên quan.

### 12.1. Bảng bất biến và kiểm tra

| Invariant ID | Bất biến | Thời điểm kiểm tra | Test gợi ý |
|---|---|---|---|
| INV-PAY-01 | PAID phải có giao dịch thanh toán hợp lệ | Sau khi xác nhận thanh toán | TC-ST-002 |
| INV-PAY-02 | Một transaction ID không ghi nhận hai lần | Sau callback lặp | TC-ST-007 |
| INV-ORD-01 | CANCELLED không được phát sinh giao hàng mới | Sau hủy và sau sự kiện đến muộn | Test hủy / late event |
| INV-PAY-03 | Số lần retry không vượt giới hạn | Sau mỗi retry | Test guard attempts |
| INV-REF-01 | REFUNDED phải có bản ghi hoàn tiền | Sau hoàn tiền | TC-ST-006 |

## 13. Phân biệt mô hình trạng thái với quy trình tuyến tính

Một quy trình tuyến tính mô tả các bước theo thứ tự cố định. Mô hình trạng thái mô tả những tình trạng có thể tồn tại và các sự kiện có thể làm thay đổi chúng, bao gồm nhánh, vòng lặp và đường đi bị cấm.

Ví dụ, một quy trình “tạo đơn → thanh toán → giao hàng” chưa cho biết:

- Thanh toán thất bại có thể thử lại bao nhiêu lần?
- Đơn có thể bị hủy khi đang chờ thanh toán không?
- Timeout xảy ra khi nào?
- Callback trùng được xử lý ra sao?
- Hoàn tiền có thể diễn ra sau thanh toán không?
- Sự kiện đến sai thứ tự được xử lý thế nào?

Sơ đồ trạng thái hoặc bảng chuyển tiếp làm rõ những câu hỏi này. Nếu hệ thống chỉ có một chuỗi bước không có nhánh hoặc trạng thái kéo dài, sơ đồ hoạt động hoặc sequence diagram có thể phù hợp hơn. Chọn cách biểu diễn theo câu hỏi cần trả lời.

## 14. Chọn sơ đồ hay bảng chuyển trạng thái?

| Tiêu chí | Sơ đồ trạng thái | Bảng chuyển trạng thái |
|---|---|---|
| Mục đích chính | Nhìn tổng thể vòng đời và đường đi | Mô tả chi tiết điều kiện và hành động |
| Dễ thấy nhánh và vòng lặp | Rất tốt | Tốt nếu bảng được sắp xếp rõ |
| Nhiều guard | Có thể làm sơ đồ rối | Thể hiện chi tiết tốt |
| Rà soát sự kiện không hợp lệ | Khó nếu số kết hợp lớn | Ma trận trạng thái–sự kiện thuận tiện |
| Trao đổi với nghiệp vụ | Trực quan | Có cấu trúc, dễ kiểm tra từng dòng |
| Sinh test case | Hỗ trợ chọn chuỗi đường đi | Hỗ trợ tạo test cho từng chuyển tiếp và guard |
| Phát hiện ô chưa đặc tả | Khó hơn | Dễ nhìn ô trống trong ma trận |

Thực hành tốt là dùng sơ đồ để mô tả cấu trúc và dùng bảng để kiểm tra tính đầy đủ. Khi mô hình nhỏ, một trong hai có thể đủ; với luồng nhiều nhánh hoặc rủi ro cao, dùng cả hai giúp giảm hiểu sai.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Nhầm trạng thái với sự kiện | Mô hình khó hiểu, test không xác định được trạng thái ban đầu | Dùng danh từ hoặc tính từ cho trạng thái, động từ cho sự kiện |
| Gộp nhiều đối tượng vào một máy trạng thái | Số trạng thái tăng nhanh và khó duy trì | Mô hình hóa riêng đơn hàng, thanh toán, giao hàng khi cần |
| Không định nghĩa trạng thái kết thúc | Hệ thống có thể nhận sự kiện không hợp lệ sau khi hoàn tất | Xác định trạng thái terminal theo phạm vi |
| Không ghi guard | Test không biết điều kiện nào cho phép chuyển tiếp | Ghi rõ guard và dữ liệu cần thiết |
| Bỏ qua chuyển tiếp không hợp lệ | Hệ thống có thể chấp nhận hành động sai | Tạo test từ các sự kiện bị cấm ở trạng thái quan trọng |
| Ô trống trong bảng không có ý nghĩa | Không biết là cấm, không áp dụng hay chưa đặc tả | Dùng nhãn rõ như Not allowed, N/A, No-op, TBD |
| Chỉ kiểm tra trạng thái đích | Bỏ sót side effect trùng hoặc dữ liệu không nhất quán | Kiểm tra giao dịch, event, audit và bất biến |
| Không kiểm tra chuỗi sự kiện | Lỗi chỉ xuất hiện sau retry, timeout hoặc callback lặp | Bổ sung transition pair và path test theo rủi ro |
| Mô hình hóa mọi giá trị biến thành trạng thái | Máy trạng thái phình to | Dùng biến mở rộng và guard |
| Không xác định hành vi sự kiện lặp | Có thể thu tiền hoặc phát thông báo nhiều lần | Kiểm tra idempotency và self-transition |
| Giả định thứ tự sự kiện luôn đúng | Callback cũ có thể làm lùi trạng thái | Kiểm tra sự kiện trễ, sai thứ tự và cạnh tranh |
| Vẽ sơ đồ và bảng không đồng nhất | Test oracle mâu thuẫn | Dùng transition ID và review chéo hai biểu diễn |
| Gọi state coverage là transition coverage | Báo cáo bao phủ cao hơn thực tế | Báo cáo đúng tiêu chí và mẫu số được dùng |

## 16. Quy trình thực hành từ yêu cầu đến mô hình kiểm thử

Có thể áp dụng trình tự sau:

1. **Chọn đối tượng:** xác định một thực thể hoặc một chiều trạng thái cụ thể.
2. **Xác định phạm vi:** bắt đầu từ sự kiện nào và kết thúc ở đâu.
3. **Đọc quy tắc nguồn:** xác định yêu cầu, acceptance criteria và chính sách.
4. **Liệt kê trạng thái:** đặt tên, định nghĩa và phân loại trạng thái khởi đầu/kết thúc.
5. **Liệt kê sự kiện:** ghi nguồn phát sinh và dữ liệu kèm theo.
6. **Xác định chuyển tiếp:** trạng thái hiện tại, sự kiện, guard, action và trạng thái đích.
7. **Mô tả sự kiện không hợp lệ:** từ chối, bỏ qua, no-op hay chuyển sang quy trình ngoại lệ.
8. **Vẽ sơ đồ:** kiểm tra đường đi chính, nhánh, vòng lặp và trạng thái không thể đạt tới.
9. **Tạo bảng:** ghi chi tiết mọi chuyển tiếp và ma trận trạng thái–sự kiện.
10. **Đối chiếu mô hình:** bảo đảm sơ đồ và bảng có cùng transition ID, guard và kết quả.
11. **Chọn tiêu chí coverage:** state, transition, transition pair, path và invalid transition.
12. **Thiết kế test case:** thiết lập trạng thái ban đầu, phát sự kiện, kiểm tra trạng thái và side effect.
13. **Kiểm tra bất biến:** xác minh các điều kiện luôn phải đúng sau mỗi chuyển tiếp.
14. **Đánh giá rủi ro:** ưu tiên luồng tài chính, bảo mật, dữ liệu và sự kiện bất đồng bộ.
15. **Truy vết và duy trì:** liên kết test với requirement, transition, defect và phiên bản mô hình.

### 16.1. Mẫu bảng chuyển trạng thái

| Transition ID | Current state | Event | Guard | Action | Next state | Requirement ID |
|---|---|---|---|---|---|---|
| TR-001 | STATE_A | EVENT_X | Điều kiện đạt | Hành động cần thực hiện | STATE_B | REQ-001 |
| TR-002 | STATE_B | EVENT_Y | Điều kiện không đạt | Từ chối / giữ nguyên | STATE_B | REQ-002 |

### 16.2. Mẫu ma trận trạng thái–sự kiện

| Current state | EVENT_A | EVENT_B | EVENT_C |
|---|---|---|---|
| STATE_A | STATE_B | Not allowed | TBD |
| STATE_B | No-op | STATE_C | STATE_A |
| STATE_C | Not allowed | Not allowed | Final / N/A |

TBD phải được làm rõ trước khi coi mô hình hoàn chỉnh. Not allowed là một quy tắc có chủ đích. N/A chỉ dùng khi sự kiện không có ý nghĩa với đối tượng hoặc trạng thái đó.

### 16.3. Mẫu test case chuyển trạng thái

| Trường | Nội dung |
|---|---|
| Test Case ID | TC-STATE-001 |
| Title | Chuyển từ trạng thái A sang B khi nhận sự kiện X |
| Requirement ID | REQ-001 |
| Transition ID | TR-001 |
| Initial state | STATE_A |
| Preconditions | Dữ liệu và quyền cần thiết đã sẵn sàng |
| Event | EVENT_X |
| Guard data | Các giá trị dùng để xác minh điều kiện |
| Expected state | STATE_B |
| Expected action | Hành động nghiệp vụ được thực hiện đúng một lần |
| Negative assertion | Không phát sinh side effect bị cấm |
| Oracle | Mô hình trạng thái đã phê duyệt |
| Evidence | Trạng thái trước/sau, phản hồi, event và bản ghi liên quan |

## 17. Checklist trước khi bàn giao

- [ ] Đối tượng và phạm vi vòng đời được xác định rõ.
- [ ] Trạng thái có tên và định nghĩa không mơ hồ.
- [ ] Trạng thái khởi đầu và trạng thái kết thúc được xác định.
- [ ] Sự kiện có nguồn phát sinh và dữ liệu cần thiết.
- [ ] Mỗi chuyển tiếp có trạng thái nguồn, sự kiện, guard và trạng thái đích.
- [ ] Hành động và side effect được mô tả.
- [ ] Chuyển tiếp tự quay về trạng thái hiện tại được ghi rõ nếu có.
- [ ] Chuyển tiếp không hợp lệ được phân biệt với guard không đạt.
- [ ] Ô trong ma trận được phân loại: hợp lệ, không cho phép, không áp dụng hoặc chờ làm rõ.
- [ ] Sơ đồ và bảng chuyển tiếp nhất quán.
- [ ] Không gộp các máy trạng thái độc lập thành một danh sách trạng thái khổng lồ.
- [ ] Biến dữ liệu mở rộng và điều kiện retry được mô tả.
- [ ] Sự kiện lặp, đến muộn, sai thứ tự và timeout được xem xét.
- [ ] Bất biến trạng thái và tác động phụ được kiểm tra.
- [ ] Tiêu chí bao phủ được ghi rõ và không nhầm state với transition coverage.
- [ ] Test case có trạng thái ban đầu, sự kiện, guard và expected state cụ thể.
- [ ] Test case liên kết với requirement ID, transition ID và rủi ro.
- [ ] Những quy tắc chưa rõ được ghi nhận để xác nhận với chủ sở hữu nghiệp vụ.

## Kết luận

Sơ đồ trạng thái cho thấy vòng đời, nhánh và đường đi của một đối tượng; bảng chuyển trạng thái mô tả chi tiết trạng thái hiện tại, sự kiện, guard, hành động và trạng thái kế tiếp. Dùng hai cách biểu diễn cùng nhau giúp nhóm nhìn được cấu trúc tổng thể và rà soát từng quy tắc một cách có hệ thống.

Từ mô hình đã được xác nhận, người kiểm thử có thể thiết kế test cho từng trạng thái, chuyển tiếp, chuỗi sự kiện và chuyển tiếp không hợp lệ. Kiểm tra cả trạng thái lẫn side effect, sự kiện lặp và bất biến giúp phát hiện lỗi vòng đời mà test từng thao tác riêng lẻ khó nhận ra. Mỗi test case cần truy vết được về yêu cầu hoặc quy tắc đã tạo ra chuyển tiếp đó.

