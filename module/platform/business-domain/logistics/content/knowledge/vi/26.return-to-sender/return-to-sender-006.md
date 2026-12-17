# Tính thời gian lưu, thời gian hoàn và phí hoàn theo thỏa thuận

> **Trọng tâm bài học:** Thiết lập đồng hồ, dòng phí và điều kiện chốt từ thỏa thuận lưu kho, chuyển hoàn; mỗi kết quả phải truy ngược được đến từng kiện cùng bằng chứng bàn giao. **Nguyên tắc cốt lõi:** Chỉ dùng sự kiện đã xác minh, đúng đơn vị tính và phiên bản thỏa thuận; quét trùng, đồng bộ muộn hoặc lệch COD không được tự tạo thêm phí hay làm mất lịch sử.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và đợt hoàn khi xác định phạm vi tính phí.
- Thiết lập mốc bắt đầu, kết thúc và khoảng loại trừ riêng cho thời gian lưu và thời gian hoàn.
- Tính thời gian hợp lệ, số ngày sau làm tròn và từng dòng phí theo thỏa thuận có phiên bản.
- Kiểm chứng kết quả khi giao một phần, quét trùng, cập nhật sai thứ tự hoặc mất kết nối.
- Lập hồ sơ đối soát tách phí dịch vụ khỏi COD và xác định điều kiện chốt hoặc giữ chờ xác minh.
- Viết tiêu chí nghiệm thu cho ranh giới miễn phí, bằng chứng đến muộn và điều chỉnh sau chốt.

## 1. Bài toán cần giải quyết

Một kiện giao không thành công có thể được đưa về điểm lưu, chờ chỉ dẫn, được giao lại hoặc bắt đầu chuyển hoàn. Trong thời gian đó, hệ thống vẫn nhận thêm nhật ký quét mã, cập nhật từ người giao và xác nhận của người gửi. Nếu lấy nhầm mốc hoặc tính theo trạng thái chung của đơn hàng, doanh nghiệp có thể thu phí cho kiện đã giao, tính thêm ngày lưu do đồng bộ muộn hoặc ghi nhận hoàn xong khi người gửi chưa thực nhận.

Mục tiêu của phân tích nghiệp vụ là biến thỏa thuận dịch vụ thành quy tắc có thể kiểm tra bằng chứng:

- Kiện nào thực sự nằm trong phạm vi lưu và hoàn?
- Đồng hồ nào đang chạy, bắt đầu và kết thúc bằng sự kiện nào?
- Khoảng nào được miễn, tạm dừng hoặc loại trừ, do ai phê duyệt?
- Số tiền nào được tính cho lưu, hoàn, phụ phí và điều chỉnh?
- Chứng từ nào cho phép chốt số liệu và giải quyết khiếu nại?

Không có một công thức phí hoàn dùng chung cho mọi doanh nghiệp. Các biểu phí, ngưỡng miễn, lịch làm việc, quy tắc làm tròn và trách nhiệm trong bài phải được hiểu theo hợp đồng hoặc thỏa thuận cụ thể. Những con số ở phần tình huống là **giả định học tập**, không phải biểu phí thị trường hay quy định bắt buộc.

Bài tập trung vào hàng hóa thông thường và thao tác được phép trong luồng vận hành. Không dùng việc sửa nhật ký, lùi thời điểm hay thay lý do hoàn để làm giảm hoặc tăng phí.

## 2. Xác định đúng đối tượng trước khi tính

| Đối tượng | Ý nghĩa trong bài toán | Điều không được suy ra tự động |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu giao nhận của khách hàng | Một kiện hoàn không có nghĩa toàn bộ đơn đã hoàn |
| Kiện hàng | Đơn vị vật lý được lưu, quét mã, bàn giao và nhận lại | Không đồng nhất số kiện với số lần quét |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng hóa, tuyến và dịch vụ | Một vận đơn có thể chứa nhiều kiện nếu mô hình vận hành cho phép |
| Lần giao | Một nỗ lực giao có kết quả và bằng chứng riêng | Một lần giao thất bại chưa chắc đủ điều kiện tính phí hoàn |
| Đợt hoàn của kiện | Một chu trình chuyển trả đã được xác lập, có mã tham chiếu riêng | Quét lại hoặc chuyển thêm một kho không tạo thêm đợt hoàn |
| Dòng phí | Khoản phải thu hoặc điều chỉnh gắn với một đơn vị tính và căn cứ | Không lấy số dòng sự kiện làm số dòng phí |

Phải chọn rõ **đơn vị tính theo từng khoản**. Ví dụ, phí lưu tính theo kiện/ngày, phí hoàn theo vận đơn và phụ phí theo chuyến là ba đơn vị khác nhau. Khi một vận đơn có hai kiện nhưng chỉ hoàn một kiện, không tự chia đôi hoặc thu đủ phí vận đơn nếu thỏa thuận chưa nêu cách xử lý hoàn một phần.

Khóa đối chiếu tối thiểu nên đủ để nhận diện khách hàng hợp đồng, vận đơn, kiện, đợt hoàn và loại phí. Một đợt hoàn có thể đi qua nhiều điểm trung chuyển nhưng chỉ phát sinh một phí hoàn cơ bản nếu hợp đồng quy định như vậy. Các điểm nhận và giao phải được giữ trong lịch sử để xác định trách nhiệm, không phải để nhân số lần thu.

## 3. Tách thời gian hiện diện, thời gian tính phí và thời gian cam kết

### 3.1. Ba đại lượng thường bị trộn lẫn

1. **Thời gian hiện diện tại kho:** phục vụ kiểm soát tồn và trách nhiệm giữ hàng. Kho cần biết kiện đã ở đâu trong bao lâu, kể cả khoảng không thu phí.
2. **Thời gian lưu được đưa vào tính phí:** lấy theo mốc và ngoại lệ của thỏa thuận, sau đó áp dụng thời gian miễn và làm tròn.
3. **Thời gian hoàn để đánh giá cam kết:** từ mốc bắt đầu hoàn đến mốc hoàn thành theo thỏa thuận. Vượt cam kết không tự động tạo thêm phí cho khách hàng.

Ví dụ, hàng còn ở kho sau khi lệnh hoàn được duyệt. Nếu hợp đồng tính thời gian hoàn từ lúc duyệt lệnh, đồng hồ hoàn đã chạy dù hàng chưa rời kho. Nếu hợp đồng bắt đầu từ bàn giao chuyến hoàn, thời gian chờ xuất vẫn thuộc giai đoạn lưu. Phân tích viên phải làm rõ lựa chọn này, không tự lấy mốc thuận tiện nhất trong hệ thống.

Hai chỉ số có thể chồng lấn về thời gian nếu thỏa thuận quy định, nhưng **chồng lấn chỉ số không đồng nghĩa được thu hai khoản cho cùng một dịch vụ**. Cần chỉ rõ khoản phí nào được phép cộng và khoản nào đã bao gồm trong giá hoàn.

### 3.2. Bảng định nghĩa đồng hồ

Với mỗi đồng hồ, cần mô tả đầy đủ:

| Thuộc tính | Câu hỏi cần có đáp án |
|---|---|
| Đối tượng | Theo kiện, vận đơn, đợt hoàn hay chuyến? |
| Mốc bắt đầu | Sự kiện nghiệp vụ nào, có điều kiện và bằng chứng gì? |
| Mốc kết thúc | Chỉ lệnh trên hệ thống đã đủ hay cần bàn giao vật lý? |
| Cách đo | Giờ liên tục, mỗi 24 giờ, ngày lịch hay ngày làm việc? |
| Múi giờ và thời điểm cắt ngày | Dùng thời gian tại đâu, cắt lúc mấy giờ? |
| Lịch làm việc | Ngày nghỉ và ngoại lệ nào được loại, theo lịch phiên bản nào? |
| Tạm dừng | Lý do hợp lệ, phạm vi áp dụng và người duyệt? |
| Thời gian miễn | Miễn trước hay sau khi loại trừ khoảng tạm dừng? |
| Làm tròn | Làm tròn từng chặng hay một lần trên tổng thời gian? |
| Thiếu mốc | Tạm tính, yêu cầu xác minh hay chặn chốt? |

Không dùng cụm “miễn hai ngày” khi chưa xác định đó là 48 giờ, hai ngày lịch hay hai ngày làm việc. Nhận hàng cuối buổi chiều có thể cho ba kết quả rất khác nhau theo ba cách hiểu đó.

