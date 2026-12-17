# Đảo giao dịch thu và thu lại sau khi đối soát sai

> **Trọng tâm:** Sửa sai đối soát phải bắt đầu bằng việc xác định phần nào sai: tiền thực nhận, chứng từ thu hay phân bổ vào nghĩa vụ phí. Đảo một ghi nhận nội bộ không mặc nhiên cho phép trích tiền khách hàng thêm lần nữa; BA bảo hiểm phải nối được giao dịch gốc, điều chỉnh, khoản thu thay thế và ảnh hưởng đến hợp đồng mà không làm mất lịch sử.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt đảo phân bổ, điều chỉnh ghi nhận thu, hoàn tiền và thu mới sau điều chỉnh.
2. Xác định bằng chứng đủ để sửa từng lớp dữ liệu, thay vì dùng một thông báo thanh toán làm kết luận cho mọi lớp.
3. Tính đúng tiền còn được sử dụng, phần nghĩa vụ phí còn thiếu và số tối đa có thể đề nghị thu lại.
4. Đặc tả chuỗi xử lý có kiểm soát khi đảo thành công một phần, mất phản hồi hoặc nhận thông báo đến trễ.
5. Bảo vệ bên mua, người được bảo hiểm và người thụ hưởng khỏi các kết luận tự động không có căn cứ.
6. Giữ liên kết tới phiên bản hợp đồng tại ngày xảy ra sự kiện và không khôi phục sai hạn mức dùng chung.
7. Chuyển kết quả phân tích thành quy tắc nghiệp vụ, tiêu chí nghiệm thu và hồ sơ bàn giao có thể truy vết.

## 1. Phạm vi và cách đọc tình huống

Bài học thuộc nghiệp vụ **đối soát và phân bổ phí bảo hiểm**. Điểm xuất phát là một khoản thu đã được ghi nhận hoặc phân bổ nhưng kết quả đối soát sau đó cho thấy có sai lệch. Điểm kết thúc là số tiền, nghĩa vụ phí, chứng từ và các việc cần xem xét ở hợp đồng đã được xác định lại, có người chịu trách nhiệm và có bằng chứng hoàn tất.

Không bàn lại kỹ thuật BA nền tảng, cách thiết kế hệ thống thanh toán hoặc chế độ định khoản kế toán chi tiết. Những mô hình trạng thái, mã giao dịch và cơ chế giữ quyền xử lý dưới đây là **đề xuất đặc tả nghiệp vụ để học**, không phải quy định bắt buộc cho mọi doanh nghiệp. Kế toán, quản lý hợp đồng, thanh toán và pháp chế phải xác nhận cách triển khai tương ứng trong sản phẩm thực tế.

Các tên người, số hợp đồng, số tiền, thời điểm, quy tắc phân bổ và ca quyền lợi trong bài đều là dữ liệu giả lập. Không dùng chúng để kết luận hiệu lực của một hợp đồng thật. Bài cũng không giả định doanh nghiệp được tự ý trích nợ hoặc thu hồi tiền ngoài phạm vi được chấp thuận.

Câu hỏi trung tâm không phải “bấm nút đảo ở đâu?” mà là:

- Trước sai sót, khách hàng thực sự đã trả bao nhiêu và cho nghĩa vụ nào?
- Sai lệch nằm ở tiền, chứng từ, hợp đồng được gắn hay kỳ phí được phân bổ?
- Sau điều chỉnh, tiền còn ở đâu và ai đang có quyền quyết định đối với phần đó?
- Có thật sự cần một giao dịch tiền mới hay chỉ cần ghi nhận lại khoản đã có?
- Ai phải xem xét lại các quyết định hợp đồng hoặc quyền lợi đã dựa vào kết quả cũ?

## 2. Một chữ “đảo” có thể chỉ bốn việc khác nhau

### 2.1. Tách bốn lớp trước khi quyết định

| Lớp nghiệp vụ | Câu hỏi cần trả lời | Ví dụ sai lệch | Việc sửa phù hợp |
|---|---|---|---|
| Dòng tiền thực tế | Tiền đã vào, đã ra hay vẫn chưa rõ? | Đối tác xác nhận một khoản đã được hoàn trả một phần | Cập nhật kết quả dòng tiền theo chứng từ và kết quả tra soát |
| Ghi nhận thu | Doanh nghiệp ghi nhận nguồn tiền nào, mấy lần? | Một khoản tiền vào bị tạo hai ghi nhận thu | Giữ nguồn thật, điều chỉnh ghi nhận trùng và liên kết bản bị thay thế |
| Phân bổ | Tiền được dùng cho hợp đồng, kỳ phí, cấu phần nào? | Tiền của hợp đồng A bị gắn sang B | Đảo phân bổ sai, xác định lại đích đúng rồi phân bổ lại |
| Nghĩa vụ và hợp đồng | Sau phân bổ hợp lệ, nghĩa vụ còn thiếu gì? | Kỳ phí được báo đủ dù tiền đã bị trả ra | Tính lại nghĩa vụ và chuyển đánh giá hợp đồng theo quy tắc áp dụng |

Một lỗi ở lớp phân bổ không chứng minh dòng tiền bị mất. Một khoản tiền bị trả ra không chứng minh mọi kỳ phí trong hợp đồng đều chưa đóng. Một kết quả “đã đảo” ở hệ thống thu cũng chưa chứng minh ngân hàng đã hoàn tiền cho khách.

### 2.2. Định nghĩa dùng trong bài

**Đảo phân bổ** là tạo điều chỉnh làm giảm hoặc triệt tiêu tác động của một phân bổ cụ thể. Phân bổ cũ vẫn cần truy xuất được. Tiền giải phóng quay về nguồn chờ xử lý hoặc được giữ cho phương án sửa đã duyệt; nó không tự động rời tài khoản doanh nghiệp.

**Điều chỉnh ghi nhận thu** là sửa việc mô tả một khoản tiền trong sổ nghiệp vụ thu phí, chẳng hạn thay liên kết hợp đồng hoặc loại bỏ tác động của bản ghi trùng. Nếu cùng một khoản ngân hàng được lập lại chứng từ đúng, không được tính nó thành lần thực nhận mới.

**Đảo dòng tiền hoặc hoàn trả** là một biến động tiền thực tế theo kết quả của kênh thanh toán và thẩm quyền hợp lệ. Bài dùng “tiền đã trả ra” khi biến động này đã được xác minh; không coi yêu cầu hoàn đang chờ là kết quả thành công.

**Thu lại** là thực hiện một lần thu tiền mới để bù phần nghĩa vụ còn thiếu đã xác minh. Lần thu này cần căn cứ yêu cầu hoặc ủy quyền phù hợp, tham chiếu riêng và liên kết tới hồ sơ sửa sai. Không tái sử dụng căn cứ hết hiệu lực hoặc vượt số tiền khách đã chấp thuận.

**Ghi nhận lại** không đồng nghĩa với thu lại. Nếu tiền gốc vẫn hợp lệ và sẵn sàng, có thể cần một ghi nhận hoặc phân bổ mới mà không có bất kỳ lần trích tiền bổ sung nào.

### 2.3. Bốn câu kết luận phải tránh

1. “Đảo rồi nên hệ thống thu lại luôn.” Kết luận này bỏ qua tiền gốc còn hay mất.
2. “Tài khoản có đủ tiền tổng nên khoản này chắc đã về.” Tổng số dư không chứng minh nguồn của từng giao dịch.
3. “Khách gửi ảnh thành công nên bỏ qua kết quả đối soát.” Ảnh là đầu mối xác minh, không thay toàn bộ chuỗi bằng chứng.
4. “Sửa lại trạng thái thành công là xong.” Trạng thái đẹp không giải quyết phân bổ, chứng từ hoặc quyết định đã phát hành.

## 3. Ai được yêu cầu, ai được duyệt, ai chịu tác động?

Trong bảo hiểm, người trả tiền không nhất thiết là bên mua, người được bảo hiểm hoặc người thụ hưởng. Các vai trò có thể trùng nhau nhưng phải được xác định riêng theo hồ sơ cụ thể.

| Vai trò | Quyền hoặc trách nhiệm cần xác minh | Không được mặc định |
|---|---|---|
| Bên mua bảo hiểm | Chỉ dẫn đóng phí, yêu cầu điều chỉnh trong phạm vi quyền của mình, nhận thông tin nghĩa vụ | Được xem toàn bộ dữ liệu của người trả tiền khác hoặc hợp đồng người khác |
| Người trả tiền | Căn cứ thực hiện giao dịch mới, bằng chứng nguồn tiền, quyền khiếu nại thanh toán phù hợp | Có quyền thay đổi mọi nội dung hợp đồng chỉ vì đã chuyển tiền |
| Người được bảo hiểm | Đối tượng được bảo vệ, có thể bị ảnh hưởng khi đánh giá lại hợp đồng | Luôn có quyền nhận hoàn hoặc thay tài khoản thanh toán |
| Người thụ hưởng | Quyền lợi theo chỉ định và điều kiện áp dụng | Tự quyết thu lại phí hoặc nhận mọi thông tin giao dịch của bên mua |
| Nhân viên đối soát | Thu thập chênh lệch, đối chiếu nguồn, đề xuất nguyên nhân và phương án | Tự kết luận mất hiệu lực hợp đồng hoặc tự phê duyệt chính đề xuất của mình |
| Bộ phận thu phí | Ghi nhận thu, phân bổ, quản lý tình trạng nghĩa vụ | Có quyền ghi giảm tiền ngân hàng khi chưa có căn cứ |
| Kế toán | Xác định cách ghi nhận điều chỉnh, kỳ hạch toán, chứng từ liên quan | Được sửa hồ sơ quyền lợi chỉ để khớp số kế toán |
| Quản lý hợp đồng | Xem xét hiệu lực, thông báo nghĩa vụ và các quyết định liên quan | Dùng duy nhất cờ “thiếu phí” làm kết luận cho mọi sản phẩm |
| Giải quyết quyền lợi | Đánh giá hồ sơ theo sự kiện, phiên bản và bằng chứng liên quan | Xóa kết quả đã chi hoặc phục hồi hạn mức vì một bút toán thu bị đảo |
| Người duyệt ngoại lệ | Phê duyệt đúng phạm vi, hạn mức và thời hạn được giao | Phê duyệt bao trùm các khoản phát sinh sau mà không xem lại |

