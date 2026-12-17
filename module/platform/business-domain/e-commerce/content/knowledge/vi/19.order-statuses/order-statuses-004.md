# Quy định sự kiện và điều kiện cho từng chuyển trạng thái

> **Trọng tâm bài học:** Đặc tả sự kiện, điều kiện bảo vệ và tác động của từng chuyển trạng thái trên đúng dòng, phần số lượng hoặc giao dịch của đơn. **Nguyên tắc cốt lõi:** Chỉ công nhận một quyết định có căn cứ tại thời điểm chốt; yêu cầu, quyết định và kết quả thực hiện không được thay thế nhau, nhất là khi hủy, bàn giao hoặc hoàn tiền cạnh tranh.

## Mục tiêu học tập

- Phân biệt yêu cầu, quyết định, sự kiện đã xác minh và trạng thái tổng hợp trong hồ sơ đơn.
- Lập bản ghi chuyển trạng thái có nguồn kích hoạt, quyền hạn, điều kiện, phạm vi và bằng chứng kiểm chứng được.
- Tính lượng còn hủy được, quyền trả và hạn mức hoàn khi nhiều công việc cùng sử dụng một quyền.
- Thiết kế kết quả cho hai thứ tự cạnh tranh hủy–bàn giao, yêu cầu lặp và khoản thu đến muộn.
- Viết tiêu chí nghiệm thu đối chiếu cả trạng thái, số lượng và tiền, thay vì chỉ kiểm tra nhãn cuối.

## 1. Một mũi tên trạng thái là một cam kết nghiệp vụ

Trong thương mại điện tử, mũi tên `Chờ xác nhận → Đã xác nhận` không chỉ đổi một nhãn hiển thị. Nó có thể làm phát sinh cam kết bán hàng, quyền giữ tồn kho, thông báo cho khách và nghĩa vụ xử lý tiếp. Tương tự, thao tác “Hủy” không đương nhiên có nghĩa là đã trả hàng vào kho hoặc đã hoàn tiền thành công.

Một đặc tả chuyển trạng thái dùng được phải trả lời đồng thời:

- Điều gì vừa xảy ra, do ai xác nhận, trên đối tượng nào?
- Đối tượng đang ở trạng thái và phiên bản nào?
- Điều kiện nào phải đúng tại thời điểm ra quyết định?
- Chuyển trạng thái làm thay đổi số lượng, tiền hoặc quyền lợi nào?
- Nếu yêu cầu bị lặp, sự kiện đến muộn hoặc hai thao tác tranh chấp thì kết quả nào được giữ?
- Bằng chứng nào cho phép vận hành giải thích quyết định sau này?

Bài học tập trung vào quy tắc nghiệp vụ và tiêu chí nghiệm thu của các chuyển trạng thái đơn hàng. Kiến thức phân tích nghiệp vụ chung không được nhắc lại; các biểu mẫu dưới đây được dùng trực tiếp để phân tích đặt hàng, giữ tồn, thanh toán, giao nhận, hủy và hậu mãi.

### 1.1. Không bắt đầu từ danh sách tên trạng thái

Giả sử đơn còn một sản phẩm chưa giao. Khách gửi yêu cầu hủy đúng lúc kho xác nhận bàn giao sản phẩm đó cho đơn vị vận chuyển. Nếu tài liệu chỉ có hai mũi tên `Đang xử lý → Đã hủy` và `Đang xử lý → Đã giao vận chuyển`, cả hai nhóm đều có lý do để cho rằng mình đúng.

Điều còn thiếu không phải một nhãn thứ ba. Đó là ranh giới quyết định: yêu cầu nào được xác nhận trước, phạm vi số lượng nào đã bị khóa để thực hiện quyết định, và bên đến sau phải chuyển sang quy trình nào. Nhãn trạng thái là kết quả của quyết định, không thay thế được quyết định.

## 2. Phân biệt yêu cầu, quyết định, sự kiện và trạng thái

| Thành phần | Ý nghĩa trong nghiệp vụ | Ví dụ | Không được hiểu thành |
| :--- | :--- | :--- | :--- |
| Yêu cầu | Một chủ thể đề nghị hệ thống làm việc gì đó | Khách yêu cầu hủy một đơn vị hàng | Hủy đã được chấp thuận |
| Quyết định | Kết quả áp dụng quy tắc vào dữ kiện hiện tại | Chấp thuận hủy một đơn vị chưa bàn giao | Kho đã xác nhận nhận lại hàng |
| Sự kiện nghiệp vụ | Một sự thật đã xảy ra và được nguồn có thẩm quyền xác nhận | Một đơn vị được chấp thuận hủy; khoản thu thành công | Một dự định chưa có kết quả |
| Trạng thái | Tóm tắt hiện tại của đối tượng theo một trục nghiệp vụ | Đã hủy một phần; đã thu đủ; giao một phần | Toàn bộ lịch sử và bằng chứng |
| Tác động tiếp theo | Công việc cần thực hiện do quyết định hoặc sự kiện | Phát hành yêu cầu hoàn tiền | Khoản hoàn đã thành công |

Nên đặt tên sự kiện dưới dạng sự việc đã xảy ra: `ThanhToanDaThuThanhCong`, `SoLuongDaDuocChapThuanHuy`, `KienHangDaBanGiao`. Tên `HuyDon` có thể được hiểu là nút bấm, lệnh, yêu cầu hoặc kết quả, vì vậy không đủ rõ nếu dùng làm bằng chứng chuyển trạng thái.

Một yêu cầu bị từ chối cũng cần kết quả nghiệp vụ rõ ràng. Ví dụ, khách được thông báo “Không thể hủy vì sản phẩm đã được bàn giao; có thể yêu cầu trả hàng theo chính sách”. Không tạo sự kiện `DaHuy` chỉ để ghi nhận rằng khách từng bấm nút hủy.

### 2.1. Phân biệt sự kiện nội bộ với thông báo tích hợp

Thông báo từ cổng thanh toán cho biết một giao dịch đã thành công ở phía đối tác. Trước khi cập nhật hồ sơ đơn, hệ thống còn phải xác minh nguồn, mã giao dịch, khoản tiền, loại tiền, quan hệ với lần thanh toán và việc đã tiếp nhận trước đó hay chưa.

Vì vậy, “đã nhận callback” và “đã công nhận khoản thu hợp lệ cho đơn” là hai mốc khác nhau. Một thông báo hợp lệ nhưng không gắn được với khoản thu nào phải vào hàng chờ đối soát, không tự tạo tiền cho một đơn có số điện thoại giống nhau.

## 3. Chốt đúng đối tượng và trục trạng thái

Một đơn có thể được chấp nhận bán, đã thu đủ tiền, mới giao một phần và có một yêu cầu trả hàng đang xử lý. Bốn sự thật này tồn tại đồng thời.

| Trục | Đối tượng cần đặc tả | Ví dụ trạng thái | Sự kiện có thể thay đổi trực tiếp |
| :--- | :--- | :--- | :--- |
| Thương mại | Đơn và số lượng cam kết trên dòng | Chờ xác nhận, đã chấp nhận, hủy một phần, đã hủy | Chấp nhận đơn, chấp thuận hủy số lượng |
| Thanh toán | Lần thanh toán, khoản thu, khoản hoàn | Chờ kết quả, thu thành công, hoàn đang xử lý, hoàn thành công | Kết quả thu hoặc hoàn đã được xác minh |
| Thực hiện | Giữ hàng, nhóm giao, kiện và số lượng thực hiện | Chờ giữ, đã giữ, đang chuẩn bị, đã bàn giao, đã giao | Xác nhận giữ hàng, bàn giao hoặc giao thành công |
| Hậu mãi | Yêu cầu trả, dòng trả và lần nhận hàng | Chờ duyệt, được duyệt, đã nhận hàng trả, kết thúc | Duyệt trả, xác nhận nhận hàng, kết luận kiểm tra |

