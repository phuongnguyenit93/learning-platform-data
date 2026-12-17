# Quản lý khoảng hiệu lực và phiên bản của một mức giá

> **Trọng tâm:** Đặc tả phạm vi, khoảng hiệu lực và phiên bản giá được dùng tại từng quyết định nhận đơn. **Nguyên tắc cốt lõi:** Giá hiện hành phục vụ giao dịch mới, còn tiền của giao dịch đã nhận phải bám căn cứ lịch sử và chính sách đã cam kết, không bị lịch giá sửa về sau viết lại.

## Mục tiêu học tập

- Phân biệt thời điểm tạo, duyệt, công bố, bắt đầu hiệu lực và chốt giá trên một dòng mua.
- Thiết kế phạm vi giá, quy ước biên và bộ dữ liệu kiểm thử cho lịch nối tiếp, chồng hoặc có khoảng trống.
- Kiểm chứng một quyết định dùng đúng ngữ cảnh, phiên bản có thẩm quyền và nội dung khách đã đồng ý.
- Xử lý giỏ qua mốc chuyển, yêu cầu gửi lại, tranh chiếc cuối và thanh toán đến muộn mà không nhân đôi cam kết.
- Tính khoản hoàn từng phần từ phân bổ gốc và tái hiện quyết định sau khi lịch giá bị thay đổi.

## 1. Giá có hiệu lực là một quyết định, không chỉ là một con số

Cùng một biến thể có thể được bán với giá khác nhau vào hai thời điểm, trên hai kênh hoặc cho hai nhóm khách. Khách có thể mở trang trước khi đợt giá mới bắt đầu, giữ giỏ qua mốc chuyển giá rồi gửi yêu cầu đặt hàng từ một màn hình chưa cập nhật. Nếu hệ thống chỉ lưu một trường “giá hiện tại”, nhóm vận hành khó giải thích vì sao hai đơn gần nhau có tiền hàng khác nhau, còn nhóm kiểm thử không biết giá nào phải thắng tại đúng mốc chuyển tiếp.

Bài học này tập trung vào khoảng hiệu lực và phiên bản của **giá bán được chọn cho một dòng mua**. Mục tiêu là đặc tả được giá nào áp dụng, dựa trên dữ kiện nào, tại điểm quyết định nào; sau khi nhận đơn, phải giữ đủ căn cứ để tính tiền, xử lý gửi lại và hoàn từng phần mà không dùng nhầm bảng giá mới.

Không coi các nguyên tắc ở đây là mặc định của mọi nền tảng. Cửa hàng phải quyết định chính sách giữ giá, điểm chấp nhận đơn, phạm vi giá và xử lý xung đột. Những dữ kiện của cửa hàng Mộc trong bài là giả định học tập được nêu rõ để có thể kiểm chứng kết quả.

Một dòng giá nên trả lời được ít nhất các câu hỏi:

- Đây là giá cho biến thể, quy cách, tiền tệ và ngữ cảnh bán nào?
- Khoảng nào được phép dùng giá này để nhận một giao dịch mới?
- Phiên bản nào đã được phê duyệt, công bố và thực sự dùng để quyết định?
- Việc thay lịch, kết thúc sớm hoặc sửa giá tạo bằng chứng gì?
- Một đơn đã nhận trước mốc chuyển có bị đổi tiền không?
- Nếu tiền hoặc một yêu cầu gửi lại đến sau mốc chuyển, hệ thống xử lý theo giao dịch cũ hay tạo quyết định mới?

## 2. Chọn đúng phạm vi trước khi so sánh hai khoảng giá

### 2.1. Khóa nghiệp vụ của một đề xuất giá

Hai bản ghi có cùng mã sản phẩm và thời gian chồng nhau chưa chắc xung đột. Chúng có thể dành cho hai biến thể, hai tiền tệ hoặc hai nhóm khách khác nhau. Ngược lại, hai dòng mang tên bảng giá khác nhau vẫn có thể cạnh tranh cho cùng một yêu cầu mua nếu khách đủ điều kiện dùng cả hai.

| Thành phần phạm vi | Điều cần chốt | Ví dụ sai khi bỏ qua |
|---|---|---|
| Đơn vị hàng | Sản phẩm cha, biến thể, gói bán, đơn vị tính | Giá chai 500 ml bị dùng cho thùng 12 chai |
| Chủ thể bán | Nhà bán hoặc đề xuất bán cụ thể nếu có nhiều nhà bán | Giá của nhà bán A xuất hiện trên dòng mua của B |
| Tiền tệ và cách biểu diễn | VND hay đồng tiền khác; giá đã gồm thuế hay chưa theo chính sách mẫu | So trực tiếp 300.000 VND với 12 đơn vị ngoại tệ |
| Kênh và thị trường | Website, ứng dụng, điểm bán; vùng giá | Giá riêng ứng dụng bị dùng cho website không đủ quyền |
| Người mua | Khách lẻ, thành viên hoặc nhóm được xác định rõ | Chưa xác minh hạng thành viên đã dùng giá thành viên |
| Số lượng và quy cách | Ngưỡng tính cho từng dòng, gộp cùng SKU hay cả đơn | Hai dòng cùng SKU vượt ngưỡng nhưng được tính như hai lần mua lẻ |
| Thời gian | Múi giờ, mốc đánh giá, đầu và cuối khoảng | Cùng một mốc bị coi là thuộc cả hai đợt |

Không nhất thiết mỗi cửa hàng có tất cả chiều trên. Chỉ đưa vào khóa hoặc điều kiện những chiều thực sự tồn tại; không tự sinh phân khúc hay quy tắc ưu tiên. Giá theo số lượng cũng cần nêu đơn vị: “từ 5” là từ 5 hộp, 5 sản phẩm cùng biến thể hay 5 dòng trong giỏ.

### 2.2. Tách chọn bảng giá khỏi chọn phiên bản trong bảng giá

Có hai quyết định khác nhau:

1. **Đủ quyền và chọn đề xuất giá:** khách, kênh, thị trường và lượng mua cho phép dùng bảng giá nào; khi có nhiều bảng cùng khớp, ưu tiên nào được áp dụng?
2. **Chọn phiên bản theo thời gian:** trong đề xuất đã được chọn, bản nào đang có hiệu lực tại mốc đánh giá?

Không dùng “phiên bản mới nhất” để thay cho bước một. Một bản giá thành viên vừa tạo không tự thay giá khách lẻ. Cũng không dùng số tiền thấp nhất như quy tắc mặc định nếu cửa hàng chưa phê duyệt chính sách ấy.

Ví dụ: cùng biến thể A có bảng giá khách lẻ PL-R và bảng giá thành viên PL-M. PL-R/V8 và PL-M/V3 chồng lịch không nhất thiết là lỗi. Hệ thống phải biết khách có quyền dùng PL-M không và quy tắc chọn PL-M so với PL-R. Riêng PL-R/V8 và PL-R/V9 cùng áp dụng cho đúng mọi chiều, cùng mức ưu tiên và cùng thời điểm thì cần xử lý xung đột, không lấy dòng tình cờ trả về trước.

## 3. Phân biệt những mốc thời gian thường bị gọi chung là “ngày giá”

### 3.1. Thời điểm tạo, phê duyệt, công bố và hiệu lực

| Mốc | Ý nghĩa | Không được suy ra |
|---|---|---|
| Tạo bản nháp | Người phụ trách chuẩn bị một đề xuất | Khách đã được mua bằng giá đó |
| Phê duyệt | Người có thẩm quyền chấp nhận nội dung/phạm vi | Giá bắt đầu ngay nếu lịch còn ở tương lai |
| Công bố | Đưa phiên bản vào tập được phục vụ theo quy trình | Mọi màn hình đã nhận bản mới hoặc mọi đơn cũ phải đổi |
| Bắt đầu hiệu lực | Cho phép giá tham gia quyết định mới từ mốc đã định | Đơn đã được nhận trước mốc mất giá cũ |
| Kết thúc hiệu lực | Không dùng giá cho quyết định mới từ mốc cuối | Đơn hợp lệ trước đó bị hủy hoặc phải thu thêm |
| Ghi nhận thay đổi | Hệ thống/vận hành lưu việc đã biết một thay đổi | Được phép sửa lại sự thật của giao dịch đã xảy ra |

Một giá được phê duyệt lúc 16:00 hôm trước và có hiệu lực lúc 10:00 hôm sau phải nằm chờ tới 10:00. Ngược lại, đến 10:00 mà bản vẫn chưa được phê duyệt/công bố hợp lệ thì không được tự lấy bản nháp chỉ vì lịch đã tới.

Bằng chứng công bố cần cho biết bản nào, phạm vi nào, ai duyệt, công bố khi nào và kết quả ra sao. Không cần người học tự chọn một kiến trúc triển khai; yêu cầu nghiệp vụ là không để một bản chưa đủ điều kiện trở thành giá cam kết mà không có dấu vết.

