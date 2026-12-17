# Xác định quyền lợi theo hạng thành viên và khoảng hiệu lực

> **Trọng tâm bài học:** Xác định quyền lợi theo đúng kỳ hạng, khoảng chính sách và mốc chấp nhận để tính tiền từng dòng, phí giao cùng lượt có thể cam kết. **Nguyên tắc cốt lõi:** Hạng hiện tại không được viết lại quyền đã chốt của đơn; mọi yêu cầu lặp, hết hạn hay trả một phần phải giữ đúng căn cứ lịch sử, hạn mức và số tiền khách thực trả.

## Mục tiêu học tập

- Phân biệt kỳ hạng, hiệu lực quyền lợi, kỳ hạn mức và bản quyết định trên một đơn đã được chấp nhận.
- Xác định hạng tại mốc bắt đầu/kết thúc, quy đổi cùng thời điểm giữa UTC và UTC+7, phát hiện hở hoặc chồng kỳ.
- Tính giảm theo hạng, nền xét mã, phân bổ từng đơn vị và phần phí giao khách thật trả theo thứ tự đã đặc tả.
- Thiết kế kết quả có thể nghiệm thu khi hai yêu cầu tranh lượt cuối, ý định đặt được gửi lại hoặc thanh toán đến sau hạn.
- Đối chiếu số tiền hoàn từng phần, lượt giữ/đã dùng và điều chỉnh hồi tố mà không viết đè giao dịch gốc.

## 1. Một hạng thành viên không phải quyền giảm giá vô thời hạn

Khách có thẻ Vàng không đồng nghĩa mọi giỏ hàng của khách đều được giảm theo hạng Vàng. Quyền thực tế còn phụ thuộc lúc hạng có hiệu lực, mặt hàng được hưởng, phiên bản chương trình, hạn mức còn lại và thời điểm cửa hàng chấp nhận giao dịch. Cùng một khách có thể nhìn thấy giá Vàng ở giỏ lúc 23:59 nhưng không còn đủ điều kiện cho một đơn được xác nhận sau 00:00.

Ngược lại, một đơn đã được chấp nhận khi quyền Vàng còn hiệu lực không nên tự tăng tiền chỉ vì khách thanh toán hoặc nhận hàng sau ngày hết hạng. Việc có bảo lưu hay kiểm tra lại phải được chương trình quy định rõ, không thể để mỗi màn hình tự suy diễn. Bài học này tập trung vào cách đặc tả các quyết định đó trên dòng giỏ và dòng đơn, với số tiền và trạng thái có thể nghiệm thu.

Cần tách ít nhất bốn điều thường bị gom vào chữ “hạng”:

| Đối tượng | Câu hỏi cần trả lời | Không nên hiểu nhầm thành |
|---|---|---|
| Lịch sử hạng | Khách thuộc hạng nào ở một thời điểm xác định? | Một nhãn hiện tại dùng cho mọi giao dịch quá khứ |
| Chính sách quyền lợi | Hạng đó được giảm, miễn hay nhận gì trong phiên bản đang áp dụng? | Mọi khách cùng hạng đều có cùng quyền ở mọi thị trường |
| Quyền còn sử dụng được | Lượt, ngân sách hoặc mức giảm còn bao nhiêu trước giao dịch? | Số quyền được cấp ban đầu |
| Quyết định trên đơn | Chính xác dòng nào được hưởng bao nhiêu và vì sao? | Kết quả có thể tính lại từ danh mục hiện tại bất kỳ lúc nào |

Phân tích tốt phải trả lời được cả hai câu: **“Vì sao đơn được giảm 80.000 đồng?”** và **“Vì sao đơn khác của cùng khách không được giảm như vậy?”**. Một bảng hạng đẹp nhưng thiếu mốc kiểm tra, quy tắc xung đột và lịch sử sử dụng sẽ không đủ để trả lời.

## 2. Mô tả mỗi quyền lợi thành một quy tắc có phạm vi

Không bắt đầu bằng câu “Vàng giảm 8%”. Hãy xác định giảm 8% trên giá nào, dòng nào, tối đa bao nhiêu, có dùng cùng mã hay không và được chốt ở sự kiện nào. Quyền lợi vận chuyển, điểm hoặc quà cũng phải tách khỏi giảm giá hàng hóa vì chúng có đối tượng tính và nghĩa vụ hoàn khác nhau.

Một bộ đặc tả tối thiểu cho từng quyền lợi gồm:

| Thuộc tính | Nội dung cần chốt | Ví dụ của chính sách minh họa |
|---|---|---|
| Định danh quyền lợi | Mã ổn định và tên khách nhìn thấy | GOLD-MERCH-08, giảm hàng theo hạng Vàng |
| Đối tượng hưởng | Thành viên nào, kênh nào, cửa hàng nào | Tài khoản thành viên đã nhận diện, kênh trực tuyến của cửa hàng |
| Tập hàng hợp lệ | Mã hàng, nhóm hàng hoặc điều kiện loại trừ | Hai mã A và B trong ví dụ đều được hưởng; phí giao không thuộc nền hàng |
| Cơ sở tính | Giá gốc, giá đang bán hay tiền sau lớp giảm trước | Thành tiền sau giá bán thông thường, trước mã giảm cấp giỏ |
| Công thức và trần | Tỷ lệ, số tiền, số lượng, đơn vị giới hạn | 8% tiền hàng hợp lệ, tối đa 80.000 đồng mỗi đơn |
| Thứ tự ưu đãi | Xử lý khi có mã, combo hoặc ưu đãi khác | Giảm theo hạng trước; mã cấp giỏ xét ngưỡng trên tiền sau hạng |
| Hiệu lực chính sách | Mốc bắt đầu, kết thúc và phiên bản | Bản L1 áp dụng trong khoảng đã công bố |
| Mốc xác định hạng | Lấy hạng ở giỏ, nhận yêu cầu hay chấp nhận đơn | Lấy tại thời điểm chấp nhận đơn, không lấy giờ của thiết bị khách |
| Lượt và ngân sách | Cách giữ, tiêu dùng và trả lại | Quyền hỗ trợ giao một lượt mỗi tháng, có giữ lượt khi xác nhận |
| Điều chỉnh sau bán | Hủy, trả một phần, đổi hạng hoặc sửa dữ liệu | Giữ phân bổ đã chốt cho hàng còn lại trong ca trả thông thường |

Đây là **quy tắc được chọn cho bài học**, không phải mặc định chung của mọi nền tảng hay mọi chương trình thành viên. Khi phân tích một doanh nghiệp khác, người học phải lấy đúng chính sách của chương trình đó và chỉ ra các lựa chọn còn bỏ ngỏ.

Quyền lợi được gán cho hạng vẫn có thể bị giới hạn bởi sản phẩm hoặc kênh. Nếu Vàng giảm 8% cho đồ gia dụng nhưng không áp dụng thẻ quà tặng, dòng thẻ quà không được dùng làm nền giảm chỉ vì nằm trong cùng giỏ. Nếu một quyền lợi chỉ dùng tại cửa hàng trực tiếp, phiên mua trực tuyến không tự được hưởng. Cần ghi lý do không áp dụng đủ cụ thể để khách biết đó là loại trừ sản phẩm, khác kênh hay quyền đã hết hạn.

## 3. Biểu diễn khoảng hiệu lực để không có hai cách hiểu ở biên

### 3.1. Chọn khoảng nửa kín, nửa mở và một múi giờ nghiệp vụ

Trong bài này, khoảng hiệu lực được biểu diễn **[bắt đầu, kết thúc)**: có hiệu lực đúng tại mốc bắt đầu và không còn hiệu lực đúng tại mốc kết thúc. Quy ước này giúp hai kỳ nối tiếp nhau mà không trùng một thời điểm. Nếu nghiệp vụ công bố “đến hết ngày 30/11”, dữ liệu có thể biểu diễn mốc kết thúc là 00:00 ngày 01/12 theo múi giờ đã thống nhất, thay vì dùng 23:59:59 rồi bỏ sót phần nhỏ hơn một giây.

Ví dụ tài khoản M-17 có lịch sử sau; tất cả mốc hiển thị theo UTC+07:00:

| Mã kỳ hạng | Hạng | Bắt đầu bao gồm | Kết thúc không bao gồm |
|---|---|---|---|
| T-G-11 | Vàng | 2026-11-01 00:00:00+07:00 | 2026-12-01 00:00:00+07:00 |
| T-S-12 | Bạc | 2026-12-01 00:00:00+07:00 | 2027-01-01 00:00:00+07:00 |

Kết quả phải nhất quán:

- 2026-11-30 23:59:59+07:00 thuộc kỳ Vàng.
- 2026-12-01 00:00:00+07:00 thuộc kỳ Bạc, không thuộc kỳ Vàng.
- 2026-11-30 17:00:00Z là cùng thời điểm với 2026-12-01 00:00:00+07:00, nên cũng thuộc Bạc.
- Ngày “30/11” không đi kèm múi giờ và mốc chốt chưa đủ để xác định một giao dịch sát biên.

Giờ trên điện thoại của khách dùng để hiển thị, không làm căn cứ quyết định hạng. Nếu thiết bị chậm năm phút, khách không được kéo dài quyền Vàng thêm năm phút. Ghi nhận và so sánh thời điểm theo một quy ước thống nhất, đồng thời hiển thị mốc khách hiểu được.

### 3.2. Khoảng hạng và khoảng chương trình đều phải hợp lệ

Giả sử hạng Vàng của M-17 kéo dài cả tháng 11, nhưng một quyền tặng quà Vàng chỉ áp dụng từ ngày 20/11 đến trước ngày 25/11. Đơn ngày 27/11 vẫn có thể được giảm hàng theo hạng nhưng không có quà của đợt 20–24/11. Thời gian được hưởng một quyền không dài hơn giao của khoảng hạng và khoảng chính sách đó.

Mô tả logic bằng điều kiện nghiệp vụ:

```text
Đủ điều kiện quyền lợi tại t khi:
  thành viên được nhận diện và được phép hưởng tại t
  VÀ kỳ hạng phù hợp có start <= t < end
  VÀ phiên bản quyền lợi có start <= t < end
  VÀ kênh, cửa hàng, dòng hàng thỏa phạm vi
  VÀ lượt hoặc ngân sách có thể cam kết cho giao dịch.
```