Không dùng một trường `order_status` để trực tiếp ghi đè cả bốn trục. Trạng thái hiển thị ở đầu đơn là kết quả tổng hợp, có thể chậm hơn một sự kiện chi tiết trong giới hạn được công bố. Quyết định có hậu quả tiền hoặc số lượng phải kiểm tra dữ liệu nguồn, không dựa vào nhãn tóm tắt đang được hiển thị.

### 3.1. Độ hạt quyết định phải phù hợp quyền được sử dụng

Nếu khách được hủy từng sản phẩm, điều kiện hủy phải kiểm tra từng dòng hoặc từng phần số lượng. Điều kiện “đơn chưa giao hết” không đủ: một phần chưa giao không làm cho phần đã giao trở lại đủ điều kiện hủy.

Với dòng có số lượng lớn hơn một, cần xác định phần nào đã được giữ cho nhóm giao, phần nào đã bàn giao và phần nào đã được chấp thuận hủy. Không nhất thiết gắn số sê-ri cho mọi sản phẩm, nhưng phải có phân bổ số lượng không chồng lấn giữa các quyết định cạnh tranh.

Ví dụ, dòng A có hai đơn vị, một đơn vị đã bàn giao và một đơn vị còn ở kho. Khách yêu cầu hủy hai đơn vị. Chính sách phải nói rõ một trong hai cách:

1. Từ chối toàn bộ yêu cầu vì chỉ còn một đơn vị đủ điều kiện; hoặc
2. Chấp thuận một phần, thông báo một đơn vị được hủy và một đơn vị phải xử lý theo luồng trả hàng.

Không tự chọn cách thứ hai nếu giao diện và điều khoản chỉ cho phép quyết định toàn bộ yêu cầu.

## 4. Mẫu đặc tả cho một chuyển trạng thái

Thay vì chỉ vẽ mũi tên, lập một bản ghi cho từng quy tắc có ý nghĩa nghiệp vụ.

| Trường | Câu hỏi cần trả lời | Ví dụ cho hủy một phần |
| :--- | :--- | :--- |
| Mã quy tắc | Quy tắc nào được kiểm thử và truy vết? | `TR-CANCEL-ITEM-01` |
| Đối tượng và phạm vi | Đang chuyển cái gì, bao nhiêu? | Một đơn vị dòng A trong đơn O-410 |
| Trạng thái nguồn | Những trạng thái nào được xem xét? | Cam kết còn hiệu lực, chưa bàn giao |
| Tác nhân và quyền | Ai được khởi tạo và ai được quyết định? | Khách sở hữu đơn gửi yêu cầu; dịch vụ đơn ra quyết định theo chính sách |
| Sự kiện hoặc yêu cầu kích hoạt | Dữ kiện nào đưa quy tắc vào xem xét? | Nhận yêu cầu hủy có mã yêu cầu duy nhất |
| Điều kiện bảo vệ | Điều kiện nào phải đúng khi chấp thuận? | Số lượng còn hủy được ít nhất một; chưa có quyết định cạnh tranh thắng |
| Dữ liệu bắt buộc | Thiếu thông tin nào thì không được quyết định? | Đơn, dòng, số lượng, lý do, mã yêu cầu, phiên bản liên quan |
| Trạng thái đích | Điều gì đúng sau khi thành công? | Số lượng cam kết còn lại giảm một; dòng hủy một phần |
| Tác động | Phải làm gì cùng quyết định và sau quyết định? | Chốt phần hủy; phát sinh việc giải phóng giữ hàng và xem xét hoàn tiền |
| Kết quả không thành công | Từ chối, hoãn hay đưa đối soát? | Từ chối phần đã bàn giao, không phát sinh hoàn |
| Lặp và cạnh tranh | Nhận lại hoặc đồng thời thì sao? | Trả lại quyết định cũ cho cùng yêu cầu; quyết định mới phải kiểm tra phần còn lại |
| Bằng chứng | Sau này giải thích dựa vào đâu? | Chính sách, số lượng trước/sau, sự kiện quyết định và liên kết giao hàng |

Một điều kiện như “đơn hợp lệ” không đủ để kiểm thử. Cần diễn đạt thành mệnh đề có dữ kiện kiểm chứng, ví dụ: `số lượng yêu cầu > 0`, `số lượng yêu cầu ≤ số lượng còn được hủy`, và `không có xác nhận bàn giao đã được công nhận cho đúng phần số lượng`.

### 4.1. Điều kiện không phải chỉ là kiểm tra trước khi hiện nút

Giao diện có thể ẩn nút hủy khi đã bàn giao để giảm thao tác sai. Tuy nhiên, khách có thể mở trang từ trước, ứng dụng có thể giữ dữ liệu cũ hoặc hai nhân viên cùng thao tác. Điều kiện phải được kiểm tra lại tại nơi ra quyết định cuối cùng, cùng cơ chế bảo vệ phần số lượng và phiên bản liên quan.

Nếu kiểm tra xong rồi cho phép một quyết định khác chiếm phần số lượng trước khi ghi kết quả, đặc tả vẫn để hở tranh chấp. Yêu cầu nghiệp vụ cần nói rõ: quyết định và việc dành quyền trên phần số lượng đó phải được công nhận như một kết quả không thể cùng thắng với quyết định đối nghịch.

## 5. Quy định nguồn sự kiện và dữ liệu tối thiểu

Một sự kiện dùng để chuyển trạng thái cần đủ dữ kiện để nhận diện, kiểm tra và truy vết. Không cần đưa toàn bộ hồ sơ khách hàng vào mọi sự kiện.

| Nhóm dữ kiện | Nội dung tối thiểu | Mục đích |
| :--- | :--- | :--- |
| Nhận diện | Mã sự kiện, loại, phiên bản cấu trúc | Phân biệt loại dữ kiện và phát hiện trùng |
| Phạm vi | Mã đơn, dòng, nhóm giao hoặc giao dịch liên quan | Không áp kết quả cho sai đối tượng |
| Nguồn | Hệ thống nguồn, tác nhân nghiệp vụ khi cần | Xác định nguồn có thẩm quyền |
| Thời gian | Thời điểm xảy ra, thời điểm được nhận | Phân biệt lịch sử với thứ tự tiếp nhận |
| Nguyên nhân | Mã yêu cầu, mã quyết định hoặc sự kiện gây ra | Theo dõi chuỗi nhân quả |
| Giá trị nghiệp vụ | Số lượng, số tiền, loại tiền và kết quả phù hợp loại sự kiện | Kiểm tra tác động cụ thể |
| Tham chiếu kiểm chứng | Mã giao dịch đối tác, phiên bản hoặc bằng chứng bàn giao | Đối soát và xử lý cạnh tranh |

Mã sự kiện và mã yêu cầu không thay thế nhau. Một yêu cầu hoàn có thể nhận nhiều thông báo tiến độ khác nhau; các thông báo có mã riêng nhưng cùng liên quan đến một nghiệp vụ hoàn. Chống lặp phải bảo vệ cả việc tiếp nhận thông báo và tác động tiền của nghiệp vụ gốc.

### 5.1. Quy định thẩm quyền theo loại sự thật