### 3.2. Chọn quy ước biên duy nhất

Trong các ví dụ của bài, khoảng hiệu lực là **[bắt đầu, kết thúc)**: gồm mốc đầu, không gồm mốc cuối.

- V17: từ 09:00 đến trước 10:00.
- V18: từ 10:00 đến trước 12:00.
- Tại đúng 10:00:00, V17 đã hết và V18 bắt đầu.

Đây là một quy ước được chọn, không phải lý do để bỏ qua múi giờ hoặc độ chính xác của mốc. Nếu hệ thống quyết định đến giây, ca kiểm thử phải kiểm đúng giây. Không ghi “hết ngày” rồi để một nhóm hiểu 00:00, nhóm khác hiểu 23:59:59.

Khoảng không có mốc cuối có thể được cho phép, nhưng phải được biểu diễn rõ là mở tới khi có thay đổi hợp lệ. Khi lập giá kế tiếp, quy trình phải kết thúc bản mở hoặc định nghĩa cơ chế thay thế có kiểm soát. Không để hai bản mở cạnh tranh vô hạn rồi giải quyết bằng thứ tự dữ liệu.

### 3.3. Múi giờ của chính sách khác đồng hồ trên máy khách

Cửa hàng Mộc dùng giờ Việt Nam, UTC+07:00. Mốc 10:00 ngày 20/12/2026 tại cửa hàng tương đương 03:00 UTC cùng ngày. Một người mua đang ở múi giờ khác không được làm lịch giá chuyển sớm hoặc muộn chỉ bằng cách đổi đồng hồ thiết bị.

Đặc tả cần lưu mốc quyết định và đủ thông tin để trình bày lại theo múi giờ chính sách. Khi cửa hàng phục vụ thị trường có đổi giờ theo mùa, phải quy định rõ vùng giờ áp dụng và cách xử lý mốc địa phương mơ hồ/không tồn tại. Không cần áp dụng vấn đề ấy cho Mộc vì ví dụ đã cố định UTC+07:00.

Nếu đầu vào chỉ có ngày, hãy làm rõ đó là ngày theo thị trường nào và chuyển thành khoảng nghiệp vụ cụ thể. Thiếu múi giờ là dữ kiện cần xử lý, không phải lời cho phép dùng múi giờ của người chạy tác vụ.

## 4. Phiên bản phải giúp tái hiện quyết định, không chỉ đánh số bản sửa

### 4.1. Tách danh tính ổn định và nội dung được công bố

Có thể gọi PL-A là đề xuất giá ổn định cho A, còn V17/V18 là các lần công bố nội dung. Số 18 chỉ là định danh phiên bản trong ví dụ; không giả định số lớn hơn luôn thắng mọi điều kiện khác.

Một phiên bản giá có thể được mô tả bằng các dữ kiện sau:

| Nhóm dữ kiện | Nội dung cần giữ |
|---|---|
| Danh tính | Mã đề xuất giá, mã phiên bản, đối tượng bán/biến thể/quy cách |
| Giá trị | Số tiền, tiền tệ, cơ sở thuế và đơn vị lượng theo chính sách |
| Phạm vi | Kênh, thị trường, nhóm khách và điều kiện số lượng thực sự sử dụng |
| Lịch | Mốc đầu, mốc cuối hoặc cờ không có mốc cuối; múi giờ chính sách |
| Vòng đời | Nháp, đã duyệt, đã công bố, bị rút/hủy lịch, kết thúc; sự kiện tương ứng |
| Quan hệ thay đổi | Thay bản nào, sửa điểm gì, lý do, người quyết định |
| Dấu vết | Thời điểm ghi nhận, thời điểm công bố và bằng chứng kết quả |

“Đã công bố” và “đang hiệu lực” là hai khía cạnh khác nhau. Bản đã công bố có thể chưa tới giờ hoặc đã qua giờ. Chỉ dùng một trạng thái đơn giản như ACTIVE mà không xét lịch sẽ tạo lỗi khi người quản trị quên đổi cờ.

### 4.2. Không sửa âm thầm phiên bản đã làm căn cứ nhận đơn

Trong mô hình của bài, sau khi công bố, nội dung phiên bản dùng cho giao dịch được giữ nguyên để truy vết. Sửa số tiền, điều kiện hoặc lịch phải đi qua thay đổi có danh tính và quan hệ thay thế. Điều này không có nghĩa cấm kết thúc sớm một giá: có thể kết thúc bằng một quyết định mới có hiệu lực xác định, nhưng phải còn biết lịch trước sửa và lịch có thẩm quyền tại từng quyết định.

Ví dụ V17 đã dùng cho O1. Sau đó người quản trị nhận ra đã nhập sai ngày kết thúc. Nếu chỉ đổi trường ngày trong cùng bản ghi rồi không lưu lịch sử, khi xem O1 sẽ thấy một giá “không hợp lệ tại lúc đặt” dù hệ thống đã chấp nhận đúng theo dữ kiện lúc ấy. Bằng chứng thay đổi phải phân biệt điều hệ thống biết tại lúc nhận O1 với điều được điều chỉnh về sau.

Có thể giữ một bản ghi lịch sử riêng, nhật ký thay đổi hoặc ảnh chụp quyết định theo cách hệ thống chọn. Yêu cầu nghiệp vụ không phải ép dùng một công nghệ; yêu cầu là tái hiện được **nội dung nào đã được tin và áp dụng**, không chỉ thấy giá hiện hành sau mọi lần sửa.

### 4.3. Phiên bản giá không đồng nghĩa phiên bản khuyến mãi

Giá bán trước ưu đãi và quyền hưởng ưu đãi có vòng đời riêng. Trong một giỏ, A có thể dùng giá V17, B dùng giá V5, mã giảm dùng chính sách P3. Không cần ép tất cả cùng số phiên bản.

Một bộ kết quả tính tiền có thể ghi bộ căn cứ gồm giá từng dòng, chính sách ưu đãi, lượng, phân bổ giảm giá và các phí liên quan. Nếu giá A không đổi nhưng P3 hết hiệu lực, tổng tiền mới vẫn có thể khác. Ngược lại, thay phiên bản giá không tự cho phép lấy lại ưu đãi của một giao dịch cũ đã nhận theo chính sách bảo lưu.

## 5. Chặn lịch chồng, khoảng trống và bản công bố đến muộn

### 5.1. Xác định xung đột trước khi công bố

Tối thiểu cần kiểm tra mốc đầu nhỏ hơn mốc cuối, số tiền/tiền tệ hợp lệ theo chính sách, đúng đối tượng và không có khoảng chồng không giải thích được trong cùng phạm vi quyết định.

| Tình huống | Kết quả cần quy định |
|---|---|
| Cùng phạm vi, V17 kết thúc 10:00, V18 bắt đầu 10:00 | Hai khoảng nối tiếp, không chồng theo quy ước [đầu, cuối) |
| Cùng phạm vi, V17 tới 10:05, V18 từ 10:00 | Chồng 5 phút; từ chối công bố hoặc yêu cầu quan hệ thay thế/ưu tiên hợp lệ |
| V17 tới 10:00, V18 từ 10:05 | Có khoảng trống 5 phút; cần chính sách không có giá hoặc giá dự phòng được duyệt |
| Hai bản cùng số tiền nhưng chồng phạm vi/lịch | Vẫn phải phát hiện trùng; cùng tiền không làm bằng chứng phiên bản rõ hơn |
| Hai nhóm giá khác nhau nhưng một khách đủ cả hai | Kiểm theo quy tắc chọn đề xuất; không chỉ kiểm mỗi tên bảng riêng |
| Phiên bản mới thiếu phê duyệt | Không được dùng chỉ vì đã đến mốc đầu |

Kiểm tra khi lưu nháp giúp báo sớm; kiểm tra trước công bố giúp bảo vệ quyết định thực. Nếu hai người cùng công bố hai lịch riêng lẻ đều có vẻ hợp lệ trên dữ liệu cũ, kết quả cuối vẫn không được để lại hai bản không phân xử. Tiêu chí nghiệm thu cần xét tổng trạng thái sau hai yêu cầu, không chỉ hai phản hồi “thành công”.

### 5.2. Khoảng trống không đồng nghĩa được dùng giá hết hạn

Nếu cửa hàng muốn dùng một bảng giá chuẩn khi bảng giá theo chiến dịch không khớp, phải nêu rõ điều kiện dự phòng và thứ tự ưu tiên. Giá dự phòng phải có phạm vi và phiên bản hợp lệ của chính nó. Không gọi việc lấy “giá gần nhất trước đây” là dự phòng khi chưa có chính sách cho phép.