Đủ thời gian không có nghĩa đủ toàn bộ điều kiện. Một hạng còn hiệu lực nhưng lượt hỗ trợ giao đã được đơn khác giữ không thể tiếp tục hứa miễn giao cho cả hai đơn.

### 3.3. Xử lý hở kỳ, trùng kỳ, gia hạn và thời gian ân hạn

| Tình huống dữ liệu | Quyết định cần đặc tả | Điều không được làm ngầm |
|---|---|---|
| Không có kỳ hạng bao phủ mốc chốt | Áp dụng hạng cơ sở nếu chính sách cho phép, hoặc báo chờ xác minh | Dùng kỳ gần nhất dù đã hết hạn |
| Hai kỳ cùng bao phủ và khác hạng | Đánh dấu xung đột, xử lý theo quy tắc ưu tiên đã duyệt hoặc chặn chốt quyền | Tự lấy hạng cao nhất vì “có lợi cho khách” |
| Gia hạn nối tiếp | Kỳ mới bắt đầu đúng cuối kỳ cũ hoặc cập nhật có lịch sử truy vết | Tạo hai kỳ hoạt động chồng nhau không giải thích |
| Khoảng ân hạn | Ghi rõ quyền nào được kéo dài, đến mốc nào và cho ai | Mặc định mọi quyền, mọi lượt đều được kéo dài |
| Dữ liệu hạng chưa đọc được | Giữ trạng thái chưa xác định và cho khách lựa chọn phù hợp chính sách | Tuyên bố hết quyền hoặc âm thầm tính giá cao hơn |

Thời gian ân hạn là một phần chính sách, không phải lý do để bỏ kiểm tra khoảng. Ví dụ cho phép duy trì giảm hàng thêm ba ngày nhưng không cấp lại lượt giao tháng mới thì phải mô tả hai quyền riêng. Không biến “gia hạn nhãn” thành “cấp mới mọi ngân sách”.

## 4. Chọn sự kiện quyết định quyền, không chọn tên màn hình

Các màn hình có thể gọi “đặt hàng”, “xác nhận” hay “hoàn tất” khác nhau. Phân tích cần định nghĩa sự kiện quan sát được. Trong bài này, **chấp nhận đơn** là lúc cửa hàng đã kiểm tra điều kiện mua, giữ được lượng hàng và quyền có hạn, chốt giá cùng bản hạng, rồi trả về một mã đơn thành công. Một yêu cầu vừa tới nhưng còn chờ xử lý chưa phải đã được chấp nhận.

| Mốc | Có thể tính gì? | Tính chất kết quả |
|---|---|---|
| Xem danh sách hoặc xem giỏ | Giá tham khảo theo hạng hiện biết | Tạm tính; chưa giữ hàng hoặc giữ lượt nếu chưa có cơ chế riêng |
| Đăng nhập hoặc đổi tài khoản | Nhận diện thành viên và tính lại giỏ | Không kế thừa quyền của tài khoản trước |
| Khách yêu cầu đặt | Kiểm tra lại điều kiện và thời hạn báo giá | Yêu cầu chưa chắc được chấp nhận |
| Chấp nhận đơn | Chốt kỳ hạng, chính sách, phân bổ, hàng và lượt | Cam kết được lưu cho đơn theo chính sách |
| Thanh toán xác nhận | Ghi nhận số đã trả và kết quả thực hiện cam kết | Không tự đổi hạng lịch sử của đơn |
| Hết hạn thanh toán | Hủy hoặc chuyển xử lý theo quy tắc | Có thể giải phóng hàng/lượt; không coi là đã giao dịch thành công |
| Hủy hoặc trả một phần | Tính phần hàng và quyền bị tác động | Dựa trên bản đã chốt, không đơn thuần lấy hạng hiện tại |

Mốc chốt có thể khác ở doanh nghiệp khác. Một nơi có thể chỉ chấp nhận đơn sau thanh toán; nơi khác nhận đơn COD trước. Điều quan trọng là **một định nghĩa duy nhất áp dụng xuyên kênh và trạng thái**, cùng quy tắc cho khoảng chờ giữa các sự kiện.

Nếu doanh nghiệp bảo đảm một báo giá trong hai phút kể từ lúc xem giỏ, cần ghi đó là quyền bảo lưu riêng. Báo giá phải có định danh, thời hạn, tập dòng và cách xử lý khi giỏ thay đổi; không chỉ hiển thị một giá rồi ngầm cho rằng giá đó giữ mãi. Bài này không giả định có báo giá bảo lưu trước chấp nhận đơn. Vì vậy, giỏ ở 23:59 không giữ quyền Vàng cho đơn được chấp nhận sau 00:00.

## 5. Từ quyền theo hạng đến số tiền từng dòng

### 5.1. Chốt thứ tự các lớp trước khi tính

Chính sách L1 dùng cho ví dụ chính được định nghĩa như sau:

1. Giá bán đã công bố của mỗi dòng tạo thành tiền hàng trước quyền lợi.
2. Hạng Vàng giảm 8% trên A và B, trần 80.000 đồng mỗi đơn; Bạc giảm 5%, trần 60.000 đồng mỗi đơn.
3. Mã C40 giảm 40.000 đồng khi tiền hàng hợp lệ **sau giảm theo hạng** đạt ít nhất 900.000 đồng. A và B đều được xét ngưỡng và nhận mã.
4. Mã C40 được chia cho các dòng theo tỷ lệ tiền sau hạng; phần dư đồng được phân theo quy tắc ổn định. Không tính mã lên phí giao.
5. Phí giao trong ca chính là 30.000 đồng. Vàng có quyền hỗ trợ tối đa 30.000 đồng, một lượt mỗi tháng theo lịch UTC+7, nếu còn lượt. Bạc không có quyền này trong L1.
6. Lượt hỗ trợ giao được giữ khi chấp nhận đơn, chuyển sang đã dùng khi kiện đầu tiên bàn giao cho đơn vị vận chuyển. Hủy toàn đơn trước bàn giao giải phóng lượt một lần; hủy sau đó hoặc trả hàng không cấp lại lượt theo chính sách minh họa này.
7. Với trả một phần thông thường sau giao, bảo lưu giá và phân bổ của từng đơn vị đã chốt; không thu hồi ngược giảm theo hạng, mã C40 hoặc hỗ trợ giao. Trường hợp gian lận hay sửa sai là luồng riêng, không gộp vào ca trả thông thường.

Chính sách này được nêu đủ để các phép tính có một đáp án. Nếu đổi quy tắc thứ 3 sang xét ngưỡng trước giảm theo hạng, một giỏ sát ngưỡng có thể cho kết quả khác. Nếu đổi quy tắc thứ 7 sang tính lại ngưỡng sau trả, phải thông báo và đặc tả phép tính mới thay vì lén dùng trong đáp án.

### 5.2. Giỏ mẫu và kết quả theo hai hạng

Giỏ của M-17 chỉ có hai dòng, không có thuế hoặc phụ phí cộng thêm trong phạm vi ví dụ:

| Dòng | Mã | Số lượng | Đơn giá | Thành tiền trước quyền lợi |
|---|---|---|---|---|
| L-A | A | 2 | 300.000đ | 600.000đ |
| L-B | B | 1 | 400.000đ | 400.000đ |
| Tổng | | 3 | | 1.000.000đ |

Với hạng Vàng còn hiệu lực và còn lượt hỗ trợ giao:

| Khoản | A: hai đơn vị | B: một đơn vị | Tổng |
|---|---|---|---|
| Thành tiền trước quyền lợi | 600.000đ | 400.000đ | 1.000.000đ |
| Giảm theo hạng 8% | 48.000đ | 32.000đ | 80.000đ |
| Sau giảm hạng | 552.000đ | 368.000đ | 920.000đ |
| Phân bổ C40 | 24.000đ | 16.000đ | 40.000đ |
| Khách trả tiền hàng | 528.000đ | 352.000đ | 880.000đ |

Nền xét C40 là 920.000 đồng nên đủ 900.000 đồng. Tỷ trọng sau hạng là 552:368 = 3:2, mã chia 24.000 và 16.000 đồng. Mỗi A có giảm hạng 24.000 đồng, mã 12.000 đồng và thực trả 264.000 đồng. B thực trả 352.000 đồng. Phí giao 30.000 đồng được hỗ trợ 30.000 đồng, khách trả giao 0 đồng. **Tổng phải trả là 880.000 đồng.**

Nếu cùng giỏ được chấp nhận ở kỳ Bạc, tính lại theo đúng Bạc:

| Khoản | A: hai đơn vị | B: một đơn vị | Tổng |
|---|---|---|---|
| Giảm theo hạng 5% | 30.000đ | 20.000đ | 50.000đ |
| Sau giảm hạng | 570.000đ | 380.000đ | 950.000đ |
| Phân bổ C40 | 24.000đ | 16.000đ | 40.000đ |
| Khách trả tiền hàng | 546.000đ | 364.000đ | 910.000đ |

Thêm phí giao khách trả 30.000 đồng, **tổng phải trả là 940.000 đồng**. Không có chuyện chỉ đổi nhãn thành Bạc nhưng vẫn giữ hỗ trợ giao Vàng, hoặc đổi tỷ lệ hạng mà quên xét lại ngưỡng mã. Khách phải được thấy thay đổi trước khi chấp nhận giá mới theo luồng đã chọn; không được thu thêm 60.000 đồng mà không thể hiện sự khác biệt.

Nếu tỷ lệ làm phát sinh phần lẻ, cần chọn đơn vị làm tròn và khóa nhận phần dư cố định. Tổng giảm theo hạng không vượt trần, tổng phân bổ bằng đúng mức giảm được chốt, và một đơn vị không có tiền hàng âm. Không dùng thứ tự dòng đang hiển thị làm thứ tự phân dư nếu khách sắp xếp lại giỏ có thể làm thay đổi kết quả.

## 6. Ví dụ hoàn chỉnh: qua nửa đêm nhưng không làm mất bản chốt

### 6.1. Dữ kiện và nhánh thành công

Tiếp tục dùng giỏ 2 A và 1 B, tài khoản M-17, kỳ T-G-11, chính sách L1 và mã C40. Hàng mua đủ để giữ cho đơn này. Quyền hỗ trợ giao của tháng 11 còn một lượt. Giả sử cửa hàng đã cung cấp đầy đủ thông tin và khách đồng ý đặt theo kết quả 880.000 đồng. Dòng thời gian sau là **một giao dịch**, còn các nhánh khác ở mục sau độc lập với giao dịch đó.

