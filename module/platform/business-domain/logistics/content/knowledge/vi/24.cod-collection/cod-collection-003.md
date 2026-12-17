# Kiểm tra tiền thu hộ đã thay đổi trước khi nhân viên gặp người nhận

> **Trọng tâm bài học:** Kiểm tra đúng phiên bản tiền thu hộ và phạm vi hàng ngay trước khi gặp người nhận, rồi ghi nhận đúng người đã xem thay đổi. **Nguyên tắc cốt lõi:** Chỉ dùng nghĩa vụ COD được phê duyệt, đang có hiệu lực; việc quét kiện hoặc tải thông báo không thay thế xác minh, xác nhận đã xem hay giao dịch thu tiền.

## Mục tiêu học tập

- Phân biệt COD được yêu cầu, COD hiện hành và tiền thực thu theo đúng vận đơn, kiện và lần giao.
- Thiết kế điểm kiểm tra trước gặp, điều kiện cho tiếp tục và bước kiểm tra lại khi thu.
- Xác định kết quả khi thay đổi đến muộn, thông báo/quét trùng, mất mạng hoặc chuyển người giao.
- Viết tiêu chí nghiệm thu cho giao một phần và xung đột phiên bản mà không tự phân bổ tiền.
- Đối chiếu nhật ký quét, bằng chứng giao và bảng kê COD để tách chênh lệch thu với chênh lệch nộp.

## Bối cảnh áp dụng

Khi bắt đầu tuyến, nhân viên giao nhận có thể đã tải một danh sách tiền cần thu. Trong lúc nhân viên di chuyển, người gửi có thể gửi yêu cầu điều chỉnh COD vì thay đổi hàng thực giao, khoản người nhận đã thanh toán hoặc một sai sót đã được xác minh. Nếu ứng dụng chỉ hiển thị số tiền tải đầu ca, nhân viên dễ báo sai tiền cho người nhận, thu sai hoặc giao hàng xong mới phát hiện chênh lệch.

Bài học này tập trung vào điểm kiểm soát **ngay trước khi nhân viên gặp người nhận**: xác định số tiền nào đang có hiệu lực, phát hiện thay đổi, bảo đảm nhân viên đã nhận biết và quyết định có thể tiếp tục thu hay phải chờ xử lý. Kiểm tra này không thay thế việc xác nhận tiền thực thu tại thời điểm thu, cũng không thay thế đối soát cuối ca.

Các mã, số tiền và mốc giờ trong bài là dữ liệu minh họa độc lập, dùng cho hàng hóa thông thường và hoạt động thu hộ được ủy quyền hợp lệ.

## 1. Tiền cần kiểm tra thuộc đối tượng nào?

Không thể kiểm tra đúng COD nếu chỉ dùng một trường “tiền đơn hàng” cho mọi đối tượng logistics.

| Đối tượng | Ý nghĩa trong bài | Rủi ro khi dùng nhầm |
|---|---|---|
| Đơn hàng | Cam kết mua bán của người gửi với người nhận; có thể tách thành nhiều đợt giao | Lấy tổng COD đơn hàng để thu trên từng vận đơn sẽ thu lặp |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét và bàn giao | Một vận đơn nhiều kiện không đồng nghĩa mỗi kiện được thu toàn bộ COD |
| Vận đơn | Hồ sơ dịch vụ vận chuyển, liên kết các kiện và nghĩa vụ thu hộ được phân bổ | Ghép nhầm phiên bản COD của vận đơn khác gây thu sai dù số điện thoại trùng |
| Lần giao | Một lần thực hiện giao cho một vận đơn hoặc phạm vi giao được giao nhiệm vụ | Một lần giao thất bại không sinh thêm nghĩa vụ COD cho lần giao lại |

Trong mô hình minh họa, COD được quản lý theo **nghĩa vụ thu hộ của vận đơn**, có mã riêng. Mỗi lần giao tham chiếu nghĩa vụ đó. Nếu doanh nghiệp quản lý nghĩa vụ theo nhóm vận đơn hoặc theo hạng mục giao, phải ghi rõ quy tắc phân bổ và chống thu lặp, không mặc nhiên áp dụng mô hình một vận đơn một khoản thu.

Ví dụ, đơn hàng `DH-507` tách thành vận đơn `VD-507A` và `VD-507B`. Nếu tổng COD đơn hàng là 960.000 đồng, hệ thống phải biết phần nào của 960.000 đồng được gán cho từng vận đơn. Nhân viên của `VD-507A` không được tự chia đôi tiền chỉ vì thấy có hai vận đơn.

### Phân biệt ba con số

- **COD được yêu cầu:** số tiền trong một yêu cầu điều chỉnh, chưa chắc đã được duyệt.
- **COD hiện hành:** số tiền thuộc phiên bản đã được chấp thuận, đã có hiệu lực và áp dụng đúng phạm vi giao.
- **Tiền thực thu:** số tiền đã được nhận và ghi nhận bằng một giao dịch thu, có bằng chứng thích hợp với phương thức thanh toán.

Kiểm tra trước khi gặp người nhận nhằm xác nhận COD hiện hành. Không được ghi “đã thu” chỉ vì đã kiểm tra hoặc đã thông báo số tiền.

Phí giao hàng, phụ phí hay khoản người nhận trả trực tiếp cho bên khác phải được tách khỏi COD nếu hợp đồng vận hành không gộp chúng. Nếu có gộp, màn hình vẫn cần thể hiện rõ từng cấu phần và tổng người nhận phải trả. Không so tổng có phí với COD không gồm phí rồi kết luận tiền đã thay đổi.

## 2. Nguồn tin và phiên bản nào đáng tin cậy?

### 2.1. Một nguồn xác định COD hiện hành

Hệ thống quản lý nghĩa vụ thu hộ là nơi quyết định phiên bản COD hiện hành. Dữ liệu từ người gửi, bộ phận chăm sóc khách hàng hoặc hệ thống bán hàng chỉ trở thành phiên bản hiện hành sau khi đi qua quy trình ủy quyền, kiểm tra và phê duyệt đã được doanh nghiệp thống nhất.

Một ảnh chụp màn hình của người nhận, ghi chú trên kiện, tin nhắn riêng hay lời dặn miệng của điều phối có thể là đầu mối cần xác minh, nhưng không tự thay thế COD hiện hành. Nhân viên giao nhận không được tự sửa tiền cần thu để khớp lời người nhận. Trường hợp cần sửa phải đi theo luồng điều chỉnh hợp lệ, có dấu vết.