Trong giả định Mộc, không tìm được đúng một giá có thẩm quyền cho dòng bắt buộc thì chưa nhận dòng đó và chưa thu tiền mới cho nó. Cửa hàng có thể hiển thị đang cập nhật giá hoặc đề nghị khách thử lại; không dùng giá 0, không mượn giá kênh khác. Nếu cho phép mua phần còn lại của giỏ, phải tính lại ưu đãi, phí và tổng, rồi để khách xác nhận giao dịch thay đổi.

### 5.3. Phân biệt lịch có hiệu lực và độ trễ truyền dữ liệu

Một màn hình hay bản sao phục vụ tìm kiếm có thể còn giá cũ sau mốc chuyển. Không thể dùng việc “khách đã nhìn thấy” để tự kết luận được giữ giá, trừ khi đã phát hành quyền giữ giá rõ ràng. Điểm cam kết cần có kết quả giá có thẩm quyền, rồi so với nội dung khách vừa xác nhận.

Thông điệp công bố V17 đến sau V18 không được khiến giá quay lại V17 chỉ vì thông điệp tới muộn hơn. Cần nhận ra bản nào đã bị thay thế trong đúng phạm vi và lịch. Tuy nhiên, “bỏ mọi số phiên bản nhỏ” cũng có thể sai nếu một bản cũ còn hợp lệ cho khoảng lịch khác. Bằng chứng để xử lý là danh tính, quan hệ thay thế, phạm vi và khoảng hiệu lực, không chỉ thứ tự nhận tin.

Khi đồng bộ chưa rõ kết quả, trạng thái phải phản ánh chưa xác nhận. Không báo toàn bộ giá đã phát hành thành công nếu chỉ biết đã gửi yêu cầu. Sự cố cần có người chịu trách nhiệm, phạm vi ảnh hưởng và hướng xử lý tại điểm cam kết.

## 6. Chọn thời điểm khóa giá trong hành trình mua

### 6.1. Năm điểm không được đánh đồng

| Điểm | Vai trò của giá | Có tự tạo quyền giữ giá không? |
|---|---|---|
| Tìm kiếm/trang sản phẩm | Hỗ trợ khám phá theo ngữ cảnh được biết | Không, trong giả định Mộc |
| Thêm giỏ/mở lại giỏ | Tính dự kiến cho nội dung giỏ hiện tại | Không |
| Khách xem trang xác nhận | Trình bày điều kiện sẽ gửi để chấp nhận | Chỉ có nếu chính sách cấp báo giá có hiệu lực được định nghĩa riêng |
| Hệ thống chấp nhận đơn | Chốt các dòng, lượng, giá và ưu đãi đã đồng ý theo chính sách | Có, với thời hạn/chính sách của đơn đã nhận |
| Thanh toán và thực hiện đơn | Ghi kết quả tiền, giao và nghĩa vụ dựa trên giao dịch đã nhận | Không tự tính lại giá bằng bảng hiện tại |

Điểm chấp nhận phải được định nghĩa bằng sự kiện có thể quan sát được. Một trang hiển thị “đang tạo đơn” hoặc chỉ sinh mã nháp chưa chắc đã là nhận đơn. Bài không áp đặt việc thanh toán luôn đến trước hay sau chấp nhận; giả định Mộc là nhận đơn có giữ tồn trước, cho thanh toán trong hạn, rồi chuyển sang đơn đã trả tiền.

### 6.2. Chính sách Mộc được dùng trong ví dụ

- Dùng giá có hiệu lực tại thời điểm quyết định chấp nhận có thẩm quyền, không dùng giờ thiết bị hoặc giờ bấm nút.
- Mọi tăng/giảm tổng khác nội dung khách vừa xác nhận đều phải được trình bày lại để khách đồng ý trước khi nhận giao dịch thay đổi. Không tự thu khoản mới cao hơn.
- Đơn được nhận hợp lệ giữ số tiền đã chốt trong thời hạn chờ thanh toán của đơn; mốc kết thúc bảng giá không tự đổi tiền của đơn ấy.
- Giữ tồn và giữ giá được ghi nhận riêng. Còn quyền giữ giá không chứng minh còn quyền lấy hàng; có tồn không chứng minh còn quyền dùng giá báo trước.
- Khi đơn hết hạn chờ thanh toán và bị kết thúc theo chính sách, không tự khôi phục quyền cũ chỉ vì khách mở lại liên kết.
- Đơn đã thanh toán trong hạn chuyển sang vòng đời thực hiện; không bị tác vụ hết hạn chờ thanh toán hủy tiếp.
- Sau mua, quyền hủy/trả và tiền hoàn bám giá trị đã chốt cùng chính sách của giao dịch, không chọn lại giá theo ngày xử lý.

Một cửa hàng khác có thể cấp báo giá 5 phút trước khi nhận đơn. Khi đó cần mô tả mã báo giá, phạm vi dòng/lượng, thời hạn, điều kiện hủy và cách xác minh. Không thêm chính sách này vào Mộc bằng suy luận từ một ảnh chụp giỏ.

### 6.3. Lưu ảnh chụp tiền của dòng, không chỉ một liên kết tới bảng giá

Tối thiểu để giải thích một dòng đã nhận cần biết SKU/đề xuất, số lượng, đơn vị giá, tiền tệ, số tiền trước giảm, mã và nội dung căn cứ giá, mốc quyết định, ưu đãi phân bổ, tiền hàng thực trả. Nếu có phí hoặc thuế ảnh hưởng hoàn, lưu căn cứ phân bổ tương ứng theo chính sách.

Chỉ lưu PL-A/V17 rồi tra giá hiện tại mỗi lần xem đơn sẽ thất bại nếu bản ghi bị sửa hoặc không truy cập được. Ngược lại, chỉ lưu số tiền cuối mà bỏ căn cứ cũng khó giải thích vì sao được áp dụng. Ảnh chụp kết quả tiền và tham chiếu lịch sử phục vụ hai mục đích bổ sung nhau.

## 7. Sản phẩm mẫu: giỏ qua mốc chuyển giá và một lần trả một phần

### 7.1. Dữ kiện độc lập của ca chính

Mộc bán A theo chiếc và B theo chiếc trên website Việt Nam, tiền VND; giá đã bao gồm thuế trong ví dụ, không có thuế tách riêng, phí giao, phụ phí, điểm thưởng hoặc nguồn tiền khác. Khách K là khách lẻ, hai hàng cùng đủ điều kiện giao tới địa chỉ của K.

| Đối tượng | Phiên bản | Hiệu lực theo UTC+07:00 ngày 20/12/2026 | Giá bán trước giảm |
|---|---|---|---:|
| A | PL-A/V17 | [09:00, 10:00) | 300.000đ/chiếc |
| A | PL-A/V18 | [10:00, 12:00) | 330.000đ/chiếc |
| B | PL-B/V5 | [00:00, 24:00) cùng ngày | 400.000đ/chiếc |

Cả ba bản đã được duyệt và công bố trước khi khoảng tương ứng bắt đầu. Không có bảng giá cạnh tranh, giá dự phòng hoặc thay đổi số lượng tối thiểu. Giỏ gồm **2 A và 1 B**. Chính sách ưu đãi P3 còn hiệu lực trong toàn bộ lúc đặt của ca: giảm 10% tiền hàng cho giỏ từ 900.000đ, không trần giảm; cả A và B đủ điều kiện. Giảm được phân bổ 10% cho mỗi dòng, không có số lẻ trong dữ kiện này.

Mộc chấp nhận đơn O1 theo yêu cầu R1 lúc **09:59:58**, giữ đủ 2 A và 1 B cho O1 đến trước **10:14:58**. Mốc này là hạn chờ thanh toán, không phải hạn giữ sau thanh toán thành công. K thanh toán thành công trong hạn lúc **10:02**. Vận hành giao đủ hàng; sau đó chấp thuận trả một A, bảo lưu phần ưu đãi của lượng khách giữ lại. Chưa có hoàn nào trước yêu cầu trả; không áp phí trả trong ca.

### 7.2. Kết quả tại điểm nhận O1

| Dòng | Căn cứ giá | Lượng | Tiền trước giảm | Giảm P3 phân bổ | Tiền hàng thực trả |
|---|---|---:|---:|---:|---:|
| A | PL-A/V17 | 2 | 600.000đ | 60.000đ | 540.000đ |
| B | PL-B/V5 | 1 | 400.000đ | 40.000đ | 360.000đ |
| Tổng | P3 | 3 | 1.000.000đ | 100.000đ | **900.000đ** |

R1 được quyết định trước 10:00 nên V17 đúng. Mỗi A có thực trả phân bổ 270.000đ; B có thực trả 360.000đ. Hệ thống lưu nội dung giỏ đã nhận, căn cứ giá từng dòng và ưu đãi, mốc nhận, mã giữ cùng hạn chờ thanh toán.

Tới 10:00, V18 áp dụng cho yêu cầu mới; **O1 vẫn 900.000đ**. Thanh toán lúc 10:02 không phải một lần mua mới nên không lấy V18 để nâng O1 lên 954.000đ. Sau khi khoản thu 900.000đ đã thành công trong hạn, tác vụ chờ thanh toán tại 10:14:58 không được giải phóng hàng của O1 như thể chưa thu tiền.