| Sự kiện | Thời điểm UTC+7 | Quyết định và kết quả phải lưu |
|---|---|---|
| Xem giỏ | 30/11/2026 23:59:50 | Tạm tính Vàng: hàng 880.000đ, giao khách trả 0đ; chưa giữ lượt |
| Gửi yêu cầu K-17 | 30/11/2026 23:59:56 | Bắt đầu xử lý một ý định đặt; chưa tuyên bố thành công |
| Chấp nhận đơn O-17 | 30/11/2026 23:59:58 | Chốt T-G-11/L1, giữ 2 A và 1 B, giữ một lượt giao tháng 11; phải trả 880.000đ |
| Thanh toán thành công | 01/12/2026 00:00:05 | Ghi đã thu 880.000đ cho O-17; không tính lại Bạc |
| Gửi lại K-17 | 01/12/2026 00:00:07 | Trả lại O-17 và kết quả cũ; không tạo đơn/lượt/giữ hàng mới |
| Bàn giao kiện đầu | 01/12/2026 09:00:00 | Lượt giao đã giữ của tháng 11 chuyển thành đã dùng; không trừ thêm lượt tháng 12 |
| Giao đủ | 02/12/2026 | Ghi hoàn thành thực hiện hàng; giữ nguyên phân bổ tiền |

Sau 00:00, hồ sơ hiện tại của M-17 là Bạc. Màn hình tài khoản có thể hiển thị Bạc, trong khi đơn O-17 hiển thị “đã áp dụng Vàng tại 23:59:58 ngày 30/11”. Hai kết quả không mâu thuẫn. Một cái nói về hiện tại, một cái giải thích cam kết của giao dịch đã xảy ra.

Hạn mức tháng cũng phải bám đúng kỳ đã giữ. Bàn giao trong tháng 12 không được vừa tiêu lượt giữ tháng 11 vừa tạo khoản dùng mới tháng 12. Việc tháng 12 có thêm quyền nào phụ thuộc hạng và chính sách tháng 12, không được suy từ lần giao đang hoàn thành.

### 6.2. Nhánh đơn được chấp nhận sau khi hết Vàng

Đây là nhánh thay thế từ giỏ ban đầu, **không cộng vào lịch sử O-17**. Khách vẫn xem giỏ lúc 23:59:50 nhưng xử lý đặt chậm và đến 00:00:01 ngày 01/12 mới có thể chấp nhận.

Tại mốc đó, kỳ Bạc đã có hiệu lực. Nếu khách chưa đồng ý mức 940.000 đồng, cửa hàng trả về kết quả cần xác nhận lại giá, nêu rõ giảm hàng thay đổi từ 80.000 xuống 50.000 đồng và không còn hỗ trợ giao 30.000 đồng. Không được nhận 880.000 đồng rồi coi 60.000 đồng là công nợ ngầm. Không có báo giá bảo lưu nên giờ xem giỏ không kéo dài Vàng.

Nếu có cơ chế giữ hàng tạm trong lúc xác nhận lại, phải ghi rõ thời hạn và giải phóng khi khách từ chối. Một kết quả cần xác nhận lại không được được trình bày là đơn đã thành công có quyền Vàng.

### 6.3. Nhánh hết hạn thanh toán và thông báo trả tiền đến muộn

Đây cũng là nhánh độc lập. Giả sử đơn đã được chấp nhận trước nửa đêm theo Vàng, nhưng quy định thời hạn thanh toán kết thúc lúc 00:05 và chưa nhận xác nhận thành công. Đơn bị hủy theo quy tắc, hàng cùng lượt giao chưa tiêu được giải phóng đúng một lần.

Nếu 00:06 mới nhận thông báo tiền, không tự phục hồi đơn Vàng rồi giành lại lượt đã cấp cho người khác. Phải xác định khoản thu thuộc đơn đã hủy, đưa vào nhánh đối soát/hoàn hoặc đề nghị giao dịch mới theo chính sách. Giao dịch mới phải xét lại hạng, tồn và quyền ở mốc mới; không phải bản sao đương nhiên có điều kiện cũ. Bài này không giả định có cơ chế tái kích hoạt tự động.

### 6.4. Vì sao cần giữ các bản chốt riêng?

- **Kỳ hạng** giải thích khách đủ điều kiện tại mốc chấp nhận, không bị mất khi nhãn hiện tại thay đổi.
- **Phiên bản quyền lợi** giải thích công thức 8%, trần 80.000 đồng và thứ tự C40 ngay cả khi chương trình sau này đổi.
- **Phân bổ từng đơn vị** giải thích tiền hoàn khi khách chỉ trả một A, không phải dựng lại bằng giá hiện tại.
- **Sổ lượt và liên kết đơn** chứng minh chỉ một đơn giữ được lượt cuối, và gửi lại không tiêu thêm.

Lưu một chuỗi “Vàng” mà không lưu các căn cứ trên chưa đủ để đối soát. Ngược lại, sao chép mọi dữ liệu hồ sơ cá nhân vào đơn cũng không cần thiết; chỉ cần các định danh, mốc và kết quả phục vụ quyết định cùng lịch sử truy vết thích hợp.

### 6.5. Sản phẩm đầu ra: sổ quyết định và bộ nghiệm thu của O-17

Bộ quy tắc L1, bảng phân bổ ở mục 5 và lịch sử dưới đây tạo thành **một đặc tả có đầu ra để đối chiếu**, không chỉ là ảnh màn hình nhãn Vàng. Tiếp tục nhánh thành công: sau giao đủ, một A cụ thể được duyệt trả; phí giao khách trả bằng 0, không thu hồi ưu đãi theo L1. Định danh đơn vị A-1/A-2 được gắn vào L-A để không xử lý hai lần cùng đơn vị; R-A1 là hồ sơ trả A-1, F-A1 là nghĩa vụ hoàn tương ứng. Việc hoàn thành nhập kho còn tùy kiểm phẩm, không phải điều kiện tự suy từ trạng thái hoàn tiền.

| Mốc đối chiếu | Cam kết hạng/tiền của O-17 | Hàng và lượt hỗ trợ giao | Thu/hoàn cần chứng minh |
|---|---|---|---|
| Chấp nhận 23:59:58 | T-G-11, L1; A-1 264.000đ, A-2 264.000đ, B 352.000đ; giao 0đ | Giữ 2 A và 1 B, một lượt tháng 11 gắn O-17 | Phải trả 880.000đ; chưa suy ra đã thu |
| Thu thành công sau 00:00 | Bản chốt không đổi dù hồ sơ hiện tại Bạc | Giữ đúng hàng/lượt đã cam kết | Thực thu 880.000đ; thông báo cùng giao dịch không cộng lần hai |
| Gửi lại K-17 | Cùng O-17, cùng phân bổ | Không có bộ giữ hay lượt thứ hai | Không có khoản thu mới do gửi lại ý định |
| Kiện đầu bàn giao trong tháng 12 | Tiếp tục hiển thị căn cứ Vàng của giao dịch | Lượt tháng 11: giữ → đã dùng một lần; không tiêu lượt tháng 12 | Không tăng phải trả do xuống hạng hoặc đổi tháng |
| Giao đủ, duyệt trả A-1 | Hạn mức tiền hàng của A-1 là 264.000đ | R-A1 gắn đúng A-1; không trả lại lượt đã dùng | F-A1 duyệt 264.000đ; chưa coi là đã hoàn thành |
| F-A1 đang chờ kết quả | A-2 và B giữ giá 264.000đ + 352.000đ | Đơn vị A-1 đã có hồ sơ đang xử lý, hồ sơ khác phải bị phân xử | Hạn mức 264.000đ đã được giữ cho F-A1; không tạo khoản hoàn song song cho A-1 |
| Xác nhận F-A1 thành công, rồi gửi lặp | Tổng tiền hàng gốc 880.000đ, phần hàng giữ 616.000đ | Lượt tháng 11 vẫn đã dùng; hàng nhận lại chờ quyết định kiểm phẩm nếu chưa xong | Tổng hoàn thành 264.000đ duy nhất; tiền ròng 616.000đ, khoản đang chờ của F-A1 bằng 0 |

Một đầu ra nghiệm thu tối thiểu phải liên kết được **K-17 → O-17 → T-G-11/L1 → A-1/A-2/B → R-A1/F-A1**, cùng định danh lượt của tháng 11. Mỗi màn hình có thể trình bày khác nhau, nhưng các giá trị đối soát phải khớp. Không cần đưa toàn bộ hồ sơ cá nhân vào bộ dữ kiện này.

| Mã | Given — Điều kiện | When — Sự kiện | Then — Kết quả quan sát được |
|---|---|---|---|
| GWT-01 | M-17 đủ Vàng tại 23:59:58, L1 còn hiệu lực, đủ hàng và lượt | K-17 được chấp nhận | Có đúng O-17 giá 880.000đ và một lượt tháng 11 đang giữ; lưu kỳ hạng, phiên bản, phân bổ |
| GWT-02 | O-17 đã được chấp nhận trước biên và còn hạn thanh toán | Xác nhận thu 880.000đ sau 00:00 | Ghi thu một lần, giữ bản Vàng; không yêu cầu thêm 60.000đ theo giá Bạc |
| GWT-03 | K-17 đã có O-17 | Gửi lại cùng K-17 sau khi hồ sơ chuyển Bạc | Trả O-17 và kết quả đã chốt; không cấp thêm lượt, giữ hàng hoặc đơn |
| GWT-04 | O-17 đang giữ lượt tháng 11, chưa bàn giao | Nhận hai xác nhận cùng kiện đầu bàn giao tháng 12 | Chuyển chính lượt tháng 11 thành đã dùng một lần; không tạo khoản dùng tháng 12 |
| GWT-05 | Giao đủ, A-1 được duyệt trả, phân bổ A-1 là 264.000đ | R-A1 tạo F-A1 rồi nhận xác nhận hoàn thành hai lần | Hoàn duy nhất 264.000đ, phần giữ 616.000đ; không trả 30.000đ hỗ trợ giao, không cấp lại lượt |
| GWT-06 | Nhánh độc lập 6.2: chưa chấp nhận, không bảo lưu báo giá; đã sang Bạc | Có thể xử lý tại 00:00:01 | Đề nghị xác nhận 940.000đ trước khi chấp nhận/thu theo giá mới; không tạo đơn Vàng giả |
| GWT-07 | Nhánh độc lập 6.3: đơn đã hủy do hết hạn, hàng/lượt đã giải phóng | Nhận khoản thu đến muộn | Liên kết khoản thu với đơn đã hủy để đối soát/hoàn theo quy tắc; không tự giành lại hàng hoặc phục hồi Vàng |
| GWT-08 | Nhánh độc lập: hai ý định mới tranh một lượt còn lại tại cùng kỳ hợp lệ | Cả hai đề nghị hỗ trợ giao | Tối đa một đơn cam kết được lượt; đơn còn lại nhận phương án cần đồng ý, không tự chịu phí mới |