| Nhóm dữ liệu | Trường tối thiểu nên làm rõ | Tác dụng vận hành |
|---|---|---|
| Định danh | Mã nghĩa vụ thu hộ, vận đơn, phạm vi kiện/hạng mục, lần giao đang thực hiện | Tránh dùng đúng tiền nhưng sai hàng hoặc sai lần giao |
| Giá trị | Số tiền, đơn vị tiền tệ, các cấu phần, phạm vi áp dụng | Tránh nhầm COD với tổng gồm phí, hoặc nhầm phạm vi giao |
| Phiên bản | Mã phiên bản, số thứ tự do hệ thống nguồn cấp, phiên bản trước | Phát hiện dữ liệu cũ và không để cập nhật đến muộn ghi đè bản mới |
| Hiệu lực | Trạng thái yêu cầu, thời điểm phê duyệt, thời điểm bắt đầu có hiệu lực | Không áp dụng yêu cầu đang chờ duyệt hoặc chưa tới lúc hiệu lực |
| Kiểm soát | Chủ thể yêu cầu, người/hệ thống duyệt, lý do, tham chiếu chứng từ | Truy được căn cứ tăng, giảm hoặc đưa COD về không |
| Kiểm tra tại hiện trường | Phiên bản thiết bị đang giữ, lần xác minh với máy chủ, phiên bản nhân viên đã xác nhận xem | Phân biệt đã đồng bộ với đã nhận biết thay đổi |

Số tiền cần lưu theo đơn vị tiền tệ và quy tắc làm tròn đã thống nhất. Trong ví dụ VND của bài, các giá trị dùng số nguyên đồng. Không tự đổi tiền tệ hay lấy số làm tròn trên giao diện làm căn cứ hạch toán.

### 2.2. “Đã đổi” phải so đúng hai phiên bản

Một lần kiểm tra cần trả lời riêng hai câu hỏi:

1. Phiên bản trên thiết bị có còn là phiên bản hiện hành không?
2. So với phiên bản nhân viên đã biết, số tiền hoặc phạm vi thu có thay đổi không?

Phiên bản mới chỉ sửa lý do không nhất thiết làm đổi tiền. Ngược lại, tổng tiền giữ nguyên nhưng phân bổ từ “giao đủ hai kiện” sang “chỉ giao một kiện” vẫn là thay đổi quan trọng. Ứng dụng có thể bỏ cảnh báo “tăng/giảm tiền” cho thay đổi không liên quan, nhưng vẫn phải cập nhật đúng phiên bản và xét lại phạm vi được giao.

Không dùng thời gian nhận thông báo để sắp xếp phiên bản. Thiết bị có thể nhận bản 12 trước bản 11. Bản 11 đến sau phải được ghi nhận như một sự kiện đến muộn, không ghi đè bản 12. Nhận lại cùng một sự kiện cũng không được làm phát sinh thêm yêu cầu xác nhận hoặc giao dịch thu.

### 2.3. “Trước khi gặp” cần một ranh giới nghiệp vụ

Cần phân biệt:

- Thời điểm nguồn phê duyệt và thời điểm thay đổi có hiệu lực.
- Thời điểm máy chủ nhận và xử lý sự kiện.
- Thời điểm thiết bị tải hoặc xác minh dữ liệu.
- Thời điểm nhân viên bắt đầu tiếp xúc người nhận và thời điểm thực thu.

Ví dụ, doanh nghiệp quy định nút **Chuẩn bị gặp người nhận** phải gọi xác minh COD; nút **Bắt đầu giao** ghi nhận mốc tiếp xúc. Tên nút không quan trọng bằng việc quy trình xác định được mốc nào cần kiểm tra. Không coi một lần quét xuất kho nhiều giờ trước là kiểm tra trước gặp.

Mốc do thiết bị ghi nhận khi mất mạng có thể đến máy chủ muộn hoặc bị lệch đồng hồ. Vì vậy cần giữ cả thời gian thiết bị và thời gian máy chủ tiếp nhận, đồng thời có cách đánh dấu độ tin cậy. Không chỉ so hai giờ hiển thị rồi tự kết luận nhân viên đã biết thay đổi hoặc cố ý thu sai.

## 3. Luồng kiểm tra trước khi gặp người nhận

```mermaid
flowchart TD
    A["Mở lần giao hoặc quét kiện"] --> B["Xác định nghĩa vụ và phạm vi giao"]
    B --> C["Xác minh phiên bản tại nguồn"]
    C --> D{"Đủ căn cứ và không bị chặn?"}
    D -->|Không| E["Giữ chờ COD và ghi lý do"]
    E -->|Đã xử lý hoặc có lại kết nối| C
    D -->|Có| F{"Tiền hoặc phạm vi đã đổi?"}
    F -->|Có| G["Hiển thị trước sau và xác nhận đã xem"]
    G --> H["Gặp người nhận và báo tiền"]
    F -->|Không| H
    H --> I["Kiểm tra lại phiên bản và trạng thái khi thu"]
    I --> J{"Điều kiện thu còn hợp lệ?"}
    J -->|Không| E
    J -->|Có| K["Ghi một giao dịch thực thu và bằng chứng giao"]
    K --> L["Đối chiếu bảng kê COD và tiền nộp"]
```

Nhánh xác nhận đã xem chỉ cho đi tiếp khi máy chủ chấp nhận đúng phiên bản hiển thị. Nếu bản đã đổi, nhân viên quay lại xác minh; sơ đồ không cho phép lấy xác nhận bản cũ làm xác nhận bản mới. Trạng thái chờ COD không tự thay đổi vị trí hay tình trạng bàn giao của kiện.

### Bước 1. Xác định đúng nhiệm vụ giao

Nhân viên mở lần giao được phân công hoặc quét mã kiện. Hệ thống tra ra vận đơn và nghĩa vụ thu hộ liên quan. Nếu một vận đơn có nhiều kiện, màn hình phải chỉ rõ đang giao đủ hay một phần, những kiện nào nằm trong phạm vi lần giao và nghĩa vụ nào chưa hoàn tất.

Quét mã chỉ xác định đối tượng hàng hóa và mốc vận hành. Quét trùng không tạo nghĩa vụ COD mới, không tự xác nhận nhân viên đã đọc tiền và không tự ghi tiền thực thu.

### Bước 2. Xác minh với nguồn hiện hành

Ứng dụng gửi mã nghĩa vụ, lần giao, phiên bản cục bộ và phạm vi dự định giao để kiểm tra. Máy chủ trả về phiên bản hiện hành phù hợp, trạng thái thu hộ và các giới hạn đang áp dụng. Cần biết khoản thu đã được thanh toán ở kênh khác hay đã bị khóa xử lý, không chỉ nhận một con số.

Nếu dữ liệu còn thiếu, sai liên kết hoặc có hai phiên bản cùng được đánh dấu hiện hành trái quy tắc, kết quả phải là **chưa xác minh được**, không phải “không có thay đổi”.

### Bước 3. So sánh và trình bày thay đổi

Nếu có thay đổi liên quan tới tiền hoặc phạm vi giao, hiển thị tối thiểu:

- Vận đơn và các kiện/phạm vi hàng chịu tác động.
- COD nhân viên đã biết, COD hiện hành và chênh lệch tăng hoặc giảm.
- Lý do nghiệp vụ đủ dùng, thời điểm hiệu lực và mã tham chiếu điều chỉnh.
- Việc nhân viên cần làm tiếp theo.

Không chỉ dùng màu hoặc một biểu tượng chuông. Nhân viên cần đọc được “Giảm từ 680.000 xuống 530.000 đồng” thay vì tự đoán ý nghĩa của dấu trừ. Chỉ hiển thị thông tin cần thiết cho giao nhận, không đưa chi tiết tài khoản hoặc chứng từ nhạy cảm không phục vụ công việc.