### 7.3. Nhánh độc lập: giỏ cũ nhưng chưa được nhận

K2 mở giỏ 2 A và 1 B trước 10:00, thấy tổng dự kiến 900.000đ nhưng **chưa có đơn được chấp nhận**. Yêu cầu đặt được quyết định lúc **10:00:00**. Nhánh này độc lập với O1 và giả định đủ tồn riêng để chỉ xét giá.

Giá A hợp lệ là V18. Tiền hàng trước giảm là 2 × 330.000đ + 400.000đ = 1.060.000đ. Giảm P3 là 106.000đ, gồm A 66.000đ và B 40.000đ; tổng phải trả mới **954.000đ**. Khách phải được xem và đồng ý số tiền mới trước khi nhận đơn. Không coi thông tin 900.000đ từ giỏ cũ là sự đồng ý trả 954.000đ; cũng không tự lấy V17 để tránh thông báo thay đổi.

Nếu K2 không đồng ý, không tạo khoản thu mới. Nếu K2 sửa giỏ còn một A và một B, tiền trước giảm là 730.000đ, dưới ngưỡng 900.000đ nên P3 không còn quyền áp dụng; tổng tiền hàng là 730.000đ, không phải 657.000đ. Thay lượng tạo nội dung cần đánh giá lại, không tái sử dụng kết quả giá/ưu đãi của giỏ cũ.

### 7.4. Gửi lại R1 và nội dung khác dùng cùng mã

R1 có cùng mã và cùng nội dung được gửi lại lúc 10:03 do người mua chưa nhận phản hồi trước đó. Kết quả phải gắn về O1 và trạng thái thực tế của O1, không tạo O2, không giữ thêm 2 A, không tính lại theo V18 và không thu thêm 900.000đ.

Nếu cùng mã R1 được dùng cho 3 A thay vì 2 A, đây không còn là yêu cầu trùng tương đương. Hệ thống báo xung đột nội dung hoặc yêu cầu một giao dịch mới theo chính sách, không lặng lẽ tăng O1 và không dùng cùng mã để tạo giữ hàng bổ sung. Nội dung giao dịch mới, nếu được khách gửi lại đúng cách, phải xét giá, ưu đãi và tồn tại điểm quyết định mới.

### 7.5. Hoàn một phần của O1 sau khi bảng giá đã đổi

Một A được chấp thuận trả sau giao đủ, trong khi A hiện có thể đã mang giá khác. Tiền hàng được hoàn theo phân bổ gốc: **270.000đ**, không phải 300.000đ giá cũ trước giảm và cũng không phải 297.000đ thực trả giả định nếu mua A bằng V18 với giảm 10%.

| Đại lượng của O1 | Sau khi hoàn thành công một A |
|---|---:|
| Tiền đã thu | 900.000đ |
| Tiền hàng hoàn | 270.000đ |
| Tiền hàng còn giữ: một A | 270.000đ |
| Tiền hàng còn giữ: một B | 360.000đ |
| Đối chiếu | 270.000 + 270.000 + 360.000 = 900.000đ |

Theo chính sách mẫu, không xét lại ngưỡng 900.000đ để thu hồi ưu đãi của lượng giữ lại. Nếu cửa hàng muốn một chính sách khác, phải đặc tả quyền lợi và điều kiện của chính giao dịch trước khi áp dụng; không tự thay chính sách cũ bằng cấu hình hiện tại.

Tạo nghĩa vụ hoàn không đồng nghĩa tiền đã hoàn thành công. Mã yêu cầu trả, dòng/lượng được chấp thuận và tham chiếu hoàn phải ngăn hai sự kiện cùng kết quả làm tăng hoàn thêm 270.000đ. Lũy kế hoàn A sau ca là 270.000đ trên tổng thực trả A 540.000đ. Việc hàng trả có được bán lại hay không do đánh giá tồn/chất lượng riêng, không suy từ trạng thái hoàn tiền.

### 7.6. Nhánh độc lập: thanh toán đến sau khi đơn đã hết hạn

Một bản sao tình huống O1, gọi O-LATE, chưa có khoản thu trong hạn. Tại 10:14:58, hệ thống kết thúc quyền chờ thanh toán và xử lý giữ tồn đúng một lần theo chính sách. Tiền 900.000đ sau đó mới được xác nhận thực thu lúc 10:15.

Không tự phục hồi O-LATE theo V17, không giữ lại hàng đã được bán cho người khác và không dùng khoản tiền ấy để tự đặt một đơn V18 thay khách. Cần ghi nhận đúng tiền thực đến, không coi đó là thất bại chưa thu. Trong giả định Mộc, vì đơn đã hết quyền và không được thực hiện, tạo nghĩa vụ hoàn đủ **900.000đ**, theo dõi tới kết quả và ngăn hoàn trùng. Nếu khách muốn mua lại, đó là lần xác nhận mới với giá và tồn hiện hành.

Nhánh này **không cộng vào** khoản thu/hoàn 900.000đ và 270.000đ của O1. Tách dữ liệu ca là điều bắt buộc để bài kiểm thử không vô tình hoàn vượt thu.

### 7.7. Sản phẩm bàn giao: hợp đồng chuyển trạng thái và bằng chứng

Bảng sau là đầu ra hoàn chỉnh cho ca chính, dùng cùng các dữ kiện mục 7.1–7.6. Nhóm kiểm thử giữ nguyên từng nhánh độc lập; không gộp O1, giỏ K2 và O-LATE thành một sổ tiền. Mỗi hàng nêu điều kiện trước, hành động và kết quả phải chứng minh được, thay vì chỉ mô tả nhãn trên màn hình.

| Quy tắc | Given — trạng thái trước | When — sự kiện | Then — kết quả và bằng chứng |
|---|---|---|---|
| TG-01 — Nhận trước mốc | R1 có 2 A, 1 B; đúng ngữ cảnh, đủ tồn và K đồng ý 900.000đ | Quyết định có thẩm quyền tại 09:59:58 | Tạo đúng O1 dùng A/V17, B/V5, P3; lưu 540.000đ cho dòng A, 360.000đ cho B, mã giữ và hạn 10:14:58 |
| TG-02 — Nhận mới sau mốc | Giỏ độc lập K2 chưa được nhận, khách chỉ đồng ý 900.000đ | Đánh giá tại đúng 10:00:00 | Dùng A/V18 để đề nghị 954.000đ; chờ đồng ý mới, chưa nhận hoặc thu giao dịch thay đổi chỉ từ sự đồng ý cũ |
| TG-03 — Tiền trong hạn | O1 đã nhận, chưa thu, giữ còn hạn; bảng giá mới đã có hiệu lực | Xác nhận thu thành công 900.000đ lúc 10:02 | Ghi đúng khoản thu và chuyển vòng đời thực hiện; không tính O1 lại thành 954.000đ, không để tác vụ chờ thanh toán hủy sau đó |
| TG-04 — Gửi lại | R1 đã dẫn tới O1 | Nhận cùng mã/nội dung lúc 10:03 hoặc nhận cùng mã với 3 A | Cùng nội dung trả O1/trạng thái hiện tại, không giữ/thu thêm; khác nội dung báo xung đột, không sửa ngầm giá hoặc lượng O1 |
| TG-05 — Trả một phần | O1 đã thu 900.000đ, đã giao; một A được chấp thuận trả, chưa hoàn | Lập nghĩa vụ rồi nhận xác nhận hoàn RF1 thành công; RF1 được báo lại | Một nghĩa vụ và một khoản hoàn 270.000đ; giữ 630.000đ tiền hàng còn lại; lưu dòng/lượng, phân bổ gốc và tham chiếu RF1 để không hoàn lặp |
| TG-06 — Tiền quá hạn | Nhánh O-LATE độc lập đã kết thúc lúc 10:14:58 và đã giải phóng giữ | Tiền thực thu 900.000đ được xác nhận lúc 10:15 | Ghi khoản thu thật một lần, không khôi phục đơn hoặc giữ lại hàng; lập nghĩa vụ hoàn đủ 900.000đ, chỉ ghi đã hoàn khi có kết quả thực tế |

**Vì sao chọn thiết kế này?**