GWT-01 đến GWT-05 là diễn tiến chính. GWT-06 đến GWT-08 là **nhánh thay thế độc lập**, không cộng số tiền, lượt hoặc tồn của chúng vào sổ O-17. Các điểm thiết kế ở mục 6.4 giải thích vì sao sổ tách căn cứ thời gian, công thức, phân bổ và lượt: thiếu một trục sẽ không thể chứng minh đầy đủ các kết quả trên.

## 7. Nâng hạng, hạ hạng và thay đổi chính sách trong khi đơn đang mở

### 7.1. Hiệu lực nghiệp vụ khác với lúc hệ thống nhận dữ liệu

Một điều chỉnh có thể được ghi nhận hôm nay nhưng có hiệu lực từ thời điểm trước đó. Khi đó cần phân biệt:

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| Hiệu lực hạng | Từ khi khách thực sự thuộc hạng theo chính sách | Vàng bắt đầu 00:00 ngày 10/12 |
| Ghi nhận thay đổi | Khi hệ thống nhận/ghi thông tin | Nhận kết quả xét hạng lúc 00:03 ngày 10/12 |
| Mốc chấp nhận đơn | Khi quyền của giao dịch được quyết định | Đơn được chấp nhận lúc 00:01 ngày 10/12 |
| Mốc xử lý điều chỉnh | Khi nghiệp vụ giải quyết sai lệch đã phát sinh | Đối soát đơn sau khi nhận lịch sử đúng |

Không âm thầm viết lại đơn đã chốt theo bản mới. Cần nêu chính sách cho trường hợp dữ liệu đến chậm: chờ xác minh trước chấp nhận, cho hoàn chênh lệch theo điều chỉnh có phê duyệt, hay áp dụng cơ chế khác đã công bố. Nếu quyền quyết định phụ thuộc lịch sử chưa chắc chắn, giao diện không được giả vờ rằng hạng cơ sở là kết quả chắc chắn.

Một điều chỉnh hoàn chênh lệch cần có định danh riêng, lý do, số tiền và kiểm tra đã xử lý; chạy lại tác vụ đối soát không được hoàn lần nữa. Bản gốc và bản điều chỉnh phải đối chiếu được, thay vì xóa dấu vết của quyết định ban đầu.

### 7.2. Không cho đơn tự nâng hạng để giảm chính nó nếu chưa có quy tắc

Giả sử khách Bạc cần thêm 500.000 đồng doanh số được công nhận để lên Vàng. Một giỏ mới đủ lớn không đương nhiên được dùng hạng Vàng cho chính giỏ đó. Phải chốt doanh số được công nhận ở bước nào: đặt, thanh toán, giao thành công hay hết thời hạn trả; có trừ đơn hủy và trả hay không.

Trong ví dụ này, hạng dùng cho đơn lấy từ kỳ đã có hiệu lực **trước quyết định chấp nhận**, không lấy hạng dự kiến do chính đơn đang xét tạo ra. Nếu đơn đó làm đủ điều kiện, hạng mới có hiệu lực cho giao dịch sau theo kỳ được cấp. Điều này tránh vòng lặp: giảm nhiều hơn làm doanh số ròng giảm, rồi không đủ nâng hạng, rồi lại giảm ít hơn.

Nếu doanh nghiệp chủ động cho hưởng ngay trong đơn đạt ngưỡng, đó là một quy tắc khác cần xác định nền doanh số, cách giải vòng phụ thuộc và kết quả khi đơn bị trả. Không thể chỉ ghi “tự động nâng hạng” rồi bỏ qua phép tính.

### 7.3. Hạ hạng không tự sửa giá của đơn cũ

Khách chuyển từ Vàng sang Bạc trong lúc đơn O-17 chờ giao không làm phần hàng 880.000 đồng biến thành 910.000 đồng. Hủy một phần hay thay sản phẩm có thể làm phát sinh quyết định giá mới, nhưng phải nêu rõ phạm vi: phần cũ giữ giá, phần thêm mới xét hạng tại mốc mới, hay toàn bộ đơn cần báo giá lại.

Một cách đặc tả có thể là: không sửa dòng đã chốt; phần mua thêm tạo giao dịch mới và xét quyền tại thời điểm mới. Nếu cho chỉnh đơn, cần phân biệt giảm số lượng của dòng cũ với thêm đơn vị sau hết hạng. Không cho khách sửa số lượng 1 thành 100 rồi coi 99 đơn vị mới cũng đã được Vàng giữ giá từ hôm trước nếu chính sách không bảo lưu như vậy.

## 8. Lượt cuối, hàng cuối và yêu cầu gửi lại

### 8.1. Lượt hiển thị còn không phải lượt đã được cấp cho đơn

M-17 còn một lượt hỗ trợ giao tháng 11, đồng thời mở hai giỏ ở điện thoại và máy tính. Cả hai cùng hiển thị còn lượt là có thể xảy ra ở bước tạm tính. Khi đặt đồng thời, chỉ một đơn được giữ lượt cuối. Đơn còn lại phải nhận kết quả không có lượt hoặc đề nghị giá mới, không được cùng thành công với hai khoản hỗ trợ 30.000 đồng.

Quyền dùng lượt cần gắn với thành viên thực, quyền lợi, kỳ hạn mức và mã đơn/ý định đặt. Không tách hạn mức chỉ vì khách chuyển thiết bị hoặc đăng xuất rồi đăng nhập lại. Khi hợp nhất tài khoản, phải có quy tắc đối chiếu các lượt đã dùng, không coi hai lịch sử là hai bộ lượt mới; việc hợp nhất không tự tính lại tiền đơn quá khứ.

### 8.2. Một ý định đặt chỉ có một bộ tác động

Khách bấm hai lần hoặc đường truyền khiến phản hồi bị mất không phải hai ý định mua độc lập. Khi nhận lại K-17, hệ thống phải tra và trả kết quả của K-17, không tạo O-18 để trừ thêm tiền hoặc lượt. Nếu khách thay giỏ sau đó, cần một ý định mới hoặc quy tắc báo xung đột, không tái dùng K-17 với dữ kiện khác mà trả lời thành công mơ hồ.

| Thao tác lặp | Kết quả đúng | Dấu hiệu sai |
|---|---|---|
| Cùng K-17, cùng dữ kiện | Cùng O-17, cùng phân bổ và lượt | Hai đơn hoặc hai khoản giữ |
| Cùng K-17, khác dòng hàng | Báo dữ kiện không khớp hoặc xử lý theo hợp đồng đã chốt | Ghi đè đơn cũ hoặc âm thầm tính lại |
| Thông báo thanh toán lặp | Một khoản thu nghiệp vụ cho cùng kết quả | Tổng đã thu tăng hai lần |
| Hủy đơn lặp | Một lần giải phóng hàng/lượt chưa tiêu | Lượt khả dụng tăng quá mức cấp |
| Xác nhận bàn giao lặp | Lượt giữ chuyển đã dùng một lần | Vừa giữ vừa dùng hoặc trừ tiếp lượt |

### 8.3. Hàng và quyền phải đi đến kết quả nhất quán

Nếu giữ được lượt giao nhưng không giữ được món A cuối cùng, không được để lượt mắc kẹt ở một đơn thất bại không có thời hạn giải phóng. Nếu giữ được hàng nhưng mất lượt, phải chọn một kết quả có thể giải thích: xin khách đồng ý trả giao, hủy theo lựa chọn của khách, hoặc dùng chính sách bù được phê duyệt. Không tự thu thêm phí chỉ vì lượt đã hết giữa hai bước.

Nghiệp vụ cần một trạng thái trung gian và thời hạn nếu hai quyết định chưa thể hoàn tất cùng lúc. Tiêu chí nghiệm thu không nhất thiết chỉ định kỹ thuật khóa hay cơ sở dữ liệu, nhưng phải đòi hỏi kết quả: không bán vượt hàng, không cấp vượt lượt, không thu hai lần và không giữ vô thời hạn sau thất bại.

```mermaid
flowchart TD
    A["Nhận yêu cầu đặt và định danh ý định"] --> B{"Đã có kết quả cho ý định này?"}
    B -- "Có" --> C["Trả kết quả cũ, không thêm tác động"]
    B -- "Chưa" --> D["Xác định mốc chấp nhận, kỳ hạng và chính sách"]
    D --> E{"Dữ kiện hạng và phạm vi hợp lệ?"}
    E -- "Không rõ hoặc xung đột" --> F["Chờ xác minh hoặc báo chưa thể chốt quyền"]
    E -- "Có" --> G["Tính từng dòng, mã và phí khách trả"]
    G --> H{"Giá thay đổi so với khách đồng ý?"}
    H -- "Có" --> I["Yêu cầu xác nhận lại, không thu thêm ngầm"]
    H -- "Không" --> J{"Có thể cam kết đủ hàng và lượt?"}
    J -- "Không" --> K["Giải phóng phần tạm giữ và trả phương án rõ ràng"]
    J -- "Có" --> L["Lưu đơn, phân bổ, kỳ hạng và lượt giữ"]
    L --> M["Theo dõi thanh toán, bàn giao, hủy và trả"]
```

Sơ đồ thể hiện thứ tự quyết định nghiệp vụ, không phải cam kết rằng hạng được đọc một lần rồi mốc chấp nhận có thể kéo dài vô hạn. Nếu xử lý vượt mốc hiệu lực trước khi chấp nhận, phải xác nhận lại điều kiện tại mốc chốt thật. Mọi phần giữ tạm cần có kết quả kết thúc và thời hạn rõ.