### Bước 4. Ghi nhận nhân viên đã nhận biết

Đồng bộ thành công không có nghĩa nhân viên đã đọc. Với thay đổi liên quan đến thu tiền, cần hành động xác nhận gắn với nhân viên, lần giao và đúng phiên bản vừa xem. Nếu đổi thiết bị hoặc giao nhiệm vụ cho người khác, người tiếp nhận phải thấy phiên bản hiện hành; không dùng xác nhận cũ của người trước làm bằng chứng người mới đã biết.

Nếu phiên bản đổi thêm trong lúc màn hình đang mở, nút xác nhận phải xác nhận bản đang hiển thị, không âm thầm xác nhận một số tiền khác ở nền. Ứng dụng cần tải và yêu cầu xem lại khi bản đó đã hết hiệu lực.

### Bước 5. Cho phép tiếp tục hoặc giữ chờ

Chỉ cho tiếp tục luồng thu hộ khi đã xác định được phiên bản áp dụng, không còn chặn nghiệp vụ và nhân viên đã xác nhận thay đổi nếu bắt buộc. Nếu chưa xác minh được, hiển thị lý do và đường xử lý như kết nối lại hoặc chuyển yêu cầu cho bộ phận có thẩm quyền.

Trạng thái giữ chờ COD không tự đồng nghĩa giao thất bại hay hoàn hàng. Cần ghi riêng trạng thái hàng hóa, trạng thái lần giao và trạng thái nghĩa vụ thu hộ. Có thể cho phép gọi người nhận để thống nhất lại thời gian, nhưng không được dùng cuộc gọi để bỏ qua điều kiện thu hoặc tự thay đổi nghĩa vụ.

### Bước 6. Báo rõ tiền khi gặp và kiểm tra lại lúc thu

Nhân viên thông báo số tiền hiện hành và các cấu phần liên quan trước khi nhận tiền. Việc người nhận đồng ý không thay thế việc hệ thống xác định đúng nghĩa vụ thu hộ.

Nếu thời gian từ lần kiểm tra đến lúc thu đủ dài hoặc có thông báo mới, cần xác minh lại theo chính sách đã định. Tại thao tác xác nhận thu, hệ thống phải kiểm tra phiên bản và trạng thái nghĩa vụ một lần nữa. Mục tiêu là tránh khoảng hở giữa “đã kiểm tra đúng” và “đã thu trên bản cũ”.

## 4. Quy tắc quyết định cần chốt rõ

| Tình huống tại điểm kiểm tra | Kết luận | Cách xử lý |
|---|---|---|
| Bản cục bộ trùng bản hiện hành, nghĩa vụ còn phải thu | Chưa phát hiện thay đổi | Cho tiếp tục theo các điều kiện giao khác; lưu kết quả xác minh |
| Yêu cầu giảm COD đang chờ duyệt | Chưa thay COD hiện hành | Không tự áp dụng mức giảm; nếu đang tranh chấp thì giữ chờ theo quy trình thay vì ép thu |
| Bản mới đã duyệt, có hiệu lực, giảm hoặc tăng COD | Có thay đổi cần nhận biết | Hiển thị trước/sau, yêu cầu xem lại và xác nhận đúng bản mới |
| Bản mới được duyệt nhưng chưa tới thời điểm hiệu lực | Chưa áp dụng ở thời điểm kiểm tra | Giữ bản hiện hành; đến lúc thu vẫn phải xét lại hiệu lực |
| COD hiện hành bằng 0, có căn cứ hợp lệ | Không còn khoản COD phải thu trong phạm vi đó | Thể hiện “COD 0 đồng”; vẫn cần xác nhận giao hàng theo quy trình |
| Không lấy được dữ liệu hiện hành | Chưa đủ căn cứ kết luận | Không hiển thị như đã kiểm tra thành công; áp dụng luồng mất kết nối |
| Khoản thu đã hoàn tất ở kênh khác | Không được thu thêm nghĩa vụ đó | Xác minh trạng thái thanh toán; không lấy tiền từ người nhận chỉ vì màn hình cũ còn COD |
| Nghĩa vụ đã chốt thu rồi mới có yêu cầu sửa | Không sửa ngược tiền thực thu | Mở quy trình điều chỉnh, hoàn tiền hoặc thu bổ sung được phép, có chứng từ riêng |

Quy tắc “phải nhận biết thay đổi” không có nghĩa tự động buộc người nhận chấp nhận tăng giá. Nếu người nhận không đồng ý, nhân viên ghi nhận lý do và xử lý theo quyền hạn; không giao hàng thu thiếu hoặc ghi đủ tiền khi thực tế chưa thu đủ.

### Ngăn thay đổi chen giữa lúc kiểm tra và lúc thu

Có thể dùng một mã xác minh do máy chủ cấp, gắn với nghĩa vụ, phiên bản, số tiền, phạm vi giao và thời hạn sử dụng. Mã này chỉ chứng minh điều kiện đã được kiểm tra, **không phải chứng từ đã nhận tiền**.

Khi nhân viên gửi xác nhận thu, máy chủ kiểm tra đồng thời: mã còn dùng được, phiên bản chưa bị thay thế theo chính sách áp dụng, nghĩa vụ chưa được thu ở nơi khác và số tiền khớp phạm vi đã duyệt. Nếu không khớp, trả về yêu cầu xử lý lại, không âm thầm đổi số tiền trong giao dịch nhân viên vừa xác nhận.

Nếu doanh nghiệp chọn khóa ngắn nghĩa vụ trong một cửa sổ thu, phải nêu rõ lúc bắt đầu khóa, lúc hết hạn, ai được gỡ, và yêu cầu điều chỉnh mới sẽ chờ hay làm mất hiệu lực cửa sổ đó. Không được vừa cho sửa COD tự do vừa cam kết nhân viên luôn có thể thu theo mã cũ mà không có quy tắc giải quyết xung đột.

## 5. Những ngoại lệ thường làm sai kiểm tra

### 5.1. Mất kết nối ngay trước khi gặp

Bản tải đầu ca là dữ liệu tham khảo, không tự chứng minh chưa có thay đổi. Màn hình phải ghi “Dữ liệu lưu trên thiết bị, xác minh lần cuối lúc…” thay vì “COD đã được xác nhận” nếu chưa liên lạc được nguồn.

Một chính sách thận trọng là giữ chờ bước thu cho tới khi xác minh được. Nếu doanh nghiệp cho phép xử lý ngoại tuyến, cần có quy tắc được phê duyệt về thời hạn bản dữ liệu, phạm vi được dùng, giới hạn rủi ro và cách xử lý khi kết nối lại. Một giới hạn “dữ liệu chưa quá 10 phút” chỉ đo độ cũ; nó không bảo đảm không có thay đổi trong 10 phút đó. Muốn chấp nhận thu trên bản ngoại tuyến cần cơ chế hoặc thỏa thuận rõ ràng về hiệu lực, không chỉ một bộ đếm thời gian.