Nếu dùng ngày làm việc, cần lịch được hai bên thống nhất và quy tắc cho giờ bắt đầu ngoài giờ làm việc. “Bỏ thứ Bảy, Chủ nhật” không tự giải quyết ngày nghỉ đặc biệt, ca cuối tuần của kho hoặc giờ cắt nhận. Ngược lại, nếu thỏa thuận là giờ liên tục, ngày nghỉ vẫn nằm trong thời lượng trừ khi có ngoại lệ riêng.

### 3.3. Không để khoảng thời gian bị đếm hai lần

Có thể biểu diễn các khoảng theo dạng `[bắt đầu, kết thúc)`: lấy thời điểm đầu và không lấy lại thời điểm cuối. Khi bàn giao hoàn lúc 14:00, đồng hồ lưu kết thúc ở 14:00 và đồng hồ hoàn bắt đầu tại chính mốc đó. Không cộng thêm một phút hoặc một ngày cho ranh giới này.

Nếu hàng chuyển qua hai kho trong cùng đợt lưu, cần biết thỏa thuận tính lưu xuyên suốt hay tính từng kho. Không mặc định tặng lại thời gian miễn ở mỗi kho. Cũng không mặc định cộng các khoảng lưu chồng nhau từ hai hệ thống kho.

## 4. Chọn mốc bằng sự kiện và bằng chứng

Một trạng thái như “đang hoàn” có thể được cập nhật khi duyệt lệnh, khi lên bảng kê hoặc khi hàng đã rời kho. Vì vậy, chỉ tên trạng thái chưa đủ để tính giờ.

| Sự kiện cần phân biệt | Bằng chứng phù hợp | Vai trò có thể được thỏa thuận |
|---|---|---|
| Giao không thành công được xác nhận | Kết quả lần giao, mã lý do, bằng chứng theo quy trình | Điều kiện đưa kiện vào luồng chờ xử lý |
| Nhập điểm lưu hợp lệ | Quét mã kiện, địa điểm, người nhận và xác nhận nhập | Bắt đầu lưu nếu đáp ứng đủ điều kiện |
| Chỉ dẫn hoàn được chấp thuận | Lệnh hoàn có thẩm quyền, danh sách kiện và thời điểm duyệt | Cho phép hoàn; không mặc định là đã xuất hoàn |
| Bàn giao chuyến hoàn hợp lệ | Bảng kê, danh sách mã kiện và xác nhận bên giao, bên nhận | Có thể kết thúc lưu và bắt đầu thời gian hoàn |
| Người gửi nhận hoàn | Xác nhận nhận lại, số lượng, tình trạng và danh sách kiện | Có thể kết thúc thời gian hoàn |
| Giao lại thành công trước khi xuất hoàn | Bằng chứng giao hàng hợp lệ và chỉ dẫn giao lại được phép | Kết thúc chờ lưu, không tạo phí hoàn nếu chưa phát sinh hoàn |

Hợp đồng có thể dùng mốc khác với bảng trên. Điều cần giữ là mốc phải diễn đạt thành sự kiện có thể kiểm chứng. Ví dụ “xong hoàn” phải xác định là về kho xuất phát hay người gửi thực nhận. Hai sự kiện này không được dùng thay nhau nếu thỏa thuận không cho phép.

Một bảng kê có mười kiện nhưng thực nhận chín kiện chỉ là bằng chứng cho các kiện thực nhận đã xác minh. Kiện còn thiếu không được kết thúc đồng hồ chỉ vì bảng kê chung đã được đóng. Tương tự, vận đơn có hai kiện và chỉ một kiện có bằng chứng nhận hoàn thì kết quả phải thể hiện hoàn một phần.

### Thời điểm xảy ra và thời điểm hệ thống nhận

Nhật ký cần tách ít nhất:

- Thời điểm nghiệp vụ thực sự xảy ra, kèm múi giờ và nguồn ghi nhận.
- Thời điểm hệ thống nhận hoặc đồng bộ sự kiện.
- Mã sự kiện, kiện, đợt hoàn, địa điểm, người hoặc thiết bị ghi nhận.
- Tham chiếu bằng chứng, trạng thái xác minh và quan hệ với sự kiện đính chính nếu có.

Thiết bị mất kết nối không làm thời gian vật lý ngừng trôi. Sự kiện bàn giao xảy ra lúc 14:00, đồng bộ lúc 16:00 có thể được tính theo 14:00 **sau khi bằng chứng thời điểm xảy ra đã được xác minh**. Không tự tin dùng thời gian thiết bị nếu sai giờ, không có nguồn đối chiếu hoặc có dấu hiệu mâu thuẫn. Khi đó phải giữ kết quả tạm tính và mở xử lý sai lệch.

Sự kiện đến muộn có thể sửa phép tính lịch sử hợp lệ nhưng không được làm trạng thái hiện tại lùi từ “đã nhận hoàn” thành “đang lưu”. Đính chính phải giữ dấu vết bản cũ, người duyệt và lý do; không sửa âm thầm nhật ký gốc.

## 5. Chuyển thỏa thuận thành quy tắc tính

### 5.1. Thông tin phải có trước khi chạy phí

Một bộ quy tắc dùng được cho đối soát cần gắn với phiên bản và khoảng hiệu lực, gồm:

- Khách hàng, loại dịch vụ, tuyến hoặc vùng và phạm vi hàng áp dụng.
- Đơn vị tính cho từng khoản, đồng tiền và cách thể hiện thuế.
- Mốc chọn phiên bản giá, chẳng hạn lúc nhận đơn hoặc lúc chấp thuận hoàn.
- Cách xác định trọng lượng tính cước, dải trọng lượng và khoản giá đã bao gồm.
- Điều kiện miễn lưu, số giờ hoặc ngày miễn, cách loại trừ ngoại lệ.
- Giá lưu, giá hoàn, phụ phí được phép cộng, giới hạn và cách làm tròn.
- Cam kết thời gian hoàn, cách xác định trách nhiệm và điều chỉnh khi vi phạm.
- Quy tắc cho hoàn một phần, hủy hoàn, giao lại, chuyển kho và phát sinh thiếu hàng.
- Điều kiện chốt, kỳ đối soát và cách điều chỉnh sau khi đã chốt.

Nếu dùng trọng lượng quy đổi hoặc bậc giá theo vùng, phải lấy công thức, đơn vị đo, nguồn cân và vùng từ thỏa thuận tương ứng. Bài này không giả định một hệ số quy đổi hay một biểu giá phổ quát. Trọng lượng thiếu, lệch đơn vị hoặc tuyến chưa có giá là lý do chặn phần phí liên quan, không phải lý do tự chọn bậc gần nhất.

Thay đổi giá giữa lúc hàng lưu và lúc hoàn thành không được áp ngược tùy ý. Cần giữ cả phiên bản được chọn và căn cứ chọn phiên bản đó. Một lần tính lại vì nhận bằng chứng muộn không mặc nhiên chuyển sang biểu giá mới.

### 5.2. Công thức khi hợp đồng tính theo giờ liên tục và mỗi 24 giờ vượt miễn

Đây là một mô hình cụ thể, chỉ dùng khi phù hợp thỏa thuận:

```text
H_lưu_gộp = giờ giữa mốc bắt đầu lưu và mốc kết thúc lưu hợp lệ

H_loại_trừ = độ dài hợp của các khoảng miễn tính đã được duyệt,
              sau khi cắt vào phạm vi lưu của đúng kiện, đúng đợt

H_lưu_hợp_lệ = H_lưu_gộp - H_loại_trừ
H_vượt_miễn = max(0, H_lưu_hợp_lệ - H_miễn)

Số_ngày_tính_phí = 0                         nếu H_vượt_miễn = 0
Số_ngày_tính_phí = ceil(H_vượt_miễn / 24)     nếu H_vượt_miễn > 0

Phí_lưu = Số_ngày_tính_phí × Đơn_giá_lưu
```

Trong mô hình trên, thời gian miễn được trừ **sau** khoảng loại trừ. Nếu hợp đồng quy định ngược lại hoặc miễn theo ngày lịch, phải dùng công thức khác và minh họa lại ở ranh giới.

“Hợp các khoảng” nghĩa là hợp nhất phần thời gian chồng nhau trước khi cộng. Hai khoảng được duyệt 08:00–12:00 và 10:00–14:00 trong cùng ngày chỉ loại sáu giờ, không phải tám giờ. Khoảng nằm ngoài thời gian lưu không được trừ vào lưu. Một khoảng tạm dừng chỉ được áp dụng cho đồng hồ mà nó được phê duyệt, không tự dùng đồng thời cho lưu, hoàn và cam kết giao.

Với 48 giờ miễn, các ranh giới cần thể hiện rõ:

| Thời gian lưu hợp lệ | Vượt miễn | Ngày lưu tính phí |
|---|---:|---:|
| Đúng 48 giờ | 0 | 0 |
| 48 giờ 01 phút | 01 phút | 1 |
| Đúng 72 giờ | 24 giờ | 1 |
| 72 giờ 01 phút | 24 giờ 01 phút | 2 |

Không làm tròn thời gian xuống giờ trước rồi mới kiểm tra ngưỡng, trừ khi thỏa thuận cho phép. Làm tròn từng lần quét hoặc từng chặng có thể tạo phí cao hơn làm tròn một lần trên toàn đợt lưu.

### 5.3. Thời gian hoàn và khoản phải thu

```text
H_hoàn_gộp = giờ từ mốc bắt đầu hoàn đến mốc kết thúc hoàn hợp lệ
H_hoàn_đánh_giá = H_hoàn_gộp - khoảng tạm dừng cam kết được duyệt
H_quá_hạn = max(0, H_hoàn_đánh_giá - H_cam_kết)

Phí_dịch_vụ_đợt = Phí_lưu
                 + Phí_hoàn_cơ_bản
                 + Phụ_phí_được_chấp_thuận
                 - Khoản_điều_chỉnh_giảm_được_duyệt
```

Đơn giá hoàn cơ bản có thể là giá cố định, theo trọng lượng, theo vùng hoặc theo bậc. Phải thực hiện đúng cách kết hợp trong biểu giá, không mặc định cộng tất cả các bảng đang có.

Quá hạn là căn cứ đánh giá cam kết và xem xét trách nhiệm. Chỉ tính bồi hoàn, giảm phí hoặc khoản bổ sung khi thỏa thuận có quy tắc và hồ sơ đủ điều kiện. Không tự tạo “phụ phí hoàn chậm” thu khách hàng vì bên vận chuyển xử lý chậm.

Tiền thu hộ (COD) là dòng đối soát riêng. COD dự kiến, COD đã thu, COD đã nộp và phí dịch vụ không phải một đại lượng. Chỉ bù trừ phí vào tiền COD khi có cơ chế được thỏa thuận và vẫn phải thể hiện riêng từng khoản, không che phần thiếu tiền bằng cách đổi tên thành phí hoàn.

## 6. Những ngoại lệ làm thay đổi kết quả

| Tình huống | Xử lý đồng hồ và phí | Bằng chứng hoặc kiểm soát cần có |
|---|---|---|
| Quét trùng cùng sự kiện bàn giao | Không mở thêm đợt hoàn, không nhân dòng phí | Mã sự kiện nguồn; nếu khác mã, kiểm tra cùng bàn giao thực tế |
| Nhiều lần giao thất bại | Không tự sinh nhiều phí hoàn | Tách lịch sử lần giao khỏi đợt hoàn và đơn vị tính phí |
| Đồng bộ sai thứ tự | Sắp lại chuỗi nghiệp vụ đã xác minh, tính lại phần bị ảnh hưởng | Giữ cả giờ xảy ra và giờ nhận; không lùi trạng thái hiện tại |
| Mất kết nối tại điểm xuất | Không tự kéo dài lưu đến giờ đồng bộ | Xác minh bàn giao và giờ thực tế; không mặc định miễn mọi giờ mất mạng |
| Chỉ hoàn một phần | Tính theo kiện hoặc quy tắc phân bổ đã thỏa thuận | Danh sách kiện xuất, kiện nhận, kiện còn mở và đơn vị tính phí |
| Chuyển kho trong giai đoạn lưu | Không tự kết thúc miễn cũ rồi cấp miễn mới | Quy tắc lưu xuyên suốt hay từng kho; lịch sử nhận giữ |
| Hủy hoàn trước bàn giao, giao lại hợp lệ | Chưa chắc phát sinh phí hoàn; lưu xử lý theo hợp đồng | Chỉ dẫn thay đổi có thẩm quyền và bằng chứng giao lại |
| Đã xuất hoàn rồi có yêu cầu đổi hướng | Không tự xóa đợt hoàn hoặc coi như chưa phát sinh | Xác nhận yêu cầu, khả năng vận hành và khoản phát sinh được phép |
| Thiếu xác nhận nhận hoàn | Không tự đặt mốc kết thúc bằng ngày hiện tại | Theo dõi đang mở; phí và chỉ số tạm tính có nhãn rõ ràng |
| Nhận lại thiếu kiện hoặc sai tình trạng | Chỉ đóng phần được xác nhận; mở hồ sơ thiếu, hỏng tương ứng | Biên bản nhận, số lượng, ảnh hoặc chứng từ theo quy trình |
| Lệch COD | Không sửa thời gian hoặc phí để làm khớp tiền | Đối chiếu chứng từ thu, nộp, phân bổ COD theo kiện nếu có |
| Có bằng chứng bổ sung sau chốt | Không âm thầm ghi đè kỳ đã chốt | Chứng từ điều chỉnh liên kết bản tính cũ và phê duyệt |

Không dùng “sự cố hệ thống” như một ngoại lệ miễn phí vô điều kiện. Cần xác định sự cố có thực sự làm chậm bàn giao, chỉ làm chậm ghi nhận hay làm thiếu bằng chứng. Ba tình huống dẫn đến quyết định khác nhau.

## 7. Sản phẩm mẫu: một vận đơn, hai kiện, chỉ một kiện hoàn

### 7.1. Thỏa thuận giả định

Dùng thỏa thuận học tập `TT-H01`, phiên bản `v3`, áp dụng cho hai kiện hàng thông thường trong tình huống này:

- Thời gian tính theo giờ liên tục, cùng múi giờ `Asia/Ho_Chi_Minh` (UTC+07:00), không loại cuối tuần hoặc ngày nghỉ.
- Đơn vị tính lưu và hoàn cơ bản đều là **kiện trong một đợt xử lý**, không phải đơn hàng hay số lượt quét.
- Lưu bắt đầu khi kiện sau giao không thành công đã được nhập điểm lưu hợp lệ. Lưu kết thúc khi bàn giao hoàn hợp lệ hoặc khi giao lại thành công có bằng chứng.
- Hai bên cho phép giao lại trước khi xuất hoàn nếu có chỉ dẫn được chấp thuận.
- Loại trừ các khoảng lưu đã được duyệt, rồi miễn 48 giờ đầu. Phần vượt tính 6.000 đồng/kiện/mỗi 24 giờ hoặc phần lẻ của 24 giờ. Làm tròn một lần trên tổng thời gian hợp lệ của kiện trong đợt.
- Thời gian hoàn bắt đầu tại bàn giao chuyến hoàn, kết thúc khi người gửi xác nhận nhận đúng kiện. Cam kết tối đa 48 giờ; không có khoảng tạm dừng cam kết hoàn trong ca này.
- Phí hoàn cơ bản 28.000 đồng/kiện, đủ điều kiện ghi nhận khi có bàn giao hoàn hợp lệ. Chốt đối soát sau nhận hoàn hoặc sau một kết luận ngoại lệ được duyệt. Không có phụ phí trong ca này.
- Giảm 5.000 đồng cho kiện hoàn quá 48 giờ nếu đã xác minh lỗi thuộc bên vận chuyển và không có ngoại lệ được chấp thuận. Đây là điều khoản giả định riêng của ca.
- Chọn phiên bản phí tại thời điểm chấp thuận yêu cầu hoàn; cả ca dùng `v3`. Không cộng lại phí giao đi hay phí từng lần giao.
- Các số tiền bên dưới là đồng Việt Nam, chưa xét thuế; thuế và phí giao đi không nằm trong phép tính của bài. COD đối soát riêng, không tự khấu trừ phí.

Đơn hàng `DH-601` có vận đơn `VD-601`, gồm `K01` và `K02`. Mô hình vận hành của ca cho phép vận đơn nhiều kiện và cập nhật kết quả từng kiện. COD được phân bổ sẵn: `K01` là 280.000 đồng, `K02` là 220.000 đồng, tổng 500.000 đồng. Không tự phân bổ lại giá trị khi một kiện hoàn.

### 7.2. Dữ liệu nghiệp vụ đã xác minh

Tất cả mốc dưới đây thuộc tháng 09/2025, cùng múi giờ đã nêu:

| Kiện | Thời điểm xảy ra | Sự kiện và bằng chứng |
|---|---|---|
| K01 | 08/09 08:00 | Nhập điểm lưu sau lần giao không thành công, đủ xác nhận nhập |
| K02 | 08/09 08:00 | Nhập điểm lưu sau lần giao không thành công, đủ xác nhận nhập |
| K01 | 09/09 08:00–12:00 | Khoảng loại trừ lưu đã duyệt, hồ sơ LT-01 |
| K01 | 09/09 10:00–14:00 | Khoảng loại trừ lưu đã duyệt, hồ sơ LT-02, chồng một phần LT-01 |
| K02 | 09/09 18:00 | Giao lại theo chỉ dẫn được duyệt, có bằng chứng giao thành công; thu COD 220.000 đồng |
| K01 | 11/09 10:00 | Yêu cầu hoàn được chấp thuận, chọn phiên bản phí v3 |
| K01 | 11/09 14:00 | Bàn giao chuyến hoàn, có bảng kê và xác nhận nhận kiện |
| K01 | 13/09 20:00 | Người gửi nhận hoàn đúng K01, đủ xác nhận nhận lại |

Thông tin đồng bộ bổ sung:

- Sự kiện xuất hoàn `E-XH-01` của K01 xảy ra 11/09 14:00 nhưng đến hệ thống lúc 11/09 16:00 do mất kết nối. Hồ sơ bàn giao xác minh được giờ 14:00.
- Cùng `E-XH-01` được gửi lại lúc 16:01. Đây là trùng sự kiện, không phải xuất hoàn lần thứ hai.
- Xác nhận nhận hoàn K01 xảy ra 13/09 20:00, đồng bộ 14/09 08:00; bằng chứng xác minh được thời điểm xảy ra.
- Sau đó hệ thống nhận thêm một bản ghi nhập điểm lưu cũ. Bản ghi này không làm kiện quay lại trạng thái đang lưu.
- Đối soát nguyên nhân xác nhận K01 quá thời gian cam kết do bên vận chuyển; đủ điều kiện giảm phí theo TT-H01. COD của K01 chưa từng được thu. Tiền COD K02 đã nộp đủ theo bảng kê, không có lệch tiền.

Hai hồ sơ LT-01 và LT-02 đều chỉ có hiệu lực loại trừ **thời gian lưu** của K01. Không cộng số giờ trên từng hồ sơ một cách máy móc và không mang khoảng miễn của K01 sang K02.

### 7.3. Tính thời gian và phí từng kiện

**K01:**

1. Lưu từ 08/09 08:00 đến 11/09 14:00: `78 giờ`.
2. Hợp hai khoảng loại trừ là 09/09 08:00–14:00: `6 giờ`.
3. Lưu hợp lệ: `78 - 6 = 72 giờ`.
4. Vượt miễn: `72 - 48 = 24 giờ`; số ngày lưu tính phí: `ceil(24/24) = 1`.
5. Phí lưu: `1 × 6.000 = 6.000 đồng`.
6. Thời gian hoàn từ 11/09 14:00 đến 13/09 20:00: `54 giờ`.
7. Quá cam kết: `54 - 48 = 6 giờ`. Có kết luận trách nhiệm nên giảm `5.000 đồng`, không phải giảm theo số giờ nếu điều khoản không quy định như vậy.
8. Phí đợt xử lý K01: `6.000 + 28.000 - 5.000 = 29.000 đồng`.

Mốc duyệt hoàn 11/09 10:00 không kết thúc lưu trong thỏa thuận này. Bốn giờ chờ xuất tiếp tục thuộc lưu. Ngược lại, hai giờ từ lúc xuất hoàn thực tế đến lúc đồng bộ không được cộng thêm vào lưu.

**K02:**

1. Lưu từ 08/09 08:00 đến lúc giao lại thành công 09/09 18:00: `34 giờ`.
2. Không có khoảng loại trừ, nhưng chưa vượt 48 giờ miễn: phí lưu `0 đồng`.
3. Chưa bàn giao hoàn, không có đợt chuyển hoàn thực tế: phí hoàn `0 đồng`.
4. COD đã thu và nộp: `220.000 đồng`, đối soát riêng.

| Kết quả | K01 | K02 | Tổng cho phạm vi ca |
|---|---:|---:|---:|
| Giờ lưu gộp | 78 | 34 | Không dùng tổng này để làm tròn phí |
| Giờ loại trừ lưu | 6 | 0 | Không chuyển phần miễn giữa kiện |
| Ngày lưu tính phí | 1 | 0 | 1 |
| Phí lưu | 6.000 | 0 | 6.000 |
| Phí hoàn cơ bản | 28.000 | 0 | 28.000 |
| Giảm phí đã duyệt | 5.000 | 0 | 5.000 |
| Phí đợt xử lý | 29.000 | 0 | **29.000** |
| COD đã thu, nộp | 0 | 220.000 | **220.000** |

Đơn hàng và vận đơn có kết quả hỗn hợp: một kiện giao thành công, một kiện đã hoàn về người gửi. Không đánh dấu toàn bộ là “không giao được” rồi đòi thu COD 500.000 đồng. Cũng không ghi 280.000 đồng COD chưa thu của K01 thành tiền thiếu của người giao vì kiện đã hoàn và chưa phát sinh thu tiền.

### 7.4. Những cách tính sai có thể phát hiện ngay

- Dùng 11/09 16:00 làm giờ kết thúc lưu: thời gian lưu thành 80 giờ; trừ 6 giờ còn 74 giờ, vượt miễn 26 giờ và bị làm tròn thành hai ngày. Phí lưu sai thành 12.000 đồng, tăng sai 6.000 đồng.
- Cộng LT-01 và LT-02 thành tám giờ: làm giảm lưu hợp lệ sai. Trong ca này kết quả làm tròn vẫn là một ngày, nhưng sai số bị che khuất và sẽ gây lệch ở ca sát ranh giới.
- Lấy ngày 14/09 08:00 làm giờ nhận hoàn: đo sai thời gian cam kết vì đó là giờ đồng bộ, không phải giờ người gửi nhận.
- Tính hai lần phí hoàn cho E-XH-01: nhân phí do gửi lại dữ liệu, không phải do phát sinh dịch vụ.
- Thu hai lần 28.000 đồng theo hai kiện trên vận đơn: K02 không phát sinh hoàn nên không có căn cứ thu.
- Lấy COD 220.000 trừ thẳng phí 29.000 rồi chỉ ghi một số ròng: làm mất dấu hai nghĩa vụ khi chưa có thỏa thuận bù trừ.

### 7.5. Hồ sơ đầu ra hoàn chỉnh và quyết định thiết kế

Bộ hồ sơ mẫu dưới đây là đầu ra nghiệp vụ cho phạm vi ca, không phải hóa đơn hay biểu phí thật. Mã đợt `DOT-601-K01` và `DOT-601-K02` là mã minh họa của hai đợt xử lý; K02 kết thúc bằng giao lại, không có đợt chuyển hoàn vật lý.

| Trường đối soát | K01 | K02 |
|---|---|---|
| Liên kết | DH-601 / VD-601 / K01 / DOT-601-K01 | DH-601 / VD-601 / K02 / DOT-601-K02 |
| Thỏa thuận | TT-H01 / v3; chọn khi duyệt hoàn 11/09 10:00 | TT-H01 / v3 theo phạm vi ca; không phát sinh hoàn |
| Kết quả và căn cứ đóng | Đã nhận hoàn; xác nhận 13/09 20:00 | Giao lại thành công; bằng chứng 09/09 18:00 |
| Đồng hồ lưu | 08/09 08:00 → 11/09 14:00; 78 giờ gộp | 08/09 08:00 → 09/09 18:00; 34 giờ gộp |
| Loại trừ và miễn | Hợp LT-01, LT-02: 6 giờ; miễn 48 giờ | Loại trừ 0 giờ; miễn 48 giờ |
| Kết quả lưu | 72 giờ hợp lệ; vượt 24 giờ; 1 ngày tính phí | 34 giờ hợp lệ; vượt 0 giờ; 0 ngày tính phí |
| Đồng hồ hoàn | 11/09 14:00 → 13/09 20:00; 54 giờ; quá 6 giờ | Không mở vì chưa bàn giao hoàn |
| Dòng lưu | 1 ngày × 6.000 = 6.000 đồng | 0 đồng |
| Dòng hoàn cơ bản | 1 kiện × 28.000 = 28.000 đồng; căn cứ E-XH-01 | 0 đồng |
| Dòng giảm phí | −5.000 đồng; đủ kết luận lỗi vận chuyển theo TT-H01 | 0 đồng |
| Tổng phí riêng | 29.000 đồng | 0 đồng |
| COD dự kiến / đã thu / đã nộp | 280.000 / 0 / 0 đồng; phần không giao nên chưa phát sinh thu | 220.000 / 220.000 / 220.000 đồng; không chênh lệch |
| Quyết định chốt | Đủ nhận hoàn và kết luận giảm phí; được chốt theo TT-H01 | Đủ bằng chứng giao lại, thu và nộp COD; không ghi nhận phí hoàn |