## 9. Hủy, trả một phần và đối soát quyền đã hưởng

### 9.1. Tính tiền hoàn từ đơn vị đã chốt

Trở lại **nhánh thành công O-17**, khách đã trả 880.000 đồng, nhận đủ hai A và một B; sau đó được duyệt trả một A. Chính sách L1 bảo lưu phân bổ, không thu hồi ngược ưu đãi cho ca trả thông thường và không hoàn phí nào khách chưa trả.

| Đối tượng | Số tiền đã trả được gán | Sau khi trả một A |
|---|---|---|
| A thứ nhất | 264.000đ | Được hoàn 264.000đ khi đủ điều kiện hoàn |
| A thứ hai | 264.000đ | Khách giữ, không tính lại theo Bạc |
| B | 352.000đ | Khách giữ, không phân lại mã |
| Phí giao khách đã trả | 0đ | Không sinh khoản hoàn 30.000đ giả |
| Tổng | 880.000đ | 264.000đ hoàn, 616.000đ còn gắn với hàng giữ |

Kiểm tra bảo toàn: 264.000 + 264.000 + 352.000 = 880.000 đồng. Sau hoàn thành lần một, tiền khách còn chịu cho hàng giữ là 616.000 đồng; nếu trả tiếp toàn bộ hàng còn lại theo cùng chính sách thì tổng tiền hàng được hoàn tối đa thêm 616.000 đồng. Không lấy đơn giá niêm yết 300.000 đồng hoàn cho A, cũng không lấy giá Bạc hiện tại 273.000 đồng.

Tiền hoàn được duyệt, tiền đang gửi yêu cầu hoàn và tiền đã hoàn thành là ba số khác nhau. Khi hai hồ sơ trả cùng yêu cầu hoàn một A, cần giữ hạn mức hoàn cho đúng đơn vị hoặc xử lý xung đột; không đợi đến lúc cả hai đều hoàn xong mới nhận ra vượt 264.000 đồng. Hồ sơ gửi lại phải trả kết quả cũ hoặc trạng thái hiện có, không tạo khoản hoàn mới.

Việc nhận lại A không đồng nghĩa A trở lại khả dụng để bán. Kiểm phẩm quyết định nhập lại kho nào và trạng thái nào; điều đó độc lập với hạng hiện tại và với số tiền hoàn từ bản chốt.

### 9.2. Hủy trước bàn giao và trả sau bàn giao khác nhau ở lượt

- Nếu O-17 hủy toàn đơn trước khi bàn giao kiện đầu, giải phóng lượng chưa giao và một lượt đang giữ của tháng 11, đúng một lần. Lượt được trả về kỳ cũ; tháng cũ đã kết thúc không có nghĩa khách được tặng thêm một lượt tháng mới.
- Nếu đã bàn giao kiện đầu, lượt chuyển thành đã dùng. Hủy phần còn lại hoặc trả hàng không cấp lại lượt theo L1; cần lưu lý do để vận hành giải thích.
- Nếu chỉ hủy một phần nhưng đơn vẫn có kiện giao, lượt hỗ trợ vẫn phục vụ chính đơn đó, không được vừa giữ cho phần còn lại vừa trả để đơn khác dùng.
- Nếu giao tách hai kiện do cửa hàng tổ chức, quyền hỗ trợ theo **đơn**, không trừ hai lượt chỉ vì có hai kiện. Nếu chính sách tính theo kiện, đó là quy tắc khác phải công bố và đặc tả riêng.

Lượt giải phóng có thể không còn sử dụng được vì kỳ đã qua, nhưng sổ vẫn cần đúng để đối soát. Không xóa lịch sử giữ và giải phóng chỉ vì tổng hiện tại của tháng đã hết không còn được hiển thị.

### 9.3. Không trộn quyền lợi, điểm và công nợ

Nếu chương trình còn có điểm thưởng, cần xác định phần điểm nào được cấp, đang chờ, đã sử dụng hoặc thu hồi; không mặc định mỗi lần giảm giá đều là tiêu điểm. Nếu trả hàng làm hạ doanh số xét hạng, kỳ hạng tương lai có thể cần điều chỉnh theo chính sách, nhưng không tự biến thành khoản nợ tiền hàng của O-17.

Với đơn COD tương tự, số cần thu phải là tiền ròng đã chốt, không phải tổng giá niêm yết rồi nhờ người giao hàng tự trừ. Nếu hủy một phần trước thu, điều chỉnh số còn được phép thu; không gọi đó là hoàn tiền khi chưa thu. Sổ quyền hạng và sổ thu/hoàn phải liên kết được nhưng không thay thế nhau.

## 10. Dữ liệu và cách giải thích cần giữ theo giao dịch

Chỉ lưu kết quả giảm 80.000 đồng không đủ. Cần giữ căn cứ tối thiểu để tái hiện quyết định, kiểm tra hạn mức và xử lý phần hàng thay đổi mà không phụ thuộc các bảng hiện tại đã sửa.

| Nhóm dữ kiện | Nội dung cần truy vết | Mục đích đối soát |
|---|---|---|
| Thành viên | Định danh thành viên ổn định, trạng thái tại mốc quyết định | Không nhầm tài khoản đăng nhập khác hoặc mất lịch sử do đổi thiết bị |
| Kỳ hạng | Mã kỳ, hạng, khoảng hiệu lực, nguồn và phiên bản lịch sử | Giải thích Vàng trên đơn khi hồ sơ hiện tại là Bạc |
| Thời gian | Mốc chấp nhận, múi giờ hiển thị, thời điểm ghi nhận thay đổi liên quan | Phân biệt sát biên và dữ liệu đến chậm |
| Chính sách | Mã phiên bản, phạm vi hàng/kênh, thứ tự lớp, trần, nền xét ngưỡng | Không dùng chương trình mới tính lại đơn cũ |
| Dòng hàng | Định danh dòng/đơn vị, số lượng, giá, phần giảm hạng và mã | Tính tiền giữ, hủy, hoàn từng phần |
| Phí | Phí niêm yết, phần hỗ trợ, phần khách thật sự trả | Không hoàn khoản hỗ trợ như tiền khách đã trả |
| Lượt | Quyền lợi, kỳ hạn mức, giữ/dùng/giải phóng, liên kết đơn và sự kiện | Ngăn vượt lượt và phục hồi lặp |
| Ý định giao dịch | Định danh ý định, dữ kiện đã chốt, mã đơn và kết quả | Nhận biết gửi lại và xung đột dữ kiện |
| Sau bán | Hồ sơ hủy/trả, đơn vị bị tác động, hạn mức hoàn, trạng thái thu/hoàn | Không hoàn vượt hoặc hoàn lặp |
| Điều chỉnh ngoại lệ | Căn cứ, người/quy trình phê duyệt, chênh lệch và định danh xử lý | Sửa sai có dấu vết thay vì viết đè lịch sử |

Ở giỏ hàng, cách giải thích nên chỉ rõ “giá tạm tính theo Vàng, kiểm tra lại khi xác nhận” nếu đúng chính sách. Ở đơn đã nhận, nên chỉ rõ hạng và quyền **đã áp dụng**, cùng tiền từng dòng. Với không đủ lượt, nói “lượt đang được giữ ở đơn O-x” nếu quyền truy cập cho phép, hoặc ít nhất phân biệt đang giữ với đã dùng. Tránh thông báo chung “mã không hợp lệ” cho một vấn đề do kỳ hạng hoặc lượt giao.

Quyền truy cập vận hành cũng phải theo nhu cầu công việc. Nhân viên kiểm tiền cần biết căn cứ và kết quả của đơn, không nhất thiết thấy toàn bộ lịch sử tài khoản khác. Việc giải thích không yêu cầu sao chép dữ liệu cá nhân thừa vào chứng từ của khách.

## 11. Ma trận nghiệm thu theo kết quả nhìn thấy được

Các ca dưới đây dùng chính sách đã nêu, trừ khi ca tự ghi điều kiện khác. Mỗi ca độc lập, không cộng lượt, tiền hoặc tồn của các ca khác vào cùng một lịch sử.

| Mã | Điều kiện và sự kiện | Kết quả cần chứng minh |
|---|---|---|
| AC01 | Chấp nhận đúng mốc bắt đầu kỳ Vàng | Được xét Vàng, không bỏ một đơn vị thời gian đầu kỳ |
| AC02 | Chấp nhận đúng 00:00 ngày 01/12 trong lịch mẫu | Thuộc Bạc; không còn Vàng |
| AC03 | Hai cách biểu diễn UTC và UTC+7 cho cùng mốc | Cho cùng kỳ hạng và kết quả tiền |
| AC04 | Thiết bị khách lùi năm phút | Không kéo dài kỳ Vàng theo đồng hồ thiết bị |
| AC05 | Xem giỏ trước hết hạn, chấp nhận sau hết hạn | Tính Bạc, 940.000đ cho giỏ mẫu; cần xác nhận giá mới, không thu thêm ngầm |
| AC06 | O-17 chấp nhận trước hết hạn, thanh toán sau nửa đêm | Giữ 880.000đ và kỳ T-G-11; không tính lại Bạc |
| AC07 | Hạng hợp lệ nhưng chương trình quyền quà đã kết thúc | Không cấp quà hết kỳ; quyền giảm hàng độc lập vẫn được xét |
| AC08 | Có dòng loại trừ quyền giảm hạng | Dòng đó không nhận giảm; nền và trần tính trên tập hợp lệ |
| AC09 | Giảm theo hạng làm tiền xuống dưới ngưỡng mã | Mã không được áp dụng theo nền sau hạng; giải thích đúng lý do |
| AC10 | Hai kỳ khác hạng chồng lên mốc chốt | Phát hiện xung đột, không âm thầm chọn một hạng |
| AC11 | Không đọc được dữ kiện hạng | Không khẳng định khách mất quyền; theo nhánh chờ/xử lý đã định |
| AC12 | Hai giỏ tranh một lượt hỗ trợ cuối | Tối đa một đơn giữ được lượt; đơn kia không tự thu thêm phí |
| AC13 | Cùng K-17 được gửi lại sau khi đổi kỳ | Cùng O-17, số tiền và lượt; không dựng giao dịch mới theo Bạc |
| AC14 | Cùng K-17 nhưng thay số lượng | Báo không khớp hoặc theo quy tắc đã đặc tả; không viết đè kết quả cũ |
| AC15 | Có lượt nhưng không giữ được A cuối | Không có đơn thành công thiếu hàng; phần giữ tạm được giải phóng đúng quy tắc |
| AC16 | Hủy toàn đơn hai lần trước bàn giao | Một lần giải phóng lượt và hàng; không tăng lượt vượt số đã cấp |
| AC17 | Giữ lượt tháng 11, bàn giao tháng 12 | Tiêu chính lượt tháng 11 đã giữ, không trừ thêm tháng 12 |
| AC18 | Giao tách hai kiện cho một đơn | Một lượt theo phạm vi đơn của L1; không nhân đôi theo kiện |
| AC19 | Trả một A của O-17 khi khách hiện là Bạc | Hoàn 264.000đ; phần giữ 616.000đ; không tính bằng giá hiện tại |
| AC20 | Gửi lại hồ sơ trả hoặc thông báo hoàn | Không thêm tiền hoàn; giữ đúng trạng thái cùng hồ sơ |
| AC21 | Đơn hết hạn bị hủy, thanh toán đến muộn | Không tự phục hồi Vàng hoặc giành lại hàng/lượt; có nhánh đối soát khoản thu |
| AC22 | Nâng hạng phát sinh do doanh số của chính đơn | Không tự áp Vàng cho đơn theo quy tắc đang dùng; kỳ mới chỉ dùng từ mốc được cấp |
| AC23 | Đơn cũ và chính sách L2 thay L1 | Đơn cũ giữ căn cứ L1; giao dịch mới xét bản hợp lệ mới |
| AC24 | Sửa hạng có hiệu lực hồi tố và chạy lại điều chỉnh | Có hồ sơ chênh lệch truy vết; một chênh lệch không hoàn lặp |