Giao dịch ngoại tuyến phải có định danh duy nhất để gửi lại không tạo thu hai lần. Nếu đồng bộ thấy xung đột phiên bản, giữ cả dữ liệu thiết bị đã dùng và số tiền thực nhận để xử lý chênh lệch. Không xóa giao dịch thật, không tự sửa bằng chứng giao hàng để làm số liệu khớp.

### 5.2. Giao một phần và thay đổi phạm vi thu

Vận đơn hai kiện có COD 900.000 đồng không cho phép nhân viên tự thu 450.000 đồng khi chỉ giao một kiện. Giá trị hai kiện có thể khác nhau; có thể có chiết khấu hoặc phí chỉ áp dụng cho toàn bộ đơn.

Nếu cho giao một phần, nguồn có thẩm quyền phải xác định rõ:

- Kiện hoặc hạng mục nào được giao trong lần này.
- Số COD của phạm vi được giao và phiên bản phân bổ tương ứng.
- Phần chưa giao sẽ tiếp tục thu, hủy thu hay chờ điều chỉnh theo căn cứ nào.
- Những khoản đã thu ở các lần trước để không đòi lại.

Ví dụ, bản phân bổ đã duyệt quy định giao kiện K1 thu 340.000 đồng, kiện K2 còn 560.000 đồng. Giao K1 không làm toàn bộ vận đơn thành “đã giao đủ” hoặc toàn bộ nghĩa vụ 900.000 đồng thành “đã thu”. Nếu chưa có phân bổ được duyệt, không lấy tỉ lệ số kiện hoặc trọng lượng để tự tính tiền.

### 5.3. Quét trùng, sự kiện đến sai thứ tự và chuyển người giao

- Hai lần quét cùng kiện trong cùng lần giao có thể ghi hai lần quan sát, nhưng không nhân đôi COD hoặc việc thu.
- Cập nhật “đã tải bản 8” đến sau “đã xác nhận bản 9” không được kéo thiết bị về bản 8. Nhật ký vẫn giữ hai sự kiện để giải thích.
- Thông báo “đã đổi tiền” bị gửi lại phải được nhận diện theo mã sự kiện và phiên bản. Không tạo một khoản điều chỉnh tiền mới từ mỗi lần nhận thông báo.
- Khi bàn giao cho nhân viên khác, người nhận nhiệm vụ cần kiểm tra lại nghĩa vụ, các khoản đã thu và phạm vi còn lại. Trạng thái xác nhận phiên bản phải có chủ thể, không chỉ có cờ chung trên vận đơn.

### 5.4. Người nhận nói đã chuyển khoản

Không tự giảm COD chỉ dựa trên ảnh chuyển khoản hoặc tin nhắn. Cần xác minh qua nguồn thanh toán/quy trình được doanh nghiệp cho phép và liên kết đúng nghĩa vụ. Trong lúc chưa rõ, ghi nhận chờ xác minh, không đánh dấu đã thu tiền mặt và không thu thêm một khoản “tạm giữ” ngoài thỏa thuận.

### 5.5. Thay đổi xảy ra sau khi đã gặp

Đó không còn là trường hợp đơn thuần “kiểm tra trước khi gặp”. Nếu nhân viên đã thông báo mức tiền cũ nhưng chưa thu, phải thông báo lại thay đổi và xử lý bất đồng trước khi tiếp tục. Nếu đã nhận tiền, cần giữ nguyên dấu vết tiền thực thu và thực hiện quy trình điều chỉnh riêng. Không sửa lùi mốc tiếp xúc hoặc thời gian xác nhận để biến một thay đổi muộn thành thay đổi đã được biết từ trước.

## 6. Sản phẩm mẫu: giảm COD trước lúc tiếp xúc

Giả định vận đơn `VD-801`, nghĩa vụ `TH-801`, một kiện `K-801`, lần giao `LG-02`. Phí giao hàng không nằm trong COD. Quy trình minh họa chỉ cho thu khi xác minh trực tuyến thành công; nguồn áp dụng phiên bản mới ngay khi đã duyệt và tới thời điểm hiệu lực.

| Thời điểm | Sự kiện | Ý nghĩa |
|---|---|---|
| 08:00 | Nhân viên tải phiên bản 5, COD 680.000 đồng | Đây là số đã biết khi bắt đầu tuyến |
| 09:10 | Người gửi yêu cầu giảm 150.000 đồng, có căn cứ thanh toán được xác minh | Chưa tự động làm thay COD |
| 09:12 | Yêu cầu được duyệt, phiên bản 6 có hiệu lực ngay, COD 530.000 đồng | Đây là số hiện hành tại nguồn |
| 09:18 | Thiết bị còn hiển thị bản 5, chưa nhận thông báo đẩy | Không thể kết luận không có thay đổi |
| 09:20 | Nhân viên bấm chuẩn bị gặp; xác minh nhận bản 6 | Phát hiện mức giảm 150.000 đồng |
| 09:21 | Nhân viên xem và xác nhận bản 6 | Có dấu vết đã nhận biết đúng số mới |
| 09:24 | Nhân viên bắt đầu gặp, thông báo 530.000 đồng | Tiếp xúc diễn ra sau bước kiểm tra |
| 09:27 | Kiểm tra lúc thu xác nhận bản 6 vẫn áp dụng; nhận 530.000 đồng tiền mặt | Ghi một giao dịch thu hợp lệ và bằng chứng giao theo thực tế |

Kết quả đúng: tiền phải thu theo phiên bản đã áp dụng là 530.000 đồng; tiền thực thu là 530.000 đồng; chênh lệch thu so với nghĩa vụ bằng 0. Khoản giảm 150.000 đồng là **điều chỉnh nghĩa vụ**, không phải thiếu quỹ của nhân viên. Khoản đã thanh toán dẫn tới điều chỉnh phải được tham chiếu để không tính lại trong bảng kê COD của đơn vị giao nhận.

Nếu nhân viên đã thu 680.000 đồng do bỏ qua cảnh báo, phải ghi đúng thực tế đã nhận 680.000 đồng. Chênh lệch 150.000 đồng được đưa vào xử lý trả lại/điều chỉnh theo quy trình có thẩm quyền. Không sửa giao dịch thành 530.000 đồng trong khi vẫn giữ 680.000 đồng, và không thay phiên bản hiện hành trở lại 680.000 đồng để che chênh lệch.

Một biến thể khác: 09:20 không có mạng. Với chính sách minh họa, nhân viên không được coi bản 5 là hợp lệ để thu ngay. Lần giao được ghi chờ xác minh COD; tình trạng vật lý của kiện vẫn giữ theo sự kiện thực tế. Khi có mạng, phải lấy lại bản hiện hành vì lúc đó có thể đã xuất hiện bản 7.

### Hồ sơ đầu ra hoàn chỉnh của nhánh thành công

Giả định bổ sung để khép kín đối soát của riêng nhánh thành công: nhân viên đã nộp đủ 530.000 đồng và có biên nhận được xác nhận cuối ca. Không cộng nhánh thu nhầm 680.000 đồng hoặc nhánh mất mạng vào hồ sơ này.