Tổng được chốt trong phạm vi bài là **29.000 đồng phí dịch vụ**, tách khỏi **220.000 đồng COD đã thu và nộp**. Khóa nghiệp vụ của dòng phí gốc gồm khách hàng hợp đồng + kiện + đợt xử lý + loại phí; phiên bản bản tính được giữ để truy lịch sử, không tạo quyền thu thêm cùng khoản gốc khi tính lại. Điều chỉnh sau chốt liên kết dòng gốc và chỉ ghi nhận phần chênh lệch được duyệt. Tham chiếu LT-01, LT-02, E-XH-01 và các chứng từ nhận/giao phải mở được trong hồ sơ nghiệp vụ được cấp quyền, không chỉ tồn tại dưới dạng chú thích tự do.

**Phân tích lựa chọn thiết kế:**

1. **Kết quả theo kiện, tổng hợp lên vận đơn:** K02 được giao lại còn K01 hoàn, nên trạng thái vận đơn là hỗn hợp. Cách này ngăn việc thu hai phí hoàn hoặc coi toàn bộ 500.000 đồng COD là chưa thu.
2. **Tách giờ xảy ra khỏi giờ nhận dữ liệu:** Đồng hồ dùng 14:00 đã xác minh của E-XH-01, còn 16:00 phục vụ kiểm tra chậm đồng bộ. Giữ cả hai giúp giải thích phí một ngày thay vì hai ngày mà không xóa dấu vết mất kết nối.
3. **Lưu từng thành phần thay vì một số tiền ròng:** 6.000 + 28.000 − 5.000 được giữ riêng với phiên bản giá và căn cứ duyệt. Nhờ vậy, kết luận lỗi thay đổi chỉ điều chỉnh dòng liên quan, không làm sai COD hoặc sửa thời gian đã xác minh.
4. **Hợp khoảng trước khi miễn và làm tròn:** Sáu giờ loại trừ được truy ngược về cả hai hồ sơ, không coi tám giờ trên hai hồ sơ là tám giờ thực tế. Đây là điều kiện để kết quả lặp lại ổn định tại ranh giới 72 giờ.

**Nhánh ngoại lệ của sản phẩm mẫu:** Nếu tại thời điểm đối soát chưa có xác nhận người gửi nhận K01 và cũng chưa có kết luận ngoại lệ được duyệt, giữ K01 ở trạng thái đang hoàn/chờ xác minh. Vẫn xác định được phí lưu 6.000 đồng và điều kiện phát sinh phí hoàn cơ bản 28.000 đồng từ bàn giao; chưa chốt thời gian hoàn hay tự giảm 5.000 đồng. Báo cáo phần K01 là tạm tính 34.000 đồng trước điều chỉnh và chỉ chốt cả đợt theo điều kiện TT-H01; K02 không bị mở lại. Khi bằng chứng nhận hoàn và trách nhiệm đến đủ, cập nhật bản tính có lịch sử thành 29.000 đồng, không ghi đè âm thầm bản cũ.

## 8. Quy trình tính, đối soát và chốt

Sơ đồ thể hiện hai luồng kết thúc khác nhau và cổng bằng chứng trước khi chốt:

```mermaid
flowchart TD
    A["Nhập lưu hợp lệ từng kiện"] --> B["Chọn thỏa thuận và phiên bản"]
    B --> C["Xác minh mốc, hợp khoảng loại trừ"]
    C --> D{"Kết quả xử lý kiện?"}
    D -->|"Giao lại được phép"| E["Dừng lưu tại bằng chứng giao thành công"]
    D -->|"Bàn giao hoàn hợp lệ"| F["Dừng lưu, mở đồng hồ hoàn"]
    D -->|"Chưa đủ bằng chứng"| G["Giữ mở, gắn nhãn tạm tính"]
    F --> H{"Đủ nhận hoàn hoặc kết luận ngoại lệ được duyệt?"}
    H -->|"Chưa"| G
    H -->|"Đủ"| I["Đánh giá thời gian hoàn và trách nhiệm"]
    E --> J["Tính dòng phí, đối chiếu COD riêng"]
    I --> J
    J --> K{"Đủ điều kiện chốt?"}
    K -->|"Chưa"| G
    K -->|"Đủ"| L["Chốt và giữ phiên bản, bằng chứng"]
    G -->|"Bổ sung bằng chứng hợp lệ"| C
```

Khi bổ sung bằng chứng, chỉ tính lại phần bị ảnh hưởng; trạng thái của kiện đã nhận hoàn không lùi về đang lưu vì một sự kiện nhập cũ đến sau. Sơ đồ không thay thế điều kiện phát sinh phí trong từng thỏa thuận.

### Bước 1: Khoanh phạm vi tính

Lập danh sách kiện và đợt xử lý đang tính, chỉ rõ kiện giao lại, kiện xuất hoàn, kiện đã nhận hoàn và kiện còn mở. Không chọn toàn bộ vận đơn chỉ vì trạng thái tổng có chữ “hoàn”.

### Bước 2: Chọn thỏa thuận đúng hiệu lực

Gắn phiên bản, dịch vụ, tuyến, đơn vị tính và nguồn dữ liệu tính cước. Thiếu điều khoản hoàn một phần hoặc mốc chọn giá phải được đưa ra xác nhận, không tự chọn cách có lợi cho một bên.

### Bước 3: Xác minh chuỗi sự kiện

Đối chiếu quét mã với bảng kê, bằng chứng giao hàng hoặc nhận hoàn. Loại bản gửi lại của cùng sự kiện; phân biệt quét nhắc với bàn giao mới. Mốc kết thúc trước mốc bắt đầu, hai địa điểm bất khả thi hoặc thiếu mã kiện là sai lệch cần xử lý, không tạo thời lượng âm rồi ép về không để chốt.

### Bước 4: Lập các khoảng thời gian

Xác định bắt đầu, kết thúc, tạm dừng và thời gian miễn cho từng đồng hồ. Hợp nhất khoảng chồng nhau, cắt phần nằm ngoài phạm vi, giữ căn cứ phê duyệt. Khoảng đang mở chỉ cho ra giá trị tạm tính tại một thời điểm chụp rõ ràng.

### Bước 5: Tính khoản phí và điều chỉnh

Tính ở đúng đơn vị hợp đồng, làm tròn đúng một lần tại vị trí đã định nghĩa rồi mới cộng các dòng. Tách phí lưu, hoàn cơ bản, phụ phí và giảm phí. Không tự dùng khoản điều chỉnh để làm khớp tổng tiền dự kiến.

### Bước 6: Đối chiếu COD và trách nhiệm

So sánh COD dự kiến theo phần giao thực tế với bằng chứng thu và nộp tiền. Chênh lệch COD chuyển sang luồng đối soát thu hộ, không thay đổi số giờ lưu hoặc trạng thái hoàn. Với quá cam kết, chỉ rõ bên chịu trách nhiệm và điều khoản điều chỉnh áp dụng.

### Bước 7: Chốt hoặc giữ chờ xác minh

Chỉ chốt khi đủ điều kiện của thỏa thuận. Có thể chốt phần kiện đủ bằng chứng và giữ mở phần còn lại nếu quy trình cho phép. Báo cáo phải cho thấy tổng đã chốt, tổng tạm tính và phần đang tranh chấp; không trộn thành một số “phải thu” duy nhất.

### Bước 8: Xử lý phát sinh sau chốt

Bằng chứng đến muộn có thể dẫn đến điều chỉnh, nhưng phải giữ tham chiếu bản tính trước, chênh lệch, lý do, người duyệt và kỳ điều chỉnh. Gửi lại dữ liệu không được phát sinh thêm một khoản thu cùng khóa nghiệp vụ.

### Hồ sơ kết quả cần truy ngược được

Một dòng phí lưu không nên chỉ có “1 ngày, 6.000 đồng”. Cần truy ra được:

- Kiện, vận đơn, đợt xử lý và khách hàng chịu phí.
- Thỏa thuận, phiên bản giá và căn cứ chọn phiên bản.
- Các mốc sự kiện đã dùng, thời điểm xảy ra, tham chiếu bằng chứng.
- Thời gian gộp, các khoảng loại trừ đã hợp nhất, thời gian miễn và số đơn vị sau làm tròn.
- Đơn giá, số tiền từng thành phần, điều chỉnh và lý do.
- Kết quả kiểm tra COD riêng nếu kiện thuộc vận đơn có thu hộ.
- Trạng thái tạm tính/đã chốt/đang tranh chấp và lịch sử điều chỉnh.