- Dịch vụ đơn hàng có thể xác nhận chấp thuận hủy theo chính sách, nhưng không được tự tuyên bố khoản hoàn ở ngân hàng đã thành công.
- Kho hoặc hệ thống vận chuyển được ủy quyền cung cấp bằng chứng bàn giao; việc nhân viên bán hàng ghi chú “chắc đã gửi” không có cùng giá trị.
- Cổng thanh toán hoặc kết quả truy vấn/đối soát được xác minh cung cấp bằng chứng khoản thu, nhưng không quyết định chính sách trả hàng.
- Bộ phận hậu mãi có thể duyệt quyền trả; kho tiếp nhận xác nhận hàng thực tế đã nhận. Hai sự kiện này không được nhập làm một nếu chính sách yêu cầu nhận hàng rồi mới hoàn.

Nguồn có thẩm quyền không có nghĩa là thông báo luôn đến đúng thứ tự hoặc không bao giờ bị sai. Cần có nhánh điều chỉnh có kiểm soát cho dữ kiện được đối tác xác nhận lại.

## 6. Danh mục chuyển trạng thái nghiệp vụ chủ chốt

Bảng sau minh họa một chính sách bán hàng giả định: giữ hàng trước khi hoàn tất cam kết bán; không bàn giao khi chưa có điều kiện thanh toán hợp lệ; chỉ hủy phần chưa bàn giao. Với cửa hàng khác, thay đổi chính sách nhưng giữ cấu trúc đặc tả.

| Mã | Kích hoạt | Điều kiện bắt buộc khi quyết định | Kết quả được công nhận | Tác động không được suy diễn |
| :--- | :--- | :--- | :--- | :--- |
| T01 | Khách gửi đặt hàng | Giá và ưu đãi còn hiệu lực theo chính sách; yêu cầu hợp lệ; chưa tạo kết quả khác cho cùng mã gửi | Một yêu cầu đặt được nhận hoặc một đơn duy nhất được tạo theo thiết kế | Chưa chắc đã giữ được tồn, chưa chắc đã thu tiền |
| T02 | Kết quả giữ tồn thành công | Đúng yêu cầu giữ; đúng dòng và số lượng; quyền giữ còn hiệu lực | Số lượng tương ứng được ghi nhận đã giữ | Không coi hàng đã xuất kho |
| T03 | Chấp nhận đơn | Các điều kiện cam kết bán đã đạt; đủ quyền giữ theo phạm vi được chấp nhận | Cam kết thương mại có hiệu lực | Không coi thanh toán thành công nếu mới khởi tạo thu |
| T04 | Kết quả thu thành công đã xác minh | Đúng lần thu; tiền và loại tiền khớp; chưa công nhận khoản thu này | Khoản thu được ghi nhận một lần | Không tự phục hồi đơn đã hủy |
| T05 | Yêu cầu chuẩn bị nhóm giao | Phần số lượng còn hiệu lực; đã có quyền sử dụng hàng; đạt điều kiện thanh toán | Nhóm giao được phép chuẩn bị | Không coi đã bàn giao cho vận chuyển |
| T06 | Xác nhận bàn giao | Đúng nhóm và số lượng; chưa bị chấp thuận hủy; bằng chứng bàn giao hợp lệ | Phần số lượng được ghi nhận đã bàn giao | Không coi khách đã nhận |
| T07 | Xác nhận giao thành công | Đúng kiện; số lượng và bằng chứng hợp lệ; không phải bản trùng | Số lượng đã giao tăng đúng một lần | Không coi mọi kiện của đơn đều giao xong |
| T08 | Yêu cầu hủy | Còn số lượng đủ điều kiện; tác nhân có quyền; quyết định thắng tranh chấp trên đúng phạm vi | Phần số lượng được chấp thuận hủy | Không coi tiền đã hoàn hoặc tồn đã giải phóng xong |
| T09 | Yêu cầu trả được duyệt | Phần đã giao đủ điều kiện; chưa bị dùng hết quyền trả; chính sách áp dụng được xác định | Quyền trả và hạn mức tương ứng được chấp thuận | Không coi đã nhận hàng trả |
| T10 | Xác nhận nhận hàng trả | Đúng hồ sơ trả; đúng số lượng; kết quả kiểm tra theo chính sách | Số lượng trả được công nhận theo kết luận | Không tự coi hàng được phép bán lại |
| T11 | Yêu cầu hoàn được chấp thuận | Có căn cứ hoàn; còn hạn mức; phân bổ tiền rõ; không trùng nghiệp vụ hoàn | Một nghĩa vụ hoặc yêu cầu hoàn được tạo | Không coi tiền đã về khách |
| T12 | Kết quả hoàn thành công đã xác minh | Đúng nghiệp vụ hoàn; đúng khoản thu gốc; số tiền không vượt phần đang chờ | Tiền hoàn thành công được ghi nhận một lần | Không thay đổi lịch sử thu ban đầu |

### 6.1. Trạng thái nguồn có thể là một tập hợp, nhưng không phải “mọi trạng thái”

Kết quả thu thành công có thể đến khi đơn còn chờ thanh toán hoặc khi cam kết đã bị hủy do hết thời gian. Sự thật về tiền vẫn phải được ghi nhận nếu bằng chứng hợp lệ. Tuy nhiên, phản ứng nghiệp vụ khác nhau:

- Đơn còn hợp lệ: xét tiếp điều kiện thực hiện.
- Đơn đã hủy và quyền giữ tồn đã mất: ghi nhận khoản thu đến muộn, tạo việc xử lý hoàn/đối soát theo chính sách; không tự dựng lại cam kết bán.

Như vậy, “không cho quay trạng thái đơn từ đã hủy về chờ xử lý” không đồng nghĩa với bỏ qua khoản tiền đã thu. Cần tách việc công nhận sự thật tài chính khỏi việc cho phép một chuyển trạng thái thương mại.

## 7. Điều kiện về số lượng, tiền và quyền lợi

### 7.1. Kiểm soát số lượng theo một cách phân hoạch rõ ràng

Trong một mô hình đơn giản, tại một thời điểm, số lượng đặt ban đầu được phân thành ba nhóm không chồng lấn:

```text
Số lượng đặt ban đầu
  = số lượng đã chấp thuận hủy
  + số lượng đã bàn giao
  + số lượng còn cam kết nhưng chưa bàn giao
```

Phần đã giao cho khách là tập con của phần đã bàn giao. Phần trả được công nhận là tập con của phần đã giao. Không cộng `đã giao` và `đã trả` như những nhóm cùng cấp với `đã bàn giao`, vì sẽ đếm lặp cùng đơn vị hàng.

Điều kiện cho yêu cầu hủy phải tính trên `còn cam kết nhưng chưa bàn giao`, trừ thêm phần đã được dành cho quyết định cạnh tranh theo cơ chế đã chọn. Điều kiện trả phải tính trên số lượng đủ điều kiện đã giao, trừ quyền trả đã được chấp thuận hoặc đang được giữ trong hồ sơ khác nếu chính sách không cho dùng đồng thời.

Các dấu giữ tạm và yêu cầu đang xử lý phải có quy tắc hết hạn hoặc kết thúc. Nếu chỉ trừ số lượng của các yêu cầu mở mà không có cách giải phóng, đơn có thể bị khóa vĩnh viễn dù chưa có quyết định cuối.

### 7.2. Không đánh đồng hạn mức hoàn với tiền đã hoàn

Với từng khoản thu gốc và phạm vi phân bổ, xác định:

```text
Hạn mức còn có thể khởi tạo hoàn
  = tiền thu đã được công nhận
  - tiền hoàn thành công
  - tiền đang được dành cho các nghiệp vụ hoàn chưa kết thúc
```

Công thức trên là chốt chống vượt tiền thu, không phải phép tính quyền lợi cuối cùng. Số tiền hoàn được chấp thuận còn phải nằm trong căn cứ hoàn của dòng hàng, phí và chính sách liên quan.