| Thành phần hồ sơ | Giá trị cần ghi nhận |
|---|---|
| Liên kết nghiệp vụ | `TH-801` → `VD-801` → `K-801`; lần giao `LG-02`; nhân viên đang được phân công, dùng định danh nội bộ trong phạm vi được phép |
| Căn cứ thay đổi | Yêu cầu giảm 150.000 đồng lúc 09:10, tham chiếu chứng từ đã xác minh; phê duyệt và hiệu lực bản 6 lúc 09:12; giữ lịch sử bản 5 là 680.000 đồng |
| Kết quả kiểm tra trước gặp | 09:20 nguồn trả bản 6, COD 530.000 đồng, phạm vi một kiện; chênh so với số đã biết là −150.000 đồng; chưa sinh tiền thực thu |
| Xác nhận nhận biết | 09:21 nhân viên xác nhận đã xem bản 6 cho `LG-02`; lưu liên kết tới kết quả xác minh, không dùng cờ chung trên vận đơn |
| Tiếp xúc và giao hàng | Bắt đầu gặp lúc 09:24, báo 530.000 đồng; tại 09:27 ghi nhận bàn giao `K-801` và tham chiếu bằng chứng giao theo quyền truy cập được cấp |
| Giao dịch thu | Mã minh họa `GT-801-01`, một lần ghi nhận, 530.000 đồng tiền mặt, áp vào `TH-801`, bản 6, `LG-02`; kiểm tra lúc thu không còn chặn |
| Bảng kê và nộp tiền | Một dòng tham chiếu `GT-801-01`, nghĩa vụ áp dụng 530.000 đồng, thực thu 530.000 đồng, phải nộp tiền mặt 530.000 đồng, đã nộp có biên nhận 530.000 đồng |
| Kết luận | Chênh lệch thu 0 đồng; chênh lệch nộp 0 đồng; khoản giảm 150.000 đồng được lưu là điều chỉnh nghĩa vụ, không phải thiếu tiền mặt |

Hồ sơ thật phải có mã yêu cầu/phê duyệt, mã kết quả xác minh, mã bằng chứng và biên nhận thực sự do hệ thống phát sinh. Không điền mã hay chứng từ giả để vượt điều kiện hoàn tất; chỉ cung cấp thông tin tối thiểu cần thiết cho từng vai trò.

### Quy tắc nghiệm thu của sản phẩm mẫu

| Mã | Given – When – Then |
|---|---|
| AC-01 | **Given** thiết bị giữ bản 5, nguồn có bản 6 hiệu lực; **When** kiểm tra trước gặp; **Then** hiển thị 680.000 → 530.000 đồng và giảm 150.000 đồng, yêu cầu xác nhận bản 6; chưa ghi thu. |
| AC-02 | **Given** nhân viên chỉ đang xem bản 6; **When** bản 7 có hiệu lực trước thao tác xác nhận; **Then** không gán đã xem bản 7, yêu cầu tải và xem lại; chưa cho thu theo bản lỗi thời. |
| AC-03 | **Given** bản 6 còn hợp lệ và chưa thu; **When** ghi nhận thực thu 530.000 đồng rồi gửi lại cùng mã `GT-801-01`; **Then** chỉ có một giao dịch và một dòng kê khoản thu, phản hồi lại kết quả đã xử lý. |
| AC-04 | **Given** không xác minh trực tuyến được và chính sách yêu cầu trực tuyến; **When** chuẩn bị gặp; **Then** giữ chờ thu kèm lý do, không ghi giao thất bại hoặc đã giao nếu chưa có sự kiện hàng hóa tương ứng. |

Ba quyết định thiết kế quan trọng:

1. **Gắn tiền với nghĩa vụ, phiên bản và phạm vi:** tránh lấy đúng số 530.000 đồng nhưng áp nhầm vận đơn hoặc lần giao. Phân bổ có phê duyệt là căn cứ, không phải số kiện được quét.
2. **Tách kiểm tra, nhận biết và thực thu:** ba sự kiện có bằng chứng khác nhau; nhờ vậy biết lỗi là chưa tải bản mới, chưa xem hay thu sai dù đã biết.
3. **Kiểm tra lại ở lúc thu và chống ghi trùng:** xử lý khoảng hở sau kiểm tra trước gặp, đồng thời không nhân đôi thu khi thiết bị gửi lại vì mất phản hồi. Bảng kê tham chiếu giao dịch gốc thay vì cộng theo số lần nhận sự kiện.

## 7. Nhật ký, bằng chứng và bảng kê phải nối được với nhau

Để xác định thay đổi đã được biết trước lúc gặp hay chưa, cần dựng lại chuỗi sự kiện chứ không chỉ nhìn trạng thái cuối “đã giao”.

| Dấu vết | Câu hỏi cần trả lời được |
|---|---|
| Lịch sử yêu cầu và phê duyệt COD | Ai đề nghị, ai duyệt, lý do gì, bản nào hiệu lực ở thời điểm nào? |
| Nhật ký quét mã và phân công | Đang xử lý kiện/vận đơn nào, ai giữ nhiệm vụ, đó là lần giao nào? |
| Nhật ký xác minh và xác nhận xem | Thiết bị được trả bản nào, nhân viên đã xác nhận bản nào, lúc nào, trực tuyến hay ngoại tuyến? |
| Mốc tiếp xúc và bằng chứng giao hàng | Giao cho ai theo quy trình, giao đủ hay một phần, những kiện nào thực sự đã bàn giao? |
| Giao dịch thu và tham chiếu thanh toán | Thực nhận bao nhiêu, theo phương thức nào, áp vào nghĩa vụ nào, có gửi lại trùng không? |
| Bảng kê COD và biên nhận nộp tiền | Khoản đã thu nào được kê, nộp bao nhiêu, còn chênh lệch nào cần xử lý? |

Bằng chứng giao hàng chứng minh việc giao theo phạm vi quy trình cho phép; không mặc nhiên chứng minh đã nhận đúng COD. Ảnh kiện, chữ ký nhận hàng hay trạng thái giao thành công không thay thế giao dịch thu. Ngược lại, đã thu tiền cũng không tự chứng minh giao đủ kiện.

Cần tách hai loại chênh lệch:

- **Chênh lệch thu:** tiền thực thu trừ nghĩa vụ phải thu của phạm vi đã được áp dụng hợp lệ. Với ví dụ chính: 530.000 − 530.000 = 0 đồng.
- **Chênh lệch nộp tiền mặt:** tiền mặt đã nhận thuộc phạm vi phải nộp trừ tiền mặt đã nộp có xác nhận. Nếu chỉ có giao dịch trên và chưa có khoản điều chỉnh được duyệt, nộp 500.000 đồng sau khi nhận 530.000 đồng tạo chênh lệch 30.000 đồng.

Không đưa khoản chuyển khoản trực tiếp đã được xác minh vào số tiền mặt nhân viên phải nộp. Không bù một khoản thừa của vận đơn này cho một khoản thiếu của vận đơn khác mà không có quy trình và chứng từ điều chỉnh rõ ràng.

Các dấu vết phải giữ phiên bản, liên kết và nguồn gốc thay vì ghi đè lịch sử. Nếu dữ liệu thời gian hoặc bằng chứng chưa đủ, kết luận phải là chưa xác định được nguyên nhân; không tự tạo bằng chứng hay quy trách nhiệm chỉ từ số dư cuối ca.