Các ca thời gian cần kiểm tra thêm ngay trước và ngay sau biên, không chỉ đúng ngày. Các ca đồng thời cần chứng minh cả trạng thái cuối lẫn trạng thái đang giữ: hai yêu cầu cùng được hứa quyền tạm thời mà không có cách phân xử cũng là thiếu đặc tả, dù cuối cùng chỉ một đơn được giao.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hệ quả trong thương mại điện tử | Cách sửa yêu cầu |
|---|---|---|
| Chỉ ghi tên hạng hiện tại trên tài khoản | Đơn cũ đổi tiền hoặc không giải thích được ưu đãi | Lưu kỳ hạng và bản quyết định theo giao dịch |
| Khoảng có cả hai đầu đóng | Đúng mốc chuyển kỳ có thể nhận hai hạng | Dùng quy ước biên nhất quán và kiểm thử trước/đúng/sau mốc |
| Không nêu múi giờ | Đơn sát nửa đêm thay quyền theo thiết bị hoặc máy xử lý | Chốt một mốc thời gian thực và cách biểu diễn địa phương |
| Dùng giờ xem giỏ làm lời hứa không thời hạn | Khách giữ trang cũ để hưởng quyền đã hết | Phân biệt tạm tính với báo giá bảo lưu có điều kiện |
| Tính hạng lại lúc nhận thanh toán cho mọi đơn | Đơn được nhận trước hết hạn tự tăng phải trả | Chọn mốc chốt rõ và dùng bản đã lưu sau mốc đó |
| Cho mọi dòng hưởng như nhau | Hàng loại trừ hoặc phí giao nhận sai ưu đãi | Xác định tập hàng và nền riêng cho từng quyền |
| Giảm theo hạng và mã không có thứ tự | Đúng tổng giỏ này nhưng sai ngưỡng ở giỏ khác | Ghi thứ tự lớp, nền ngưỡng và cách phân bổ |
| Trừ lượt khi chỉ xem giỏ, không hết hạn | Khách mất quyền dù chưa đặt được đơn | Ghi sự kiện giữ, tiêu, giải phóng và thời hạn |
| Gửi lại tạo thêm lần giữ hoặc trả lượt | Lượt âm hoặc vượt số được cấp | Gắn tác động với một ý định và một chuyển trạng thái |
| Bàn giao tháng mới lấy lại hạn mức tháng mới | Một đơn tiêu hai kỳ hoặc né hạn mức tháng cũ | Bám kỳ của lượt đã giữ và định danh liên kết |
| Hoàn theo giá hiện tại hoặc giá trước giảm | Khách được hoàn vượt tiền đã trả cho đơn vị | Dùng phân bổ đã chốt, trừ phần hoàn/đang giữ hạn mức |
| Trả tiền hỗ trợ giao như tiền khách đóng | Phát sinh khoản hoàn giả 30.000đ | Tách phí, tài trợ và phần khách thật trả |
| Dùng đơn đang xét để nâng chính hạng của nó | Công thức vòng lặp và quyền không ổn định | Chốt thời điểm công nhận doanh số và hiệu lực kỳ hạng mới |
| Sửa hồi tố bằng ghi đè | Mất căn cứ thu/hoàn và dễ điều chỉnh lặp | Giữ bản gốc, thêm hồ sơ điều chỉnh có định danh |

Không giải quyết những sai lệch này bằng một yêu cầu chung “hệ thống tự động tính đúng”. Mỗi dòng cần trở thành quy tắc có đầu vào, kết quả, mốc áp dụng và ít nhất một tình huống chứng minh. Việc chọn kỹ thuật triển khai là bước khác; ở đây cần làm rõ đúng là đúng theo cam kết nào.

## Bài thực hành

### Bài 1. Xác định hạng theo ba khoảng thời gian

Một thành viên có các kỳ, theo UTC+7: Bạc [01/03/2027 00:00, 15/03/2027 00:00); Vàng [15/03/2027 00:00, 01/04/2027 00:00). Chính sách hỗ trợ quà Vàng chỉ có hiệu lực [20/03/2027 00:00, 25/03/2027 00:00). Mốc xác định quyền là chấp nhận đơn; không có báo giá bảo lưu trước đó.

Yêu cầu:

1. Xác định hạng của đơn A được chấp nhận 14/03 lúc 23:59:59 và đơn B được chấp nhận 15/03 đúng 00:00.
2. Đơn C chấp nhận 24/03 lúc 23:59:59 và đơn D chấp nhận 25/03 đúng 00:00 có được xét quà Vàng không? Giả sử mọi điều kiện khác đều đủ.
3. Khách xem giỏ 31/03 lúc 23:59:50, nhưng đến 01/04 lúc 00:00:02 mới có thể chấp nhận. Dữ liệu không có kỳ từ 01/04. Có thể tự dùng Vàng không? Cần trả kết quả gì trước khi chốt tiền?
4. Nếu xuất hiện thêm một kỳ Bạc chồng lên ngày 22/03, vì sao không được tự chọn Vàng chỉ vì hạng cao hơn?

<details>
<summary>Đáp án và lập luận bài 1</summary>

1. A thuộc Bạc; B thuộc Vàng. Mốc cuối của Bạc không bao gồm, mốc đầu của Vàng bao gồm.
2. C còn trong cả kỳ Vàng lẫn khoảng chính sách quà nên được xét quà; D vẫn Vàng nhưng đã ra khỏi khoảng quà nên không được quà đó. Có hạng không đồng nghĩa mọi quyền còn hiệu lực.
3. Không thể tự dùng Vàng. Tại mốc chấp nhận mới không có kỳ bao phủ. Phải áp dụng nhánh thiếu dữ liệu đã được quy định: xác minh hoặc hạng cơ sở nếu chính sách cho phép; nêu rõ giá/quyền mới và xin xác nhận khi thay đổi, không dùng trang giỏ cũ kéo dài hạng.
4. Đây là xung đột lịch sử tại cùng mốc. Chỉ được chọn theo quy tắc ưu tiên chính thức nếu có; nếu chưa có thì cần xác minh. “Lấy cao nhất” là một quyết định nghiệp vụ chưa được duyệt và có thể cấp quyền ngoài cam kết.

</details>

### Bài 2. Tính ngưỡng sau giảm hạng và hoàn từng đơn vị

Bài này độc lập với O-17. Giỏ Q có hai X, mỗi X giá 250.000 đồng, và một Y giá 300.000 đồng; không có khoản thuế/phụ phí cộng thêm. Thành viên Vàng còn hiệu lực tại chấp nhận, được giảm 10% trên X và Y, trần 100.000 đồng mỗi đơn. Mã Q50 giảm 50.000 đồng nếu tiền hàng **sau giảm hạng** đạt ít nhất 750.000 đồng. Phí giao 25.000 đồng, hỗ trợ theo hạng 20.000 đồng, còn lượt. Chính sách trả thông thường bảo lưu phân bổ giá và không hoàn phí giao đã thực hiện.

Yêu cầu:

1. Tính giảm theo hạng từng dòng, nền xét Q50, số tiền khách phải trả cho hàng và giao.
2. Chỉ ra lỗi nếu người phân tích cho Q50 áp dụng vì tổng trước giảm là 800.000 đồng.
3. Khi đã nhận đủ và được duyệt trả một X, tính tiền hàng được hoàn. Sau đó khách gửi lại cùng hồ sơ trả, kết quả tiền thay đổi thế nào?
4. Một người đề xuất hoàn thêm toàn bộ phí giao niêm yết 25.000 đồng. Phân biệt điều kiện không hoàn phí trong bài với giới hạn tiền giao khách thật trả, ngay cả khi sau này có chính sách hoàn phí.

<details>
<summary>Đáp án và lập luận bài 2</summary>

1. X có thành tiền 500.000đ, giảm 50.000đ, còn 450.000đ; Y giảm 30.000đ, còn 270.000đ. Tổng giảm 80.000đ dưới trần 100.000đ, tiền sau hạng 720.000đ. Không đủ ngưỡng 750.000đ nên Q50 bằng 0. Khách trả hàng 720.000đ, giao 25.000 - 20.000 = 5.000đ, tổng 725.000đ.
2. Nền xét đã được định nghĩa sau giảm hạng, không phải trước giảm. Đổi nền sang 800.000đ làm giảm sai 50.000đ và có thể phân bổ sai quyền hoàn về sau.
3. Mỗi X thực trả 225.000đ, nên hoàn tiền hàng 225.000đ. Hàng giữ gồm một X 225.000đ và Y 270.000đ, tổng 495.000đ. Phí giao đã trả 5.000đ vẫn không hoàn theo đề. Cùng hồ sơ gửi lại không tạo thêm khoản hoàn; chỉ trả kết quả/trạng thái của hồ sơ đó.
4. Trong đề, phí giao đã thực hiện không hoàn nên khoản hoàn giao là 0. Nếu đổi chính sách thành hoàn phần khách đã trả thì mức thực trả chỉ 5.000đ, không phải 25.000đ; 20.000đ còn lại do quyền lợi hỗ trợ, không phải tiền khách đã đóng. Việc cấp lại lượt là quyết định riêng, không suy từ hoàn phí.