Một khoản hoàn thất bại chỉ được giải phóng phần tiền đã dành khi có kết quả đủ chắc rằng nghiệp vụ cũ không còn có thể hoàn thành, hoặc khi cơ chế đối tác bảo đảm không tạo hai tác động. Hết thời gian chờ phản hồi không phải bằng chứng tiền chưa được hoàn.

### 7.3. Ưu đãi phải được giải thích ở thời điểm ra quyết định

Nếu một combo bị hủy một phần, chính sách có thể giữ nguyên phân bổ ưu đãi đã chốt hoặc đánh giá lại quyền hưởng ưu đãi. Phải nêu rõ lựa chọn này trước khi tính số tiền hoàn. Không để thao tác chuyển trạng thái tự gọi lại bộ giá hiện hành rồi vô tình làm thay đổi giá trị đơn cũ.

Trong ví dụ của bài, phân bổ ưu đãi được chốt khi chấp nhận đơn và giữ nguyên khi hủy/trả một phần. Đây là chính sách giả định phục vụ bài học, không phải mặc định áp dụng cho mọi nhà bán.

## 8. Từ điều kiện hợp lệ đến quyết định không bị tranh chấp

```mermaid
flowchart TD
    A["Nhận yêu cầu hoặc sự kiện"] --> B["Xác minh nguồn và nhận diện nghiệp vụ"]
    B --> C{"Đã có kết quả cho cùng nghiệp vụ?"}
    C -->|"Có"| D["Trả kết quả đã có, không tạo tác động lần hai"]
    C -->|"Chưa"| E["Đọc dữ kiện nguồn và phiên bản liên quan"]
    E --> F{"Đủ điều kiện và còn quyền trên phạm vi yêu cầu?"}
    F -->|"Không"| G["Từ chối hoặc đưa chờ đối soát với lý do rõ"]
    F -->|"Có"| H["Công nhận quyết định cùng quyền số lượng hoặc hạn mức"]
    H --> I["Ghi sự kiện và tạo việc cần thực hiện tiếp"]
    I --> J["Theo dõi kết quả thực hiện, cập nhật đúng trục"]
```

### 8.1. Phân biệt ba kết quả không thành công

| Kết quả | Khi sử dụng | Ví dụ | Trạng thái phải giữ |
| :--- | :--- | :--- | :--- |
| Từ chối nghiệp vụ | Có đủ dữ kiện để kết luận không được phép | Hủy sản phẩm đã bàn giao | Giữ lịch sử thực hiện; lưu lý do từ chối |
| Chưa quyết định, chờ dữ kiện | Thiếu kết quả có thể làm thay đổi quyết định | Chưa biết lần hoàn cũ thành công hay thất bại | Giữ hạn mức đang dành; không tạo hoàn mới tùy tiện |
| Lỗi xử lý cần thử lại | Quyết định hoặc công việc chưa hoàn thành do lỗi vận hành | Không phát hành được thông báo giải phóng giữ hàng | Không tự đảo quyết định hủy đã được công nhận |

Không sử dụng cùng nhãn “Thất bại” cho cả ba. Khách cần biết có nên gửi lại; vận hành cần biết phải chờ, sửa dữ kiện hay thực hiện bù.

### 8.2. Khi tác động ở hệ thống khác chưa hoàn tất

Giả sử hủy đã được chấp thuận nhưng thông báo giải phóng giữ tồn chưa đến kho. Kết quả đúng là hủy đã có hiệu lực và tồn còn chờ giải phóng, kèm công việc xử lý lại có thể theo dõi. Không đưa đơn về đang bán chỉ vì bước tích hợp lỗi.

Đồng thời, kho không được bàn giao phần đã hủy chỉ vì bản sao trạng thái tại kho chưa cập nhật. Thiết kế cần nêu điểm kiểm tra quyền bàn giao đủ mới hoặc cơ chế điều phối quyền số lượng giữa hai bên. Nếu thực tế không thể bảo đảm ranh giới đó, phải đặc tả ngoại lệ sau bàn giao và cách xử lý bù; không giả định thông báo luôn đến tức thời.

## 9. Ví dụ hoàn chỉnh: hủy một phần rồi trả một phần khác

### 9.1. Dữ kiện và chính sách được công bố

Đơn `O-410` có hai dòng, dùng đồng Việt Nam và không phát sinh khoản thuế riêng ngoài giá niêm yết của tình huống.

| Dòng | Số lượng | Đơn giá niêm yết | Thành tiền gốc | Ưu đãi phân bổ | Giá trị hàng sau ưu đãi |
| :--- | ---: | ---: | ---: | ---: | ---: |
| A | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| B | 1 | 400.000 | 400.000 | 40.000 | 360.000 |
| Tổng hàng | 3 | Không áp dụng | 1.000.000 | 100.000 | 900.000 |

Mỗi đơn vị A có giá trị sau ưu đãi 270.000 đồng. Phí giao hàng của đơn là 30.000 đồng, nên khách được thu qua thẻ 930.000 đồng.

Các giả định bắt buộc của ca này:

- Giữ đủ hai A và một B trước khi chấp nhận đơn.
- Nhóm giao `G1` chứa một A và một B; `G2` chứa một A.
- Chỉ cho hủy số lượng chưa bàn giao. Hủy hợp lệ làm phát sinh căn cứ hoàn theo giá trị đã phân bổ.
- Phí giao 30.000 đồng được giữ vì G1 vẫn thực hiện giao; không đánh giá lại ưu đãi khi hủy/trả một phần.
- Chỉ hoàn cho yêu cầu trả sau khi nhận và chấp nhận hàng trả. B trong ca này đủ điều kiện hoàn toàn bộ 360.000 đồng.
- Tất cả khoản hoàn đi về cùng khoản thu thẻ gốc; không có yêu cầu hoàn khác đồng thời ngoài các trường hợp được nêu.

### 9.2. Chuỗi sự kiện và điều kiện

| Bước | Dữ kiện được xác nhận | Kiểm tra quyết định | Kết quả nghiệp vụ |
| :--- | :--- | :--- | :--- |
| 1 | Yêu cầu đặt `REQ-410` được nhận | Mã gửi chưa có đơn, dữ liệu giá hợp lệ | Tạo một đơn O-410, chưa suy ra thanh toán |
| 2 | Giữ đủ 2 A và 1 B thành công | Đúng yêu cầu giữ, còn hiệu lực | Cho phép chấp nhận cam kết bán |
| 3 | Khoản thu `PAY-410` thành công 930.000 | Đúng đơn, đúng tiền, chưa công nhận trước đó | Tiền thu của đơn là 930.000 |
| 4 | G1 được bàn giao với 1 A và 1 B | Phần số lượng chưa hủy, đủ điều kiện thực hiện | A có 1 bàn giao; B có 1 bàn giao |
| 5 | Khách yêu cầu hủy A còn lại, mã `CAN-410-A` | A còn đúng 1 chưa bàn giao; yêu cầu có quyền | Chấp thuận hủy 1 A, phát sinh căn cứ hoàn 270.000 |
| 6 | Nghiệp vụ hoàn `RF-CAN-410` được tạo | Căn cứ hoàn 270.000, tiền thu còn đủ hạn mức | Dành hạn mức 270.000; tiền hoàn thành công vẫn là 0 |
| 7 | Kết quả hoàn RF-CAN-410 thành công | Đúng khoản thu và đúng nghiệp vụ hoàn | Hoàn thành công 270.000; không xóa khoản thu 930.000 |
| 8 | G1 được giao thành công | Đúng kiện và bằng chứng, không trùng | Đã giao 1 A và 1 B; G2 không còn số lượng phải giao |
| 9 | Yêu cầu trả B được duyệt rồi nhận hàng được chấp nhận | B đã giao, còn quyền trả, nhận đúng 1 B | Phát sinh căn cứ hoàn B 360.000 |
| 10 | Hoàn `RF-RET-410-B` thành công | Căn cứ B hợp lệ, hạn mức còn đủ, kết quả xác minh | Tổng hoàn thành công 630.000 |