## 8. Tiêu chí nghiệm thu theo hành vi vận hành

Những ca dưới đây dùng dữ liệu kiểm thử minh họa, không cộng dồn tiền giữa các ca độc lập.

| Ca | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| Không thay đổi | Thiết bị và nguồn cùng bản 5, COD 680.000 đồng; nhân viên kiểm tra | Ghi một lần xác minh thành công, hiển thị đúng tiền; không sinh giao dịch thu |
| Giảm trước gặp | Nguồn có bản 6 hiệu lực, 530.000 đồng; thiết bị giữ bản 5 | Hiển thị rõ 680.000 → 530.000 đồng và giảm 150.000 đồng; yêu cầu nhận biết trước khi tiếp tục |
| Tăng trước gặp | Bản mới được duyệt tăng từ 530.000 lên 580.000 đồng | Hiển thị tăng 50.000 đồng, không tự xác nhận thay nhân viên; cho xử lý khi người nhận không đồng ý |
| Chưa duyệt | Có yêu cầu giảm nhưng vẫn đang chờ duyệt | COD hiện hành không bị thay bằng số tiền yêu cầu; tách rõ trạng thái chờ |
| Đổi khi đang xem | Nhân viên mở bản 6; bản 7 có hiệu lực trước khi bấm xác nhận | Không ghi nhận đã xem bản 7 khi chỉ hiển thị bản 6; tải lại và thông báo thay đổi |
| Đổi ngay trước thu | Bản 6 đã được xác nhận; bản 7 có hiệu lực trước khi gửi xác nhận thu | Máy chủ phát hiện xung đột, không âm thầm chốt thu trên số tiền khác; đưa về xử lý theo quy tắc đã chọn |
| Đến sai thứ tự | Thiết bị nhận bản 7 rồi nhận lại bản 6 | Bản 7 không bị ghi đè; bản 6 được nhận diện là cũ |
| Quét và gửi lại trùng | Quét K-801 hai lần; gửi cùng một giao dịch thu hai lần do mất phản hồi | Không nhân đôi nghĩa vụ hoặc khoản thực thu; trả kết quả giao dịch đã xử lý khi gửi lại |
| Mất mạng | Không xác minh được ngay trước gặp; chính sách yêu cầu trực tuyến | Hiển thị bản cũ kèm lần xác minh cuối; giữ chờ thu, không báo kiểm tra thành công |
| Giao một phần | Hai kiện, chỉ K1 được giao; có phân bổ được duyệt 340.000 đồng cho K1 | Chỉ dùng phạm vi và số tiền của K1; phần K2 không được coi đã giao/đã thu |
| Thiếu phân bổ | Cho giao một kiện nhưng chưa xác định COD của phạm vi đó | Không tự chia tiền theo số kiện; yêu cầu phân bổ hợp lệ trước thu |
| COD về không | Phiên bản hiệu lực đưa COD về 0 đồng | Không yêu cầu thu tiền; vẫn cần sự kiện giao hàng và bằng chứng giao thực tế |
| Đã thu ở nơi khác | Nghĩa vụ đã có xác nhận thanh toán hợp lệ trước lúc kiểm tra | Không tạo khoản thu thứ hai; trạng thái thanh toán và phạm vi liên quan được thể hiện rõ |
| Chuyển nhân viên | Người A đã xem bản mới; người B nhận nhiệm vụ | B được yêu cầu kiểm tra/xem theo quy định; không gán xác nhận của A cho B |
| Lệch tiền | Nghĩa vụ 530.000 đồng nhưng thực nhận 680.000 đồng | Giữ đúng số thực nhận, phát hiện thừa 150.000 đồng, mở xử lý; không sửa lịch sử để khớp |

Ngoài kết quả trên màn hình, cần đối chiếu được trạng thái tại nguồn, nhật ký thiết bị, giao dịch thu và bảng kê COD. Một ca kiểm thử chưa đạt nếu chỉ chặn giao diện nhưng vẫn có thể ghi giao dịch thu sai qua đường gửi lại dữ liệu cũ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng mức giảm trong yêu cầu chưa duyệt làm COD mới | Nhầm đề nghị với nghĩa vụ có hiệu lực, dẫn tới thu thiếu không có căn cứ | Sai: yêu cầu 400.000 đồng là thu 400.000 đồng. Đúng: lấy bản đã duyệt đang hiệu lực, tách yêu cầu chờ và giữ chờ nếu có tranh chấp. |
| Dùng giờ nhận thông báo để chọn bản mới nhất | Mạng có thể chuyển bản cũ tới sau, làm tăng/giảm tiền trở lại sai | Sai: bản 6 đến sau ghi đè bản 7. Đúng: so thứ tự nguồn và hiệu lực; giữ bản 7, lưu bản 6 là sự kiện cũ, không phát sinh điều chỉnh mới. |
| Coi quét kiện hoặc nhận thông báo là đã xem COD | Dữ liệu thiết bị không chứng minh nhân viên đã biết, khó xác định trách nhiệm | Ghi riêng kết quả xác minh và xác nhận đã xem với người, lần giao, phiên bản; đổi người giao phải kiểm tra lại. |
| Thu toàn COD vận đơn hoặc tự chia đều khi giao một phần | Nhầm kiện với nghĩa vụ thu; các kiện không nhất thiết có giá trị bằng nhau | Sai: hai kiện 900.000 đồng thì một kiện 450.000 đồng. Đúng: chỉ dùng phân bổ được duyệt, ví dụ K1 340.000 đồng; chưa có phân bổ thì giữ chờ. |
| Hiển thị bản lưu đầu ca như đã xác minh trong lúc mất mạng | Độ mới không được bảo đảm; người giao có thể thu theo bản đã hết hiệu lực | Ghi rõ thời điểm xác minh cuối và tình trạng ngoại tuyến; với chính sách của bài, chặn bước thu đến khi kiểm tra trực tuyến thành công. |
| Sửa tiền thực thu hoặc dùng bằng chứng giao để làm bảng kê khớp | Lẫn bằng chứng giao với bằng chứng tiền; che mất tiền thừa/thiếu và dấu vết | Giữ đúng số thực nhận, tạo hồ sơ chênh lệch và chứng từ điều chỉnh riêng. Gửi lại cùng mã giao dịch chỉ trả lại kết quả cũ, không tạo dòng thu mới. |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn nghĩa vụ hoặc số tiền giữa các bài. Chỉ dùng bằng chứng được phép truy cập, không cần dữ liệu người nhận thật.

### Bài 1. Chọn số tiền đang có hiệu lực

`VD-301` giao đủ một kiện, phí vận chuyển tách khỏi COD. Nhân viên biết bản 9 là 500.000 đồng; nguồn có bản 10 đã duyệt, hiệu lực ngay, COD 450.000 đồng. Yêu cầu tạo bản 11 là 400.000 đồng còn chờ duyệt. Chưa có giao dịch thu hoặc thanh toán ở kênh khác.

**Đầu ra:** Chỉ rõ COD hiện hành, chênh lệch cần thông báo và vai trò của bản 11. Liệt kê ba dấu vết cần có từ kiểm tra trước gặp tới thu hợp lệ, giả định không có thay đổi thêm.