Phân tách người lập và người duyệt là một lựa chọn kiểm soát nên được thiết kế theo mức rủi ro. Nếu doanh nghiệp cho tự động sửa một số sai lệch nhỏ, BA vẫn phải mô tả loại sai lệch, bằng chứng, giới hạn, trường hợp loại trừ và khả năng xem lại. “Hệ thống tự xử lý” không phải cách bỏ trách nhiệm quyết định.

## 4. Thu thập bằng chứng đúng với câu hỏi cần sửa

### 4.1. Gói bằng chứng tối thiểu

| Nhóm | Thông tin cần có | Mục đích |
|---|---|---|
| Nguồn thanh toán | Mã đối tác, tài khoản nhận phù hợp, tham chiếu ngân hàng, chiều tiền, số tiền, loại tiền | Phân biệt cùng nguồn thật với hai nguồn khác nhau |
| Trạng thái dòng tiền | Tiền vào xác minh, tiền trả ra xác minh, các yêu cầu chưa có kết quả cuối | Không thu hoặc hoàn thêm khi kết quả còn bất định |
| Chứng từ nội bộ | Mã ghi nhận thu, chứng từ khách đã nhận, liên kết tới bản thay thế | Xác định cần điều chỉnh gì và ai đã được thông báo |
| Phân bổ | Mã phân bổ, số tiền, hợp đồng, kỳ phí, cấu phần, các lần đảo trước | Xác định phần còn có thể đảo |
| Nghĩa vụ phí | Phiên bản nghĩa vụ, kỳ đến hạn, số phải trả, khoản giảm hoặc miễn hợp lệ | Tính phần thiếu dựa trên nghĩa vụ đúng |
| Chủ thể và chỉ dẫn | Bên mua, người trả tiền, phạm vi yêu cầu, thẩm quyền đại diện | Chặn điều chỉnh sai người hoặc thu mới ngoài chấp thuận |
| Hồ sơ liên quan | Yêu cầu thay đổi hợp đồng, thông báo hiệu lực, hồ sơ quyền lợi, hoàn phí đang chờ | Tìm tác động dây chuyền |
| Kiểm soát thực hiện | Hồ sơ sửa sai, người lập/duyệt, số tiền giữ cho phương án, các lần gửi và kết quả | Chống thực hiện hai lần và truy vết khi gián đoạn |

Không dùng một khóa duy nhất như số hợp đồng hoặc số tiền để khẳng định trùng. Hai người có thể cùng đóng 6.000.000 đồng trong một ngày; một khoản thu thật cũng có thể xuất hiện trong thông báo tức thời và trong bảng kê cuối ngày. Kết luận trùng phải đối chiếu định danh nguồn và quy tắc của từng kênh.

### 4.2. Phân biệt ba mốc thời gian

- **Thời điểm giao dịch tiền:** thời điểm dòng tiền thực tế được kênh xác nhận, có thể kèm ngày giá trị theo nguồn.
- **Thời điểm hệ thống biết:** thời điểm doanh nghiệp nhận bản tin hoặc kết quả tra soát.
- **Thời điểm điều chỉnh nghiệp vụ:** thời điểm điều chỉnh được lập, duyệt và ghi nhận; có thể có ngày áp dụng được người có thẩm quyền xác định riêng.

Không sửa mốc giao dịch tiền chỉ để làm cho khoản thu mới trông như đã đến trước hạn. Nếu sai sót do ghi nhận hoặc đối soát của doanh nghiệp, cần một kết luận sửa sai có căn cứ về ảnh hưởng hợp đồng, thay vì đổi ngày tiền để che sai lệch.

Một kết quả đến ngày 16/12 có thể xác minh khoản tiền đã đến ngày 14/12. Ngược lại, khoản tiền thực sự mới phát sinh ngày 16/12 không được biến thành tiền ngày 14/12 chỉ vì cùng kỳ phí. Hai trường hợp dẫn tới hồ sơ xem xét khác nhau.

### 4.3. Bằng chứng điện tử và độ tin cậy

Điều 11 Luật Giao dịch điện tử xác định giá trị chứng cứ của thông điệp dữ liệu dựa trên các yếu tố về độ tin cậy, tính toàn vẹn và việc xác định chủ thể. Vì vậy, việc lưu ảnh chụp đơn lẻ không thay thế được nguồn gốc, nội dung đầy đủ và đường truy xuất của kết quả giao dịch. [Luật Giao dịch điện tử, bản hợp nhất chính thức](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-154-2026-vbhn-lq-vpqh-470651/69037.htm).

Trong thiết kế nghiệp vụ của bài, mỗi kết luận quan trọng được gắn với một nguồn bằng chứng và người chịu trách nhiệm xác minh. Nếu bằng chứng mâu thuẫn, trạng thái thích hợp là “đang xác minh”, không phải tùy chọn bản tin thuận tiện nhất để đóng hồ sơ.

## 5. Tính tiền trước khi quyết định thu lại

### 5.1. Bảo toàn nguồn tiền

Dùng một quy ước nhất quán cho từng nguồn tiền đã xác minh:

```text
Tổng tiền gốc thực nhận
  = Phân bổ còn hiệu lực
  + Tiền còn tại doanh nghiệp nhưng chưa phân bổ
  + Tiền đã trả ra được xác minh
```

“Tiền chưa phân bổ” bao gồm cả phần bị giữ để thực hiện phương án đã duyệt. Giữ quyền xử lý không tạo ra tiền mới; không cộng phần giữ thêm một lần vào vế phải. Những khoản phải thu đối tác hoặc khoản tổn thất cần xử lý không được giả làm tiền có sẵn để phân bổ cho khách.

Công thức sử dụng tiền gốc thực nhận **trước** các khoản trả ra. Nếu báo cáo khác dùng tiền ròng sau hoàn trả, phải bỏ chính khoản trả ra đã khấu trừ khỏi vế phải. Trộn hai quy ước sẽ khiến doanh nghiệp tưởng còn thiếu hoặc còn dư tiền không có thật.

Nếu ghi nhận thu bị trùng 6.000.000 đồng trong khi ngân hàng chỉ có một nguồn 6.000.000 đồng, vế trái vẫn chỉ là 6.000.000. Không lấy tổng của hai chứng từ nội bộ làm tiền gốc để hợp thức hóa sai lệch.

### 5.2. Nghĩa vụ còn thiếu không bằng tổng tiền bị đảo

Với từng hợp đồng, kỳ phí và cấu phần:

```text
Nghĩa vụ phải thanh toán tại phiên bản đang xét
  = Số phải đóng đã được xác nhận
  - Các khoản giảm, miễn hoặc điều chỉnh nghĩa vụ hợp lệ

Phần còn thiếu
  = max(0, Nghĩa vụ phải thanh toán - Phân bổ hợp lệ còn lại)
```

Công thức là mô hình học tập. Nếu sản phẩm có cơ chế riêng về số tối thiểu, tính linh hoạt của phí, giá trị tài khoản hoặc công nợ khác, phải đưa điều kiện đó vào đúng phiên bản quy tắc. Không tự trừ các khoản phí từ giá trị hợp đồng chỉ vì phương trình còn thiếu.

Tiếp theo mới xét phần nguồn hợp lệ còn có thể dùng cho nghĩa vụ đó. Nếu còn đủ tiền chưa phân bổ và chỉ dẫn cho phép, cần phân bổ lại thay vì thu thêm. Nếu có nguồn nhưng nguồn đang bị tranh chấp, giữ cho yêu cầu hoàn hoặc không có quyền sử dụng cho kỳ này, không được xem nó là sẵn sàng.

### 5.3. Số có thể thu mới cần vượt ba cửa

Một đề nghị thu lại chỉ có thể đi tiếp khi:

1. **Thiếu thật:** phần nghĩa vụ thiếu đã được xác minh sau mọi điều chỉnh liên quan.
2. **Không dùng được nguồn sẵn có:** không còn khoản hợp lệ sẵn sàng được phép phân bổ để bù đúng phần thiếu đó.
3. **Được phép thu:** có yêu cầu hoặc ủy quyền còn hiệu lực, đúng đối tượng, đúng kênh, số tiền và phạm vi.

Trong tình huống đơn giản, số đề nghị thu không vượt phần thiếu còn phải bổ sung; số thực hiện còn phải nằm trong mức được chấp thuận. Nếu người trả tiền chỉ chấp thuận 1.500.000 đồng trong khi thiếu 2.000.000 đồng, không được tự nâng lên 2.000.000. Sau lần thu 1.500.000 thành công, vẫn còn 500.000 đồng cần xử lý, không được báo nghĩa vụ đã đủ.