Trạng thái thương mại ở cuối phản ánh đơn đã được thực hiện với một phần hủy, không phải toàn đơn đã hủy. Trục thực hiện cho biết một A và một B đã giao, một A bị hủy trước bàn giao. Trục hậu mãi ghi nhận B đã trả được chấp nhận. Trục thanh toán giữ lịch sử thu 930.000, hoàn 630.000, thu ròng 300.000.

Đối chiếu cuối:

```text
Tiền thu ban đầu                 930.000
Hoàn do hủy 1 A                  270.000
Hoàn do trả 1 B                  360.000
Tiền thu ròng                    300.000

Giá trị 1 A khách giữ             270.000
Phí giao giữ lại                   30.000
Tổng giá trị còn lại              300.000
```

Số lượng vẫn giải thích được: A đặt 2 = hủy 1 + bàn giao 1 + còn cam kết chưa bàn giao 0. B đặt 1 = hủy 0 + bàn giao 1 + còn cam kết chưa bàn giao 0. B trả 1 là diễn biến tiếp theo của B đã giao, không làm số lượng bàn giao giảm về 0.

### 9.3. Ba quyết định thiết kế quan trọng

**Tách hủy và hoàn tiền.** Chấp thuận hủy tạo quyền xử lý phần hàng và căn cứ hoàn. Kết quả hoàn chỉ thay đổi khi có bằng chứng riêng. Nhờ đó vận hành không nhầm “đã hủy” thành “khách đã nhận tiền”.

**Chốt tiền theo phân bổ lịch sử.** Một A được hoàn 270.000 thay vì giá niêm yết 300.000 hoặc giá bán hiện tại. Nếu dùng giá hiện tại, kết quả có thể vượt quyền lợi và không đối chiếu được với khoản thu gốc.

**Giữ bằng chứng ở độ hạt dòng và nhóm giao.** Sau khi G1 bàn giao, không được chặn mọi yêu cầu hủy của cả đơn, cũng không cho hủy B chỉ vì G2 chưa giao. Quyết định phải gắn đúng số lượng A của G2.

### 9.4. Nhánh ngoại lệ: bàn giao thắng trước yêu cầu hủy

Thay bước 5 bằng tình huống kho đã công nhận bàn giao A của G2 trước khi quyết định hủy được chốt. Dù khách bấm hủy lúc giao diện còn hiển thị “đang chuẩn bị”, phần A này không còn thuộc nhóm chưa bàn giao.

Kết quả cần có:

1. Từ chối yêu cầu hủy theo chính sách, nêu đúng lý do và phần số lượng bị ảnh hưởng.
2. Không tạo căn cứ hoàn 270.000 từ nghiệp vụ hủy này.
3. Không giải phóng tồn của đơn vị đã bàn giao.
4. Hướng khách sang quy trình trả hàng nếu chính sách cho phép, không tự tạo một hồ sơ trả đã được duyệt.
5. Lưu phiên bản/bằng chứng bàn giao đã được dùng để ra quyết định.

Thời điểm khách bấm nút có thể là dữ kiện giải quyết khiếu nại, nhưng không tự thay thế ranh giới quyết định đã công bố. Nếu nhà bán muốn ưu tiên thời điểm tiếp nhận yêu cầu của khách, phải thiết kế cơ chế khóa quyền bàn giao và quy tắc giải quyết tranh chấp phù hợp; không thể chỉ sửa nhãn trên màn hình.

### 9.5. Bản ghi đầu ra đủ để bàn giao và kiểm thử

Bộ bàn giao của ca gồm chuỗi sự kiện ở mục 9.2, ba lựa chọn ở mục 9.3, nhánh đối nghịch ở mục 9.4 và bản ghi sau. Các tiêu chí AC02–AC07 ở mục 12 kiểm chứng quyết định này cùng việc hoàn tiếp theo; chúng không coi hai việc là một.

| Thuộc tính | Đặc tả cho `TR-CANCEL-410-A` |
| :--- | :--- |
| Đối tượng, nguồn | Phần 1 A của G2, còn cam kết và chưa bàn giao; đơn O-410 đã được chấp nhận |
| Kích hoạt, tác nhân | Yêu cầu CAN-410-A từ khách có quyền với O-410, số lượng 1, tham chiếu phiên bản hiện thấy |
| Điều kiện tại quyết định | Đúng chủ thể và dòng; lượng dương, còn ít nhất 1 A có thể hủy; chưa công nhận bàn giao trên phần đó; không có kết quả khác của cùng yêu cầu |
| Quyền cần chốt | Dành và công nhận đúng phần 1 A cho quyết định hủy, không để quyết định bàn giao mới cùng thắng trên phần này |
| Kết quả nguồn–đích | Phần A này từ cam kết chưa bàn giao sang đã chấp thuận hủy; các phần A/B của G1 không đổi |
| Tác động và giới hạn | Tạo căn cứ hoàn 270.000 và công việc giải phóng giữ tương ứng; chưa ghi hoàn thành công, không tăng tồn bán trước xác nhận cần thiết |
| Lặp, xung đột | Cùng CAN-410-A/cùng nội dung trả quyết định cũ; cùng mã/khác nội dung báo xung đột; bàn giao đã thắng thì từ chối hủy, không tạo căn cứ hoàn |
| Bằng chứng | Chính sách hủy và phân bổ giá đã chốt, lượng/phiên bản trước–sau, quyết định, tác nhân, thời điểm công nhận và liên kết RF-CAN-410 |

Vận hành có thể dùng bộ đầu ra này để trả lời đồng thời “vì sao hủy được”, “hủy phần nào” và “vì sao tiền chưa về”. Nếu chỉ bàn giao trạng thái cuối `hủy một phần`, cả ba câu hỏi vẫn thiếu bằng chứng.

## 10. Xử lý lặp, đến muộn và sai thứ tự

### 10.1. Yêu cầu đặt hàng gửi lại

Khách chạm hai lần nút đặt hoặc ứng dụng gửi lại sau khi hết thời gian chờ. Nếu cùng mã yêu cầu và cùng nội dung nghiệp vụ, trả lại đơn/kết quả đã có. Không tạo đơn mới, giữ tồn lần hai hoặc thu tiền lần hai.

Nếu cùng mã yêu cầu nhưng đổi số lượng hoặc số tiền, trả xung đột nội dung và yêu cầu một lần gửi mới theo giao ước. Không âm thầm áp nội dung mới vào đơn đã được chấp nhận.

### 10.2. Một kết quả thanh toán được thông báo nhiều lần

Hai thông báo có thể có mã vận chuyển thông điệp khác nhau nhưng cùng mã giao dịch thu tiền của đối tác. Cần nhận diện đó là một khoản thu. Không chỉ chống trùng theo mã thông điệp rồi cộng tiền lần hai.

Tiêu chí nghiệp vụ: sau mọi bản lặp hợp lệ của PAY-410, tiền thu được công nhận vẫn là 930.000 đồng. Việc ghi nhận nhận thêm bản thông báo không làm phát sinh thêm quyền hoàn hoặc quyền giao hàng.

### 10.3. Sự kiện giao thành công đến trước sự kiện bàn giao