### Bài 2. Bản đến muộn và mất kết nối

`VD-610`, một kiện, một lần giao: lúc 09:00 xác minh trực tuyến thành công bản 8 là 270.000 đồng. Sau đó thiết bị nhận thông báo bản 7 là 300.000 đồng rồi thông báo lặp bản 8. Nhân viên quét kiện hai lần, chưa xác nhận đã xem bản 8. Lúc 09:10 chuẩn bị gặp thì mất mạng; không biết nguồn có đổi thêm hay không. Chính sách bắt buộc xác minh trực tuyến ở điểm trước gặp.

**Đầu ra:** Viết bốn kết luận: bản được giữ trên thiết bị; cách xử lý thông báo/quét trùng; trạng thái kiểm tra và thu lúc 09:10; hành động khi kết nối lại. Nêu rõ giới hạn của mốc xác minh 09:00.

### Bài 3. Giao một phần theo phân bổ đã duyệt

Vận đơn `VD-920` có hai kiện. Đầu ca, thiết bị lưu bản 3, COD 800.000 đồng cho giao đủ hai kiện. Trước khi nhân viên gặp người nhận, nguồn có bản 4 đã duyệt và có hiệu lực: chỉ giao K1 trong lần này, COD của K1 là 310.000 đồng; K2 chưa giao, phần COD còn lại là 490.000 đồng. Ứng dụng nhận thông báo bản 4 rồi nhận lại thông báo bản 3. Nhân viên mới chỉ quét mã K1, chưa xác nhận xem thay đổi.

**Đầu ra:** Trả lời đủ bốn điểm sau.

- a. Ứng dụng phải giữ phiên bản nào? Có thể xem lần quét K1 là xác nhận đã biết tiền không?
- b. Nhân viên được tiếp tục thu 800.000 đồng, 400.000 đồng hay cần làm gì trước?
- c. Sau khi giao K1 và thu đúng 310.000 đồng, trạng thái nào không được tự đánh dấu hoàn tất?
- d. Nếu trong lúc gửi xác nhận thu kết nối bị ngắt và nhân viên gửi lại cùng giao dịch, phải tránh sai lệch nào?

### Bài 4. Thiết kế phát hiện chênh lệch và chống thu trùng

`VD-450` có một kiện đã giao, nghĩa vụ hiện hành bản 12 là 520.000 đồng, đã được kiểm tra trước gặp. Tuy nhiên nhân viên thực tế đã nhận 570.000 đồng tiền mặt và khai báo đúng số này trong giao dịch `GT-450-01`; chưa có hoàn tiền hay điều chỉnh được duyệt. Cuối ca đã nộp 540.000 đồng có biên nhận. Thiết bị gửi lại cùng `GT-450-01` do mất phản hồi; bằng chứng giao chỉ xác nhận một kiện đã bàn giao.

**Đầu ra:** Lập một dòng đối chiếu có nghĩa vụ, thực thu, chênh lệch thu, phải nộp, đã nộp và chênh lệch nộp. Viết hai tiêu chí Given–When–Then cho phát hiện thu lệch và gửi lại giao dịch. Nêu các tham chiếu bằng chứng cần giữ và bước xử lý tiếp theo, không sửa số thực nhận để làm khớp.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** COD hiện hành là bản 10, 450.000 đồng; giảm 50.000 đồng so với bản 9 nhân viên đã biết. Bản 11 chỉ là yêu cầu đang chờ, không dùng mức 400.000 đồng để thu. Ba dấu vết: (1) kết quả xác minh bản 10 gắn nghĩa vụ/phạm vi/lần giao; (2) xác nhận nhân viên đã xem bản 10 trước tiếp xúc; (3) kiểm tra lại lúc thu gắn giao dịch thu 450.000 đồng và bằng chứng phù hợp. Phải tách các dấu vết này vì tải được dữ liệu không chứng minh đã xem hoặc đã nhận tiền.

**Bài 2.** (1) Giữ bản 8 trên thiết bị, không cho bản 7 đến muộn ghi đè; đây chỉ là bản được xác minh lúc 09:00, chưa chắc còn hiện hành lúc 09:10. (2) Thông báo lặp không tạo điều chỉnh hoặc yêu cầu xác nhận lặp; hai lần quét không tạo hai nghĩa vụ, và chưa lần nào chứng minh đã xem bản 8. (3) Lúc 09:10 là chưa xác minh được tại điểm trước gặp, giữ chờ thu theo chính sách; không tự đánh dấu giao thất bại. (4) Có mạng thì lấy lại bản hiện hành, xem/xác nhận nếu bắt buộc và kiểm tra điều kiện khi thu. Mười phút tính từ 09:00 chỉ thể hiện tuổi dữ liệu, không bảo đảm nguồn chưa đổi thêm.

**Bài 3.**

- a. Giữ bản 4; bản 3 đến muộn không ghi đè. Quét mã chỉ xác định kiện, không chứng minh đã xem phiên bản COD mới.
- b. Phải xem và xác nhận phạm vi, số tiền mới; xác minh điều kiện thu còn hợp lệ. Không dùng 800.000 đồng của phạm vi giao đủ và không tự chia đôi thành 400.000 đồng. Theo phân bổ đã duyệt, khoản cần thu cho K1 là 310.000 đồng.
- c. Không đánh dấu đã giao đủ hai kiện hoặc đã hoàn tất toàn bộ nghĩa vụ 800.000 đồng. Phải giữ rõ K2 và 490.000 đồng chưa được thực hiện theo phạm vi còn lại, không thu lại 310.000 đồng đã nhận.
- d. Cùng giao dịch gửi lại chỉ được ghi một lần. Phản hồi cần cho biết giao dịch đã được xử lý hay chưa; nhân viên không tạo giao dịch mới chỉ vì không nhận được phản hồi lần đầu. Căn cứ chống trùng là mã giao dịch và liên kết nghiệp vụ, không phải số lần gửi.

**Bài 4.**

| Nghĩa vụ áp dụng | Thực thu tiền mặt | Chênh lệch thu | Phải nộp khi chưa có điều chỉnh | Đã nộp | Chênh lệch nộp |
|---|---|---|---|---|---|
| 520.000 đồng | 570.000 đồng | +50.000 đồng, thu thừa | 570.000 đồng | 540.000 đồng | 30.000 đồng, còn thiếu nộp |