</details>

### Bài 3. Đặc tả một lượt cuối qua đổi kỳ và trả hàng

Bài này độc lập với hai bài trước. Thành viên N có Vàng đến trước 00:00 ngày 01/07/2027, sau đó xuống Bạc; mốc theo UTC+7. Vàng có một lượt hỗ trợ giao tháng 6 còn lại, tối đa 30.000 đồng theo đơn. Lượt giữ khi chấp nhận, tiêu khi kiện đầu bàn giao, hủy toàn đơn trước bàn giao thì trả về đúng kỳ cũ; sau bàn giao không trả lượt. Bạc không có hỗ trợ giao trong tình huống này. Hàng P tồn khả dụng cuối cùng một chiếc. Mỗi đơn có tiền hàng ròng 400.000 đồng, phí giao 30.000 đồng. Không có ưu đãi hoặc phụ phí khác.

Điện thoại gửi ý định K1 và máy tính gửi K2 gần cùng lúc trước nửa đêm, mỗi ý định mua một P. Giả sử K1 được chấp nhận lúc 30/06 23:59:58 với cả hàng và lượt; K2 chưa được chấp nhận. Sau đó điện thoại gửi lại K1 lúc 01/07 00:00:03. Đơn của K1 bàn giao kiện đầu lúc 09:00 ngày 01/07 và được giao thành công. Khách được duyệt trả P sau giao; phí giao không do khách trả và giá hàng được bảo lưu.

Yêu cầu:

1. Đặc tả kết quả K1, K2 và lần gửi lại K1, gồm hàng, lượt và phải trả.
2. Khi bàn giao vào tháng 7, sổ lượt ghi vào kỳ nào? Vì sao không vừa trừ tháng 6 vừa tháng 7?
3. Tính khoản hoàn hàng khi trả P; có được thêm 30.000 đồng hỗ trợ giao không? Lượt có được trả lại không?
4. Viết một nhánh thay thế: thay vì bàn giao, K1 bị hủy trước bàn giao sau nửa đêm và cùng yêu cầu hủy đến hai lần. Mô tả lượng hàng/lượt được giải phóng và điều kiện để một giao dịch mới có thể mua P. Không cộng nhánh này vào lịch sử đã giao ở trên.

<details>
<summary>Đáp án và lập luận bài 3</summary>

1. K1 có một đơn, giữ một P và một lượt tháng 6, tiền hàng 400.000đ cộng giao khách trả 0đ, tổng 400.000đ. K2 không thể được chấp nhận thành công với cùng chiếc P và lượt cuối; không tạo cam kết bán vượt hoặc hỗ trợ vượt. Cần trả kết quả hết hàng/không thể chấp nhận, đồng thời giải phóng mọi phần tạm giữ nếu có. Gửi lại K1 sau nửa đêm vẫn trả cùng đơn 400.000đ và cùng bản Vàng đã chốt, không cấp thêm hàng, lượt hay một đơn Bạc mới.
2. Lượt giữ tháng 6 chuyển thành đã dùng trong chính kỳ tháng 6. Tháng bàn giao không đổi kỳ nguồn của lượt, và chỉ có một chuyển trạng thái của một lượt đã giữ.
3. Hoàn tiền hàng 400.000đ theo phân bổ đã chốt khi đủ điều kiện hoàn; không thêm 30.000đ vì khách không trả giao. Lượt đã tiêu khi bàn giao không được cấp lại theo chính sách đề. Quyết định nhập lại khả dụng của P còn tùy kiểm phẩm, không suy từ hoàn tiền.
4. Ở nhánh hủy thay thế, giải phóng một P chưa giao và một lượt đang giữ tháng 6 đúng một lần, dù yêu cầu hủy gửi hai lần. Lượt cũ đã hết kỳ không trở thành lượt tháng 7. Một yêu cầu mua mới sau nửa đêm phải kiểm tra lại P có khả dụng thực sự, hạng Bạc và phí giao 30.000đ; nếu được chấp nhận với giá mới thì tổng 430.000đ. Không tự phục hồi quyền Vàng hoặc dùng mã K1 cho một ý định khác.

</details>

### Bài 4. Thiết kế bản chốt theo hạng, tập hàng và lượt qua biên tháng

Tình huống độc lập. Thành viên U-8 thuộc Vàng trong khoảng [01/09/2027 00:00, 01/10/2027 00:00) và Bạc trong khoảng [01/10/2027 00:00, 01/11/2027 00:00), theo UTC+7. Chính sách P9 có hiệu lực suốt hai kỳ đó, lấy hạng tại chấp nhận; không bảo lưu báo giá trước chấp nhận. Vàng giảm 12% **chỉ trên X**, trần 60.000đ/đơn; Bạc giảm 5% chỉ trên X, trần 50.000đ/đơn. Phân giảm trong tập X theo giá trị và số lượng, các X giống nhau nhận như nhau nếu chia hết. Y không nhận giảm theo hạng.

Giỏ gồm 3 X × 200.000đ và 1 Y × 500.000đ, đủ hàng. Mã V50 giảm 50.000đ nếu **tổng tiền hàng X và Y sau giảm hạng** đạt ít nhất 1.000.000đ; chỉ Y nhận toàn bộ V50. Phí giao 40.000đ; Vàng có hỗ trợ tối đa 25.000đ/đơn, tháng 9 còn đúng một lượt; Bạc không có hỗ trợ. Lượt giữ tại chấp nhận, tiêu ở kiện đầu bàn giao; hủy toàn đơn trước bàn giao giải phóng một lần về kỳ nguồn. Sau bàn giao, trả hàng không cấp lại lượt. Đơn không có thuế/phụ phí cộng thêm; trả thông thường bảo lưu phân bổ, không thu hồi mã/giảm hạng và không hoàn phần phí giao đã thực hiện.

Ý định K-U8 được chấp nhận 30/09 lúc 23:59:59, thu thành công đủ số phải trả ngày 01/10 lúc 00:00:10, gửi lại cùng ý định lúc 00:00:12 và bàn giao kiện đầu lúc 09:00. Sau giao đủ, hai hồ sơ cùng đòi trả đúng X-1; chỉ hồ sơ hợp lệ đầu tiên được tiếp tục, khoản hoàn của nó đang chờ xác nhận. Sau khi khoản đó thành công, khách trả Y ở hồ sơ khác hợp lệ.

Yêu cầu:

1. Lập bảng phân bổ giảm hạng, V50 và thực trả cho từng X, cho Y, cùng phí khách trả và tổng phải trả ở mốc chấp nhận. Giải thích tác động của trần và dòng loại trừ.
2. Mô tả đầu ra khi thu sau đổi hạng, gửi lại K-U8 và bàn giao tháng 10; chỉ rõ kỳ của lượt. Tính giá nếu **một ý định mới độc lập** cùng giỏ chỉ được chấp nhận sau 00:00 theo Bạc và đủ hàng; có được giữ giá Vàng không?
3. Tính hạn mức hoàn cho X-1 khi hai hồ sơ tranh cùng đơn vị, tổng tiền hoàn sau khi cả X-1 và Y đã hoàn thành, tiền ròng còn lại; nêu vì sao không hoàn thêm hỗ trợ giao hoặc tự nhập hàng vào khả dụng.
4. Viết tối thiểu bốn tiêu chí Given–When–Then phủ biên hạng, gửi lại, lượt kỳ cũ và hoàn đồng thời, gắn được định danh dòng/đơn vị và nghĩa vụ hoàn.
5. Viết nhánh thay thế độc lập: đơn đã chấp nhận trước biên nhưng **chưa thu thành công**, bị hủy hết hạn lúc 01/10 00:05 trước bàn giao; 00:06 nhận khoản thu bằng giá Vàng. Nêu xử lý hàng/lượt, khoản thu và điều kiện của giao dịch mới; không cộng nhánh này vào lịch sử đã giao.

<details>
<summary>Đáp án và lập luận bài 4</summary>

1. Nền giảm Vàng là 600.000đ từ X; 12% bằng 72.000đ nhưng bị trần 60.000đ. Ba X cùng giá nên mỗi X giảm 20.000đ, thực trả 180.000đ; cả dòng X còn 540.000đ. Y không nhận giảm theo hạng, còn 500.000đ trước mã. Nền V50 là 540.000 + 500.000 = 1.040.000đ, đủ ngưỡng; Y nhận giảm 50.000đ, thực trả 450.000đ. Tiền hàng 990.000đ; phí khách trả 40.000 - 25.000 = 15.000đ, tổng **1.005.000đ**. Không chia giảm hạng sang Y hoặc V50 sang X vì phạm vi hai lớp khác nhau.

   | Đơn vị/khoản | Giá trước ưu đãi | Giảm hạng | V50 | Khách trả |
   |---|---|---|---|---|
   | X-1 | 200.000đ | 20.000đ | 0đ | 180.000đ |
   | X-2 | 200.000đ | 20.000đ | 0đ | 180.000đ |
   | X-3 | 200.000đ | 20.000đ | 0đ | 180.000đ |
   | Y | 500.000đ | 0đ | 50.000đ | 450.000đ |
   | Phí giao | 40.000đ | Hỗ trợ riêng 25.000đ | 0đ | 15.000đ |
   | Tổng khách trả | | | | 1.005.000đ |