Không nên bỏ mất bằng chứng giao thành công chỉ vì thứ tự tiếp nhận bất thường. Cần lưu thông tin đến, kiểm tra đối tượng, nguồn, số lượng và quan hệ nhân quả. Tùy mức bảo đảm của nguồn, chính sách có thể:

- Bổ sung dữ kiện bàn giao còn thiếu từ một nguồn xác minh đáng tin cậy, rồi công nhận trạng thái nhất quán; hoặc
- Giữ sự kiện ở trạng thái chờ đối soát và truy vấn nguồn, chưa tự cập nhật các tác động nhạy cảm.

Không tự tạo một sự kiện lịch sử giả rồi ghi nó như thể đã nhận đúng lúc. Phải phân biệt thời điểm xảy ra, thời điểm nhận và thời điểm được công nhận.

### 10.4. Khoản thu đến sau khi đơn đã hết thời gian chờ

Đơn đã hủy do hết thời gian, quyền giữ sản phẩm cuối đã giải phóng cho người khác. Sau đó, cổng thanh toán xác nhận khoản thu thực tế thành công.

Không khôi phục đơn và lấy lại sản phẩm đang thuộc quyền người mua khác. Ghi nhận sự thật tiền thu, chặn thực hiện tự động và mở xử lý khoản thu đến muộn theo chính sách. Nếu hoàn là phương án được áp dụng, phải tạo nghiệp vụ hoàn riêng và theo dõi đến kết quả, không chỉ đổi đơn thành “đã hoàn”.

### 10.5. Kết quả hoàn cũ đến sau lần thử xử lý lại

Khi chưa biết RF-CAN-410 thành công hay chưa, không tạo nghiệp vụ mới độc lập chỉ vì đã chờ lâu. Nếu đối tác hỗ trợ truy vấn hoặc khóa chống lặp, dùng cùng căn cứ nghiệp vụ và cơ chế đó. Nếu không có bảo đảm, chuyển đối soát trước khi giải phóng hạn mức hoặc khởi tạo nghiệp vụ thay thế.

Một thông báo thành công đến muộn phải được liên kết đúng nghiệp vụ cũ. Không dùng nó để hoàn tất nhầm một nghiệp vụ mới có cùng số tiền.

## 11. Không đảo lịch sử để sửa hiện tại

Có hai tình huống cần phân biệt:

- **Lỗi hiển thị hoặc tiếp nhận:** sự thật nguồn chưa từng thay đổi nhưng hệ thống biểu diễn sai. Sửa biểu diễn theo bằng chứng, ghi nhận việc điều chỉnh.
- **Sự thật mới bù cho sự thật cũ:** đã thu rồi hoàn; đã bàn giao rồi thu hồi; đã duyệt trả rồi hủy quyền trả chưa sử dụng. Ghi sự kiện bù hoặc quyết định mới có liên kết, không xóa sự thật cũ.

Ví dụ, xác nhận nhận hàng trả không đồng nghĩa với nhập lại tồn bán được. Hàng có thể lỗi, cần cách ly hoặc chờ kiểm tra. Phải có điều kiện riêng cho việc phục hồi tồn có thể bán, nếu không sản phẩm lỗi có thể được bán cho khách tiếp theo.

### 11.1. Can thiệp thủ công phải có phạm vi và lý do

Không cung cấp quyền “sửa status bất kỳ” như cách xử lý chung. Một thao tác ngoại lệ nên là nghiệp vụ cụ thể: xác nhận bằng chứng giao hàng bổ sung, điều chỉnh kết quả đối soát hoặc chấp thuận hoàn ngoại lệ trong hạn mức được ủy quyền.

Mỗi can thiệp cần xác định người có quyền, lý do, bằng chứng, phạm vi số lượng/tiền, người phê duyệt khi cần và các kiểm soát không được bỏ qua. Không cho sửa tay số tiền hoàn thành công để làm đẹp báo cáo khi đối tác chưa xác nhận.

## 12. Tiêu chí nghiệm thu cho các chuyển trạng thái

Các tiêu chí dưới đây kiểm tra quyết định và tác động, không chỉ nhãn cuối.

| Mã | Given | When | Then |
| :--- | :--- | :--- | :--- |
| AC01 | O-410 đã tồn tại cho REQ-410 | Nhận lại cùng yêu cầu và cùng nội dung | Trả O-410; không tạo đơn, giữ tồn hay yêu cầu thu mới |
| AC02 | A còn 1 chưa bàn giao và 1 đã bàn giao | Khách yêu cầu hủy đúng phần A chưa bàn giao | Chấp thuận đúng 1 A; không thay đổi phần đã bàn giao |
| AC03 | A của G2 đã được chấp thuận hủy | Kho gửi yêu cầu bàn giao đúng phần A đó | Không công nhận quyền bàn giao mới; trả lý do xung đột và mở xử lý ngoại lệ nếu có bằng chứng thực tế |
| AC04 | Quyền bàn giao A của G2 đã được công nhận | Yêu cầu hủy A đến với màn hình nguồn cũ | Không chấp thuận hủy theo chính sách; không phát sinh căn cứ hoàn từ hủy |
| AC05 | PAY-410 đã được công nhận 930.000 | Nhận thêm thông báo cùng giao dịch thu | Tiền thu vẫn 930.000; không tăng hạn mức hoàn |
| AC06 | Hủy 1 A đã được chấp thuận, RF-CAN-410 đang chờ kết quả | Khách xem tiến độ | Hiển thị hủy đã chấp thuận và hoàn đang xử lý; không hiển thị hoàn thành công |
| AC07 | RF-CAN-410 thành công 270.000 | Nhận lặp kết quả thành công | Tổng hoàn do căn cứ hủy đó vẫn 270.000 |
| AC08 | Một B đã giao và quyền trả của B đã được dành cho một hồ sơ | Hồ sơ trả thứ hai xin cùng 1 B | Không chấp thuận vượt quyền trả; liên kết kết quả hoặc từ chối theo giao ước |
| AC09 | B được duyệt trả nhưng chưa nhận lại | Có yêu cầu hoàn theo chính sách của ca | Chưa chấp thuận hoàn 360.000 cho đến khi đạt điều kiện nhận hàng |
| AC10 | B đã được nhận và chấp nhận, đã hoàn A 270.000 | Hoàn B 360.000 thành công | Tổng hoàn 630.000, thu ròng 300.000, vẫn truy được khoản thu gốc |
| AC11 | Đơn hết thời gian, tồn đã giải phóng | Nhận khoản thu thành công đến muộn | Ghi nhận tiền thực tế, không tự phục hồi cam kết hoặc lấy lại tồn |
| AC12 | Chưa biết kết quả nghiệp vụ hoàn cũ | Công việc chờ phản hồi hết thời gian | Không kết luận thất bại chỉ từ timeout; không tạo hoàn độc lập có thể trả tiền lần hai |

Với kiểm thử cạnh tranh, phải thử cả hai thứ tự thắng của hủy và bàn giao trên cùng phần số lượng. Điều kiện đạt là không có kết quả cuối trong đó cùng một đơn vị vừa được chấp thuận hủy trước bàn giao vừa được công nhận quyền bàn giao mới như thể còn hiệu lực.