- AC phát hiện lệch: **Given** nghĩa vụ bản 12 là 520.000 đồng và thực nhận đã xảy ra là 570.000 đồng; **When** tiếp nhận khai báo `GT-450-01`; **Then** giữ sự thật 570.000 đồng, nhận diện thừa 50.000 đồng và mở xử lý chênh lệch, không xác nhận khoản thu đã khớp hay ghi giảm thực thu thành 520.000 đồng.
- AC gửi lại: **Given** `GT-450-01` đã được xử lý; **When** nhận lại cùng mã, cùng nội dung; **Then** trả kết quả đã có, không thêm tiền thu hoặc dòng bảng kê. Nếu cùng mã nhưng nội dung khác, báo xung đột để xử lý, không ghi đè giao dịch gốc.
- Giữ tham chiếu nghĩa vụ/bản 12, kết quả kiểm tra, người và lần giao, nhật ký quét, bằng chứng giao, giao dịch thu, dòng kê và biên nhận 540.000 đồng. Chuyển xử lý khoản thu thừa và thiếu nộp theo thẩm quyền; hoàn tiền hoặc điều chỉnh chỉ ghi bằng nghiệp vụ/chứng từ riêng khi thực sự được duyệt và thực hiện. Hai chênh lệch đo hai quan hệ khác nhau nên không tự bù 50.000 đồng với 30.000 đồng; bằng chứng giao không chứng minh tiền đã khớp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ảnh chuyển khoản do người nhận đưa ra chưa đủ để tự giảm COD hiện hành?
2. Nhân viên A đã xác nhận bản mới, nhân viên B nhận lại nhiệm vụ: vì sao không dùng xác nhận của A cho B?
3. Tổng COD không đổi nhưng phạm vi kiện được giao đổi: có cần xem lại không? Vì sao?
4. Mốc tiếp xúc từ thiết bị đến máy chủ muộn có đủ để kết luận nhân viên biết thay đổi trước khi gặp không?
5. COD hiện hành bằng 0 đồng có tự làm lần giao thành công không?
6. Chênh lệch giữa bản cũ và bản mới có phải chênh lệch thiếu nộp tiền mặt không? Cần đối chiếu gì để phân biệt?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Ảnh là đầu mối xác minh, chưa chứng minh tiền đã vào đúng nghĩa vụ hoặc yêu cầu đã được duyệt. Phải kiểm tra qua nguồn/quy trình được phép và liên kết đúng khoản thu; chưa rõ thì giữ chờ, không tự ghi đã thu tiền mặt.
2. Xác nhận thuộc về một người, phiên bản và lần giao cụ thể. B cần tự kiểm tra và xem đúng bản áp dụng, vì dữ liệu A biết không chứng minh B đã biết hoặc bản đó vẫn hiện hành.
3. Có. Cùng tổng tiền không bảo đảm cùng nghĩa vụ cho phạm vi giao; cần xem phân bổ, kiện được phép bàn giao và phần còn lại để tránh giao sai hàng hoặc thu lặp.
4. Không. Sự kiện có thể gửi muộn hoặc đồng hồ thiết bị lệch; phải đối chiếu thời gian thiết bị, thời gian tiếp nhận, lịch sử phiên bản và xác nhận đã xem. Thiếu bằng chứng thì ghi chưa xác định, không sửa mốc giờ hay quy trách nhiệm vội.
5. Không. COD 0 chỉ nói không còn tiền cần thu trong phạm vi đã xác định; giao hàng vẫn cần bàn giao thực tế và bằng chứng theo quy trình. Cũng cần phân biệt 0 hợp lệ với trường tiền bị thiếu dữ liệu.
6. Không. Bản cũ và bản mới thể hiện thay đổi nghĩa vụ có căn cứ; thiếu nộp là tiền mặt thực nhận thuộc diện phải nộp trừ tiền đã nộp có xác nhận. Đối chiếu lịch sử điều chỉnh với giao dịch thu, phương thức thanh toán và biên nhận nộp tiền để không quy khoản giảm COD thành thiếu quỹ.

</details>

## Checklist nghiệm thu

- [ ] Tra từ mã kiện/lần giao ra đúng vận đơn và nghĩa vụ; một lần giao lại không tạo thêm khoản COD.
- [ ] Tách yêu cầu chưa duyệt, bản hiện hành, thời điểm hiệu lực và tiền thực thu; số tiền có đơn vị, phạm vi và cấu phần phí rõ ràng.
- [ ] Xác minh ở điểm trước gặp đã định, lưu phiên bản nguồn và kết quả; mất kết nối không được trả kết quả “không đổi”.
- [ ] Thay đổi tiền hoặc phạm vi hiển thị trước/sau; xác nhận đã xem gắn đúng người, phiên bản và lần giao, không suy từ quét mã.
- [ ] Bản đến sai thứ tự không ghi đè bản mới; thông báo lặp và quét trùng không nhân đôi nghĩa vụ hoặc khoản thu.
- [ ] Bản đổi khi đang xem hoặc trước thu được phát hiện; không âm thầm xác nhận phiên bản/số tiền khác với màn hình nhân viên đã xem.
- [ ] Giao một phần chỉ dùng phân bổ được duyệt; chưa có phân bổ thì giữ chờ, phần chưa giao/chưa thu vẫn được theo dõi riêng.
- [ ] Chính sách mất mạng và đường xử lý được kiểm thử; chờ COD không tự gán giao thất bại, hoàn hàng hoặc đã giao.
- [ ] Gửi lại cùng giao dịch trả kết quả cũ; cùng mã khác nội dung được báo xung đột, không sửa lịch sử; đã thanh toán nơi khác không thu thêm.
- [ ] Nhật ký quét, bằng chứng giao, giao dịch thu và bảng kê nối được bằng định danh; có phép thử tách thu thừa/thiếu với thiếu nộp, không bù chéo tùy tiện.
- [ ] COD 0 được phân biệt với thiếu dữ liệu; giao thành công vẫn cần bằng chứng bàn giao, không suy từ tiền thu.
- [ ] Màn hình và hồ sơ chỉ lộ dữ liệu người nhận/chứng từ theo quyền được cấp; chưa đủ bằng chứng thì ghi chờ xác minh, không tạo bằng chứng hoặc sửa lùi thời gian.

## Ghi nhớ

Điểm cốt lõi của kiểm tra COD trước gặp không phải là tải được một số tiền mới. Đó là bảo đảm **đúng nghĩa vụ, đúng phạm vi giao, đúng phiên bản có hiệu lực, đúng người đã nhận biết**, rồi tiếp tục kiểm soát tại lúc thu và đối soát theo tiền thực tế.

## Tài liệu tham khảo

- [Liên minh Bưu chính Thế giới — UPU](https://www.upu.int/): tra bộ Acts of the Union, Công ước và Convention Regulations ở phần dịch vụ thu hộ (cash-on-delivery), để đối chiếu điều kiện và trách nhiệm của dịch vụ bưu chính tương ứng. Quy định UPU không tự áp dụng cho mọi hợp đồng giao nhận nội địa; cần xác định đúng phạm vi dịch vụ trước khi viện dẫn.
- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): tra mô hình sự kiện, định danh và ngữ cảnh sự kiện để liên kết nhật ký quét/bàn giao với vận đơn và lần giao. EPCIS hỗ trợ dấu vết hàng hóa, không thay thế sổ nghĩa vụ hay chứng từ thu hộ.
- [IETF — RFC 9110, HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): tra mục 13 về yêu cầu có điều kiện, đặc biệt `If-Match`, làm căn cứ trao đổi với đội kỹ thuật về ngăn thao tác dựa trên phiên bản cũ. Đây là cơ chế hỗ trợ kiểm soát xung đột khi xác nhận COD, không tự quyết định quyền điều chỉnh hoặc quy tắc chống thu trùng.