Nếu khoản thu mới đã được gửi nhưng kết quả chưa rõ, phải giữ trạng thái chờ xác minh và ngăn phát sinh lần thu kinh tế thứ hai cho cùng phần thiếu. “Chưa thấy trên màn hình” không chứng minh khách chưa bị trừ tiền.

### 5.4. Phí kênh và tiền bồi hoàn do lỗi

Không mặc định chuyển mọi phí ngân hàng hoặc tổn thất do lỗi xử lý sang nghĩa vụ phí bảo hiểm của bên mua. Nếu có chi phí cần xử lý, xác định căn cứ, đối tượng chịu và hồ sơ riêng. Phí dịch vụ thanh toán không tự động là phí bảo hiểm đã hoặc chưa đóng.

Tương tự, khoản doanh nghiệp phải bồi hoàn hoặc khoản phải thu đối tác cần được quản lý theo bản chất của nó. Không tạo một khoản thu bảo hiểm giả từ người được bảo hiểm để làm sổ nguồn tiền “khớp”. Các ca trong bài giả định không có phí kênh nhằm tập trung vào đảo và thu lại.

## 6. Ma trận quyết định cho các sai lệch thường gặp

| Kết quả xác minh | Sửa ở đâu? | Có cần tiền mới không? | Điều kiện trước khi đóng hồ sơ |
|---|---|---|---|
| Tiền thật đủ, phân bổ nhầm hợp đồng | Đảo phần phân bổ sai, ghi nhận/phân bổ lại đúng đích | Không, nếu nguồn còn sẵn sàng và chỉ dẫn hợp lệ | Nguồn không bị dùng hai lần; cả hai hợp đồng được xem xét tác động |
| Một nguồn bị ghi nhận thu trùng | Điều chỉnh tác động của bản ghi trùng và các phân bổ phụ thuộc | Không vì việc xóa tác động trùng không làm mất nguồn thật | Giữ bản gốc, liên kết bản trùng, đối chiếu tổng nguồn thật |
| Nghĩa vụ bị tăng sai, tiền thu đúng | Xem xét sửa nghĩa vụ và phần phân bổ, không giả lập mất tiền | Không chỉ vì nghĩa vụ cũ bị đảo | Có nghĩa vụ đúng được duyệt và kết quả tiền dư được xử lý |
| Ngân hàng xác nhận trả ra toàn bộ khoản từng nhận | Dòng tiền, phân bổ phụ thuộc và nghĩa vụ liên quan | Có thể, nếu còn thiếu và có căn cứ thu mới | Có bằng chứng tiền ra, số thiếu và chấp thuận thu |
| Ngân hàng xác nhận trả ra một phần | Chỉ điều chỉnh phần nguồn bị giảm và các phân bổ tương ứng | Có thể thu phần còn thiếu, không tự thu lại toàn bộ | Kiểm tra phần đã đảo trước và tiền khác có thể bù |
| Chỉ có thông báo nghi ngờ trả tiền, chưa có kết quả cuối | Hồ sơ tra soát và các kiểm soát chờ xác minh | Chưa quyết định thu lại | Có người theo dõi, mốc xem lại và cảnh báo phù hợp |
| Tiền đúng nhưng khách đã thanh toán thay thế qua kênh khác | Đối chiếu cả nguồn cũ và nguồn mới, phân bổ/giữ tiền dư | Không thu tiếp phần đã được bù | Kiểm tra cạnh tranh giữa kênh và chỉ dẫn cho tiền dư |
| Đảo đã gửi nhưng chưa rõ kết quả | Xác minh chính yêu cầu đảo đã gửi | Không tạo chuỗi mới để “chạy lại từ đầu” | Có kết quả từng bước và không đảo vượt số còn hiệu lực |

Bảng là điểm khởi đầu để phân loại, không phải quyền tự động hoàn hoặc thu tiền. Những điều kiện theo hợp đồng, thỏa thuận thanh toán và thẩm quyền nội bộ vẫn phải được kiểm tra trong từng dòng.

## 7. Luồng sửa sai có điểm dừng rõ ràng

### 7.1. Luồng tổng quát

```mermaid
flowchart TD
    A["Phát hiện chênh lệch đối soát"] --> B["Mở hồ sơ sửa sai và giữ bằng chứng"]
    B --> C["Nhận diện giao dịch gốc cùng các điều chỉnh"]
    C --> D{"Đã đủ bằng chứng về nguồn tiền?"}
    D -- Chưa --> E["Tra soát và ngăn xử lý cạnh tranh trong phạm vi cần thiết"]
    E --> C
    D -- Đủ --> F["Phân loại sai tiền hay sai ghi nhận hoặc phân bổ"]
    F --> G["Đánh giá tác động hợp đồng và hồ sơ quyền lợi"]
    G --> H["Lập phương án và phê duyệt đúng thẩm quyền"]
    H --> I["Thực hiện điều chỉnh theo liên kết giao dịch gốc"]
    I --> J{"Kết quả từng bước đã xác định?"}
    J -- Chưa --> K["Tra cứu đúng lệnh đã gửi rồi tiếp tục hoặc xử lý ngoại lệ"]
    K --> J
    J -- Rồi --> L["Tính lại nguồn sẵn sàng và nghĩa vụ còn thiếu"]
    L --> M{"Cần tiền mới và được phép thu?"}
    M -- Không cần --> N["Phân bổ lại nguồn hợp lệ hoặc quản lý phần còn chờ"]
    M -- Có --> O["Thu mới với tham chiếu riêng rồi xác minh kết quả"]
    N --> P["Đối chiếu cuối và thông báo đúng đối tượng"]
    O --> P
    M -- Chưa được phép --> Q["Chờ chỉ dẫn hoặc chấp thuận và nêu rõ phần còn thiếu"]
    Q --> P
    P --> R["Đóng phần đã hoàn tất và giao chủ sở hữu cho việc còn mở"]
```

Không cần giữ toàn bộ hợp đồng ở trạng thái “khóa” nếu chỉ một khoản thu đang tranh chấp. Phạm vi ngăn xử lý cạnh tranh phải đủ để tránh dùng tiền hai lần, đồng thời không gây đình trệ không cần thiết đối với các việc độc lập. BA cần mô tả cụ thể thao tác nào bị chặn, trong bao lâu, ai có thể gỡ và gỡ theo bằng chứng nào.

### 7.2. Đề xuất và phê duyệt không phải thực hiện

Một hồ sơ nên tách ít nhất các kết quả sau:

- Phương án được lập và đang chờ duyệt.
- Phương án được duyệt nhưng chưa gửi bước điều chỉnh.
- Bước điều chỉnh đã gửi, chưa biết kết quả cuối.
- Bước điều chỉnh đã xác nhận thành công, cần bước kế tiếp.
- Đã khớp nguồn tiền và phân bổ nhưng còn việc xem xét hợp đồng.
- Hoàn tất hoặc kết thúc có việc còn mở được bàn giao rõ ràng.

“Đã duyệt thu lại 2 triệu” không được trình bày cho khách là “đã thu thành công 2 triệu”. “Đã đảo phân bổ” không được dùng làm thông báo “đã hoàn vào tài khoản”. Nội dung thông báo phải phản ánh đúng lớp và kết quả thực tế.

### 7.3. Khi một nửa phương án đã thực hiện

Giả sử đã đảo phân bổ sai sang B nhưng bước phân bổ lại A thất bại. Không khôi phục phân bổ sai B chỉ để che trạng thái dở dang, trừ khi có một phương án bù trừ riêng được duyệt và còn hợp lệ. Trước hết phải xác định nguồn tiền hiện ở trạng thái chưa phân bổ, giữ cho hồ sơ sửa sai nào và đã có tác động gì đến B.

Người tiếp quản phải nhìn thấy rằng tiền vẫn ở doanh nghiệp, A chưa được phân bổ đủ và không cần đòi khách chuyển lần nữa. Trường hợp này là “sửa sai chưa hoàn tất”, không phải “khách chưa trả tiền”.

Nếu bước điều chỉnh tiền ra đã thành công nhưng cập nhật phân bổ mất phản hồi, cần tra cứu và khôi phục kết quả ghi nhận dựa trên cùng lần điều chỉnh. Không được vì lỗi cập nhật mà gửi thêm một yêu cầu trả tiền ra thứ hai.

## 8. Liên kết, chống trùng và xử lý thông báo đến trễ

### 8.1. Một chuỗi liên kết cần trả lời được gì?

```text
Hồ sơ sửa sai CS-610
  Nguồn tiền ngân hàng: T-610
  Ghi nhận thu cũ: RC-610
  Phân bổ sai: AL-B-610
  Điều chỉnh phân bổ: RV-B-610 -> AL-B-610
  Ghi nhận đúng thay thế: RC-611 -> RC-610, cùng nguồn T-610
  Phân bổ đúng: AL-A-611 -> RC-611
  Tiền trả ra thực tế: OUT-610-1 -> T-610
  Điều chỉnh tương ứng: RV-A-611-1 -> AL-A-611
  Thu mới nếu cần: T-612 -> phần thiếu của CS-610
```