Hồ sơ này giúp kho, điều phối, chăm sóc khách hàng và đối soát giải thích cùng một phép tính, thay vì mỗi bộ phận suy luận từ một trạng thái tổng khác nhau.

## 9. Tiêu chí nghiệm thu gắn với vận hành

Các tiêu chí dưới đây dùng bộ quy tắc TT-H01 để tránh kiểm thử mơ hồ:

| Đầu vào hoặc sự kiện | Kết quả cần quan sát |
|---|---|
| Lưu hợp lệ đúng 48 giờ | Không phát sinh ngày lưu tính phí |
| Lưu hợp lệ 48 giờ 01 phút | Một ngày tính phí, không bỏ phần phút trước khi so ngưỡng |
| Lưu hợp lệ 72 giờ và 72 giờ 01 phút | Lần lượt một và hai ngày tính phí |
| Hai khoảng loại trừ chồng nhau như LT-01, LT-02 | Loại sáu giờ, có thể truy ngược hai hồ sơ |
| Một khoảng loại trừ vượt ra ngoài kỳ lưu | Chỉ trừ phần giao với kỳ lưu, không làm thời gian âm |
| E-XH-01 được gửi lại | Vẫn một sự kiện bàn giao có hiệu lực, một phí hoàn cơ bản |
| Quét nhắc có mã khác nhưng cùng bàn giao | Không tự tạo đợt hoàn mới; có cơ chế xác minh bản trùng nghiệp vụ |
| Xuất hoàn thực tế 14:00, đồng bộ 16:00, bằng chứng hợp lệ | Lưu kết thúc 14:00; bản tính nêu nguồn thời điểm đã xác minh |
| Nhập lưu cũ đến sau xác nhận nhận hoàn | Không lùi trạng thái, không mở lại lưu, không nhân phí |
| K01 hoàn, K02 giao lại thành công | Chỉ K01 có phí hoàn; COD K02 giữ nguyên dòng thu, nộp |
| K01 hoàn mất 54 giờ, lỗi vận chuyển đã được duyệt | Ghi quá cam kết sáu giờ và giảm 5.000 đồng theo điều khoản |
| Chưa có xác nhận nhận hoàn | Không tự chốt giờ kết thúc; kết quả đang mở có nhãn tạm tính |
| Thiếu bằng chứng giờ xuất hoặc đồng hồ thiết bị không đáng tin | Giữ chờ xác minh phần bị ảnh hưởng, không dùng tùy tiện giờ có lợi hơn |
| COD thực nộp thấp hơn chứng từ thu | Mở chênh lệch COD, không sửa phí để số ròng nhìn có vẻ khớp |
| Chạy lại cùng dữ kiện, cùng phiên bản giá | Cùng kết quả, không phát sinh thu lặp |
| Nhận bằng chứng đính chính sau kỳ đã chốt | Tạo điều chỉnh có liên kết và phê duyệt, không ghi đè mất lịch sử |

Cần kiểm tra cả số tiền lẫn danh sách kiện và bằng chứng. Một ca có tổng tiền đúng do hai lỗi bù nhau vẫn chưa đạt nghiệm thu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng giờ duyệt lệnh hoặc giờ đồng bộ để kết thúc lưu | Đồng nhất trạng thái với bàn giao; ca K01 có thể bị thiếu bốn giờ hoặc thừa hai giờ, làm sai bậc phí | Sai: lấy 11/09 16:00 vì hệ thống vừa nhận tin. Đúng: dùng 11/09 14:00 theo bàn giao đã xác minh, lưu giờ nhận ở trường riêng |
| Cộng mọi giờ trên hồ sơ miễn mà không cắt, hợp khoảng | Các hồ sơ chồng nhau hoặc vượt kỳ lưu làm thời gian hợp lệ bị giảm giả; sai có thể bị làm tròn che khuất | Cắt mỗi khoảng vào kỳ lưu, hợp phần chồng rồi mới trừ; LT-01 và LT-02 loại sáu giờ, không phải tám giờ |
| Bỏ phần phút trước khi so ngưỡng, hoặc làm tròn ở mỗi kho | Hiểu “ngày” không rõ và làm tròn sai tầng khiến kết quả đổi theo số chặng vận chuyển | Ghi rõ mỗi 24 giờ hoặc phần lẻ và làm tròn một lần theo TT-H01; 72 giờ 01 phút hợp lệ là hai ngày tính phí, không phải một |
| Nhân phí hoàn theo số kiện trên vận đơn hoặc số lần quét | Không gắn dòng phí với kiện thực xuất hoàn; giao một phần hoặc gửi lại E-XH-01 tạo thu lặp | Chỉ tạo phí theo đơn vị hợp đồng và bàn giao hợp lệ; khóa chống lặp giữ E-XH-01 có một hiệu lực, K02 không có phí hoàn |
| Cứ hoàn quá 48 giờ là tự giảm hoặc cộng phí | Trộn chỉ số cam kết với điều kiện tài chính; chưa xác minh trách nhiệm vẫn sửa tiền, hoặc tự thu phụ phí không có thỏa thuận | Ghi thời gian và mức vượt riêng; chỉ giảm 5.000 đồng khi đủ kết luận lỗi và điều kiện TT-H01, không tạo phụ phí hoàn chậm |
| Ghi một số COD ròng, sửa phí để bù tiền nộp thiếu | Gộp hai nghĩa vụ khác nhau làm mất hồ sơ chênh lệch và khó xác định bên chịu trách nhiệm | Giữ COD dự kiến, đã thu, đã nộp và các dòng phí riêng; COD nộp thiếu mở đối soát thu hộ, không sửa giờ hoặc giá hoàn |
| Đóng kiện thiếu chứng từ hoặc ghi đè kỳ đã chốt khi có tin muộn | Ưu tiên tổng vận đơn hơn bằng chứng từng kiện; mất lịch sử và có thể vừa sai trạng thái vừa thu lại | Giữ mở đúng kiện thiếu căn cứ; chứng từ đến sau kỳ chốt tạo bản điều chỉnh liên kết dòng cũ, có chênh lệch, lý do và phê duyệt |

## Bài thực hành

Bốn bài dưới đây là các ca **độc lập**, không cộng vào DH-601 hoặc cộng dữ kiện giữa các bài. Trừ chỗ nêu khác, dùng đúng TT-H01 v3 ở mục 7.1, hàng hóa thông thường, cùng múi giờ `Asia/Ho_Chi_Minh`, không phụ phí, không xét thuế và không tự bù trừ COD.

### Bài 1. Tính một đợt đầy đủ với một khoảng loại trừ

Một kiện khác là `K03`, áp dụng cùng cách tính TT-H01 và không có phụ phí:

- Nhập lưu hợp lệ ngày 20/09/2025 lúc 09:00.
- Khoảng loại trừ lưu được duyệt từ 20/09 18:00 đến 21/09 03:00.
- Bàn giao hoàn hợp lệ ngày 23/09 lúc 12:00.
- Người gửi nhận hoàn ngày 25/09 lúc 12:00.
- Tất cả thời điểm cùng múi giờ của ca trước; không có khoảng tạm dừng thời gian hoàn.
- Hồ sơ đầy đủ, áp dụng đúng phiên bản v3. COD của kiện bằng 0.

**Đầu ra cần nộp:**

1. Tính giờ lưu gộp, giờ lưu hợp lệ và số ngày tính phí.
2. Tính thời gian hoàn và kết luận có vượt cam kết hay không.
3. Lập ba dòng: phí lưu, phí hoàn cơ bản, giảm phí. Tính tổng phí của riêng K03.
4. Nếu xác nhận nhận hoàn chưa đồng bộ và chưa có nguồn bằng chứng khác, mục nào chưa thể chốt?

### Bài 2. Cắt và hợp khoảng tại ranh giới làm tròn

Kiện `K04` nhập lưu 01/10/2025 08:00; bàn giao hoàn 04/10/2025 13:30; người gửi nhận hoàn 06/10/2025 13:30. Hai khoảng loại trừ lưu đã duyệt là 30/09/2025 22:00 → 01/10/2025 10:00 và 01/10/2025 09:00 → 01/10/2025 13:00. Không có khoảng tạm dừng hoàn; chứng từ đủ, COD bằng 0.

**Đầu ra cần nộp:** Vẽ hoặc liệt kê các khoảng sau cắt và sau hợp; tính giờ lưu gộp, giờ lưu hợp lệ, số ngày tính phí, thời gian hoàn và bảng ba dòng phí. Giải thích vì sao cộng riêng hai khoảng sau cắt vẫn cho kết quả sai và có làm đổi tiền hay không.