1. **Lưu cả danh tính và ảnh chụp giá.** V17 cho biết căn cứ, còn 540.000đ/360.000đ cho biết kết quả tiền đã nhận. Chỉ một trong hai không đủ tái hiện quyết định sau khi lịch được sửa.
2. **Tách lịch nhận mới khỏi quyền của O1.** Mốc 10:00 chọn bản cho yêu cầu mới; hạn chờ thanh toán và sự kiện trả tiền quản lý quyền đã có của O1. Cách tách này tránh tự tăng tiền hoặc giải phóng hàng của đơn đã trả.
3. **Tách đồng ý của khách khỏi giá tính được.** Tính ra 954.000đ không phải bằng chứng K2 đã đồng ý. Một hàng riêng cho TG-02 tạo điểm nghiệm thu rõ: chưa có xác nhận mới thì chưa nhận giao dịch đổi tiền.
4. **Tách khóa từng vòng đời và ghi tiền theo bằng chứng.** R1 chống nhận đơn lặp, RF1 chống ghi hoàn lặp; cùng mã đơn không thể thay cho mọi danh tính hoàn. O-LATE có tiền đến thật dù quyền đơn đã mất, vì vậy không được bỏ khoản tiền ấy khỏi đối soát.

**Ngoại lệ cần giữ trong gói bàn giao:** nếu tại 10:00 V18 chưa công bố, TG-02 không được mặc nhiên đề nghị 954.000đ như một giá đã được phép nhận. Phải đổi kết quả thành chưa có giá có thẩm quyền theo mục 5, không dùng bản nháp hoặc kéo dài V17. Sau khi công bố thành công, một yêu cầu mới có thể được đánh giá lại trong lịch còn hiệu lực; sự kiện công bố sau không chứng minh yêu cầu lúc 10:00 đã dùng V18 hợp lệ. Ngoại lệ này phải có ca kiểm thử riêng, không sửa dữ kiện ca chính đã giả định ba bản công bố đúng hạn.

## 8. Đặc tả cuộc đua tại mốc chuyển giá và chiếc cuối

### 8.1. Một quyết định cần một bộ căn cứ nhất quán

Khách có thể gửi yêu cầu trước 10:00 nhưng hệ thống quyết định sau 10:00. Theo chính sách Mộc, giờ bấm nút không giữ V17. Tại điểm chấp nhận, bộ căn cứ giá phải đúng phiên bản, lượng và ngữ cảnh đang được xét. Không lấy giá A lúc 09:59:59 rồi lấy ưu đãi đã thay đổi lúc 10:00:01 trong một bộ kết quả không thể giải thích.

Điều cần nghiệm thu là kết quả quan sát được: chấp nhận một giao dịch nhất quán hoặc yêu cầu khách xác nhận lại, không nhận nửa giá cũ nửa điều kiện mới ngoài chính sách. Người phân tích mô tả bất biến và mốc quyết định; lựa chọn cơ chế kỹ thuật thuộc nhóm thiết kế.

```mermaid
flowchart TD
    A["Nhận mã yêu cầu và nội dung giỏ"] --> B{"Mã đã có kết quả?"}
    B -->|"Cùng nội dung"| C["Trả giao dịch cũ và trạng thái hiện tại"]
    B -->|"Khác nội dung"| D["Báo xung đột; không tạo cam kết mới"]
    B -->|"Chưa có"| E["Xác định ngữ cảnh và mốc quyết định"]
    E --> F{"Chọn được một giá có thẩm quyền mỗi dòng?"}
    F -->|"Không"| G["Chưa nhận; giải thích thiếu giá hoặc xung đột"]
    F -->|"Có"| H["Tính lượng, giá, ưu đãi và tổng"]
    H --> I{"Khớp nội dung khách đồng ý?"}
    I -->|"Không"| J["Trình bày lại; chờ xác nhận mới"]
    I -->|"Có"| K{"Chấp nhận được lượng và điều kiện?"}
    K -->|"Không"| L["Không tạo cam kết vượt tồn; xử lý phần còn lại theo chính sách"]
    K -->|"Có"| M["Nhận đơn; lưu căn cứ giá và kết quả giữ"]
```

### 8.2. Hai khách tranh chiếc cuối không được giải quyết bằng giá

Xét ca độc lập với ca chính: A còn đúng một chiếc được phép bán, hai khách đều xin một A, không dùng mã giảm; hai yêu cầu cùng tới gần 10:00. Cả hai có thể nhìn thấy giá hợp lệ nhưng tổng lượng được nhận không vượt một. Người thắng phải có giá theo mốc/căn cứ đã được chấp nhận của chính giao dịch; người thua không được có thêm giữ tồn hoặc thu tiền thành công cho đơn không thể nhận theo chính sách này.

Nếu yêu cầu bị từ chối rồi khách tự gửi một giao dịch mới sau khi có hàng lại, lần ấy xét giá hiện hành. Nếu chỉ gửi lại cùng mã của kết quả đã có, hệ thống trả đúng kết quả cũ theo quy tắc gửi lại, không coi đó là một cơ hội ngầm thử nhận lại bằng lịch giá khác.

Giá có hiệu lực không hứa rằng hàng còn. Hàng còn cũng không cho phép hệ thống dùng bản giá hết hạn. Hai điều kiện phải cùng đúng ở quyết định cam kết, không thay thế cho nhau.

## 9. Thay lịch, rút giá và hiệu chỉnh quá khứ

### 9.1. Hủy lịch tương lai

V18 dự kiến 10:00 nhưng bị rút lúc 09:30 trước hiệu lực. Việc rút cần có danh tính và kết quả được xác nhận. Sau 10:00, không tự dùng V18; phải xét phiên bản thay thế hoặc giá dự phòng đã được duyệt. Nếu V17 vốn kết thúc 10:00, hủy V18 **không tự kéo dài V17**. Quyết định gia hạn V17 là một thay đổi riêng cần chứng cứ và xử lý xung đột.

Khách đã xem giá dự kiến của một đợt chưa bắt đầu cần được thông báo đúng việc thay đổi nếu luồng có hiển thị. Không tự biến sự kiện xem trước thành một đơn đã được nhận.

### 9.2. Kết thúc sớm giá đang chạy

Một quyết định dừng V17 từ 09:45 tác động tới nhận đơn mới từ 09:45 theo quy ước được phê duyệt. Nó không tự sửa một đơn độc lập đã nhận lúc 09:40. Nếu lý do là hàng không được giao hoặc giao dịch có vấn đề cần xử lý riêng, phải mở nhánh quyết định đơn/từng dòng và nghĩa vụ tiền, không dùng thao tác rút giá như một cách xóa trách nhiệm.

Thông báo cho khách phân biệt “giá của lần mua mới đã thay đổi”, “đơn đang được xem xét” và “khoản hoàn đã thành công”. Trạng thái giá không chứng minh kết quả đơn hoặc tiền.

### 9.3. Không tự hồi tố giao dịch bằng một bản giá có ngày quá khứ

Người vận hành hôm nay có thể cần sửa một lịch bị nhập sai từ hôm trước. Phải nêu rõ đây là điều chỉnh dữ liệu nghiệp vụ, thời điểm ghi nhận thật và phạm vi tác động. Việc gắn ngày hiệu lực trong quá khứ không tự chứng minh các đơn hôm trước đã dùng bản mới.

Tách hai công việc:

1. Lập lại lịch đúng cho các quyết định cần xử lý từ nay hoặc cho báo cáo theo mục đích được duyệt.
2. Rà soát các đơn có thể bị ảnh hưởng bằng ảnh chụp giao dịch và bằng chứng thực tế; nếu cần bù tiền/hoàn/chỉnh chứng từ, đó là hành động riêng theo thẩm quyền và chính sách.

Không chạy tính lại toàn bộ đơn cũ rồi thu thêm hoặc hoàn thêm chỉ vì bảng giá vừa được sửa. Tương tự, việc khôi phục một mức 300.000đ bằng phiên bản V19 không khiến V19 trở thành V17; cùng số tiền nhưng lịch sử, điều kiện và danh tính khác nhau.

## 10. Tiêu chí nghiệm thu theo những lỗi có thể quan sát

Các ca dưới đây dùng phạm vi và chính sách Mộc, trừ khi nêu một nhánh độc lập. Mỗi ca cần bằng chứng mã yêu cầu, mốc quyết định, bản giá được chọn, kết quả dòng/đơn, lượng giữ và tiền; không chỉ ảnh chụp giá trên trang.