Đối với sản phẩm cuối có hai người cùng đặt, kiểm thử tương tự trên quyền giữ tồn: không thể có hai quyền giữ có hiệu lực cho cùng một đơn vị. Việc một yêu cầu thất bại phải dẫn tới kết quả đặt hàng và thanh toán phù hợp, không để một đơn đã nhận tiền bị mất dấu.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Chỉ ghi nguồn và đích của mũi tên | Không biết khi nào được phép chuyển | Thêm kích hoạt, điều kiện, phạm vi, kết quả từ chối và bằng chứng |
| Dùng nút bấm làm sự kiện thành công | Khách tưởng hủy/hoàn xong dù chưa được quyết định | Tách yêu cầu, quyết định và kết quả thực hiện |
| Kiểm tra trạng thái đầu đơn | Hủy nhầm phần đã giao hoặc chặn phần còn hủy được | Kiểm tra dòng, nhóm giao và số lượng nguồn |
| Chỉ kiểm tra điều kiện lúc mở màn hình | Hai tác nhân có thể cùng sử dụng một quyền | Kiểm tra lại tại quyết định và bảo vệ phạm vi cạnh tranh |
| Đổi đã hủy thành đã hoàn tiền | Che khuất việc hoàn thất bại hoặc còn chờ | Tách trục thương mại, nghĩa vụ hoàn và kết quả hoàn |
| Nhận thông báo thu lặp như tiền mới | Tăng sai tiền thu và hạn mức hoàn | Nhận diện khoản thu gốc và tác động nghiệp vụ duy nhất |
| Bỏ sự kiện đến muộn vì trạng thái không khớp | Mất dấu tiền hoặc hàng thực tế | Lưu bằng chứng, phân loại ảnh hưởng và đối soát, không phục hồi sai cam kết |
| Tính hoàn từ giá hiện tại | Tiền hoàn lệch với giá trị đã thu | Dùng phân bổ lịch sử và chính sách được xác định rõ |
| Xóa lịch sử khi sửa lỗi | Không thể giải thích vì sao số dư thay đổi | Ghi điều chỉnh hoặc sự kiện bù có liên kết |
| Cho nhân viên tùy ý sửa mọi status | Vượt điều kiện nghiệp vụ và mất kiểm soát tiền/tồn | Cấp thao tác ngoại lệ có phạm vi, bằng chứng và quyền hạn cụ thể |

## Bài thực hành

Bốn bài dưới đây đi từ kiểm tra điều kiện số lượng tới xử lý ngoại lệ tiền và thiết kế một bản ghi có kiểm chứng. Mỗi bài là một ca độc lập; không cộng tiền hoặc số lượng giữa các bài.

### Bài 1. Bổ sung quy tắc chấp thuận hủy

Một dòng có ba đơn vị. Một đơn vị đã bàn giao, một đơn vị đang chuẩn bị tại kho, một đơn vị chưa phân nhóm giao. Chính sách cho phép hủy phần chưa bàn giao và cho phép chấp thuận một phần yêu cầu. Khách yêu cầu hủy ba đơn vị.

Hãy viết kết quả theo từng phần số lượng, các dữ kiện phải kiểm tra khi ra quyết định và thông báo cho khách. Nêu tác động nào chỉ là công việc tiếp theo chứ chưa được coi là hoàn thành.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Có tối đa hai đơn vị đủ điều kiện hủy theo dữ kiện đã cho, nhưng vẫn phải kiểm tra không có quyết định bàn giao cạnh tranh thắng trước khi chốt. Một đơn vị đã bàn giao không được chấp thuận hủy; khách có thể đi theo quy trình trả nếu đủ điều kiện. Hai phần chưa bàn giao có thể được hủy với thông báo rõ chấp thuận một phần. Giải phóng giữ tồn và hoàn tiền là các công việc có kết quả riêng; không tuyên bố đã hoàn thành ngay sau quyết định hủy.

</details>

### Bài 2. Phân tích khoản thu đến muộn

Đơn giá trị 540.000 đồng hết thời gian chờ thanh toán và đã hủy. Sản phẩm cuối được giữ hợp lệ cho đơn khác. Sau đó, khoản thu của đơn cũ được xác minh thành công 540.000 đồng. Chính sách xử lý khoản thu đến muộn là hoàn về nguồn thu ban đầu.

Hãy xác định sự thật phải ghi nhận, chuyển trạng thái không được tự thực hiện và các kết quả cần theo dõi đến cuối.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Ghi nhận khoản thu thực tế 540.000 đồng với giao dịch gốc, nhưng không tự khôi phục cam kết bán hoặc chuyển quyền giữ sản phẩm từ đơn khác. Tạo căn cứ và nghiệp vụ hoàn có nhận diện duy nhất, theo dõi trạng thái chờ, thành công hoặc cần đối soát. Chỉ khi có bằng chứng hoàn thành công mới ghi nhận tiền hoàn thành công. Giữ lịch sử hủy và lý do khoản thu đến muộn để vận hành giải thích được.

</details>

### Bài 3. Chống hoàn lặp

Một khoản thu có giá trị 900.000 đồng. Đã hoàn thành công 200.000 đồng và đang dành 300.000 đồng cho một nghiệp vụ hoàn chưa biết kết quả. Có căn cứ hợp lệ để hoàn thêm 450.000 đồng, nhưng không được vượt tiền thu. Không có nguồn thu khác.

Hãy tính hạn mức còn có thể khởi tạo hoàn, quyết định đối với yêu cầu mới và cách xử lý nếu một thông báo thành công của khoản đang chờ đến hai lần.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Hạn mức còn khởi tạo là 900.000 − 200.000 − 300.000 = 400.000 đồng. Căn cứ 450.000 đồng không đủ để bỏ qua chốt tiền thu. Nếu giao ước không cho hoàn một phần yêu cầu, không chấp thuận toàn bộ 450.000 và cần xử lý căn cứ/chênh lệch theo quy trình; nếu cho phép từng phần thì chỉ được quyết định trong 400.000 và phải báo phần còn lại. Hai thông báo thành công của nghiệp vụ đang chờ chỉ công nhận một lần 300.000. Không tự giải phóng 300.000 chỉ vì chờ lâu.

</details>

### Bài 4. Lập một bản ghi chuyển trạng thái hoàn chỉnh

Đơn O-427 đã thu 800.000 đồng qua PAY-427, đã hoàn thành công 100.000 đồng. Hồ sơ trả R-427 của dòng C đã được nhận và chấp nhận; căn cứ hoàn cùng phân bổ lịch sử cho đúng phần hàng là 250.000 đồng. Nghiệp vụ RF-427-C đang dành 250.000 đồng trên khoản thu gốc, chưa có kết quả cuối; không còn khoản hoàn khác. Nguồn được ủy quyền gửi thông báo RF-427-C thành công 250.000 đồng, sau đó gửi lại cùng kết quả. Một bản khác cũng nhận cùng mã giao dịch nhưng ghi 260.000 đồng.

Yêu cầu đầu ra: một bản ghi có đối tượng, kích hoạt, điều kiện, trạng thái đích, tác động, nhánh từ chối/đối soát và bằng chứng; tính tổng thu, tổng hoàn, thu ròng, hạn mức còn lại sau kết quả hợp lệ; kèm ít nhất ba tiêu chí Given–When–Then cho lần đầu, bản lặp đúng và bản mâu thuẫn.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

| Thành phần | Bản ghi mẫu `TR-REFUND-427-C` |
| :--- | :--- |
| Đối tượng và kích hoạt | RF-427-C đang chờ trên PAY-427; thông báo thành công từ nguồn đã xác minh |
| Điều kiện | Đúng O-427, PAY-427, R-427 và dòng C; đúng loại tiền, đúng 250.000 đã dành; đúng mã giao dịch; tác động chưa được công nhận |
| Đích và tác động | RF-427-C thành công; chuyển 250.000 từ đang dành sang đã hoàn, không thay tiền thu gốc hoặc lịch sử giao/trả |
| Lặp và mâu thuẫn | Cùng giao dịch/cùng kết quả trả trạng thái đã có; cùng giao dịch/khác tiền mở đối soát, không ghi đè hoặc cộng thêm 10.000 |
| Bằng chứng | Thông báo nguồn, quan hệ giao dịch–nghiệp vụ–căn cứ dòng, số tiền, tiền tệ, thời điểm xảy ra/nhận/công nhận và kết quả xử lý lặp |