Đây là mẫu quan hệ nghiệp vụ, không bắt buộc tên trường hoặc cách lưu trữ. Điều quan trọng là phân biệt **thay thế bản ghi** với **tạo nguồn tiền mới**. RC-611 khác mã RC-610 nhưng không làm tiền gốc tăng lên. T-612 là một nguồn tiền mới và chỉ được tính khi có kết quả xác minh tương ứng.

Mỗi điều chỉnh cần chỉ rõ đang giảm tác động của phần nào. Nếu phân bổ gốc 6.000.000 đã được đảo 2.000.000 thì số còn có thể đảo tối đa là 4.000.000, không phải 6.000.000. Hai nhân viên cùng gửi yêu cầu đảo phần còn lại phải được kiểm soát theo số còn hiệu lực tại lúc thực hiện, không chỉ theo ảnh chụp lúc lập đề nghị.

### 8.2. Bốn kiểm soát độc lập

| Rủi ro | Kiểm soát nghiệp vụ cần nêu |
|---|---|
| Nhận một thông báo ngân hàng hai lần | Nhận diện cùng sự kiện nguồn, không cộng tiền lần hai |
| Gửi lại yêu cầu điều chỉnh vì mất phản hồi | Tra cứu theo tham chiếu yêu cầu cũ, cùng ý định không tạo tác động mới |
| Hai hồ sơ sửa sai cùng dùng một khoản tiền | Xác định số còn khả dụng và chủ sở hữu phần giữ cho từng hồ sơ |
| Khách tự đóng trong lúc đang thu tự động | Đối chiếu lại nghĩa vụ và lần thu đang chờ trước khi gửi thêm lệnh |

Không gom bốn kiểm soát vào câu “có chống trùng”. Một thông báo trùng khác với một yêu cầu nghiệp vụ trùng; hai giao dịch thật bằng nhau cũng khác với một giao dịch được báo hai lần.

### 8.3. Thông báo thành công cũ đến sau kết quả đảo

Nếu thông báo thành công của T-610 đến muộn sau khi tiền trả ra OUT-610-1 đã được xác minh, không được ghi đè toàn bộ nguồn trở về “đủ 6 triệu đang sẵn sàng”. Hệ thống phải nhận biết thông báo này phản ánh giao dịch vào đã biết và vẫn giữ biến động ra riêng. Dòng tiền đến trước trong thực tế có thể được biết sau trong hệ thống.

Nếu đối tác gửi kết quả sửa lại thông báo cũ, cần phân biệt bản tin thay thế có căn cứ với bản tin lặp. Việc thay kết luận phải lưu nguồn, thời điểm và tác động mới; không âm thầm xóa dấu vết kết luận trước.

### 8.4. Mất phản hồi của lần thu mới

Sau khi T-612 được gửi, có ba nhóm kết quả:

1. **Thành công được xác minh:** ghi nhận nguồn mới và phân bổ theo phương án còn hợp lệ.
2. **Thất bại được xác minh:** không có nguồn tiền để phân bổ; giữ phần thiếu và xác định điều kiện cho một lần thử khác.
3. **Chưa xác định:** tra cứu T-612, không lập T-613 chỉ để vượt qua màn hình chờ.

Nếu phải gửi lại truyền tin cho cùng T-612, việc đó không được tạo thêm ý định thu tiền. Nếu thực sự tạo lần thu kinh tế mới sau thất bại cuối, cần tham chiếu riêng và kiểm tra lại số thiếu cùng căn cứ thu tại thời điểm mới.

## 9. Ví dụ hoàn chỉnh: sửa nhầm hợp đồng rồi thu bù phần tiền đã trả ra

### 9.1. Dữ kiện và giả định

Tất cả dữ kiện sau là giả lập, không mô tả sản phẩm của một doanh nghiệp cụ thể. Các nhánh ngoại lệ ở mục 9.6 thay thế một phần ca chính, không cộng dồn với ca chính hoặc với nhau.

| Thành phần | Dữ kiện |
|---|---|
| Bên mua hợp đồng A-101 | Bà Mai |
| Người được bảo hiểm A-101 | Chị Lan |
| Người thụ hưởng được ghi trong hồ sơ A-101 | Anh Minh; không phải người ra lệnh đóng phí trong ca này |
| Hợp đồng B-202 | Của ông Dũng, độc lập với A-101 |
| Nghĩa vụ A-Q4-V1 | Tổng 6.000.000 đồng: phí chính 4.800.000, phí bổ sung 1.200.000 |
| Nguồn T-610 | Bà Mai chuyển 6.000.000 đồng ngày 14/12/2026; doanh nghiệp xác minh đã thực nhận đủ |
| Sai lệch đầu tiên | RC-610 và AL-B-610 gắn toàn bộ 6.000.000 vào nghĩa vụ B-Q4 của B-202 |
| Căn cứ sửa đúng | Kết quả tra soát và chỉ dẫn hợp lệ xác nhận T-610 dành cho A-Q4-V1; B không có quyền sử dụng nguồn này |
| Ngày phát hiện | 15/12/2026; chưa có điều chỉnh nào trước đó |
| Biến động tiếp theo của ca chính | Ngày 16/12, ngân hàng xác minh tiền ra OUT-610-1 là 2.000.000 đồng từ T-610, đã có căn cứ và kết quả cuối |
| Quy tắc điều chỉnh giả lập | Phần phân bổ A bị giảm theo tỷ lệ 80% phí chính, 20% phí bổ sung; quy tắc này đã được phê duyệt cho ca |
| Căn cứ thu bù | Bà Mai chấp thuận một lần thu mới đúng phần thiếu 2.000.000 đồng, không vượt mức đó |
| Phí kênh và điều chỉnh nghĩa vụ | Đều bằng 0 trong ca |

Không suy diễn lý do pháp lý ngân hàng được trả ra 2.000.000 chỉ từ một bản tin. Đề bài **cho sẵn rằng căn cứ và kết quả tiền ra đã được xác minh** để học phần xử lý tiếp theo. Nếu ngoài thực tế chưa rõ căn cứ, phải tra soát, chưa được chuyển thẳng sang đòi khách nộp lại.

### 9.2. Chụp trạng thái sai mà không hợp thức hóa nó

Tại thời điểm phát hiện, nguồn thật chỉ có 6.000.000 đồng. Nghĩa vụ A chưa có phân bổ từ T-610, còn B đang được ghi nhận dùng sai toàn bộ nguồn. Đây là sai đích, không phải doanh nghiệp thiếu 6.000.000 đồng tiền mặt.

Phương án CS-610 cần:

1. Giữ bằng chứng về RC-610 và AL-B-610.
2. Xác định các thông báo đã gửi B và các xử lý tự động nào đã dựa vào AL-B-610.
3. Duyệt đảo AL-B-610 đúng 6.000.000, sau khi kiểm tra số còn hiệu lực.
4. Giải phóng tiền về nguồn chờ cho phương án sửa, không hoàn ra ngoài.
5. Điều chỉnh ghi nhận thu, lập RC-611 đúng A và liên kết bản thay thế cùng nguồn T-610.
6. Phân bổ AL-A-611 cho A-Q4-V1: 4.800.000 phí chính và 1.200.000 phí bổ sung.
7. Xem xét, điều chỉnh các thông báo sai cho A và B; không đòi B một khoản “thu lại” chỉ do lỗi phân bổ.

B vẫn có nghĩa vụ riêng cần được xác định theo nguồn hợp lệ của B. Tuy nhiên, việc phát hiện B mất một phân bổ không thuộc về B không phải căn cứ cho nhân viên tự động kết luận ông Dũng cố tình chậm phí. Cần kiểm tra các khoản B đã đóng và lịch sử thông báo trước khi thực hiện bước tiếp theo.

### 9.3. Sổ đối chiếu nguồn tiền của ca chính

Đơn vị: đồng. Cột “đã trả ra” là kết quả đã xác minh, không bao gồm yêu cầu đang chờ. Mỗi dòng là ảnh chụp sau một bước đã xác nhận.

| Mốc | Tiền gốc thực nhận cộng dồn | Phân bổ B còn hiệu lực | Phân bổ A còn hiệu lực | Chưa phân bổ | Đã trả ra |
|---|---:|---:|---:|---:|---:|
| Phát hiện sai | 6.000.000 | 6.000.000 | 0 | 0 | 0 |
| Đảo AL-B-610 xong | 6.000.000 | 0 | 0 | 6.000.000 | 0 |
| Ghi nhận và phân bổ lại A xong | 6.000.000 | 0 | 6.000.000 | 0 | 0 |
| OUT-610-1 và điều chỉnh A đã hoàn tất | 6.000.000 | 0 | 4.000.000 | 0 | 2.000.000 |
| Thu mới T-612 thành công, chưa phân bổ | 8.000.000 | 0 | 4.000.000 | 2.000.000 | 2.000.000 |
| Phân bổ T-612 xong | 8.000.000 | 0 | 6.000.000 | 0 | 2.000.000 |

Mỗi dòng đều thỏa mãn tiền gốc thực nhận bằng tổng bốn cột bên phải. Việc lập RC-611 không làm cột tiền gốc từ 6.000.000 tăng lên 12.000.000, vì đó vẫn là cùng T-610. Chỉ khi T-612 thực sự thành công, tổng tiền gốc mới tăng thêm 2.000.000.