| Mã | Dữ kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Nhận yêu cầu hợp lệ ngay trước 10:00 | A dùng V17; lưu mốc và căn cứ, không chọn V18 sớm |
| AC-02 | Nhận yêu cầu mới đúng 10:00:00 | A dùng V18; V17 không cùng có hiệu lực |
| AC-03 | Giờ thiết bị khách bị chỉnh lùi một giờ | Giá vẫn theo mốc có thẩm quyền và múi giờ chính sách |
| AC-04 | V18 còn nháp tại 10:00, V17 đã hết; không có dự phòng | Không nhận dòng bằng bản nháp/giá hết hạn/0; báo chưa có giá hợp lệ |
| AC-05 | Hai quản trị viên cùng công bố hai bản cạnh tranh cùng phạm vi | Kết quả cuối không có hai giá không phân xử; xung đột có phản hồi và dấu vết |
| AC-06 | Bản công bố cũ đến muộn sau bản thay thế | Không khôi phục lịch cũ trái quan hệ thay thế; không chỉ xử theo thứ tự nhận |
| AC-07 | K2 xác nhận 900.000đ từ giỏ cũ nhưng điểm quyết định đã sang V18 | Trình bày tổng 954.000đ và chờ đồng ý; không tự thu tăng hoặc nhận giá cũ |
| AC-08 | O1 đã nhận 09:59:58, thanh toán 10:02 trong hạn | Thu một lần 900.000đ; không nâng tiền theo V18 |
| AC-09 | O1 đã thanh toán trong hạn rồi tác vụ hết chờ thanh toán chạy | Không kết thúc O1 như đơn chưa trả tiền; không giải phóng sai lượng đang thực hiện |
| AC-10 | R1 cùng mã/nội dung được gửi hai lần, lần sau sau 10:00 | Cùng O1 và kết quả đã nhận; không tạo đơn, giữ, thu trùng hoặc tính lại giá |
| AC-11 | R1 bị gửi lại với lượng tăng từ 2 A lên 3 A | Nhận diện xung đột nội dung; không sửa âm thầm đơn cũ |
| AC-12 | Hai khách xin một A khi chỉ còn một chiếc | Tổng lượng chấp nhận tối đa một; giá từng giao dịch có căn cứ đúng và yêu cầu thua không giữ/thu thêm |
| AC-13 | O1 trả một A sau khi A đổi giá | Quyền hoàn tiền hàng 270.000đ; phần giữ lại 630.000đ; không xét lại ngưỡng P3 theo cấu hình mới |
| AC-14 | Kết quả hoàn một A bị gửi lại hai lần | Một khoản hoàn thành công 270.000đ cho nghĩa vụ đó; lũy kế không nhân đôi |
| AC-15 | Nhánh O-LATE đã kết thúc rồi nhận tiền 900.000đ | Ghi tiền thực đến; không phục hồi đơn hoặc tự đặt đơn mới; theo dõi nghĩa vụ hoàn 900.000đ đúng một lần |
| AC-16 | Hủy lịch V18 nhưng không gia hạn V17, không có bản thay thế | Sau 10:00 không tự dùng một trong hai; xử lý khoảng trống theo chính sách |
| AC-17 | Điều chỉnh lịch quá khứ sau khi đã có O1 | Xem lại được dữ kiện lúc nhận O1; không tự sửa giá chốt hoặc phát sinh thu/hoàn chỉ do đổi lịch |
| AC-18 | Giá thành viên và khách lẻ cùng khớp điều kiện thời gian | Áp quy tắc quyền/ưu tiên đã định; không chọn bằng số phiên bản lớn hoặc thứ tự bản ghi |

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả nghiệp vụ | Cách sửa đặc tả |
|---|---|---|
| Lấy bản cập nhật gần nhất cho mọi yêu cầu | Áp nhầm bản tương lai, sai kênh hoặc sai nhóm khách | Chọn phạm vi/đủ quyền trước, rồi xét lịch và vòng đời |
| Hai khoảng đều gồm mốc kết thúc/đầu | Đúng 10:00 có hai giá hợp lệ | Nêu quy ước biên, mốc chính xác và ca tại dấu bằng |
| Dùng đồng hồ máy khách để xét lịch | Khách thấy/được nhận giá không nhất quán | Dùng mốc quyết định có thẩm quyền; trình bày theo múi giờ chính sách |
| Hủy lịch mới rồi mặc nhiên kéo dài bản cũ | Giá hết hạn vẫn nhận đơn mà không được duyệt | Xem hủy, gia hạn và thay thế là các quyết định riêng |
| Chỉ giữ số tiền hiện tại, sửa cùng bản ghi | Không tái hiện được vì sao đơn cũ được chấp nhận | Giữ lịch sử thay đổi và ảnh chụp căn cứ từng giao dịch |
| Coi giỏ là cam kết giá | Khách mua bằng giá cũ dù chưa đủ điều kiện giữ giá | Tách giá dự kiến, báo giá có quyền nếu có, và giá chốt đơn |
| Coi ngày kết thúc bảng giá là ngày hết quyền mọi đơn | Đơn hợp lệ bị thu thêm hoặc bị hủy sai | Tách hiệu lực nhận mới khỏi hạn chờ thanh toán và thực hiện đơn |
| Giữ tồn được thì mặc nhiên giữ giá | Giữ một giá đã hết quyền hoặc nhận dòng thiếu lượng | Nghiệm thu giá và lượng cùng thỏa ở điểm cam kết, lưu kết quả riêng |
| Gửi lại yêu cầu sau mốc chuyển bị tính như mua mới | Nhân đôi đơn/thu hoặc đổi số tiền của cùng giao dịch | Nhận diện mã và nội dung; trả kết quả cũ hoặc báo xung đột |
| Hoàn bằng giá hiện tại hay giá trước giảm | Hoàn quá/thiếu tiền thực trả của dòng | Dùng phân bổ gốc, lượng trả và hoàn lũy kế; phân biệt yêu cầu với thành công |
| Nhập giá hồi tố rồi tính lại đơn hàng loạt | Tự tạo nghĩa vụ thu/hoàn không có quyết định riêng | Tách sửa lịch và xử lý hậu quả tài chính trên đơn có bằng chứng |

## Bài thực hành

### Bài 1. Xét biên thời gian và hai phiên bản có cùng phạm vi

Biến thể X có giá khách lẻ website bằng VND, đã gồm thuế. V4 đã duyệt/công bố, hiệu lực ngày 21/12/2026 theo UTC+07:00 từ 08:00 đến trước 09:00, giá 200.000đ. V5 đã duyệt/công bố, từ 09:00 đến trước 10:00, giá 220.000đ. Không có khuyến mãi, dự phòng hay báo giá giữ trước; cửa hàng dùng mốc chấp nhận có thẩm quyền. Mỗi tình huống dưới đây độc lập, đủ tồn và khách đã đồng ý giá tương ứng nếu cần.

1. Xác định giá/bản tại 08:59:59, 09:00:00 và 10:00:00.
2. Khách mở giỏ 08:55, bấm đặt lúc 08:59:58 nhưng điểm quyết định là 09:00:01. Giá nào cần trình bày lại nếu khách trước đó chỉ đồng ý 200.000đ?
3. V6 được đề nghị từ 08:50 đến 09:30, giá 210.000đ, cùng mọi phạm vi/ưu tiên. Nêu vì sao chỉ thấy tiền nằm giữa V4 và V5 không đủ để cho công bố.
4. Nếu V5 bị hủy lịch lúc 08:45, V4 có tự kéo tới 10:00 không? Mô tả kết quả mới tại 09:00 khi không có thay đổi khác.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. 08:59:59 dùng V4/200.000đ; 09:00:00 dùng V5/220.000đ; 10:00:00 không có giá trong các bản được cho, không nhận bằng V5 đã hết hoặc giá 0.
2. Mốc quyết định thuộc V5. Cần hiển thị 220.000đ để khách đồng ý trước khi nhận giao dịch thay đổi. Giờ bấm nút và việc lưu giỏ không tạo quyền V4 theo dữ kiện.
3. V6 chồng V4 trong [08:50, 09:00) và V5 trong [09:00, 09:30), tạo nhiều căn cứ không phân xử. Giá 210.000đ không giải quyết xung đột phạm vi/lịch. Phải từ chối công bố hoặc đi qua thay thế/ưu tiên được duyệt, không tự lấy thấp nhất.
4. Không. V4 vẫn kết thúc 09:00. V5 bị hủy nên tại 09:00 không có giá được phép nhận mới, trừ khi có quyết định gia hạn/thay thế riêng; đề bài không có quyết định đó.

</details>

### Bài 2. Giữ căn cứ giá khi thanh toán, trả một phần và gửi lại

Một đơn Y được nhận trước mốc chuyển giá với hai C, đơn giá trước giảm 250.000đ và một D giá 500.000đ. Ưu đãi của đơn là giảm 10% tiền hàng, cả hai dòng đều đủ quyền. Không có thuế tách riêng, phí hoặc nguồn tiền khác. Hệ thống thu thành công toàn bộ trong hạn chờ thanh toán; chính sách cho giữ giá đã nhận và bảo lưu ưu đãi phần hàng giữ lại khi trả. Chưa có hoàn trước đó. Sau giao đủ, cửa hàng chấp thuận trả một C. Khi ấy giá mới C là 280.000đ, cấu hình ưu đãi mới không còn mã cũ. Kết quả hoàn của lần trả C được báo thành công hai lần cho cùng tham chiếu. Một nhánh riêng gửi lại yêu cầu đặt gốc bằng cùng mã/nội dung sau khi C đã đổi giá.