Sau lần đầu hợp lệ: thu vẫn 800.000; hoàn thành công = 100.000 + 250.000 = 350.000; thu ròng = 450.000; tiền đang dành cho hoàn = 0; hạn mức còn có thể khởi tạo = 450.000 đồng. Hạn mức này không tự tạo quyền hoàn thêm nếu chưa có căn cứ nghiệp vụ.

- **Given** RF-427-C đang dành 250.000 và chưa có kết quả cuối, **When** thông báo hợp lệ lần đầu được công nhận, **Then** tổng hoàn là 350.000 và phần đang dành về 0, vì đó là chuyển cùng một khoản từ chờ sang thành công.
- **Given** RF-427-C đã thành công, **When** nhận lại cùng giao dịch/cùng kết quả, **Then** tổng hoàn vẫn 350.000, vì bản thông báo thứ hai không phải khoản hoàn mới.
- **Given** kết quả 250.000 đã được công nhận, **When** bản cùng mã ghi 260.000 đến, **Then** giữ số tiền đã công nhận và mở đối soát có bằng chứng, vì không có căn cứ để tự tăng hoặc thay kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã nhận yêu cầu hủy” chưa đủ để chuyển phần hàng thành đã hủy?
2. Một mũi tên có trạng thái nguồn và đích nhưng không ghi độ hạt còn thiếu điều gì khi đơn tách giao?
3. Vì sao kiểm tra điều kiện lúc hiện nút không bảo vệ được cạnh tranh hủy–bàn giao?
4. Mã thông báo khác nhau có luôn chứng minh là hai khoản thu khác nhau không?
5. Hết thời gian chờ phản hồi hoàn có đủ để giải phóng tiền đang dành và tạo hoàn mới không?
6. Nếu có bằng chứng tiền thu đến sau khi đơn hủy, vì sao vẫn ghi nhận tiền nhưng không tự phục hồi cam kết bán?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Yêu cầu mới thể hiện ý định. Cần quyết định có quyền, kiểm tra lượng còn hủy được và tranh chấp tại lúc chốt; nếu không có thể hủy nhầm phần đã bàn giao.
2. Thiếu đối tượng, dòng/nhóm giao và phần số lượng sử dụng quyền. Một đơn vừa giao một phần vừa còn một phần hủy được; trạng thái đầu đơn không xác định phần nào được chuyển.
3. Dữ kiện có thể đổi sau khi trang mở. Quyết định cuối phải kiểm tra lại và dành quyền trên đúng phần lượng sao cho hai quyết định đối nghịch không cùng có hiệu lực.
4. Không. Đối tác có thể gửi nhiều thông báo cho cùng giao dịch thu. Cần liên kết giao dịch và tác động gốc, vì chống trùng chỉ theo phong bì thông báo vẫn có thể cộng tiền hai lần.
5. Không. Timeout chỉ cho biết bên nhận chưa biết kết quả, không chứng minh tiền chưa được hoàn. Giữ hạn mức, truy vấn/đối soát hoặc dùng cơ chế bảo đảm không tạo hai tác động trước khi thay thế.
6. Khoản thu là sự thật tài chính cần giải thích và xử lý; cam kết bán còn phụ thuộc quyền tồn đã có thể chuyển sang khách khác. Tách hai việc để không mất dấu tiền hoặc lấy lại quyền giữ hợp lệ của người khác.

</details>

## Checklist nghiệm thu

- [ ] Mỗi chuyển trạng thái nêu đúng đối tượng, dòng/nhóm giao, số lượng hoặc giao dịch, không chỉ nhãn đầu đơn.
- [ ] Phân biệt rõ yêu cầu, quyết định, sự kiện nguồn đã xác minh và công việc cần làm tiếp.
- [ ] Chỉ định nguồn có thẩm quyền, dữ liệu tối thiểu và nhánh chờ đối soát khi thiếu bằng chứng.
- [ ] Điều kiện quyền hạn, phiên bản, số lượng và tiền được kiểm tra tại quyết định cuối, không chỉ khi hiện nút.
- [ ] Hai thứ tự hủy–bàn giao không làm cùng một phần hàng vừa hủy hợp lệ vừa có quyền bàn giao mới.
- [ ] Hai yêu cầu mua sản phẩm cuối không tạo tổng quyền giữ hiệu lực vượt số tồn dành cho bán.
- [ ] Cùng yêu cầu/cùng nội dung trả kết quả cũ; cùng mã/khác nội dung có kết quả xung đột rõ.
- [ ] Nhiều thông báo cùng khoản thu/hoàn chỉ tạo một tác động tiền, kể cả khi mã thông báo khác nhau.
- [ ] Hạn mức hoàn trừ cả tiền đã hoàn và tiền đang dành; timeout không tự giải phóng phần chưa biết kết quả.
- [ ] Hủy/trả một phần dùng phân bổ giá và chính sách đã chốt; không tự chạy lại giá hiện tại.
- [ ] Khoản thu đến muộn được ghi nhận và xử lý mà không tự phục hồi đơn đã mất quyền giữ tồn.
- [ ] Hồ sơ giữ bằng chứng trước–sau, thời điểm xảy ra/tiếp nhận/công nhận và điều chỉnh có liên kết; kết quả trả không tự phục hồi tồn bán.

## 13. Bản bàn giao của người phân tích

Trước khi giao quy tắc cho nhóm xây dựng và kiểm thử, cần có một bộ đầu ra nhất quán:

1. Danh mục đối tượng và trục trạng thái, kèm định nghĩa điều gì được và không được suy ra từ từng nhãn.
2. Danh mục sự kiện với nguồn có thẩm quyền, dữ liệu bắt buộc và quan hệ với yêu cầu/quyết định gốc.
3. Bảng chuyển trạng thái có điều kiện, quyền hạn, phạm vi số lượng/tiền và các tác động riêng biệt.
4. Quy tắc nhận diện lặp, tranh chấp, sự kiện đến muộn và dữ kiện mâu thuẫn.
5. Các phép đối chiếu số lượng, tiền thu, tiền hoàn và quyền lợi trên từng dòng phù hợp mô hình.
6. Bộ tiêu chí nghiệm thu gồm luồng thành công, từ chối hợp lệ, xử lý lại, cạnh tranh và đối soát.
7. Ví dụ đầu-cuối có số liệu đủ để giải thích trạng thái hiện tại và lịch sử tác động.

Chất lượng của đặc tả không nằm ở số lượng trạng thái đã đặt tên. Nó nằm ở khả năng đưa ra đúng một quyết định có căn cứ trên đúng phạm vi, bảo vệ quyền số lượng và hạn mức tiền, rồi vẫn giải thích được kết quả khi thao tác lặp hoặc hệ thống liên quan phản hồi muộn.

## Tài liệu tham khảo

1. [commercetools — Orders API](https://docs.commercetools.com/api/projects/orders): Tra cứu các trạng thái đơn, thanh toán, giao hàng và chuyển trạng thái dòng theo số lượng để đối chiếu độ hạt của đặc tả; mô hình nền tảng không thay cho chính sách bán hàng cần công bố.
2. [Stripe — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra cứu xác minh nguồn, sự kiện lặp và thứ tự giao thông báo; dùng để đặt yêu cầu kiểm chứng trước khi công nhận tác động trên đơn.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn toàn phần/một phần, giới hạn tổng hoàn theo khoản thu và kết quả hoàn; dùng để tách yêu cầu hoàn khỏi tiền hoàn đã thành công.