### Bài 3. Mất kết nối, quét trùng và thiếu nhận hoàn

Kiện `K05` nhập lưu 05/10/2025 08:00, bàn giao hoàn thực tế 08/10/2025 08:00. Sự kiện bàn giao `E-K05-XH` đồng bộ lúc 10:00 cùng ngày, gửi lại đúng mã lúc 10:01; hồ sơ xác minh được giờ xảy ra 08:00. Không có loại trừ lưu hoặc tạm dừng hoàn; COD bằng 0. Một bản ghi nhập lưu cũ của chính lần nhập 05/10 đến hệ thống ngày 09/10, không phải lần nhập mới. Tại thời điểm chụp báo cáo **10/10/2025 10:00**, chưa có bằng chứng nhận hoàn, chưa có kết luận ngoại lệ và chưa xác định trách nhiệm chậm.

**Đầu ra cần nộp:** Lập dòng thời gian có cả giờ xảy ra và giờ nhận; tính phần lưu đã đủ căn cứ và thời gian hoàn đang mở tại thời điểm chụp. Ghi rõ số lần phát sinh phí hoàn, phí tạm tính trước điều chỉnh, trạng thái chốt, bằng chứng còn thiếu và có được giảm 5.000 đồng ngay không.

### Bài 4. Thiết kế đối soát vận đơn giao một phần, lệch COD

Vận đơn `VD-606` có hai kiện `K06A` và `K06B`, cùng nhập lưu 10/10/2025 08:00. Không có loại trừ hay tạm dừng; mọi sự kiện dưới đây đã xác minh:

- K06A giao lại theo chỉ dẫn hợp lệ ngày 11/10/2025 08:00. COD phân bổ của kiện là 150.000 đồng, chứng từ ghi đã thu đủ 150.000 đồng, bảng kê nộp chỉ có 145.000 đồng; chưa có kết luận xử lý chênh lệch.
- K06B được chấp thuận hoàn ngày 12/10/2025 10:00, bàn giao hoàn ngày 13/10/2025 08:00, người gửi nhận ngày 15/10/2025 14:00. Kết luận lỗi bên vận chuyển đã duyệt, đủ điều kiện giảm phí TT-H01. COD phân bổ 250.000 đồng chưa từng được thu.
- Phạm vi ca dùng v3 như quy định chung; cho phép đóng phần giao nhận và phí đủ chứng từ trong khi hồ sơ lệch COD còn mở.

**Đầu ra cần nộp:** Lập bảng theo kiện gồm kết quả giao nhận, giờ lưu, giờ hoàn nếu có, phí lưu, hoàn, giảm phí, COD dự kiến/đã thu/đã nộp và trạng thái đối soát. Kết luận tổng phí và chênh lệch COD của ca. Viết ba tiêu chí Given–When–Then cho hoàn một phần, gửi lại sự kiện bàn giao và nộp COD thiếu; không dùng phép bù trừ để che chênh lệch.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.**

1. Lưu gộp từ 20/09 09:00 đến 23/09 12:00 là `75 giờ`. Khoảng loại trừ là `9 giờ`; lưu hợp lệ `75 − 9 = 66 giờ`. Vượt miễn `66 − 48 = 18 giờ`, làm tròn một lần thành `1 ngày`, phí lưu `6.000 đồng`.
2. Hoàn từ 23/09 12:00 đến 25/09 12:00 là `48 giờ`, đúng ngưỡng cam kết, không quá hạn; dùng dấu `>` để kết luận vượt, không dùng `≥`.
3. Ba dòng là lưu `6.000`, hoàn cơ bản `28.000`, giảm phí `0`; tổng riêng K03 `34.000 đồng`, chưa xét thuế. Không giảm 5.000 đồng vì không có quá hạn.
4. Trong nhánh chưa có bằng chứng nhận hoàn, chưa thể chốt mốc kết thúc và kết luận cuối về thời gian hoàn, nên chưa chốt khoản điều chỉnh phụ thuộc kết quả đó. Phí lưu đã xác định từ bàn giao hoàn hợp lệ; phí hoàn cơ bản đủ điều kiện phát sinh nhưng cả đợt vẫn tuân điều kiện chốt TT-H01, không tự đóng bằng ngày báo cáo.

**Bài 2.**

- Cắt vào kỳ lưu: khoảng thứ nhất chỉ còn 01/10 08:00–10:00 (`2 giờ`); khoảng thứ hai là 01/10 09:00–13:00 (`4 giờ`). Hợp hai khoảng thành 01/10 08:00–13:00 (`5 giờ`) vì có một giờ chồng nhau.
- Lưu gộp `77 giờ 30 phút`; hợp lệ `72 giờ 30 phút`; vượt miễn `24 giờ 30 phút`. Hai ngày tính phí cho ra phí lưu `12.000 đồng`; không bỏ 30 phút trước khi làm tròn.
- Hoàn đúng `48 giờ`, không quá cam kết. Bảng phí: lưu `12.000`, hoàn `28.000`, giảm `0`; tổng `40.000 đồng`.
- Cộng hai khoảng sau cắt thành sáu giờ là đếm đôi một giờ; lưu hợp lệ bị tính sai thành `71 giờ 30 phút`, chỉ còn một ngày tính phí. Tổng sai `34.000 đồng`, thấp hơn đúng `6.000 đồng`. Lấy nguyên khoảng đầu trước khi cắt còn sai thêm vì trừ cả thời gian trước nhập lưu.

**Bài 3.**

| Mốc nghiệp vụ | Giờ hệ thống nhận | Cách dùng |
|---|---|---|
| Nhập lưu 05/10 08:00 | Đề không cung cấp giờ nhận lần đầu | Dùng mốc nhập đã xác minh; không tự điền giờ nhận |
| Bàn giao hoàn 08/10 08:00 | 08/10 10:00 | Dừng lưu, mở hoàn theo giờ xảy ra đã xác minh |
| Gửi lại E-K05-XH, vẫn cùng bàn giao 08/10 08:00 | 08/10 10:01 | Không tạo bàn giao hoặc phí mới |
| Bản nhập cũ vẫn chỉ lần nhập 05/10 08:00 | Ngày 09/10, đề không cho giờ cụ thể | Không lùi trạng thái từ đang hoàn về đang lưu |
| Chưa có nhận hoàn tại mốc chụp 10/10 10:00 | Chưa có | Không đặt mốc kết thúc giả |

Lưu đủ căn cứ là `72 giờ`, vượt miễn `24 giờ`, một ngày tính phí `6.000 đồng`. Một lần bàn giao hợp lệ làm phát sinh một phí hoàn cơ bản `28.000 đồng`; bản gửi lại không làm tăng phí. Tại mốc chụp, hoàn đang mở được `50 giờ`, quan sát đã hơn ngưỡng 48 giờ hai giờ, nhưng **chưa phải thời gian hoàn cuối cùng**. Tạm tính trước điều chỉnh là `34.000 đồng`; không tự giảm 5.000 đồng vì chưa đủ kết luận trách nhiệm. Giữ đợt đang hoàn/chờ xác minh, chưa chốt theo TT-H01; cần bằng chứng nhận đúng kiện hoặc kết luận ngoại lệ được duyệt và hồ sơ trách nhiệm nếu xét giảm phí.

**Bài 4.**

| Kết quả | K06A | K06B |
|---|---|---|
| Giao nhận | Giao lại thành công | Đã nhận hoàn |
| Lưu hợp lệ | 24 giờ; chưa vượt miễn | 72 giờ; vượt 24 giờ, một ngày |
| Hoàn | Không mở | 54 giờ; quá 6 giờ |
| Lưu / hoàn / giảm | 0 / 0 / 0 đồng | 6.000 / 28.000 / 5.000 đồng |
| Tổng phí | 0 đồng | 29.000 đồng |
| COD dự kiến / thu / nộp | 150.000 / 150.000 / 145.000 đồng | 250.000 / 0 / 0 đồng; chưa phát sinh thu do hoàn |
| Trạng thái đối soát | Giao nhận và phí đủ căn cứ; hồ sơ lệch COD còn mở | Đủ chứng từ nhận hoàn và giảm phí để chốt theo ca |

Tổng phí riêng ca là `29.000 đồng`. COD đã thu `150.000`, đã nộp `145.000`, chênh thiếu nộp `5.000 đồng` cần xác minh; không cộng 250.000 đồng chưa thu của kiện hoàn vào tiền thiếu. Không lấy chênh lệch COD trừ vào giảm phí vì hai khoản độc lập về căn cứ.