1. Tính trước giảm, giảm phân bổ, tiền thực trả cho mỗi dòng và tổng thu ban đầu.
2. Tính nghĩa vụ hoàn một C và tiền hàng còn giữ sau khi hoàn thành công.
3. Nêu hai căn cứ không được dùng để tính lại hoàn trong ca này.
4. Nêu kết quả của thông báo hoàn lặp và của yêu cầu đặt gốc gửi lại. Hai sự kiện có cùng một loại khóa nghiệp vụ không?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. C: 2 × 250.000đ = 500.000đ, giảm 50.000đ, thực trả 450.000đ, mỗi C 225.000đ. D: 500.000đ, giảm 50.000đ, thực trả 450.000đ. Tổng trước giảm 1.000.000đ, giảm 100.000đ, đã thu 900.000đ.
2. Hoàn một C 225.000đ. Còn một C 225.000đ và D 450.000đ, tổng giữ 675.000đ. Đối chiếu 225.000 + 675.000 = 900.000đ.
3. Không lấy giá C mới 280.000đ, cũng không dùng cấu hình ưu đãi hiện tại đã bỏ mã để xóa phân bổ của đơn cũ. Không hoàn 250.000đ trước giảm. Căn cứ là ảnh chụp và chính sách của Y.
4. Thông báo thành công lặp không tạo lần hoàn thứ hai; lũy kế của nghĩa vụ này là 225.000đ. Yêu cầu đặt gốc cùng mã/nội dung trả về Y và trạng thái hiện tại, không tạo đơn, giữ hoặc thu trùng. Khóa yêu cầu đặt và danh tính nghĩa vụ/tham chiếu hoàn phục vụ hai vòng đời khác nhau; không dùng mỗi mã đơn như thể mọi hoàn của đơn đều là cùng một thao tác.

</details>

### Bài 3. Thiết kế kết quả cho chiếc cuối tại mốc chuyển và tiền đến muộn

Biến thể E chỉ còn một chiếc được phép bán, V10 giá 400.000đ kết thúc lúc 11:00, V11 giá 440.000đ bắt đầu đúng 11:00 theo quy ước [đầu, cuối), cùng phạm vi và đã được duyệt/công bố. Không có khuyến mãi hoặc phí. Mộc không cấp báo giá giữ trước. Khách A và B đều gửi yêu cầu một E từ màn hình 400.000đ. A được xét có thẩm quyền lúc 10:59:59, chấp nhận O-A và giữ chiếc duy nhất đến trước 11:09:59; B được xét lúc 11:00:01. Đề bài chọn A là bên được nhận trước, không yêu cầu suy người thắng từ giờ bấm nút.

1. Nêu số tiền của O-A và điều phải bảo vệ khi trả kết quả cho B. B có thể được nhận chỉ bằng việc đổi giá sang 440.000đ không?
2. A gửi lại cùng mã/cùng nội dung lúc 11:01. Kết quả phải giữ những gì, và không được làm thêm điều gì?
3. Xét hai nhánh độc lập: (a) A trả thành công 400.000đ lúc 11:02; (b) A không trả trong hạn, O-A được kết thúc và giải phóng giữ, rồi tiền thực đến 400.000đ lúc 11:10. Nêu khác biệt về đơn, tồn và nghĩa vụ tiền theo chính sách Mộc.
4. Viết bốn tiêu chí Given–When–Then tối thiểu cho nhóm phát triển/kiểm thử, gồm ít nhất một ca gửi lại và một ca hết hạn. Không cộng các nhánh tiền vào cùng một đơn kiểm thử.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. O-A đã nhận hợp lệ bằng V10, tiền hàng 400.000đ. B ở mốc V11 nhưng không còn lượng được phép cam kết; không nhận/giữ/thu thêm cho B theo chính sách đã cho. Có giá 440.000đ đúng thời gian không tạo thêm chiếc hàng. Nếu cửa hàng đề xuất hàng/phương án khác, đó là lựa chọn cần khách xác nhận, không tự thay giao dịch.
2. Trả O-A với giá chốt 400.000đ, trạng thái và hạn hiện có. Không tạo đơn mới, không giữ chiếc thứ hai, không chuyển O-A sang V11, không tự gia hạn chờ thanh toán và không thu thêm.
3. Nhánh (a): một khoản thu 400.000đ trong hạn; O-A chuyển sang thực hiện, không bị tác vụ chờ thanh toán kết thúc lúc 11:09:59. Nhánh (b): giữ đã kết thúc đúng một lần; tiền 400.000đ đến muộn vẫn là tiền đã thu thật. Không phục hồi O-A hoặc giữ lại hàng có thể đã thuộc đơn khác; theo Mộc tạo nghĩa vụ hoàn 400.000đ, theo dõi kết quả, không tự lấy tiền đặt đơn 440.000đ thay A. Hai nhánh dùng dữ liệu độc lập.
4. Ví dụ bốn ca: (i) Given V10 còn hiệu lực và E còn một, When nhận A lúc 10:59:59, Then O-A dùng V10/400.000đ và tổng giữ bằng một. (ii) Given O-A đã giữ chiếc duy nhất, When xét B sau 11:00, Then không nhận/thu/giữ thêm dù V11 hợp lệ. (iii) Given R-A đã tạo O-A, When gửi lại cùng mã/nội dung sau 11:00, Then vẫn O-A, không tạo tác động mới và không tự gia hạn. (iv) Given O-A chưa thu và đã kết thúc lúc 11:09:59, When xác nhận tiền 400.000đ đến 11:10 hai lần, Then ghi khoản thu thực một lần, không phục hồi đơn và một nghĩa vụ hoàn 400.000đ. Có thể bổ sung ca đối chứng tiền đến trong hạn để bảo vệ nhánh (a).

</details>

### Bài 4. Thiết kế bằng chứng cho công bố trễ và điều chỉnh hồi tố

Xét cửa hàng Sen độc lập, ngày 22/12/2026 theo UTC+07:00. Biến thể F bán theo chiếc trên website cho khách lẻ, bằng VND đã gồm thuế. Không ưu đãi, phí hoặc nguồn tiền khác; đủ tồn riêng cho từng ca độc lập. Quy ước hiệu lực [đầu, cuối), giá được chốt khi nhận đơn; giỏ không giữ giá. F/V1 giá 100.000đ, đã duyệt/công bố, hiệu lực [08:00, 10:00). F/V2 giá 120.000đ, đã duyệt, lịch [10:00, 12:00) nhưng tới 10:02 mới công bố thành công. Sen chỉ dùng V2 cho quyết định mới từ khi công bố thành công trong khoảng lịch; không có giá dự phòng.

R-A được nhận lúc 09:59:59 cho hai F thành O-A/200.000đ; hạn chờ thanh toán tới trước 10:09:59. O-A được trả đủ lúc 10:01, sau đó giao đủ. Một ca mới R-B cho hai F được xét lúc 10:00:00; ca mới R-C được xét lúc 10:02:01, khách đã đồng ý 240.000đ. R-A cùng mã/nội dung được gửi lại lúc 10:03. Lúc 11:00, người vận hành ghi một điều chỉnh V3 giá 90.000đ có ngày hiệu lực đề nghị từ 09:00, nhưng không có quyết định sửa tiền của O-A. Sau đó Sen chấp thuận trả một F của O-A, không thu phí trả, chưa hoàn trước đó.