Dòng OUT-610-1 trong bảng là **sau khi cả tiền ra và điều chỉnh phân bổ đã được xác nhận**. Nếu mới biết tiền ra mà chưa cập nhật phân bổ, hệ thống đang có sai lệch cần xử lý, không được báo bảng đã cân bằng hoặc sửa số nguồn để che chênh lệch.

### 9.4. Tính đúng phần thiếu và khoản thu bù

Theo quy tắc 80/20 đã cho, 2.000.000 bị giảm tương ứng:

- Phí chính giảm 1.600.000, từ 4.800.000 còn 3.200.000.
- Phí bổ sung giảm 400.000, từ 1.200.000 còn 800.000.
- Phần thiếu của A-Q4-V1 là 1.600.000 + 400.000 = **2.000.000 đồng**.

Không thu lại 6.000.000 vì 4.000.000 từ T-610 vẫn còn được sử dụng hợp lệ. Không trừ 2.000.000 hai lần bằng cách vừa giảm nguồn ròng còn 4.000.000, vừa coi khoản tiền ra là một nghĩa vụ bổ sung nữa.

Sau khi T-612 thành công và được phân bổ 1.600.000 vào phí chính, 400.000 vào phí bổ sung:

| Cấu phần A-Q4-V1 | Nghĩa vụ | Từ T-610 còn hiệu lực | Từ T-612 | Còn thiếu |
|---|---:|---:|---:|---:|
| Phí chính | 4.800.000 | 3.200.000 | 1.600.000 | 0 |
| Phí bổ sung | 1.200.000 | 800.000 | 400.000 | 0 |
| Tổng | 6.000.000 | 4.000.000 | 2.000.000 | 0 |

Bảng xác nhận nghĩa vụ tiền ở phiên bản được xét đã đủ. Nó chưa phải kết luận bao trùm về việc mọi quyền lợi bảo hiểm ở mọi thời điểm đều có hiệu lực. Các vấn đề về mốc hiệu lực hoặc sự kiện phát sinh giữa các bước được bàn giao riêng.

### 9.5. Ba quyết định thiết kế và lý do

**Quyết định 1: cùng nguồn tiền dù thay chứng từ.** RC-611 thay thông tin sai của RC-610 nhưng giữ liên kết T-610. Lý do là khách chỉ chuyển một lần trong giai đoạn đầu; đổi mã nội bộ không được tạo thêm tiền hoặc một lần đóng phí không có thật. Nếu bỏ liên kết này, báo cáo có thể đếm gấp đôi doanh số thu và người vận hành có thể hoàn sai hai lần.

**Quyết định 2: giữ phần tiền đã giải phóng cho đúng hồ sơ sửa sai.** Trong khoảng AL-B-610 đã đảo nhưng AL-A-611 chưa thành công, 6.000.000 được đánh dấu đang dành cho CS-610. Lý do là tránh một yêu cầu hoàn khác chi mất nguồn trước khi sửa xong. Phần giữ chỉ hạn chế quyền sử dụng, không được cộng thành một tài sản thứ hai hoặc giữ vô thời hạn không có người phụ trách.

**Quyết định 3: lần thu mới có tham chiếu riêng và giới hạn 2.000.000.** T-612 liên kết phần thiếu sau OUT-610-1, không “mở lại” T-610 như một lần thu mới. Lý do là phân biệt giao dịch lịch sử với lần chấp thuận mới, tra cứu được khi mất phản hồi và ngăn người vận hành vô tình thu toàn bộ kỳ phí lần nữa.

### 9.6. Các ngoại lệ độc lập của ca

**Ngoại lệ A, tiền gốc chưa hề bị trả ra:** dừng ca sau khi phân bổ lại đúng A. A đã đủ 6.000.000, không có phần thiếu để thu bù. Chỉ thực hiện sửa chứng từ, thông báo và tác động hợp đồng cần thiết.

**Ngoại lệ B, mới có yêu cầu trả ra 2.000.000, kết quả chưa rõ:** chưa dùng dòng “đã trả ra 2.000.000” trong bảng. Quản lý phần nguồn đang có ràng buộc, tra soát kết quả và chưa kích hoạt một khoản thu mới chỉ vì lệnh trả đã gửi.

**Ngoại lệ C, T-612 mất phản hồi:** giữ tham chiếu T-612 và tra cứu. Không tạo thêm một khoản thu 2.000.000 độc lập. Nếu sau đó xác minh thành công, tiếp tục phân bổ đúng một lần; nếu thất bại cuối, xác định lại điều kiện cho lần tiếp theo.

**Ngoại lệ D, bà Mai đã tự chuyển 2.000.000 qua kênh khác trước khi T-612 được gửi:** xác minh nguồn mới và phần nghĩa vụ đã được bù; không gửi T-612 nữa nếu không còn thiếu. Nếu T-612 đã gửi, cần phối hợp kiểm tra khả năng dừng theo kênh và xử lý kết quả thực tế; không hứa hủy chắc chắn khi chưa có xác nhận.

**Ngoại lệ E, bà Mai chỉ đồng ý thu 1.500.000:** không thực hiện 2.000.000. Nếu thu và phân bổ hợp lệ 1.500.000 theo quy tắc ca, phần còn thiếu tổng là 500.000; quản lý tiếp, không báo đã hoàn thành nghĩa vụ.

**Ngoại lệ F, có hồ sơ quyền lợi đang xử lý:** gắn CS-610 với hồ sơ đó và chuyển người có thẩm quyền xem xét bằng chứng theo thời điểm. Không dùng một cờ đảo thu để tự động từ chối, cũng không bỏ qua sai lệch chỉ để tiếp tục chi.

## 10. Không biến sửa thu thành sửa tùy tiện hợp đồng và quyền lợi

### 10.1. Dùng phiên bản đúng tại ngày sự kiện

Giả sử A-101 có phiên bản điều khoản V3 hiệu lực từ 01/12 và V4 hiệu lực từ 17/12. Một sự kiện xảy ra ngày 15/12 phải được xác định phạm vi theo phiên bản áp dụng tại ngày 15/12, không lấy V4 chỉ vì hồ sơ được mở sau ngày 17/12. Ngoài điều khoản, cần kiểm tra phụ lục, thời điểm áp dụng, đối tượng được bảo hiểm và các điều kiện liên quan trong hồ sơ thật.

Các mốc phát hiện, đảo phân bổ, xác minh tiền ra và thu bù đều phải được giữ. Người đánh giá cần biết sự kiện nằm trước hay sau từng mốc có ý nghĩa, nguyên nhân sai sót là gì và kết luận sửa sai đã được ai duyệt. Không suy ra rằng một khoản thu bù sau sự kiện đương nhiên tạo bảo hiểm hồi tố, cũng không suy ra rằng một lỗi ghi nhận được phát hiện sau sự kiện đương nhiên loại bỏ bảo hiểm trước đó.

### 10.2. Không áp một quy tắc gia hạn cho mọi khoản thu

Điều 37 Luật Kinh doanh bảo hiểm có quy định về đóng phí bảo hiểm nhân thọ; thời gian gia hạn 60 ngày ở khoản 2 gắn với trường hợp đã đóng một hoặc một số kỳ và không thể đóng các khoản phí tiếp theo. Không lấy điều này làm quy tắc chung cho mọi sản phẩm, phí đầu tiên hoặc mọi lỗi đối soát. [Luật Kinh doanh bảo hiểm, Điều 37](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=21).

Đặc tả sửa sai phải nêu rõ: phần nào chỉ cập nhật dữ liệu tiền; phần nào cần xem xét theo điều khoản; phần nào yêu cầu người có thẩm quyền ra quyết định. Nếu đã có một quyết định hiệu lực hoặc thông báo gửi khách, kết luận mới phải liên kết bản cũ và giải thích thay đổi, không xóa để làm như chưa từng xảy ra.

### 10.3. Hồ sơ bổ sung, trùng và hạn mức dùng chung

Đảo một giao dịch thu phí không phải thao tác đảo tiền đã trả cho hồ sơ quyền lợi. Hai luồng có thể liên quan nhưng cần thẩm quyền, điều kiện và lịch sử riêng.

Ví dụ độc lập để nhận diện tác động: phiên bản áp dụng cho một người được bảo hiểm có hạn mức năm dùng chung 20.000.000 đồng; mức khấu trừ giả lập 1.000.000 cho mỗi sự kiện. Hồ sơ C1 của sự kiện E1 có chi phí hợp lệ 12.000.000, đã chi 11.000.000, còn hạn mức 9.000.000. Khi xuất hiện điều chỉnh thu phí:

- Một bản nộp lại đúng C1 không tạo một hồ sơ chi độc lập và không tiêu thêm hạn mức.
- Hồ sơ bổ sung thật cho E1 thêm 2.000.000 chi phí hợp lệ được gắn cùng sự kiện. Nếu được duyệt theo quy tắc giả lập, tổng sau khấu trừ là 13.000.000; phần tăng tối đa của E1 là 2.000.000, không trừ khấu trừ lần hai. Sau phần tăng đã chi, hạn mức còn 7.000.000.
- Một sự kiện E2 độc lập sau đó có chi phí hợp lệ 13.000.000, số theo công thức sau khấu trừ là 12.000.000 nhưng tối đa chỉ còn 7.000.000 nếu không có biến động hạn mức khác.