1. **Given** K06A có bằng chứng giao lại và K06B có bàn giao, nhận hoàn hợp lệ, **When** tổng hợp VD-606, **Then** vận đơn có kết quả hỗn hợp, chỉ K06B phát sinh phí hoàn; K06A giữ nguyên kết quả giao thành công. Điều này bảo vệ đơn vị tính theo kiện.
2. **Given** bàn giao K06B đã tạo một phí hoàn, **When** nhận lại chính sự kiện đó với cùng mã nguồn, **Then** số bàn giao có hiệu lực và phí hoàn cơ bản vẫn là một; giữ nhật ký nhận lại để kiểm tra. Đây là kiểm soát thu lặp, không xóa lịch sử sự kiện đến.
3. **Given** K06A thu 150.000 và bảng kê nộp 145.000, **When** đối soát, **Then** mở chênh lệch 5.000 đồng, không đổi thời gian, phí hoặc COD của K06B; phần giao nhận đã xác minh không bị mở lại chỉ vì lệch tiền. Chỉ kết luận trách nhiệm sau khi có hồ sơ xử lý chênh lệch.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng trạng thái “đã hoàn” của vận đơn để kết thúc đồng hồ của mọi kiện?
2. Một sự kiện bàn giao có giờ xảy ra và giờ đồng bộ khác nhau: cần điều kiện gì để dùng giờ xảy ra, và phải làm gì nếu hai nguồn bằng chứng mâu thuẫn?
3. Vì sao phải cắt, hợp khoảng loại trừ trước khi trừ thời gian miễn trong TT-H01?
4. “Miễn hai ngày” còn thiếu những định nghĩa nào để hai bên tính ra cùng kết quả?
5. Hoàn quá cam kết có tự động làm tăng hoặc giảm phí không? Điều gì quyết định khoản điều chỉnh?
6. COD chưa thu của kiện hoàn khác gì COD đã thu nhưng nộp thiếu, và có được tự gộp với phí không?
7. Nếu chứng từ hợp lệ đến sau kỳ đã chốt, vì sao cần điều chỉnh liên kết thay vì sửa trực tiếp dòng cũ?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–7</summary>

1. Trạng thái tổng có thể che việc chỉ một phần kiện được nhận hoàn. Mốc kết thúc phải gắn với đúng kiện và bằng chứng nhận; kiện chưa được xác nhận vẫn mở dù các kiện khác đã xong.
2. Chỉ dùng giờ xảy ra khi đã xác minh nguồn và bằng chứng theo quy trình, đồng thời giữ giờ nhận để kiểm tra đồng bộ. Nếu chứng cứ mâu thuẫn hoặc đồng hồ thiết bị không đáng tin, giữ phần kết quả liên quan ở trạng thái chờ xác minh, không chọn giờ có lợi cho bên nào.
3. Cắt giúp không loại thời gian ngoài kỳ lưu; hợp giúp không đếm hai lần phần chồng nhau. TT-H01 quy định trừ phần loại trừ hợp lệ trước rồi mới miễn 48 giờ và làm tròn, nên đổi thứ tự hay cộng từng hồ sơ có thể đổi số tiền.
4. Cần xác định 48 giờ liên tục, ngày lịch hay ngày làm việc; mốc bắt đầu/kết thúc, múi giờ, giờ cắt ngày, lịch nghỉ nếu có và thứ tự loại trừ–miễn–làm tròn. Những định nghĩa này quyết định cách xử lý nhập cuối ngày và thời gian sát ngưỡng.
5. Không. Quá cam kết trước hết là chỉ số thời gian; điều chỉnh cần điều khoản áp dụng, điều kiện ngoại lệ và kết luận trách nhiệm được duyệt. TT-H01 giảm cố định 5.000 đồng khi đủ điều kiện, không giảm theo từng giờ và không tự tạo phụ phí hoàn chậm.
6. Kiện hoàn chưa thu COD chưa phát sinh nghĩa vụ nộp số tiền đó; tiền đã thu mà nộp thiếu là chênh lệch trong luồng thu hộ cần xác minh. Phí dịch vụ là khoản khác, chỉ được bù trừ khi có cơ chế đã thỏa thuận và vẫn phải thể hiện các dòng riêng.
7. Cần giữ khả năng giải thích bản đã chốt, kỳ đối soát và số chênh lệch. Bản điều chỉnh phải liên kết dòng cũ, nêu bằng chứng, lý do, người duyệt và kỳ điều chỉnh; gửi lại chứng từ không được tạo thêm lần thu gốc.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng tính có khách hàng hợp đồng, vận đơn, kiện, đợt xử lý và loại phí; không lấy số lần quét làm đơn vị thu.
- [ ] Phiên bản thỏa thuận và mốc chọn phiên bản được lưu; tính lại không tự nhảy sang giá mới.
- [ ] Mốc mở/đóng lưu và hoàn đúng điều khoản, có bằng chứng đã xác minh; tách giờ xảy ra khỏi giờ nhận.
- [ ] Đơn vị giờ/ngày, múi giờ, lịch làm việc nếu có và cách làm tròn được định nghĩa đủ để tái lập kết quả.
- [ ] Các khoảng loại trừ được duyệt cho đúng kiện, đúng đồng hồ; đã cắt vào kỳ lưu và hợp phần chồng nhau trước khi trừ.
- [ ] Các ca 48 giờ, 48 giờ 01 phút, 72 giờ và 72 giờ 01 phút ra lần lượt 0, 1, 1, 2 ngày theo TT-H01.
- [ ] Bằng chứng xuất lúc 14:00, đồng bộ 16:00 đã xác minh không làm tăng thêm ngày lưu; sự kiện cũ đến muộn không lùi trạng thái.
- [ ] Gửi lại sự kiện bàn giao không tạo đợt hoàn hoặc dòng phí cơ bản trùng; vẫn giữ nhật ký nhận lại.
- [ ] Khi hoàn một phần, chỉ đóng các kiện đủ căn cứ và tính phí theo đơn vị hợp đồng; kiện giao lại không bị gán phí hoàn.
- [ ] Kiện thiếu nhận hoàn có nhãn đang mở/tạm tính và mốc chụp báo cáo; khoản giảm chỉ chốt khi đủ điều kiện và trách nhiệm.
- [ ] COD dự kiến, đã thu, đã nộp và chênh lệch được ghi riêng khỏi phí; chênh lệch không bị che bằng sửa phí hoặc bù trừ chưa được phép.
- [ ] Chứng từ sau chốt tạo điều chỉnh có liên kết, chênh lệch và phê duyệt; có thể truy ngược bản đã chốt và kết quả chạy lại.

## Kết luận

Tính phí chuyển hoàn bắt đầu từ việc xác định đúng kiện và chuỗi bàn giao, không bắt đầu từ việc nhân một trạng thái “hoàn” với biểu giá. Một kết quả đáng tin phải tách thời gian lưu, thời gian hoàn và COD; chọn đúng phiên bản thỏa thuận; xử lý quét trùng, mất kết nối và cập nhật muộn mà không nhân phí hoặc mất lịch sử. Khi chưa đủ bằng chứng, cần giữ rõ phần tạm tính và phần đã chốt thay vì tạo ra một con số có vẻ chính xác nhưng không giải thích được.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu cấu trúc sự kiện hoặc điều kiện dịch vụ thực tế, **không** xác nhận các mức 48 giờ, 6.000, 28.000 hay 5.000 đồng của TT-H01. Khi áp dụng vận hành, phải chọn đúng quốc gia, sản phẩm dịch vụ, bản điều kiện và thỏa thuận đã ký có hiệu lực.

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu cách biểu diễn sự kiện truy xuất, thời điểm sự kiện, thời điểm ghi nhận và ngữ cảnh bàn giao để phân biệt giờ nghiệp vụ với giờ nhận dữ liệu; chuẩn sự kiện không tự quyết định biểu phí.
2. [UPS — Trang chính thức, mục điều kiện vận chuyển và hướng dẫn giá](https://www.ups.com/): Chọn thị trường và phiên bản tài liệu để tra điều kiện giao không thành công, trả lại người gửi, khoản phí liên quan và căn cứ áp dụng; không suy mức giá của một thị trường cho hợp đồng khác.
3. [Vietnam Post — Cổng thông tin chính thức](https://vnpost.vn/): Tra cứu đúng dịch vụ trong nước, điều kiện phát, chuyển hoàn và bảng giá đang áp dụng, sau đó đối chiếu phụ lục hợp đồng để xác định thời gian lưu, phí hoàn và phạm vi thu hộ cụ thể.