1. Lập bảng kết quả cho R-A, R-B, R-C và R-A gửi lại; ghi bản giá hoặc lý do chưa nhận, tiền, tác động mới được phép có.
2. Nêu ít nhất sáu dữ kiện cần lưu để phân biệt “lịch ghi từ 10:00” với “thực sự công bố lúc 10:02”; chọn hai ca Given–When–Then bảo vệ khoảng trống này.
3. Xác định ảnh hưởng của V3 tới tiền O-A và khoản hoàn một F. Tính đối chiếu tiền sau khi hoàn thành công; giải thích vì sao không dùng giá 90.000đ hoặc 120.000đ.
4. Đề xuất ba bất biến cho nhận đơn, chuyển sang thực hiện và hoàn; mỗi bất biến kèm một bằng chứng kiểm thử quan sát được.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. R-A: dùng V1 nhận O-A/200.000đ với hai F và đúng một lần giữ. R-B tại 10:00:00: V1 đã hết, V2 chưa công bố nên chưa nhận, không thu/giữ mới cho một đơn được chấp nhận. R-C: sau công bố và còn lịch V2, khách đồng ý 240.000đ nên có thể nhận hai F bằng V2 nếu các điều kiện khác đạt. R-A gửi lại: trả O-A, trạng thái đã trả tiền cùng 200.000đ; không tạo đơn, giữ hoặc thu mới và không tự gia hạn. R-B/R-C là dữ liệu độc lập, không lấy tồn của nhau để đổi kết quả.
2. Có thể lưu mã/phiên bản giá, phạm vi SKU/kênh/nhóm/tiền tệ/đơn vị, đầu/cuối lịch và offset, thời điểm duyệt, thời điểm công bố thực tế cùng kết quả, mốc quyết định yêu cầu và ảnh chụp căn cứ đã dùng. Ca một: Given V1 kết thúc và V2 chưa công bố, When xét R-B tại 10:00, Then không dùng một trong hai và chưa có cam kết mới. Ca hai: Given V2 công bố thành công 10:02 và còn lịch, When xét R-C 10:02:01 với xác nhận 240.000đ, Then nhận theo V2, nhưng hồ sơ R-B vẫn cho thấy chưa nhận tại mốc trước. Ngày bắt đầu dự kiến không thay thế bằng chứng công bố.
3. Việc ghi V3 không tự sửa O-A đã trả 200.000đ. Theo dữ kiện, hoàn một F từ thực trả lịch sử 100.000đ; còn giữ một F/100.000đ, đối chiếu 100.000 + 100.000 = 200.000đ. V2 là giá nhận mới sau công bố, V3 là điều chỉnh được ghi về sau chưa có thẩm quyền sửa tiền O-A; cả hai không thay số đã chốt của O-A. Tiền hoàn chỉ được ghi thành công sau kết quả thật, không ngay khi chấp thuận trả.
4. Ví dụ: (a) Một yêu cầu được nhận chỉ có một bộ giá có thẩm quyền đúng mốc và nội dung khách đồng ý; bằng chứng gồm R-C, V2, 10:02:01 và tổng 240.000đ. (b) O-A trả trong hạn không còn bị tác vụ hết chờ thanh toán kết thúc; bằng chứng trạng thái thực hiện sau 10:09:59 và lượng không bị giải phóng sai. (c) Một lượng trả không được hoàn vượt thực trả còn quyền; phát lại xác nhận cùng khoản hoàn vẫn để lũy kế 100.000đ và một F còn giữ. Các bất biến không yêu cầu một kiến trúc kỹ thuật cụ thể, nhưng phải có kết quả đo được.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai phiên bản có số tiền bằng nhau nhưng khoảng hiệu lực chồng nhau vẫn cần được phân xử?
2. “Đã phê duyệt”, “đã công bố” và “đang hiệu lực” khác nhau ở câu hỏi nghiệp vụ nào?
3. Giữ tồn còn hạn có đủ chứng minh khách được dùng một giá báo trước không? Vì sao?
4. Một thông điệp phiên bản cũ đến muộn có luôn phải bỏ chỉ vì số phiên bản nhỏ hơn không?
5. Vì sao chỉ lưu mã bảng giá hoặc chỉ lưu tổng tiền đều không đủ để giải thích một khoản hoàn từng phần?
6. Kết thúc một khoảng giá có tự làm mất quyền thực hiện hoặc phát sinh hoàn tiền của đơn đã được nhận hợp lệ không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Bằng nhau về tiền không có nghĩa cùng danh tính hoặc lịch sử áp dụng. Không phân xử sẽ không biết căn cứ nào đã thắng, gây khó khi thay một lịch hoặc truy vết một đơn; vẫn phải phát hiện trùng và chọn theo chính sách có thẩm quyền.
2. Phê duyệt trả lời ai đã chấp nhận nội dung; công bố trả lời phiên bản đã được đưa vào tập phục vụ thành công chưa; hiệu lực trả lời mốc đang xét có thuộc lịch được phép dùng không. Một bản có thể đạt hai điều kiện mà thiếu điều kiện còn lại.
3. Không. Giữ tồn bảo vệ quyền lấy lượng hàng, còn giữ giá cần chính sách và căn cứ giá riêng. Hai điều kiện phải được kiểm chứng cùng lúc tại điểm cam kết, không suy điều kiện này từ điều kiện kia.
4. Không. Cần xét đúng phạm vi, lịch và quan hệ thay thế; một bản nhỏ hơn có thể còn là căn cứ đúng cho khoảng lịch khác. Chỉ thứ tự nhận hoặc so số phiên bản không đủ chứng minh bản ấy đã mất quyền trong mọi ngữ cảnh.
5. Mã bảng giá không tự giữ được số tiền/điều kiện đã áp dụng nếu dữ liệu thay đổi; tổng tiền không chỉ ra mỗi dòng/lượng hưởng giảm bao nhiêu. Cần cả ảnh chụp phân bổ và tham chiếu/căn cứ lịch sử để tính và giải thích quyền hoàn.
6. Không. Kết thúc khoảng chặn giá tham gia nhận mới từ mốc đã định, không tự đổi nghĩa vụ của đơn đã nhận. Quyết định hủy, thực hiện hay hoàn phải dựa trên vòng đời đơn, chính sách và bằng chứng riêng; rút giá không chứng minh tiền đã hoàn.

</details>

## Checklist nghiệm thu

- [ ] Khóa phạm vi giá nêu đúng SKU/quy cách, chủ thể bán, kênh, nhóm khách, tiền tệ và điều kiện lượng có thật.
- [ ] Tách quy tắc chọn bảng đủ quyền khỏi chọn phiên bản trong bảng; có ca nhiều ứng viên nhưng một giá thắng hợp lệ.
- [ ] Mốc tạo, duyệt, công bố, hiệu lực và chấp nhận đơn có ý nghĩa/bằng chứng riêng, không thay thế cho nhau.
- [ ] Quy ước đầu/cuối, độ chính xác và múi giờ có ca ngay trước, đúng tại và ngay sau mốc chuyển.
- [ ] Kiểm thử khoảng chồng, khoảng trống, giá không mốc cuối và hai lần công bố song song; trạng thái cuối không mơ hồ.
- [ ] Bản công bố trễ hoặc thông điệp đến sai thứ tự không tự trở thành giá quá khứ hay ghi đè lịch trái thẩm quyền.
- [ ] Giỏ cũ qua mốc được tính lại; mọi thay đổi tổng so với nội dung khách đồng ý đều có xác nhận mới trước cam kết.
- [ ] Đơn nhận hợp lệ giữ căn cứ tiền riêng; còn giữ tồn không được coi là có quyền giá và ngược lại.
- [ ] Ca chiếc cuối bảo vệ tổng lượng; gửi lại cùng mã/nội dung không tạo thêm đơn, giữ, thu hoặc tự gia hạn.
- [ ] Tiền trong hạn chuyển đơn sang thực hiện; tiền sau khi đơn kết thúc không phục hồi đơn và có nghĩa vụ tiền được theo dõi.
- [ ] Mỗi khoản hoàn từng phần truy được dòng/lượng, phân bổ lịch sử và tham chiếu; phát lại kết quả không tăng hoàn lũy kế.
- [ ] Điều chỉnh lịch quá khứ còn xem được dữ kiện lúc nhận đơn và không tự phát sinh thu/hoàn khi chưa có quyết định riêng.

## Kết luận

Một mức giá chỉ có ý nghĩa giao dịch khi đi cùng phạm vi, khoảng hiệu lực, vòng đời công bố và mốc quyết định rõ ràng. Phiên bản giúp giải thích lịch sử, nhưng không thay cho quy tắc đủ quyền hay sự đồng ý của khách. Giỏ cũ phải được đánh giá lại trước cam kết; đơn đã nhận phải có ảnh chụp tiền và căn cứ riêng để thanh toán, gửi lại và hoàn từng phần không bị lịch giá hiện tại viết lại.

Khi đọc một đặc tả, hãy thử ngay bốn phép đối chứng: đúng tại mốc chuyển, hai bản cùng muốn có hiệu lực, hai người cùng mua chiếc cuối và một dòng được trả sau khi giá đã đổi. Nếu kết quả vẫn chỉ nói “lấy giá mới nhất”, đặc tả chưa đủ để bảo vệ cả quyết định bán lẫn quyền lợi tiền của khách.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu khái niệm và lựa chọn mô hình. Chính sách Mộc/Sen, quy ước [đầu, cuối), điểm giữ giá và bảo lưu ưu đãi trong bài là thiết kế giả định đã nêu, không phải tuyên bố mọi nền tảng có cùng mặc định.

1. [commercetools — Standalone Prices](https://docs.commercetools.com/api/projects/standalone-prices): tra cứu phạm vi giá, mốc validFrom/validUntil, thay đổi staged/current và kiểm soát lịch giá chồng; giúp đặt câu hỏi cụ thể về công bố và hiệu lực.
2. [RFC Editor — RFC 3339: Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/info/rfc3339/): tra cứu biểu diễn ngày giờ và độ lệch UTC để truyền mốc có thể đối chiếu; tiêu chuẩn timestamp không tự quy định khoảng hiệu lực hay điểm cam kết của cửa hàng.
3. [Stripe — Manage products and prices](https://docs.stripe.com/products-prices/manage-prices): tra cứu việc tạo giá mới khi đổi số tiền và chuyển giá cũ sang không hoạt động; là ví dụ thực tế về danh tính giá, không thay cho chính sách phiên bản hoặc hoàn tiền đã đặc tả.