Các con số chỉ minh họa việc truy vết, không kết luận có được chi trong lúc tranh chấp phí hay không. Quyết định ấy cần hồ sơ hợp đồng và người có thẩm quyền. Điểm kiểm soát là **không tự đưa hạn mức về 20.000.000 vì thu phí bị đảo**, không xóa 11.000.000 đã chi và không cho hai hồ sơ cùng giữ 9.000.000 như thể mỗi hồ sơ có một hạn mức riêng.

Nếu một khoản quyền lợi đang giữ chỗ nhưng chưa chi, phân biệt phần đã sử dụng với phần đang giữ. Khi cần giải phóng hoặc thay đổi giữ chỗ, xác định đúng hồ sơ, lý do và quyền phê duyệt; không giải phóng toàn bộ năm chỉ bằng trạng thái giao dịch phí.

## 11. Chứng từ, kỳ đã khóa và gói bàn giao

### 11.1. Chứng từ cũ phải giải thích được

Khi RC-610 đã được gửi cho một người, việc tạo RC-611 không đủ. Cần xác định ai được nhận thông báo điều chỉnh, thông báo cũ còn được sử dụng vào việc gì và đường dẫn tra cứu bản thay thế. Tùy loại chứng từ và quy định áp dụng, cách hủy, điều chỉnh hoặc thay thế cần được bộ phận chuyên trách xác nhận; BA không tự dùng một nút “xóa” cho mọi loại chứng từ.

Nội dung với bà Mai cần phân biệt: khoản đã nhận ngày 14/12, việc gắn nhầm đã được sửa, biến động 2.000.000 đã xác minh và số đề nghị bổ sung được chấp thuận. Nội dung với ông Dũng không được tiết lộ dữ liệu thanh toán không cần thiết của bà Mai. Người thụ hưởng Minh không tự động nhận toàn bộ lịch sử tài khoản của Mai chỉ vì có tên trong hợp đồng.

### 11.2. Giao dịch thuộc kỳ đã khóa

Nếu phát hiện sai sau khi kỳ báo cáo đã khóa, không tự sửa ngày hoặc ghi đè số của kỳ cũ để đưa báo cáo về trạng thái mong muốn. Kế toán xác định cách ghi nhận điều chỉnh và kỳ liên quan; quản lý hợp đồng xác định riêng ảnh hưởng nghiệp vụ theo mốc áp dụng có căn cứ.

Một hồ sơ có thể có ngày phát hiện hiện tại, ngày ghi nhận điều chỉnh hiện tại và giao dịch gốc ở kỳ trước. Các mốc này cần đồng thời tồn tại. Không bắt một trường ngày gánh cả ba ý nghĩa vì sẽ mất khả năng giải thích báo cáo và tranh chấp.

### 11.3. Mẫu gói bàn giao cho CS-610

```text
Hồ sơ: CS-610; chủ sở hữu vận hành: nhóm đối soát được phân công
Nguyên nhân đã xác minh: T-610 gắn nhầm hợp đồng; sau đó có OUT-610-1 thực tế
Nguồn tiền: T-610 = 6.000.000 vào; OUT-610-1 = 2.000.000 ra
Sửa đích: AL-B-610 được đảo; RC-611/AL-A-611 gắn A-Q4-V1
Thu mới: T-612 = 2.000.000, chấp thuận riêng của người trả tiền
Phân bổ cuối của A: phí chính 4.800.000; phí bổ sung 1.200.000
Tiền gốc toàn chuỗi: 8.000.000 = phân bổ 6.000.000 + đã trả ra 2.000.000
Chứng từ: liên kết bản cũ, bản điều chỉnh và bản hiện hành
Hợp đồng: danh sách quyết định cần xem xét lại, người phụ trách và kết quả
Quyền lợi: mã hồ sơ liên quan, phiên bản tại sự kiện, hạn mức/giữ chỗ cần đối chiếu
Thông báo: đúng người nhận, nội dung, kênh và bằng chứng gửi
Việc còn mở: ghi rõ từng việc; không ghi chung 'đã xong' nếu còn chờ quyết định
```

Đóng phần điều chỉnh tiền không được che phần hợp đồng còn chờ duyệt. Có thể đóng một bước đã hoàn tất và chuyển việc còn lại cho chủ sở hữu rõ ràng, miễn người đọc thấy chính xác còn gì chưa được giải quyết.

## 12. Quy tắc nghiệp vụ và tiêu chí nghiệm thu minh họa

### 12.1. Quy tắc cần được người có thẩm quyền xác nhận

- **BR1, đúng lớp:** chỉ thực hiện loại điều chỉnh phù hợp với sai lệch đã xác minh; sai phân bổ không tự tạo lệnh tiền ra.
- **BR2, truy vết:** mọi điều chỉnh gắn giao dịch hoặc phân bổ gốc, phạm vi tiền, lý do và người duyệt.
- **BR3, không vượt nguồn:** tổng phân bổ còn hiệu lực và tiền trả ra không vượt nguồn thật sau khi xét phần chờ, các điều chỉnh đã biết và kết quả liên quan.
- **BR4, không đảo vượt:** số điều chỉnh mới không vượt phần tác động gốc còn hiệu lực tại thời điểm thực hiện.
- **BR5, thu mới có căn cứ:** chỉ thu phần thiếu còn phải bổ sung, trong giới hạn yêu cầu/ủy quyền hợp lệ và không có lần thu trùng đang bất định.
- **BR6, không sửa lịch sử:** bản gốc và các kết luận trước vẫn truy xuất được; bản thay thế phải có liên kết.
- **BR7, tách hợp đồng:** thay đổi nguồn hoặc nghĩa vụ không tự kết luận hiệu lực và quyền lợi ngoài quy tắc được duyệt.
- **BR8, kiểm soát đồng thời:** hai yêu cầu không được sử dụng cùng một phần nguồn hoặc hoàn cùng phần tiền hai lần.

### 12.2. Tiêu chí chấp nhận theo tình huống

**AC1, sửa nhầm mà tiền vẫn đủ**

- Given: T-610 thực nhận 6.000.000, AL-B-610 sai đích, chưa có tiền trả ra.
- When: phương án sửa đích được duyệt và thực hiện xong.
- Then: B không còn phân bổ từ T-610; A có đúng 6.000.000; tổng nguồn vẫn 6.000.000; không tạo lệnh thu mới.

**AC2, nhận biết cùng nguồn qua hai chứng từ**

- Given: RC-610 được thay bởi RC-611, cùng tham chiếu T-610.
- When: lập báo cáo nguồn tiền của CS-610.
- Then: chỉ tính một khoản gốc 6.000.000 trước lần thu T-612, giữ đường truy xuất cả hai chứng từ.

**AC3, đảo một phần đã xác minh**

- Given: A đã phân bổ 6.000.000; OUT-610-1 thực tế 2.000.000; quy tắc 80/20 đúng như ca.
- When: điều chỉnh tương ứng được xác nhận.
- Then: A còn phí chính 3.200.000 và phí bổ sung 800.000; phần thiếu tổng 2.000.000; không tự tăng nghĩa vụ gốc lên 8.000.000.

**AC4, kết quả tiền ra chưa rõ**

- Given: mới gửi yêu cầu tiền ra, chưa xác minh thành công hoặc thất bại.
- When: nhân viên mở đề nghị thu lại.
- Then: thể hiện kết quả chưa xác định và điều kiện tra soát còn thiếu; không tự tạo lệnh thu bù vì yêu cầu tiền ra đã gửi.

**AC5, mất phản hồi thu mới**

- Given: T-612 đã gửi cho phần thiếu 2.000.000, phản hồi chưa đến.
- When: cùng người hoặc người khác bấm tiếp tục xử lý.
- Then: tra cứu đúng T-612; không tạo một khoản thu kinh tế mới trùng phần đang chờ.

**AC6, khách tự đóng trước lệnh mới**

- Given: phần thiếu 2.000.000 đã được một nguồn khác xác minh và phân bổ đủ trước khi gửi T-612.
- When: quy trình chuẩn bị gửi T-612.
- Then: kiểm tra lại phần thiếu và không gửi lệnh thừa; lưu lý do kết thúc đề nghị thu cũ.

**AC7, điều chỉnh đồng thời**

- Given: phân bổ gốc còn hiệu lực 4.000.000; hai yêu cầu khác nhau cùng xin đảo 3.000.000.
- When: một yêu cầu đã được xác nhận trước.
- Then: yêu cầu kia không được tiếp tục đảo 3.000.000 theo ảnh chụp cũ; phải đánh giá lại phần còn tối đa 1.000.000.

**AC8, thông báo thành công cũ đến muộn**

- Given: T-610 đã biết và OUT-610-1 đã xác minh; sau đó nhận lại thông báo thành công cũ của T-610.
- When: xử lý thông báo đó.
- Then: không tăng tiền gốc lần hai, không xóa tiền ra và không khôi phục phân bổ đã điều chỉnh chỉ vì thứ tự nhận bản tin.

**AC9, hồ sơ quyền lợi và phiên bản**

- Given: có sự kiện ngày 15/12, V3 áp dụng tại sự kiện và V4 từ 17/12; CS-610 phát sinh thay đổi liên quan.
- When: bàn giao đánh giá quyền lợi.
- Then: giữ mốc sự kiện và hồ sơ phiên bản đúng; không tự đổi sang V4, không tự từ chối hoặc phục hồi toàn bộ hạn mức.

**AC10, chấp thuận thấp hơn phần thiếu**