2. Đơn giữ Vàng/P9 và 1.005.000đ vì được chấp nhận trong kỳ Vàng; xác nhận thu ghi một khoản thực thu, gửi lại K-U8 trả cùng đơn và bản chốt. Bàn giao chuyển lượt giữ tháng 9 thành đã dùng trong kỳ tháng 9, không tiêu lượt tháng 10. Ở giao dịch Bạc độc lập: X giảm 5% × 600.000 = 30.000đ, dưới trần, mỗi X trả 190.000đ; nền mã 570.000 + 500.000 = 1.070.000đ, V50 vẫn đủ và Y trả 450.000đ. Hàng 1.020.000đ, giao 40.000đ, tổng **1.060.000đ**. Cần xác nhận mức mới, chênh 55.000đ; trang giỏ cũ không kéo dài Vàng.
3. X-1 có hạn mức **180.000đ**, không phải 200.000đ. Nghĩa vụ hoàn đầu tiên đang xử lý đã giữ hạn mức của X-1; hồ sơ thứ hai phải bị từ chối/chờ phân xử, không tạo thêm khoản hoàn. Y có 450.000đ; sau hai khoản thành công tổng hoàn 180.000 + 450.000 = **630.000đ**. Tiền ròng 1.005.000 - 630.000 = **375.000đ**, khớp X-2 + X-3 là 360.000đ và phí thực trả 15.000đ. Phí đã thực hiện không hoàn theo đề; 25.000đ hỗ trợ không phải tiền khách đã trả. Lượt đã tiêu không cấp lại. Khả dụng hàng trả do kiểm phẩm quyết định độc lập với nghĩa vụ hoàn.
4. Một bộ bốn ca tối thiểu có thể là:
   - **Given** K-U8 chưa có đơn, hạng Vàng còn hiệu lực và đủ hàng/lượt; **When** chấp nhận 23:59:59; **Then** lưu một đơn với kỳ Vàng/P9, X-1/X-2/X-3 mỗi đơn vị 180.000đ, Y 450.000đ, giao 15.000đ và một lượt tháng 9 giữ.
   - **Given** K-U8 đã có kết quả; **When** cùng K-U8 đến sau 00:00; **Then** trả cùng mã đơn/bản chốt, không tạo đơn Bạc hay khoản giữ/thu mới.
   - **Given** lượt tháng 9 còn gắn đơn trước bàn giao; **When** xác nhận kiện đầu tháng 10 hai lần; **Then** chỉ chuyển một lần giữ → đã dùng trên kỳ tháng 9, không trừ tháng 10.
   - **Given** R-X1 hợp lệ đang có F-X1 giữ hạn mức 180.000đ; **When** hồ sơ khác đòi hoàn cùng X-1 hoặc kết quả F-X1 gửi lặp; **Then** tổng tiền dành/hoàn cho X-1 không vượt 180.000đ, chỉ ghi một lần thành công và giữ liên kết đúng hồ sơ.
5. Đây là nhánh thay thế trước thu/bàn giao, không phải đảo ngược lịch sử thành công ở trên. Hủy hết hạn giải phóng 3 X, 1 Y chưa giao và lượt đang giữ tháng 9 đúng một lần; không biến lượt hết tháng 9 thành quyền tháng 10. Khoản thu muộn **1.005.000đ** vẫn phải được ghi nhận, liên kết với đơn đã hủy và đưa vào đối soát/hoàn theo quy tắc; không xóa tiền, tự phục hồi Vàng hoặc tự chiếm lại hàng. Một ý định mới phải kiểm tra khả dụng thật và Bạc/P9 tại mốc mới, đề nghị 1.060.000đ nếu còn đủ điều kiện; không tự chuyển khoản thu cũ hay thu thêm 55.000đ khi chưa có chấp thuận và phương án tiền rõ ràng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biết hạng Vàng còn hiệu lực chưa đủ kết luận khách được nhận một quà đang quảng bá cho Vàng?
2. Hạng đang hiển thị là Bạc nhưng đơn lưu đã áp dụng Vàng có nhất thiết là dữ liệu sai không? Cần đối chiếu mốc nào?
3. Vì sao giờ ghi nhận điều chỉnh hạng khác với giờ hiệu lực, và vì sao không dùng điều chỉnh hồi tố để viết đè mọi đơn cũ?
4. Một lượt giữ ở tháng trước được bàn giao tháng sau khác gì một lượt vừa được cấp của tháng sau?
5. Vì sao doanh số dự kiến của đơn không nên tự nâng hạng để giảm chính đơn đó khi chưa có quy tắc riêng?
6. Khách hiện lên hạng cao hơn rồi trả một đơn vị của đơn cũ: căn cứ tiền hoàn và việc cấp lại lượt có thể lấy cùng một công thức không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Kỳ hạng chỉ là một điều kiện. Quyền quà còn có khoảng chính sách, phạm vi, hạn mức và tồn quà riêng; quyền giảm hàng vẫn có thể còn khi đợt quà đã kết thúc.
2. Không nhất thiết sai: hồ sơ phản ánh hiện tại, đơn phản ánh quyết định quá khứ. Đối chiếu mốc chấp nhận thực, kỳ hạng và phiên bản quyền đã lưu; không lấy mốc nhận thanh toán làm mốc chốt nếu chính sách không quy định vậy.
3. Dữ liệu có thể đến trễ so với hiệu lực nghiệp vụ. Cần giữ quyết định gốc và xử lý chênh lệch có căn cứ/định danh theo chính sách, để giải thích khoản thu cũ và ngăn cùng điều chỉnh được hoàn nhiều lần.
4. Lượt giữ có kỳ nguồn và liên kết đơn riêng, nên bàn giao chỉ hoàn tất vòng đời của lượt đó. Lượt tháng sau là hạn mức khác, không được trừ thêm hoặc dùng để che sai lệch tháng trước.
5. Nền doanh số có thể phụ thuộc chính số giảm đang tính, tạo vòng lặp và quyền không ổn định. Phải định nghĩa khi nào doanh số được công nhận và khi nào kỳ hạng mới có hiệu lực; hưởng ngay trong đơn đạt ngưỡng cần quy tắc riêng đầy đủ.
6. Tiền hoàn bám phân bổ lịch sử, trạng thái thu/hoàn và chính sách trả của giao dịch. Cấp lại lượt bám vòng đời sử dụng và quy tắc hủy/trả; cùng một khoản hoàn không tự trả lượt, và hạng mới không tự thay giá của đơn vị cũ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyền lợi có phạm vi thành viên, kênh, tập hàng, nền tính, thứ tự và trần xác định được.
- [ ] Kỳ hạng và kỳ chính sách được kiểm tra riêng tại đúng mốc chấp nhận; thử trước/đúng/sau cả hai biên.
- [ ] Cùng thời điểm ở UTC và múi giờ nghiệp vụ cho cùng kết quả; giờ thiết bị khách không kéo dài quyền.
- [ ] Hở kỳ, chồng kỳ hoặc thiếu dữ liệu có nhánh rõ ràng, không mặc định âm thầm hạng có lợi/bất lợi hơn.
- [ ] Giỏ tạm tính không bị hiểu là báo giá bảo lưu; thay đổi giá/quyền trước chấp nhận được khách xác nhận theo luồng.
- [ ] Đơn lưu kỳ hạng, phiên bản, phân bổ từng đơn vị và lý do; nhãn hiện tại thay đổi không viết lại bản chốt.
- [ ] Tổng giảm và phân bổ khớp từng lớp, đúng tập hàng, không âm hoặc vượt trần; phí hỗ trợ tách khỏi tiền khách trả.
- [ ] Hai ý định tranh hàng cuối/lượt cuối chỉ tạo cam kết trong hạn mức; phần tạm giữ thất bại có hạn giải phóng.
- [ ] Gửi lại ý định đặt, thanh toán, hủy, bàn giao hoặc hoàn giữ một bộ tác động và phát hiện dữ kiện không khớp.
- [ ] Lượt qua biên tháng giữ kỳ nguồn; bàn giao/hủy tách đúng sự kiện giữ, tiêu và giải phóng, không cấp quyền kỳ mới ngầm.
- [ ] Trả từng phần dùng đúng đơn vị, trừ hạn mức đang xử lý/đã hoàn; không hoàn hỗ trợ giao giả hoặc tự nhập lại hàng bán được.
- [ ] Thanh toán muộn và sửa hạng hồi tố có hồ sơ đối soát riêng; không tự phục hồi đơn/hạng, không lặp khoản điều chỉnh.

## Kết luận

Quyền theo hạng chỉ trở thành yêu cầu có thể triển khai khi xác định được **ai hưởng, hưởng gì, trên dòng nào, tại mốc nào và còn bao nhiêu quyền để cam kết**. Lịch sử hạng, khoảng chính sách, lượt sử dụng và bản phân bổ của đơn là những căn cứ khác nhau, cần liên kết nhưng không thay thế nhau.

Một đơn đúng không chỉ có tổng tiền đúng ở lúc mua. Nó còn phải giữ được lời giải thích khi khách xuống hạng, chương trình hết hạn, đơn đi qua nửa đêm, yêu cầu được gửi lại hoặc chỉ một đơn vị hàng được trả. Bắt đầu từ giỏ và từng dòng đơn, chốt sự kiện quyết định rồi kiểm tra các đường biên đó sẽ giúp quyền lợi nhất quán giữa mua hàng, vận hành và hoàn tiền.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu mô hình hạng, hiệu lực và phạm vi ưu đãi trong nền tảng thực tế. Quy tắc [bắt đầu, kết thúc), L1/P9, mốc chấp nhận, mức tiền và cách bảo lưu khi trả trong bài là lựa chọn đặc tả minh họa đã nêu, không được suy thành mặc định chung của các nền tảng này.

1. [Microsoft Learn — Loyalty overview, Dynamics 365 Commerce](https://learn.microsoft.com/en-us/dynamics365/commerce/set-up-customer-loyalty-program). Tra cứu các thành phần chương trình, khoảng thời gian cho hạng và quy tắc xét hạng, cùng liên kết hạng với ưu đãi và kênh.
2. [Salesforce Trailhead — Set Up a Loyalty Program](https://trailhead.salesforce.com/content/learn/modules/loyalty-management-basics/set-up-loyalty-program). Tra cứu mô hình nhóm hạng, kỳ xét điều kiện, thời hạn/hết hạn hạng và việc gắn quyền lợi với hạng; phân biệt với tiền tệ/điểm trong chương trình.
3. [Adobe Commerce — Create a cart price rule](https://experienceleague.adobe.com/en/docs/commerce-admin/marketing/promotions/cart-rules/price-rules-cart-create). Tra cứu phạm vi nhóm khách/website, thời gian chương trình, hạn mức và thứ tự các quy tắc giảm giá để đối chiếu với yêu cầu ưu đãi theo hạng trên giỏ.