- Given: thiếu 2.000.000 nhưng người trả tiền chỉ chấp thuận một lần thu 1.500.000.
- When: thực hiện và xác minh thành công lần thu được phép.
- Then: không thu quá 1.500.000; sau phân bổ hợp lệ vẫn thể hiện thiếu 500.000, không gắn trạng thái đã đủ.

## 13. Lỗi thường gặp và cách sửa

| Lỗi phân tích hoặc xử lý | Hậu quả cụ thể | Cách sửa trong đặc tả |
|---|---|---|
| Coi đảo phân bổ là tiền đã hoàn ra | Thu lại 6 triệu dù doanh nghiệp vẫn giữ đủ tiền của Mai | Tách lớp tiền, chứng từ, phân bổ; kiểm tra nguồn còn sẵn sàng trước đề nghị thu |
| Đếm RC-610 và RC-611 thành hai nguồn | Báo nhận 12 triệu từ một giao dịch 6 triệu | Liên kết thay thế cùng T-610 và báo cáo theo nguồn thật |
| Đảo toàn bộ khi chỉ mất một phần | Làm A thiếu 6 triệu thay vì 2 triệu | Xác định số còn hiệu lực và phần bị giảm theo quy tắc đã duyệt |
| Xóa chứng từ cũ để khỏi hiển thị sai | Không giải thích được thông báo khách đã nhận | Giữ lịch sử và trạng thái thay thế, chỉ rõ bản hiện hành |
| Bấm thu thêm vì mất phản hồi | Khách bị trích 2 triệu nhiều lần | Tra cứu tham chiếu lần đã gửi và quản lý kết quả chưa xác định |
| Đảo lại theo ảnh chụp trước khi người khác xử lý | Tổng đảo vượt phân bổ gốc | Kiểm tra phần còn hiệu lực ngay khi thực hiện và xử lý xung đột |
| Dùng tiền đang giữ cho yêu cầu hoàn khác | Phương án phân bổ lại A không còn nguồn | Mô tả phần giữ, chủ sở hữu và điều kiện giải phóng theo từng nguồn |
| Trộn tiền ròng với tiền gốc trước hoàn | Tính thiếu hoặc dư thêm 2 triệu không có thật | Chọn một quy ước đối chiếu và thể hiện tiền ra đúng một lần |
| Đổi ngày thu mới thành ngày thu cũ | Che khoảng trống và sai lệch thời điểm hợp đồng | Giữ mốc giao dịch, nhận biết và điều chỉnh; lập kết luận sửa sai riêng |
| Dùng cờ thiếu phí để từ chối quyền lợi ngay | Bỏ qua nguyên nhân lỗi, điều khoản và thời điểm sự kiện | Bàn giao hồ sơ theo phiên bản, thẩm quyền và bằng chứng; tách quyết định |
| Reset hạn mức năm khi đảo thu | Các hồ sơ sau được chi lại phần đã sử dụng | Giữ lịch sử quyền lợi và kiểm soát hạn mức/giữ chỗ độc lập với thu phí |
| Gửi toàn bộ lịch sử thanh toán cho người thụ hưởng | Lộ thông tin không cần thiết của người trả tiền | Xác minh vai trò, quyền nhận và phạm vi nội dung từng thông báo |

## 14. Bài thực hành

Các bài dưới đây độc lập. Không chuyển số tiền, quy tắc hoặc kết quả của bài trước sang bài sau.

### Bài 1. Đảo sai đích có cần thu tiền lại?

Một nguồn ngân hàng S1 đã xác minh thực nhận 9.000.000 đồng. Hệ thống gắn S1 sang hợp đồng B, trong khi chỉ dẫn hợp lệ cho hợp đồng A. Nguồn chưa bị hoàn hoặc dùng cho việc khác. Nghĩa vụ của A là 9.000.000 và chưa có nguồn nào khác.

Hãy nêu thứ tự sửa, tổng tiền gốc sau sửa và số tiền mới cần thu. Bằng chứng hoặc kiểm soát nào không được bỏ qua đối với B?

<details>
<summary>Tự đối chiếu bài 1</summary>

Giữ bằng chứng nguồn S1, ghi nhận và phân bổ sai; kiểm tra số còn hiệu lực và chỉ dẫn; duyệt phương án; đảo phân bổ sai ở B rồi ghi nhận/phân bổ đúng A từ cùng S1. Nếu việc sửa chứng từ cần bản thay thế thì giữ liên kết bản cũ.

Tổng tiền gốc vẫn **9.000.000**, A được phân bổ 9.000.000 và số tiền mới cần thu là **0**. Phải kiểm tra các thông báo hoặc quyết định đã dựa vào phân bổ sai của B, đối chiếu nguồn thật của B và giao người xử lý tác động, không tự kết luận B cố tình chậm phí.

</details>

### Bài 2. Trả ra một phần và thu bù

Nghĩa vụ của A ở phiên bản X1 là 8.000.000 đồng. Nguồn S2 có thực nhận gốc 8.000.000 và đã phân bổ đủ. Sau đó xác minh có 3.000.000 đã trả ra hợp lệ từ S2; điều chỉnh phân bổ tương ứng đã hoàn tất. Không có nguồn khác, tiền chờ hoặc giảm nghĩa vụ. Người trả tiền chấp thuận thu mới đúng phần thiếu. Lần thu S3 đã xác minh thành công và phân bổ đủ.

Tính phần thiếu trước S3, số thu S3 và phương trình tiền gốc toàn chuỗi sau cùng. Vì sao không thu lại 8.000.000?

<details>
<summary>Tự đối chiếu bài 2</summary>

Sau điều chỉnh, phân bổ từ S2 còn **5.000.000**, nghĩa vụ thiếu **3.000.000**. S3 được thu và phân bổ đúng **3.000.000** theo căn cứ đã cho.

Tổng tiền gốc hai nguồn là **11.000.000 = 8.000.000 phân bổ còn hiệu lực + 0 chưa phân bổ + 3.000.000 đã trả ra**. Không thu lại 8.000.000 vì 5.000.000 từ nguồn gốc vẫn còn hợp lệ; đảo một phần không làm mất phần này. Không cộng số 3.000.000 đã trả ra thành một nghĩa vụ phí mới ngoài nghĩa vụ 8.000.000.

</details>

### Bài 3. Thu mới chưa rõ kết quả và khách chuyển thêm

A còn thiếu 2.400.000 đồng. Lệnh thu S4 đúng số này đã được gửi nhưng chưa có kết quả cuối. Trong lúc tra cứu, khách tự chuyển S5 = 2.400.000, nguồn S5 đã được xác minh. Không có điều kiện cho phép tự động coi một trong hai nguồn là thất bại. Nếu cả S4 và S5 cùng thành công thì nghĩa vụ vẫn chỉ là 2.400.000.

Đề xuất cách xử lý ngay và cách đối chiếu khi sau đó xác minh cả hai thành công. Có được gửi S6 để “thử lại cho chắc” không?

<details>
<summary>Tự đối chiếu bài 3</summary>

Không gửi S6. Giữ tham chiếu S4, tra soát kết quả và đối chiếu nguồn S5. Kiểm tra phương án ngăn thu thừa theo khả năng thực tế của kênh, nhưng không hứa S4 đã hủy nếu chưa có xác nhận. Việc phân bổ S5 và giữ theo dõi S4 phải nằm trong cùng bức tranh nghĩa vụ để không dùng một phần thiếu hai lần.

Khi cả hai nguồn thành công, tổng thực nhận là **4.800.000**, tối đa phân bổ cho nghĩa vụ đã cho là **2.400.000**, còn **2.400.000** cần quản lý theo chỉ dẫn và thẩm quyền phù hợp. Không tự tạo kỳ phí mới hoặc hoàn sang tài khoản tùy ý. Hồ sơ chỉ được coi là đã giải quyết tiền dư khi có kết quả của phương án được phép, không chỉ khi đã tạo yêu cầu xử lý.

</details>

### Bài 4. Hai yêu cầu đảo cùng một phân bổ

Phân bổ L1 gốc 10.000.000 đồng đã có một điều chỉnh được xác nhận là 4.000.000. Hai hồ sơ H1 và H2 sau đó cùng đọc số còn lại 6.000.000. H1 xin đảo 5.000.000 và thực hiện thành công trước; H2 vẫn đang xin đảo 3.000.000 theo dữ liệu cũ.

Tính số còn hiệu lực trước H1 và sau H1. H2 được thực hiện nguyên đề nghị không? Cần lưu gì để người tiếp quản không hiểu nhầm là mất tiền?

<details>
<summary>Tự đối chiếu bài 4</summary>

Trước H1, phần còn hiệu lực là **10.000.000 − 4.000.000 = 6.000.000**. Sau H1 là **1.000.000**. H2 không được đảo 3.000.000 theo dữ liệu cũ; phải đánh giá lại lý do và phương án, số có thể đảo tiếp không vượt **1.000.000**.

Lưu liên kết L1 với từng điều chỉnh đã xác nhận, số tiền, tham chiếu, thời điểm, kết quả và phần nguồn sau giải phóng. Đảo phân bổ không chứng minh tiền ra; người tiếp quản cần biết tiền đang chưa phân bổ, đã được dùng lại hay đã có biến động ngoài. Không gộp mọi trạng thái thành “đã hủy L1”.

</details>

### Bài 5. Sự kiện bảo hiểm và hạn mức không biến mất cùng giao dịch phí

Phiên bản P1 áp dụng tại sự kiện E1 có hạn mức năm chung 18.000.000 đồng, khấu trừ 500.000 cho mỗi sự kiện. C1 của E1 có chi phí hợp lệ 7.500.000 và đã chi 7.000.000. Sau đó phát hiện một ghi nhận thu bị trùng, nhưng nguồn thu thật vẫn đủ và không có tiền trả ra. Khách gửi bản sao C1, đồng thời bổ sung chi phí hợp lệ thật 1.000.000 cho E1. Giả định người có thẩm quyền đã xác nhận phạm vi bảo hiểm và chấp thuận cách tính theo P1; không có biến động hạn mức khác.

Tính phần chi thêm cho bổ sung thật và hạn mức còn lại sau đó. Bản sao C1 xử lý thế nào? Việc sửa ghi nhận thu trùng có cho phép đưa hạn mức về 18.000.000 không?

<details>
<summary>Tự đối chiếu bài 5</summary>

Tổng chi phí E1 sau bổ sung là **8.500.000**, sau khấu trừ một lần 500.000 là **8.000.000**. C1 đã chi 7.000.000 nên phần tăng là **1.000.000**. Sau khi phần tăng đã chi, tổng dùng hạn mức là **8.000.000**, còn **10.000.000**.

Bản sao C1 liên kết hồ sơ đã có, không tạo lần chi hoặc giữ hạn mức độc lập. Bổ sung thật phải kiểm tra đúng sự kiện và chứng từ, không áp khấu trừ lần hai chỉ vì có thêm mã tài liệu. Sửa ghi nhận thu trùng không đảo khoản quyền lợi đã chi và không reset hạn mức năm. Kết quả này dựa trên giả định phạm vi đã được người có thẩm quyền xác nhận; thiếu giả định ấy thì còn phải đánh giá hợp đồng, không suy từ việc thu đủ.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao đảo một phân bổ 6.000.000 có thể dẫn tới số tiền cần thu mới bằng 0?
2. Trong ca chính, RC-611 khác RC-610 nhưng vì sao tổng tiền gốc không tăng thêm 6.000.000?
3. Trước khi thu bù, phải phân biệt thế nào giữa tiền đã trả ra và yêu cầu trả ra chưa rõ kết quả?
4. Nếu một lệnh thu mới mất phản hồi, vì sao không được tự tạo lệnh thu kinh tế khác cho cùng phần thiếu?
5. Ba mốc giao dịch tiền, nhận biết thông tin và ghi nhận điều chỉnh giúp giải thích vấn đề gì?
6. Vì sao cần kiểm tra lại số còn hiệu lực ngay lúc thực hiện một đề nghị đảo đã được duyệt?
7. Sửa giao dịch phí ảnh hưởng thế nào đến phiên bản dùng để xét một sự kiện bảo hiểm đã xảy ra?
8. Vì sao hồ sơ trùng, hồ sơ bổ sung thật và hồ sơ khác cùng hạn mức phải được nhận diện riêng?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Nếu tiền thật vẫn còn đủ và chỉ sai đích phân bổ thì giải phóng nguồn rồi dùng lại đúng đích, không cần khách trả thêm.
2. Hai chứng từ cùng mô tả một nguồn T-610; bản thay thế không phải giao dịch ngân hàng mới.
3. Chỉ tiền ra đã xác minh mới là biến động đã hoàn tất; yêu cầu đang chờ cần quản lý ràng buộc và tra soát, chưa được xem như tiền đã mất để thu bù tự động.
4. Lệnh trước có thể đã trích tiền thành công; cần tra cứu tham chiếu và kết quả trước khi quyết định một lần kinh tế mới.
5. Chúng phân biệt tiền đến khi nào, doanh nghiệp biết khi nào và sửa khi nào; tránh đổi ngày để che lỗi hoặc kết luận sai về khoảng thời gian hợp đồng.
6. Một yêu cầu khác có thể đã điều chỉnh phần đó; duyệt theo ảnh chụp cũ không tạo thêm quyền đảo vượt nguồn.
7. Vẫn xác định phiên bản áp dụng tại ngày sự kiện và xem xét tác động bằng chứng, không lấy phiên bản mới nhất hay trạng thái phí hiện tại thay cho toàn bộ hồ sơ lịch sử.
8. Bản trùng không tạo chi mới; bổ sung thật thay đổi hồ sơ đúng sự kiện; hồ sơ khác có thể cạnh tranh cùng số còn lại. Nhầm ba loại sẽ chi trùng, khấu trừ lặp hoặc vượt hạn mức.

</details>

## 16. Checklist nghiệm thu đặc tả

- [ ] Đã phân loại rõ sai dòng tiền, ghi nhận thu, phân bổ hay nghĩa vụ.
- [ ] Có tham chiếu nguồn tiền đủ để phân biệt trùng thông báo với hai giao dịch thật.
- [ ] Có số gốc, phần còn hiệu lực và toàn bộ điều chỉnh đã xác nhận liên quan.
- [ ] Phân biệt yêu cầu đang chờ với kết quả tiền vào/ra đã xác minh.
- [ ] Công thức bảo toàn nguồn không trộn tiền gốc và tiền ròng.
- [ ] Phần giữ cho phương án không bị cộng thêm thành tiền mới.
- [ ] Số cần thu mới đã trừ ảnh hưởng của nguồn hợp lệ sẵn sàng được phép dùng.
- [ ] Căn cứ thu mới xác định đúng người, phạm vi, số tiền và thời hạn.
- [ ] Có xử lý mất phản hồi mà không tạo tác động kinh tế lặp.
- [ ] Có kiểm soát hai hồ sơ đồng thời đảo hoặc dùng cùng một phần nguồn.
- [ ] Có xử lý khách đóng qua kênh khác trong lúc lệnh thu đang chờ.
- [ ] Bản chứng từ cũ và bản thay thế vẫn truy vết được.
- [ ] Ngày giao dịch, ngày nhận biết và ngày điều chỉnh không bị đánh đồng.
- [ ] Trường hợp kỳ đã khóa được bàn giao đúng thẩm quyền kế toán.
- [ ] Quyết định nghĩa vụ, hiệu lực và quyền lợi được tách khỏi thao tác sửa thu.
- [ ] Phiên bản hợp đồng được xác định theo ngày sự kiện liên quan.
- [ ] Hồ sơ bổ sung, bản trùng và các hồ sơ dùng chung hạn mức được phân biệt.
- [ ] Không tự khôi phục hạn mức hoặc xóa khoản đã chi khi đảo phí.
- [ ] Thông báo đúng chủ thể, đúng kết quả thực tế và không lộ dữ liệu không cần thiết.
- [ ] Hồ sơ cuối chỉ rõ phần đã xong, phần còn chờ và người chịu trách nhiệm tiếp theo.

## 17. Kết luận

Điểm chốt: **sửa đúng phần sai, giữ được nguồn và lịch sử, chỉ thu tiền mới khi thực sự cần và được phép**. Một bộ hồ sơ sửa sai tốt phải giải thích được cả số tiền cuối cùng lẫn lý do khách hàng không bị thu, hoàn hoặc mất quyền lợi vì cùng một sai sót hai lần.

## 18. Tài liệu tham khảo

1. **Ngân hàng Nhà nước, Văn bản hợp nhất 75/VBHN-NHNN ngày 26/05/2026**, hợp nhất quy định về cung ứng dịch vụ thanh toán không dùng tiền mặt, gồm các sửa đổi nêu tại trang đầu. Điều 6 yêu cầu điều chỉnh sai sót đúng khâu, không tự ý sửa số liệu; cần phân biệt trách nhiệm của bên cung ứng dịch vụ thanh toán với quy trình thu phí của doanh nghiệp bảo hiểm. Bài không lấy một thời hạn tra soát ngân hàng làm thời hạn chung cho mọi bước sửa hợp đồng. [Bản chính thức, Điều 6](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/7/75-vbhn-nhnn.signed.pdf#page=6).
2. **Văn phòng Quốc hội, Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026, Luật Kinh doanh bảo hiểm.** Tham chiếu Điều 37 trong đúng phạm vi bảo hiểm nhân thọ. Quyết định về nghĩa vụ, hiệu lực và quyền lợi của một hợp đồng cần kiểm tra quy định cùng điều khoản áp dụng cho hợp đồng đó, không được thay bằng một trạng thái của hệ thống thu. [Bản chính thức](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).
3. **Văn phòng Quốc hội, Văn bản hợp nhất 154/2026/VBHN-LQ-VPQH ngày 28/09/2026, Luật Giao dịch điện tử.** Tham chiếu Điều 11 về giá trị chứng cứ của thông điệp dữ liệu. Bản hợp nhất có liệt kê cả sửa đổi hiệu lực từ 01/03/2027; không vì ngày công bố bản hợp nhất mà áp dụng sớm các nội dung tương lai. [Công báo chính thức và tệp toàn văn](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-154-2026-vbhn-lq-vpqh-470651/69037.htm).

Nguồn được kiểm tra ngày 17/12/2026. Các mô hình liên kết, trạng thái, quy tắc 80/20, ngưỡng tiền và bài tập là ví dụ do bài học xây dựng, không được trình bày như nội dung của văn bản pháp luật. Khi áp dụng thực tế, cần kiểm tra quy định có hiệu lực tại thời điểm nghiệp vụ, thỏa thuận với kênh thanh toán và phiên bản sản phẩm được phép sử dụng.
